import csv
import io
import json
import time
import statistics
import random

from datetime import datetime, timedelta
from decimal import Decimal

from src.config.settings import (
    REPORTS_DIR,
)

from src.database.transaction import (
    database_transaction,
)


DATASET_SIZES = [
    10000,
    50000,
    100000,
]

REPETITIONS = 3

RANDOM_SEED = 42

METHODS = [
    "INSERT",
    "executemany",
    "COPY",
]


INSERT_QUERY = """
    INSERT INTO insertion_benchmark (
        record_id,
        customer_id,
        product_id,
        quantity,
        amount,
        created_at
    )
    VALUES (%s, %s, %s, %s, %s, %s)
"""


COPY_QUERY = """
    COPY insertion_benchmark (
        record_id,
        customer_id,
        product_id,
        quantity,
        amount,
        created_at
    )
    FROM STDIN
    WITH (FORMAT CSV)
"""


def generate_dataset(record_count):

    rng = random.Random(RANDOM_SEED)

    records = []

    base_date = datetime(2026, 1, 1)

    for record_id in range(
        1,
        record_count + 1,
    ):

        customer_id = rng.randint(
            1,
            500000,
        )

        product_id = rng.randint(
            1,
            100000,
        )

        quantity = rng.randint(1, 10)

        amount = Decimal(
            rng.randint(10000, 5000000)
        ) / Decimal("100")

        created_at = (
            base_date
            + timedelta(seconds=record_id)
        )

        records.append((
            record_id,
            customer_id,
            product_id,
            quantity,
            amount,
            created_at,
        ))

    return records


def create_benchmark_table(conn):

    with conn.cursor() as cursor:

        cursor.execute(
            """
            CREATE TEMP TABLE insertion_benchmark (
                record_id BIGINT PRIMARY KEY,
                customer_id BIGINT NOT NULL,
                product_id BIGINT NOT NULL,

                quantity INTEGER NOT NULL
                    CHECK (quantity > 0),

                amount NUMERIC(12, 2) NOT NULL
                    CHECK (amount >= 0),

                created_at TIMESTAMP NOT NULL
            )

            ON COMMIT PRESERVE ROWS
            """
        )

    conn.commit()


def reset_benchmark_table(conn):

    with conn.cursor() as cursor:

        cursor.execute(
            """
            TRUNCATE TABLE
                insertion_benchmark
            """
        )

    conn.commit()


def insert_single_rows(cursor, records):

    for record in records:

        cursor.execute(
            INSERT_QUERY,
            record,
        )


def insert_executemany(cursor, records):

    cursor.executemany(
        INSERT_QUERY,
        records,
    )


def insert_copy(cursor, records):

    buffer = io.StringIO()

    writer = csv.writer(
        buffer,
        lineterminator="\n",
    )

    writer.writerows(records)

    buffer.seek(0)

    cursor.copy_expert(
        COPY_QUERY,
        buffer,
    )

    buffer.close()


