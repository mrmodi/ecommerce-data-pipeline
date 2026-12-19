"""Dimension loading module for the e-commerce analytics warehouse."""
import argparse

from psycopg2 import sql
from time import perf_counter

from src.warehouse.connections import (
    get_source_connection,
    get_warehouse_connection,
)

from src.warehouse.data_transfer import (
    transfer_query_to_temp_table,
)


CUSTOMER_COLUMNS = [
    "customer_id",
    "first_name",
    "last_name",
    "gender",
    "city",
    "state",
    "country",
    "registration_date",
    "status",
    "updated_at",
]


CUSTOMER_SOURCE_QUERY = """
    SELECT
        customer_id,
        first_name,
        last_name,
        gender,
        city,
        state,
        country,
        registration_date,
        status,
        updated_at
    FROM core.customers
"""


def load_customer_dimension():

    """Load and verify the initial SCD Type 2 customer dimension."""

    source_conn = None
    warehouse_conn = None

    start_time = perf_counter()

    print("\n" + "=" * 65)
    print("INITIAL SCD TYPE 2 CUSTOMER DIMENSION LOAD")
    print("=" * 65)

    try:

        # --------------------------------------------------
        # 1. ESTABLISH DATABASE CONNECTIONS
        # --------------------------------------------------

        source_conn = get_source_connection()
        warehouse_conn = get_warehouse_connection()

        source_conn.set_session(
            isolation_level="REPEATABLE READ",
            readonly=True,
            autocommit=False
        )

        # --------------------------------------------------
        # 2. COUNT SOURCE RECORDS
        # --------------------------------------------------

        with source_conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM core.customers;
            """)

            source_count = cur.fetchone()[0]

        if source_count == 0:
            raise RuntimeError("Source customers table is empty.")

        print(f"Source customers: {source_count:,}")

        # --------------------------------------------------
        # 3. CREATE TEMPORARY CUSTOMER TABLE
        # --------------------------------------------------

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                CREATE TEMP TABLE customer_stage (
                    customer_id BIGINT PRIMARY KEY,
                    first_name TEXT NOT NULL,
                    last_name TEXT,
                    gender TEXT,
                    city TEXT,
                    state TEXT,
                    country TEXT,
                    registration_date DATE NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
                ON COMMIT DROP;
            """)

        # --------------------------------------------------
        # 4. TRANSFER SOURCE RECORDS
        # --------------------------------------------------

        transferred_bytes = transfer_query_to_temp_table(
            source_conn=source_conn,
            warehouse_conn=warehouse_conn,
            source_query=CUSTOMER_SOURCE_QUERY,
            target_table="customer_stage",
            columns=CUSTOMER_COLUMNS
        )

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM pg_temp.customer_stage;
            """)

            staged_count = cur.fetchone()[0]

        print(f"Staged customers: {staged_count:,}")
        print(
            f"Transferred data: "
            f"{transferred_bytes / (1024 ** 2):.2f} MiB"
        )

        if source_count != staged_count:
            raise RuntimeError("Source and staged counts do not match.")

        # --------------------------------------------------
        # 5. CHECK EXISTING DIMENSION RECORDS
        # --------------------------------------------------

        with warehouse_conn.cursor() as cur:

            # Prevent concurrent writes during initial loading.

            cur.execute("""
                LOCK TABLE warehouse.dim_customer
                IN SHARE ROW EXCLUSIVE MODE;
            """)

            cur.execute("""
                SELECT COUNT(*)
                FROM warehouse.dim_customer;
            """)

            records_before = cur.fetchone()[0]

        print(f"Dimension records before load: {records_before:,}")

        # --------------------------------------------------
        # 6. INITIAL DIMENSION LOAD
        # --------------------------------------------------

        inserted_count = 0

        if records_before == 0:

            with warehouse_conn.cursor() as cur:

                cur.execute("""
                    INSERT INTO warehouse.dim_customer (
                        customer_id,
                        first_name,
                        last_name,
                        gender,
                        city,
                        state,
                        country,
                        registration_date,
                        customer_status,
                        source_updated_at,
                        effective_from,
                        effective_to,
                        is_current
                    )
                    SELECT
                        customer_id,
                        first_name,
                        last_name,
                        gender,
                        city,
                        state,
                        country,
                        registration_date,
                        status,
                        updated_at,
                        registration_date::TIMESTAMP,
                        NULL,
                        TRUE
                    FROM pg_temp.customer_stage
                    ORDER BY customer_id;
                """)

                inserted_count = cur.rowcount

        else:

            print(
                "Dimension already populated. "
                "Verifying existing initial load."
            )

        print(f"Inserted customers: {inserted_count:,}")

        # --------------------------------------------------
        # 7. VERIFY DIMENSION COUNTS
        # --------------------------------------------------

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                SELECT
                    COUNT(*),
                    COUNT(DISTINCT customer_id),
                    COUNT(*) FILTER (WHERE is_current = TRUE),
                    COUNT(*) FILTER (WHERE is_current = FALSE)
                FROM warehouse.dim_customer;
            """)

            (
                total_count,
                unique_customers,
                current_count,
                historical_count
            ) = cur.fetchone()

        # --------------------------------------------------
        # 8. VERIFY SOURCE AND DIMENSION VALUES
        # --------------------------------------------------

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM pg_temp.customer_stage AS s

                FULL OUTER JOIN warehouse.dim_customer AS d
                    ON s.customer_id = d.customer_id

                WHERE s.customer_id IS NULL
                   OR d.customer_id IS NULL

                   OR ROW(
                       s.first_name,
                       s.last_name,
                       s.gender,
                       s.city,
                       s.state,
                       s.country,
                       s.registration_date,
                       s.status,
                       s.updated_at,
                       s.registration_date::TIMESTAMP,
                       NULL::TIMESTAMP,
                       TRUE
                   )

                   IS DISTINCT FROM

                   ROW(
                       d.first_name,
                       d.last_name,
                       d.gender,
                       d.city,
                       d.state,
                       d.country,
                       d.registration_date,
                       d.customer_status,
                       d.source_updated_at,
                       d.effective_from,
                       d.effective_to,
                       d.is_current
                   );
            """)

            mismatched_records = cur.fetchone()[0]

        # --------------------------------------------------
        # 9. FINAL VERIFICATION
        # --------------------------------------------------

        checks = {
            "source_stage_counts_match":
                source_count == staged_count,

            "source_dimension_counts_match":
                source_count == total_count,

            "unique_customer_count_valid":
                unique_customers == source_count,

            "current_version_count_valid":
                current_count == source_count,

            "no_historical_versions":
                historical_count == 0,

            "source_dimension_values_match":
                mismatched_records == 0,

            "insertion_accounting_valid":
                records_before + inserted_count == total_count,
        }

        print("\n" + "=" * 65)
        print("CUSTOMER DIMENSION VERIFICATION")
        print("=" * 65)

        print(f"Total dimension records: {total_count:,}")
        print(f"Unique customers: {unique_customers:,}")
        print(f"Current versions: {current_count:,}")
        print(f"Historical versions: {historical_count:,}")
        print(f"Mismatched records: {mismatched_records:,}")

        print("-" * 65)

        for check_name, passed in checks.items():

            status = "PASS" if passed else "FAIL"

            print(f"{check_name:<45} | {status}")

        passed_checks = sum(checks.values())

        if not all(checks.values()):

            raise RuntimeError(
                "Initial customer dimension verification failed. "
                "The existing dimension may contain changed records "
                "or SCD Type 2 history."
            )

        # --------------------------------------------------
        # 10. COMPLETE TRANSACTIONS
        # --------------------------------------------------

        source_conn.rollback()
        warehouse_conn.commit()

        elapsed_time = perf_counter() - start_time

        print("-" * 65)
        print(f"Passed checks: {passed_checks}/{len(checks)}")
        print("Status: PASSED")
        print("Source records modified: None")
        print(f"Execution time: {elapsed_time:.4f}s")
        print("=" * 65)

        return True

    except Exception:

        if warehouse_conn is not None:
            warehouse_conn.rollback()

        if source_conn is not None:
            source_conn.rollback()

        print("Customer dimension load failed.")
        print("Uncommitted warehouse changes rolled back.")

        raise

    finally:

        if warehouse_conn is not None:
            warehouse_conn.close()

        if source_conn is not None:
            source_conn.close()


# ==================================================
# REUSABLE INITIAL DIMENSION LOADER
# ==================================================


def load_reference_dimension(
    dimension_name,
    source_query,
    columns
):
    """Load a non-versioned dimension and verify identical replay."""

    source_conn = None
    warehouse_conn = None

    start_time = perf_counter()

    source_query = source_query.strip().rstrip(";")

    target_table = sql.Identifier(
        "warehouse",
        dimension_name
    )

    column_list = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in columns
    )

    print("\n" + "=" * 65)
    print(f"DIMENSION LOAD: {dimension_name}")
    print("=" * 65)

    try:

        # 1. Establish database connections.

        source_conn = get_source_connection()
        warehouse_conn = get_warehouse_connection()

        source_conn.set_session(
            isolation_level="REPEATABLE READ",
            readonly=True,
            autocommit=False
        )

        # 2. Count source query results.

        with source_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM ({query}) AS source_records;
                """).format(
                    query=sql.SQL(source_query)
                )
            )

            source_count = cur.fetchone()[0]

        if source_count == 0:
            raise RuntimeError("Source query returned no records.")

        print(f"Source records: {source_count:,}")

        # 3. Create temporary table using destination column types.

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    CREATE TEMP TABLE reference_stage
                    ON COMMIT DROP
                    AS
                    SELECT {columns}
                    FROM {table}
                    WITH NO DATA;
                """).format(
                    columns=column_list,
                    table=target_table
                )
            )

        # 4. Transfer records into the temporary table.

        transferred_bytes = transfer_query_to_temp_table(
            source_conn=source_conn,
            warehouse_conn=warehouse_conn,
            source_query=source_query,
            target_table="reference_stage",
            columns=columns
        )

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM pg_temp.reference_stage;
            """)

            staged_count = cur.fetchone()[0]

        print(f"Staged records: {staged_count:,}")
        print(
            f"Transferred data: "
            f"{transferred_bytes / (1024 ** 2):.4f} MiB"
        )

        if source_count != staged_count:
            raise RuntimeError("Source and staged counts do not match.")

        # 5. Check existing dimension records.

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    LOCK TABLE {table}
                    IN SHARE ROW EXCLUSIVE MODE;
                """).format(
                    table=target_table
                )
            )

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM {table};
                """).format(
                    table=target_table
                )
            )

            records_before = cur.fetchone()[0]

        print(f"Dimension records before load: {records_before:,}")

        # 6. Load the dimension if it is empty.

        inserted_count = 0

        if records_before == 0:

            with warehouse_conn.cursor() as cur:

                cur.execute(
                    sql.SQL("""
                        INSERT INTO {table} ({columns})
                        SELECT {columns}
                        FROM pg_temp.reference_stage;
                    """).format(
                        table=target_table,
                        columns=column_list
                    )
                )

                inserted_count = cur.rowcount

        else:

            print(
                "Dimension already populated. "
                "Verifying existing initial load."
            )

        print(f"Inserted records: {inserted_count:,}")

        # 7. Verify destination record count.

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM {table};
                """).format(
                    table=target_table
                )
            )

            target_count = cur.fetchone()[0]

        # 8. Compare source and destination values.

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM (
                        (
                            SELECT {columns}
                            FROM pg_temp.reference_stage

                            EXCEPT ALL

                            SELECT {columns}
                            FROM {table}
                        )

                        UNION ALL

                        (
                            SELECT {columns}
                            FROM {table}

                            EXCEPT ALL

                            SELECT {columns}
                            FROM pg_temp.reference_stage
                        )
                    ) AS differences;
                """).format(
                    columns=column_list,
                    table=target_table
                )
            )

            difference_count = cur.fetchone()[0]

        # 9. Final verification.

        checks = {
            "source_stage_counts_match":
                source_count == staged_count,

            "source_dimension_counts_match":
                source_count == target_count,

            "source_dimension_values_match":
                difference_count == 0,

            "insertion_accounting_valid":
                records_before + inserted_count == target_count,
        }

        print("\n" + "=" * 65)
        print("DIMENSION VERIFICATION")
        print("=" * 65)

        print(f"Total dimension records: {target_count:,}")
        print(f"Unmatched row occurrences: {difference_count:,}")

        print("-" * 65)

        for check_name, passed in checks.items():

            status = "PASS" if passed else "FAIL"

            print(f"{check_name:<45} | {status}")

        if not all(checks.values()):

            raise RuntimeError(
                "Dimension verification failed. "
                "Existing records may differ from the source."
            )

        # 10. Complete transactions.

        source_conn.rollback()
        warehouse_conn.commit()

        elapsed_time = perf_counter() - start_time

        print("-" * 65)
        print(f"Passed checks: {sum(checks.values())}/{len(checks)}")
        print("Status: PASSED")
        print("Source records modified: None")
        print(f"Execution time: {elapsed_time:.4f}s")
        print("=" * 65)

        return True

    except Exception:

        if warehouse_conn is not None:
            warehouse_conn.rollback()

        if source_conn is not None:
            source_conn.rollback()

        print("Dimension load failed.")
        print("Uncommitted warehouse changes rolled back.")

        raise

    finally:

        if warehouse_conn is not None:
            warehouse_conn.close()

        if source_conn is not None:
            source_conn.close()


