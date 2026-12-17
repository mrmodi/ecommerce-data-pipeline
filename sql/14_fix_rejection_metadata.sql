
BEGIN;

-- =====================================================
-- STEP 1: Reconstruct cleaning rejection reasons
-- =====================================================

CREATE TEMP TABLE tmp_corrected_reasons
ON COMMIT DROP AS

SELECT
    r.rejection_id,

    (
        SELECT JSONB_AGG(
            JSONB_BUILD_OBJECT(
                'stage', 'Cleaning',
                'field_name', e ->> 'field',
                'reason', e ->> 'reason',
                'severity', 'Error',
                'category',
                CASE
                    WHEN e ->> 'field' = 'raw_payload'
                        THEN 'Parsing Error'
                    ELSE 'Business Rule'
                END
            )
            ORDER BY position
        )

        FROM JSONB_ARRAY_ELEMENTS(c.errors)
        WITH ORDINALITY AS errors(e, position)
    )

    ||

    COALESCE(
        (
            SELECT JSONB_AGG(v ORDER BY position)
            FROM JSONB_ARRAY_ELEMENTS(
                r.rejection_reasons
            )
            WITH ORDINALITY AS reasons(v, position)

            WHERE v ->> 'stage' = 'Validation'
        ),
        '[]'::JSONB
    ) AS corrected_reasons

FROM audit.rejected_records r

JOIN staging.cleaned_records c
    ON c.batch_id = r.batch_id
    AND c.source_name = r.source_name
    AND c.staging_id = r.staging_id

WHERE c.run_id = 5
    AND c.cleaning_status = 'Rejected'
    AND r.status = 'Pending';


-- =====================================================
-- STEP 2: Verify correction population
-- =====================================================

DO $$
DECLARE
    actual_count BIGINT;
    invalid_count BIGINT;
BEGIN

    SELECT COUNT(*)
    INTO actual_count
    FROM tmp_corrected_reasons;

    IF actual_count <> 60009 THEN
        RAISE EXCEPTION
            'Expected 60009 cleaning rejections, found %',
            actual_count;
    END IF;

    SELECT COUNT(*)
    INTO invalid_count
    FROM tmp_corrected_reasons t

    WHERE corrected_reasons IS NULL

        OR JSONB_ARRAY_LENGTH(corrected_reasons) = 0

        OR EXISTS (
            SELECT 1
            FROM JSONB_ARRAY_ELEMENTS(
                t.corrected_reasons
            ) AS reasons(e)

            WHERE e ->> 'field_name' IS NULL
                OR BTRIM(e ->> 'field_name') = ''
        );

    IF invalid_count > 0 THEN
        RAISE EXCEPTION
            'Invalid corrected reasons: %',
            invalid_count;
    END IF;

END $$;


-- =====================================================
-- STEP 3: Update existing rejection metadata
-- =====================================================

UPDATE audit.rejected_records r

SET
    rejection_reasons = t.corrected_reasons,

    reason_count =
        JSONB_ARRAY_LENGTH(t.corrected_reasons),

    rejection_category =
        CASE
            WHEN JSONB_ARRAY_LENGTH(
                t.corrected_reasons
            ) > 1
                THEN 'Multiple'

            ELSE t.corrected_reasons
                -> 0 ->> 'category'
        END,

    updated_at = CURRENT_TIMESTAMP

FROM tmp_corrected_reasons t

WHERE r.rejection_id = t.rejection_id

    AND r.rejection_reasons
        IS DISTINCT FROM t.corrected_reasons;


-- =====================================================
-- STEP 4: Verify malformed JSON classification
-- =====================================================

DO $$
DECLARE
    actual_count BIGINT;
BEGIN

    SELECT COUNT(*)
    INTO actual_count

    FROM audit.rejected_records r

    JOIN audit.ingestion_batches b
        ON b.batch_id = r.batch_id

    WHERE b.run_id = 5
        AND r.source_name = 'payments'
        AND r.rejection_category = 'Parsing Error';

    IF actual_count <> 4152 THEN
        RAISE EXCEPTION
            'Expected 4152 parsing errors, found %',
            actual_count;
    END IF;

    RAISE NOTICE
        'Verified % malformed JSON rejections',
        actual_count;

END $$;

COMMIT;
