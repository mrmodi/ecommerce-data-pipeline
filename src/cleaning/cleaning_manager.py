
import argparse
import json
import time

from collections import Counter
from decimal import Decimal

from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction
)

from src.database.bulk_loader import bulk_copy

from src.cleaning.cleaning_utils import (
    serialize_value
)

from src.cleaning.customer_cleaner import (
    clean_customer
)

from src.cleaning.product_cleaner import (
    clean_product
)

from src.cleaning.order_cleaner import (
    clean_order
)

from src.cleaning.order_item_cleaner import (
    clean_order_item
)

from src.cleaning.payment_cleaner import (
    clean_payment
)

from src.cleaning.cleaning_engine import (
    invalid_payload_result
)

from src.cleaning.cleaning_audit import (
    AUDIT_COLUMNS,
    PRIMARY_KEYS,
    build_audit_rows
)


CLEANERS = {
    "customers": clean_customer,
    "products": clean_product,
    "orders": clean_order,
    "order_items": clean_order_item,
    "payments": clean_payment
}


CLEANED_COLUMNS = (
    "run_id",
    "batch_id",
    "source_name",
    "staging_id",
    "record_key",
    "cleaned_payload",
    "cleaning_status",
    "errors",
    "warnings"
)


EXPECTED_COUNTS = {
    "customers": 500000,
    "products": 100000,
    "orders": 2000000,
    "order_items": 5000000,
    "payments": 2400000
}


READ_CHUNK_SIZE = 10000


def encode_json(value):

    return json.dumps(
        serialize_value(value),
        ensure_ascii=False,
        allow_nan=False
    )


def get_pending_batches(conn, run_id):

    query = """
        SELECT
            b.batch_id,
            b.batch_number,
            b.source_name,
            b.records_staged
        FROM audit.ingestion_batches b

        LEFT JOIN staging.cleaning_checkpoints c
            ON b.run_id = c.run_id
            AND b.batch_id = c.batch_id

        WHERE b.run_id = %s
            AND c.batch_id IS NULL

        ORDER BY b.batch_number
    """

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cursor:

        cursor.execute(query, (run_id,))

        return cursor.fetchall()


def get_original_record(dataset, row):

    if dataset == "products":

        return row["raw_payload"]

    if dataset == "payments":

        if not row["is_valid_json"]:
            return None

        return row["parsed_payload"]

    metadata_fields = {
        "staging_id",
        "batch_id",
        "source_file",
        "source_row_number",
        "ingested_at"
    }

    return {
        key: value
        for key, value in row.items()
        if key not in metadata_fields
    }


def clean_source_record(dataset, row):

    original = get_original_record(
        dataset,
        row
    )

    if (
        dataset == "payments"
        and not row["is_valid_json"]
    ):

        result = invalid_payload_result(
            row.get("parse_error")
            or "Malformed JSON"
        )

        return {}, result

    if not isinstance(original, dict):

        result = invalid_payload_result(
            "Payload is not a JSON object"
        )

        return {}, result

    cleaner = CLEANERS[dataset]

    return original, cleaner(original)


def process_chunk(
    conn,
    run_id,
    dataset,
    rows
):

    cleaned_rows = []

    audit_rows = []

    statistics = Counter()

    for row in rows:

        original, result = clean_source_record(
            dataset,
            row
        )

        statistics["records_processed"] += 1

        cleaned_record = result[
            "cleaned_record"
        ]

        primary_key = PRIMARY_KEYS[dataset]

        record_key = cleaned_record.get(
            primary_key
        )

        if record_key is not None:
            record_key = str(record_key)

        status = result["status"]

        if status == "Candidate":

            statistics[
                "candidate_records"
            ] += 1

        else:

            statistics[
                "rejected_records"
            ] += 1

        record_audit, audit_statistics = (
            build_audit_rows(
                run_id,
                dataset,
                row,
                original,
                result
            )
        )

        statistics.update(audit_statistics)

        audit_rows.extend(record_audit)

        cleaned_rows.append((
            run_id,
            row["batch_id"],
            dataset,
            row["staging_id"],
            record_key,
            encode_json(cleaned_record),
            status,
            encode_json(result["errors"]),
            encode_json(result["warnings"])
        ))

    if cleaned_rows:

        bulk_copy(
            conn,
            "staging",
            "cleaned_records",
            CLEANED_COLUMNS,
            cleaned_rows
        )

    if audit_rows:

        bulk_copy(
            conn,
            "audit",
            "cleaning_audit",
            AUDIT_COLUMNS,
            audit_rows
        )

    return statistics


def save_checkpoint(
    conn,
    run_id,
    batch,
    statistics,
    elapsed
):

    query = """
        INSERT INTO staging.cleaning_checkpoints (
            run_id,
            batch_id,
            source_name,
            records_processed,
            candidate_records,
            rejected_records,
            routine_conversions,
            substantive_changes,
            skipped_changes,
            execution_time_seconds
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
    """

    values = (
        run_id,
        batch["batch_id"],
        batch["source_name"],
        statistics["records_processed"],
        statistics["candidate_records"],
        statistics["rejected_records"],
        statistics["routine_conversions"],
        statistics["substantive_changes"],
        statistics["skipped_rejected_record_changes"],
        round(elapsed, 4)
    )

    with conn.cursor() as cursor:

        cursor.execute(query, values)


