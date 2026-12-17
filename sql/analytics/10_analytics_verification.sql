
-- ============================================================
-- PACKAGE 9A: BUSINESS ANALYTICS VERIFICATION
-- Exercises 119-122
-- ============================================================

WITH order_summary AS (

    SELECT
        COUNT(*) AS total_orders,

        COUNT(*) FILTER (
            WHERE order_status = 'Delivered'
        ) AS delivered_orders,

        COUNT(*) FILTER (
            WHERE total_amount <>
                subtotal
                - discount_amount
                + tax_amount
                + shipping_charge
        ) AS invalid_order_formulas,

        COALESCE(
            SUM(subtotal - discount_amount) FILTER (
                WHERE order_status = 'Delivered'
            ),
            0
        ) AS delivered_merchandise_sales

    FROM core.orders

),

customer_order_counts AS (

    SELECT
        c.customer_id,

        COUNT(o.order_id)
            AS delivered_orders

    FROM core.customers c

    LEFT JOIN core.orders o
        ON c.customer_id = o.customer_id
        AND o.order_status = 'Delivered'

    GROUP BY c.customer_id

),

customer_summary AS (

    SELECT
        COUNT(*) AS total_customers,

        COUNT(*) FILTER (
            WHERE delivered_orders = 0
        ) AS no_delivered_orders,

        COUNT(*) FILTER (
            WHERE delivered_orders = 1
        ) AS one_time_customers,

        COUNT(*) FILTER (
            WHERE delivered_orders >= 2
        ) AS repeat_customers,

        COALESCE(SUM(delivered_orders), 0)
            AS delivered_orders

    FROM customer_order_counts

),

item_summary AS (

    SELECT
        COUNT(*) AS total_items,

        COUNT(*) FILTER (
            WHERE total_amount <>
                subtotal - discount_amount + tax_amount
        ) AS invalid_item_formulas

    FROM core.order_items

),

product_sales AS (

    SELECT
        oi.product_id,

        SUM(oi.quantity)
            AS units_sold,

        SUM(oi.subtotal - oi.discount_amount)
            AS net_merchandise_sales

    FROM core.order_items oi

    JOIN core.orders o
        ON oi.order_id = o.order_id

    WHERE o.order_status = 'Delivered'

    GROUP BY oi.product_id

),

product_summary AS (

    SELECT
        COUNT(*) AS total_products,

        COUNT(*) FILTER (
            WHERE s.product_id IS NOT NULL
        ) AS products_with_sales,

        COUNT(*) FILTER (
            WHERE s.product_id IS NULL
        ) AS products_without_sales

    FROM core.products p

    LEFT JOIN product_sales s
        ON p.product_id = s.product_id

),

category_sales AS (

    SELECT
        p.category,

        SUM(s.net_merchandise_sales)
            AS net_merchandise_sales,

        SUM(s.units_sold)
            AS units_sold

    FROM product_sales s

    JOIN core.products p
        ON s.product_id = p.product_id

    GROUP BY p.category

),

payment_summary AS (

    SELECT
        COUNT(*) AS total_transactions,

        COUNT(*) FILTER (
            WHERE payment_amount <= 0
        ) AS invalid_payment_amounts,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE payment_status = 'Success'
                    AND transaction_type = 'Payment'
            ),
            0
        ) AS successful_payments,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE payment_status = 'Success'
                    AND transaction_type = 'Refund'
            ),
            0
        ) AS successful_refunds

    FROM core.payments

),

customer_payment_summary AS (

    SELECT
        o.customer_id,

        SUM(
            CASE
                WHEN p.transaction_type = 'Payment'
                    THEN p.payment_amount
                WHEN p.transaction_type = 'Refund'
                    THEN -p.payment_amount
                ELSE 0
            END
        ) AS net_spending

    FROM core.payments p

    JOIN core.orders o
        ON p.order_id = o.order_id

    WHERE p.payment_status = 'Success'

    GROUP BY o.customer_id

),

