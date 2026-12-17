
BEGIN;

CREATE TABLE IF NOT EXISTS staging.validation_issues (
    run_id BIGINT NOT NULL,
    source_name VARCHAR(100) NOT NULL,
    staging_id BIGINT NOT NULL,
    rule_code VARCHAR(100) NOT NULL,
    quality_dimension VARCHAR(30) NOT NULL,
    field_name VARCHAR(200) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    error_message TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (
        run_id,
        source_name,
        staging_id,
        rule_code,
        field_name
    ),

    FOREIGN KEY (
        run_id,
        source_name,
        staging_id
    )
    REFERENCES staging.cleaned_records (
        run_id,
        source_name,
        staging_id
    ),

    CHECK (
        quality_dimension IN (
            'Completeness',
            'Uniqueness',
            'Validity',
            'Consistency',
            'Accuracy'
        )
    ),

    CHECK (
        severity IN (
            'Warning',
            'Error',
            'Critical'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_validation_issues_rule
ON staging.validation_issues (
    run_id,
    source_name,
    rule_code
);

COMMIT;
