
BEGIN;

-- =====================================================
-- STEP 1: Collect validation rejection reasons
-- =====================================================

CREATE TEMP TABLE tmp_validation_reasons
ON COMMIT DROP AS

SELECT
    run_id,
    source_name,
    staging_id,

    JSONB_AGG(
        JSONB_BUILD_OBJECT(
            'stage', 'Validation',
            'rule_code', rule_code,
            'quality_dimension', quality_dimension,
            'field_name', field_name,
            'severity', severity,
            'reason', error_message,

            'category',
            CASE
                WHEN quality_dimension = 'Uniqueness'
                    THEN 'Duplicate'

                WHEN rule_code IN (
                    'INVALID_CUSTOMER_REFERENCE',
                    'INVALID_ORDER_REFERENCE',
                    'INVALID_PRODUCT_REFERENCE',
                    'INVALID_ORIGINAL_PAYMENT'
                )
                    THEN 'Referential Integrity'

                WHEN rule_code IN (
                    'INVALID_ORDER_TOTAL',
                    'INVALID_ITEM_SUBTOTAL',
                    'INVALID_ITEM_TAX',
                    'INVALID_ITEM_TOTAL'
                )
                    THEN 'Calculation Error'

                ELSE 'Business Rule'
            END
        )
        ORDER BY rule_code, field_name
    ) AS reasons,

    BOOL_OR(severity = 'Critical') AS is_critical

FROM staging.validation_issues

WHERE run_id = 5
    AND severity IN ('Error', 'Critical')

GROUP BY
    run_id,
    source_name,
    staging_id;


CREATE UNIQUE INDEX idx_tmp_validation_reasons
ON tmp_validation_reasons (
    run_id,
    source_name,
    staging_id
);

ANALYZE tmp_validation_reasons;


-- =====================================================
-- STEP 2: Combine cleaning and validation rejections
-- =====================================================

CREATE TEMP TABLE tmp_rejected_records
ON COMMIT DROP AS

SELECT
    c.run_id,
    c.batch_id,
    c.source_name,
    c.staging_id,
    c.record_key,
    c.cleaned_payload,
    c.cleaning_status,
    c.warnings,

    COALESCE(
        cleaning.reasons,
        '[]'::JSONB
    )
    ||
    COALESCE(
        v.reasons,
        '[]'::JSONB
    ) AS rejection_reasons,

    CASE
        WHEN COALESCE(v.is_critical, FALSE)
            THEN 'Critical'
        ELSE 'Error'
    END AS severity

FROM staging.cleaned_records c

LEFT JOIN tmp_validation_reasons v
    ON v.run_id = c.run_id
    AND v.source_name = c.source_name
    AND v.staging_id = c.staging_id

LEFT JOIN LATERAL (
    SELECT
        JSONB_AGG(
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
        ) AS reasons

    FROM JSONB_ARRAY_ELEMENTS(
        CASE
            WHEN c.cleaning_status = 'Rejected'
                THEN c.errors
            ELSE '[]'::JSONB
        END
    ) WITH ORDINALITY AS errors(e, position)

) cleaning ON TRUE

WHERE c.run_id = 5
    AND (
        c.cleaning_status = 'Rejected'
        OR v.staging_id IS NOT NULL
    );


CREATE UNIQUE INDEX idx_tmp_rejected_source
ON tmp_rejected_records (
    source_name,
    staging_id
);

ANALYZE tmp_rejected_records;


-- =====================================================
-- STEP 3: Recover original source payloads
-- =====================================================

CREATE TEMP TABLE tmp_rejected_payloads
ON COMMIT DROP AS

-- Customers: CSV

SELECT
    r.*,
    'CSV'::TEXT AS source_type,
    s.source_file AS source_location,
    s.source_row_number AS source_record_number,

    (
        TO_JSONB(s)
        - ARRAY[
            'staging_id',
            'batch_id',
            'source_file',
            'source_row_number',
            'ingested_at'
        ]
    )::TEXT AS raw_payload

FROM tmp_rejected_records r

JOIN staging.customers s
    ON s.staging_id = r.staging_id
    AND s.batch_id = r.batch_id

WHERE r.source_name = 'customers'


UNION ALL


-- Products: API

SELECT
    r.*,
    'API'::TEXT,
    s.source_endpoint || '?page=' || s.page_number,
    s.source_record_number,
    s.raw_payload::TEXT

FROM tmp_rejected_records r

JOIN staging.products s
    ON s.staging_id = r.staging_id
    AND s.batch_id = r.batch_id

