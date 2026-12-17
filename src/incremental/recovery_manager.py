import argparse
import hashlib
import json
import time

from collections import Counter

from psycopg2.extras import Json, RealDictCursor

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)

from src.cleaning.cleaning_utils import (
    serialize_value,
)

from src.incremental.watermark_manager import (
    get_watermark,
)

from src.incremental.incremental_extractor import (
    extract_customers,
)

from src.incremental.incremental_manager import (
    SOURCE_NAME,
    SOURCE_FILE,
    create_pipeline_run,
    process_customer,
    get_customer_count,
    verify_counts,
    finalize_batch,
    finalize_run,
)


class SimulatedPipelineFailure(Exception):

    pass


def calculate_checksum():

    checksum = hashlib.sha256()

    with open(SOURCE_FILE, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):

            checksum.update(chunk)

    return checksum.hexdigest()


def get_source_snapshot():

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            watermark = get_watermark(
                cursor,
                SOURCE_NAME,
            )

            before_checksum = calculate_checksum()

            extraction = extract_customers(
                SOURCE_FILE,
                watermark,
                replay=True,
            )

            checksum = calculate_checksum()

            if checksum != before_checksum:

                raise RuntimeError(
                    "Source changed during extraction"
                )

            records = extraction["records"]

            customer_ids = [
                record["customer_id"]
                for record in records
            ]

            if len(customer_ids) != len(set(customer_ids)):

                raise RuntimeError(
                    "Duplicate source customer IDs"
                )

            if not records:

                raise RuntimeError(
                    "Recovery dataset is empty"
                )

            return records, checksum


def get_failed_batch(cursor, batch_id):

    cursor.execute(
        """
        SELECT
            b.batch_id,
            b.run_id,
            b.status,
            b.source_name,
            b.source_type,
            b.source_location,
            b.source_checksum,
            b.batch_size,
            b.attempt_number,
            b.metadata,
            p.status AS pipeline_status

        FROM audit.ingestion_batches b

        JOIN audit.pipeline_runs p
            ON p.run_id = b.run_id

        WHERE b.batch_id = %s

        FOR UPDATE OF b
        """,
        (batch_id,),
    )

    batch = cursor.fetchone()

    if batch is None:

        raise ValueError(
            f"Batch {batch_id} does not exist"
        )

    if (
        batch["status"] != "Failed"
        or batch["pipeline_status"] != "Failed"
    ):

        raise ValueError(
            "Only failed pipeline batches can be retried"
        )

    if batch["source_name"] != SOURCE_NAME:

        raise ValueError(
            "Unsupported recovery source"
        )

    if batch["source_type"] != "CSV":

        raise ValueError(
            "Unsupported recovery source type"
        )

    metadata = batch["metadata"] or {}

    if metadata.get("recovery_test") is not True:

        raise ValueError(
            "Batch was not created by recovery manager"
        )

    cursor.execute(
        """
        SELECT batch_id
        FROM audit.ingestion_batches
        WHERE retry_of_batch_id = %s
        LIMIT 1
        """,
        (batch_id,),
    )

    if cursor.fetchone() is not None:

        raise ValueError(
            "A retry already exists for this batch"
        )

    return batch


