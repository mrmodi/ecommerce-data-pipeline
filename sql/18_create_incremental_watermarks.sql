BEGIN;

CREATE TABLE IF NOT EXISTS audit.incremental_watermarks (

    source_name VARCHAR(100) PRIMARY KEY,

    watermark_column VARCHAR(100)
        NOT NULL DEFAULT 'updated_at',

    last_watermark TIMESTAMP NOT NULL,

    last_record_key BIGINT NOT NULL DEFAULT 0,

    last_successful_run_id BIGINT NOT NULL,

    created_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_watermark_pipeline_run
        FOREIGN KEY (last_successful_run_id)
        REFERENCES audit.pipeline_runs(run_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_watermark_source
        CHECK (
            source_name IN (
                'customers',
                'products',
                'orders',
                'order_items',
                'payments'
            )
        ),

    CONSTRAINT chk_watermark_column
        CHECK (watermark_column = 'updated_at'),

    CONSTRAINT chk_watermark_record_key
        CHECK (last_record_key >= 0),

    CONSTRAINT chk_watermark_timestamps
        CHECK (updated_at >= created_at)

);

COMMIT;