monthly_sales AS (

    SELECT
        DATE_TRUNC('month', order_date)::date
            AS sales_month,

        COUNT(*) AS delivered_orders,

        SUM(subtotal - discount_amount)
            AS net_merchandise_sales

    FROM core.orders

    WHERE order_status = 'Delivered'

    GROUP BY DATE_TRUNC('month', order_date)::date

),

checks AS (

    SELECT
        1 AS check_id,

        'Core order count preserved' AS check_name,

        total_orders = 1966457 AS passed

    FROM order_summary

    UNION ALL

    SELECT
        2,
        'Delivered order count verified',
        delivered_orders = 1474896

    FROM order_summary

    UNION ALL

    SELECT
        3,
        'Order financial formulas valid',
        invalid_order_formulas = 0

    FROM order_summary

    UNION ALL

    SELECT
        4,
        'Core customer count preserved',
        total_customers = 496969

    FROM customer_summary

    UNION ALL

    SELECT
        5,
        'Customer frequency accounting valid',

        total_customers =
            no_delivered_orders
            + one_time_customers
            + repeat_customers

    FROM customer_summary

    UNION ALL

    SELECT
        6,
        'Customer delivered order totals match',

        c.delivered_orders = o.delivered_orders

    FROM customer_summary c

    CROSS JOIN order_summary o

    UNION ALL

    SELECT
        7,
        'Core product count preserved',
        total_products = 98752

    FROM product_summary

    UNION ALL

    SELECT
        8,
        'Product sales coverage accounting valid',

        total_products =
            products_with_sales
            + products_without_sales

    FROM product_summary

    UNION ALL

    SELECT
        9,
        'Core order item count preserved',
        total_items = 4806314

    FROM item_summary

    UNION ALL

    SELECT
        10,
        'Order item financial formulas valid',
        invalid_item_formulas = 0

    FROM item_summary

    UNION ALL

    SELECT
        11,
        'Product and category sales totals match',

        (
            SELECT COALESCE(
                SUM(net_merchandise_sales), 0
            )
            FROM product_sales
        )
        =
        (
            SELECT COALESCE(
                SUM(net_merchandise_sales), 0
            )
            FROM category_sales
        )

    UNION ALL

    SELECT
        12,
        'Core payment count preserved',
        total_transactions = 2329619

    FROM payment_summary

    UNION ALL

    SELECT
        13,
        'Customer spending matches net collections',

        successful_payments - successful_refunds
        =
        (
            SELECT COALESCE(SUM(net_spending), 0)
            FROM customer_payment_summary
        )

    FROM payment_summary

    UNION ALL

    SELECT
        14,
        'Monthly delivered order totals match',

        delivered_orders
        =
        (
            SELECT COALESCE(SUM(delivered_orders), 0)
            FROM monthly_sales
        )

    FROM order_summary

    UNION ALL

    SELECT
        15,
        'Monthly merchandise sales totals match',

        delivered_merchandise_sales
        =
        (
            SELECT COALESCE(
                SUM(net_merchandise_sales), 0
            )
            FROM monthly_sales
        )

    FROM order_summary

)

SELECT
    check_id,

    check_name,

    CASE
        WHEN passed THEN 'PASS'
        ELSE 'FAIL'
    END AS verification_status,

    COUNT(*) FILTER (
        WHERE passed
    ) OVER () AS passed_checks,

    COUNT(*) OVER () AS total_checks

FROM checks

ORDER BY check_id;


-- ============================================================
-- PACKAGE 9B: BUSINESS ANALYTICS VERIFICATION
-- Exercises 123-125
-- Checks 16-35
-- ============================================================

