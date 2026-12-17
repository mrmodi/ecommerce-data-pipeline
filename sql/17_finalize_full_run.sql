BEGIN;

-- =========================================================
-- 1. LOCK TABLES DURING FINALIZATION
-- =========================================================

LOCK TABLE
    audit.pipeline_runs,
    audit.ingestion_batches
IN SHARE ROW EXCLUSIVE MODE;

LOCK TABLE
    staging.cleaned_records,
    staging.cleaning_checkpoints,
    staging.validation_issues,
    audit.rejected_records,
    audit.quality_scores,
    audit.reconciliation,
    core.customers,
    core.products,
    core.orders,
    core.order_items,
    core.payments
IN SHARE MODE;


-- =========================================================
-- 2. VERIFY PIPELINE PRECONDITIONS
-- =========================================================

DO $$
BEGIN

    IF NOT EXISTS (

        SELECT 1
        FROM audit.pipeline_runs

        WHERE run_id = 5
            AND load_type = 'Full'
            AND status = 'Running'
            AND records_extracted = 10000000
            AND records_staged = 10000000

    ) THEN

        RAISE EXCEPTION
            'Run 5 is not ready for finalization';

    END IF;


    IF (

        SELECT COUNT(*)
        FROM audit.ingestion_batches

        WHERE run_id = 5
            AND status = 'Running'

    ) <> 1090 THEN

        RAISE EXCEPTION
            'Expected 1090 running batches';

    END IF;


    IF (

        SELECT COUNT(*)
        FROM staging.cleaning_checkpoints

        WHERE run_id = 5

    ) <> 1090 THEN

        RAISE EXCEPTION
            'Cleaning checkpoints are incomplete';

    END IF;


    IF (

        SELECT COUNT(*)
        FROM audit.quality_scores

        WHERE run_id = 5
            AND evaluation_stage = 'Cleaned'
            AND quality_gate_status = 'Passed'
            AND score_scope = 'Dataset'

    ) <> 5 THEN

        RAISE EXCEPTION
            'Quality gate verification failed';

    END IF;


    IF (

        SELECT COUNT(*)
        FROM audit.reconciliation

        WHERE run_id = 5
            AND reconciliation_version = '1.0.0'

    ) <> 1966457 THEN

        RAISE EXCEPTION
            'Financial reconciliation is incomplete';

    END IF;

    RAISE NOTICE
        'Pipeline preconditions verified';

END $$;


-- =========================================================
-- 3. CALCULATE PROCESSED RECORDS PER BATCH
-- =========================================================

CREATE TEMP TABLE tmp_processed_counts
ON COMMIT DROP AS

SELECT
    batch_id,

    COUNT(*) AS records_processed

FROM staging.cleaned_records

WHERE run_id = 5

GROUP BY batch_id;


CREATE UNIQUE INDEX
    idx_tmp_processed_batch

ON tmp_processed_counts(batch_id);


-- =========================================================
-- 4. CALCULATE REJECTED RECORDS PER BATCH
-- =========================================================

CREATE TEMP TABLE tmp_rejected_counts
ON COMMIT DROP AS

SELECT
    r.batch_id,

    COUNT(*) AS records_rejected

FROM audit.rejected_records r

JOIN audit.ingestion_batches b
    ON b.batch_id = r.batch_id

WHERE b.run_id = 5

GROUP BY r.batch_id;


CREATE UNIQUE INDEX
    idx_tmp_rejected_batch

ON tmp_rejected_counts(batch_id);


-- =========================================================
-- 5. BUILD FINAL BATCH STATISTICS
-- =========================================================

CREATE TEMP TABLE tmp_batch_finalization
ON COMMIT DROP AS

SELECT
    b.batch_id,

    b.source_name,

    b.records_extracted,

    b.records_staged,

    COALESCE(p.records_processed, 0)
        AS records_processed,

    COALESCE(r.records_rejected, 0)
        AS records_rejected,

    COALESCE(p.records_processed, 0)
        - COALESCE(r.records_rejected, 0)
        AS records_accepted

