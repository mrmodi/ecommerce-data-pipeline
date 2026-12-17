
-- ============================================================
-- EXERCISE 122: MONTHLY SALES TRENDS
-- Sales attributed to order_date for delivered orders.
-- Payment collections attributed to payment_date.
-- ============================================================


-- ============================================================
-- Q1. MONTHLY DELIVERED SALES SUMMARY
-- ============================================================

SELECT
    DATE_TRUNC('month', order_date)::date
        AS sales_month,

    COUNT(*) AS delivered_orders,

    COUNT(DISTINCT customer_id)
        AS unique_customers,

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
        AS average_order_value

FROM core.orders

WHERE order_status = 'Delivered'

GROUP BY DATE_TRUNC('month', order_date)::date

ORDER BY sales_month;


-- ============================================================
-- Q2. MONTH-OVER-MONTH AND YEAR-OVER-YEAR SALES GROWTH
-- Generate missing months to preserve calendar alignment.
-- ============================================================

WITH date_bounds AS (

    SELECT
        DATE_TRUNC('month', MIN(order_date))
            AS first_month,

        DATE_TRUNC('month', MAX(order_date))
            AS last_month

    FROM core.orders

    WHERE order_status = 'Delivered'

),

calendar AS (

    SELECT
        GENERATE_SERIES(
            first_month,
            last_month,
            INTERVAL '1 month'
        )::date AS sales_month

    FROM date_bounds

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

complete_months AS (

    SELECT
        c.sales_month,

        COALESCE(m.delivered_orders, 0)
            AS delivered_orders,

        COALESCE(m.net_merchandise_sales, 0)
            AS net_merchandise_sales

    FROM calendar c

    LEFT JOIN monthly_sales m
        ON c.sales_month = m.sales_month

),

sales_comparison AS (

    SELECT
        *,

        LAG(net_merchandise_sales, 1) OVER (
            ORDER BY sales_month
        ) AS previous_month_sales,

        LAG(net_merchandise_sales, 12) OVER (
            ORDER BY sales_month
        ) AS previous_year_sales

    FROM complete_months

)

SELECT
    sales_month,

    delivered_orders,

    ROUND(net_merchandise_sales, 2)
        AS net_merchandise_sales,

    ROUND(previous_month_sales, 2)
        AS previous_month_sales,

    ROUND(
        100.0 * (
            net_merchandise_sales
            - previous_month_sales
        )
        / NULLIF(previous_month_sales, 0),
        2
    ) AS month_over_month_growth_percentage,

    ROUND(previous_year_sales, 2)
        AS previous_year_sales,

    ROUND(
        100.0 * (
            net_merchandise_sales
            - previous_year_sales
        )
        / NULLIF(previous_year_sales, 0),
        2
    ) AS year_over_year_growth_percentage

FROM sales_comparison

ORDER BY sales_month;


-- ============================================================
-- Q3. CUMULATIVE SALES AND 3-MONTH ROLLING AVERAGE
-- ============================================================

WITH date_bounds AS (

    SELECT
        DATE_TRUNC('month', MIN(order_date))
            AS first_month,

        DATE_TRUNC('month', MAX(order_date))
            AS last_month

    FROM core.orders

    WHERE order_status = 'Delivered'

),

calendar AS (

    SELECT
        GENERATE_SERIES(
            first_month,
            last_month,
            INTERVAL '1 month'
        )::date AS sales_month

    FROM date_bounds

),

monthly_sales AS (

    SELECT
        DATE_TRUNC('month', order_date)::date
            AS sales_month,

        SUM(subtotal - discount_amount)
            AS net_merchandise_sales

    FROM core.orders

    WHERE order_status = 'Delivered'

    GROUP BY DATE_TRUNC('month', order_date)::date

),

complete_months AS (

    SELECT
        c.sales_month,

        COALESCE(m.net_merchandise_sales, 0)
            AS net_merchandise_sales

    FROM calendar c

    LEFT JOIN monthly_sales m
        ON c.sales_month = m.sales_month

)

SELECT
    sales_month,

    ROUND(net_merchandise_sales, 2)
        AS monthly_sales,

    ROUND(
        SUM(net_merchandise_sales) OVER (
            ORDER BY sales_month
            ROWS BETWEEN UNBOUNDED PRECEDING
                AND CURRENT ROW
        ),
        2
    ) AS cumulative_sales,

    ROUND(
        SUM(net_merchandise_sales) OVER (
            PARTITION BY EXTRACT(YEAR FROM sales_month)
            ORDER BY sales_month
            ROWS BETWEEN UNBOUNDED PRECEDING
                AND CURRENT ROW
        ),
        2
    ) AS year_to_date_sales,

    CASE

        WHEN COUNT(*) OVER (
            ORDER BY sales_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) = 3

        THEN ROUND(
            AVG(net_merchandise_sales) OVER (
                ORDER BY sales_month
                ROWS BETWEEN 2 PRECEDING
                    AND CURRENT ROW
            ),
            2
        )

        ELSE NULL

    END AS rolling_three_month_average

FROM complete_months

ORDER BY sales_month;


-- ============================================================
-- Q4. MONTHLY PAYMENT COLLECTIONS AND REFUNDS
-- ============================================================

WITH monthly_payments AS (

    SELECT
        DATE_TRUNC('month', payment_date)::date
            AS payment_month,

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
        ) AS successful_payments,

        COALESCE(
            SUM(payment_amount) FILTER (
                WHERE transaction_type = 'Refund'
            ),
            0
        ) AS successful_refunds

    FROM core.payments

    WHERE payment_status = 'Success'

    GROUP BY DATE_TRUNC('month', payment_date)::date

)

SELECT
    payment_month,

    successful_payment_count,

    successful_refund_count,

    ROUND(successful_payments, 2)
        AS successful_payments,

    ROUND(successful_refunds, 2)
        AS successful_refunds,

    ROUND(
        successful_payments - successful_refunds,
        2
    ) AS net_payment_collections,

    ROUND(
        100.0 * successful_refunds
        / NULLIF(successful_payments, 0),
        2
    ) AS monthly_refund_to_payment_amount_percentage

FROM monthly_payments

ORDER BY payment_month;


-- ============================================================
-- Q5. ANNUAL SALES PERFORMANCE
-- ============================================================

SELECT
    EXTRACT(YEAR FROM order_date)::integer
        AS sales_year,

    COUNT(*) AS delivered_orders,

    COUNT(DISTINCT customer_id)
        AS unique_customers,

    ROUND(
        SUM(subtotal - discount_amount),
        2
    ) AS net_merchandise_sales,

    ROUND(SUM(total_amount), 2)
        AS delivered_order_value,

    ROUND(AVG(total_amount), 2)
        AS average_order_value

FROM core.orders

WHERE order_status = 'Delivered'

GROUP BY EXTRACT(YEAR FROM order_date)::integer

ORDER BY sales_year;
