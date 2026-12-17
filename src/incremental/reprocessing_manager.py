import csv
import json
import time

from collections import Counter

from psycopg2.extras import Json, RealDictCursor

from src.config.settings import (
    DATA_DIR,
    REPORTS_DIR,
)

from src.database.transaction import (
    database_transaction,
)

from src.cleaning.customer_cleaner import (
    clean_customer,
)

from src.cleaning.cleaning_utils import (
    serialize_value,
)

from src.incremental.watermark_manager import (
    get_watermark,
)

from src.incremental.incremental_manager import (
    validate_customer,
    save_cleaned_record,
    get_customer_count,
    verify_counts,
    finalize_batch,
    finalize_run,
)

from src.incremental.upsert_engine import (
    CUSTOMER_COLUMNS,
    upsert_customer,
)

from src.incremental.correction_manager import (
    ORIGINAL_RUN_ID,
    FIRST_CUSTOMER_ID,
    LAST_CUSTOMER_ID,
    EXPECTED_RECORDS,
)


SOURCE_NAME = "customers"

DUPLICATE_RUN_IDS = (8, 10)


def get_corrected_records(cursor):

    cursor.execute(
        """
        SELECT
            r.rejection_id,
            r.record_key,
            r.raw_payload,
            r.corrected_payload

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b
            ON b.batch_id = r.batch_id

        WHERE b.run_id = %s
            AND r.source_name = 'customers'
            AND r.status = 'Corrected'

            AND r.record_key IN (
                SELECT generate_series(
                    %s::BIGINT,
                    %s::BIGINT
                )::TEXT
            )

        ORDER BY r.record_key::BIGINT

        FOR UPDATE OF r
        """,
        (
            ORIGINAL_RUN_ID,
            FIRST_CUSTOMER_ID,
            LAST_CUSTOMER_ID,
        ),
    )

    return cursor.fetchall()


