BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM audit.pipeline_runs
        WHERE run_id = 5
            AND status = 'Success'
            AND load_type = 'Full'
    ) THEN
        RAISE EXCEPTION
            'Full pipeline run is not completed';
    END IF;
END $$;

INSERT INTO audit.incremental_watermarks (
    source_name,
    watermark_column,
    last_watermark,
    last_record_key,
    last_successful_run_id
)
SELECT
    'customers',
    'updated_at',
    updated_at,
    customer_id,
    5
FROM core.customers
ORDER BY
    updated_at DESC,
    customer_id DESC
LIMIT 1
ON CONFLICT (source_name) DO NOTHING;

COMMIT;