def verify_records(conn, records):

    expected_count = len(records)

    expected_quantity = sum(
        record[3]
        for record in records
    )

    expected_amount = sum(
        record[4]
        for record in records
    )

    with conn.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT record_id),
                SUM(quantity),
                SUM(amount),
                MIN(record_id),
                MAX(record_id)

            FROM insertion_benchmark
            """
        )

        (
            actual_count,
            unique_count,
            actual_quantity,
            actual_amount,
            minimum_id,
            maximum_id,
        ) = cursor.fetchone()

    conn.commit()

    if actual_count != expected_count:

        raise RuntimeError(
            "Record count verification failed"
        )

    if unique_count != expected_count:

        raise RuntimeError(
            "Duplicate record verification failed"
        )

    if actual_quantity != expected_quantity:

        raise RuntimeError(
            "Quantity verification failed"
        )

    if actual_amount != expected_amount:

        raise RuntimeError(
            "Amount verification failed"
        )

    if minimum_id != 1:

        raise RuntimeError(
            "Minimum record ID mismatch"
        )

    if maximum_id != expected_count:

        raise RuntimeError(
            "Maximum record ID mismatch"
        )

    return {
        "expected_records": expected_count,
        "actual_records": actual_count,
        "duplicate_records": (
            actual_count - unique_count
        ),
        "quantity_verified": True,
        "amount_verified": True,
        "record_range_verified": True,
        "status": "Passed",
    }


def run_single_benchmark(
    conn,
    method,
    records,
    repetition,
):

    reset_benchmark_table(conn)

    start_time = time.perf_counter()

    try:

        with conn.cursor() as cursor:

            if method == "INSERT":

                insert_single_rows(
                    cursor,
                    records,
                )

            elif method == "executemany":

                insert_executemany(
                    cursor,
                    records,
                )

            elif method == "COPY":

                insert_copy(
                    cursor,
                    records,
                )

            else:

                raise ValueError(
                    f"Unsupported method: {method}"
                )

        conn.commit()

    except Exception:

        conn.rollback()

        raise

    elapsed = (
        time.perf_counter() - start_time
    )

    verification = verify_records(
        conn,
        records,
    )

    throughput = len(records) / elapsed

    result = {
        "method": method,
        "dataset_size": len(records),
        "repetition": repetition,

        "execution_time_seconds":
            round(elapsed, 6),

        "records_per_second":
            round(throughput, 2),

        "verification": verification,
    }

    print(
        f"{method:<15}"
        f"{len(records):>10,} records | "
        f"Trial {repetition} | "
        f"{elapsed:>10.4f}s | "
        f"{throughput:>12,.2f} rows/s | "
        "PASS"
    )

    return result


def summarize_results(results):

    summary = []

    for dataset_size in DATASET_SIZES:

        size_summary = []

        for method in METHODS:

            matching = [
                result
                for result in results

                if (
                    result["dataset_size"]
                    == dataset_size

                    and result["method"]
                    == method
                )
            ]

            timings = [
                result[
                    "execution_time_seconds"
                ]

                for result in matching
            ]

            median_time = statistics.median(
                timings
            )

            average_time = statistics.mean(
                timings
            )

            item = {
                "dataset_size": dataset_size,
                "method": method,
                "repetitions": len(timings),

                "minimum_seconds":
                    round(min(timings), 6),

                "maximum_seconds":
                    round(max(timings), 6),

                "average_seconds":
                    round(average_time, 6),

                "median_seconds":
                    round(median_time, 6),

                "standard_deviation_seconds":
                    round(
                        statistics.stdev(timings),
                        6,
                    ),

                "median_records_per_second":
                    round(
                        dataset_size / median_time,
                        2,
                    ),
            }

            size_summary.append(item)

        insert_baseline = next(
            item["median_seconds"]

            for item in size_summary

            if item["method"] == "INSERT"
        )

        fastest_time = min(
            item["median_seconds"]
            for item in size_summary
        )

        for item in size_summary:

            item["speedup_vs_insert"] = round(
                insert_baseline
                / item["median_seconds"],
                2,
            )

            item["fastest_method"] = (
                item["median_seconds"]
                == fastest_time
            )

        summary.extend(size_summary)

    return summary


def write_report(report):

    directory = (
        REPORTS_DIR / "benchmarks"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        directory
        / "insertion_benchmark_report.json"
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
        )

    temporary_path.replace(report_path)

    return report_path


def print_summary(summary):

    print("\n" + "=" * 95)

    print("INSERTION BENCHMARK SUMMARY")

    print("=" * 95)

    print(
        f"{'Records':>10} "
        f"{'Method':<15} "
        f"{'Median (s)':>12} "
        f"{'Rows/sec':>15} "
        f"{'Speedup':>12} "
        f"{'Fastest':>10}"
    )

    print("-" * 95)

    for item in summary:

        fastest = (
            "YES"
            if item["fastest_method"]
            else "-"
        )

        print(
            f"{item['dataset_size']:>10,} "
            f"{item['method']:<15} "
            f"{item['median_seconds']:>12.4f} "
            f"{item['median_records_per_second']:>15,.2f} "
            f"{item['speedup_vs_insert']:>11.2f}x "
            f"{fastest:>10}"
        )


def run_benchmarks():

    start_time = time.perf_counter()

    results = []

    print("\nPOSTGRESQL INSERTION BENCHMARK")

    print("=" * 95)

    print(f"Dataset sizes: {DATASET_SIZES}")

    print(f"Repetitions: {REPETITIONS}")

    print("Table type: Temporary")

    print("Transactions: One per benchmark")

    print("Primary key: Enabled")

    print("Core data modification: Disabled")

    print("=" * 95)

    with database_transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute("SELECT version()")

            postgres_version = (
                cursor.fetchone()[0]
            )

        create_benchmark_table(conn)

        # Small warm-up, excluded from results.

        warmup_records = generate_dataset(1000)

        print("\nRunning warm-up tests...")

        for method in METHODS:

            run_single_benchmark(
                conn,
                method,
                warmup_records,
                0,
            )

        print("\nRunning measured benchmarks...")

        for dataset_size in DATASET_SIZES:

            records = generate_dataset(
                dataset_size
            )

            print(
                f"\nDataset: "
                f"{dataset_size:,} records"
            )

            for repetition in range(
                1,
                REPETITIONS + 1,
            ):

                # Rotate method order to reduce
                # systematic ordering bias.

                offset = (
                    repetition - 1
                ) % len(METHODS)

                ordered_methods = (
                    METHODS[offset:]
                    + METHODS[:offset]
                )

                for method in ordered_methods:

                    result = run_single_benchmark(
                        conn,
                        method,
                        records,
                        repetition,
                    )

                    results.append(result)

        with conn.cursor() as cursor:

            cursor.execute(
                """
                DROP TABLE
                    pg_temp.insertion_benchmark
                """
            )

    summary = summarize_results(results)

    total_checks = len(results)

    passed_checks = sum(
        result["verification"]["status"]
        == "Passed"

        for result in results
    )

    report = {
        "phase": 14,
        "package": "8A",
        "benchmark_name":
            "PostgreSQL Insertion Performance",

        "status": (
            "Passed"
            if passed_checks == total_checks
            else "Failed"
        ),

        "postgresql_version":
            postgres_version,

        "configuration": {
            "dataset_sizes": DATASET_SIZES,
            "repetitions": REPETITIONS,
            "random_seed": RANDOM_SEED,
            "methods": METHODS,
            "table_type": "Temporary",
            "primary_key_enabled": True,
            "check_constraints_enabled": True,
            "transaction_per_trial": 1,
            "warmup_records": 1000,
            "warmup_excluded": True,
            "dataset_generation_timed": False,
            "commit_timed": True,
            "copy_serialization_timed": True,
            "verification_timed": False,
        },

        "total_benchmark_trials": total_checks,

        "passed_trials": passed_checks,

        "failed_trials": (
            total_checks - passed_checks
        ),

        "total_records_loaded_across_trials": sum(
            result["dataset_size"]
            for result in results
        ),

        "core_data_modified": False,

        "staging_data_modified": False,

        "audit_data_modified": False,

        "summary": summary,

        "individual_results": results,

        "total_execution_time_seconds": round(
            time.perf_counter() - start_time,
            4,
        ),
    }

    report_path = write_report(report)

    print_summary(summary)

    print("\nFINAL BENCHMARK VERIFICATION")

    print("=" * 60)

    print(f"Status: {report['status']}")

    print(f"Total trials: {total_checks}")

    print(f"Passed trials: {passed_checks}")

    print(
        f"Failed trials: "
        f"{report['failed_trials']}"
    )

    print(
        f"Total records loaded across trials: "
        f"{report['total_records_loaded_across_trials']:,}"
    )

    print(
        f"Total execution time: "
        f"{report['total_execution_time_seconds']}s"
    )

    print("Core data modified: False")

    print("Staging data modified: False")

    print("Audit data modified: False")

    print(f"Report: {report_path}")

    return report


if __name__ == "__main__":

    run_benchmarks()