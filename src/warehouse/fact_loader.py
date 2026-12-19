"""Fact table loading module for the e-commerce analytics warehouse."""

import argparse

from time import perf_counter

from psycopg2 import sql

from src.warehouse.connections import (
    get_source_connection,
    get_warehouse_connection,
)

from src.warehouse.data_transfer import (
    transfer_query_to_temp_table,
)


# ==================================================
# REUSABLE INITIAL FACT LOADER
# ==================================================


def load_fact_table(
    fact_name,
    source_table,
    source_query,
    source_columns,
    stage_definition,
    mapping_query,
    fact_columns,
    fact_key,
    dimension_keys
):

    """Load fact records, verify dimension lookups and support replay."""

    source_conn = None
    warehouse_conn = None

    start_time = perf_counter()

    target_table = sql.Identifier("warehouse", fact_name)

    column_list = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in fact_columns
    )

    missing_key_condition = sql.SQL(" OR ").join(
        sql.SQL("{} IS NULL").format(sql.Identifier(column))
        for column in dimension_keys
    )

    mapped_columns = sql.SQL(", ").join(
        sql.Identifier("m", column)
        for column in fact_columns
    )

    target_columns = sql.SQL(", ").join(
        sql.Identifier("f", column)
        for column in fact_columns
    )

    print("\n" + "=" * 70)
    print(f"FACT TABLE LOAD: {fact_name}")
    print("=" * 70)

    try:

        # --------------------------------------------------
        # 1. DATABASE CONNECTIONS
        # --------------------------------------------------

        source_conn = get_source_connection()
        warehouse_conn = get_warehouse_connection()

        source_conn.set_session(
            isolation_level="REPEATABLE READ",
            readonly=True,
            autocommit=False
        )

        # --------------------------------------------------
        # 2. SOURCE RECORD COUNT
        # --------------------------------------------------

        with source_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM {table};
                """).format(
                    table=sql.Identifier("core", source_table)
                )
            )

            source_count = cur.fetchone()[0]

        if source_count == 0:
            raise RuntimeError("Source table is empty.")

        print(f"Source records: {source_count:,}")

        # --------------------------------------------------
        # 3. CREATE SOURCE STAGING TABLE
        # --------------------------------------------------

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    CREATE TEMP TABLE fact_source_stage (
                        {definition}
                    )
                    ON COMMIT DROP;
                """).format(
                    definition=sql.SQL(stage_definition)
                )
            )

        # --------------------------------------------------
        # 4. TRANSFER SOURCE DATA
        # --------------------------------------------------

        transferred_bytes = transfer_query_to_temp_table(
            source_conn=source_conn,
            warehouse_conn=warehouse_conn,
            source_query=source_query,
            target_table="fact_source_stage",
            columns=source_columns
        )

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM pg_temp.fact_source_stage;
            """)

            staged_count = cur.fetchone()[0]

            cur.execute("""
                ANALYZE pg_temp.fact_source_stage;
            """)

        print(f"Staged records: {staged_count:,}")
        print(
            f"Transferred data: "
            f"{transferred_bytes / (1024 ** 2):.2f} MiB"
        )

        if staged_count != source_count:
            raise RuntimeError("Source and staged counts do not match.")

        # --------------------------------------------------
        # 5. RESOLVE DIMENSION SURROGATE KEYS
        # --------------------------------------------------

        print("Resolving dimension surrogate keys...")

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    CREATE TEMP TABLE fact_mapped_stage
                    ON COMMIT DROP
                    AS
                    {mapping_query};
                """).format(
                    mapping_query=sql.SQL(
                        mapping_query.strip().rstrip(";")
                    )
                )
            )

            cur.execute(
                sql.SQL("""
                    SELECT
                        COUNT(*),
                        COUNT(DISTINCT {fact_key}),
                        COUNT(*) FILTER (
                            WHERE {missing_keys}
                        )
                    FROM pg_temp.fact_mapped_stage;
                """).format(
                    fact_key=sql.Identifier(fact_key),
                    missing_keys=missing_key_condition
                )
            )

            (
                mapped_count,
                unique_fact_count,
                missing_dimension_count
            ) = cur.fetchone()

        print(f"Mapped fact records: {mapped_count:,}")
        print(f"Unique fact identifiers: {unique_fact_count:,}")
        print(f"Missing dimension lookups: {missing_dimension_count:,}")

        if mapped_count != staged_count:
            raise RuntimeError("Dimension mapping changed record counts.")

        if unique_fact_count != mapped_count:
            raise RuntimeError("Duplicate fact identifiers detected.")

        if missing_dimension_count != 0:
            raise RuntimeError("Unresolved dimension keys detected.")

        # Improve statistics and enforce uniqueness
        # on the transformed temporary dataset.

        with warehouse_conn.cursor() as cur:

            cur.execute(
                sql.SQL("""
                    ALTER TABLE pg_temp.fact_mapped_stage
                    ADD PRIMARY KEY ({fact_key});
                """).format(
                    fact_key=sql.Identifier(fact_key)
                )
            )

            cur.execute("""
                ANALYZE pg_temp.fact_mapped_stage;
            """)

        # --------------------------------------------------
        # 6. CHECK EXISTING FACT TABLE
        # --------------------------------------------------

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

        print(f"Fact records before load: {records_before:,}")

        # --------------------------------------------------
        # 7. LOAD FACT RECORDS
        # --------------------------------------------------

        inserted_count = 0

        if records_before == 0:

            print("Loading fact records...")

            with warehouse_conn.cursor() as cur:

                cur.execute(
                    sql.SQL("""
                        INSERT INTO {table} ({columns})
                        SELECT {columns}
                        FROM pg_temp.fact_mapped_stage;
                    """).format(
                        table=target_table,
                        columns=column_list
                    )
                )

                inserted_count = cur.rowcount

        else:

            print(
                "Fact table already populated. "
                "Verifying existing initial load."
            )

        print(f"Inserted fact records: {inserted_count:,}")

        # --------------------------------------------------
        # 8. VERIFY FACT COUNTS AND VALUES
        # --------------------------------------------------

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

            cur.execute(
                sql.SQL("""
                    SELECT COUNT(*)
                    FROM pg_temp.fact_mapped_stage AS m

                    FULL OUTER JOIN {table} AS f
                        ON m.{fact_key} = f.{fact_key}

                    WHERE m.{fact_key} IS NULL
                       OR f.{fact_key} IS NULL
                       OR ROW({mapped_columns})
                          IS DISTINCT FROM
                          ROW({target_columns});
                """).format(
                    table=target_table,
                    fact_key=sql.Identifier(fact_key),
                    mapped_columns=mapped_columns,
                    target_columns=target_columns
                )
            )

            mismatched_records = cur.fetchone()[0]

        # --------------------------------------------------
        # 9. FINAL VERIFICATION
        # --------------------------------------------------

        checks = {
            "source_stage_counts_match":
                source_count == staged_count,

            "stage_mapped_counts_match":
                staged_count == mapped_count,

            "unique_fact_identifiers":
                unique_fact_count == mapped_count,

            "all_dimension_keys_resolved":
                missing_dimension_count == 0,

            "source_fact_counts_match":
                source_count == target_count,

            "mapped_fact_values_match":
                mismatched_records == 0,

            "insertion_accounting_valid":
                records_before + inserted_count == target_count,
        }

        print("\n" + "=" * 70)
        print("FACT TABLE VERIFICATION")
        print("=" * 70)

        print(f"Total fact records: {target_count:,}")
        print(f"Mismatched records: {mismatched_records:,}")

        print("-" * 70)

        for check_name, passed in checks.items():

            status = "PASS" if passed else "FAIL"

            print(f"{check_name:<45} | {status}")

        if not all(checks.values()):
            raise RuntimeError("Fact table verification failed.")

        # --------------------------------------------------
        # 10. COMMIT VERIFIED RECORDS
        # --------------------------------------------------

        source_conn.rollback()
        warehouse_conn.commit()

        elapsed_time = perf_counter() - start_time

        print("-" * 70)
        print(f"Passed checks: {sum(checks.values())}/{len(checks)}")
        print("Status: PASSED")
        print("Source records modified: None")
        print(f"Execution time: {elapsed_time:.4f}s")
        print("=" * 70)

        return True

    except Exception:

        if warehouse_conn is not None:
            warehouse_conn.rollback()

        if source_conn is not None:
            source_conn.rollback()

        print("Fact table load failed.")
        print("Uncommitted warehouse changes rolled back.")

        raise

    finally:

        if warehouse_conn is not None:
            warehouse_conn.close()

        if source_conn is not None:
            source_conn.close()


