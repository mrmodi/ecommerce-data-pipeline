-- E-Commerce Data Integration & Reconciliation System
-- File: 04_create_audit_tables.sql
-- Purpose: Create the six audit tables from the corrected PostgreSQL 18.7 schema.
-- Prerequisites: 01_create_schemas.sql, 02_create_core_tables.sql,
--                03_create_staging_tables.sql.
-- Run on a fresh database after the prerequisite scripts, not on existing tables.
-- Business-rule unique indexes are retained; performance indexes are separate.
-- No data, ownership changes, or destructive statements are included.

BEGIN;
SET LOCAL search_path = pg_catalog;
SET LOCAL standard_conforming_strings = on;
SET LOCAL default_tablespace = '';
SET LOCAL default_table_access_method = heap;

-- ============================================================
-- 1. audit.pipeline_runs
-- ============================================================

CREATE TABLE audit.pipeline_runs (
    run_id bigint NOT NULL,
    pipeline_name character varying(150) NOT NULL,
    load_type character varying(20) NOT NULL,
    status character varying(20) DEFAULT 'Running'::character varying NOT NULL,
    started_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    completed_at timestamp with time zone,
    duration_seconds numeric(14,3),
    records_extracted bigint DEFAULT 0 NOT NULL,
    records_staged bigint DEFAULT 0 NOT NULL,
    records_processed bigint DEFAULT 0 NOT NULL,
    records_accepted bigint DEFAULT 0 NOT NULL,
    records_rejected bigint DEFAULT 0 NOT NULL,
    records_inserted bigint DEFAULT 0 NOT NULL,
    records_updated bigint DEFAULT 0 NOT NULL,
    records_unchanged bigint DEFAULT 0 NOT NULL,
    total_batches bigint DEFAULT 0 NOT NULL,
    successful_batches bigint DEFAULT 0 NOT NULL,
    failed_batches bigint DEFAULT 0 NOT NULL,
    error_message text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_pipeline_runs_batch_balance CHECK (((successful_batches + failed_batches) <= total_batches)),
    CONSTRAINT chk_pipeline_runs_completion_status CHECK (((((status)::text = 'Running'::text) AND (completed_at IS NULL) AND (duration_seconds IS NULL)) OR (((status)::text <> 'Running'::text) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL)))),
    CONSTRAINT chk_pipeline_runs_completion_time CHECK (((completed_at IS NULL) OR (completed_at >= started_at))),
    CONSTRAINT chk_pipeline_runs_counts_non_negative CHECK (((records_extracted >= 0) AND (records_staged >= 0) AND (records_processed >= 0) AND (records_accepted >= 0) AND (records_rejected >= 0) AND (records_inserted >= 0) AND (records_updated >= 0) AND (records_unchanged >= 0) AND (total_batches >= 0) AND (successful_batches >= 0) AND (failed_batches >= 0))),
    CONSTRAINT chk_pipeline_runs_duration CHECK (((duration_seconds IS NULL) OR (duration_seconds >= (0)::numeric))),
    CONSTRAINT chk_pipeline_runs_error_status CHECK (((((status)::text = ANY ((ARRAY['Failed'::character varying, 'Partial'::character varying])::text[])) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text)) OR (((status)::text = ANY ((ARRAY['Running'::character varying, 'Success'::character varying])::text[])) AND (error_message IS NULL)))),
    CONSTRAINT chk_pipeline_runs_load_type CHECK (((load_type)::text = ANY ((ARRAY['Full'::character varying, 'Incremental'::character varying, 'Reprocess'::character varying])::text[]))),
    CONSTRAINT chk_pipeline_runs_loaded_balance CHECK ((((records_inserted + records_updated) + records_unchanged) <= records_accepted)),
    CONSTRAINT chk_pipeline_runs_name_not_blank CHECK ((btrim((pipeline_name)::text) <> ''::text)),
    CONSTRAINT chk_pipeline_runs_processed_balance CHECK ((records_processed = (records_accepted + records_rejected))),
    CONSTRAINT chk_pipeline_runs_processed_within_staged CHECK ((records_processed <= records_staged)),
    CONSTRAINT chk_pipeline_runs_staged_within_extracted CHECK ((records_staged <= records_extracted)),
    CONSTRAINT chk_pipeline_runs_status CHECK (((status)::text = ANY ((ARRAY['Running'::character varying, 'Success'::character varying, 'Partial'::character varying, 'Failed'::character varying])::text[]))),
    CONSTRAINT chk_pipeline_runs_success_balance CHECK ((((status)::text <> 'Success'::text) OR ((records_extracted = records_staged) AND (records_staged = records_processed) AND (records_accepted = ((records_inserted + records_updated) + records_unchanged)) AND (successful_batches = total_batches) AND (failed_batches = 0)))),
    CONSTRAINT chk_pipeline_runs_updated_after_created CHECK ((updated_at >= created_at))
);

ALTER TABLE audit.pipeline_runs ALTER COLUMN run_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.pipeline_runs_run_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.pipeline_runs
    ADD CONSTRAINT pk_pipeline_runs PRIMARY KEY (run_id);

COMMENT ON TABLE audit.pipeline_runs IS 'Tracks pipeline execution status, processing statistics, duration and failure information';

-- ============================================================
-- 2. audit.ingestion_batches
-- ============================================================

