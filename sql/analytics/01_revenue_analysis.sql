
-- ============================================================
-- PHASE 15: SQL BUSINESS ANALYTICS
-- PACKAGE 9A
-- EXERCISE 119: REVENUE ANALYSIS
-- Currency: INR
-- ============================================================


-- ============================================================
-- Q1. OVERALL DELIVERED SALES SUMMARY
-- ============================================================

SELECT
    COUNT(*) AS delivered_orders,

    ROUND(SUM(subtotal), 2)
        AS gross_merchandise_sales,

    ROUND(SUM(discount_amount), 2)
        AS total_discounts,

    ROUND(SUM(subtotal - discount_amount), 2)
        AS net_merchandise_sales,

    ROUND(SUM(tax_amount), 2)
        AS total_tax,

    ROUND(SUM(shipping_charge), 2)
        AS total_shipping_charges,

    ROUND(SUM(total_amount), 2)
        AS delivered_order_value,

    ROUND(AVG(total_amount), 2)
        AS average_order_value,

    ROUND(
        100.0 * SUM(discount_amount)
        / NULLIF(SUM(subtotal), 0),
        2
    ) AS discount_rate_percentage

FROM core.orders

WHERE order_status = 'Delivered';


-- ============================================================
-- Q2. SUCCESSFUL PAYMENTS, REFUNDS AND NET COLLECTIONS
-- ============================================================

WITH payment_summary AS (

    SELECT
        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
        ) AS successful_payment_count,

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
        ) AS successful_refund_count,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE transaction_type = 'Payment'
            ),
            0
        ) AS successful_payment_amount,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE transaction_type = 'Refund'
            ),
            0
        ) AS successful_refund_amount

    FROM core.payments

    WHERE payment_status = 'Success'

)

SELECT
    successful_payment_count,

    successful_refund_count,

    ROUND(successful_payment_amount, 2)
        AS successful_payment_amount,

    ROUND(successful_refund_amount, 2)
        AS successful_refund_amount,

    ROUND(
        successful_payment_amount
        - successful_refund_amount,
        2
    ) AS net_payment_collections,

    ROUND(
        100.0 * successful_refund_amount
        / NULLIF(successful_payment_amount, 0),
        2
    ) AS refund_amount_percentage

FROM payment_summary;


-- ============================================================
-- Q3. ORDER VALUE AND COLLECTIONS BY ORDER STATUS
-- Aggregate payments before joining to avoid duplication.
-- ============================================================

WITH payment_by_order AS (

    SELECT
        order_id,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE transaction_type = 'Payment'
            ),
            0
        ) AS successful_payments,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE transaction_type = 'Refund'
            ),
            0
        ) AS successful_refunds

    FROM core.payments

    WHERE payment_status = 'Success'

    GROUP BY order_id

)

SELECT
    o.order_status,

    COUNT(*) AS total_orders,

    ROUND(SUM(o.total_amount), 2)
        AS total_order_value,

    ROUND(
        SUM(COALESCE(p.successful_payments, 0)),
        2
    ) AS successful_payment_amount,

    ROUND(
        SUM(COALESCE(p.successful_refunds, 0)),
        2
    ) AS successful_refund_amount,

    ROUND(
        SUM(
            COALESCE(p.successful_payments, 0)
            - COALESCE(p.successful_refunds, 0)
        ),
        2
    ) AS net_payment_collections

FROM core.orders o

LEFT JOIN payment_by_order p
    ON o.order_id = p.order_id

GROUP BY o.order_status

ORDER BY total_orders DESC;


-- ============================================================
-- Q4. DELIVERED SALES BY SHIPPING STATE
-- ============================================================

WITH state_sales AS (

    SELECT
        shipping_state,

        COUNT(*) AS delivered_orders,

        COUNT(DISTINCT customer_id)
            AS unique_customers,

        SUM(subtotal - discount_amount)
            AS net_merchandise_sales,

        SUM(total_amount)
            AS delivered_order_value,

        AVG(total_amount)
            AS average_order_value

    FROM core.orders

    WHERE order_status = 'Delivered'

    GROUP BY shipping_state

)

SELECT
    shipping_state,

    delivered_orders,

    unique_customers,

    ROUND(net_merchandise_sales, 2)
        AS net_merchandise_sales,

    ROUND(delivered_order_value, 2)
        AS delivered_order_value,

    ROUND(average_order_value, 2)
        AS average_order_value,

    ROUND(
        100.0 * net_merchandise_sales
        / NULLIF(
            SUM(net_merchandise_sales) OVER (),
            0
        ),
        2
    ) AS sales_contribution_percentage

FROM state_sales

ORDER BY net_merchandise_sales DESC;


-- ============================================================
-- Q5. TOP 20 CITIES BY DELIVERED SALES
-- ============================================================

SELECT
    shipping_state,

    shipping_city,

    COUNT(*) AS delivered_orders,

    COUNT(DISTINCT customer_id)
        AS unique_customers,

    ROUND(SUM(subtotal - discount_amount), 2)
        AS net_merchandise_sales,

    ROUND(SUM(total_amount), 2)
        AS delivered_order_value,

    ROUND(AVG(total_amount), 2)
        AS average_order_value

FROM core.orders

WHERE order_status = 'Delivered'

GROUP BY
    shipping_state,
    shipping_city

ORDER BY
    net_merchandise_sales DESC,
    shipping_state,
    shipping_city

LIMIT 20;