# ==================================================
# ORDERS FACT TABLE LOADER
# ==================================================


def load_orders_fact():

    source_columns = [
        "order_id",
        "customer_id",
        "order_date",
        "order_status",
        "subtotal",
        "discount_amount",
        "tax_amount",
        "shipping_charge",
        "total_amount",
        "shipping_city",
        "shipping_state",
        "shipping_pincode",
        "shipped_at",
        "delivered_at",
        "updated_at",
    ]

    source_query = """
        SELECT
            order_id,
            customer_id,
            order_date,
            order_status,
            subtotal,
            discount_amount,
            tax_amount,
            shipping_charge,
            total_amount,
            shipping_city,
            shipping_state,
            shipping_pincode,
            shipped_at,
            delivered_at,
            updated_at
        FROM core.orders
    """

    stage_definition = """
        order_id BIGINT PRIMARY KEY,
        customer_id BIGINT NOT NULL,
        order_date TIMESTAMP NOT NULL,
        order_status TEXT NOT NULL,
        subtotal NUMERIC NOT NULL,
        discount_amount NUMERIC NOT NULL,
        tax_amount NUMERIC NOT NULL,
        shipping_charge NUMERIC NOT NULL,
        total_amount NUMERIC NOT NULL,
        shipping_city TEXT NOT NULL,
        shipping_state TEXT NOT NULL,
        shipping_pincode TEXT NOT NULL,
        shipped_at TIMESTAMP,
        delivered_at TIMESTAMP,
        updated_at TIMESTAMP NOT NULL
    """

    mapping_query = """
        SELECT
            s.order_id,
            dc.customer_key,
            dd.date_key,
            dos.order_status_key,
            dsl.shipping_location_key,

            s.order_date,
            s.shipped_at,
            s.delivered_at,

            1::SMALLINT AS order_count,

            s.subtotal,
            s.discount_amount,
            s.tax_amount,
            s.shipping_charge,
            s.total_amount,

            s.updated_at AS source_updated_at

        FROM pg_temp.fact_source_stage AS s

        LEFT JOIN warehouse.dim_customer AS dc

            ON s.customer_id = dc.customer_id

           AND s.order_date >= dc.effective_from

           AND (
               dc.effective_to IS NULL
               OR s.order_date < dc.effective_to
           )

        LEFT JOIN warehouse.dim_date AS dd

            ON s.order_date::DATE = dd.full_date

        LEFT JOIN warehouse.dim_order_status AS dos

            ON s.order_status = dos.order_status

        LEFT JOIN warehouse.dim_shipping_location AS dsl

            ON s.shipping_city = dsl.shipping_city

           AND s.shipping_state = dsl.shipping_state

           AND s.shipping_pincode = dsl.shipping_pincode
    """

    fact_columns = [
        "order_id",
        "customer_key",
        "date_key",
        "order_status_key",
        "shipping_location_key",
        "order_date",
        "shipped_at",
        "delivered_at",
        "order_count",
        "subtotal",
        "discount_amount",
        "tax_amount",
        "shipping_charge",
        "total_amount",
        "source_updated_at",
    ]

    dimension_keys = [
        "customer_key",
        "date_key",
        "order_status_key",
        "shipping_location_key",
    ]

    return load_fact_table(
        fact_name="fact_orders",
        source_table="orders",
        source_query=source_query,
        source_columns=source_columns,
        stage_definition=stage_definition,
        mapping_query=mapping_query,
        fact_columns=fact_columns,
        fact_key="order_id",
        dimension_keys=dimension_keys
    )

