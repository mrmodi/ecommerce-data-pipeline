
BEGIN;

-- =====================================================
-- OPTIMIZED FOREIGN KEY VALIDATION
-- Run ID: 5
-- =====================================================

-- 1. Prepare a compact validation dataset.

CREATE TEMP TABLE tmp_validation_keys
ON COMMIT DROP AS

SELECT
    source_name,
    staging_id,
    record_key,
    cleaned_payload ->> 'customer_id' AS customer_id,
    cleaned_payload ->> 'order_id' AS order_id,
    cleaned_payload ->> 'product_id' AS product_id,
    cleaned_payload ->> 'original_payment_id'
        AS original_payment_id,
    cleaned_payload ->> 'transaction_type'
        AS transaction_type

FROM staging.eligible_records
WHERE run_id = 5;


-- 2. Create temporary indexes.

CREATE UNIQUE INDEX idx_tmp_validation_key
ON tmp_validation_keys (
    source_name,
    record_key
);

CREATE INDEX idx_tmp_validation_staging
ON tmp_validation_keys (
    source_name,
    staging_id
);

ANALYZE tmp_validation_keys;


-- =====================================================
-- RULE 1: Validate order customer references
-- =====================================================

INSERT INTO staging.validation_issues (
    run_id,
    source_name,
    staging_id,
    rule_code,
    quality_dimension,
    field_name,
    severity,
    error_message
)
SELECT
    5,
    o.source_name,
    o.staging_id,
    'INVALID_CUSTOMER_REFERENCE',
    'Consistency',
    'customer_id',
    'Critical',
    'Customer is missing or rejected'

FROM tmp_validation_keys o

LEFT JOIN tmp_validation_keys c
    ON c.source_name = 'customers'
    AND c.record_key = o.customer_id

WHERE o.source_name = 'orders'
    AND c.staging_id IS NULL

ON CONFLICT DO NOTHING;


-- Remove newly rejected orders from temporary keys.

DELETE FROM tmp_validation_keys t
USING staging.validation_issues v
WHERE v.run_id = 5
    AND v.source_name = 'orders'
    AND v.rule_code = 'INVALID_CUSTOMER_REFERENCE'
    AND t.source_name = v.source_name
    AND t.staging_id = v.staging_id;

ANALYZE tmp_validation_keys;


-- =====================================================
-- RULE 2: Validate order item references
-- =====================================================

INSERT INTO staging.validation_issues (
    run_id,
    source_name,
    staging_id,
    rule_code,
    quality_dimension,
    field_name,
    severity,
    error_message
)
SELECT
    5,
    i.source_name,
    i.staging_id,
    'INVALID_ORDER_REFERENCE',
    'Consistency',
    'order_id',
    'Critical',
    'Order is missing or rejected'

FROM tmp_validation_keys i

LEFT JOIN tmp_validation_keys o
    ON o.source_name = 'orders'
    AND o.record_key = i.order_id

WHERE i.source_name = 'order_items'
    AND o.staging_id IS NULL

ON CONFLICT DO NOTHING;


INSERT INTO staging.validation_issues (
    run_id,
    source_name,
    staging_id,
    rule_code,
    quality_dimension,
    field_name,
    severity,
    error_message
)
SELECT
    5,
    i.source_name,
    i.staging_id,
    'INVALID_PRODUCT_REFERENCE',
    'Consistency',
    'product_id',
    'Critical',
    'Product is missing or rejected'

FROM tmp_validation_keys i

LEFT JOIN tmp_validation_keys p
    ON p.source_name = 'products'
    AND p.record_key = i.product_id

WHERE i.source_name = 'order_items'
    AND p.staging_id IS NULL

ON CONFLICT DO NOTHING;


-- =====================================================
-- RULE 3: Validate payment order references
-- =====================================================

INSERT INTO staging.validation_issues (
    run_id,
    source_name,
    staging_id,
    rule_code,
    quality_dimension,
    field_name,
    severity,
    error_message
)
SELECT
    5,
    p.source_name,
    p.staging_id,
    'INVALID_ORDER_REFERENCE',
    'Consistency',
    'order_id',
    'Critical',
    'Payment references a missing or rejected order'

FROM tmp_validation_keys p

LEFT JOIN tmp_validation_keys o
    ON o.source_name = 'orders'
    AND o.record_key = p.order_id

WHERE p.source_name = 'payments'
    AND o.staging_id IS NULL

ON CONFLICT DO NOTHING;


-- Remove newly rejected payments from temporary keys.

DELETE FROM tmp_validation_keys t
USING staging.validation_issues v
WHERE v.run_id = 5
    AND v.source_name = 'payments'
    AND v.rule_code = 'INVALID_ORDER_REFERENCE'
    AND t.source_name = v.source_name
    AND t.staging_id = v.staging_id;

ANALYZE tmp_validation_keys;


-- =====================================================
-- RULE 4: Validate original payment references
-- =====================================================

INSERT INTO staging.validation_issues (
    run_id,
    source_name,
    staging_id,
    rule_code,
    quality_dimension,
    field_name,
    severity,
    error_message
)
SELECT
    5,
    r.source_name,
    r.staging_id,
    'INVALID_ORIGINAL_PAYMENT',
    'Consistency',
    'original_payment_id',
    'Critical',
    'Original payment is missing, rejected, '
        || 'not a payment, or belongs to another order'

FROM tmp_validation_keys r

LEFT JOIN tmp_validation_keys p
    ON p.source_name = 'payments'
    AND p.record_key = r.original_payment_id
    AND p.transaction_type = 'Payment'
    AND p.order_id = r.order_id

WHERE r.source_name = 'payments'
    AND r.transaction_type = 'Refund'
    AND p.staging_id IS NULL

ON CONFLICT DO NOTHING;


COMMIT;