def write_corrected_source(records):

    directory = (
        DATA_DIR / "reprocessing"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    source_file = (
        directory
        / "corrected_customers_run_7.csv"
    )

    temporary_file = (
        source_file.with_suffix(".tmp")
    )

    with open(
        temporary_file,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=CUSTOMER_COLUMNS,
        )

        writer.writeheader()

        for record in records:

            writer.writerow(
                record["corrected_payload"]
            )

    temporary_file.replace(source_file)

    return source_file


def create_reprocessing_run(cursor):

    cursor.execute(
        """
        INSERT INTO audit.pipeline_runs (
            pipeline_name,
            load_type,
            status
        )

        VALUES (
            'E-commerce Data Engineering Pipeline',
            'Reprocess',
            'Running'
        )

        RETURNING run_id
        """
    )

    return cursor.fetchone()["run_id"]


def create_reprocessing_batch(
    cursor,
    run_id,
    source_file,
    record_count,
):

    cursor.execute(
        """
        INSERT INTO audit.ingestion_batches (
            run_id,
            batch_number,
            source_name,
            source_type,
            source_location,
            batch_size,
            source_start_row,
            source_end_row,
            status,
            started_at,
            metadata
        )

        VALUES (
            %s, 1, 'customers', 'CSV',
            %s, %s, 1, %s,
            'Running',
            clock_timestamp(),
            %s
        )

        RETURNING batch_id
        """,
        (
            run_id,
            str(source_file),
            record_count,
            record_count,
            Json({
                "reprocessing": True,
                "original_run_id":
                    ORIGINAL_RUN_ID,
            }),
        ),
    )

    return cursor.fetchone()["batch_id"]


def mark_reprocessing(
    cursor,
    rejection_id,
    batch_id,
):

    cursor.execute(
        """
        UPDATE audit.rejected_records

        SET
            status = 'Reprocessing',

            reprocess_attempts =
                reprocess_attempts + 1,

            reprocess_batch_id = %s,

            last_reprocessed_at =
                clock_timestamp(),

            updated_at = clock_timestamp()

        WHERE rejection_id = %s
            AND status = 'Corrected'
        """,
        (
            batch_id,
            rejection_id,
        ),
    )

    if cursor.rowcount != 1:

        raise RuntimeError(
            "Reprocessing status update failed"
        )


def stage_corrected_customer(
    cursor,
    batch_id,
    source_file,
    row_number,
    payload,
):

    columns = CUSTOMER_COLUMNS + [
        "batch_id",
        "source_file",
        "source_row_number",
    ]

    values = [
        payload.get(column)
        for column in CUSTOMER_COLUMNS
    ]

    values.extend([
        batch_id,
        str(source_file),
        row_number,
    ])

    placeholders = ", ".join(
        ["%s"] * len(columns)
    )

    cursor.execute(
        f"""
        INSERT INTO staging.customers (
            {", ".join(columns)}
        )

        VALUES ({placeholders})

        RETURNING staging_id
        """,
        values,
    )

    return cursor.fetchone()["staging_id"]


def mark_resolved(
    cursor,
    rejection_id,
    outcome,
):

    cursor.execute(
        """
        UPDATE audit.rejected_records

        SET
            status = 'Resolved',

            resolved_at = clock_timestamp(),

            resolution_notes = %s,

            last_error_message = NULL,

            updated_at = clock_timestamp()

        WHERE rejection_id = %s
            AND status = 'Reprocessing'
        """,
        (
            f"Corrected customer successfully "
            f"reprocessed. Core outcome: {outcome}",
            rejection_id,
        ),
    )

    if cursor.rowcount != 1:

        raise RuntimeError(
            "Rejection resolution failed"
        )


def close_duplicate_rejections(
    cursor,
    record,
):

    original_payload = json.loads(
        record["raw_payload"]
    )

    cursor.execute(
        """
        UPDATE audit.rejected_records r

        SET
            status = 'Ignored',

            resolution_notes = %s,

            updated_at = clock_timestamp()

        FROM audit.ingestion_batches b

        WHERE b.batch_id = r.batch_id

            AND b.run_id IN %s

            AND r.source_name = 'customers'

            AND r.record_key = %s

            AND r.status = 'Pending'

            AND r.raw_payload::JSONB = %s::JSONB
        """,
        (
            (
                "Repeated rejection of the same "
                "source payload. Original rejection "
                f"{record['rejection_id']} resolved "
                "through customer reprocessing."
            ),
            DUPLICATE_RUN_IDS,
            record["record_key"],
            Json(original_payload),
        ),
    )

    return cursor.rowcount


def write_report(report):

    directory = (
        REPORTS_DIR / "reprocessing"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        directory
        / f"reprocessing_run_{report['run_id']}.json"
    )

    temporary_path = (
        report_path.with_suffix(".tmp")
    )

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            serialize_value(report),
            file,
            indent=4,
        )

    temporary_path.replace(report_path)

    return report_path


