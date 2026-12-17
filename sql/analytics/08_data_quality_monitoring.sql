
-- ============================================================
-- Exercise 126: Data Quality Monitoring
-- E-commerce Data Engineering Pipeline
-- ============================================================

BEGIN TRANSACTION READ ONLY;

-- Q1: Overall data quality dashboard
-- Keep different runs, scopes and stages separate.

SELECT
    run_id,
    score_scope,
    evaluation_stage,
    COUNT(*) AS quality_evaluations,
    COUNT(overall_quality_score) AS evaluated_scores,
    ROUND(AVG(overall_quality_score), 2) AS avg_quality_score,
    MIN(overall_quality_score) AS minimum_score,
    MAX(overall_quality_score) AS maximum_score,
    COUNT(*) FILTER (
        WHERE quality_gate_status = 'Passed'
    ) AS passed_gates,
    COUNT(*) FILTER (
        WHERE quality_gate_status = 'Failed'
    ) AS failed_gates,
    COUNT(*) FILTER (
        WHERE quality_gate_status = 'Not Evaluated'
    ) AS unevaluated_gates,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE quality_gate_status = 'Passed'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE quality_gate_status IN ('Passed', 'Failed')
            ), 0
        ), 2
    ) AS evaluated_gate_pass_rate
FROM audit.quality_scores
GROUP BY run_id, score_scope, evaluation_stage
ORDER BY run_id, score_scope, evaluation_stage;


-- Q2: Source-wise raw versus cleaned quality comparison
-- Use the latest dataset evaluation for each version and stage.

WITH ranked_scores AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY
                run_id,
                source_name,
                validation_version,
                scoring_version,
                evaluation_stage
            ORDER BY evaluated_at DESC, quality_score_id DESC
        ) AS rn
    FROM audit.quality_scores
    WHERE score_scope = 'Dataset'
),
source_scores AS (
    SELECT
        run_id,
        source_name,
        validation_version,
        scoring_version,
        MAX(overall_quality_score) FILTER (
            WHERE evaluation_stage = 'Raw'
        ) AS raw_quality_score,
        MAX(overall_quality_score) FILTER (
            WHERE evaluation_stage = 'Cleaned'
        ) AS cleaned_quality_score,
        MAX(total_records) FILTER (
            WHERE evaluation_stage = 'Cleaned'
        ) AS cleaned_records,
        MAX(records_accepted) FILTER (
            WHERE evaluation_stage = 'Cleaned'
        ) AS accepted_records,
        MAX(records_rejected) FILTER (
            WHERE evaluation_stage = 'Cleaned'
        ) AS rejected_records,
        MAX(quality_gate_status) FILTER (
            WHERE evaluation_stage = 'Cleaned'
        ) AS cleaned_gate_status
    FROM ranked_scores
    WHERE rn = 1
    GROUP BY
        run_id,
        source_name,
        validation_version,
        scoring_version
)
SELECT
    *,
    ROUND(
        cleaned_quality_score - raw_quality_score, 2
    ) AS improvement_percentage_points,
    ROUND(
        100.0 * accepted_records
        / NULLIF(cleaned_records, 0), 2
    ) AS acceptance_rate,
    ROUND(
        100.0 * rejected_records
        / NULLIF(cleaned_records, 0), 2
    ) AS rejection_rate
FROM source_scores
ORDER BY run_id, source_name;


-- Q3: Weighted data quality dimension comparison
-- Weight using actual evaluated record counts.

SELECT
    q.run_id,
    q.source_name,
    q.evaluation_stage,
    q.validation_version,
    q.scoring_version,
    d.dimension,
    SUM(d.evaluated) AS evaluated_records,
    SUM(d.passed) AS passed_records,
    SUM(d.failed) AS failed_records,
    ROUND(
        100.0 * SUM(d.passed)
        / NULLIF(SUM(d.evaluated), 0), 2
    ) AS dimension_score
FROM audit.quality_scores q
CROSS JOIN LATERAL (
    VALUES
        (
            'Completeness',
            q.completeness_evaluated,
            q.completeness_passed,
            q.completeness_failed
        ),
        (
            'Uniqueness',
            q.uniqueness_evaluated,
            q.uniqueness_passed,
            q.uniqueness_failed
        ),
        (
            'Validity',
            q.validity_evaluated,
            q.validity_passed,
            q.validity_failed
        ),
        (
            'Consistency',
            q.consistency_evaluated,
            q.consistency_passed,
            q.consistency_failed
        )
) AS d(dimension, evaluated, passed, failed)
WHERE q.score_scope = 'Dataset'
GROUP BY
    q.run_id,
    q.source_name,
    q.evaluation_stage,
    q.validation_version,
    q.scoring_version,
    d.dimension
ORDER BY
    q.run_id,
    q.source_name,
    q.evaluation_stage,
    d.dimension;


-- Q4: Source-wise rejected record monitoring

