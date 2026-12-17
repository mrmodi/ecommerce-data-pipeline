import argparse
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
    advance_watermark,
)

from src.incremental.incremental_extractor import (
    extract_customers,
)

from src.incremental.upsert_engine import (
    upsert_customer,
    CUSTOMER_COLUMNS,
)


SOURCE_NAME = "customers"

SOURCE_TYPE = "CSV"

PIPELINE_NAME = "E-commerce Data Engineering Pipeline"

SOURCE_FILE = (
    DATA_DIR
    / "incremental"
    / "customers_incremental.csv"
)


def json_value(value):

    return Json(
        serialize_value(value)
    )


def create_pipeline_run(cursor):

    cursor.execute(
        """
        INSERT INTO audit.pipeline_runs (
            pipeline_name,
            load_type,
            status
        )
        VALUES (
            %s,
            'Incremental',
            'Running'
        )
        RETURNING run_id
        """,
        (PIPELINE_NAME,),
    )

    return cursor.fetchone()["run_id"]


def create_batch(
    cursor,
    run_id,
    record_count,
    replay,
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
            %s,
            1,
            %s,
            %s,
            %s,
            %s,
            1,
            %s,
            'Running',
            clock_timestamp(),
            %s
        )
        RETURNING batch_id
        """,
        (
            run_id,
            SOURCE_NAME,
            SOURCE_TYPE,
            str(SOURCE_FILE),
            record_count,
            record_count,
            Json({
                "replay": replay,
                "position_type":
                    "Extracted batch positions",
                "original_source_positions":
                    "Preserved in staging records"
            }),
        ),
    )

    return cursor.fetchone()["batch_id"]


def stage_customer(
    cursor,
    batch_id,
    extracted_record,
):

    raw = extracted_record["raw_payload"]

    values = [
        raw.get(column)
        for column in CUSTOMER_COLUMNS
    ]

    values.extend([
        batch_id,
        str(SOURCE_FILE),
        extracted_record["source_row_number"],
    ])

    columns = CUSTOMER_COLUMNS + [
        "batch_id",
        "source_file",
        "source_row_number",
    ]

    placeholders = ", ".join(
        ["%s"] * len(columns)
    )

    query = f"""
        INSERT INTO staging.customers (
            {", ".join(columns)}
        )
        VALUES ({placeholders})
        RETURNING staging_id
    """

    cursor.execute(
        query,
        values,
    )

    return cursor.fetchone()["staging_id"]


def save_cleaned_record(
    cursor,
    run_id,
    batch_id,
    staging_id,
    record_key,
    result,
):

    cursor.execute(
        """
        INSERT INTO staging.cleaned_records (
            run_id,
            batch_id,
            source_name,
            staging_id,
            record_key,
            cleaned_payload,
            cleaning_status,
            errors,
            warnings
        )
        VALUES (
            %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s
        )
        """,
        (
            run_id,
            batch_id,
            SOURCE_NAME,
            staging_id,
            str(record_key),
            json_value(
                result["cleaned_record"]
            ),
            result["status"],
            json_value(
                result["errors"]
            ),
            json_value(
                result["warnings"]
            ),
        ),
    )


def validate_customer(
    cursor,
    payload,
):

    errors = []

    email = payload.get("email")

    if email is not None:

        cursor.execute(
            """
            SELECT customer_id
            FROM core.customers
            WHERE email = %s
                AND customer_id <> %s
            LIMIT 1
            """,
            (
                email,
                payload["customer_id"],
            ),
        )

        if cursor.fetchone() is not None:

            errors.append({
                "field": "email",
                "reason":
                    "Email belongs to another customer",
                "rule_code":
                    "DUPLICATE_UNIQUE_KEY",
                "category":
                    "Duplicate",
            })

    cursor.execute(
        """
        SELECT
            jsonb_populate_record_valid(
                NULL::core.customers,
                %s::jsonb
            ) AS valid
        """,
        (
            json_value(payload),
        ),
    )

    if not cursor.fetchone()["valid"]:

        errors.append({
            "field": "cleaned_payload",
            "reason":
                "Incompatible PostgreSQL data types",
            "rule_code":
                "INVALID_CORE_DATA_TYPE",
            "category":
                "Invalid Type",
        })

    return errors


def save_validation_issues(
    cursor,
    run_id,
    staging_id,
    errors,
):

    for error in errors:

        dimension = (
            "Uniqueness"
            if error["category"] == "Duplicate"
            else "Validity"
        )

        cursor.execute(
            """
            INSERT INTO staging.validation_issues (
                run_id,
                source_name,
                staging_id,
                rule_code,
                quality_dimension,
                field_name,
                severity,
                error_message
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, 'Error', %s
            )
            ON CONFLICT DO NOTHING
            """,
            (
                run_id,
                SOURCE_NAME,
                staging_id,
                error["rule_code"],
                dimension,
                error["field"],
                error["reason"],
            ),
        )


def save_rejected_record(
    cursor,
    run_id,
    batch_id,
    staging_id,
    extracted_record,
    result,
    validation_errors,
):

    reasons = []

    for error in result["errors"]:

        reasons.append({
            "stage": "Cleaning",
            "field_name": error["field"],
            "reason": error["reason"],
            "severity": "Error",
            "category": "Business Rule",
        })

    for error in validation_errors:

        reasons.append({
            "stage": "Validation",
            "field_name": error["field"],
            "rule_code": error["rule_code"],
            "reason": error["reason"],
            "severity": "Error",
            "category": error["category"],
        })

    if not reasons:

        raise RuntimeError(
            "Rejected record has no rejection reasons"
        )

    category = (
        "Multiple"
        if len(reasons) > 1
        else reasons[0]["category"]
    )

    raw_payload = json.dumps(
        extracted_record["raw_payload"],
        ensure_ascii=False,
    )

    metadata = {
        "run_id": run_id,
        "pipeline_stage": "Incremental",
        "cleaned_payload":
            result["cleaned_record"],
        "warnings":
            result["warnings"],
    }

    cursor.execute(
        """
        INSERT INTO audit.rejected_records (
            batch_id,
            staging_table,
            staging_id,
            record_key,
            source_name,
            source_type,
            source_location,
            source_record_number,
            raw_payload,
            rejection_category,
            rejection_reasons,
            reason_count,
            severity,
            status,
            metadata
        )
        VALUES (
            %s, 'staging.customers',
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, 'Error',
            'Pending', %s
        )
        """,
        (
            batch_id,
            staging_id,
            str(
                extracted_record["customer_id"]
            ),
            SOURCE_NAME,
            SOURCE_TYPE,
            str(SOURCE_FILE),
            extracted_record["source_row_number"],
            raw_payload,
            category,
            json_value(reasons),
            len(reasons),
            json_value(metadata),
        ),
    )


def process_customer(
    cursor,
    run_id,
    batch_id,
    extracted_record,
):

    staging_id = stage_customer(
        cursor,
        batch_id,
        extracted_record,
    )

    result = clean_customer(
        extracted_record["raw_payload"]
    )

    save_cleaned_record(
        cursor,
        run_id,
        batch_id,
        staging_id,
        extracted_record["customer_id"],
        result,
    )

    validation_errors = []

    if result["status"] == "Candidate":

        validation_errors = validate_customer(
            cursor,
            result["cleaned_record"],
        )

        if validation_errors:

            save_validation_issues(
                cursor,
                run_id,
                staging_id,
                validation_errors,
            )

    if (
        result["status"] == "Rejected"
        or validation_errors
    ):

        save_rejected_record(
            cursor,
            run_id,
            batch_id,
            staging_id,
            extracted_record,
            result,
            validation_errors,
        )

        return "Rejected"

    return upsert_customer(
        cursor,
        result["cleaned_record"],
    )


def get_customer_count(cursor):

    cursor.execute(
        """
        SELECT COUNT(*) AS total
        FROM core.customers
        """
    )

    return cursor.fetchone()["total"]


def verify_counts(
    counts,
    extracted_count,
    before_count,
    after_count,
):

    processed = sum(counts.values())

    if processed != extracted_count:

        raise RuntimeError(
            "Processed record balance failed"
        )

    if (
        after_count
        != before_count + counts["Inserted"]
    ):

        raise RuntimeError(
            "Core customer count verification failed"
        )


def finalize_batch(
    cursor,
    batch_id,
    counts,
    extracted_count,
):

    accepted = (
        counts["Inserted"]
        + counts["Updated"]
        + counts["Unchanged"]
    )

    checkpoint = {
        "stage": "completed",
        "staging_completed": True,
        "cleaning_completed": True,
        "validation_completed": True,
        "core_loading_completed": True,
        "records_processed": extracted_count,
        "records_accepted": accepted,
        "records_rejected": counts["Rejected"],
    }

    cursor.execute(
        """
        UPDATE audit.ingestion_batches

        SET
            status = 'Success',

            records_extracted = %s,
            records_staged = %s,
            records_processed = %s,
            records_accepted = %s,
            records_rejected = %s,
            records_inserted = %s,
            records_updated = %s,
            records_unchanged = %s,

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

            checkpoint = %s,

            updated_at = clock_timestamp()

        WHERE batch_id = %s
            AND status = 'Running'
        """,
        (
            extracted_count,
            extracted_count,
            extracted_count,
            accepted,
            counts["Rejected"],
            counts["Inserted"],
            counts["Updated"],
            counts["Unchanged"],
            Json(checkpoint),
            batch_id,
        ),
    )

    if cursor.rowcount != 1:

        raise RuntimeError(
            "Batch finalization failed"
        )


def finalize_run(
    cursor,
    run_id,
):

    cursor.execute(
        """
        UPDATE audit.pipeline_runs p

        SET
            status = 'Success',

            records_extracted =
                b.records_extracted,

            records_staged =
                b.records_staged,

            records_processed =
                b.records_processed,

            records_accepted =
                b.records_accepted,

            records_rejected =
                b.records_rejected,

            records_inserted =
                b.records_inserted,

            records_updated =
                b.records_updated,

            records_unchanged =
                b.records_unchanged,

            total_batches = 1,
            successful_batches = 1,
            failed_batches = 0,

            completed_at = clock_timestamp(),

            duration_seconds = ROUND(
                EXTRACT(
                    EPOCH FROM (
                        clock_timestamp()
                        - p.started_at
                    )
                )::NUMERIC,
                4
            ),

            updated_at = clock_timestamp()

        FROM audit.ingestion_batches b

        WHERE p.run_id = %s
            AND b.run_id = p.run_id
            AND b.status = 'Success'
            AND p.status = 'Running'
        """,
        (run_id,),
    )

    if cursor.rowcount != 1:

        raise RuntimeError(
            "Pipeline finalization failed"
        )


def write_report(report):

    report_dir = (
        REPORTS_DIR / "incremental"
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    run_id = report["run_id"]

    if run_id is None:

        filename = (
            "incremental_no_changes_report.json"
        )

    else:

        filename = (
            f"incremental_run_{run_id}_report.json"
        )

    report_path = report_dir / filename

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


def run_incremental(replay=False):

    start_time = time.perf_counter()

    counts = Counter({
        "Inserted": 0,
        "Updated": 0,
        "Unchanged": 0,
        "Rejected": 0,
    })

    run_id = None
    batch_id = None
    watermark_advanced = False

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

            watermark = get_watermark(
                cursor,
                SOURCE_NAME,
            )

            extraction = extract_customers(
                SOURCE_FILE,
                watermark,
                replay=replay,
            )

            records = extraction["records"]

            extracted_count = len(records)

            customer_ids = [
                record["customer_id"]
                for record in records
            ]

            if (
                len(customer_ids)
                != len(set(customer_ids))
            ):

                raise RuntimeError(
                    "Duplicate customer IDs "
                    "in incremental extraction"
                )

            before_count = get_customer_count(
                cursor
            )

            if records:

                run_id = create_pipeline_run(
                    cursor
                )

                batch_id = create_batch(
                    cursor,
                    run_id,
                    extracted_count,
                    replay,
                )

                for record in records:

                    outcome = process_customer(
                        cursor,
                        run_id,
                        batch_id,
                        record,
                    )

                    counts[outcome] += 1

                after_count = get_customer_count(
                    cursor
                )

                verify_counts(
                    counts,
                    extracted_count,
                    before_count,
                    after_count,
                )

                finalize_batch(
                    cursor,
                    batch_id,
                    counts,
                    extracted_count,
                )

                finalize_run(
                    cursor,
                    run_id,
                )

                if not replay:

                    upper = extraction[
                        "upper_watermark"
                    ]

                    affected = advance_watermark(
                        cursor,
                        SOURCE_NAME,
                        upper["updated_at"],
                        upper["record_key"],
                        run_id,
                    )

                    if affected != 1:

                        raise RuntimeError(
                            "Watermark advancement failed"
                        )

                    watermark_advanced = True

            else:

                after_count = before_count

            final_watermark = get_watermark(
                cursor,
                SOURCE_NAME,
            )

    elapsed = time.perf_counter() - start_time

    accepted = (
        counts["Inserted"]
        + counts["Updated"]
        + counts["Unchanged"]
    )

    report = {
        "run_id": run_id,
        "batch_id": batch_id,
        "source_name": SOURCE_NAME,

        "mode": (
            "Replay"
            if replay
            else "Incremental"
        ),

        "status": (
            "Success"
            if run_id is not None
            else "No Changes"
        ),

        "source_records":
            extraction["total_records"],

        "extracted_records":
            extracted_count,

        "filtered_records":
            extraction["filtered_records"],

        "processed_records":
            extracted_count,

        "accepted_records": accepted,

        "rejected_records":
            counts["Rejected"],

        "inserted_records":
            counts["Inserted"],

        "updated_records":
            counts["Updated"],

        "unchanged_records":
            counts["Unchanged"],

        "core_customers_before":
            before_count,

        "core_customers_after":
            after_count,

        "starting_watermark":
            watermark,

        "final_watermark":
            final_watermark,

        "watermark_advanced":
            watermark_advanced,

        "execution_time_seconds":
            round(elapsed, 4),
    }

    report_path = write_report(report)

    print("\nINCREMENTAL LOADING RESULTS")
    print("=" * 60)

    for key, value in report.items():

        print(f"{key}: {value}")

    print(f"\nReport: {report_path}")

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--replay",
        action="store_true",
    )

    args = parser.parse_args()

    run_incremental(
        replay=args.replay
    )