WHERE r.source_name = 'products'


UNION ALL


-- Orders: JSON

SELECT
    r.*,
    'JSON'::TEXT,
    s.source_file,
    s.source_row_number,

    (
        TO_JSONB(s)
        - ARRAY[
            'staging_id',
            'batch_id',
            'source_file',
            'source_row_number',
            'ingested_at'
        ]
    )::TEXT

FROM tmp_rejected_records r

JOIN staging.orders s
    ON s.staging_id = r.staging_id
    AND s.batch_id = r.batch_id

WHERE r.source_name = 'orders'


UNION ALL


-- Order items: CSV

SELECT
    r.*,
    'CSV'::TEXT,
    s.source_file,
    s.source_row_number,

    (
        TO_JSONB(s)
        - ARRAY[
            'staging_id',
            'batch_id',
            'source_file',
            'source_row_number',
            'ingested_at'
        ]
    )::TEXT

FROM tmp_rejected_records r

JOIN staging.order_items s
    ON s.staging_id = r.staging_id
    AND s.batch_id = r.batch_id

WHERE r.source_name = 'order_items'


UNION ALL


-- Payments: JSONL
-- Preserve malformed JSON exactly as stored.

SELECT
    r.*,
    'JSONL'::TEXT,
    s.source_file,
    s.source_row_number,
    s.raw_payload

FROM tmp_rejected_records r

JOIN staging.payments s
    ON s.staging_id = r.staging_id
    AND s.batch_id = r.batch_id

WHERE r.source_name = 'payments';


-- =====================================================
-- STEP 4: Verify rejection data before insertion
-- =====================================================

DO $$
DECLARE
    expected_count BIGINT;
    actual_count BIGINT;
    invalid_count BIGINT;
BEGIN

    SELECT COUNT(*)
    INTO expected_count
    FROM tmp_rejected_records;

    SELECT COUNT(*)
    INTO actual_count
    FROM tmp_rejected_payloads;

    IF expected_count <> actual_count THEN
        RAISE EXCEPTION
            'Rejection payload mismatch: expected %, found %',
            expected_count,
            actual_count;
    END IF;

    IF expected_count <> 302439 THEN
        RAISE EXCEPTION
            'Unexpected rejection count: %',
            expected_count;
    END IF;

    SELECT COUNT(*)
    INTO invalid_count
    FROM tmp_rejected_payloads
    WHERE JSONB_ARRAY_LENGTH(rejection_reasons) = 0
        OR raw_payload IS NULL
        OR source_location IS NULL
        OR BTRIM(source_location) = ''
        OR source_record_number IS NULL
        OR source_record_number <= 0;

    IF invalid_count > 0 THEN
        RAISE EXCEPTION
            'Invalid rejection records: %',
            invalid_count;
    END IF;

    RAISE NOTICE
        'Verified % rejected records',
        actual_count;

END $$;


-- =====================================================
-- STEP 5: Insert rejected records into audit layer
-- =====================================================

INSERT INTO audit.rejected_records (
    batch_id,
    staging_table,
    staging_id,
    record_key,
    source_name,
    source_type,
    source_location,
    source_record_number,
    raw_payload,
    rejection_category,
    rejection_reasons,
    reason_count,
    severity,
    validation_version,
    status,
    metadata
)

SELECT
    batch_id,
    'staging.' || source_name,
    staging_id,
    record_key,
    source_name,
    source_type,
    source_location,
    source_record_number,
    raw_payload,

    CASE
        WHEN JSONB_ARRAY_LENGTH(rejection_reasons) > 1
            THEN 'Multiple'

        ELSE rejection_reasons -> 0 ->> 'category'
    END,

    rejection_reasons,
    JSONB_ARRAY_LENGTH(rejection_reasons),
    severity,
    '1.0.0',
    'Pending',

    JSONB_BUILD_OBJECT(
        'run_id', run_id,
        'cleaning_status', cleaning_status,
        'cleaned_payload', cleaned_payload,
        'warnings', warnings,
        'pipeline_stage', 'Validation'
    )

FROM tmp_rejected_payloads

ON CONFLICT (
    batch_id,
    staging_table,
    staging_id
)
DO NOTHING;


-- =====================================================
-- STEP 6: Verify audit insertion before commit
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

    WHERE b.run_id = 5;

    IF actual_count <> 302439 THEN
        RAISE EXCEPTION
            'Audit rejection count mismatch: %',
            actual_count;
    END IF;

    RAISE NOTICE
        'Successfully verified % audit rejection records',
        actual_count;

END $$;

COMMIT;