# ==================================================
# PRODUCT DIMENSION LOADER
# ==================================================


def load_product_dimension():

    columns = [
        "product_id",
        "sku",
        "product_name",
        "category",
        "subcategory",
        "brand",
        "is_active",
        "source_updated_at",
    ]

    source_query = """
        SELECT
            product_id,
            sku,
            product_name,
            category,
            subcategory,
            brand,
            is_active,
            updated_at AS source_updated_at
        FROM core.products
    """

    return load_reference_dimension(
        dimension_name="dim_product",
        source_query=source_query,
        columns=columns
    )


# ==================================================
# ORDER_STATUS DIMENSION LOADER
# ==================================================

def load_order_status_dimension():

    columns = [
        "order_status",
    ]

    source_query = """
        SELECT DISTINCT order_status
        FROM core.orders
    """

    return load_reference_dimension(
        dimension_name="dim_order_status",
        source_query=source_query,
        columns=columns
    )

# ==================================================
# SHIPPING_LOCATION DIMENSION LOADER
# ==================================================

def load_shipping_location_dimension():

    columns = [
        "shipping_city",
        "shipping_state",
        "shipping_pincode",
    ]

    source_query = """
        SELECT DISTINCT
            shipping_city,
            shipping_state,
            shipping_pincode
        FROM core.orders
    """

    return load_reference_dimension(
        dimension_name="dim_shipping_location",
        source_query=source_query,
        columns=columns
    )

# ==================================================
# PAYMENT DETAILS DIMENSION LOADER
# ==================================================

def load_payment_details_dimension():

    columns = [
        "payment_method",
        "payment_gateway",
        "payment_status",
        "transaction_type",
    ]

    source_query = """
        SELECT DISTINCT
            payment_method,
            payment_gateway,
            payment_status,
            transaction_type
        FROM core.payments
    """

    return load_reference_dimension(
        dimension_name="dim_payment_details",
        source_query=source_query,
        columns=columns
    )

# ==================================================
# COMMAND LINE ENTERY POINT
# ==================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Load e-commerce warehouse dimensions."
    )

    loaders = {
        "customer": load_customer_dimension,
        "product": load_product_dimension,
        "order_status": load_order_status_dimension,
        "shipping_location": load_shipping_location_dimension,
        "payment_details": load_payment_details_dimension,
    }

    parser.add_argument(
        "dimension",
        choices=list(loaders.keys()),
        nargs="?",
        default="customer"
    )

    args = parser.parse_args()

    loaders[args.dimension]()