
import argparse
import json
import time

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction
)

from src.profiling.customer_profiler import (
    generate_customer_profile
)

from src.profiling.product_profiler import (
    generate_product_profile
)

from src.profiling.order_profiler import (
    generate_order_profile
)

from src.profiling.order_item_profiler import (
    generate_order_item_profile
)

from src.profiling.payment_profiler import (
    generate_payment_profile
)


PROFILERS = {
    "customers": generate_customer_profile,
    "products": generate_product_profile,
    "orders": generate_order_profile,
    "order_items": generate_order_item_profile,
    "payments": generate_payment_profile
}


EXPECTED_COUNTS = {
    "customers": 500000,
    "products": 100000,
    "orders": 2000000,
    "order_items": 5000000,
    "payments": 2400000
}


def read_profile(file_path):

    with file_path.open(
        "r", encoding="utf-8"
    ) as file:

        return json.load(file)


def validate_profile(report, table_name, run_id):

    if report["table_name"] != table_name:
        raise ValueError("Incorrect table name.")

    if report["run_id"] != run_id:
        raise ValueError("Incorrect run ID.")

    consolidated = report["consolidated_profiling"]

    total = report["total_records"]

    affected = consolidated["unique_affected_records"]

    unaffected = consolidated["unaffected_records"]

    if consolidated["total_records"] != total:
        raise ValueError("Record counts do not match.")

    if affected + unaffected != total:
        raise ValueError("Consolidated counts do not match.")

    if min(affected, unaffected) < 0:
        raise ValueError("Negative profiling counts.")

    if (
        consolidated["row_issue_records"]
        + consolidated["duplicate_affected_records"]
        - consolidated["overlapping_records"]
        != affected
    ):
        raise ValueError("Issue overlap counts do not match.")

    if run_id == 5:

        if total != EXPECTED_COUNTS[table_name]:
            raise ValueError(
                f"Unexpected record count for {table_name}."
            )


def run_profiling(run_id, reuse_existing=False):

    start = time.perf_counter()

    report_directory = REPORTS_DIR / "profiling"

    report_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    summary = {
        "run_id": run_id,
        "datasets": {},
        "total_records": 0,
        "total_affected_records": 0,
        "total_unaffected_records": 0
    }

    for table_name, profiler in PROFILERS.items():

        dataset_start = time.perf_counter()

        file_path = (
            report_directory
            / f"{table_name}_run_{run_id}_profile.json"
        )

        reused = (
            reuse_existing
            and file_path.exists()
        )

        print(
            f"\nProcessing {table_name}...",
            flush=True
        )

        if reused:

            print("Reusing existing report.")

        else:

            with database_transaction() as conn:

                file_path = profiler(conn, run_id)

        report = read_profile(file_path)

        validate_profile(
            report, table_name, run_id
        )

        consolidated = report["consolidated_profiling"]

        total = report["total_records"]

        affected = consolidated[
            "unique_affected_records"
        ]

        unaffected = consolidated[
            "unaffected_records"
        ]

        elapsed = (
            time.perf_counter() - dataset_start
        )

        summary["datasets"][table_name] = {
            "total_records": total,
            "affected_records": affected,
            "unaffected_records": unaffected,

            "affected_percentage": (
                round(affected / total * 100, 4)
                if total else 0
            ),

            "execution_time_seconds": (
                None if reused else round(elapsed, 2)
            ),

            "records_per_second": (
                None if reused
                else round(total / elapsed, 2)
            ),

            "reused_existing_report": reused,
            "report_path": str(file_path)
        }

        summary["total_records"] += total

        summary["total_affected_records"] += affected

        summary["total_unaffected_records"] += unaffected

        print(f"Total records: {total:,}")
        print(f"Affected records: {affected:,}")
        print(f"Unaffected records: {unaffected:,}")

        if not reused:

            print(
                f"Execution time: {elapsed:.2f} seconds"
            )

    total = summary["total_records"]

    summary["affected_percentage"] = (
        round(
            summary["total_affected_records"]
            / total * 100,
            4
        )
        if total else 0
    )

    summary["unaffected_percentage"] = (
        round(
            summary["total_unaffected_records"]
            / total * 100,
            4
        )
        if total else 0
    )

    summary["manager_execution_time_seconds"] = round(
        time.perf_counter() - start,
        2
    )

    summary_path = (
        report_directory
        / f"profiling_run_{run_id}_summary.json"
    )

    with summary_path.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\n" + "=" * 60)
    print("PROFILING COMPLETED")
    print("=" * 60)

    print(json.dumps(summary, indent=4))

    print("\nSummary report:", summary_path)

    return summary


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--run-id",
        type=int,
        required=True
    )

    parser.add_argument(
        "--reuse-existing",
        action="store_true"
    )

    args = parser.parse_args()

    run_profiling(
        args.run_id,
        args.reuse_existing
    )
