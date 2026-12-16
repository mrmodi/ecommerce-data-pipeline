
"""Combined integration verification for Exercises 51–54."""

import json

import pandas as pd

from src.database.transaction import database_transaction
from src.database.bulk_loader import bulk_copy

from src.database.audit import (
    start_pipeline_run,
    finish_pipeline_run,
    update_pipeline_ingestion_progress,
)

from src.ingestion.ingestion_manager import process_batch

from src.ingestion.staging_loader import (
    CUSTOMER_COLUMNS,
    ORDER_ITEM_COLUMNS,
    load_csv_batch,
    load_json_batch,
    load_api_page,
    load_jsonl_batch,
)

from src.extraction.jsonl_extractor import parse_json_line


results = {}
run_id = None


def check(test_id, description, condition):
    results[test_id] = bool(condition)

    status = "PASS" if condition else "FAIL"

    print(f"{test_id} | {status} | {description}")


def fetch_all(query, params=()):
    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()


def count_staging_records(table_name):
    from psycopg2 import sql

    query = sql.SQL("""
        SELECT COUNT(*)
        FROM staging.{table} AS s
        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id
        WHERE b.run_id = %s;
    """).format(
        table=sql.Identifier(table_name)
    )

    return fetch_all(query, (run_id,))[0][0]


def make_dataframe(columns, values):
    return pd.DataFrame(
        [{column: values.get(column, "") for column in columns}]
    )


def cleanup_test_data():
    """Remove only records belonging to this verification run."""

    from psycopg2 import sql

    with database_transaction() as conn:
        with conn.cursor() as cur:

            for table_name in (
                "customers",
                "products",
                "orders",
                "order_items",
                "payments",
            ):
                query = sql.SQL("""
                    DELETE FROM staging.{table}
                    WHERE batch_id IN (
                        SELECT batch_id
                        FROM audit.ingestion_batches
                        WHERE run_id = %s
                    );
                """).format(
                    table=sql.Identifier(table_name)
                )

                cur.execute(query, (run_id,))

            cur.execute("""
                DELETE FROM audit.ingestion_batches
                WHERE run_id = %s;
            """, (run_id,))

            cur.execute("""
                DELETE FROM audit.pipeline_runs
                WHERE run_id = %s;
            """, (run_id,))


