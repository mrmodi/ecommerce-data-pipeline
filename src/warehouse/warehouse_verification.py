"""Consolidated source-to-warehouse verification."""

import json

from datetime import date, datetime, timezone
from time import perf_counter

from src.config.settings import REPORTS_DIR

from src.warehouse.connections import (
    get_source_connection,
    get_warehouse_connection,
)


# ==================================================
# EXPECTED INITIAL WAREHOUSE RECORD COUNTS
# ==================================================


EXPECTED_COUNTS = {
    "dim_date": 2557,
    "dim_customer": 496969,
    "dim_product": 98752,
    "dim_order_status": 7,
    "dim_shipping_location": 110,
    "dim_payment_details": 102,
    "fact_orders": 1966457,
    "fact_order_items": 4806314,
    "fact_payments": 2329619,
}


# ==================================================
# SOURCE RECORD COUNTS
# ==================================================


SOURCE_COUNTS_QUERY = """
    SELECT 'dim_date', 2557::BIGINT

    UNION ALL

    SELECT 'dim_customer', COUNT(*)
    FROM core.customers

    UNION ALL

    SELECT 'dim_product', COUNT(*)
    FROM core.products

    UNION ALL

    SELECT 'dim_order_status',
           COUNT(DISTINCT order_status)
    FROM core.orders

    UNION ALL

    SELECT 'dim_shipping_location',
           COUNT(DISTINCT (
               shipping_city,
               shipping_state,
               shipping_pincode
           ))
    FROM core.orders

    UNION ALL

    SELECT 'dim_payment_details',
           COUNT(DISTINCT (
               payment_method,
               payment_gateway,
               payment_status,
               transaction_type
           ))
    FROM core.payments

    UNION ALL

    SELECT 'fact_orders', COUNT(*)
    FROM core.orders

    UNION ALL

    SELECT 'fact_order_items', COUNT(*)
    FROM core.order_items

    UNION ALL

    SELECT 'fact_payments', COUNT(*)
    FROM core.payments
"""


# ==================================================
# WAREHOUSE RECORD COUNTS
# ==================================================


WAREHOUSE_COUNTS_QUERY = """
    SELECT 'dim_date', COUNT(*)
    FROM warehouse.dim_date

    UNION ALL

    SELECT 'dim_customer', COUNT(*)
    FROM warehouse.dim_customer

    UNION ALL

    SELECT 'dim_product', COUNT(*)
    FROM warehouse.dim_product

    UNION ALL

    SELECT 'dim_order_status', COUNT(*)
    FROM warehouse.dim_order_status

    UNION ALL

    SELECT 'dim_shipping_location', COUNT(*)
    FROM warehouse.dim_shipping_location

    UNION ALL

    SELECT 'dim_payment_details', COUNT(*)
    FROM warehouse.dim_payment_details

    UNION ALL

    SELECT 'fact_orders', COUNT(*)
    FROM warehouse.fact_orders

    UNION ALL

    SELECT 'fact_order_items', COUNT(*)
    FROM warehouse.fact_order_items

    UNION ALL

    SELECT 'fact_payments', COUNT(*)
    FROM warehouse.fact_payments
"""


# ==================================================
# FINANCIAL RECONCILIATION QUERIES
# ==================================================


SOURCE_ORDERS_FINANCIAL = """
    SELECT
        COUNT(*),
        SUM(subtotal),
        SUM(discount_amount),
        SUM(tax_amount),
        SUM(shipping_charge),
        SUM(total_amount)
    FROM core.orders
"""


WAREHOUSE_ORDERS_FINANCIAL = """
    SELECT
        SUM(order_count),
        SUM(subtotal),
        SUM(discount_amount),
        SUM(tax_amount),
        SUM(shipping_charge),
        SUM(total_amount)
    FROM warehouse.fact_orders
"""


SOURCE_ITEMS_FINANCIAL = """
    SELECT
        COUNT(*),
        SUM(quantity),
        SUM(subtotal),
        SUM(discount_amount),
        SUM(tax_amount),
        SUM(subtotal - discount_amount),
        SUM(total_amount)
    FROM core.order_items
"""


WAREHOUSE_ITEMS_FINANCIAL = """
    SELECT
        SUM(order_item_count),
        SUM(quantity),
        SUM(subtotal),
        SUM(discount_amount),
        SUM(tax_amount),
        SUM(net_merchandise_amount),
        SUM(total_amount)
    FROM warehouse.fact_order_items
"""


