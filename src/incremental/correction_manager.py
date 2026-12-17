import json

from psycopg2.extras import Json, RealDictCursor

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)

from src.cleaning.customer_cleaner import (
    clean_customer,
)

from src.cleaning.cleaning_utils import (
    serialize_value,
)


ORIGINAL_RUN_ID = 7

FIRST_CUSTOMER_ID = 500501

LAST_CUSTOMER_ID = 500550

EXPECTED_RECORDS = 50

CORRECTED_BY = "synthetic_data_correction"


def get_rejected_customers(cursor):

    cursor.execute(
        """
        SELECT
            r.rejection_id,
            r.record_key,
            r.raw_payload,
            r.rejection_reasons,
            r.status

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b
            ON b.batch_id = r.batch_id

        WHERE b.run_id = %s
            AND r.source_name = 'customers'
            AND r.status = 'Pending'

            AND r.record_key IN (
                SELECT generate_series(
                    %s::BIGINT,
                    %s::BIGINT
                )::TEXT
            )

        ORDER BY r.rejection_id

        FOR UPDATE OF r
        """,
        (
            ORIGINAL_RUN_ID,
            FIRST_CUSTOMER_ID,
            LAST_CUSTOMER_ID,
        ),
    )

    return cursor.fetchall()


def correct_customer(record):

    original = json.loads(
        record["raw_payload"]
    )

    customer_id = int(
        original["customer_id"]
    )

    if customer_id != int(record["record_key"]):

        raise ValueError(
            "Customer record key mismatch"
        )

    if not (
        FIRST_CUSTOMER_ID
        <= customer_id
        <= LAST_CUSTOMER_ID
    ):

        raise ValueError(
            "Customer outside correction scope"
        )

    if original.get("status") != "INVALID_STATUS":

        raise ValueError(
            f"Unexpected status for customer "
            f"{customer_id}"
        )

    corrected = original.copy()

    corrected["status"] = "Active"

    result = clean_customer(corrected)

    if result["status"] != "Candidate":

        raise ValueError(
            f"Correction validation failed for "
            f"{customer_id}: {result['errors']}"
        )

    return corrected


def save_correction(
    cursor,
    rejection_id,
    corrected,
):

    cursor.execute(
        """
        UPDATE audit.rejected_records

        SET
            corrected_payload = %s,

            correction_notes = %s,

            corrected_by = %s,

            corrected_at = clock_timestamp(),

            status = 'Corrected',

            updated_at = clock_timestamp()

        WHERE rejection_id = %s
            AND status = 'Pending'
        """,
        (
            Json(corrected),
            (
                "Synthetic dataset correction: "
                "INVALID_STATUS replaced with Active"
            ),
            CORRECTED_BY,
            rejection_id,
        ),
    )

    if cursor.rowcount != 1:

        raise RuntimeError(
            f"Correction update failed: "
            f"{rejection_id}"
        )


def write_report(report):

    report_dir = (
        REPORTS_DIR / "reprocessing"
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        report_dir / "correction_report.json"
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


def run_correction():

    corrected_records = []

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

            records = get_rejected_customers(
                cursor
            )

            if not records:

                print(
                    "No pending records in "
                    "the correction scope."
                )

                return

            if len(records) != EXPECTED_RECORDS:

                raise RuntimeError(
                    f"Expected {EXPECTED_RECORDS} "
                    f"records, found {len(records)}"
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
                    "Correction customer IDs mismatch"
                )

            for record in records:

                corrected = correct_customer(
                    record
                )

                save_correction(
                    cursor,
                    record["rejection_id"],
                    corrected,
                )

                corrected_records.append({
                    "rejection_id":
                        record["rejection_id"],

                    "customer_id":
                        corrected["customer_id"],

                    "field": "status",

                    "original_value":
                        "INVALID_STATUS",

                    "corrected_value":
                        "Active",
                })

    report = {
        "source_name": "customers",
        "original_run_id": ORIGINAL_RUN_ID,
        "status": "Success",
        "records_corrected":
            len(corrected_records),
        "original_payload_preserved": True,
        "core_data_modified": False,
        "watermark_advanced": False,
        "corrections": corrected_records,
    }

    report_path = write_report(report)

    print("\nCUSTOMER CORRECTION RESULTS")
    print("=" * 60)
    print("Status: Success")
    print(f"Original run: {ORIGINAL_RUN_ID}")
    print(
        f"Records corrected: "
        f"{len(corrected_records)}"
    )
    print("Original value: INVALID_STATUS")
    print("Corrected value: Active")
    print("Original payload preserved: True")
    print("Core data modified: False")
    print("Watermark advanced: False")
    print(f"Report: {report_path}")

    return report


if __name__ == "__main__":

    run_correction()