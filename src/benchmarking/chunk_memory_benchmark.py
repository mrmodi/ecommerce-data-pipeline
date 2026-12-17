import json
import time
import random
import statistics
import tracemalloc
import gc

from datetime import datetime, timedelta
from decimal import Decimal

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)

from src.benchmarking.insertion_benchmark import (
    create_benchmark_table,
    reset_benchmark_table,
    insert_copy,
)


TOTAL_RECORDS = 1000000

CHUNK_SIZES = [
    1000,
    5000,
    10000,
    25000,
    50000,
    100000,
    250000,
]

REPETITIONS = 3

RANDOM_SEED = 42

MIB = 1024 * 1024


def generate_chunks(
    total_records,
    chunk_size,
):

    rng = random.Random(RANDOM_SEED)

    base_date = datetime(2026, 1, 1)

    chunk = []

    for record_id in range(
        1,
        total_records + 1,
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

        chunk.append((
            record_id,
            customer_id,
            product_id,
            quantity,
            amount,
            created_at,
        ))

        if len(chunk) == chunk_size:

            yield chunk

            chunk = []

    if chunk:

        yield chunk


def calculate_expected_totals():

    quantity_total = 0

    amount_total = Decimal("0.00")

    record_count = 0

    for chunk in generate_chunks(
        TOTAL_RECORDS,
        10000,
    ):

        record_count += len(chunk)

        quantity_total += sum(
            record[3]
            for record in chunk
        )

        amount_total += sum(
            record[4]
            for record in chunk
        )

    return {
        "record_count": record_count,
        "quantity_total": quantity_total,
        "amount_total": amount_total,
    }


def verify_loaded_records(
    conn,
    expected,
):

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

            FROM pg_temp.insertion_benchmark
            """
        )

        (
            record_count,
            unique_count,
            quantity_total,
            amount_total,
            minimum_id,
            maximum_id,
        ) = cursor.fetchone()

    conn.commit()

    checks = {
        "record_count": (
            record_count
            == expected["record_count"]
        ),

        "unique_records": (
            unique_count
            == expected["record_count"]
        ),

        "quantity_total": (
            quantity_total
            == expected["quantity_total"]
        ),

        "amount_total": (
            amount_total
            == expected["amount_total"]
        ),

        "minimum_id": (
            minimum_id == 1
        ),

        "maximum_id": (
            maximum_id
            == expected["record_count"]
        ),
    }

    if not all(checks.values()):

        raise RuntimeError(
            f"Benchmark verification failed: "
            f"{checks}"
        )

    return {
        "status": "Passed",
        "records_loaded": record_count,
        "duplicate_records": (
            record_count - unique_count
        ),
        "checks": checks,
    }


def load_chunks(
    conn,
    chunk_size,
    total_records,
):

    records_loaded = 0

    chunks_processed = 0

    with conn.cursor() as cursor:

        for chunk in generate_chunks(
            total_records,
            chunk_size,
        ):

            insert_copy(
                cursor,
                chunk,
            )

            records_loaded += len(chunk)

            chunks_processed += 1

            del chunk

    conn.commit()

    expected_chunks = (
        total_records + chunk_size - 1
    ) // chunk_size

    if records_loaded != total_records:

        raise RuntimeError(
            "Loaded record count mismatch"
        )

    if chunks_processed != expected_chunks:

        raise RuntimeError(
            "Chunk count mismatch"
        )

    return {
        "records_loaded": records_loaded,
        "chunks_processed": chunks_processed,
    }


def run_timing_trial(
    conn,
    chunk_size,
    repetition,
    expected,
):

    reset_benchmark_table(conn)

    gc.collect()

    start_time = time.perf_counter()

    try:

        load_result = load_chunks(
            conn,
            chunk_size,
            TOTAL_RECORDS,
        )

    except Exception:

        conn.rollback()

        raise

    elapsed = (
        time.perf_counter() - start_time
    )

    verification = verify_loaded_records(
        conn,
        expected,
    )

    throughput = (
        TOTAL_RECORDS / elapsed
    )

    result = {
        "chunk_size": chunk_size,
        "repetition": repetition,

        "records_loaded":
            load_result["records_loaded"],

        "chunks_processed":
            load_result["chunks_processed"],

        "execution_time_seconds":
            round(elapsed, 6),

        "records_per_second":
            round(throughput, 2),

        "verification": verification,
    }

    print(
        f"Chunk: {chunk_size:>7,} | "
        f"Trial: {repetition} | "
        f"Time: {elapsed:>9.4f}s | "
        f"Throughput: "
        f"{throughput:>12,.2f} rows/s | "
        "PASS"
    )

    return result


def run_memory_trial(
    conn,
    chunk_size,
    expected,
):

    reset_benchmark_table(conn)

    gc.collect()

    tracemalloc.start()

    start_time = time.perf_counter()

    try:

        load_result = load_chunks(
            conn,
            chunk_size,
            TOTAL_RECORDS,
        )

        current_bytes, peak_bytes = (
            tracemalloc.get_traced_memory()
        )

    except Exception:

        conn.rollback()

        raise

    finally:

        tracemalloc.stop()

    elapsed = (
        time.perf_counter() - start_time
    )

    verification = verify_loaded_records(
        conn,
        expected,
    )

    result = {
        "chunk_size": chunk_size,

        "records_loaded":
            load_result["records_loaded"],

        "chunks_processed":
            load_result["chunks_processed"],

        "current_python_memory_mib":
            round(current_bytes / MIB, 4),

        "peak_python_memory_mib":
            round(peak_bytes / MIB, 4),

        "traced_execution_time_seconds":
            round(elapsed, 6),

        "verification": verification,
    }

    print(
        f"Chunk: {chunk_size:>7,} | "
        f"Peak Python memory: "
        f"{peak_bytes / MIB:>9.2f} MiB | "
        "PASS"
    )

    return result


def summarize_results(
    timing_results,
    memory_results,
):

    summary = []

    memory_map = {
        result["chunk_size"]: result
        for result in memory_results
    }

    for chunk_size in CHUNK_SIZES:

        matching = [
            result
            for result in timing_results

            if result["chunk_size"]
            == chunk_size
        ]

        timings = [
            result["execution_time_seconds"]
            for result in matching
        ]

        median_time = statistics.median(
            timings
        )

        memory = memory_map[chunk_size]

        summary.append({
            "chunk_size": chunk_size,

            "records_per_trial":
                TOTAL_RECORDS,

            "chunks_per_trial": (
                TOTAL_RECORDS
                + chunk_size - 1
            ) // chunk_size,

            "timing_repetitions":
                len(timings),

            "memory_repetitions": 1,

            "minimum_seconds":
                round(min(timings), 6),

            "maximum_seconds":
                round(max(timings), 6),

            "average_seconds":
                round(
                    statistics.mean(timings),
                    6,
                ),

            "median_seconds":
                round(median_time, 6),

            "standard_deviation_seconds":
                round(
                    statistics.stdev(timings),
                    6,
                ),

            "median_records_per_second":
                round(
                    TOTAL_RECORDS / median_time,
                    2,
                ),

            "peak_python_memory_mib":
                memory["peak_python_memory_mib"],
        })

    fastest = min(
        summary,
        key=lambda item:
            item["median_seconds"],
    )

    lowest_memory = min(
        summary,
        key=lambda item:
            item["peak_python_memory_mib"],
    )

    # Consider chunk sizes whose median time
    # is within 5% of the fastest result.

    maximum_acceptable_time = (
        fastest["median_seconds"] * 1.05
    )

    candidates = [
        item
        for item in summary

        if item["median_seconds"]
        <= maximum_acceptable_time
    ]

    # Among near-fastest options,
    # select the lowest-memory chunk size.

    recommended = min(
        candidates,
        key=lambda item: (
            item["peak_python_memory_mib"],
            item["median_seconds"],
            item["chunk_size"],
        ),
    )

    for item in summary:

        item["fastest"] = (
            item["chunk_size"]
            == fastest["chunk_size"]
        )

        item["lowest_memory"] = (
            item["chunk_size"]
            == lowest_memory["chunk_size"]
        )

        item["recommended"] = (
            item["chunk_size"]
            == recommended["chunk_size"]
        )

        item["slowdown_vs_fastest_percent"] = (
            round(
                (
                    item["median_seconds"]
                    / fastest["median_seconds"]
                    - 1
                ) * 100,
                2,
            )
        )

    recommendation = {
        "selection_rule": (
            "Lowest measured Python peak memory "
            "among chunk sizes within 5% of "
            "the fastest median execution time"
        ),

        "fastest_chunk_size":
            fastest["chunk_size"],

        "fastest_median_seconds":
            fastest["median_seconds"],

        "lowest_memory_chunk_size":
            lowest_memory["chunk_size"],

        "lowest_peak_memory_mib":
            lowest_memory["peak_python_memory_mib"],

        "recommended_chunk_size":
            recommended["chunk_size"],

        "recommended_median_seconds":
            recommended["median_seconds"],

        "recommended_records_per_second":
            recommended[
                "median_records_per_second"
            ],

        "recommended_peak_memory_mib":
            recommended[
                "peak_python_memory_mib"
            ],

        "recommended_slowdown_percent":
            recommended[
                "slowdown_vs_fastest_percent"
            ],
    }

    return summary, recommendation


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
        / "chunk_memory_benchmark_report.json"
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

    print("\n" + "=" * 100)

    print("CHUNK SIZE AND MEMORY SUMMARY")

    print("=" * 100)

    print(
        f"{'Chunk size':>12} "
        f"{'Chunks':>8} "
        f"{'Median (s)':>12} "
        f"{'Rows/sec':>15} "
        f"{'Peak MiB':>12} "
        f"{'Recommended':>15}"
    )

    print("-" * 100)

    for item in summary:

        recommended = (
            "YES"
            if item["recommended"]
            else "-"
        )

        print(
            f"{item['chunk_size']:>12,} "
            f"{item['chunks_per_trial']:>8,} "
            f"{item['median_seconds']:>12.4f} "
            f"{item['median_records_per_second']:>15,.2f} "
            f"{item['peak_python_memory_mib']:>12.2f} "
            f"{recommended:>15}"
        )


def run_benchmarks():

    start_time = time.perf_counter()

    timing_results = []

    memory_results = []

    print("\nCHUNK SIZE AND MEMORY BENCHMARK")

    print("=" * 100)

    print(
        f"Records per trial: "
        f"{TOTAL_RECORDS:,}"
    )

    print(f"Chunk sizes: {CHUNK_SIZES}")

    print(
        f"Timing repetitions: "
        f"{REPETITIONS}"
    )

    print("Memory repetitions: 1 per chunk size")

    print("Loading method: PostgreSQL COPY")

    print("Memory measurement: tracemalloc")

    print("Table type: Temporary")

    print("Permanent data modification: Disabled")

    print("=" * 100)

    print("\nCalculating expected totals...")

    expected = calculate_expected_totals()

    with database_transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute("SELECT version()")

            postgres_version = (
                cursor.fetchone()[0]
            )

        create_benchmark_table(conn)

        print("\nRunning warm-up...")

        load_chunks(
            conn,
            10000,
            10000,
        )

        print("\nTIMING BENCHMARKS")

        print("-" * 100)

        for repetition in range(
            1,
            REPETITIONS + 1,
        ):

            # Reproducible randomized ordering
            # reduces systematic ordering bias.

            ordered_sizes = CHUNK_SIZES.copy()

            rng = random.Random(
                RANDOM_SEED + repetition
            )

            rng.shuffle(ordered_sizes)

            for chunk_size in ordered_sizes:

                result = run_timing_trial(
                    conn,
                    chunk_size,
                    repetition,
                    expected,
                )

                timing_results.append(result)

        print("\nMEMORY BENCHMARKS")

        print("-" * 100)

        for chunk_size in CHUNK_SIZES:

            result = run_memory_trial(
                conn,
                chunk_size,
                expected,
            )

            memory_results.append(result)

        with conn.cursor() as cursor:

            cursor.execute(
                """
                DROP TABLE
                    pg_temp.insertion_benchmark
                """
            )

    summary, recommendation = (
        summarize_results(
            timing_results,
            memory_results,
        )
    )

    all_results = (
        timing_results + memory_results
    )

    total_trials = len(all_results)

    passed_trials = sum(
        result["verification"]["status"]
        == "Passed"

        for result in all_results
    )

    report = {
        "phase": 14,
        "package": "8B",

        "benchmark_name":
            "COPY Chunk Size and Memory Performance",

        "status": (
            "Passed"
            if passed_trials == total_trials
            else "Failed"
        ),

        "postgresql_version":
            postgres_version,

        "configuration": {
            "records_per_trial":
                TOTAL_RECORDS,

            "chunk_sizes": CHUNK_SIZES,

            "timing_repetitions":
                REPETITIONS,

            "memory_repetitions": 1,

            "random_seed": RANDOM_SEED,

            "loading_method": "COPY",

            "table_type": "Temporary",

            "transaction_per_trial": 1,

            "streaming_generation": True,

            "dataset_generation_timed": True,

            "copy_serialization_timed": True,

            "commit_timed": True,

            "verification_timed": False,

            "memory_measurement":
                "Python tracemalloc peak",

            "timing_memory_passes_separate":
                True,

            "warmup_records": 10000,

            "warmup_excluded": True,
        },

        "expected_dataset": {
            "records":
                expected["record_count"],

            "quantity_total":
                expected["quantity_total"],

            "amount_total":
                str(expected["amount_total"]),
        },

        "timing_trials":
            len(timing_results),

        "memory_trials":
            len(memory_results),

        "total_trials": total_trials,

        "passed_trials": passed_trials,

        "failed_trials":
            total_trials - passed_trials,

        "total_records_loaded_across_trials":
            sum(
                result["records_loaded"]
                for result in all_results
            ),

        "summary": summary,

        "recommendation": recommendation,

        "timing_results": timing_results,

        "memory_results": memory_results,

        "core_data_modified": False,

        "staging_data_modified": False,

        "audit_data_modified": False,

        "total_execution_time_seconds":
            round(
                time.perf_counter() - start_time,
                4,
            ),
    }

    report_path = write_report(report)

    print_summary(summary)

    print("\nCHUNK SIZE RECOMMENDATION")

    print("=" * 70)

    for key, value in recommendation.items():

        print(f"{key}: {value}")

    print("\nFINAL BENCHMARK VERIFICATION")

    print("=" * 70)

    print(f"Status: {report['status']}")

    print(
        f"Timing trials: "
        f"{report['timing_trials']}"
    )

    print(
        f"Memory trials: "
        f"{report['memory_trials']}"
    )

    print(f"Total trials: {total_trials}")

    print(f"Passed trials: {passed_trials}")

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