import argparse
import json
import time

from psycopg2.extras import RealDictCursor

from src.config.settings import (
    DATA_DIR,
    REPORTS_DIR,
)

from src.database.transaction import (
    database_transaction,
)

from src.incremental.watermark_manager import (
    get_watermark,
)

from src.incremental.incremental_extractor import (
    extract_customers,
)


def serialize_json(value):

    if hasattr(value, "isoformat"):

        return value.isoformat()

    raise TypeError(
        f"Unsupported JSON type: {type(value)}"
    )


def run_extraction(replay=False):

    start_time = time.perf_counter()

    file_path = (
        DATA_DIR
        / "incremental"
        / "customers_incremental.csv"
    )

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            watermark = get_watermark(
                cursor,
                "customers",
            )

    result = extract_customers(
        file_path,
        watermark,
        replay=replay,
    )

    customer_ids = [

        record["customer_id"]

        for record in result["records"]

    ]

    duplicate_count = (

        len(customer_ids)
        - len(set(customer_ids))

    )

    if duplicate_count != 0:

        raise RuntimeError(
            "Duplicate customer IDs in extracted data"
        )

    if result["total_records"] != 1000:

        raise RuntimeError(
            "Unexpected source record count"
        )

    if (

        result["extracted_records"]
        + result["filtered_records"]

        != result["total_records"]

    ):

        raise RuntimeError(
            "Extraction count balance failed"
        )

    if replay:

        if result["extracted_records"] != 1000:

            raise RuntimeError(
                "Replay extraction verification failed"
            )

    elapsed = time.perf_counter() - start_time

    report = {

        "source_name": "customers",

        "extraction_mode": (
            "Replay"
            if replay
            else "Incremental"
        ),

        "starting_watermark":
            watermark,

        "upper_watermark":
            result["upper_watermark"],

        "total_source_records":
            result["total_records"],

        "extracted_records":
            result["extracted_records"],

        "filtered_records":
            result["filtered_records"],

        "duplicate_customer_ids":
            duplicate_count,

        "execution_time_seconds":
            round(elapsed, 4),

        "watermark_advanced":
            False,

        "core_data_modified":
            False,

    }

    report_dir = (
        REPORTS_DIR
        / "incremental"
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_name = (

        "replay_extraction_report.json"

        if replay

        else "incremental_extraction_report.json"

    )

    report_path = (
        report_dir / report_name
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
            report,
            file,
            indent=4,
            default=serialize_json,
        )

    temporary_path.replace(report_path)

    print("\nCUSTOMER INCREMENTAL EXTRACTION")
    print("=" * 60)

    print(
        f"Mode: {report['extraction_mode']}"
    )

    print(
        f"Source records: "
        f"{result['total_records']:,}"
    )

    print(
        f"Extracted records: "
        f"{result['extracted_records']:,}"
    )

    print(
        f"Filtered records: "
        f"{result['filtered_records']:,}"
    )

    print(
        f"Duplicate customer IDs: "
        f"{duplicate_count}"
    )

    print(
        f"Upper watermark: "
        f"{result['upper_watermark']}"
    )

    print("Watermark advanced: No")
    print("Core data modified: No")

    print(f"Report: {report_path}")

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--replay",
        action="store_true",
    )

    args = parser.parse_args()

    run_extraction(
        replay=args.replay
    )