def process_batch(run_id, batch):

    started = time.perf_counter()

    dataset = batch["source_name"]

    if dataset not in CLEANERS:

        raise ValueError(
            f"Unsupported dataset: {dataset}"
        )

    statistics = Counter()

    with database_transaction() as conn:

        # Prevent simultaneous processing of this batch.

        with conn.cursor() as cursor:

            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                (batch["batch_id"],)
            )

            cursor.execute("""
                SELECT 1
                FROM staging.cleaning_checkpoints
                WHERE run_id = %s
                    AND batch_id = %s
            """, (
                run_id,
                batch["batch_id"]
            ))

            if cursor.fetchone():

                return None

        query = sql.SQL("""
            SELECT *
            FROM staging.{}
            WHERE batch_id = %s
            ORDER BY staging_id
        """).format(
            sql.Identifier(dataset)
        )

        with conn.cursor(
            name=f"clean_batch_{batch['batch_id']}",
            cursor_factory=RealDictCursor
        ) as reader:

            reader.execute(
                query,
                (batch["batch_id"],)
            )

            while True:

                rows = reader.fetchmany(
                    READ_CHUNK_SIZE
                )

                if not rows:
                    break

                chunk_statistics = process_chunk(
                    conn,
                    run_id,
                    dataset,
                    rows
                )

                statistics.update(
                    chunk_statistics
                )

        expected = batch["records_staged"]

        actual = statistics[
            "records_processed"
        ]

        if actual != expected:

            raise RuntimeError(
                f"Batch count mismatch: "
                f"expected {expected}, got {actual}"
            )

        elapsed = time.perf_counter() - started

        save_checkpoint(
            conn,
            run_id,
            batch,
            statistics,
            elapsed
        )

    return statistics


def generate_summary(run_id):

    query = """
        SELECT
            source_name,
            COUNT(*) AS completed_batches,
            SUM(records_processed) AS records_processed,
            SUM(candidate_records) AS candidate_records,
            SUM(rejected_records) AS rejected_records,
            SUM(routine_conversions) AS routine_conversions,
            SUM(substantive_changes) AS substantive_changes,
            SUM(skipped_changes) AS skipped_changes,
            SUM(execution_time_seconds) AS execution_time_seconds

        FROM staging.cleaning_checkpoints

        WHERE run_id = %s

        GROUP BY source_name

        ORDER BY source_name
    """

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(query, (run_id,))

            results = cursor.fetchall()

    summary = {
        "run_id": run_id,
        "datasets": {}
    }

    totals = Counter()

    for row in results:

        dataset = row["source_name"]

        result = {}

        for key, value in row.items():

            if key == "source_name":
                continue

            if key == "execution_time_seconds":

                result[key] = float(value)

            else:

                result[key] = int(value)

                totals[key] += int(value)

        summary["datasets"][dataset] = result

    summary["totals"] = dict(totals)

    summary["cleaning_complete"] = all(

        summary["datasets"]
        .get(dataset, {})
        .get("records_processed", 0)
        == expected

        for dataset, expected
        in EXPECTED_COUNTS.items()
    )

    directory = REPORTS_DIR / "cleaning"

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    path = directory / (
        f"cleaning_run_{run_id}_summary.json"
    )

    with path.open("w", encoding="utf-8") as file:

        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)
    print("CLEANING SUMMARY")
    print("=" * 60)

    print(json.dumps(summary, indent=4))

    print("\nSummary report:", path)

    return summary


def run_cleaning(run_id, max_batches=None):

    started = time.perf_counter()

    with database_transaction() as conn:

        batches = get_pending_batches(
            conn,
            run_id
        )

    total_pending = len(batches)

    print(
        f"Pending batches: {total_pending:,}",
        flush=True
    )

    if max_batches is not None:

        batches = batches[:max_batches]

    total_selected = len(batches)

    for index, batch in enumerate(batches, 1):

        statistics = process_batch(
            run_id,
            batch
        )

        if statistics is None:
            continue

        print(
            f"[{index}/{total_selected}] "
            f"{batch['source_name']} | "
            f"Batch {batch['batch_number']} | "
            f"Processed: "
            f"{statistics['records_processed']:,} | "
            f"Candidates: "
            f"{statistics['candidate_records']:,} | "
            f"Rejected: "
            f"{statistics['rejected_records']:,}",
            flush=True
        )

    summary = generate_summary(run_id)

    elapsed = time.perf_counter() - started

    print(
        f"\nSession execution time: "
        f"{elapsed:.2f} seconds"
    )

    return summary


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--run-id",
        type=int,
        default=5
    )

    parser.add_argument(
        "--max-batches",
        type=int,
        default=None
    )

    args = parser.parse_args()

    run_cleaning(
        args.run_id,
        args.max_batches
    )
