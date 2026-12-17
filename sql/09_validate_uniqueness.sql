
BEGIN;

-- Rule 1: Duplicate primary keys across all batches

WITH duplicate_keys AS (
    SELECT
        source_name,
        record_key
    FROM staging.cleaned_records
    WHERE run_id = 5
        AND record_key IS NOT NULL
    GROUP BY source_name, record_key
    HAVING COUNT(*) > 1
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
    c.run_id,
    c.source_name,
    c.staging_id,
    'DUPLICATE_PRIMARY_KEY',
    'Uniqueness',

    CASE c.source_name
        WHEN 'customers' THEN 'customer_id'
        WHEN 'products' THEN 'product_id'
        WHEN 'orders' THEN 'order_id'
        WHEN 'order_items' THEN 'item_id'
        WHEN 'payments' THEN 'payment_id'
    END,

    'Critical',
    'Duplicate primary key: ' || c.record_key

FROM staging.cleaned_records c

JOIN duplicate_keys d
    ON c.source_name = d.source_name
    AND c.record_key = d.record_key

WHERE c.run_id = 5

ON CONFLICT DO NOTHING;


-- Rule 2: Duplicate secondary unique keys

WITH secondary_keys AS (
    SELECT
        run_id,
        source_name,
        staging_id,

        CASE source_name
            WHEN 'customers' THEN 'email'
            WHEN 'products' THEN 'sku'
            WHEN 'payments' THEN 'transaction_id'
        END AS field_name,

        CASE source_name
            WHEN 'customers'
                THEN cleaned_payload ->> 'email'
            WHEN 'products'
                THEN cleaned_payload ->> 'sku'
            WHEN 'payments'
                THEN cleaned_payload ->> 'transaction_id'
        END AS key_value

    FROM staging.cleaned_records

    WHERE run_id = 5
        AND source_name IN (
            'customers',
            'products',
            'payments'
        )
),

duplicate_keys AS (
    SELECT
        source_name,
        field_name,
        key_value

    FROM secondary_keys

    WHERE key_value IS NOT NULL
        AND BTRIM(key_value) <> ''

    GROUP BY
        source_name,
        field_name,
        key_value

    HAVING COUNT(*) > 1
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
    s.run_id,
    s.source_name,
    s.staging_id,
    'DUPLICATE_UNIQUE_KEY',
    'Uniqueness',
    s.field_name,
    'Critical',
    'Duplicate normalized ' || s.field_name

FROM secondary_keys s

JOIN duplicate_keys d
    ON s.source_name = d.source_name
    AND s.field_name = d.field_name
    AND s.key_value = d.key_value

ON CONFLICT DO NOTHING;

COMMIT;