SELECT
    source_name,
    source_type,
    COUNT(*) AS rejection_entries,
    COUNT(*) FILTER (
        WHERE status = 'Pending'
    ) AS pending_records,
    COUNT(*) FILTER (
        WHERE status = 'Corrected'
    ) AS corrected_records,
    COUNT(*) FILTER (
        WHERE status = 'Reprocessing'
    ) AS reprocessing_records,
    COUNT(*) FILTER (
        WHERE status = 'Resolved'
    ) AS resolved_records,
    COUNT(*) FILTER (
        WHERE status = 'Failed'
    ) AS failed_records,
    COUNT(*) FILTER (
        WHERE status = 'Ignored'
    ) AS ignored_records,
    COUNT(*) FILTER (
        WHERE status NOT IN ('Resolved', 'Ignored')
    ) AS open_rejections,
    COUNT(*) FILTER (
        WHERE severity = 'Critical'
    ) AS critical_rejections,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'Resolved'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS resolution_rate
FROM audit.rejected_records
GROUP BY source_name, source_type
ORDER BY rejection_entries DESC;


-- Q5: Rejection categories and severity distribution

SELECT
    source_name,
    rejection_category,
    severity,
    COUNT(*) AS rejection_entries,
    SUM(reason_count) AS recorded_reasons,
    COUNT(*) FILTER (
        WHERE status NOT IN ('Resolved', 'Ignored')
    ) AS open_rejections,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(
            SUM(COUNT(*)) OVER (
                PARTITION BY source_name
            ), 0
        ), 2
    ) AS source_rejection_share
FROM audit.rejected_records
GROUP BY
    source_name,
    rejection_category,
    severity
ORDER BY
    source_name,
    rejection_entries DESC;


-- Q6: Reprocessing and rejection lifecycle

SELECT
    source_name,
    COUNT(*) AS total_rejection_entries,
    COUNT(*) FILTER (
        WHERE corrected_at IS NOT NULL
    ) AS ever_corrected,
    COUNT(*) FILTER (
        WHERE reprocess_attempts > 0
    ) AS attempted_reprocessing,
    SUM(reprocess_attempts) AS total_reprocess_attempts,
    COUNT(*) FILTER (
        WHERE status = 'Resolved'
    ) AS resolved_records,
    COUNT(*) FILTER (
        WHERE status = 'Ignored'
    ) AS ignored_records,
    COUNT(*) FILTER (
        WHERE status = 'Failed'
    ) AS currently_failed,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'Resolved'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE reprocess_attempts > 0
            ), 0
        ), 2
    ) AS attempted_record_resolution_rate,
    ROUND(
        AVG(
            EXTRACT(
                EPOCH FROM resolved_at - rejected_at
            ) / 3600.0
        ) FILTER (
            WHERE status = 'Resolved'
        ), 2
    ) AS avg_resolution_hours
FROM audit.rejected_records
GROUP BY source_name
ORDER BY source_name;


-- Q7: Cleaning operation effectiveness
-- Counts represent field-level operations, not unique records.

SELECT
    source_name,
    rule_category,
    COUNT(*) AS total_operations,
    COUNT(*) FILTER (
        WHERE cleaning_status = 'Success'
    ) AS successful_operations,
    COUNT(*) FILTER (
        WHERE cleaning_status = 'Failed'
    ) AS failed_operations,
    COUNT(*) FILTER (
        WHERE cleaning_status = 'Skipped'
    ) AS skipped_operations,
    COUNT(*) FILTER (
        WHERE cleaning_status = 'No Change'
    ) AS no_change_operations,
    COUNT(*) FILTER (
        WHERE value_changed
    ) AS value_changes,
    COUNT(*) FILTER (
        WHERE data_type_changed
    ) AS data_type_changes,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE cleaning_status = 'Success'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE cleaning_status IN ('Success', 'Failed')
            ), 0
        ), 2
    ) AS attempted_operation_success_rate
FROM audit.cleaning_audit
GROUP BY source_name, rule_category
ORDER BY source_name, total_operations DESC;


-- Q8: Financial reconciliation monitoring
-- Preserve historical run and version boundaries.

SELECT
    run_id,
    reconciliation_version,
    order_status,
    COUNT(*) AS reconciliation_entries,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(*) FILTER (
        WHERE reconciliation_status = 'Matched'
    ) AS matched_orders,
    COUNT(*) FILTER (
        WHERE reconciliation_status = 'Mismatch'
    ) AS mismatched_orders,
    COUNT(*) FILTER (
        WHERE reconciliation_status = 'Pending'
    ) AS pending_orders,
    COUNT(*) FILTER (
        WHERE reconciliation_status = 'Not Evaluated'
    ) AS unevaluated_orders,
    COUNT(*) FILTER (
        WHERE severity = 'Critical'
    ) AS critical_orders,
    COUNT(*) FILTER (
        WHERE items_data_complete
    ) AS item_coverage,
    COUNT(*) FILTER (
        WHERE payments_data_complete
    ) AS payment_coverage,
    COUNT(*) FILTER (
        WHERE refund_validation_complete
    ) AS refund_validation_coverage,
    COUNT(*) FILTER (
        WHERE settlement_status = 'Overdue'
    ) AS recorded_overdue_settlements,
    SUM(discrepancy_count) AS total_discrepancies,
    ROUND(SUM(ABS(order_total_difference)), 2)
        AS absolute_order_difference,
    ROUND(SUM(ABS(payment_difference)), 2)
        AS absolute_payment_difference,
    ROUND(SUM(excess_refund_amount), 2)
        AS excess_refund_amount,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reconciliation_status = 'Matched'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS overall_match_rate
FROM audit.reconciliation
GROUP BY
    run_id,
    reconciliation_version,
    order_status
ORDER BY
    run_id,
    reconciliation_version,
    order_status;

COMMIT;