# ==================================================
# ORDER ITEMS FACT TABLE LOADER
# ==================================================


def load_order_items_fact():

    source_columns = [
        "item_id",
        "order_id",
        "product_id",
        "customer_id",
        "order_date",
        "order_status",
        "quantity",
        "unit_price",
        "subtotal",
        "discount_amount",
        "tax_rate",
        "tax_amount",
        "total_amount",
        "source_created_at",
        "source_updated_at",
    ]

    source_query = """
        SELECT
            i.item_id,
            i.order_id,
            i.product_id,

            o.customer_id,
            o.order_date,
            o.order_status,

            i.quantity,
            i.unit_price,
            i.subtotal,
            i.discount_amount,
            i.tax_rate,
            i.tax_amount,
            i.total_amount,

            i.created_at AS source_created_at,
            i.updated_at AS source_updated_at

        FROM core.order_items AS i

        LEFT JOIN core.orders AS o
            ON i.order_id = o.order_id
    """

    stage_definition = """
        item_id BIGINT PRIMARY KEY,
        order_id BIGINT NOT NULL,
        product_id BIGINT NOT NULL,
        customer_id BIGINT,
        order_date TIMESTAMP,
        order_status TEXT,
        quantity INTEGER NOT NULL,
        unit_price NUMERIC NOT NULL,
        subtotal NUMERIC NOT NULL,
        discount_amount NUMERIC NOT NULL,
        tax_rate NUMERIC NOT NULL,
        tax_amount NUMERIC NOT NULL,
        total_amount NUMERIC NOT NULL,
        source_created_at TIMESTAMP NOT NULL,
        source_updated_at TIMESTAMP NOT NULL
    """

    mapping_query = """
        SELECT
            s.item_id,
            s.order_id,

            dc.customer_key,
            dp.product_key,
            dd.date_key,
            dos.order_status_key,

            1::SMALLINT AS order_item_count,

            s.quantity,
            s.unit_price,
            s.subtotal,
            s.discount_amount,
            s.tax_rate,
            s.tax_amount,
            s.total_amount,

            s.order_date,
            s.source_created_at,
            s.source_updated_at

        FROM pg_temp.fact_source_stage AS s

        LEFT JOIN warehouse.dim_customer AS dc

            ON s.customer_id = dc.customer_id

           AND s.order_date >= dc.effective_from

           AND (
               dc.effective_to IS NULL
               OR s.order_date < dc.effective_to
           )

        LEFT JOIN warehouse.dim_product AS dp

            ON s.product_id = dp.product_id

        LEFT JOIN warehouse.dim_date AS dd

            ON s.order_date::DATE = dd.full_date

        LEFT JOIN warehouse.dim_order_status AS dos

            ON s.order_status = dos.order_status
    """

    fact_columns = [
        "item_id",
        "order_id",
        "customer_key",
        "product_key",
        "date_key",
        "order_status_key",
        "order_item_count",
        "quantity",
        "unit_price",
        "subtotal",
        "discount_amount",
        "tax_rate",
        "tax_amount",
        "total_amount",
        "order_date",
        "source_created_at",
        "source_updated_at",
    ]

    dimension_keys = [
        "customer_key",
        "product_key",
        "date_key",
        "order_status_key",
    ]

    return load_fact_table(
        fact_name="fact_order_items",
        source_table="order_items",
        source_query=source_query,
        source_columns=source_columns,
        stage_definition=stage_definition,
        mapping_query=mapping_query,
        fact_columns=fact_columns,
        fact_key="item_id",
        dimension_keys=dimension_keys
    )

