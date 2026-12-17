
-- ============================================================
-- EXERCISE 124: REFUND RATE ANALYSIS
-- ============================================================


-- Q1. OVERALL REFUND PERFORMANCE

WITH payment_summary AS (

    SELECT
        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Success'
        ) AS successful_payments,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
        ) AS total_refund_attempts,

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

refunded_payments AS (

    SELECT
        COUNT(DISTINCT p.payment_id)
            AS refunded_original_payments

    FROM core.payments r

    JOIN core.payments p
        ON r.original_payment_id = p.payment_id

    WHERE r.transaction_type = 'Refund'
        AND r.payment_status = 'Success'
        AND p.transaction_type = 'Payment'
        AND p.payment_status = 'Success'
        AND r.order_id = p.order_id

)

SELECT
    s.*,

    r.refunded_original_payments,

    ROUND(
        100.0 * r.refunded_original_payments
        / NULLIF(s.successful_payments, 0),
        2
    ) AS refunded_payment_rate_percentage,

    ROUND(
        100.0 * s.successful_refunds
        / NULLIF(s.total_refund_attempts, 0),
        2
    ) AS refund_success_rate_percentage,

    ROUND(
        100.0 * s.successful_refund_amount
        / NULLIF(s.successful_payment_amount, 0),
        2
    ) AS refund_amount_rate_percentage,

    ROUND(
        s.successful_payment_amount
        - s.successful_refund_amount,
        2
    ) AS net_payment_collections

FROM payment_summary s

CROSS JOIN refunded_payments r;


-- Q2. REFUND PERFORMANCE BY ORDER STATUS

WITH payment_by_order AS (

    SELECT
        order_id,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Success'
        ) AS successful_refunds,

        COALESCE(SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Success'
        ), 0) AS successful_payment_amount,

        COALESCE(SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Success'
        ), 0) AS successful_refund_amount

    FROM core.payments

    GROUP BY order_id

)

SELECT
    o.order_status,

    COUNT(*) AS total_orders,

    COUNT(*) FILTER (
        WHERE p.successful_refunds > 0
    ) AS refunded_orders,

    COALESCE(SUM(p.successful_refunds), 0)
        AS successful_refund_transactions,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE p.successful_refunds > 0
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS refunded_order_rate_percentage,

    ROUND(
        COALESCE(SUM(p.successful_payment_amount), 0),
        2
    ) AS successful_payment_amount,

    ROUND(
        COALESCE(SUM(p.successful_refund_amount), 0),
        2
    ) AS successful_refund_amount,

    ROUND(
        100.0 * SUM(p.successful_refund_amount)
        / NULLIF(SUM(p.successful_payment_amount), 0),
        2
    ) AS refund_amount_rate_percentage

FROM core.orders o

LEFT JOIN payment_by_order p
    ON o.order_id = p.order_id

GROUP BY o.order_status

ORDER BY successful_refund_amount DESC;


-- Q3. ORIGINAL PAYMENT REFUND CLASSIFICATION

WITH refunds_by_payment AS (

    SELECT
        p.payment_id,

        p.payment_amount
            AS original_payment_amount,

        COUNT(*) AS refund_transactions,

        SUM(r.payment_amount)
            AS total_refunded_amount

    FROM core.payments r

    JOIN core.payments p
        ON r.original_payment_id = p.payment_id

    WHERE r.transaction_type = 'Refund'
        AND r.payment_status = 'Success'
        AND p.transaction_type = 'Payment'
        AND p.payment_status = 'Success'
        AND r.order_id = p.order_id

    GROUP BY
        p.payment_id,
        p.payment_amount

),

refund_classification AS (

    SELECT
        *,

        CASE
            WHEN total_refunded_amount
                > original_payment_amount
                THEN 'Over-refund'

            WHEN total_refunded_amount
                = original_payment_amount
                THEN 'Full Refund'

            ELSE 'Partial Refund'

        END AS refund_type

    FROM refunds_by_payment

)

SELECT
    refund_type,

    COUNT(*) AS original_payments,

    SUM(refund_transactions)
        AS refund_transactions,

    ROUND(SUM(original_payment_amount), 2)
        AS original_payment_amount,

    ROUND(SUM(total_refunded_amount), 2)
        AS total_refunded_amount,

    ROUND(
        SUM(GREATEST(
            total_refunded_amount
            - original_payment_amount, 0
        )),
        2
    ) AS excess_refund_amount

FROM refund_classification

GROUP BY refund_type

ORDER BY original_payments DESC;


-- Q4. REFUND ELAPSED TIME ANALYSIS
-- Measures payment-to-refund elapsed time.
-- Does not measure refund request processing time.

WITH refund_details AS (

    SELECT
        r.payment_id AS refund_id,

        r.payment_amount,

        EXTRACT(
            EPOCH FROM (
                r.payment_date - p.payment_date
            )
        ) / 86400 AS elapsed_days

    FROM core.payments r

    JOIN core.payments p
        ON r.original_payment_id = p.payment_id

    WHERE r.transaction_type = 'Refund'
        AND r.payment_status = 'Success'
        AND p.transaction_type = 'Payment'
        AND p.payment_status = 'Success'
        AND r.order_id = p.order_id

)

SELECT
    COUNT(*) AS linked_refunds,

    COUNT(*) FILTER (
        WHERE elapsed_days < 0
    ) AS refunds_before_original_payment,

    COUNT(*) FILTER (
        WHERE elapsed_days >= 0
    ) AS valid_timing_refunds,

    ROUND(
        AVG(elapsed_days) FILTER (
            WHERE elapsed_days >= 0
        ),
        2
    ) AS average_elapsed_days,

    ROUND(
        (
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY elapsed_days
            ) FILTER (
                WHERE elapsed_days >= 0
            )
        )::numeric,
        2
    ) AS median_elapsed_days,

    ROUND(
        MIN(elapsed_days) FILTER (
            WHERE elapsed_days >= 0
        ),
        2
    ) AS minimum_elapsed_days,

    ROUND(
        MAX(elapsed_days) FILTER (
            WHERE elapsed_days >= 0
        ),
        2
    ) AS maximum_elapsed_days,

    COUNT(*) FILTER (
        WHERE elapsed_days BETWEEN 0 AND 7
    ) AS refunds_within_seven_days,

    COUNT(*) FILTER (
        WHERE elapsed_days > 30
    ) AS refunds_after_thirty_days

FROM refund_details;


-- Q5. REFUND RELATIONSHIP QUALITY DIAGNOSTIC

WITH refund_relationships AS (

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

)

SELECT
    relationship_status,

    COUNT(*) AS refund_transactions,

    ROUND(SUM(payment_amount), 2)
        AS refund_amount,

    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS transaction_percentage

FROM refund_relationships

GROUP BY relationship_status

ORDER BY refund_transactions DESC;