WITH transaction_summary AS (

    SELECT
        COUNT(*) AS total_transactions,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
        ) AS payment_attempts,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
        ) AS refund_attempts,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Success'
        ) AS successful_payments,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Failed'
        ) AS failed_payments,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Pending'
        ) AS pending_payments,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Cancelled'
        ) AS cancelled_payments,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Success'
        ) AS successful_refunds,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Failed'
        ) AS failed_refunds,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Pending'
        ) AS pending_refunds,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Cancelled'
        ) AS cancelled_refunds,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Failed'
                AND (
                    failure_reason IS NULL
                    OR BTRIM(failure_reason) = ''
                )
        ) AS missing_failure_reasons,

        COALESCE(SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Success'
        ), 0) AS successful_payment_amount,

        COALESCE(SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Success'
        ), 0) AS successful_refund_amount

    FROM core.payments

),

method_summary AS (

    SELECT
        payment_method,

        COUNT(*) AS attempts,

        COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) AS failures

    FROM core.payments

    WHERE transaction_type = 'Payment'

    GROUP BY payment_method

),

gateway_summary AS (

    SELECT
        payment_gateway,

        COUNT(*) AS attempts,

        COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) AS failures

    FROM core.payments

    WHERE transaction_type = 'Payment'

    GROUP BY payment_gateway

),

failure_summary AS (

    SELECT
        failure_reason,

        COUNT(*) AS failures

    FROM core.payments

    WHERE transaction_type = 'Payment'
        AND payment_status = 'Failed'

    GROUP BY failure_reason

),

monthly_summary AS (

    SELECT
        DATE_TRUNC('month', payment_date)::date
            AS payment_month,

        COUNT(*) AS attempts,

        COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) AS failures

    FROM core.payments

    WHERE transaction_type = 'Payment'

    GROUP BY DATE_TRUNC('month', payment_date)::date

),

refund_by_order AS (

    SELECT
        o.order_status,

        COUNT(*) AS successful_refunds,

        SUM(p.payment_amount)
            AS refund_amount

    FROM core.payments p

    JOIN core.orders o
        ON p.order_id = o.order_id

    WHERE p.transaction_type = 'Refund'
        AND p.payment_status = 'Success'

    GROUP BY o.order_status

),

refund_relationships AS (

    SELECT
        r.payment_id,

        r.payment_amount,

        CASE
            WHEN p.payment_id IS NULL
                THEN 'Missing Original Payment'

            WHEN p.transaction_type <> 'Payment'
                THEN 'Invalid Original Transaction Type'

            WHEN r.order_id <> p.order_id
                THEN 'Original Order Mismatch'

            WHEN p.payment_status <> 'Success'
                THEN 'Original Payment Not Successful'

            WHEN r.payment_date < p.payment_date
                THEN 'Refund Before Original Payment'

            ELSE 'Valid Relationship'

        END AS relationship_status

    FROM core.payments r

    LEFT JOIN core.payments p
        ON r.original_payment_id = p.payment_id

    WHERE r.transaction_type = 'Refund'
        AND r.payment_status = 'Success'

),

relationship_summary AS (

    SELECT
        relationship_status,

        COUNT(*) AS refund_count,

        SUM(payment_amount) AS refund_amount

    FROM refund_relationships

    GROUP BY relationship_status

),

customer_spending AS (

    SELECT
        o.customer_id,

        SUM(
            CASE
                WHEN p.transaction_type = 'Payment'
                    THEN p.payment_amount
                ELSE -p.payment_amount
            END
        ) AS net_spending

    FROM core.payments p

    JOIN core.orders o
        ON p.order_id = o.order_id

    WHERE p.payment_status = 'Success'

    GROUP BY o.customer_id

),

all_customers AS (

    SELECT
        c.customer_id,

        COALESCE(s.net_spending, 0)
            AS net_spending,

        ROW_NUMBER() OVER (
            ORDER BY
                COALESCE(s.net_spending, 0) DESC,
                c.customer_id
        ) AS customer_rank

    FROM core.customers c

    LEFT JOIN customer_spending s
        ON c.customer_id = s.customer_id

),