FROM audit.ingestion_batches b

LEFT JOIN tmp_processed_counts p
    ON p.batch_id = b.batch_id

LEFT JOIN tmp_rejected_counts r
    ON r.batch_id = b.batch_id

WHERE b.run_id = 5
    AND b.status = 'Running';


CREATE UNIQUE INDEX
    idx_tmp_finalization_batch

ON tmp_batch_finalization(batch_id);


-- =========================================================
-- 6. VERIFY BATCH STATISTICS
-- =========================================================

DO $$
BEGIN

    IF EXISTS (

        SELECT 1
        FROM tmp_batch_finalization

        WHERE records_extracted <> records_staged

            OR records_staged <> records_processed

            OR records_rejected > records_processed

            OR records_accepted < 0

    ) THEN

        RAISE EXCEPTION
            'Batch record balance verification failed';

    END IF;


    IF EXISTS (

        SELECT 1

        FROM tmp_batch_finalization f

        LEFT JOIN staging.cleaning_checkpoints c

            ON c.batch_id = f.batch_id
            AND c.run_id = 5

        WHERE c.batch_id IS NULL

            OR c.records_processed
                <> f.records_processed

            OR c.rejected_records
                > f.records_rejected

    ) THEN

        RAISE EXCEPTION
            'Cleaning checkpoint verification failed';

    END IF;


    IF (

        SELECT SUM(records_processed)
        FROM tmp_batch_finalization

    ) <> 10000000 THEN

        RAISE EXCEPTION
            'Incorrect total processed records';

    END IF;


    IF (

        SELECT SUM(records_accepted)
        FROM tmp_batch_finalization

    ) <> 9697561 THEN

        RAISE EXCEPTION
            'Incorrect total accepted records';

    END IF;


    IF (

        SELECT SUM(records_rejected)
        FROM tmp_batch_finalization

    ) <> 302439 THEN

        RAISE EXCEPTION
            'Incorrect total rejected records';

    END IF;

    RAISE NOTICE
        'Batch statistics verified';

END $$;


-- =========================================================
-- 7. VERIFY CORE RECORD COUNTS BY SOURCE
-- =========================================================

CREATE TEMP TABLE tmp_core_counts
ON COMMIT DROP AS

SELECT
    'customers' AS source_name,
    COUNT(*) AS core_count
FROM core.customers

UNION ALL

SELECT
    'products',
    COUNT(*)
FROM core.products

UNION ALL

SELECT
    'orders',
    COUNT(*)
FROM core.orders

UNION ALL

SELECT
    'order_items',
    COUNT(*)
FROM core.order_items

UNION ALL

SELECT
    'payments',
    COUNT(*)
FROM core.payments;


DO $$
BEGIN

    IF EXISTS (

        SELECT 1

        FROM (

            SELECT
                source_name,
                SUM(records_accepted)
                    AS accepted_count

            FROM tmp_batch_finalization

            GROUP BY source_name

        ) a

        FULL JOIN tmp_core_counts c
            ON c.source_name = a.source_name

        WHERE a.accepted_count
            IS DISTINCT FROM c.core_count

    ) THEN

        RAISE EXCEPTION
            'Accepted records do not match core counts';

    END IF;

    RAISE NOTICE
        'Core record counts verified';

END $$;


-- =========================================================
-- 8. FINALIZE INGESTION BATCHES
-- =========================================================

UPDATE audit.ingestion_batches b

