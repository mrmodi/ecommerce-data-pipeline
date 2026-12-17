
-- ============================================================
-- PHASE 15: SQL BUSINESS ANALYTICS
-- PACKAGE 9B
-- EXERCISE 123: PAYMENT FAILURE ANALYSIS
-- ============================================================


-- Q1. OVERALL PAYMENT PERFORMANCE

SELECT
    COUNT(*) AS total_payment_attempts,

    COUNT(*) FILTER (
        WHERE payment_status = 'Success'
    ) AS successful_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Failed'
    ) AS failed_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Pending'
    ) AS pending_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Cancelled'
    ) AS cancelled_payments,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Success'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate_percentage,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS failure_rate_percentage,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE payment_status IN ('Success', 'Failed')
            ), 0
        ),
        2
    ) AS resolved_failure_rate_percentage,

    ROUND(
        COALESCE(SUM(payment_amount) FILTER (
            WHERE payment_status = 'Failed'
        ), 0),
        2
    ) AS failed_attempt_amount

FROM core.payments

WHERE transaction_type = 'Payment';


-- Q2. PAYMENT METHOD PERFORMANCE

SELECT
    payment_method,

    COUNT(*) AS total_attempts,

    COUNT(*) FILTER (
        WHERE payment_status = 'Success'
    ) AS successful_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Failed'
    ) AS failed_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Pending'
    ) AS pending_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Cancelled'
    ) AS cancelled_payments,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS failure_rate_percentage,

    ROUND(
        COALESCE(SUM(payment_amount) FILTER (
            WHERE payment_status = 'Success'
        ), 0),
        2
    ) AS successful_payment_amount,

    ROUND(
        COALESCE(SUM(payment_amount) FILTER (
            WHERE payment_status = 'Failed'
        ), 0),
        2
    ) AS failed_attempt_amount

FROM core.payments

WHERE transaction_type = 'Payment'

GROUP BY payment_method

ORDER BY failure_rate_percentage DESC,
         payment_method;


-- Q3. PAYMENT GATEWAY PERFORMANCE

SELECT
    payment_gateway,

    COUNT(*) AS total_attempts,

    COUNT(*) FILTER (
        WHERE payment_status = 'Success'
    ) AS successful_payments,

    COUNT(*) FILTER (
        WHERE payment_status = 'Failed'
    ) AS failed_payments,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Success'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS success_rate_percentage,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS failure_rate_percentage,

    ROUND(
        COALESCE(SUM(payment_amount) FILTER (
            WHERE payment_status = 'Failed'
        ), 0),
        2
    ) AS failed_attempt_amount

FROM core.payments

WHERE transaction_type = 'Payment'

GROUP BY payment_gateway

ORDER BY failure_rate_percentage DESC,
         payment_gateway;


-- Q4. PAYMENT FAILURE REASON ANALYSIS

SELECT
    failure_reason,

    COUNT(*) AS failed_attempts,

    COUNT(DISTINCT order_id)
        AS affected_orders,

    ROUND(SUM(payment_amount), 2)
        AS failed_attempt_amount,

    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS failure_contribution_percentage

FROM core.payments

WHERE transaction_type = 'Payment'
    AND payment_status = 'Failed'

GROUP BY failure_reason

ORDER BY failed_attempts DESC,
         failure_reason;


-- Q5. MONTHLY PAYMENT FAILURE TRENDS

WITH monthly_payments AS (

    SELECT
        DATE_TRUNC('month', payment_date)::date
            AS payment_month,

        COUNT(*) AS total_attempts,

        COUNT(*) FILTER (
            WHERE payment_status = 'Success'
        ) AS successful_payments,

        COUNT(*) FILTER (
            WHERE payment_status = 'Failed'
        ) AS failed_payments

    FROM core.payments

    WHERE transaction_type = 'Payment'

    GROUP BY DATE_TRUNC('month', payment_date)::date

),

monthly_rates AS (

    SELECT
        *,

        100.0 * failed_payments
        / NULLIF(total_attempts, 0)
            AS failure_rate

    FROM monthly_payments

)

SELECT
    payment_month,

    total_attempts,

    successful_payments,

    failed_payments,

    ROUND(failure_rate, 2)
        AS failure_rate_percentage,

    ROUND(
        failure_rate - LAG(failure_rate) OVER (
            ORDER BY payment_month
        ),
        2
    ) AS change_percentage_points

FROM monthly_rates

ORDER BY payment_month;