SOURCE_PAYMENTS_FINANCIAL = """
    SELECT
        COUNT(*),

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
        ),

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
        ),

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
              AND payment_status = 'Success'
        ),

        COUNT(*) FILTER (
            WHERE transaction_type = 'Payment'
              AND payment_status = 'Failed'
        ),

        COUNT(*) FILTER (
            WHERE transaction_type = 'Refund'
              AND payment_status = 'Success'
        ),

        SUM(
            CASE
                WHEN transaction_type = 'Payment'
                 AND payment_status = 'Success'
                THEN payment_amount
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN transaction_type = 'Payment'
                 AND payment_status = 'Failed'
                THEN payment_amount
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN transaction_type = 'Refund'
                 AND payment_status = 'Success'
                THEN payment_amount
                ELSE 0
            END
        ),

        SUM(
            CASE
                WHEN transaction_type = 'Payment'
                 AND payment_status = 'Success'
                THEN payment_amount

                WHEN transaction_type = 'Refund'
                 AND payment_status = 'Success'
                THEN -payment_amount

                ELSE 0
            END
        )

    FROM core.payments
"""


WAREHOUSE_PAYMENTS_FINANCIAL = """
    SELECT
        SUM(transaction_count),
        SUM(payment_count),
        SUM(refund_count),
        SUM(successful_payment_count),
        SUM(failed_payment_count),
        SUM(successful_refund_count),
        SUM(successful_payment_amount),
        SUM(failed_payment_amount),
        SUM(successful_refund_amount),
        SUM(net_collected_amount)
    FROM warehouse.fact_payments
"""


# ==================================================
# QUERY AND VERIFICATION HELPERS
# ==================================================


def fetch_one(conn, query):

    with conn.cursor() as cur:

        cur.execute(query)

        return cur.fetchone()


def fetch_all(conn, query):

    with conn.cursor() as cur:

        cur.execute(query)

        return cur.fetchall()


def record_check(checks, name, expected, actual):

    passed = expected == actual

    checks.append({
        "check": name,
        "expected": expected,
        "actual": actual,
        "passed": passed,
    })

    print(
        f"{name:<55} | "
        f"{'PASS' if passed else 'FAIL'}"
    )

    return passed


# ==================================================
# CONSOLIDATED WAREHOUSE VERIFICATION
# ==================================================


