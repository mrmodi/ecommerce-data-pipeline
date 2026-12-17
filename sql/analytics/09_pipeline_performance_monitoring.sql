
-- ============================================================
-- Exercise 127: Pipeline Performance Monitoring
-- E-commerce Data Engineering Pipeline
-- ============================================================

BEGIN TRANSACTION READ ONLY;

-- Q1: Complete pipeline execution history

SELECT
    run_id,
    pipeline_name,
    load_type,
    status,
    started_at,
    completed_at,
    duration_seconds,
    ROUND(duration_seconds / 60.0, 4)
        AS elapsed_minutes,
    records_extracted,
    records_staged,
    records_processed,
    records_accepted,
    records_rejected,
    records_inserted,
    records_updated,
    records_unchanged,
    total_batches,
    successful_batches,
    failed_batches,
    CASE
        WHEN status = 'Success'
        THEN ROUND(
            records_processed::numeric
            / NULLIF(duration_seconds, 0), 4
        )
    END AS elapsed_records_per_second,
    error_message
FROM audit.pipeline_runs
ORDER BY run_id;


-- Q2: Pipeline execution reliability

SELECT
    load_type,
    COUNT(*) AS total_runs,
    COUNT(*) FILTER (
        WHERE status = 'Success'
    ) AS successful_runs,
    COUNT(*) FILTER (
        WHERE status = 'Failed'
    ) AS failed_runs,
    COUNT(*) FILTER (
        WHERE status = 'Partial'
    ) AS partial_runs,
    COUNT(*) FILTER (
        WHERE status = 'Running'
    ) AS running_runs,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'Success'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE status <> 'Running'
            ), 0
        ), 2
    ) AS completed_run_success_rate,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'Failed'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE status <> 'Running'
            ), 0
        ), 2
    ) AS completed_run_failure_rate
FROM audit.pipeline_runs
GROUP BY load_type
ORDER BY load_type;


-- Q3: Full, incremental and reprocess performance
-- Historical elapsed time, not active processing time.

SELECT
    load_type,
    COUNT(*) AS successful_runs,
    SUM(records_processed) AS processed_records,
    SUM(records_accepted) AS accepted_records,
    SUM(records_rejected) AS rejected_records,
    SUM(records_inserted) AS inserted_records,
    SUM(records_updated) AS updated_records,
    SUM(records_unchanged) AS unchanged_records,
    ROUND(SUM(duration_seconds), 4)
        AS cumulative_run_elapsed_seconds,
    ROUND(AVG(duration_seconds), 4)
        AS avg_run_elapsed_seconds,
    MIN(duration_seconds) AS minimum_elapsed_seconds,
    MAX(duration_seconds) AS maximum_elapsed_seconds,
    ROUND(
        SUM(records_processed)::numeric
        / NULLIF(SUM(duration_seconds), 0), 4
    ) AS records_per_cumulative_run_second,
    ROUND(
        100.0 * SUM(records_accepted)
        / NULLIF(SUM(records_processed), 0), 2
    ) AS acceptance_rate
FROM audit.pipeline_runs
WHERE status = 'Success'
    AND duration_seconds IS NOT NULL
GROUP BY load_type
ORDER BY load_type;


-- Q4: Source-wise batch monitoring
-- Batch durations may overlap and are not active timings.

SELECT
    b.run_id,
    p.load_type,
    b.source_name,
    b.source_type,
    COUNT(*) AS batch_attempts,
    COUNT(*) FILTER (
        WHERE b.status = 'Success'
    ) AS successful_batches,
    COUNT(*) FILTER (
        WHERE b.status = 'Failed'
    ) AS failed_batches,
    COUNT(*) FILTER (
        WHERE b.status = 'Partial'
    ) AS partial_batches,
    COUNT(*) FILTER (
        WHERE b.status IN ('Pending', 'Running')
    ) AS unfinished_batches,
    SUM(b.records_processed) AS processed_attempt_records,
    SUM(b.records_accepted) AS accepted_attempt_records,
    SUM(b.records_rejected) AS rejected_attempt_records,
    COUNT(b.duration_seconds) AS timed_batches,
    ROUND(SUM(b.duration_seconds), 4)
        AS cumulative_batch_lifecycle_seconds,
    COUNT(DISTINCT b.completed_at)
        AS distinct_completion_timestamps,
    MIN(b.started_at) AS earliest_batch_start,
    MAX(b.completed_at) AS latest_batch_completion,
    CASE
        WHEN COUNT(*) > 1
            AND COUNT(b.completed_at) = COUNT(*)
            AND COUNT(DISTINCT b.completed_at) = 1
        THEN 'Shared completion timestamp'
        ELSE 'Active processing time not established'
    END AS timing_interpretation,
    NULL::numeric AS active_processing_throughput,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE b.status = 'Success'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS batch_attempt_success_rate
FROM audit.ingestion_batches b
JOIN audit.pipeline_runs p
    ON b.run_id = p.run_id
GROUP BY
    b.run_id,
    p.load_type,
    b.source_name,
    b.source_type
ORDER BY b.run_id, b.source_name;


-- Q5: Failure and retry monitoring