def run_reprocessing():

    start_time = time.perf_counter()

    counts = Counter({
        "Inserted": 0,
        "Updated": 0,
        "Unchanged": 0,
        "Rejected": 0,
    })

    resolved_records = 0

    ignored_duplicates = 0

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(
                    17001, 1
                )
                """
            )

            cursor.execute(
                """
                LOCK TABLE core.customers
                IN SHARE ROW EXCLUSIVE MODE
                """
            )

            cursor.execute(
                """
                SELECT source_name

                FROM audit.incremental_watermarks

                WHERE source_name = %s

                FOR UPDATE
                """,
                (SOURCE_NAME,),
            )

            starting_watermark = get_watermark(
                cursor,
                SOURCE_NAME,
            )

            before_count = get_customer_count(
                cursor
            )

            records = get_corrected_records(
                cursor
            )

            if not records:

                print(
                    "No corrected records "
                    "available for reprocessing."
                )

                print(
                    "Core data modified: False"
                )

                return

            if len(records) != EXPECTED_RECORDS:

                raise RuntimeError(
                    f"Expected {EXPECTED_RECORDS} "
                    f"corrected records, "
                    f"found {len(records)}"
                )

            customer_ids = {
                int(record["record_key"])
                for record in records
            }

            expected_ids = set(
                range(
                    FIRST_CUSTOMER_ID,
                    LAST_CUSTOMER_ID + 1,
                )
            )

            if customer_ids != expected_ids:

                raise RuntimeError(
                    "Reprocessing customer IDs mismatch"
                )

            source_file = write_corrected_source(
                records
            )

            run_id = create_reprocessing_run(
                cursor
            )

            batch_id = create_reprocessing_batch(
                cursor,
                run_id,
                source_file,
                len(records),
            )

            for row_number, record in enumerate(
                records,
                start=1,
            ):

                rejection_id = record["rejection_id"]

                payload = record["corrected_payload"]

                if (
                    int(payload["customer_id"])
                    != int(record["record_key"])
                ):

                    raise RuntimeError(
                        "Corrected customer key mismatch"
                    )

                mark_reprocessing(
                    cursor,
                    rejection_id,
                    batch_id,
                )

                staging_id = stage_corrected_customer(
                    cursor,
                    batch_id,
                    source_file,
                    row_number,
                    payload,
                )

                result = clean_customer(
                    payload
                )

                if result["status"] != "Candidate":

                    raise RuntimeError(
                        f"Corrected customer failed "
                        f"cleaning: {result['errors']}"
                    )

                cleaned = result["cleaned_record"]

                save_cleaned_record(
                    cursor,
                    run_id,
                    batch_id,
                    staging_id,
                    record["record_key"],
                    result,
                )

                validation_errors = validate_customer(
                    cursor,
                    cleaned,
                )

                if validation_errors:

                    raise RuntimeError(
                        f"Corrected customer failed "
                        f"validation: {validation_errors}"
                    )

                outcome = upsert_customer(
                    cursor,
                    cleaned,
                )

                # This controlled recovery test
                # expects previously absent customers.

                if outcome != "Inserted":

                    raise RuntimeError(
                        f"Unexpected reprocessing "
                        f"outcome: {outcome}"
                    )

                counts[outcome] += 1

                mark_resolved(
                    cursor,
                    rejection_id,
                    outcome,
                )

                resolved_records += 1

                ignored_duplicates += (
                    close_duplicate_rejections(
                        cursor,
                        record,
                    )
                )

            after_count = get_customer_count(
                cursor
            )

            verify_counts(
                counts,
                len(records),
                before_count,
                after_count,
            )

            if resolved_records != EXPECTED_RECORDS:

                raise RuntimeError(
                    "Resolved record count mismatch"
                )

            if ignored_duplicates != 100:

                raise RuntimeError(
                    "Duplicate rejection count mismatch"
                )

            final_watermark = get_watermark(
                cursor,
                SOURCE_NAME,
            )

            if final_watermark != starting_watermark:

                raise RuntimeError(
                    "Reprocessing changed watermark"
                )

            finalize_batch(
                cursor,
                batch_id,
                counts,
                len(records),
            )

            finalize_run(
                cursor,
                run_id,
            )

    report = {
        "run_id": run_id,
        "batch_id": batch_id,
        "load_type": "Reprocess",
        "status": "Success",
        "source_name": SOURCE_NAME,
        "original_run_id": ORIGINAL_RUN_ID,

        "records_processed": len(records),

        "records_accepted": (
            counts["Inserted"]
            + counts["Updated"]
            + counts["Unchanged"]
        ),

        "records_inserted": counts["Inserted"],
        "records_updated": counts["Updated"],
        "records_unchanged": counts["Unchanged"],
        "records_rejected": counts["Rejected"],

        "resolved_rejections": resolved_records,

        "ignored_duplicate_rejections":
            ignored_duplicates,

        "core_customers_before": before_count,

        "core_customers_after": after_count,

        "starting_watermark": starting_watermark,

        "final_watermark": final_watermark,

        "watermark_preserved": True,

        "execution_time_seconds": round(
            time.perf_counter() - start_time,
            4,
        ),
    }

    report_path = write_report(report)

    print("\nCUSTOMER REPROCESSING RESULTS")
    print("=" * 60)

    for key, value in report.items():

        print(f"{key}: {value}")

    print(f"\nReport: {report_path}")

    return report


if __name__ == "__main__":

    run_reprocessing()