def main():
    global run_id

    print("=" * 65)
    print("COMBINED STAGING INGESTION VERIFICATION")
    print("=" * 65)

    # T02: COPY serialization and NULL handling

    test_values = [
        None,
        "",
        r"\N",
        "NA",
        "NULL",
        "Hello, World",
        'He said "Hello"',
        "Line 1\nLine 2",
        "00123",
        "100.50",
        "ગુજરાત",
    ]

    with database_transaction() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TEMP TABLE copy_test (
                    row_number INTEGER,
                    raw_value TEXT
                ) ON COMMIT DROP;
            """)

            records = list(enumerate(test_values, start=1))

            inserted = bulk_copy(
                conn,
                "pg_temp",
                "copy_test",
                ("row_number", "raw_value"),
                records,
            )

            cur.execute("""
                SELECT raw_value
                FROM copy_test
                ORDER BY row_number;
            """)

            actual_values = [
                row[0] for row in cur.fetchall()
            ]

            check(
                "T02",
                "COPY NULL and special character handling",
                inserted == len(test_values)
                and actual_values == test_values,
            )

    # Create an isolated verification run

    run_id = start_pipeline_run(load_type="Full")

    print(f"\nVerification run ID: {run_id}\n")

    try:

        # T03: CSV staging

        customer_df = make_dataframe(
            CUSTOMER_COLUMNS,
            {
                "customer_id": "00001",
                "first_name": "Test",
                "last_name": "Customer",
                "email": "test@example.com",
            },
        )

        process_batch(
            run_id=run_id,
            batch_number=1,
            source_name="customers",
            source_type="CSV",
            source_location="test_customers.csv",
            records_extracted=1,
            loader=load_csv_batch,
            loader_kwargs={
                "table_name": "customers",
                "chunk": customer_df,
                "data_columns": CUSTOMER_COLUMNS,
                "source_file": "test_customers.csv",
                "start_row": 1,
            },
            source_start_row=1,
            source_end_row=1,
        )

        item_df = make_dataframe(
            ORDER_ITEM_COLUMNS,
            {
                "item_id": "1",
                "order_id": "1",
                "product_id": "1",
                "quantity": "2",
                "unit_price": "100.50",
            },
        )

        process_batch(
            run_id=run_id,
            batch_number=2,
            source_name="order_items",
            source_type="CSV",
            source_location="test_order_items.csv",
            records_extracted=1,
            loader=load_csv_batch,
            loader_kwargs={
                "table_name": "order_items",
                "chunk": item_df,
                "data_columns": ORDER_ITEM_COLUMNS,
                "source_file": "test_order_items.csv",
                "start_row": 1,
            },
            source_start_row=1,
            source_end_row=1,
        )

        customer_values = fetch_all("""
            SELECT s.customer_id, s.first_name
            FROM staging.customers AS s
            JOIN audit.ingestion_batches AS b
                ON s.batch_id = b.batch_id
            WHERE b.run_id = %s;
        """, (run_id,))

        check(
            "T03",
            "Customers and order items CSV staging",
            count_staging_records("customers") == 1
            and count_staging_records("order_items") == 1
            and customer_values == [("00001", "Test")],
        )

        # T04: JSON staging

        orders = [
            {
                "source_row_number": 1,
                "raw_payload": {
                    "order_id": 1,
                    "customer_id": 1,
                    "total_amount": "201.00",
                },
            }
        ]

        process_batch(
            run_id=run_id,
            batch_number=3,
            source_name="orders",
            source_type="JSON",
            source_location="test_orders.json",
            records_extracted=1,
            loader=load_json_batch,
            loader_kwargs={
                "batch": orders,
                "source_file": "test_orders.json",
            },
            source_start_row=1,
            source_end_row=1,
        )

        order_values = fetch_all("""
            SELECT s.order_id, s.total_amount
            FROM staging.orders AS s
            JOIN audit.ingestion_batches AS b
                ON s.batch_id = b.batch_id
            WHERE b.run_id = %s;
        """, (run_id,))

        check(
            "T04",
            "JSON order staging",
            count_staging_records("orders") == 1
            and order_values == [("1", "201.00")],
        )

        # T05: API staging

        page_data = {
            "page": 1,
            "data": [
                {
                    "product_id": 1,
                    "product_name": "Test Product",
                    "price": 100.50,
                }
            ],
        }

        process_batch(
            run_id=run_id,
            batch_number=4,
            source_name="products",
            source_type="API",
            source_location="/products",
            records_extracted=1,
            loader=load_api_page,
            loader_kwargs={
                "page_data": page_data,
                "source_endpoint": "/products",
            },
            page_number=1,
        )

        product_values = fetch_all("""
            SELECT
                s.raw_payload,
                s.page_number,
                s.source_record_number,
                s.http_status_code
            FROM staging.products AS s
            JOIN audit.ingestion_batches AS b
                ON s.batch_id = b.batch_id
            WHERE b.run_id = %s;
        """, (run_id,))

        check(
            "T05",
            "API product JSONB staging",
            count_staging_records("products") == 1
            and product_values == [
                (page_data["data"][0], 1, 1, 200)
            ],
        )

        # T06: JSONL staging

        raw_lines = [
            '{"payment_id": 1, "amount": 201.00}',
            '{"payment_id": 2,',
            '{"payment_id": 3, "amount": NaN}',
            "null",
        ]

        payments = [
            parse_json_line(line, number)
            for number, line in enumerate(raw_lines, start=1)
        ]

        process_batch(
            run_id=run_id,
            batch_number=5,
            source_name="payments",
            source_type="JSONL",
            source_location="test_payments.jsonl",
            records_extracted=len(payments),
            loader=load_jsonl_batch,
            loader_kwargs={
                "batch": payments,
                "source_file": "test_payments.jsonl",
            },
            source_start_row=1,
            source_end_row=4,
        )

        payment_values = fetch_all("""
            SELECT
                s.raw_payload,
                s.is_valid_json,
                s.parsed_payload IS NULL,
                s.parse_error IS NOT NULL
            FROM staging.payments AS s
            JOIN audit.ingestion_batches AS b
                ON s.batch_id = b.batch_id
            WHERE b.run_id = %s
            ORDER BY s.source_row_number;
        """, (run_id,))

        expected_payments = [
            (raw_lines[0], True, False, False),
            (raw_lines[1], False, True, True),
            (raw_lines[2], False, True, True),
            (raw_lines[3], True, False, False),
        ]

        check(
            "T06",
            "Valid and malformed JSONL preservation",
            payment_values == expected_payments,
        )

        # T07: Batch metadata

        batch_metadata = fetch_all("""
            SELECT
                batch_number,
                source_name,
                source_type,
                source_start_row,
                source_end_row,
                page_number
            FROM audit.ingestion_batches
            WHERE run_id = %s
            ORDER BY batch_number;
        """, (run_id,))

        expected_metadata = [
            (1, "customers", "CSV", 1, 1, None),
            (2, "order_items", "CSV", 1, 1, None),
            (3, "orders", "JSON", 1, 1, None),
            (4, "products", "API", None, None, 1),
            (5, "payments", "JSONL", 1, 4, None),
        ]

        check(
            "T07",
            "Batch source metadata accuracy",
            batch_metadata == expected_metadata,
        )

        # T08: Checkpoint accuracy

        checkpoints = fetch_all("""
            SELECT
                source_type,
                records_staged,
                source_end_row,
                page_number,
                checkpoint,
                status
            FROM audit.ingestion_batches
            WHERE run_id = %s
            ORDER BY batch_number;
        """, (run_id,))

        checkpoint_valid = len(checkpoints) == 5

        for row in checkpoints:

            source_type, staged, end_row, page, checkpoint, status = row

            if not isinstance(checkpoint, dict):
                checkpoint_valid = False
                continue

            expected_checkpoint = {
                "stage": "staging",
                "staging_completed": True,
                "source_type": source_type,
                "records_staged": staged,
            }

            if source_type == "API":
                expected_checkpoint["page_number"] = page
            else:
                expected_checkpoint["source_end_row"] = end_row

            checkpoint_valid = (
                checkpoint_valid
                and checkpoint == expected_checkpoint
                and status == "Running"
            )

        check(
            "T08",
            "Checkpoint accuracy and batch status",
            checkpoint_valid,
        )

        # T09: Transaction rollback

        def failing_loader(conn, batch_id):

            load_csv_batch(
                conn=conn,
                table_name="customers",
                chunk=customer_df,
                data_columns=CUSTOMER_COLUMNS,
                batch_id=batch_id,
                source_file="rollback_test.csv",
                start_row=1,
            )

            raise RuntimeError("Intentional rollback test")

        rollback_error_received = False

        try:

            process_batch(
                run_id=run_id,
                batch_number=6,
                source_name="customers",
                source_type="CSV",
                source_location="rollback_test.csv",
                records_extracted=1,
                loader=failing_loader,
                loader_kwargs={},
                source_start_row=1,
                source_end_row=1,
            )

        except RuntimeError as error:

            rollback_error_received = (
                str(error) == "Intentional rollback test"
            )

        check(
            "T09",
            "Transaction rollback and original exception",
            rollback_error_received
            and count_staging_records("customers") == 1,
        )

        # T10: Failure audit tracking

        failed_batch = fetch_all("""
            SELECT
                status,
                records_extracted,
                records_staged,
                checkpoint IS NULL,
                error_message,
                completed_at IS NOT NULL
            FROM audit.ingestion_batches
            WHERE run_id = %s
              AND batch_number = 6;
        """, (run_id,))

        check(
            "T10",
            "Failed batch audit tracking",
            failed_batch == [
                ("Failed", 1, 0, True, "RuntimeError", True)
            ],
        )

        # T11: Pipeline counter aggregation

        progress = update_pipeline_ingestion_progress(run_id)

        expected_progress = {
            "records_extracted": 9,
            "records_staged": 8,
            "total_batches": 6,
            "successful_batches": 0,
            "failed_batches": 1,
        }

        actual_total = sum(
            count_staging_records(table)
            for table in (
                "customers",
                "products",
                "orders",
                "order_items",
                "payments",
            )
        )

        finish_pipeline_run(
            run_id=run_id,
            status="Failed",
            error_message="Intentional verification failure",
            **progress,
        )

        final_status = fetch_all("""
            SELECT status, records_staged, failed_batches
            FROM audit.pipeline_runs
            WHERE run_id = %s;
        """, (run_id,))

        check(
            "T11",
            "Pipeline aggregation and final audit status",
            progress == expected_progress
            and actual_total == 8
            and final_status == [("Failed", 8, 1)],
        )

        print("\nPipeline audit counters:")

        print(json.dumps(progress, indent=4))

    finally:

        cleanup_test_data()

        print("\nVerification records cleaned successfully.")

    print("\n" + "=" * 65)
    print("FINAL VERIFICATION SUMMARY")
    print("=" * 65)

    passed = sum(results.values())
    total = len(results)

    print(f"Tests passed: {passed}/{total}")
    print(f"Tests failed: {total - passed}")

    if total == 10 and passed == total:
        print("ALL INTEGRATION TESTS PASSED")
    else:
        raise SystemExit("INTEGRATION VERIFICATION FAILED")


if __name__ == "__main__":
    main()