CREATE TABLE audit.ingestion_batches (
    batch_id bigint NOT NULL,
    run_id bigint NOT NULL,
    batch_number bigint NOT NULL,
    source_name character varying(100) NOT NULL,
    source_type character varying(20) NOT NULL,
    source_location text NOT NULL,
    batch_size bigint NOT NULL,
    source_start_row bigint,
    source_end_row bigint,
    page_number integer,
    status character varying(20) DEFAULT 'Pending'::character varying NOT NULL,
    attempt_number integer DEFAULT 1 NOT NULL,
    retry_of_batch_id bigint,
    started_at timestamp with time zone,
    completed_at timestamp with time zone,
    duration_seconds numeric(14,3),
    records_extracted bigint DEFAULT 0 NOT NULL,
    records_staged bigint DEFAULT 0 NOT NULL,
    records_processed bigint DEFAULT 0 NOT NULL,
    records_accepted bigint DEFAULT 0 NOT NULL,
    records_rejected bigint DEFAULT 0 NOT NULL,
    records_inserted bigint DEFAULT 0 NOT NULL,
    records_updated bigint DEFAULT 0 NOT NULL,
    records_unchanged bigint DEFAULT 0 NOT NULL,
    error_message text,
    checkpoint jsonb,
    source_checksum character varying(64),
    metadata jsonb,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_ingestion_batches_attempt_positive CHECK ((attempt_number > 0)),
    CONSTRAINT chk_ingestion_batches_checksum CHECK (((source_checksum IS NULL) OR ((source_checksum)::text ~ '^[0-9a-fA-F]{64}$'::text))),
    CONSTRAINT chk_ingestion_batches_completion_time CHECK (((completed_at IS NULL) OR ((started_at IS NOT NULL) AND (completed_at >= started_at)))),
    CONSTRAINT chk_ingestion_batches_counts_non_negative CHECK (((records_extracted >= 0) AND (records_staged >= 0) AND (records_processed >= 0) AND (records_accepted >= 0) AND (records_rejected >= 0) AND (records_inserted >= 0) AND (records_updated >= 0) AND (records_unchanged >= 0))),
    CONSTRAINT chk_ingestion_batches_duration CHECK (((duration_seconds IS NULL) OR (duration_seconds >= (0)::numeric))),
    CONSTRAINT chk_ingestion_batches_execution_status CHECK (((((status)::text = 'Pending'::text) AND (started_at IS NULL) AND (completed_at IS NULL) AND (duration_seconds IS NULL) AND (error_message IS NULL) AND (records_extracted = 0) AND (records_staged = 0) AND (records_processed = 0) AND (records_accepted = 0) AND (records_rejected = 0) AND (records_inserted = 0) AND (records_updated = 0) AND (records_unchanged = 0)) OR (((status)::text = 'Running'::text) AND (started_at IS NOT NULL) AND (completed_at IS NULL) AND (duration_seconds IS NULL) AND (error_message IS NULL)) OR (((status)::text = 'Success'::text) AND (started_at IS NOT NULL) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL) AND (error_message IS NULL)) OR (((status)::text = ANY ((ARRAY['Partial'::character varying, 'Failed'::character varying])::text[])) AND (started_at IS NOT NULL) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text)))),
    CONSTRAINT chk_ingestion_batches_extracted_within_size CHECK ((records_extracted <= batch_size)),
    CONSTRAINT chk_ingestion_batches_loaded_balance CHECK ((((records_inserted + records_updated) + records_unchanged) <= records_accepted)),
    CONSTRAINT chk_ingestion_batches_no_self_retry CHECK (((retry_of_batch_id IS NULL) OR (retry_of_batch_id <> batch_id))),
    CONSTRAINT chk_ingestion_batches_number_positive CHECK ((batch_number > 0)),
    CONSTRAINT chk_ingestion_batches_processed_balance CHECK ((records_processed = (records_accepted + records_rejected))),
    CONSTRAINT chk_ingestion_batches_processed_within_staged CHECK ((records_processed <= records_staged)),
    CONSTRAINT chk_ingestion_batches_retry_status CHECK ((((attempt_number = 1) AND (retry_of_batch_id IS NULL)) OR ((attempt_number > 1) AND (retry_of_batch_id IS NOT NULL)))),
    CONSTRAINT chk_ingestion_batches_size_positive CHECK ((batch_size > 0)),
    CONSTRAINT chk_ingestion_batches_source_location CHECK ((btrim(source_location) <> ''::text)),
    CONSTRAINT chk_ingestion_batches_source_name CHECK ((btrim((source_name)::text) <> ''::text)),
    CONSTRAINT chk_ingestion_batches_source_position CHECK (((((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSONL'::character varying])::text[])) AND (source_start_row IS NOT NULL) AND (source_start_row > 0) AND (source_end_row IS NOT NULL) AND (source_end_row >= source_start_row) AND (page_number IS NULL)) OR (((source_type)::text = 'API'::text) AND (source_start_row IS NULL) AND (source_end_row IS NULL) AND (page_number IS NOT NULL) AND (page_number > 0)))),
    CONSTRAINT chk_ingestion_batches_source_type CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[]))),
    CONSTRAINT chk_ingestion_batches_staged_within_extracted CHECK ((records_staged <= records_extracted)),
    CONSTRAINT chk_ingestion_batches_status CHECK (((status)::text = ANY ((ARRAY['Pending'::character varying, 'Running'::character varying, 'Success'::character varying, 'Partial'::character varying, 'Failed'::character varying])::text[]))),
    CONSTRAINT chk_ingestion_batches_success_balance CHECK ((((status)::text <> 'Success'::text) OR ((records_extracted = records_staged) AND (records_staged = records_processed) AND (records_accepted = ((records_inserted + records_updated) + records_unchanged)) AND (((source_type)::text = 'API'::text) OR (records_extracted = ((source_end_row - source_start_row) + 1)))))),
    CONSTRAINT chk_ingestion_batches_updated_after_created CHECK ((updated_at >= created_at))
);

ALTER TABLE audit.ingestion_batches ALTER COLUMN batch_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.ingestion_batches_batch_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.ingestion_batches
    ADD CONSTRAINT pk_ingestion_batches PRIMARY KEY (batch_id);

ALTER TABLE ONLY audit.ingestion_batches
    ADD CONSTRAINT uq_ingestion_batches_run_batch UNIQUE (run_id, batch_id);

ALTER TABLE ONLY audit.ingestion_batches
    ADD CONSTRAINT uq_ingestion_batches_run_batch_attempt UNIQUE (run_id, batch_number, attempt_number);

ALTER TABLE ONLY audit.ingestion_batches
    ADD CONSTRAINT fk_ingestion_batches_retry FOREIGN KEY (retry_of_batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.ingestion_batches
    ADD CONSTRAINT fk_ingestion_batches_run FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT;

COMMENT ON TABLE audit.ingestion_batches IS 'Tracks individual ingestion batches, source positions, processing statistics, execution status and retry history';

-- ============================================================
-- 3. audit.rejected_records
-- ============================================================

CREATE TABLE audit.rejected_records (
    rejection_id bigint NOT NULL,
    batch_id bigint NOT NULL,
    staging_table character varying(100) NOT NULL,
    staging_id bigint NOT NULL,
    record_key text,
    source_name character varying(100) NOT NULL,
    source_type character varying(20) NOT NULL,
    source_location text NOT NULL,
    source_record_number bigint NOT NULL,
    raw_payload text NOT NULL,
    rejection_category character varying(50) NOT NULL,
    rejection_reasons jsonb NOT NULL,
    reason_count integer NOT NULL,
    severity character varying(20) DEFAULT 'Error'::character varying NOT NULL,
    rejected_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    validation_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    status character varying(20) DEFAULT 'Pending'::character varying NOT NULL,
    corrected_payload jsonb,
    correction_notes text,
    corrected_by character varying(100),
    corrected_at timestamp with time zone,
    reprocess_attempts integer DEFAULT 0 NOT NULL,
    reprocess_batch_id bigint,
    last_reprocessed_at timestamp with time zone,
    resolved_at timestamp with time zone,
    resolution_notes text,
    last_error_message text,
    metadata jsonb,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_rejected_records_attempt_balance CHECK ((((reprocess_attempts = 0) AND (reprocess_batch_id IS NULL) AND (last_reprocessed_at IS NULL)) OR ((reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL)))),
    CONSTRAINT chk_rejected_records_attempts_non_negative CHECK ((reprocess_attempts >= 0)),
    CONSTRAINT chk_rejected_records_category CHECK (((rejection_category)::text = ANY ((ARRAY['Missing Value'::character varying, 'Invalid Type'::character varying, 'Invalid Format'::character varying, 'Invalid Range'::character varying, 'Duplicate'::character varying, 'Business Rule'::character varying, 'Referential Integrity'::character varying, 'Calculation Error'::character varying, 'Parsing Error'::character varying, 'Multiple'::character varying])::text[]))),
    CONSTRAINT chk_rejected_records_category_count CHECK (((((rejection_category)::text = 'Multiple'::text) AND (reason_count > 1)) OR (((rejection_category)::text <> 'Multiple'::text) AND (reason_count = 1)))),
    CONSTRAINT chk_rejected_records_corrected_by CHECK (((corrected_by IS NULL) OR (btrim((corrected_by)::text) <> ''::text))),
    CONSTRAINT chk_rejected_records_corrected_payload CHECK (((corrected_payload IS NULL) OR (jsonb_typeof(corrected_payload) = 'object'::text))),
    CONSTRAINT chk_rejected_records_corrected_time CHECK (((corrected_at IS NULL) OR (corrected_at >= rejected_at))),
    CONSTRAINT chk_rejected_records_correction_balance CHECK ((((corrected_payload IS NULL) AND (correction_notes IS NULL) AND (corrected_by IS NULL) AND (corrected_at IS NULL)) OR ((corrected_payload IS NOT NULL) AND (correction_notes IS NOT NULL) AND (corrected_by IS NOT NULL) AND (corrected_at IS NOT NULL)))),
    CONSTRAINT chk_rejected_records_correction_notes CHECK (((correction_notes IS NULL) OR (btrim(correction_notes) <> ''::text))),
    CONSTRAINT chk_rejected_records_distinct_batch CHECK (((reprocess_batch_id IS NULL) OR (reprocess_batch_id <> batch_id))),
    CONSTRAINT chk_rejected_records_lifecycle CHECK (((((status)::text = 'Pending'::text) AND (corrected_payload IS NULL) AND (correction_notes IS NULL) AND (corrected_by IS NULL) AND (corrected_at IS NULL) AND (reprocess_attempts = 0) AND (reprocess_batch_id IS NULL) AND (last_reprocessed_at IS NULL) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL)) OR (((status)::text = 'Corrected'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL) AND ((last_reprocessed_at IS NULL) OR (corrected_at >= last_reprocessed_at))) OR (((status)::text = 'Reprocessing'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL)) OR (((status)::text = 'Resolved'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NOT NULL) AND (resolution_notes IS NOT NULL) AND (btrim(resolution_notes) <> ''::text) AND (last_error_message IS NULL)) OR (((status)::text = 'Failed'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NOT NULL) AND (btrim(last_error_message) <> ''::text)) OR (((status)::text = 'Ignored'::text) AND (resolved_at IS NULL) AND (resolution_notes IS NOT NULL) AND (btrim(resolution_notes) <> ''::text) AND (last_error_message IS NULL)))),
    CONSTRAINT chk_rejected_records_metadata_object CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text))),
    CONSTRAINT chk_rejected_records_reason_count_match CHECK (
CASE
    WHEN (jsonb_typeof(rejection_reasons) = 'array'::text) THEN (reason_count = jsonb_array_length(rejection_reasons))
    ELSE false
END),
    CONSTRAINT chk_rejected_records_reason_count_positive CHECK ((reason_count > 0)),
    CONSTRAINT chk_rejected_records_reasons_array CHECK ((jsonb_typeof(rejection_reasons) = 'array'::text)),
    CONSTRAINT chk_rejected_records_reprocessed_time CHECK (((last_reprocessed_at IS NULL) OR (last_reprocessed_at >= rejected_at))),
    CONSTRAINT chk_rejected_records_resolved_time CHECK (((resolved_at IS NULL) OR ((last_reprocessed_at IS NOT NULL) AND (resolved_at >= last_reprocessed_at)))),
    CONSTRAINT chk_rejected_records_severity CHECK (((severity)::text = ANY ((ARRAY['Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[]))),
    CONSTRAINT chk_rejected_records_source_location CHECK ((btrim(source_location) <> ''::text)),
    CONSTRAINT chk_rejected_records_source_mapping CHECK (((((staging_table)::text = 'staging.customers'::text) AND ((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.products'::text) AND ((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((staging_table)::text = 'staging.orders'::text) AND ((source_name)::text = 'orders'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.order_items'::text) AND ((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.payments'::text) AND ((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text)))),
    CONSTRAINT chk_rejected_records_source_name CHECK ((btrim((source_name)::text) <> ''::text)),
    CONSTRAINT chk_rejected_records_source_record_positive CHECK ((source_record_number > 0)),
    CONSTRAINT chk_rejected_records_source_type CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[]))),
    CONSTRAINT chk_rejected_records_staging_positive CHECK ((staging_id > 0)),
    CONSTRAINT chk_rejected_records_staging_table CHECK (((staging_table)::text = ANY ((ARRAY['staging.customers'::character varying, 'staging.products'::character varying, 'staging.orders'::character varying, 'staging.order_items'::character varying, 'staging.payments'::character varying])::text[]))),
    CONSTRAINT chk_rejected_records_status CHECK (((status)::text = ANY ((ARRAY['Pending'::character varying, 'Corrected'::character varying, 'Reprocessing'::character varying, 'Resolved'::character varying, 'Failed'::character varying, 'Ignored'::character varying])::text[]))),
    CONSTRAINT chk_rejected_records_updated_after_created CHECK ((updated_at >= created_at)),
    CONSTRAINT chk_rejected_records_validation_version CHECK (((validation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))
);

ALTER TABLE audit.rejected_records ALTER COLUMN rejection_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.rejected_records_rejection_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.rejected_records
    ADD CONSTRAINT pk_rejected_records PRIMARY KEY (rejection_id);

ALTER TABLE ONLY audit.rejected_records
    ADD CONSTRAINT uq_rejected_records_batch_staging UNIQUE (batch_id, staging_table, staging_id);

ALTER TABLE ONLY audit.rejected_records
    ADD CONSTRAINT fk_rejected_records_batch FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.rejected_records
    ADD CONSTRAINT fk_rejected_records_reprocess_batch FOREIGN KEY (reprocess_batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT;

COMMENT ON TABLE audit.rejected_records IS 'Tracks rejected source records, validation failures, original payloads, corrections, reprocessing attempts and resolution history.';

-- ============================================================
-- 4. audit.quality_scores
-- ============================================================

CREATE TABLE audit.quality_scores (
    quality_score_id bigint NOT NULL,
    run_id bigint NOT NULL,
    batch_id bigint,
    source_name character varying(100) NOT NULL,
    source_type character varying(20) NOT NULL,
    score_scope character varying(20) NOT NULL,
    evaluation_stage character varying(20) NOT NULL,
    validation_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    scoring_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    total_records bigint NOT NULL,
    records_accepted bigint,
    records_rejected bigint,
    critical_issue_count bigint,
    completeness_evaluated bigint DEFAULT 0 NOT NULL,
    completeness_passed bigint DEFAULT 0 NOT NULL,
    completeness_failed bigint DEFAULT 0 NOT NULL,
    completeness_score numeric(5,2) GENERATED ALWAYS AS (round((((completeness_passed)::numeric * (100)::numeric) / (NULLIF(completeness_evaluated, 0))::numeric), 2)) STORED,
    uniqueness_evaluated bigint DEFAULT 0 NOT NULL,
    uniqueness_passed bigint DEFAULT 0 NOT NULL,
    uniqueness_failed bigint DEFAULT 0 NOT NULL,
    uniqueness_score numeric(5,2) GENERATED ALWAYS AS (round((((uniqueness_passed)::numeric * (100)::numeric) / (NULLIF(uniqueness_evaluated, 0))::numeric), 2)) STORED,
    validity_evaluated bigint DEFAULT 0 NOT NULL,
    validity_passed bigint DEFAULT 0 NOT NULL,
    validity_failed bigint DEFAULT 0 NOT NULL,
    validity_score numeric(5,2) GENERATED ALWAYS AS (round((((validity_passed)::numeric * (100)::numeric) / (NULLIF(validity_evaluated, 0))::numeric), 2)) STORED,
    consistency_evaluated bigint DEFAULT 0 NOT NULL,
    consistency_passed bigint DEFAULT 0 NOT NULL,
    consistency_failed bigint DEFAULT 0 NOT NULL,
    consistency_score numeric(5,2) GENERATED ALWAYS AS (round((((consistency_passed)::numeric * (100)::numeric) / (NULLIF(consistency_evaluated, 0))::numeric), 2)) STORED,
    completeness_weight numeric(5,2) DEFAULT 25.00 NOT NULL,
    uniqueness_weight numeric(5,2) DEFAULT 20.00 NOT NULL,
    validity_weight numeric(5,2) DEFAULT 30.00 NOT NULL,
    consistency_weight numeric(5,2) DEFAULT 25.00 NOT NULL,
    overall_quality_score numeric(5,2) GENERATED ALWAYS AS (round((((((round((((completeness_passed)::numeric * (100)::numeric) / (NULLIF(completeness_evaluated, 0))::numeric), 2) * completeness_weight) + (round((((uniqueness_passed)::numeric * (100)::numeric) / (NULLIF(uniqueness_evaluated, 0))::numeric), 2) * uniqueness_weight)) + (round((((validity_passed)::numeric * (100)::numeric) / (NULLIF(validity_evaluated, 0))::numeric), 2) * validity_weight)) + (round((((consistency_passed)::numeric * (100)::numeric) / (NULLIF(consistency_evaluated, 0))::numeric), 2) * consistency_weight)) / (100)::numeric), 2)) STORED,
    overall_threshold numeric(5,2) DEFAULT 90.00 NOT NULL,
    completeness_threshold numeric(5,2) DEFAULT 90.00 NOT NULL,
    uniqueness_threshold numeric(5,2) DEFAULT 90.00 NOT NULL,
    validity_threshold numeric(5,2) DEFAULT 90.00 NOT NULL,
    consistency_threshold numeric(5,2) DEFAULT 90.00 NOT NULL,
    quality_level character varying(20) NOT NULL,
    quality_gate_status character varying(20) NOT NULL,
    quality_gate_reasons jsonb DEFAULT '[]'::jsonb NOT NULL,
    metadata jsonb,
    evaluated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_quality_scores_accepted_non_negative CHECK (((records_accepted IS NULL) OR (records_accepted >= 0))),
    CONSTRAINT chk_quality_scores_completeness_balance CHECK (((completeness_passed + completeness_failed) = completeness_evaluated)),
    CONSTRAINT chk_quality_scores_completeness_non_negative CHECK (((completeness_evaluated >= 0) AND (completeness_passed >= 0) AND (completeness_failed >= 0))),
    CONSTRAINT chk_quality_scores_completeness_within_total CHECK ((completeness_evaluated <= total_records)),
    CONSTRAINT chk_quality_scores_consistency_balance CHECK (((consistency_passed + consistency_failed) = consistency_evaluated)),
    CONSTRAINT chk_quality_scores_consistency_non_negative CHECK (((consistency_evaluated >= 0) AND (consistency_passed >= 0) AND (consistency_failed >= 0))),
    CONSTRAINT chk_quality_scores_consistency_within_total CHECK ((consistency_evaluated <= total_records)),
    CONSTRAINT chk_quality_scores_critical_non_negative CHECK (((critical_issue_count IS NULL) OR (critical_issue_count >= 0))),
    CONSTRAINT chk_quality_scores_gate_match CHECK (
CASE
    WHEN ((overall_quality_score IS NOT NULL) AND (completeness_score IS NOT NULL) AND (uniqueness_score IS NOT NULL) AND (validity_score IS NOT NULL) AND (consistency_score IS NOT NULL) AND (critical_issue_count IS NOT NULL)) THEN ((((quality_gate_status)::text = 'Passed'::text) AND ((overall_quality_score >= overall_threshold) AND (completeness_score >= completeness_threshold) AND (uniqueness_score >= uniqueness_threshold) AND (validity_score >= validity_threshold) AND (consistency_score >= consistency_threshold) AND (critical_issue_count = 0))) OR (((quality_gate_status)::text = 'Failed'::text) AND (NOT ((overall_quality_score >= overall_threshold) AND (completeness_score >= completeness_threshold) AND (uniqueness_score >= uniqueness_threshold) AND (validity_score >= validity_threshold) AND (consistency_score >= consistency_threshold) AND (critical_issue_count = 0)))))
    ELSE ((quality_gate_status)::text = 'Not Evaluated'::text)
END),
    CONSTRAINT chk_quality_scores_gate_reasons_array CHECK ((jsonb_typeof(quality_gate_reasons) = 'array'::text)),
    CONSTRAINT chk_quality_scores_gate_reasons_balance CHECK (
CASE
    WHEN (jsonb_typeof(quality_gate_reasons) = 'array'::text) THEN ((((quality_gate_status)::text = 'Passed'::text) AND (jsonb_array_length(quality_gate_reasons) = 0)) OR (((quality_gate_status)::text = ANY ((ARRAY['Failed'::character varying, 'Not Evaluated'::character varying])::text[])) AND (jsonb_array_length(quality_gate_reasons) > 0)))
    ELSE false
END),
    CONSTRAINT chk_quality_scores_gate_status CHECK (((quality_gate_status)::text = ANY ((ARRAY['Passed'::character varying, 'Failed'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_level CHECK (((quality_level)::text = ANY ((ARRAY['Excellent'::character varying, 'Good'::character varying, 'Acceptable'::character varying, 'Poor'::character varying, 'Critical'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_level_match CHECK (
CASE
    WHEN (overall_quality_score IS NULL) THEN ((quality_level)::text = 'Not Evaluated'::text)
    ELSE ((((quality_level)::text = 'Excellent'::text) AND (overall_quality_score >= (95)::numeric)) OR (((quality_level)::text = 'Good'::text) AND (overall_quality_score >= (90)::numeric) AND (overall_quality_score < (95)::numeric)) OR (((quality_level)::text = 'Acceptable'::text) AND (overall_quality_score >= (80)::numeric) AND (overall_quality_score < (90)::numeric)) OR (((quality_level)::text = 'Poor'::text) AND (overall_quality_score >= (70)::numeric) AND (overall_quality_score < (80)::numeric)) OR (((quality_level)::text = 'Critical'::text) AND (overall_quality_score < (70)::numeric)))
END),
    CONSTRAINT chk_quality_scores_metadata_object CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text))),
    CONSTRAINT chk_quality_scores_rejected_non_negative CHECK (((records_rejected IS NULL) OR (records_rejected >= 0))),
    CONSTRAINT chk_quality_scores_scope CHECK (((score_scope)::text = ANY ((ARRAY['Batch'::character varying, 'Dataset'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_scope_batch CHECK (((((score_scope)::text = 'Batch'::text) AND (batch_id IS NOT NULL)) OR (((score_scope)::text = 'Dataset'::text) AND (batch_id IS NULL)))),
    CONSTRAINT chk_quality_scores_scoring_version CHECK (((scoring_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text)),
    CONSTRAINT chk_quality_scores_source_mapping CHECK (((((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((source_name)::text = 'orders'::text) AND ((source_type)::text = 'CSV'::text)) OR (((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text)))),
    CONSTRAINT chk_quality_scores_source_name CHECK (((source_name)::text = ANY ((ARRAY['customers'::character varying, 'products'::character varying, 'orders'::character varying, 'order_items'::character varying, 'payments'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_source_type CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_stage CHECK (((evaluation_stage)::text = ANY ((ARRAY['Raw'::character varying, 'Cleaned'::character varying])::text[]))),
    CONSTRAINT chk_quality_scores_stage_balance CHECK (((((evaluation_stage)::text = 'Raw'::text) AND (records_accepted IS NULL) AND (records_rejected IS NULL)) OR (((evaluation_stage)::text = 'Cleaned'::text) AND (records_accepted IS NOT NULL) AND (records_rejected IS NOT NULL) AND ((records_accepted + records_rejected) = total_records)))),
    CONSTRAINT chk_quality_scores_thresholds_range CHECK ((((overall_threshold >= (0)::numeric) AND (overall_threshold <= (100)::numeric)) AND ((completeness_threshold >= (0)::numeric) AND (completeness_threshold <= (100)::numeric)) AND ((uniqueness_threshold >= (0)::numeric) AND (uniqueness_threshold <= (100)::numeric)) AND ((validity_threshold >= (0)::numeric) AND (validity_threshold <= (100)::numeric)) AND ((consistency_threshold >= (0)::numeric) AND (consistency_threshold <= (100)::numeric)))),
    CONSTRAINT chk_quality_scores_total_non_negative CHECK ((total_records >= 0)),
    CONSTRAINT chk_quality_scores_uniqueness_balance CHECK (((uniqueness_passed + uniqueness_failed) = uniqueness_evaluated)),
    CONSTRAINT chk_quality_scores_uniqueness_non_negative CHECK (((uniqueness_evaluated >= 0) AND (uniqueness_passed >= 0) AND (uniqueness_failed >= 0))),
    CONSTRAINT chk_quality_scores_uniqueness_within_total CHECK ((uniqueness_evaluated <= total_records)),
    CONSTRAINT chk_quality_scores_updated_after_created CHECK ((updated_at >= created_at)),
    CONSTRAINT chk_quality_scores_validation_version CHECK (((validation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text)),
    CONSTRAINT chk_quality_scores_validity_balance CHECK (((validity_passed + validity_failed) = validity_evaluated)),
    CONSTRAINT chk_quality_scores_validity_non_negative CHECK (((validity_evaluated >= 0) AND (validity_passed >= 0) AND (validity_failed >= 0))),
    CONSTRAINT chk_quality_scores_validity_within_total CHECK ((validity_evaluated <= total_records)),
    CONSTRAINT chk_quality_scores_weights_balance CHECK (((((completeness_weight + uniqueness_weight) + validity_weight) + consistency_weight) = (100)::numeric)),
    CONSTRAINT chk_quality_scores_weights_range CHECK ((((completeness_weight >= (0)::numeric) AND (completeness_weight <= (100)::numeric)) AND ((uniqueness_weight >= (0)::numeric) AND (uniqueness_weight <= (100)::numeric)) AND ((validity_weight >= (0)::numeric) AND (validity_weight <= (100)::numeric)) AND ((consistency_weight >= (0)::numeric) AND (consistency_weight <= (100)::numeric))))
);

ALTER TABLE audit.quality_scores ALTER COLUMN quality_score_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.quality_scores_quality_score_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.quality_scores
    ADD CONSTRAINT pk_quality_scores PRIMARY KEY (quality_score_id);

ALTER TABLE ONLY audit.quality_scores
    ADD CONSTRAINT fk_quality_scores_run FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.quality_scores
    ADD CONSTRAINT fk_quality_scores_run_batch FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id) ON DELETE RESTRICT;

CREATE UNIQUE INDEX uq_quality_scores_batch_measurement ON audit.quality_scores USING btree (batch_id, evaluation_stage, validation_version, scoring_version) WHERE ((score_scope)::text = 'Batch'::text);

CREATE UNIQUE INDEX uq_quality_scores_dataset_measurement ON audit.quality_scores USING btree (run_id, source_name, evaluation_stage, validation_version, scoring_version) WHERE ((score_scope)::text = 'Dataset'::text);

COMMENT ON TABLE audit.quality_scores IS 'Stores batch-level and dataset-level data quality measurements, dimension scores, weighted quality results, evaluation thresholds and quality gate outcomes before and after data cleaning.';

-- ============================================================
-- 5. audit.reconciliation
-- ============================================================

CREATE TABLE audit.reconciliation (
    reconciliation_id bigint NOT NULL,
    run_id bigint NOT NULL,
    order_id bigint NOT NULL,
    reconciliation_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    order_status character varying(20) NOT NULL,
    currency character varying(3) DEFAULT 'INR'::character varying NOT NULL,
    order_date timestamp with time zone NOT NULL,
    order_updated_at timestamp with time zone NOT NULL,
    order_subtotal numeric(12,2) NOT NULL,
    order_discount_amount numeric(12,2) NOT NULL,
    order_tax_amount numeric(12,2) NOT NULL,
    shipping_charge numeric(10,2) NOT NULL,
    order_total_amount numeric(12,2) NOT NULL,
    items_data_complete boolean DEFAULT false NOT NULL,
    payments_data_complete boolean DEFAULT false NOT NULL,
    refund_validation_complete boolean DEFAULT false NOT NULL,
    item_count bigint,
    items_subtotal numeric(18,2),
    items_discount_amount numeric(18,2),
    items_tax_amount numeric(18,2),
    items_total_amount numeric(18,2),
    expected_order_total numeric(20,2) GENERATED ALWAYS AS ((items_total_amount + shipping_charge)) STORED,
    subtotal_difference numeric(20,2) GENERATED ALWAYS AS ((order_subtotal - items_subtotal)) STORED,
    discount_difference numeric(20,2) GENERATED ALWAYS AS ((order_discount_amount - items_discount_amount)) STORED,
    tax_difference numeric(20,2) GENERATED ALWAYS AS ((order_tax_amount - items_tax_amount)) STORED,
    order_total_difference numeric(20,2) GENERATED ALWAYS AS ((order_total_amount - (items_total_amount + shipping_charge))) STORED,
    payment_count bigint,
    successful_payment_count bigint,
    failed_payment_count bigint,
    pending_payment_count bigint,
    cancelled_payment_count bigint,
    successful_payment_amount numeric(18,2),
    refund_count bigint,
    successful_refund_count bigint,
    failed_refund_count bigint,
    pending_refund_count bigint,
    cancelled_refund_count bigint,
    successful_refund_amount numeric(18,2),
    invalid_refund_count bigint,
    excess_refund_amount numeric(18,2),
    net_payment_amount numeric(20,2) GENERATED ALWAYS AS ((successful_payment_amount - successful_refund_amount)) STORED,
    expected_payment_amount numeric(12,2) GENERATED ALWAYS AS (
CASE
    WHEN ((order_status)::text = ANY ((ARRAY['Cancelled'::character varying, 'Returned'::character varying])::text[])) THEN (0)::numeric
    ELSE order_total_amount
END) STORED NOT NULL,
    payment_difference numeric(20,2) GENERATED ALWAYS AS ((
CASE
    WHEN ((order_status)::text = ANY ((ARRAY['Cancelled'::character varying, 'Returned'::character varying])::text[])) THEN (0)::numeric
    ELSE order_total_amount
END - (successful_payment_amount - successful_refund_amount))) STORED,
    payment_classification character varying(30) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    refund_classification character varying(30) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    item_reconciliation_status character varying(20) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    payment_reconciliation_status character varying(20) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    refund_reconciliation_status character varying(20) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    reconciliation_status character varying(20) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    discrepancy_count integer DEFAULT 0 NOT NULL,
    discrepancy_details jsonb DEFAULT '[]'::jsonb NOT NULL,
    severity character varying(20) DEFAULT 'None'::character varying NOT NULL,
    tolerance_amount numeric(10,2) DEFAULT 0.00 NOT NULL,
    settlement_deadline timestamp with time zone,
    settlement_status character varying(20) DEFAULT 'Not Evaluated'::character varying NOT NULL,
    metadata jsonb,
    reconciliation_notes text,
    reconciled_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_reconciliation_critical_refund CHECK (((((refund_validation_complete AND ((invalid_refund_count > 0) OR (excess_refund_amount > (0)::numeric))) IS NOT TRUE) OR (((refund_reconciliation_status)::text = 'Mismatch'::text) AND ((severity)::text = 'Critical'::text))) AND (((payments_data_complete AND (net_payment_amount < (0)::numeric)) IS NOT TRUE) OR (((payment_reconciliation_status)::text = 'Mismatch'::text) AND ((severity)::text = 'Critical'::text))))),
    CONSTRAINT chk_reconciliation_currency CHECK (((currency)::text = 'INR'::text)),
    CONSTRAINT chk_reconciliation_discrepancy_count CHECK ((discrepancy_count >= 0)),
    CONSTRAINT chk_reconciliation_discrepancy_details CHECK (
CASE
    WHEN (jsonb_typeof(discrepancy_details) = 'array'::text) THEN (discrepancy_count = jsonb_array_length(discrepancy_details))
    ELSE false
END),
    CONSTRAINT chk_reconciliation_discrepancy_status CHECK (((((reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Not Evaluated'::character varying])::text[])) AND (discrepancy_count = 0) AND ((severity)::text = 'None'::text)) OR (((reconciliation_status)::text = 'Mismatch'::text) AND (discrepancy_count > 0) AND ((severity)::text = ANY ((ARRAY['Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[]))))),
    CONSTRAINT chk_reconciliation_empty_items CHECK (((item_count IS NULL) OR (item_count <> 0) OR ((items_subtotal IS NOT NULL) AND (items_subtotal = (0)::numeric) AND (items_discount_amount IS NOT NULL) AND (items_discount_amount = (0)::numeric) AND (items_tax_amount IS NOT NULL) AND (items_tax_amount = (0)::numeric) AND (items_total_amount IS NOT NULL) AND (items_total_amount = (0)::numeric)))),
    CONSTRAINT chk_reconciliation_excess_refund_amount CHECK (((excess_refund_amount IS NULL) OR ((excess_refund_amount >= (0)::numeric) AND (successful_refund_amount IS NOT NULL) AND (excess_refund_amount <= successful_refund_amount)))),
    CONSTRAINT chk_reconciliation_invalid_refund_count CHECK (((invalid_refund_count IS NULL) OR ((invalid_refund_count >= 0) AND (refund_count IS NOT NULL) AND (invalid_refund_count <= refund_count)))),
    CONSTRAINT chk_reconciliation_item_amounts CHECK ((((items_subtotal IS NULL) OR (items_subtotal >= (0)::numeric)) AND ((items_discount_amount IS NULL) OR (items_discount_amount >= (0)::numeric)) AND ((items_tax_amount IS NULL) OR (items_tax_amount >= (0)::numeric)) AND ((items_total_amount IS NULL) OR (items_total_amount >= (0)::numeric)))),
    CONSTRAINT chk_reconciliation_item_count CHECK (((item_count IS NULL) OR (item_count >= 0))),
    CONSTRAINT chk_reconciliation_item_coverage CHECK (((items_data_complete AND (item_count IS NOT NULL) AND (items_subtotal IS NOT NULL) AND (items_discount_amount IS NOT NULL) AND (items_tax_amount IS NOT NULL) AND (items_total_amount IS NOT NULL)) OR ((NOT items_data_complete) AND (item_count IS NULL) AND (items_subtotal IS NULL) AND (items_discount_amount IS NULL) AND (items_tax_amount IS NULL) AND (items_total_amount IS NULL)))),
    CONSTRAINT chk_reconciliation_item_discount CHECK (((items_discount_amount IS NULL) OR (items_subtotal IS NULL) OR (items_discount_amount <= items_subtotal))),
    CONSTRAINT chk_reconciliation_item_formula CHECK (((items_subtotal IS NULL) OR (items_discount_amount IS NULL) OR (items_tax_amount IS NULL) OR (items_total_amount IS NULL) OR (items_total_amount = ((items_subtotal - items_discount_amount) + items_tax_amount)))),
    CONSTRAINT chk_reconciliation_item_status CHECK (((item_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_item_status_match CHECK (
CASE
    WHEN (NOT items_data_complete) THEN ((item_reconciliation_status)::text = 'Not Evaluated'::text)
    WHEN (item_count = 0) THEN ((item_reconciliation_status)::text = 'Mismatch'::text)
    WHEN (item_count > 0) THEN ((((item_reconciliation_status)::text = 'Matched'::text) AND (abs(subtotal_difference) <= tolerance_amount) AND (abs(discount_difference) <= tolerance_amount) AND (abs(tax_difference) <= tolerance_amount) AND (abs(order_total_difference) <= tolerance_amount)) OR (((item_reconciliation_status)::text = 'Mismatch'::text) AND (NOT ((abs(subtotal_difference) <= tolerance_amount) AND (abs(discount_difference) <= tolerance_amount) AND (abs(tax_difference) <= tolerance_amount) AND (abs(order_total_difference) <= tolerance_amount)))))
    ELSE false
END),
    CONSTRAINT chk_reconciliation_metadata CHECK ((((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text)) AND ((reconciliation_notes IS NULL) OR (btrim(reconciliation_notes) <> ''::text)))),
    CONSTRAINT chk_reconciliation_order_amounts CHECK (((order_subtotal >= (0)::numeric) AND (order_discount_amount >= (0)::numeric) AND (order_tax_amount >= (0)::numeric) AND (shipping_charge >= (0)::numeric) AND (order_total_amount >= (0)::numeric))),
    CONSTRAINT chk_reconciliation_order_dates CHECK ((order_updated_at >= order_date)),
    CONSTRAINT chk_reconciliation_order_discount CHECK ((order_discount_amount <= order_subtotal)),
    CONSTRAINT chk_reconciliation_order_formula CHECK ((order_total_amount = (((order_subtotal - order_discount_amount) + order_tax_amount) + shipping_charge))),
    CONSTRAINT chk_reconciliation_order_status CHECK (((order_status)::text = ANY ((ARRAY['Pending'::character varying, 'Confirmed'::character varying, 'Processing'::character varying, 'Shipped'::character varying, 'Delivered'::character varying, 'Cancelled'::character varying, 'Returned'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_overall_status CHECK (((reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_overall_status_match CHECK (
CASE
    WHEN ((('Mismatch'::text = (item_reconciliation_status)::text) OR ('Mismatch'::text = (payment_reconciliation_status)::text)) OR ('Mismatch'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Mismatch'::text)
    WHEN ((('Not Evaluated'::text = (item_reconciliation_status)::text) OR ('Not Evaluated'::text = (payment_reconciliation_status)::text)) OR ('Not Evaluated'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Not Evaluated'::text)
    WHEN ((('Pending'::text = (item_reconciliation_status)::text) OR ('Pending'::text = (payment_reconciliation_status)::text)) OR ('Pending'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Pending'::text)
    ELSE ((reconciliation_status)::text = 'Matched'::text)
END),
    CONSTRAINT chk_reconciliation_payment_amount CHECK (((successful_payment_amount IS NULL) OR (successful_payment_amount >= (0)::numeric))),
    CONSTRAINT chk_reconciliation_payment_amount_balance CHECK (((successful_payment_count IS NULL) OR (successful_payment_amount IS NULL) OR ((successful_payment_count = 0) AND (successful_payment_amount = (0)::numeric)) OR ((successful_payment_count > 0) AND (successful_payment_amount > (0)::numeric)))),
    CONSTRAINT chk_reconciliation_payment_balance CHECK (((payment_count IS NULL) OR (successful_payment_count IS NULL) OR (failed_payment_count IS NULL) OR (pending_payment_count IS NULL) OR (cancelled_payment_count IS NULL) OR (payment_count = (((successful_payment_count + failed_payment_count) + pending_payment_count) + cancelled_payment_count)))),
    CONSTRAINT chk_reconciliation_payment_classification CHECK (((payment_classification)::text = ANY ((ARRAY['Fully Paid'::character varying, 'Partially Paid'::character varying, 'Unpaid'::character varying, 'Overpaid'::character varying, 'No Payment Required'::character varying, 'Refund Outstanding'::character varying, 'Excess Refund'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_payment_counts CHECK ((((payment_count IS NULL) OR (payment_count >= 0)) AND ((successful_payment_count IS NULL) OR (successful_payment_count >= 0)) AND ((failed_payment_count IS NULL) OR (failed_payment_count >= 0)) AND ((pending_payment_count IS NULL) OR (pending_payment_count >= 0)) AND ((cancelled_payment_count IS NULL) OR (cancelled_payment_count >= 0)))),
    CONSTRAINT chk_reconciliation_payment_coverage CHECK (((payments_data_complete AND (payment_count IS NOT NULL) AND (successful_payment_count IS NOT NULL) AND (failed_payment_count IS NOT NULL) AND (pending_payment_count IS NOT NULL) AND (cancelled_payment_count IS NOT NULL) AND (successful_payment_amount IS NOT NULL) AND (refund_count IS NOT NULL) AND (successful_refund_count IS NOT NULL) AND (failed_refund_count IS NOT NULL) AND (pending_refund_count IS NOT NULL) AND (cancelled_refund_count IS NOT NULL) AND (successful_refund_amount IS NOT NULL)) OR ((NOT payments_data_complete) AND (payment_count IS NULL) AND (successful_payment_count IS NULL) AND (failed_payment_count IS NULL) AND (pending_payment_count IS NULL) AND (cancelled_payment_count IS NULL) AND (successful_payment_amount IS NULL) AND (refund_count IS NULL) AND (successful_refund_count IS NULL) AND (failed_refund_count IS NULL) AND (pending_refund_count IS NULL) AND (cancelled_refund_count IS NULL) AND (successful_refund_amount IS NULL)))),
    CONSTRAINT chk_reconciliation_payment_evaluation CHECK (
CASE
    WHEN (NOT payments_data_complete) THEN (((payment_classification)::text = 'Not Evaluated'::text) AND ((payment_reconciliation_status)::text = 'Not Evaluated'::text) AND ((settlement_status)::text = 'Not Evaluated'::text))
    ELSE ((payment_classification)::text <> 'Not Evaluated'::text)
END),
    CONSTRAINT chk_reconciliation_payment_status CHECK (((payment_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_refund_amount CHECK (((successful_refund_amount IS NULL) OR (successful_refund_amount >= (0)::numeric))),
    CONSTRAINT chk_reconciliation_refund_amount_balance CHECK (((successful_refund_count IS NULL) OR (successful_refund_amount IS NULL) OR ((successful_refund_count = 0) AND (successful_refund_amount = (0)::numeric)) OR ((successful_refund_count > 0) AND (successful_refund_amount > (0)::numeric)))),
    CONSTRAINT chk_reconciliation_refund_balance CHECK (((refund_count IS NULL) OR (successful_refund_count IS NULL) OR (failed_refund_count IS NULL) OR (pending_refund_count IS NULL) OR (cancelled_refund_count IS NULL) OR (refund_count = (((successful_refund_count + failed_refund_count) + pending_refund_count) + cancelled_refund_count)))),
    CONSTRAINT chk_reconciliation_refund_classification CHECK (((refund_classification)::text = ANY ((ARRAY['No Refund'::character varying, 'Pending Refund'::character varying, 'Partially Refunded'::character varying, 'Fully Refunded'::character varying, 'Excess Refund'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_refund_counts CHECK ((((refund_count IS NULL) OR (refund_count >= 0)) AND ((successful_refund_count IS NULL) OR (successful_refund_count >= 0)) AND ((failed_refund_count IS NULL) OR (failed_refund_count >= 0)) AND ((pending_refund_count IS NULL) OR (pending_refund_count >= 0)) AND ((cancelled_refund_count IS NULL) OR (cancelled_refund_count >= 0)))),
    CONSTRAINT chk_reconciliation_refund_evaluation CHECK (
CASE
    WHEN (NOT refund_validation_complete) THEN (((refund_classification)::text = 'Not Evaluated'::text) AND ((refund_reconciliation_status)::text = 'Not Evaluated'::text))
    ELSE ((refund_classification)::text <> 'Not Evaluated'::text)
END),
    CONSTRAINT chk_reconciliation_refund_status CHECK (((refund_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_refund_validation_coverage CHECK (((refund_validation_complete AND payments_data_complete AND (invalid_refund_count IS NOT NULL) AND (excess_refund_amount IS NOT NULL)) OR ((NOT refund_validation_complete) AND (invalid_refund_count IS NULL) AND (excess_refund_amount IS NULL)))),
    CONSTRAINT chk_reconciliation_settlement_status CHECK (((settlement_status)::text = ANY ((ARRAY['Settled'::character varying, 'Within Deadline'::character varying, 'Overdue'::character varying, 'Not Applicable'::character varying, 'Not Evaluated'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_severity CHECK (((severity)::text = ANY ((ARRAY['None'::character varying, 'Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[]))),
    CONSTRAINT chk_reconciliation_timestamps CHECK (((updated_at >= created_at) AND (reconciled_at >= order_updated_at))),
    CONSTRAINT chk_reconciliation_tolerance CHECK ((tolerance_amount >= (0)::numeric)),
    CONSTRAINT chk_reconciliation_version CHECK (((reconciliation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))
);

ALTER TABLE audit.reconciliation ALTER COLUMN reconciliation_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.reconciliation_reconciliation_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.reconciliation
    ADD CONSTRAINT pk_reconciliation PRIMARY KEY (reconciliation_id);

ALTER TABLE ONLY audit.reconciliation
    ADD CONSTRAINT uq_reconciliation_measurement UNIQUE (run_id, order_id, reconciliation_version);

ALTER TABLE ONLY audit.reconciliation
    ADD CONSTRAINT fk_reconciliation_order FOREIGN KEY (order_id) REFERENCES core.orders(order_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.reconciliation
    ADD CONSTRAINT fk_reconciliation_run FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT;

COMMENT ON TABLE audit.reconciliation IS 'Stores historical order-level financial reconciliation measurements, order item comparisons, payment and refund summaries, settlement information, financial discrepancies and reconciliation outcomes for each pipeline run.';

-- ============================================================
-- 6. audit.cleaning_audit
-- ============================================================

CREATE TABLE audit.cleaning_audit (
    cleaning_audit_id bigint NOT NULL,
    run_id bigint NOT NULL,
    batch_id bigint NOT NULL,
    staging_table character varying(100) NOT NULL,
    staging_id bigint NOT NULL,
    record_key text,
    source_name character varying(100) NOT NULL,
    source_type character varying(20) NOT NULL,
    source_location text NOT NULL,
    source_record_number bigint NOT NULL,
    field_name character varying(200) NOT NULL,
    operation_sequence integer DEFAULT 1 NOT NULL,
    source_data_type character varying(30) NOT NULL,
    target_data_type character varying(30) NOT NULL,
    original_value jsonb NOT NULL,
    cleaned_value jsonb,
    value_changed boolean GENERATED ALWAYS AS ((((cleaning_status)::text = 'Success'::text) AND (cleaned_value IS NOT NULL) AND (original_value IS DISTINCT FROM cleaned_value))) STORED NOT NULL,
    data_type_changed boolean GENERATED ALWAYS AS ((((cleaning_status)::text = 'Success'::text) AND (cleaned_value IS NOT NULL) AND ((source_data_type)::text IS DISTINCT FROM (target_data_type)::text))) STORED NOT NULL,
    rule_code character varying(100) NOT NULL,
    rule_category character varying(50) NOT NULL,
    rule_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    cleaning_version character varying(30) DEFAULT '1.0.0'::character varying NOT NULL,
    rule_parameters jsonb,
    cleaning_status character varying(20) NOT NULL,
    cleaning_method character varying(20) DEFAULT 'Automatic'::character varying NOT NULL,
    performed_by character varying(100) NOT NULL,
    cleaning_reason text NOT NULL,
    error_message text,
    skip_reason text,
    evidence_reference text,
    original_rejection_id bigint,
    metadata jsonb,
    cleaned_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_cleaning_audit_cleaned_type CHECK (
CASE
    WHEN ((cleaning_status)::text <> 'Success'::text) THEN true
    WHEN (cleaned_value IS NULL) THEN false
    ELSE
    CASE target_data_type
        WHEN 'String'::text THEN (jsonb_typeof(cleaned_value) = 'string'::text)
        WHEN 'Integer'::text THEN
        CASE
            WHEN (jsonb_typeof(cleaned_value) = 'number'::text) THEN (((cleaned_value #>> '{}'::text[]))::numeric = trunc(((cleaned_value #>> '{}'::text[]))::numeric))
            ELSE false
        END
        WHEN 'Decimal'::text THEN (jsonb_typeof(cleaned_value) = 'number'::text)
        WHEN 'Boolean'::text THEN (jsonb_typeof(cleaned_value) = 'boolean'::text)
        WHEN 'Date'::text THEN
        CASE
            WHEN (jsonb_typeof(cleaned_value) = 'string'::text) THEN (((cleaned_value #>> '{}'::text[]) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'::text) AND pg_input_is_valid((cleaned_value #>> '{}'::text[]), 'date'::text))
            ELSE false
        END
        WHEN 'Timestamp'::text THEN
        CASE
            WHEN (jsonb_typeof(cleaned_value) = 'string'::text) THEN (((cleaned_value #>> '{}'::text[]) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$'::text) AND pg_input_is_valid((cleaned_value #>> '{}'::text[]), 'timestamp with time zone'::text))
            ELSE false
        END
        WHEN 'Array'::text THEN (jsonb_typeof(cleaned_value) = 'array'::text)
        WHEN 'Object'::text THEN (jsonb_typeof(cleaned_value) = 'object'::text)
        WHEN 'Null'::text THEN (jsonb_typeof(cleaned_value) = 'null'::text)
        ELSE false
    END
END),
    CONSTRAINT chk_cleaning_audit_cleaning_version CHECK (((cleaning_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text)),
    CONSTRAINT chk_cleaning_audit_derived_evidence CHECK (((NOT (((cleaning_status)::text = 'Success'::text) AND ((rule_category)::text = 'Derived Correction'::text))) OR ((evidence_reference IS NOT NULL) AND (btrim(evidence_reference) <> ''::text)))),
    CONSTRAINT chk_cleaning_audit_error_message CHECK (((error_message IS NULL) OR (btrim(error_message) <> ''::text))),
    CONSTRAINT chk_cleaning_audit_evidence CHECK (((evidence_reference IS NULL) OR (btrim(evidence_reference) <> ''::text))),
    CONSTRAINT chk_cleaning_audit_failed CHECK ((((cleaning_status)::text <> 'Failed'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NULL) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text) AND (skip_reason IS NULL)))),
    CONSTRAINT chk_cleaning_audit_field_name CHECK ((btrim((field_name)::text) <> ''::text)),
    CONSTRAINT chk_cleaning_audit_manual_evidence CHECK (((NOT (((cleaning_status)::text = 'Success'::text) AND (((cleaning_method)::text = 'Manual'::text) OR ((rule_category)::text = 'Manual Correction'::text)))) OR ((evidence_reference IS NOT NULL) AND (btrim(evidence_reference) <> ''::text)))),
    CONSTRAINT chk_cleaning_audit_metadata CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text))),
    CONSTRAINT chk_cleaning_audit_method CHECK (((cleaning_method)::text = ANY ((ARRAY['Automatic'::character varying, 'Manual'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_no_change CHECK ((((cleaning_status)::text <> 'No Change'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (original_value = cleaned_value) AND ((source_data_type)::text = (target_data_type)::text) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NULL)))),
    CONSTRAINT chk_cleaning_audit_original_type CHECK (
CASE source_data_type
    WHEN 'String'::text THEN (jsonb_typeof(original_value) = 'string'::text)
    WHEN 'Integer'::text THEN
    CASE
        WHEN (jsonb_typeof(original_value) = 'number'::text) THEN (((original_value #>> '{}'::text[]))::numeric = trunc(((original_value #>> '{}'::text[]))::numeric))
        ELSE false
    END
    WHEN 'Decimal'::text THEN (jsonb_typeof(original_value) = 'number'::text)
    WHEN 'Boolean'::text THEN (jsonb_typeof(original_value) = 'boolean'::text)
    WHEN 'Date'::text THEN (jsonb_typeof(original_value) = 'string'::text)
    WHEN 'Timestamp'::text THEN (jsonb_typeof(original_value) = 'string'::text)
    WHEN 'Array'::text THEN (jsonb_typeof(original_value) = 'array'::text)
    WHEN 'Object'::text THEN (jsonb_typeof(original_value) = 'object'::text)
    WHEN 'Null'::text THEN (jsonb_typeof(original_value) = 'null'::text)
    ELSE false
END),
    CONSTRAINT chk_cleaning_audit_performed_by CHECK ((btrim((performed_by)::text) <> ''::text)),
    CONSTRAINT chk_cleaning_audit_reason CHECK ((btrim(cleaning_reason) <> ''::text)),
    CONSTRAINT chk_cleaning_audit_rule_category CHECK (((rule_category)::text = ANY ((ARRAY['Whitespace'::character varying, 'Standardization'::character varying, 'Type Conversion'::character varying, 'Format Correction'::character varying, 'Category Mapping'::character varying, 'Missing Value Treatment'::character varying, 'Derived Correction'::character varying, 'Manual Correction'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_rule_code CHECK (((rule_code)::text ~ '^[A-Z][A-Z0-9_]*$'::text)),
    CONSTRAINT chk_cleaning_audit_rule_parameters CHECK (((rule_parameters IS NULL) OR (jsonb_typeof(rule_parameters) = 'object'::text))),
    CONSTRAINT chk_cleaning_audit_rule_version CHECK (((rule_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text)),
    CONSTRAINT chk_cleaning_audit_sequence CHECK ((operation_sequence > 0)),
    CONSTRAINT chk_cleaning_audit_skip_reason CHECK (((skip_reason IS NULL) OR (btrim(skip_reason) <> ''::text))),
    CONSTRAINT chk_cleaning_audit_skipped CHECK ((((cleaning_status)::text <> 'Skipped'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (original_value = cleaned_value) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NOT NULL) AND (btrim(skip_reason) <> ''::text)))),
    CONSTRAINT chk_cleaning_audit_source_data_type CHECK (((source_data_type)::text = ANY ((ARRAY['String'::character varying, 'Integer'::character varying, 'Decimal'::character varying, 'Boolean'::character varying, 'Date'::character varying, 'Timestamp'::character varying, 'Array'::character varying, 'Object'::character varying, 'Null'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_source_location CHECK ((btrim(source_location) <> ''::text)),
    CONSTRAINT chk_cleaning_audit_source_mapping CHECK (((((staging_table)::text = 'staging.customers'::text) AND ((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.products'::text) AND ((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((staging_table)::text = 'staging.orders'::text) AND ((source_name)::text = 'orders'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.order_items'::text) AND ((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.payments'::text) AND ((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text)))),
    CONSTRAINT chk_cleaning_audit_source_name CHECK (((source_name)::text = ANY ((ARRAY['customers'::character varying, 'products'::character varying, 'orders'::character varying, 'order_items'::character varying, 'payments'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_source_record_positive CHECK ((source_record_number > 0)),
    CONSTRAINT chk_cleaning_audit_source_type CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_staging_positive CHECK ((staging_id > 0)),
    CONSTRAINT chk_cleaning_audit_staging_table CHECK (((staging_table)::text = ANY ((ARRAY['staging.customers'::character varying, 'staging.products'::character varying, 'staging.orders'::character varying, 'staging.order_items'::character varying, 'staging.payments'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_status CHECK (((cleaning_status)::text = ANY ((ARRAY['Success'::character varying, 'Failed'::character varying, 'Skipped'::character varying, 'No Change'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_success CHECK ((((cleaning_status)::text <> 'Success'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (value_changed OR data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NULL)))),
    CONSTRAINT chk_cleaning_audit_target_data_type CHECK (((target_data_type)::text = ANY ((ARRAY['String'::character varying, 'Integer'::character varying, 'Decimal'::character varying, 'Boolean'::character varying, 'Date'::character varying, 'Timestamp'::character varying, 'Array'::character varying, 'Object'::character varying, 'Null'::character varying])::text[]))),
    CONSTRAINT chk_cleaning_audit_timestamps CHECK ((created_at >= cleaned_at))
);

ALTER TABLE audit.cleaning_audit ALTER COLUMN cleaning_audit_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME audit.cleaning_audit_cleaning_audit_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE ONLY audit.cleaning_audit
    ADD CONSTRAINT pk_cleaning_audit PRIMARY KEY (cleaning_audit_id);

ALTER TABLE ONLY audit.cleaning_audit
    ADD CONSTRAINT uq_cleaning_audit_operation UNIQUE (run_id, batch_id, staging_table, staging_id, field_name, operation_sequence);

ALTER TABLE ONLY audit.cleaning_audit
    ADD CONSTRAINT fk_cleaning_audit_batch FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.cleaning_audit
    ADD CONSTRAINT fk_cleaning_audit_rejection FOREIGN KEY (original_rejection_id) REFERENCES audit.rejected_records(rejection_id) ON DELETE RESTRICT;

ALTER TABLE ONLY audit.cleaning_audit
    ADD CONSTRAINT fk_cleaning_audit_run FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT;

COMMENT ON TABLE audit.cleaning_audit IS 'Stores historical field-level data cleaning operations,
    original and cleaned JSONB values, logical data type
    changes, cleaning rules, operation sequences, source
    lineage, manual corrections, reprocessing references
    and cleaning outcomes for each pipeline run.
    Intended to be append-only.';

COMMENT ON COLUMN audit.cleaning_audit.operation_sequence IS 'Sequential cleaning operation number for a particular
    field within a source record and ingestion batch.';

COMMENT ON COLUMN audit.cleaning_audit.source_data_type IS 'Logical data type of the original value.';

COMMENT ON COLUMN audit.cleaning_audit.target_data_type IS 'Intended logical target data type. Failed and skipped
    operations may not achieve this target data type.';

COMMENT ON COLUMN audit.cleaning_audit.original_value IS 'Original JSONB value before cleaning. JSON null is
    permitted, but SQL NULL is prohibited.';

COMMENT ON COLUMN audit.cleaning_audit.cleaned_value IS 'Result of the cleaning operation. SQL NULL represents
    a failed operation without a resulting value.';

COMMENT ON COLUMN audit.cleaning_audit.value_changed IS 'Automatically indicates whether a successful cleaning
    operation changed the JSONB value.';

COMMENT ON COLUMN audit.cleaning_audit.data_type_changed IS 'Automatically indicates whether a successful cleaning
    operation changed the logical data type.';

COMMENT ON COLUMN audit.cleaning_audit.original_rejection_id IS 'Optional reference to a previously rejected record
    associated with a reprocessing operation.';

COMMIT;