def create_recovery_attempt(
    record_count,
    checksum,
    retry_batch_id=None,
):

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            attempt_number = 1

            if retry_batch_id is not None:

                previous = get_failed_batch(
                    cursor,
                    retry_batch_id,
                )

                if previous["source_checksum"] != checksum:

                    raise ValueError(
                        "Source checksum has changed"
                    )

                if previous["batch_size"] != record_count:

                    raise ValueError(
                        "Source record count has changed"
                    )

                attempt_number = (
                    previous["attempt_number"] + 1
                )

            run_id = create_pipeline_run(
                cursor
            )

            metadata = {
                "recovery_test": True,
                "replay": True,
                "attempt_number": attempt_number,
                "retry_of_batch_id": retry_batch_id,
            }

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
                    attempt_number,
                    retry_of_batch_id,
                    started_at,
                    source_checksum,
                    metadata
                )
                VALUES (
                    %s, 1, %s, 'CSV',
                    %s, %s, 1, %s,
                    'Running', %s, %s,
                    clock_timestamp(),
                    %s, %s
                )
                RETURNING batch_id
                """,
                (
                    run_id,
                    SOURCE_NAME,
                    str(SOURCE_FILE),
                    record_count,
                    record_count,
                    attempt_number,
                    retry_batch_id,
                    checksum,
                    Json(metadata),
                ),
            )

            batch_id = cursor.fetchone()["batch_id"]

            cursor.execute(
                """
                UPDATE audit.pipeline_runs
                SET
                    total_batches = 1,
                    updated_at = clock_timestamp()
                WHERE run_id = %s
                """,
                (run_id,),
            )

            return {
                "run_id": run_id,
                "batch_id": batch_id,
                "attempt_number": attempt_number,
                "retry_of_batch_id": retry_batch_id,
            }


def mark_attempt_failed(
    attempt,
    error_message,
    processed_before_failure,
):

    with database_transaction() as conn:

        with conn.cursor() as cursor:

            checkpoint = {
                "stage": "failed",
                "transaction_rolled_back": True,
                "processed_before_rollback":
                    processed_before_failure,
                "committed_records": 0,
            }

            cursor.execute(
                """
                UPDATE audit.ingestion_batches

                SET
                    status = 'Failed',

                    completed_at = clock_timestamp(),

                    duration_seconds = ROUND(
                        EXTRACT(
                            EPOCH FROM (
                                clock_timestamp()
                                - started_at
                            )
                        )::NUMERIC,
                        4
                    ),

                    error_message = %s,
                    checkpoint = %s,
                    updated_at = clock_timestamp()

                WHERE batch_id = %s
                    AND status = 'Running'
                """,
                (
                    error_message,
                    Json(checkpoint),
                    attempt["batch_id"],
                ),
            )

            if cursor.rowcount != 1:

                raise RuntimeError(
                    "Failed batch audit update failed"
                )

            cursor.execute(
                """
                UPDATE audit.pipeline_runs

                SET
                    status = 'Failed',

                    total_batches = 1,
                    successful_batches = 0,
                    failed_batches = 1,

                    completed_at = clock_timestamp(),

                    duration_seconds = ROUND(
                        EXTRACT(
                            EPOCH FROM (
                                clock_timestamp()
                                - started_at
                            )
                        )::NUMERIC,
                        4
                    ),

                    error_message = %s,
                    updated_at = clock_timestamp()

                WHERE run_id = %s
                    AND status = 'Running'
                """,
                (
                    error_message,
                    attempt["run_id"],
                ),
            )

            if cursor.rowcount != 1:

                raise RuntimeError(
                    "Failed pipeline audit update failed"
                )


def verify_failed_attempt(attempt):

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SELECT

                    (
                        SELECT COUNT(*)
                        FROM staging.customers
                        WHERE batch_id = %s
                    ) AS staging_records,

                    (
                        SELECT COUNT(*)
                        FROM staging.cleaned_records
                        WHERE run_id = %s
                    ) AS cleaned_records,

                    (
                        SELECT COUNT(*)
                        FROM staging.validation_issues
                        WHERE run_id = %s
                    ) AS validation_issues,

                    (
                        SELECT COUNT(*)
                        FROM audit.rejected_records
                        WHERE batch_id = %s
                    ) AS rejected_records
                """,
                (
                    attempt["batch_id"],
                    attempt["run_id"],
                    attempt["run_id"],
                    attempt["batch_id"],
                ),
            )

            result = dict(cursor.fetchone())

            if any(result.values()):

                raise RuntimeError(
                    "Rollback verification failed"
                )

            return result


def write_recovery_report(report):

    report_dir = REPORTS_DIR / "recovery"

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        report_dir
        / f"recovery_run_{report['run_id']}.json"
    )

    temporary_path = report_path.with_suffix(".tmp")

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