# ==================================================
# PAYMENTS FACT TABLE LOADER
# ==================================================


def load_payments_fact():

    source_columns = [
        "payment_id",
        "order_id",
        "transaction_id",
        "original_payment_id",
        "customer_id",
        "payment_method",
        "payment_gateway",
        "payment_status",
        "transaction_type",
        "payment_amount",
        "payment_date",
        "source_created_at",
        "source_updated_at",
    ]

    source_query = """
        SELECT
            p.payment_id,
            p.order_id,
            p.transaction_id,
            p.original_payment_id,

            o.customer_id,

            p.payment_method,
            p.payment_gateway,
            p.payment_status,
            p.transaction_type,

            p.payment_amount,
            p.payment_date,

            p.created_at AS source_created_at,
            p.updated_at AS source_updated_at

        FROM core.payments AS p

        LEFT JOIN core.orders AS o
            ON p.order_id = o.order_id
    """

    stage_definition = """
        payment_id BIGINT PRIMARY KEY,
        order_id BIGINT NOT NULL,
        transaction_id TEXT NOT NULL,
        original_payment_id BIGINT,
        customer_id BIGINT,
        payment_method TEXT NOT NULL,
        payment_gateway TEXT NOT NULL,
        payment_status TEXT NOT NULL,
        transaction_type TEXT NOT NULL,
        payment_amount NUMERIC NOT NULL,
        payment_date TIMESTAMP NOT NULL,
        source_created_at TIMESTAMP NOT NULL,
        source_updated_at TIMESTAMP NOT NULL
    """

    mapping_query = """
        SELECT
            s.payment_id,
            s.order_id,
            s.transaction_id,
            s.original_payment_id,

            dc.customer_key,
            dd.date_key,
            dpd.payment_details_key,

            1::SMALLINT AS transaction_count,

            CASE
                WHEN s.transaction_type = 'Payment'
                    THEN 1
                ELSE 0
            END::SMALLINT AS payment_count,

            CASE
                WHEN s.transaction_type = 'Refund'
                    THEN 1
                ELSE 0
            END::SMALLINT AS refund_count,

            CASE
                WHEN s.transaction_type = 'Payment'
                 AND s.payment_status = 'Success'
                    THEN 1
                ELSE 0
            END::SMALLINT AS successful_payment_count,

            CASE
                WHEN s.transaction_type = 'Payment'
                 AND s.payment_status = 'Failed'
                    THEN 1
                ELSE 0
            END::SMALLINT AS failed_payment_count,

            CASE
                WHEN s.transaction_type = 'Refund'
                 AND s.payment_status = 'Success'
                    THEN 1
                ELSE 0
            END::SMALLINT AS successful_refund_count,

            s.payment_amount,
            s.payment_date,
            s.source_created_at,
            s.source_updated_at

        FROM pg_temp.fact_source_stage AS s

        LEFT JOIN warehouse.dim_customer AS dc

            ON s.customer_id = dc.customer_id

           AND s.payment_date >= dc.effective_from

           AND (
               dc.effective_to IS NULL
               OR s.payment_date < dc.effective_to
           )

        LEFT JOIN warehouse.dim_date AS dd

            ON s.payment_date::DATE = dd.full_date

        LEFT JOIN warehouse.dim_payment_details AS dpd

            ON s.payment_method = dpd.payment_method

           AND s.payment_gateway = dpd.payment_gateway

           AND s.payment_status = dpd.payment_status

           AND s.transaction_type = dpd.transaction_type
    """

    fact_columns = [
        "payment_id",
        "order_id",
        "transaction_id",
        "original_payment_id",
        "customer_key",
        "date_key",
        "payment_details_key",
        "transaction_count",
        "payment_count",
        "refund_count",
        "successful_payment_count",
        "failed_payment_count",
        "successful_refund_count",
        "payment_amount",
        "payment_date",
        "source_created_at",
        "source_updated_at",
    ]

    dimension_keys = [
        "customer_key",
        "date_key",
        "payment_details_key",
    ]

    return load_fact_table(
        fact_name="fact_payments",
        source_table="payments",
        source_query=source_query,
        source_columns=source_columns,
        stage_definition=stage_definition,
        mapping_query=mapping_query,
        fact_columns=fact_columns,
        fact_key="payment_id",
        dimension_keys=dimension_keys
    )

# ==================================================
# COMMAND LINE ENTRY POINT
# ==================================================


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Load e-commerce warehouse fact tables."
    )

    loaders = {
        "orders": load_orders_fact,
        "order_items": load_order_items_fact,
        "payments": load_payments_fact,
    }

    parser.add_argument(
        "fact",
        choices=list(loaders.keys()),
        nargs="?",
        default="orders"
    )

    args = parser.parse_args()

    loaders[args.fact]()