SET

    status = 'Success',

    records_processed = f.records_processed,

    records_accepted = f.records_accepted,

    records_rejected = f.records_rejected,

    records_inserted = f.records_accepted,

    records_updated = 0,

    records_unchanged = 0,

    completed_at = CURRENT_TIMESTAMP,

    duration_seconds = ROUND(

        EXTRACT(
            EPOCH FROM (
                CURRENT_TIMESTAMP - b.started_at
            )
        )::NUMERIC,

        4

    ),

    error_message = NULL,

    checkpoint = COALESCE(
        b.checkpoint,
        '{}'::JSONB
    ) || JSONB_BUILD_OBJECT(

        'stage', 'completed',

        'staging_completed', TRUE,

        'cleaning_completed', TRUE,

        'validation_completed', TRUE,

        'core_loading_completed', TRUE,

        'records_processed',
            f.records_processed,

        'records_accepted',
            f.records_accepted,

        'records_rejected',
            f.records_rejected

    ),

    updated_at = CURRENT_TIMESTAMP

FROM tmp_batch_finalization f

WHERE b.batch_id = f.batch_id
    AND b.run_id = 5
    AND b.status = 'Running';


-- =========================================================
-- 9. FINALIZE PIPELINE RUN
-- =========================================================

WITH run_totals AS (

    SELECT

        SUM(records_extracted)
            AS records_extracted,

        SUM(records_staged)
            AS records_staged,

        SUM(records_processed)
            AS records_processed,

        SUM(records_accepted)
            AS records_accepted,

        SUM(records_rejected)
            AS records_rejected,

        SUM(records_inserted)
            AS records_inserted,

        SUM(records_updated)
            AS records_updated,

        SUM(records_unchanged)
            AS records_unchanged,

        COUNT(*) AS total_batches,

        COUNT(*) FILTER (
            WHERE status = 'Success'
        ) AS successful_batches,

        COUNT(*) FILTER (
            WHERE status = 'Failed'
        ) AS failed_batches

    FROM audit.ingestion_batches

    WHERE run_id = 5

)

UPDATE audit.pipeline_runs p

SET

    status = 'Success',

    records_extracted = t.records_extracted,

    records_staged = t.records_staged,

    records_processed = t.records_processed,

    records_accepted = t.records_accepted,

    records_rejected = t.records_rejected,

    records_inserted = t.records_inserted,

    records_updated = t.records_updated,

    records_unchanged = t.records_unchanged,

    total_batches = t.total_batches,

    successful_batches = t.successful_batches,

    failed_batches = t.failed_batches,

    completed_at = CURRENT_TIMESTAMP,

    duration_seconds = ROUND(

        EXTRACT(
            EPOCH FROM (
                CURRENT_TIMESTAMP - p.started_at
            )
        )::NUMERIC,

        4

    ),

    error_message = NULL,

    updated_at = CURRENT_TIMESTAMP

FROM run_totals t

WHERE p.run_id = 5
    AND p.status = 'Running';


-- =========================================================
-- 10. FINAL TRANSACTION VERIFICATION
-- =========================================================

DO $$
BEGIN

    IF NOT EXISTS (

        SELECT 1

        FROM audit.pipeline_runs

        WHERE run_id = 5

            AND status = 'Success'

            AND records_extracted = 10000000

            AND records_staged = 10000000

            AND records_processed = 10000000

            AND records_accepted = 9697561

            AND records_rejected = 302439

            AND records_inserted = 9697561

            AND records_updated = 0

            AND records_unchanged = 0

            AND total_batches = 1090

            AND successful_batches = 1090

            AND failed_batches = 0

            AND completed_at IS NOT NULL

    ) THEN

        RAISE EXCEPTION
            'Final pipeline verification failed';

    END IF;


    IF EXISTS (

        SELECT 1

        FROM audit.ingestion_batches

        WHERE run_id = 5

            AND (

                status <> 'Success'

                OR completed_at IS NULL

                OR records_processed
                    <> records_accepted
                        + records_rejected

                OR records_accepted
                    <> records_inserted
                        + records_updated
                        + records_unchanged

            )

    ) THEN

        RAISE EXCEPTION
            'Final batch verification failed';

    END IF;

    RAISE NOTICE
        'All 1090 ingestion batches finalized';

    RAISE NOTICE
        'Pipeline run 5 successfully finalized';

END $$;

COMMIT;