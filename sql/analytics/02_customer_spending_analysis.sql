
-- ============================================================
-- EXERCISE 120: CUSTOMER SPENDING ANALYSIS
-- ============================================================


-- ============================================================
-- Q1. TOP 20 CUSTOMERS BY LIFETIME NET SPENDING
-- ============================================================

WITH order_summary AS (

    SELECT
        customer_id,

        COUNT(*) AS total_orders,

        COUNT(*) FILTER (
            WHERE order_status = 'Delivered'
        ) AS delivered_orders,

        COALESCE(
            SUM(total_amount) FILTER (
                WHERE order_status = 'Delivered'
            ),
            0
        ) AS delivered_order_value

    FROM core.orders

    GROUP BY customer_id

),

payment_summary AS (

    SELECT
        o.customer_id,

        COALESCE(
            SUM(p.payment_amount) FILTER (
                WHERE p.transaction_type = 'Payment'
            ),
            0
        ) AS successful_payments,

        COALESCE(
            SUM(p.payment_amount) FILTER (
                WHERE p.transaction_type = 'Refund'
            ),
            0
        ) AS successful_refunds

    FROM core.payments p

    JOIN core.orders o
        ON p.order_id = o.order_id

    WHERE p.payment_status = 'Success'

    GROUP BY o.customer_id

)

SELECT
    c.customer_id,

    CONCAT_WS(' ', c.first_name, c.last_name)
        AS customer_name,

    c.city,

    c.state,

    COALESCE(o.total_orders, 0)
        AS total_orders,

    COALESCE(o.delivered_orders, 0)
        AS delivered_orders,

    ROUND(COALESCE(o.delivered_order_value, 0), 2)
        AS delivered_order_value,

    ROUND(COALESCE(p.successful_payments, 0), 2)
        AS successful_payments,

    ROUND(COALESCE(p.successful_refunds, 0), 2)
        AS successful_refunds,

    ROUND(
        COALESCE(p.successful_payments, 0)
        - COALESCE(p.successful_refunds, 0),
        2
    ) AS lifetime_net_spending

FROM core.customers c

LEFT JOIN order_summary o
    ON c.customer_id = o.customer_id

LEFT JOIN payment_summary p
    ON c.customer_id = p.customer_id

ORDER BY
    lifetime_net_spending DESC,
    c.customer_id

LIMIT 20;


-- ============================================================
-- Q2. CUSTOMER ORDER FREQUENCY AND REPEAT PURCHASE RATE
-- ============================================================

WITH customer_orders AS (

    SELECT
        c.customer_id,

        COUNT(o.order_id)
            AS delivered_orders

    FROM core.customers c

    LEFT JOIN core.orders o
        ON c.customer_id = o.customer_id
        AND o.order_status = 'Delivered'

    GROUP BY c.customer_id

)

SELECT
    COUNT(*) AS total_customers,

    COUNT(*) FILTER (
        WHERE delivered_orders = 0
    ) AS customers_without_delivered_orders,

    COUNT(*) FILTER (
        WHERE delivered_orders >= 1
    ) AS purchasing_customers,

    COUNT(*) FILTER (
        WHERE delivered_orders = 1
    ) AS one_time_customers,

    COUNT(*) FILTER (
        WHERE delivered_orders >= 2
    ) AS repeat_customers,

    ROUND(
        AVG(delivered_orders) FILTER (
            WHERE delivered_orders >= 1
        ),
        2
    ) AS average_orders_per_purchasing_customer,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivered_orders >= 2
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE delivered_orders >= 1
            ),
            0
        ),
        2
    ) AS repeat_customer_rate_percentage

FROM customer_orders;


-- ============================================================
-- Q3. CUSTOMER SPENDING SEGMENTATION
-- Thresholds are analytical business assumptions.
-- ============================================================

WITH customer_payments AS (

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

customer_segments AS (

    SELECT
        c.customer_id,

        COALESCE(p.net_spending, 0)
            AS net_spending,

        CASE
            WHEN COALESCE(p.net_spending, 0) < 0
                THEN 'Negative Net Collections'

            WHEN COALESCE(p.net_spending, 0) = 0
                THEN 'Zero Net Spending'

            WHEN p.net_spending >= 100000
                THEN 'Platinum'

            WHEN p.net_spending >= 50000
                THEN 'Gold'

            WHEN p.net_spending >= 10000
                THEN 'Silver'

            ELSE 'Bronze'

        END AS customer_segment

    FROM core.customers c

    LEFT JOIN customer_payments p
        ON c.customer_id = p.customer_id

)

SELECT
    customer_segment,

    COUNT(*) AS total_customers,

    ROUND(SUM(net_spending), 2)
        AS total_net_spending,

    ROUND(AVG(net_spending), 2)
        AS average_net_spending,

    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS customer_percentage

FROM customer_segments

GROUP BY customer_segment

ORDER BY
    CASE customer_segment
        WHEN 'Platinum' THEN 1
        WHEN 'Gold' THEN 2
        WHEN 'Silver' THEN 3
        WHEN 'Bronze' THEN 4
        WHEN 'Zero Net Spending' THEN 5
        ELSE 6
    END;


-- ============================================================
-- Q4. CUSTOMER SPENDING BY STATE
-- ============================================================

WITH customer_payments AS (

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

)

SELECT
    COALESCE(c.state, 'Unknown')
        AS customer_state,

    COUNT(*) AS total_customers,

    COUNT(*) FILTER (
        WHERE COALESCE(p.net_spending, 0) > 0
    ) AS positive_net_spending_customers,

    ROUND(
        SUM(COALESCE(p.net_spending, 0)),
        2
    ) AS total_net_spending,

    ROUND(
        AVG(COALESCE(p.net_spending, 0)),
        2
    ) AS average_spending_per_customer

FROM core.customers c

LEFT JOIN customer_payments p
    ON c.customer_id = p.customer_id

GROUP BY COALESCE(c.state, 'Unknown')

ORDER BY total_net_spending DESC;


-- ============================================================
-- Q5. CUSTOMER LIFETIME DELIVERED ORDER VALUE
-- ============================================================

WITH customer_lifetime AS (

    SELECT
        customer_id,

        COUNT(*) AS delivered_orders,

        SUM(total_amount)
            AS lifetime_delivered_order_value,

        MIN(order_date)
            AS first_delivered_order_date,

        MAX(order_date)
            AS last_delivered_order_date

    FROM core.orders

    WHERE order_status = 'Delivered'

    GROUP BY customer_id

)

SELECT
    COUNT(*) AS purchasing_customers,

    ROUND(
        AVG(lifetime_delivered_order_value),
        2
    ) AS average_lifetime_delivered_order_value,

    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY lifetime_delivered_order_value
        )::numeric,
        2
    ) AS median_lifetime_delivered_order_value,

    ROUND(
        MAX(lifetime_delivered_order_value),
        2
    ) AS maximum_lifetime_delivered_order_value,

    ROUND(AVG(delivered_orders), 2)
        AS average_lifetime_orders,

    ROUND(
        AVG(
            EXTRACT(
                EPOCH FROM (
                    last_delivered_order_date
                    - first_delivered_order_date
                )
            ) / 86400
        ),
        2
    ) AS average_observed_purchase_span_days

FROM customer_lifetime;
