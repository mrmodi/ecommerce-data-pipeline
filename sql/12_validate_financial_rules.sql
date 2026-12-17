
BEGIN;

-- =====================================================
-- RULE 1: Validate order financial calculations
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
    run_id,
    source_name,
    staging_id,
    'INVALID_ORDER_TOTAL',
    'Consistency',
    'total_amount',
    'Critical',
    'Order total does not match financial formula'

FROM staging.eligible_records

WHERE run_id = 5
    AND source_name = 'orders'

    AND (
        (cleaned_payload ->> 'total_amount')::NUMERIC
        IS DISTINCT FROM
        ROUND(
            (cleaned_payload ->> 'subtotal')::NUMERIC
            - (cleaned_payload ->> 'discount_amount')::NUMERIC
            + (cleaned_payload ->> 'tax_amount')::NUMERIC
            + (cleaned_payload ->> 'shipping_charge')::NUMERIC,
            2
        )
    )

ON CONFLICT DO NOTHING;


-- =====================================================
-- RULE 2: Validate order item financial calculations
-- =====================================================

WITH item_values AS MATERIALIZED (
    SELECT
        run_id,
        source_name,
        staging_id,
        (cleaned_payload ->> 'quantity')::NUMERIC
            AS quantity,
        (cleaned_payload ->> 'unit_price')::NUMERIC
            AS unit_price,
        (cleaned_payload ->> 'subtotal')::NUMERIC
            AS subtotal,
        (cleaned_payload ->> 'discount_amount')::NUMERIC
            AS discount_amount,
        (cleaned_payload ->> 'tax_rate')::NUMERIC
            AS tax_rate,
        (cleaned_payload ->> 'tax_amount')::NUMERIC
            AS tax_amount,
        (cleaned_payload ->> 'total_amount')::NUMERIC
            AS total_amount

    FROM staging.eligible_records

    WHERE run_id = 5
        AND source_name = 'order_items'
)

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
    i.run_id,
    i.source_name,
    i.staging_id,
    r.rule_code,
    'Consistency',
    r.field_name,
    'Critical',
    r.error_message

FROM item_values i

CROSS JOIN LATERAL (
    VALUES
        (
            'INVALID_ITEM_SUBTOTAL',
            'subtotal',
            'Subtotal must equal quantity multiplied by unit price',
            i.subtotal IS DISTINCT FROM
                ROUND(i.quantity * i.unit_price, 2)
        ),
        (
            'INVALID_ITEM_DISCOUNT',
            'discount_amount',
            'Discount must be between zero and subtotal',
            i.discount_amount IS NULL
                OR i.discount_amount < 0
                OR i.discount_amount > i.subtotal
        ),
        (
            'INVALID_ITEM_TAX',
            'tax_amount',
            'Tax does not match the calculated tax amount',
            i.tax_amount IS DISTINCT FROM
                ROUND(
                    (i.subtotal - i.discount_amount)
                    * i.tax_rate / 100,
                    2
                )
        ),
        (
            'INVALID_ITEM_TOTAL',
            'total_amount',
            'Item total does not match financial formula',
            i.total_amount IS DISTINCT FROM
                ROUND(
                    i.subtotal - i.discount_amount
                    + i.tax_amount,
                    2
                )
        )
) AS r (
    rule_code,
    field_name,
    error_message,
    is_invalid
)

WHERE r.is_invalid

ON CONFLICT DO NOTHING;


-- =====================================================
-- RULE 3: Prepare eligible payment data
-- =====================================================

CREATE TEMP TABLE tmp_financial_payments
ON COMMIT DROP AS

SELECT
    staging_id,
    record_key AS payment_id,
    cleaned_payload ->> 'original_payment_id'
        AS original_payment_id,
    cleaned_payload ->> 'transaction_type'
        AS transaction_type,
    cleaned_payload ->> 'payment_status'
        AS payment_status,
    (cleaned_payload ->> 'payment_amount')::NUMERIC
        AS payment_amount,
    (cleaned_payload ->> 'payment_date')::TIMESTAMP
        AS payment_date

FROM staging.eligible_records

WHERE run_id = 5
    AND source_name = 'payments';


CREATE UNIQUE INDEX idx_tmp_financial_payment_id
ON tmp_financial_payments (payment_id);

CREATE INDEX idx_tmp_financial_original_payment
ON tmp_financial_payments (original_payment_id);

ANALYZE tmp_financial_payments;


-- =====================================================
-- RULE 4: Validate refund amount and chronology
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
    'payments',
    r.staging_id,
    v.rule_code,
    'Consistency',
    v.field_name,
    'Critical',
    v.error_message

FROM tmp_financial_payments r

JOIN tmp_financial_payments p
    ON p.payment_id = r.original_payment_id
    AND p.transaction_type = 'Payment'

CROSS JOIN LATERAL (
    VALUES
        (
            'REFUND_EXCEEDS_PAYMENT',
            'payment_amount',
            'Refund amount exceeds original payment amount',
            r.payment_amount > p.payment_amount
        ),
        (
            'REFUND_BEFORE_PAYMENT',
            'payment_date',
            'Refund date precedes original payment date',
            r.payment_date < p.payment_date
        ),
        (
            'REFUND_WITHOUT_SUCCESSFUL_PAYMENT',
            'original_payment_id',
            'Successful refund requires a successful original payment',
            r.payment_status = 'Success'
                AND p.payment_status <> 'Success'
        )
) AS v (
    rule_code,
    field_name,
    error_message,
    is_invalid
)

WHERE r.transaction_type = 'Refund'
    AND v.is_invalid

ON CONFLICT DO NOTHING;


-- =====================================================
-- RULE 5: Detect cumulative successful over-refunds
-- =====================================================

WITH excessive_refunds AS (
    SELECT
        r.original_payment_id

    FROM tmp_financial_payments r

    JOIN tmp_financial_payments p
        ON p.payment_id = r.original_payment_id
        AND p.transaction_type = 'Payment'

    WHERE r.transaction_type = 'Refund'
        AND r.payment_status = 'Success'

    GROUP BY
        r.original_payment_id,
        p.payment_amount

    HAVING SUM(r.payment_amount) > p.payment_amount
)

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
    'payments',
    r.staging_id,
    'CUMULATIVE_REFUND_EXCEEDS_PAYMENT',
    'Consistency',
    'payment_amount',
    'Critical',
    'Total successful refunds exceed original payment amount'

FROM tmp_financial_payments r

JOIN excessive_refunds e
    ON e.original_payment_id = r.original_payment_id

WHERE r.transaction_type = 'Refund'
    AND r.payment_status = 'Success'

ON CONFLICT DO NOTHING;

COMMIT;