positive_customer_deciles AS (

    SELECT
        customer_id,

        net_spending,

        NTILE(10) OVER (
            ORDER BY net_spending DESC, customer_id
        ) AS spending_decile

    FROM all_customers

    WHERE net_spending > 0

),

decile_summary AS (

    SELECT
        spending_decile,

        COUNT(*) AS customer_count,

        SUM(net_spending) AS net_spending

    FROM positive_customer_deciles

    GROUP BY spending_decile

),

checks AS (

    SELECT
        16 AS check_id,

        'Payment transaction count preserved'
            AS check_name,

        total_transactions = 2329619 AS passed

    FROM transaction_summary

    UNION ALL

    SELECT
        17,
        'Payment and refund transaction accounting',
        total_transactions =
            payment_attempts + refund_attempts

    FROM transaction_summary

    UNION ALL

    SELECT
        18,
        'Payment status accounting valid',
        payment_attempts =
            successful_payments
            + failed_payments
            + pending_payments
            + cancelled_payments

    FROM transaction_summary

    UNION ALL

    SELECT
        19,
        'Refund status accounting valid',
        refund_attempts =
            successful_refunds
            + failed_refunds
            + pending_refunds
            + cancelled_refunds

    FROM transaction_summary

    UNION ALL

    SELECT
        20,
        'Successful payment count matches Package 9A',
        successful_payments = 1797344

    FROM transaction_summary

    UNION ALL

    SELECT
        21,
        'Successful refund count matches Package 9A',
        successful_refunds = 172848

    FROM transaction_summary

    UNION ALL

    SELECT
        22,
        'Payment method attempts reconcile',

        payment_attempts = (
            SELECT COALESCE(SUM(attempts), 0)
            FROM method_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        23,
        'Payment method failures reconcile',

        failed_payments = (
            SELECT COALESCE(SUM(failures), 0)
            FROM method_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        24,
        'Payment gateway attempts reconcile',

        payment_attempts = (
            SELECT COALESCE(SUM(attempts), 0)
            FROM gateway_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        25,
        'Payment gateway failures reconcile',

        failed_payments = (
            SELECT COALESCE(SUM(failures), 0)
            FROM gateway_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        26,
        'Failure reason counts reconcile',

        failed_payments = (
            SELECT COALESCE(SUM(failures), 0)
            FROM failure_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        27,
        'Failed payments have failure reasons',
        missing_failure_reasons = 0

    FROM transaction_summary

    UNION ALL

    SELECT
        28,
        'Monthly payment attempts reconcile',

        payment_attempts = (
            SELECT COALESCE(SUM(attempts), 0)
            FROM monthly_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        29,
        'Monthly payment failures reconcile',

        failed_payments = (
            SELECT COALESCE(SUM(failures), 0)
            FROM monthly_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        30,
        'Order status refund counts reconcile',

        successful_refunds = (
            SELECT COALESCE(SUM(successful_refunds), 0)
            FROM refund_by_order
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        31,
        'Order status refund amounts reconcile',

        successful_refund_amount = (
            SELECT COALESCE(SUM(refund_amount), 0)
            FROM refund_by_order
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        32,
        'Refund relationship diagnostic reconciles',

        successful_refunds = (
            SELECT COALESCE(SUM(refund_count), 0)
            FROM relationship_summary
        )

        AND successful_refund_amount = (
            SELECT COALESCE(SUM(refund_amount), 0)
            FROM relationship_summary
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        33,
        'Customer ranking population and ranks valid',

        COUNT(*) = 496969

        AND COUNT(DISTINCT customer_id) = COUNT(*)

        AND COUNT(DISTINCT customer_rank) = COUNT(*)

        AND MIN(customer_rank) = 1

        AND MAX(customer_rank) = COUNT(*)

    FROM all_customers

    UNION ALL

    SELECT
        34,
        'Ranked customer spending reconciles',

        successful_payment_amount
        - successful_refund_amount
        =
        (
            SELECT COALESCE(SUM(net_spending), 0)
            FROM all_customers
        )

    FROM transaction_summary

    UNION ALL

    SELECT
        35,
        'Customer decile accounting valid',

        COUNT(*) = 10

        AND MAX(customer_count)
            - MIN(customer_count) <= 1

        AND SUM(customer_count) = (
            SELECT COUNT(*)
            FROM all_customers
            WHERE net_spending > 0
        )

        AND SUM(net_spending) = (
            SELECT COALESCE(SUM(net_spending), 0)
            FROM all_customers
            WHERE net_spending > 0
        )

    FROM decile_summary

)

SELECT
    check_id,

    check_name,

    CASE
        WHEN passed THEN 'PASS'
        ELSE 'FAIL'
    END AS verification_status,

    COUNT(*) FILTER (
        WHERE passed
    ) OVER () AS passed_checks,

    COUNT(*) OVER () AS total_checks

FROM checks

ORDER BY check_id;


-- ============================================================
-- Package 9C: Additional verification checks 36-55
-- ============================================================

BEGIN TRANSACTION READ ONLY;

WITH quality_metrics AS (
    SELECT
        COUNT(*) AS total_scores,

        COUNT(*) FILTER (
            WHERE completeness_evaluated <>
                completeness_passed + completeness_failed
        ) AS invalid_completeness,

        COUNT(*) FILTER (
            WHERE uniqueness_evaluated <>
                uniqueness_passed + uniqueness_failed
        ) AS invalid_uniqueness,

        COUNT(*) FILTER (
            WHERE validity_evaluated <>
                validity_passed + validity_failed
        ) AS invalid_validity,

        COUNT(*) FILTER (
            WHERE consistency_evaluated <>
                consistency_passed + consistency_failed
        ) AS invalid_consistency,

        COUNT(*) FILTER (
            WHERE completeness_weight
                + uniqueness_weight
                + validity_weight
                + consistency_weight <> 100
        ) AS invalid_weights,

        COUNT(*) FILTER (
            WHERE evaluation_stage = 'Cleaned'
                AND (
                    records_accepted IS NULL
                    OR records_rejected IS NULL
                    OR records_accepted + records_rejected
                        <> total_records
                )
        ) AS invalid_cleaned_balance,

        COUNT(*) FILTER (
            WHERE quality_gate_status IS DISTINCT FROM
                CASE
                    WHEN overall_quality_score IS NULL
                        OR completeness_score IS NULL
                        OR uniqueness_score IS NULL
                        OR validity_score IS NULL
                        OR consistency_score IS NULL
                        OR critical_issue_count IS NULL
                    THEN 'Not Evaluated'
                    WHEN overall_quality_score >= overall_threshold
                        AND completeness_score >= completeness_threshold
                        AND uniqueness_score >= uniqueness_threshold
                        AND validity_score >= validity_threshold
                        AND consistency_score >= consistency_threshold
                        AND critical_issue_count = 0
                    THEN 'Passed'
                    ELSE 'Failed'
                END
        ) AS invalid_gate_status
    FROM audit.quality_scores
),
rejection_metrics AS (
    SELECT
        COUNT(*) AS total_rejections,

        COUNT(*) FILTER (
            WHERE status IN (
                'Pending', 'Corrected', 'Reprocessing',
                'Resolved', 'Failed', 'Ignored'
            )
        ) AS classified_rejections,

        COUNT(*) FILTER (
            WHERE reason_count <>
                jsonb_array_length(rejection_reasons)
        ) AS invalid_reason_counts,

        COUNT(*) FILTER (
            WHERE status = 'Resolved'
                AND (
                    corrected_payload IS NULL
                    OR corrected_at IS NULL
                    OR reprocess_attempts <= 0
                    OR reprocess_batch_id IS NULL
                    OR last_reprocessed_at IS NULL
                    OR resolved_at IS NULL
                    OR resolved_at < last_reprocessed_at
                )
        ) AS invalid_resolved_records
    FROM audit.rejected_records
),
cleaning_metrics AS (
    SELECT
        COUNT(*) AS total_operations,

        COUNT(*) FILTER (
            WHERE cleaning_status IN (
                'Success', 'Failed', 'Skipped', 'No Change'
            )
        ) AS classified_operations,

        COUNT(*) FILTER (
            WHERE cleaning_status = 'Success'
                AND (
                    cleaned_value IS NULL
                    OR NOT (value_changed OR data_type_changed)
                    OR error_message IS NOT NULL
                )
        ) AS invalid_successful_operations
    FROM audit.cleaning_audit
),
reconciliation_metrics AS (
    SELECT
        COUNT(*) AS total_entries,

        COUNT(*) FILTER (
            WHERE discrepancy_count <>
                jsonb_array_length(discrepancy_details)
        ) AS invalid_discrepancy_counts,

        COUNT(*) FILTER (
            WHERE reconciliation_status IS DISTINCT FROM
                CASE
                    WHEN 'Mismatch' IN (
                        item_reconciliation_status,
                        payment_reconciliation_status,
                        refund_reconciliation_status
                    ) THEN 'Mismatch'
                    WHEN 'Not Evaluated' IN (
                        item_reconciliation_status,
                        payment_reconciliation_status,
                        refund_reconciliation_status
                    ) THEN 'Not Evaluated'
                    WHEN 'Pending' IN (
                        item_reconciliation_status,
                        payment_reconciliation_status,
                        refund_reconciliation_status
                    ) THEN 'Pending'
                    ELSE 'Matched'
                END
        ) AS invalid_overall_status
    FROM audit.reconciliation
),
pipeline_metrics AS (
    SELECT
        COUNT(*) AS total_runs,

        COUNT(*) FILTER (
            WHERE records_processed <>
                records_accepted + records_rejected
        ) AS invalid_processed_balance,

        COUNT(*) FILTER (
            WHERE status = 'Success'
                AND (
                    records_accepted <>
                        records_inserted
                        + records_updated
                        + records_unchanged
                    OR records_extracted <> records_staged
                    OR records_staged <> records_processed
                    OR successful_batches <> total_batches
                    OR failed_batches <> 0
                )
        ) AS invalid_successful_runs
    FROM audit.pipeline_runs
),
batch_metrics AS (
    SELECT
        COUNT(*) AS total_batches,

        COUNT(*) FILTER (
            WHERE records_processed <>
                records_accepted + records_rejected
        ) AS invalid_processed_balance,

        COUNT(*) FILTER (
            WHERE status = 'Success'
                AND (
                    records_accepted <>
                        records_inserted
                        + records_updated
                        + records_unchanged
                    OR records_extracted <> records_staged
                    OR records_staged <> records_processed
                )
        ) AS invalid_successful_batches
    FROM audit.ingestion_batches
),
retry_metrics AS (
    SELECT
        COUNT(*) FILTER (
            WHERE (
                b.attempt_number = 1
                AND b.retry_of_batch_id IS NOT NULL
            )
            OR (
                b.attempt_number > 1
                AND (
                    b.retry_of_batch_id IS NULL
                    OR previous.batch_id IS NULL
                    OR previous.batch_id = b.batch_id
                )
            )
        ) AS invalid_retry_relationships
    FROM audit.ingestion_batches b
    LEFT JOIN audit.ingestion_batches previous
        ON b.retry_of_batch_id = previous.batch_id
),
watermark_metrics AS (
    SELECT
        COUNT(*) AS total_watermarks,

        COUNT(*) FILTER (
            WHERE p.run_id IS NULL
                OR p.status <> 'Success'
                OR w.watermark_column <> 'updated_at'
                OR w.last_record_key < 0
        ) AS invalid_watermarks
    FROM audit.incremental_watermarks w
    LEFT JOIN audit.pipeline_runs p
        ON w.last_successful_run_id = p.run_id
),
checks AS (

    SELECT
        36 AS check_id,
        'Quality completeness accounting' AS check_name,
        total_scores > 0 AND invalid_completeness = 0
            AS passed
    FROM quality_metrics

    UNION ALL
    SELECT 37, 'Quality uniqueness accounting',
        total_scores > 0 AND invalid_uniqueness = 0
    FROM quality_metrics

    UNION ALL
    SELECT 38, 'Quality validity accounting',
        total_scores > 0 AND invalid_validity = 0
    FROM quality_metrics

    UNION ALL
    SELECT 39, 'Quality consistency accounting',
        total_scores > 0 AND invalid_consistency = 0
    FROM quality_metrics

    UNION ALL
    SELECT 40, 'Quality dimension weights',
        total_scores > 0 AND invalid_weights = 0
    FROM quality_metrics

    UNION ALL
    SELECT 41, 'Cleaned quality record balance',
        total_scores > 0 AND invalid_cleaned_balance = 0
    FROM quality_metrics

    UNION ALL
    SELECT 42, 'Quality gate classification',
        total_scores > 0 AND invalid_gate_status = 0
    FROM quality_metrics

    UNION ALL
    SELECT 43, 'Rejection lifecycle accounting',
        total_rejections > 0
        AND total_rejections = classified_rejections
    FROM rejection_metrics

    UNION ALL
    SELECT 44, 'Rejection reason accounting',
        total_rejections > 0 AND invalid_reason_counts = 0
    FROM rejection_metrics

    UNION ALL
    SELECT 45, 'Resolved rejection integrity',
        total_rejections > 0 AND invalid_resolved_records = 0
    FROM rejection_metrics

    UNION ALL
    SELECT 46, 'Cleaning operation accounting',
        total_operations > 0
        AND total_operations = classified_operations
    FROM cleaning_metrics

    UNION ALL
    SELECT 47, 'Successful cleaning integrity',
        total_operations > 0
        AND invalid_successful_operations = 0
    FROM cleaning_metrics

    UNION ALL
    SELECT 48, 'Reconciliation discrepancy accounting',
        total_entries > 0 AND invalid_discrepancy_counts = 0
    FROM reconciliation_metrics

    UNION ALL
    SELECT 49, 'Reconciliation status consistency',
        total_entries > 0 AND invalid_overall_status = 0
    FROM reconciliation_metrics

    UNION ALL
    SELECT 50, 'Pipeline processed record balance',
        total_runs > 0 AND invalid_processed_balance = 0
    FROM pipeline_metrics

    UNION ALL
    SELECT 51, 'Successful pipeline run accounting',
        total_runs > 0 AND invalid_successful_runs = 0
    FROM pipeline_metrics

    UNION ALL
    SELECT 52, 'Batch processed record balance',
        total_batches > 0 AND invalid_processed_balance = 0
    FROM batch_metrics

    UNION ALL
    SELECT 53, 'Successful batch accounting',
        total_batches > 0 AND invalid_successful_batches = 0
    FROM batch_metrics

    UNION ALL
    SELECT 54, 'Batch retry relationship integrity',
        invalid_retry_relationships = 0
    FROM retry_metrics

    UNION ALL
    SELECT 55, 'Incremental watermark integrity',
        total_watermarks > 0 AND invalid_watermarks = 0
    FROM watermark_metrics
)
SELECT
    check_id,
    check_name,
    CASE
        WHEN passed IS TRUE THEN 'PASS'
        ELSE 'FAIL'
    END AS verification_status,
    COUNT(*) FILTER (
        WHERE passed IS TRUE
    ) OVER () AS passed_checks,
    COUNT(*) OVER () AS total_checks
FROM checks
ORDER BY check_id;

COMMIT;
