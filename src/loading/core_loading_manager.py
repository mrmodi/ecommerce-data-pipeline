import argparse
import json
import time

from datetime import datetime, timezone

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)

from src.loading.core_loader import (
    EXPECTED_COUNTS,
    LOAD_ORDER,
    get_core_count,
    load_core_table,
    load_payments,
)


def verify_quality_gate(cursor, run_id):
    cursor.execute(
        """
        SELECT
            source_name,
            quality_gate_status,
            records_accepted,
            critical_issue_count

        FROM audit.quality_scores

        WHERE run_id = %s
            AND score_scope = 'Dataset'
            AND evaluation_stage = 'Cleaned'
            AND validation_version = '1.0.0'
            AND scoring_version = '1.0.0'
        """,
        (run_id,),
    )

    results = cursor.fetchall()

    if len(results) != len(LOAD_ORDER):
        raise RuntimeError(
            "Missing dataset quality scores"
        )

    verified_sources = set()

    for source, status, accepted, critical in results:

        if source not in EXPECTED_COUNTS:
            raise RuntimeError(
                f"Unexpected source: {source}"
            )

        if status != "Passed":
            raise RuntimeError(
                f"Quality gate failed: {source}"
            )

        if critical != 0:
            raise RuntimeError(
                f"Unresolved critical issues: {source}"
            )

        if accepted != EXPECTED_COUNTS[source]:
            raise RuntimeError(
                f"Unexpected accepted count: {source}"
            )

        verified_sources.add(source)

    if verified_sources != set(LOAD_ORDER):
        raise RuntimeError(
            "Quality gate dataset mismatch"
        )

    print(
        "Quality gate verified: PASSED",
        flush=True,
    )


def verify_empty_core(cursor):
    for table_name in LOAD_ORDER:

        count = get_core_count(
            cursor,
            table_name,
        )

        if count != 0:
            raise RuntimeError(
                f"core.{table_name} is not empty. "
                f"Existing records: {count:,}"
            )

    print(
        "Core tables verified: EMPTY",
        flush=True,
    )


def verify_foreign_keys(cursor):
    cursor.execute(
        """
        SELECT
            conrelid::regclass::text,
            conname,
            convalidated

        FROM pg_constraint

        WHERE contype = 'f'
            AND connamespace = 'core'::regnamespace

        ORDER BY
            conrelid::regclass::text,
            conname
        """
    )

    constraints = cursor.fetchall()

    if len(constraints) != 5:
        raise RuntimeError(
            "Unexpected number of core foreign keys"
        )

    results = []

    for table_name, name, validated in constraints:

        if not validated:
            raise RuntimeError(
                f"Unvalidated foreign key: {name}"
            )

        results.append({
            "table_name": table_name,
            "constraint_name": name,
            "validated": validated,
        })

    return results


def verify_record_counts(cursor):
    results = {}

    for table_name in LOAD_ORDER:

        actual = get_core_count(
            cursor,
            table_name,
        )

        expected = EXPECTED_COUNTS[table_name]

        if actual != expected:
            raise RuntimeError(
                f"{table_name}: expected "
                f"{expected:,}, found {actual:,}"
            )

        results[table_name] = {
            "expected": expected,
            "actual": actual,
            "difference": actual - expected,
            "status": "Passed",
        }

    return results


def write_loading_report(report):
    report_dir = REPORTS_DIR / "loading"

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = (
        report_dir
        / f"core_loading_run_{report['run_id']}_report.json"
    )

    temporary_path = file_path.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            allow_nan=False,
        )

    temporary_path.replace(file_path)

    return file_path


def run_core_loading(run_id):
    if run_id != 5:
        raise ValueError(
            "This full-load implementation "
            "is configured for run 5"
        )

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    start_time = time.perf_counter()

    dataset_results = []

    print("\nCORE LAYER LOADING")
    print("=" * 60)

    with database_transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(%s, %s)
                """,
                (16005, run_id),
            )

            cursor.execute(
                """
                LOCK TABLE
                    core.customers,
                    core.products,
                    core.orders,
                    core.order_items,
                    core.payments
                IN SHARE ROW EXCLUSIVE MODE
                """
            )

            verify_quality_gate(
                cursor,
                run_id,
            )

            verify_empty_core(cursor)

            verify_foreign_keys(cursor)

            for table_name in LOAD_ORDER:

                print(
                    f"\nLoading {table_name}...",
                    flush=True,
                )

                table_start = time.perf_counter()

                payment_details = None

                if table_name == "payments":

                    payment_details = load_payments(
                        cursor,
                        run_id,
                    )

                    inserted = payment_details["total"]

                else:

                    inserted = load_core_table(
                        cursor,
                        run_id,
                        table_name,
                    )

                expected = EXPECTED_COUNTS[table_name]

                if inserted != expected:
                    raise RuntimeError(
                        f"{table_name}: expected "
                        f"{expected:,}, inserted "
                        f"{inserted:,}"
                    )

                elapsed = (
                    time.perf_counter()
                    - table_start
                )

                result = {
                    "source_name": table_name,
                    "expected_records": expected,
                    "inserted_records": inserted,
                    "execution_time_seconds": round(
                        elapsed,
                        4,
                    ),
                    "records_per_second": round(
                        inserted / elapsed,
                        2,
                    ) if elapsed else None,
                    "status": "Success",
                }

                if payment_details is not None:
                    result["transaction_breakdown"] = (
                        payment_details
                    )

                dataset_results.append(result)

                print(
                    f"  Inserted: {inserted:,}",
                    flush=True,
                )

                print(
                    f"  Time: {elapsed:.2f} seconds",
                    flush=True,
                )

            print(
                "\nVerifying core record counts...",
                flush=True,
            )

            count_verification = verify_record_counts(
                cursor
            )

            foreign_key_verification = (
                verify_foreign_keys(cursor)
            )

            total_inserted = sum(
                result["inserted_records"]
                for result in dataset_results
            )

            if total_inserted != 9697561:
                raise RuntimeError(
                    "Total inserted count mismatch"
                )

            print(
                "All checks passed. Committing...",
                flush=True,
            )

    elapsed = time.perf_counter() - start_time

    report = {
        "run_id": run_id,
        "load_type": "Full",
        "status": "Success",
        "started_at": started_at,
        "completed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_input_records": 10000000,
        "total_inserted_records": total_inserted,
        "total_rejected_records": 302439,
        "execution_time_seconds": round(
            elapsed,
            4,
        ),
        "records_per_second": round(
            total_inserted / elapsed,
            2,
        ),
        "transaction_status": "Committed",
        "datasets": dataset_results,
        "count_verification": count_verification,
        "foreign_key_verification": (
            foreign_key_verification
        ),
    }

    file_path = write_loading_report(report)

    print("\nCORE LOADING COMPLETED")
    print("=" * 60)

    print(
        f"Inserted records: {total_inserted:,}"
    )

    print(
        f"Rejected records: 302,439"
    )

    print(
        f"Execution time: {elapsed:.2f} seconds"
    )

    print(
        f"Throughput: "
        f"{report['records_per_second']:,.2f} "
        f"records/second"
    )

    print("Transaction: COMMITTED")
    print(f"Report: {file_path}")

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--run-id",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    run_core_loading(args.run_id)