WITH retry_summary AS (
    SELECT
        retry_of_batch_id,
        COUNT(*) AS direct_retry_attempts,
        COUNT(*) FILTER (
            WHERE status = 'Success'
        ) AS successful_direct_retries,
        MAX(completed_at) FILTER (
            WHERE status = 'Success'
        ) AS latest_successful_retry
    FROM audit.ingestion_batches
    WHERE retry_of_batch_id IS NOT NULL
    GROUP BY retry_of_batch_id
)
SELECT
    b.run_id,
    b.batch_id,
    b.batch_number,
    b.source_name,
    b.status,
    b.attempt_number,
    b.retry_of_batch_id,
    b.duration_seconds,
    b.records_processed,
    b.records_inserted,
    b.records_updated,
    b.error_message,
    COALESCE(r.direct_retry_attempts, 0)
        AS direct_retry_attempts,
    COALESCE(r.successful_direct_retries, 0)
        AS successful_direct_retries,
    r.latest_successful_retry,
    CASE
        WHEN b.status = 'Success'
            AND b.retry_of_batch_id IS NOT NULL
        THEN 'Successful linked retry'
        WHEN r.successful_direct_retries > 0
        THEN 'Recovered by direct retry'
        WHEN b.status IN ('Failed', 'Partial')
        THEN 'No successful direct retry recorded'
        ELSE 'Retry not completed'
    END AS recovery_status
FROM audit.ingestion_batches b
LEFT JOIN retry_summary r
    ON b.batch_id = r.retry_of_batch_id
WHERE b.status IN ('Failed', 'Partial')
    OR b.retry_of_batch_id IS NOT NULL
ORDER BY b.run_id, b.batch_id;


-- Q6: Incremental loading and idempotency monitoring

SELECT
    run_id,
    load_type,
    status,
    records_processed,
    records_accepted,
    records_rejected,
    records_inserted,
    records_updated,
    records_unchanged,
    records_inserted + records_updated
        AS changed_core_records,
    ROUND(
        100.0 * records_unchanged
        / NULLIF(records_accepted, 0), 2
    ) AS unchanged_record_rate,
    CASE
        WHEN status <> 'Success'
        THEN 'Execution unsuccessful'
        WHEN records_accepted = 0
        THEN 'No accepted records'
        WHEN records_inserted = 0
            AND records_updated = 0
            AND records_unchanged = records_accepted
        THEN 'No-change replay observed'
        ELSE 'Data changes recorded'
    END AS observed_load_behavior,
    duration_seconds
FROM audit.pipeline_runs
WHERE load_type IN ('Incremental', 'Reprocess')
ORDER BY run_id;


-- Q7: Operational health dashboard

WITH run_metrics AS (
    SELECT
        COUNT(*) AS total_runs,
        COUNT(*) FILTER (
            WHERE status = 'Success'
        ) AS successful_runs,
        COUNT(*) FILTER (
            WHERE status = 'Failed'
        ) AS failed_runs,
        COUNT(*) FILTER (
            WHERE status = 'Partial'
        ) AS partial_runs,
        COUNT(*) FILTER (
            WHERE status = 'Running'
        ) AS running_runs,
        MAX(completed_at) FILTER (
            WHERE status = 'Success'
        ) AS last_successful_run
    FROM audit.pipeline_runs
),
batch_metrics AS (
    SELECT
        COUNT(*) AS total_batch_attempts,
        COUNT(*) FILTER (
            WHERE status = 'Success'
        ) AS successful_batch_attempts,
        COUNT(*) FILTER (
            WHERE status = 'Failed'
        ) AS failed_batch_attempts,
        COUNT(*) FILTER (
            WHERE status = 'Partial'
        ) AS partial_batch_attempts,
        COUNT(*) FILTER (
            WHERE status IN ('Pending', 'Running')
        ) AS unfinished_batch_attempts
    FROM audit.ingestion_batches
),
rejection_metrics AS (
    SELECT
        COUNT(*) FILTER (
            WHERE status NOT IN ('Resolved', 'Ignored')
        ) AS open_rejections,
        COUNT(*) FILTER (
            WHERE status = 'Resolved'
        ) AS resolved_rejections,
        COUNT(*) FILTER (
            WHERE status = 'Ignored'
        ) AS ignored_rejections,
        COUNT(*) FILTER (
            WHERE severity = 'Critical'
                AND status NOT IN ('Resolved', 'Ignored')
        ) AS open_critical_rejections
    FROM audit.rejected_records
),
watermark_metrics AS (
    SELECT
        COUNT(*) AS configured_watermarks,
        COUNT(*) FILTER (
            WHERE p.status = 'Success'
        ) AS watermarks_linked_to_success,
        MAX(w.updated_at) AS latest_watermark_update
    FROM audit.incremental_watermarks w
    LEFT JOIN audit.pipeline_runs p
        ON w.last_successful_run_id = p.run_id
)
SELECT
    CURRENT_TIMESTAMP AS monitored_at,
    r.*,
    b.*,
    j.*,
    w.*,
    ROUND(
        pg_database_size(current_database())::numeric
        / POWER(1024::numeric, 3), 4
    ) AS database_size_gib,
    CASE
        WHEN j.open_critical_rejections > 0
        THEN 'Critical rejection review required'
        WHEN r.running_runs > 0
            OR b.unfinished_batch_attempts > 0
        THEN 'Execution in progress or unfinished'
        WHEN j.open_rejections > 0
        THEN 'Open rejection review required'
        ELSE 'No open rejection alerts'
    END AS monitoring_alert
FROM run_metrics r
CROSS JOIN batch_metrics b
CROSS JOIN rejection_metrics j
CROSS JOIN watermark_metrics w;

COMMIT;
