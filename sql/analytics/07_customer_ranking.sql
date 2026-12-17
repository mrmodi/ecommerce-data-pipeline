
-- ============================================================
-- EXERCISE 125: CUSTOMER RANKING USING WINDOW FUNCTIONS
-- ============================================================


-- Q1. GLOBAL CUSTOMER SPENDING RANKING

WITH customer_spending AS (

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

ranked_customers AS (

    SELECT
        c.customer_id,

        CONCAT_WS(' ', c.first_name, c.last_name)
            AS customer_name,

        c.state,

        COALESCE(s.net_spending, 0)
            AS net_spending,

        ROW_NUMBER() OVER (
            ORDER BY
                COALESCE(s.net_spending, 0) DESC,
                c.customer_id
        ) AS row_number_rank,

        RANK() OVER (
            ORDER BY COALESCE(s.net_spending, 0) DESC
        ) AS spending_rank,

        DENSE_RANK() OVER (
            ORDER BY COALESCE(s.net_spending, 0) DESC
        ) AS dense_spending_rank

    FROM core.customers c

    LEFT JOIN customer_spending s
        ON c.customer_id = s.customer_id

)

SELECT
    *

FROM ranked_customers

ORDER BY row_number_rank

LIMIT 20;


-- Q2. TOP 5 CUSTOMERS IN EACH STATE

WITH customer_spending AS (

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

state_ranking AS (

    SELECT
        c.customer_id,

        CONCAT_WS(' ', c.first_name, c.last_name)
            AS customer_name,

        COALESCE(c.state, 'Unknown')
            AS customer_state,

        s.net_spending,

        DENSE_RANK() OVER (
            PARTITION BY COALESCE(c.state, 'Unknown')
            ORDER BY s.net_spending DESC
        ) AS state_rank

    FROM core.customers c

    JOIN customer_spending s
        ON c.customer_id = s.customer_id

    WHERE s.net_spending > 0

)

SELECT
    customer_state,

    state_rank,

    customer_id,

    customer_name,

    ROUND(net_spending, 2)
        AS lifetime_net_spending

FROM state_ranking

WHERE state_rank <= 5

ORDER BY
    customer_state,
    state_rank,
    customer_id;


-- Q3. CUSTOMER SPENDING DECILES
-- Only positive net-spending customers.
-- Decile 1 represents the highest-spending group.

WITH customer_spending AS (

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

customer_deciles AS (

    SELECT
        customer_id,

        net_spending,

        NTILE(10) OVER (
            ORDER BY net_spending DESC, customer_id
        ) AS spending_decile

    FROM customer_spending

    WHERE net_spending > 0

)

SELECT
    spending_decile,

    COUNT(*) AS total_customers,

    ROUND(MIN(net_spending), 2)
        AS minimum_spending,

    ROUND(MAX(net_spending), 2)
        AS maximum_spending,

    ROUND(AVG(net_spending), 2)
        AS average_spending,

    ROUND(SUM(net_spending), 2)
        AS total_net_spending,

    ROUND(
        100.0 * SUM(net_spending)
        / NULLIF(SUM(SUM(net_spending)) OVER (), 0),
        2
    ) AS spending_contribution_percentage

FROM customer_deciles

GROUP BY spending_decile

ORDER BY spending_decile;


-- Q4. CUSTOMER PERCENTILE RANKING

WITH customer_spending AS (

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

customer_percentiles AS (

    SELECT
        customer_id,

        net_spending,

        PERCENT_RANK() OVER (
            ORDER BY net_spending
        ) AS percentile_rank,

        CUME_DIST() OVER (
            ORDER BY net_spending
        ) AS cumulative_distribution

    FROM customer_spending

    WHERE net_spending > 0

)

SELECT
    p.customer_id,

    CONCAT_WS(' ', c.first_name, c.last_name)
        AS customer_name,

    ROUND(p.net_spending, 2)
        AS lifetime_net_spending,

    ROUND(
        (100 * p.percentile_rank)::numeric,
        4
    ) AS spending_percentile,

    ROUND(
        (100 * p.cumulative_distribution)::numeric,
        4
    ) AS cumulative_distribution_percentage

FROM customer_percentiles p

JOIN core.customers c
    ON p.customer_id = c.customer_id

ORDER BY
    p.net_spending DESC,
    p.customer_id

LIMIT 20;


-- Q5. CUSTOMER SPENDING CONCENTRATION
-- Calculates contribution from the top 1%, 5%,
-- 10% and 20% of positive net-spending customers.

WITH customer_spending AS (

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

ranked_customers AS (

    SELECT
        customer_id,

        net_spending,

        ROW_NUMBER() OVER (
            ORDER BY net_spending DESC, customer_id
        ) AS customer_rank,

        COUNT(*) OVER ()
            AS total_customers,

        SUM(net_spending) OVER ()
            AS total_positive_spending,

        SUM(net_spending) OVER (
            ORDER BY net_spending DESC, customer_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                AND CURRENT ROW
        ) AS cumulative_spending

    FROM customer_spending

    WHERE net_spending > 0

),

thresholds AS (

    SELECT *
    FROM (
        VALUES (1), (5), (10), (20)
    ) AS t(top_percentage)

)

SELECT
    t.top_percentage,

    r.total_customers
        AS total_positive_spending_customers,

    r.customer_rank
        AS customers_in_group,

    ROUND(r.cumulative_spending, 2)
        AS group_net_spending,

    ROUND(r.total_positive_spending, 2)
        AS total_positive_spending,

    ROUND(
        100.0 * r.cumulative_spending
        / NULLIF(r.total_positive_spending, 0),
        2
    ) AS spending_contribution_percentage

FROM thresholds t

JOIN ranked_customers r
    ON r.customer_rank = CEIL(
        r.total_customers
        * t.top_percentage / 100.0
    )

ORDER BY t.top_percentage;
