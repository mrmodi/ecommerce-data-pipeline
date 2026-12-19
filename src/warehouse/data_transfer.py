"""Reusable bulk data transfer between source and warehouse databases."""

import tempfile

from psycopg2 import sql

from src.warehouse.connections import (
    get_source_connection,
    get_warehouse_connection,
)


def transfer_query_to_temp_table(
    source_conn,
    warehouse_conn,
    source_query,
    target_table,
    columns
):
    """Transfer source query results to a warehouse temporary table.

    The destination temporary table must already exist.

    Only trusted application-defined SELECT queries should be supplied.

    This function does not commit or roll back transactions.
    Transaction management is the caller's responsibility.
    """

    source_query = source_query.strip().rstrip(";")

    if not columns:
        raise ValueError("Destination columns are required.")

    copy_out_sql = sql.SQL("""
        COPY ({query})
        TO STDOUT
        WITH (
            FORMAT CSV,
            ENCODING 'UTF8'
        )
    """).format(
        query=sql.SQL(source_query)
    )

    copy_in_sql = sql.SQL("""
        COPY {table} ({columns})
        FROM STDIN
        WITH (
            FORMAT CSV,
            ENCODING 'UTF8'
        )
    """).format(
        table=sql.Identifier("pg_temp", target_table),
        columns=sql.SQL(", ").join(
            sql.Identifier(column)
            for column in columns
        )
    )

    # Use a disk-backed temporary file instead of storing
    # the entire dataset in Python memory.

    with tempfile.TemporaryFile(mode="w+b") as transfer_file:

        # Extract from the source database.

        with source_conn.cursor() as source_cur:

            source_cur.copy_expert(
                copy_out_sql.as_string(source_conn),
                transfer_file
            )

        transferred_bytes = transfer_file.tell()

        # Return to the beginning of the temporary file.

        transfer_file.seek(0)

        # Bulk load into the warehouse temporary table.

        with warehouse_conn.cursor() as warehouse_cur:

            warehouse_cur.copy_expert(
                copy_in_sql.as_string(warehouse_conn),
                transfer_file
            )

    return transferred_bytes


def verify_data_transfer():
    """Verify cross-database transfer using 1,000 customer records."""

    source_conn = None
    warehouse_conn = None

    columns = [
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

    source_query = """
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
        ORDER BY customer_id
        LIMIT 1000
    """

    print("\n" + "=" * 60)
    print("CROSS-DATABASE DATA TRANSFER VERIFICATION")
    print("=" * 60)

    try:
        source_conn = get_source_connection()
        warehouse_conn = get_warehouse_connection()

        # Maintain a consistent source snapshot throughout the test.

        source_conn.set_session(
            isolation_level="REPEATABLE READ",
            readonly=True,
            autocommit=False
        )

        # Create an isolated warehouse temporary table.

        with warehouse_conn.cursor() as cur:

            cur.execute("""
                CREATE TEMP TABLE warehouse_transfer_probe (
                    customer_id BIGINT NOT NULL,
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

        # Transfer the sample records.

        transferred_bytes = transfer_query_to_temp_table(
            source_conn=source_conn,
            warehouse_conn=warehouse_conn,
            source_query=source_query,
            target_table="warehouse_transfer_probe",
            columns=columns
        )

        # Read the original sample for comparison.

        with source_conn.cursor() as cur:

            cur.execute(source_query)
            source_records = cur.fetchall()

        # Read the transferred sample.

        with warehouse_conn.cursor() as cur:

            cur.execute("""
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
                FROM pg_temp.warehouse_transfer_probe
                ORDER BY customer_id;
            """)

            target_records = cur.fetchall()

        source_count = len(source_records)
        target_count = len(target_records)

        count_matches = (
            source_count == target_count == 1000
        )

        values_match = source_records == target_records

        all_passed = count_matches and values_match

        print(f"Source records: {source_count:,}")
        print(f"Transferred records: {target_count:,}")
        print(f"Transferred bytes: {transferred_bytes:,}")
        print(f"Record counts match: {count_matches}")
        print(f"Record values match: {values_match}")

        # Remove all temporary test data.

        warehouse_conn.rollback()
        source_conn.rollback()

        print("-" * 60)
        print(f"Verification: {'PASSED' if all_passed else 'FAILED'}")
        print("Permanent warehouse records modified: None")
        print("Source records modified: None")
        print("=" * 60)

        return all_passed

    finally:

        if warehouse_conn is not None:
            warehouse_conn.close()

        if source_conn is not None:
            source_conn.close()


if __name__ == "__main__":
    raise SystemExit(0 if verify_data_transfer() else 1)