def run_recovery(
    fail_after=None,
    retry_batch_id=None,
):

    start_time = time.perf_counter()

    records, checksum = get_source_snapshot()

    if fail_after is not None:

        if not 1 <= fail_after <= len(records):

            raise ValueError(
                "Invalid failure simulation position"
            )

    attempt = create_recovery_attempt(
        len(records),
        checksum,
        retry_batch_id,
    )

    run_id = attempt["run_id"]
    batch_id = attempt["batch_id"]

    counts = Counter({
        "Inserted": 0,
        "Updated": 0,
        "Unchanged": 0,
        "Rejected": 0,
    })

    processed = 0

    before_count = None
    starting_watermark = None

    print("\nRECOVERY PIPELINE")
    print("=" * 60)
    print(f"Run ID: {run_id}")
    print(f"Batch ID: {batch_id}")
    print(f"Attempt: {attempt['attempt_number']}")
    print(f"Retry of batch: {retry_batch_id}")

    try:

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

                if calculate_checksum() != checksum:

                    raise RuntimeError(
                        "Source changed before processing"
                    )

                for record in records:

                    outcome = process_customer(
                        cursor,
                        run_id,
                        batch_id,
                        record,
                    )

                    counts[outcome] += 1

                    processed += 1

                    if (
                        fail_after is not None
                        and processed == fail_after
                    ):

                        raise SimulatedPipelineFailure(
                            f"Simulated failure after "
                            f"{processed} records"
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

                if (
                    counts["Inserted"] != 0
                    or counts["Updated"] != 0
                ):

                    raise RuntimeError(
                        "Recovery replay unexpectedly "
                        "modified core customers"
                    )

                final_watermark = get_watermark(
                    cursor,
                    SOURCE_NAME,
                )

                if final_watermark != starting_watermark:

                    raise RuntimeError(
                        "Recovery changed the watermark"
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

    except Exception as error:

        error_message = (
            f"{type(error).__name__}: {error}"
        )

        mark_attempt_failed(
            attempt,
            error_message,
            processed,
        )

        rollback_results = verify_failed_attempt(
            attempt
        )

        with database_transaction() as conn:

            with conn.cursor(
                cursor_factory=RealDictCursor
            ) as cursor:

                after_count = get_customer_count(
                    cursor
                )

                final_watermark = get_watermark(
                    cursor,
                    SOURCE_NAME,
                )

        core_preserved = (
            before_count is not None
            and before_count == after_count
        )

        watermark_preserved = (
            starting_watermark is not None
            and starting_watermark == final_watermark
        )

        report = {
            **attempt,
            "status": "Failed",
            "source_checksum": checksum,
            "source_records": len(records),
            "processed_before_rollback": processed,
            "committed_records": 0,
            "error_message": error_message,
            "rollback_verification": rollback_results,
            "core_customers_before": before_count,
            "core_customers_after": after_count,
            "core_count_preserved": core_preserved,
            "watermark_preserved": watermark_preserved,
            "starting_watermark": starting_watermark,
            "final_watermark": final_watermark,
            "execution_time_seconds": round(
                time.perf_counter() - start_time,
                4,
            ),
        }

        report_path = write_recovery_report(
            report
        )

        for key, value in report.items():

            print(f"{key}: {value}")

        print(f"\nReport: {report_path}")

        if not isinstance(
            error,
            SimulatedPipelineFailure,
        ):

            raise

        if not core_preserved or not watermark_preserved:

            raise RuntimeError(
                "Recovery verification failed"
            )

        return report

    report = {
        **attempt,
        "status": "Success",
        "source_checksum": checksum,
        "source_records": len(records),
        "processed_records": processed,
        "accepted_records": (
            counts["Inserted"]
            + counts["Updated"]
            + counts["Unchanged"]
        ),
        "inserted_records": counts["Inserted"],
        "updated_records": counts["Updated"],
        "unchanged_records": counts["Unchanged"],
        "rejected_records": counts["Rejected"],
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

    report_path = write_recovery_report(
        report
    )

    for key, value in report.items():

        print(f"{key}: {value}")

    print(f"\nReport: {report_path}")

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--simulate-failure",
        action="store_true",
    )

    mode.add_argument(
        "--retry-batch",
        type=int,
    )

    parser.add_argument(
        "--fail-after",
        type=int,
        default=100,
    )

    args = parser.parse_args()

    if args.simulate_failure:

        run_recovery(
            fail_after=args.fail_after
        )

    else:

        run_recovery(
            retry_batch_id=args.retry_batch
        )