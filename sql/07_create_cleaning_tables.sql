
BEGIN;

CREATE TABLE IF NOT EXISTS staging.cleaned_records (
    run_id BIGINT NOT NULL,
    batch_id BIGINT NOT NULL,
    source_name VARCHAR(100) NOT NULL,
    staging_id BIGINT NOT NULL,
    record_key TEXT,
    cleaned_payload JSONB NOT NULL,
    cleaning_status VARCHAR(20) NOT NULL,
    errors JSONB NOT NULL DEFAULT '[]',
    warnings JSONB NOT NULL DEFAULT '[]',
    cleaned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (run_id, source_name, staging_id),

    FOREIGN KEY (run_id, batch_id)
        REFERENCES audit.ingestion_batches(run_id, batch_id),

    CHECK (
        cleaning_status IN ('Candidate', 'Rejected')
    ),

    CHECK (
        jsonb_typeof(cleaned_payload) = 'object'
    ),

    CHECK (
        jsonb_typeof(errors) = 'array'
    ),

    CHECK (
        jsonb_typeof(warnings) = 'array'
    )
);


CREATE TABLE IF NOT EXISTS staging.cleaning_checkpoints (
    run_id BIGINT NOT NULL,
    batch_id BIGINT NOT NULL,
    source_name VARCHAR(100) NOT NULL,
    records_processed BIGINT NOT NULL,
    candidate_records BIGINT NOT NULL,
    rejected_records BIGINT NOT NULL,
    routine_conversions BIGINT NOT NULL,
    substantive_changes BIGINT NOT NULL,
    skipped_changes BIGINT NOT NULL,
    execution_time_seconds NUMERIC(14, 4) NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (run_id, batch_id),

    FOREIGN KEY (run_id, batch_id)
        REFERENCES audit.ingestion_batches(run_id, batch_id),

    CHECK (
        records_processed =
        candidate_records + rejected_records
    ),

    CHECK (
        records_processed >= 0
        AND candidate_records >= 0
        AND rejected_records >= 0
        AND routine_conversions >= 0
        AND substantive_changes >= 0
        AND skipped_changes >= 0
    )
);


CREATE INDEX IF NOT EXISTS idx_cleaned_records_batch
ON staging.cleaned_records(run_id, batch_id);


CREATE INDEX IF NOT EXISTS idx_cleaned_records_key
ON staging.cleaned_records(run_id, source_name, record_key);


COMMENT ON TABLE staging.cleaned_records IS
'Intermediate cleaning results before final validation and core loading.';


COMMENT ON TABLE staging.cleaning_checkpoints IS
'Completed cleaning batches and recovery checkpoints.';

COMMIT;