def verify_warehouse():

    source_conn = None
    warehouse_conn = None

    checks = []

    start_time = perf_counter()

    print("\n" + "=" * 75)
    print("CONSOLIDATED WAREHOUSE VERIFICATION")
    print("=" * 75)

    try:

        # --------------------------------------------------
        # 1. READ-ONLY DATABASE CONNECTIONS
        # --------------------------------------------------

        source_conn = get_source_connection()

        warehouse_conn = get_warehouse_connection()

        for conn in (source_conn, warehouse_conn):

            conn.set_session(
                isolation_level="REPEATABLE READ",
                readonly=True,
                autocommit=False
            )

        record_check(
            checks,
            "source_connection_read_only",
            ("ecommerce_db", "on"),
            (
                fetch_one(
                    source_conn,
                    "SELECT current_database();"
                )[0],
                fetch_one(
                    source_conn,
                    "SHOW transaction_read_only;"
                )[0]
            )
        )

        record_check(
            checks,
            "warehouse_connection_read_only",
            ("ecommerce_analytics_db", "on"),
            (
                fetch_one(
                    warehouse_conn,
                    "SELECT current_database();"
                )[0],
                fetch_one(
                    warehouse_conn,
                    "SHOW transaction_read_only;"
                )[0]
            )
        )

        if not all(check["passed"] for check in checks):

            raise RuntimeError(
                "Database verification failed."
            )

        # --------------------------------------------------
        # 2. RECORD COUNT VERIFICATION
        # --------------------------------------------------

        print("\nRECORD COUNT VERIFICATION")
        print("-" * 75)

        source_counts = dict(
            fetch_all(
                source_conn,
                SOURCE_COUNTS_QUERY
            )
        )

        warehouse_counts = dict(
            fetch_all(
                warehouse_conn,
                WAREHOUSE_COUNTS_QUERY
            )
        )

        record_check(
            checks,
            "initial_source_baseline_verified",
            EXPECTED_COUNTS,
            source_counts
        )

        for table_name in EXPECTED_COUNTS:

            record_check(
                checks,
                f"{table_name}_record_count",
                source_counts[table_name],
                warehouse_counts[table_name]
            )

        dimension_total = sum(
            count
            for table, count in warehouse_counts.items()
            if table.startswith("dim_")
        )

        fact_total = sum(
            count
            for table, count in warehouse_counts.items()
            if table.startswith("fact_")
        )

        # --------------------------------------------------
        # 3. DATE DIMENSION VERIFICATION
        # --------------------------------------------------

        print("\nDIMENSION VERIFICATION")
        print("-" * 75)

        date_result = fetch_one(
            warehouse_conn,
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT date_key),
                COUNT(DISTINCT full_date),
                MIN(full_date),
                MAX(full_date)
            FROM warehouse.dim_date;
            """
        )

        record_check(
            checks,
            "date_dimension_coverage_valid",
            (
                2557,
                2557,
                2557,
                date(2020, 1, 1),
                date(2026, 12, 31)
            ),
            date_result
        )

        # --------------------------------------------------
        # 4. CUSTOMER SCD VERIFICATION
        # --------------------------------------------------

        customer_result = fetch_one(
            warehouse_conn,
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT customer_id),

                COUNT(*) FILTER (
                    WHERE is_current
                ),

                COUNT(*) FILTER (
                    WHERE NOT is_current
                )

            FROM warehouse.dim_customer;
            """
        )

        expected_customers = source_counts["dim_customer"]

        record_check(
            checks,
            "customer_initial_versions_valid",
            (
                expected_customers,
                expected_customers,
                expected_customers,
                0
            ),
            customer_result
        )

        # --------------------------------------------------
        # 5. FINANCIAL RECONCILIATION
        # --------------------------------------------------

        print("\nFINANCIAL RECONCILIATION")
        print("-" * 75)

        orders_source = fetch_one(
            source_conn,
            SOURCE_ORDERS_FINANCIAL
        )

        orders_warehouse = fetch_one(
            warehouse_conn,
            WAREHOUSE_ORDERS_FINANCIAL
        )

        record_check(
            checks,
            "orders_financial_totals_match",
            orders_source,
            orders_warehouse
        )

        items_source = fetch_one(
            source_conn,
            SOURCE_ITEMS_FINANCIAL
        )

        items_warehouse = fetch_one(
            warehouse_conn,
            WAREHOUSE_ITEMS_FINANCIAL
        )

        record_check(
            checks,
            "order_items_financial_totals_match",
            items_source,
            items_warehouse
        )

        payments_source = fetch_one(
            source_conn,
            SOURCE_PAYMENTS_FINANCIAL
        )

        payments_warehouse = fetch_one(
            warehouse_conn,
            WAREHOUSE_PAYMENTS_FINANCIAL
        )

        record_check(
            checks,
            "payments_financial_totals_match",
            payments_source,
            payments_warehouse
        )

        # --------------------------------------------------
        # 6. ORDER STATUS DISTRIBUTION
        # --------------------------------------------------

        source_status = fetch_all(
            source_conn,
            """
            SELECT
                order_status,
                COUNT(*),
                SUM(total_amount)
            FROM core.orders
            GROUP BY order_status
            ORDER BY order_status;
            """
        )

        warehouse_status = fetch_all(
            warehouse_conn,
            """
            SELECT
                d.order_status,
                COUNT(*),
                SUM(f.total_amount)

            FROM warehouse.fact_orders AS f

            JOIN warehouse.dim_order_status AS d
                ON f.order_status_key = d.order_status_key

            GROUP BY d.order_status
            ORDER BY d.order_status;
            """
        )

        record_check(
            checks,
            "order_status_distribution_matches",
            source_status,
            warehouse_status
        )

        # --------------------------------------------------
        # 7. PAYMENT DISTRIBUTION
        # --------------------------------------------------

        source_payment_distribution = fetch_all(
            source_conn,
            """
            SELECT
                payment_method,
                payment_gateway,
                payment_status,
                transaction_type,
                COUNT(*),
                SUM(payment_amount)
            FROM core.payments
            GROUP BY
                payment_method,
                payment_gateway,
                payment_status,
                transaction_type
            ORDER BY 1, 2, 3, 4;
            """
        )

        warehouse_payment_distribution = fetch_all(
            warehouse_conn,
            """
            SELECT
                d.payment_method,
                d.payment_gateway,
                d.payment_status,
                d.transaction_type,
                COUNT(*),
                SUM(f.payment_amount)

            FROM warehouse.fact_payments AS f

            JOIN warehouse.dim_payment_details AS d
                ON f.payment_details_key = d.payment_details_key

            GROUP BY
                d.payment_method,
                d.payment_gateway,
                d.payment_status,
                d.transaction_type
            ORDER BY 1, 2, 3, 4;
            """
        )

        record_check(
            checks,
            "payment_distribution_matches",
            source_payment_distribution,
            warehouse_payment_distribution
        )

        # --------------------------------------------------
        # 8. SCD POINT-IN-TIME RELATIONSHIPS
        # --------------------------------------------------

        print("\nWAREHOUSE INTEGRITY VERIFICATION")
        print("-" * 75)

        invalid_customer_versions = fetch_one(
            warehouse_conn,
            """
            WITH fact_events AS (

                SELECT
                    customer_key,
                    order_date AS event_date
                FROM warehouse.fact_orders

                UNION ALL

                SELECT
                    customer_key,
                    order_date
                FROM warehouse.fact_order_items

                UNION ALL

                SELECT
                    customer_key,
                    payment_date
                FROM warehouse.fact_payments
            )

            SELECT COUNT(*)

            FROM fact_events AS f

            LEFT JOIN warehouse.dim_customer AS c
                ON f.customer_key = c.customer_key

            WHERE c.customer_key IS NULL

               OR f.event_date < c.effective_from

               OR (
                   c.effective_to IS NOT NULL
                   AND f.event_date >= c.effective_to
               );
            """
        )[0]

        record_check(
            checks,
            "all_fact_customer_versions_valid",
            0,
            invalid_customer_versions
        )

        # --------------------------------------------------
        # 9. ORDER ITEM CROSS-FACT CONSISTENCY
        # --------------------------------------------------

        inconsistent_items = fetch_one(
            warehouse_conn,
            """
            SELECT COUNT(*)

            FROM warehouse.fact_order_items AS i

            LEFT JOIN warehouse.fact_orders AS o
                ON i.order_id = o.order_id

            WHERE o.order_id IS NULL

               OR i.customer_key IS DISTINCT FROM
                  o.customer_key

               OR i.date_key IS DISTINCT FROM
                  o.date_key

               OR i.order_status_key IS DISTINCT FROM
                  o.order_status_key

               OR i.order_date IS DISTINCT FROM
                  o.order_date;
            """
        )[0]

        record_check(
            checks,
            "order_item_cross_fact_consistency",
            0,
            inconsistent_items
        )

        # --------------------------------------------------
        # 10. PAYMENT CROSS-FACT CONSISTENCY
        # --------------------------------------------------

        inconsistent_payments = fetch_one(
            warehouse_conn,
            """
            SELECT COUNT(*)

            FROM warehouse.fact_payments AS p

            LEFT JOIN warehouse.fact_orders AS o
                ON p.order_id = o.order_id

            LEFT JOIN warehouse.dim_customer AS pc
                ON p.customer_key = pc.customer_key

            LEFT JOIN warehouse.dim_customer AS oc
                ON o.customer_key = oc.customer_key

            WHERE o.order_id IS NULL

               OR pc.customer_id IS DISTINCT FROM
                  oc.customer_id;
            """
        )[0]

        record_check(
            checks,
            "payment_cross_fact_consistency",
            0,
            inconsistent_payments
        )

        # --------------------------------------------------
        # 11. REFUND REFERENCE VERIFICATION
        # --------------------------------------------------

        missing_original_payments = fetch_one(
            warehouse_conn,
            """
            SELECT COUNT(*)

            FROM warehouse.fact_payments AS p

            LEFT JOIN warehouse.fact_payments AS original
                ON p.original_payment_id =
                   original.payment_id

            WHERE p.original_payment_id IS NOT NULL
              AND original.payment_id IS NULL;
            """
        )[0]

        record_check(
            checks,
            "refund_original_payment_references_valid",
            0,
            missing_original_payments
        )

        # --------------------------------------------------
        # 12. FOREIGN KEY CONSTRAINT VERIFICATION
        # --------------------------------------------------

        foreign_keys = fetch_one(
            warehouse_conn,
            """
            SELECT
                COUNT(*),

                COUNT(*) FILTER (
                    WHERE c.convalidated
                )

            FROM pg_constraint AS c

            JOIN pg_class AS t
                ON c.conrelid = t.oid

            JOIN pg_namespace AS n
                ON t.relnamespace = n.oid

            WHERE n.nspname = 'warehouse'

              AND t.relname IN (
                  'fact_orders',
                  'fact_order_items',
                  'fact_payments'
              )

              AND c.contype = 'f';
            """
        )

        record_check(
            checks,
            "warehouse_foreign_keys_validated",
            (11, 11),
            foreign_keys
        )

        # --------------------------------------------------
        # 13. END READ-ONLY TRANSACTIONS
        # --------------------------------------------------

        source_conn.rollback()

        warehouse_conn.rollback()

    finally:

        if warehouse_conn is not None:
            warehouse_conn.close()

        if source_conn is not None:
            source_conn.close()

    # --------------------------------------------------
    # 14. GENERATE FINAL REPORT
    # --------------------------------------------------

    passed_checks = sum(
        check["passed"]
        for check in checks
    )

    total_checks = len(checks)

    failed_checks = total_checks - passed_checks

    all_passed = failed_checks == 0

    elapsed_time = perf_counter() - start_time

    report = {
        "report_name": "Initial warehouse verification",

        "generated_at":
            datetime.now(timezone.utc).isoformat(),

        "status":
            "Passed" if all_passed else "Failed",

        "source_database": "ecommerce_db",

        "warehouse_database": "ecommerce_analytics_db",

        "database_access": "Read-only",

        "source_expected_warehouse_counts": source_counts,

        "warehouse_counts": warehouse_counts,

        "dimension_records": dimension_total,

        "fact_records": fact_total,

        "total_warehouse_records":
            dimension_total + fact_total,

        "financial_summary": {
            "orders": {
                "order_count": orders_warehouse[0],
                "subtotal": orders_warehouse[1],
                "discount_amount": orders_warehouse[2],
                "tax_amount": orders_warehouse[3],
                "shipping_charge": orders_warehouse[4],
                "total_amount": orders_warehouse[5],
            },

            "order_items": {
                "item_count": items_warehouse[0],
                "quantity": items_warehouse[1],
                "subtotal": items_warehouse[2],
                "discount_amount": items_warehouse[3],
                "tax_amount": items_warehouse[4],
                "net_merchandise_amount":
                    items_warehouse[5],
                "total_amount": items_warehouse[6],
            },

            "payments": {
                "transaction_count": payments_warehouse[0],
                "payment_count": payments_warehouse[1],
                "refund_count": payments_warehouse[2],
                "successful_payment_count":
                    payments_warehouse[3],
                "failed_payment_count":
                    payments_warehouse[4],
                "successful_refund_count":
                    payments_warehouse[5],
                "successful_payment_amount":
                    payments_warehouse[6],
                "failed_payment_amount":
                    payments_warehouse[7],
                "successful_refund_amount":
                    payments_warehouse[8],
                "net_collected_amount":
                    payments_warehouse[9],
            },
        },

        "verification": {
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "total_checks": total_checks,
            "checks": checks,
        },

        "limitations": [
            (
                "Initial customer history uses the "
                "available customer snapshot with "
                "registration_date as effective_from."
            ),
            (
                "True historical customer attribute "
                "versions before warehouse initialization "
                "are not available."
            ),
            (
                "Source and warehouse use independent "
                "read-only snapshots. Source data must "
                "remain unchanged during initial loading "
                "and verification."
            ),
            (
                "Financial reconciliation compares source "
                "and warehouse totals and distributions. "
                "It does not assert that all original "
                "business transactions are reconciled."
            ),
        ],

        "database_records_modified": False,

        "execution_time_seconds":
            round(elapsed_time, 4),
    }

    report_directory = REPORTS_DIR / "warehouse"

    report_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = (
        report_directory
        / "initial_warehouse_verification.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            default=str
        )

    # --------------------------------------------------
    # 15. FINAL CONSOLE SUMMARY
    # --------------------------------------------------

    print("\n" + "=" * 75)
    print("FINAL WAREHOUSE SUMMARY")
    print("=" * 75)

    for table_name, count in warehouse_counts.items():

        print(f"{table_name:<30} | {count:>12,}")

    print("-" * 75)

    print(f"Dimension records: {dimension_total:,}")
    print(f"Fact records: {fact_total:,}")

    print(
        f"Total warehouse records: "
        f"{dimension_total + fact_total:,}"
    )

    print(
        f"Passed checks: "
        f"{passed_checks}/{total_checks}"
    )

    print(f"Failed checks: {failed_checks}")

    print(
        f"Status: "
        f"{'PASSED' if all_passed else 'FAILED'}"
    )

    print("Database records modified: None")

    print(f"Execution time: {elapsed_time:.4f}s")

    print(f"Report: {report_path}")

    print("=" * 75)

    return all_passed


if __name__ == "__main__":

    raise SystemExit(
        0 if verify_warehouse() else 1
    )