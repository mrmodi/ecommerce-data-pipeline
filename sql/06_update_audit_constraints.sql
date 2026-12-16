
BEGIN;

-- 1. Ingestion batches

ALTER TABLE audit.ingestion_batches
    DROP CONSTRAINT chk_ingestion_batches_source_type,
    DROP CONSTRAINT chk_ingestion_batches_source_position;

ALTER TABLE audit.ingestion_batches
    ADD CONSTRAINT chk_ingestion_batches_source_type
    CHECK (source_type IN ('CSV', 'JSON', 'JSONL', 'API')),

    ADD CONSTRAINT chk_ingestion_batches_source_position
    CHECK (
        (
            source_type IN ('CSV', 'JSON', 'JSONL')
            AND source_start_row IS NOT NULL
            AND source_start_row > 0
            AND source_end_row IS NOT NULL
            AND source_end_row >= source_start_row
            AND page_number IS NULL
        )
        OR
        (
            source_type = 'API'
            AND source_start_row IS NULL
            AND source_end_row IS NULL
            AND page_number IS NOT NULL
            AND page_number > 0
        )
    );


-- 2. Cleaning audit

ALTER TABLE audit.cleaning_audit
    DROP CONSTRAINT chk_cleaning_audit_source_type,
    DROP CONSTRAINT chk_cleaning_audit_source_mapping;

ALTER TABLE audit.cleaning_audit
    ADD CONSTRAINT chk_cleaning_audit_source_type
    CHECK (source_type IN ('CSV', 'JSON', 'JSONL', 'API')),

    ADD CONSTRAINT chk_cleaning_audit_source_mapping
    CHECK (
        (staging_table = 'staging.customers'
            AND source_name = 'customers'
            AND source_type = 'CSV')
        OR
        (staging_table = 'staging.products'
            AND source_name = 'products'
            AND source_type = 'API')
        OR
        (staging_table = 'staging.orders'
            AND source_name = 'orders'
            AND source_type = 'JSON')
        OR
        (staging_table = 'staging.order_items'
            AND source_name = 'order_items'
            AND source_type = 'CSV')
        OR
        (staging_table = 'staging.payments'
            AND source_name = 'payments'
            AND source_type = 'JSONL')
    );


-- 3. Quality scores

ALTER TABLE audit.quality_scores
    DROP CONSTRAINT chk_quality_scores_source_type,
    DROP CONSTRAINT chk_quality_scores_source_mapping;

ALTER TABLE audit.quality_scores
    ADD CONSTRAINT chk_quality_scores_source_type
    CHECK (source_type IN ('CSV', 'JSON', 'JSONL', 'API')),

    ADD CONSTRAINT chk_quality_scores_source_mapping
    CHECK (
        (source_name = 'customers' AND source_type = 'CSV')
        OR
        (source_name = 'products' AND source_type = 'API')
        OR
        (source_name = 'orders' AND source_type = 'JSON')
        OR
        (source_name = 'order_items' AND source_type = 'CSV')
        OR
        (source_name = 'payments' AND source_type = 'JSONL')
    );


-- 4. Rejected records

ALTER TABLE audit.rejected_records
    DROP CONSTRAINT chk_rejected_records_source_type,
    DROP CONSTRAINT chk_rejected_records_source_mapping;

ALTER TABLE audit.rejected_records
    ADD CONSTRAINT chk_rejected_records_source_type
    CHECK (source_type IN ('CSV', 'JSON', 'JSONL', 'API')),

    ADD CONSTRAINT chk_rejected_records_source_mapping
    CHECK (
        (staging_table = 'staging.customers'
            AND source_name = 'customers'
            AND source_type = 'CSV')
        OR
        (staging_table = 'staging.products'
            AND source_name = 'products'
            AND source_type = 'API')
        OR
        (staging_table = 'staging.orders'
            AND source_name = 'orders'
            AND source_type = 'JSON')
        OR
        (staging_table = 'staging.order_items'
            AND source_name = 'order_items'
            AND source_type = 'CSV')
        OR
        (staging_table = 'staging.payments'
            AND source_name = 'payments'
            AND source_type = 'JSONL')
    );

COMMIT;
