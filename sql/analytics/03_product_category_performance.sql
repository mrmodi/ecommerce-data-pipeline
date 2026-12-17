
-- ============================================================
-- EXERCISE 121: PRODUCT AND CATEGORY PERFORMANCE
-- Product profitability uses current catalog cost prices.
-- ============================================================


-- ============================================================
-- Q1. TOP 20 PRODUCTS BY NET MERCHANDISE SALES
-- ============================================================

SELECT
    p.product_id,

    p.product_name,

    p.category,

    COUNT(DISTINCT oi.order_id)
        AS delivered_orders,

    SUM(oi.quantity)
        AS units_sold,

    ROUND(SUM(oi.subtotal), 2)
        AS gross_merchandise_sales,

    ROUND(SUM(oi.discount_amount), 2)
        AS total_discounts,

    ROUND(
        SUM(oi.subtotal - oi.discount_amount),
        2
    ) AS net_merchandise_sales,

    ROUND(
        SUM(oi.quantity * p.cost_price),
        2
    ) AS estimated_cost_of_goods,

    ROUND(
        SUM(
            oi.subtotal
            - oi.discount_amount
            - oi.quantity * p.cost_price
        ),
        2
    ) AS estimated_gross_profit,

    ROUND(
        100.0 * SUM(
            oi.subtotal
            - oi.discount_amount
            - oi.quantity * p.cost_price
        )
        / NULLIF(
            SUM(oi.subtotal - oi.discount_amount),
            0
        ),
        2
    ) AS estimated_gross_margin_percentage

FROM core.order_items oi

JOIN core.orders o
    ON oi.order_id = o.order_id

JOIN core.products p
    ON oi.product_id = p.product_id

WHERE o.order_status = 'Delivered'

GROUP BY
    p.product_id,
    p.product_name,
    p.category

ORDER BY
    net_merchandise_sales DESC,
    p.product_id

LIMIT 20;


-- ============================================================
-- Q2. CATEGORY PERFORMANCE
-- ============================================================

WITH category_sales AS (

    SELECT
        p.category,

        COUNT(DISTINCT p.product_id)
            AS products_sold,

        COUNT(DISTINCT oi.order_id)
            AS delivered_orders,

        SUM(oi.quantity)
            AS units_sold,

        SUM(oi.subtotal - oi.discount_amount)
            AS net_merchandise_sales,

        SUM(oi.quantity * p.cost_price)
            AS estimated_cost_of_goods

    FROM core.order_items oi

    JOIN core.orders o
        ON oi.order_id = o.order_id

    JOIN core.products p
        ON oi.product_id = p.product_id

    WHERE o.order_status = 'Delivered'

    GROUP BY p.category

)

SELECT
    category,

    products_sold,

    delivered_orders,

    units_sold,

    ROUND(net_merchandise_sales, 2)
        AS net_merchandise_sales,

    ROUND(estimated_cost_of_goods, 2)
        AS estimated_cost_of_goods,

    ROUND(
        net_merchandise_sales
        - estimated_cost_of_goods,
        2
    ) AS estimated_gross_profit,

    ROUND(
        100.0 * (
            net_merchandise_sales
            - estimated_cost_of_goods
        )
        / NULLIF(net_merchandise_sales, 0),
        2
    ) AS estimated_gross_margin_percentage,

    ROUND(
        100.0 * net_merchandise_sales
        / NULLIF(
            SUM(net_merchandise_sales) OVER (),
            0
        ),
        2
    ) AS sales_contribution_percentage

FROM category_sales

ORDER BY net_merchandise_sales DESC;


-- ============================================================
-- Q3. SUBCATEGORY PERFORMANCE
-- ============================================================

SELECT
    p.category,

    COALESCE(p.subcategory, 'Unknown')
        AS subcategory,

    COUNT(DISTINCT p.product_id)
        AS products_sold,

    SUM(oi.quantity)
        AS units_sold,

    ROUND(
        SUM(oi.subtotal - oi.discount_amount),
        2
    ) AS net_merchandise_sales,

    ROUND(
        SUM(
            oi.subtotal
            - oi.discount_amount
            - oi.quantity * p.cost_price
        ),
        2
    ) AS estimated_gross_profit

FROM core.order_items oi

JOIN core.orders o
    ON oi.order_id = o.order_id

JOIN core.products p
    ON oi.product_id = p.product_id

WHERE o.order_status = 'Delivered'

GROUP BY
    p.category,
    COALESCE(p.subcategory, 'Unknown')

ORDER BY
    p.category,
    net_merchandise_sales DESC;


-- ============================================================
-- Q4. LOWEST-SELLING 20 PRODUCTS WITH DELIVERED SALES
-- ============================================================

SELECT
    p.product_id,

    p.product_name,

    p.category,

    SUM(oi.quantity)
        AS units_sold,

    ROUND(
        SUM(oi.subtotal - oi.discount_amount),
        2
    ) AS net_merchandise_sales

FROM core.order_items oi

JOIN core.orders o
    ON oi.order_id = o.order_id

JOIN core.products p
    ON oi.product_id = p.product_id

WHERE o.order_status = 'Delivered'

GROUP BY
    p.product_id,
    p.product_name,
    p.category

ORDER BY
    units_sold ASC,
    net_merchandise_sales ASC,
    p.product_id

LIMIT 20;


-- ============================================================
-- Q5. PRODUCT SALES COVERAGE
-- Includes products without delivered sales.
-- ============================================================

WITH sold_products AS (

    SELECT DISTINCT
        oi.product_id

    FROM core.order_items oi

    JOIN core.orders o
        ON oi.order_id = o.order_id

    WHERE o.order_status = 'Delivered'

)

SELECT
    COUNT(*) AS total_products,

    COUNT(*) FILTER (
        WHERE s.product_id IS NOT NULL
    ) AS products_with_delivered_sales,

    COUNT(*) FILTER (
        WHERE s.product_id IS NULL
    ) AS products_without_delivered_sales,

    COUNT(*) FILTER (
        WHERE p.is_active = TRUE
    ) AS active_products,

    COUNT(*) FILTER (
        WHERE p.is_active = TRUE
            AND s.product_id IS NULL
    ) AS active_products_without_delivered_sales,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE s.product_id IS NOT NULL
        )
        / NULLIF(COUNT(*), 0),
        2
    ) AS product_sales_coverage_percentage

FROM core.products p

LEFT JOIN sold_products s
    ON p.product_id = s.product_id;


-- ============================================================
-- Q6. TOP 3 PRODUCTS IN EACH CATEGORY
-- ============================================================

WITH product_sales AS (

    SELECT
        p.product_id,

        p.product_name,

        p.category,

        SUM(oi.quantity)
            AS units_sold,

        SUM(oi.subtotal - oi.discount_amount)
            AS net_merchandise_sales

    FROM core.order_items oi

    JOIN core.orders o
        ON oi.order_id = o.order_id

    JOIN core.products p
        ON oi.product_id = p.product_id

    WHERE o.order_status = 'Delivered'

    GROUP BY
        p.product_id,
        p.product_name,
        p.category

),

ranked_products AS (

    SELECT
        *,

        DENSE_RANK() OVER (
            PARTITION BY category
            ORDER BY net_merchandise_sales DESC
        ) AS category_rank

    FROM product_sales

)

SELECT
    category,

    category_rank,

    product_id,

    product_name,

    units_sold,

    ROUND(net_merchandise_sales, 2)
        AS net_merchandise_sales

FROM ranked_products

WHERE category_rank <= 3

ORDER BY
    category,
    category_rank,
    product_id;
