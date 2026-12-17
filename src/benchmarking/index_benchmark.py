import json
import time
import statistics
import hashlib

from datetime import timedelta

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)


REPETITIONS = 5

MIB = 1024 * 1024

EXPECTED_COUNTS = {
    "customers": 496969,
    "products": 98752,
    "orders": 1966457,
    "order_items": 4806314,
    "payments": 2329619,
}


BENCHMARK_TABLES = {
    "bench_orders": "orders",
    "bench_order_items": "order_items",
    "bench_payments": "payments",
}


def get_core_counts(conn):

    counts = {}

    with conn.cursor() as cursor:

        for table in EXPECTED_COUNTS:

            cursor.execute(
                f"SELECT COUNT(*) FROM core.{table}"
            )

            counts[table] = cursor.fetchone()[0]

    conn.commit()

    return counts


def create_benchmark_tables(conn):

    results = []

    with conn.cursor() as cursor:

        for target, source in BENCHMARK_TABLES.items():

            start = time.perf_counter()

            cursor.execute(
                f"""
                CREATE TEMP TABLE {target}
                ON COMMIT PRESERVE ROWS
                AS
                SELECT *
                FROM core.{source}
                """
            )

            cursor.execute(
                f"ANALYZE pg_temp.{target}"
            )

            cursor.execute(
                f"SELECT COUNT(*) FROM pg_temp.{target}"
            )

            count = cursor.fetchone()[0]

            if count != EXPECTED_COUNTS[source]:

                raise RuntimeError(
                    f"Record count mismatch: {target}"
                )

            cursor.execute(
                """
                SELECT pg_relation_size(
                    %s::regclass
                )
                """,
                (f"pg_temp.{target}",),
            )

            size_bytes = cursor.fetchone()[0]

            conn.commit()

            elapsed = time.perf_counter() - start

            result = {
                "table": target,
                "source_table": f"core.{source}",
                "records": count,
                "table_size_mib": round(
                    size_bytes / MIB, 4
                ),
                "creation_seconds": round(
                    elapsed, 6
                ),
            }

            results.append(result)

            print(
                f"{target:<22} | "
                f"{count:>12,} rows | "
                f"{size_bytes / MIB:>10.2f} MiB | "
                f"{elapsed:.4f}s | PASS"
            )

    return results


def get_query_parameters(conn):

    with conn.cursor() as cursor:

        # Select a customer with multiple orders.

        cursor.execute(
            """
            SELECT customer_id
            FROM pg_temp.bench_orders
            GROUP BY customer_id
            HAVING COUNT(*) >= 5
            ORDER BY customer_id
            LIMIT 1
            """
        )

        customer = cursor.fetchone()

        if customer is None:

            raise RuntimeError(
                "Suitable customer not found"
            )

        customer_id = customer[0]

        # Select a product with multiple sales.

        cursor.execute(
            """
            SELECT product_id
            FROM pg_temp.bench_order_items
            GROUP BY product_id
            HAVING COUNT(*) >= 10
            ORDER BY product_id
            LIMIT 1
            """
        )

        product = cursor.fetchone()

        if product is None:

            raise RuntimeError(
                "Suitable product not found"
            )

        product_id = product[0]

        cursor.execute(
            """
            SELECT MAX(order_date)
            FROM pg_temp.bench_orders
            """
        )

        order_end = (
            cursor.fetchone()[0]
            + timedelta(seconds=1)
        )

        order_start = (
            order_end - timedelta(days=1)
        )

        cursor.execute(
            """
            SELECT MAX(payment_date)
            FROM pg_temp.bench_payments
            WHERE payment_status = 'Failed'
            """
        )

        payment_date = cursor.fetchone()[0]

        if payment_date is None:

            raise RuntimeError(
                "No failed payments found"
            )

        payment_end = (
            payment_date + timedelta(seconds=1)
        )

        payment_start = (
            payment_end - timedelta(days=7)
        )

    conn.commit()

    return {
        "customer_id": customer_id,
        "product_id": product_id,
        "order_start": order_start,
        "order_end": order_end,
        "payment_start": payment_start,
        "payment_end": payment_end,
    }


def build_benchmark_cases(params):

    return [
        {
            "name": "Customer order lookup",
            "table": "bench_orders",

            "index_name":
                "idx_bench_customer",

            "index_type": "Single-column B-tree",

            "index_sql": """
                CREATE INDEX idx_bench_customer
                ON pg_temp.bench_orders
                (customer_id)
            """,

            "query": """
                SELECT
                    order_id,
                    customer_id,
                    order_date,
                    total_amount
                FROM pg_temp.bench_orders
                WHERE customer_id = %s
                ORDER BY order_id
            """,

            "parameters": (
                params["customer_id"],
            ),
        },

        {
            "name": "Customer order history",
            "table": "bench_orders",

            "index_name":
                "idx_bench_customer_date",

            "index_type": "Composite B-tree",

            "index_sql": """
                CREATE INDEX idx_bench_customer_date
                ON pg_temp.bench_orders
                (customer_id, order_date DESC)
            """,

            "query": """
                SELECT
                    order_id,
                    order_date,
                    order_status,
                    total_amount
                FROM pg_temp.bench_orders
                WHERE customer_id = %s
                ORDER BY order_date DESC,
                         order_id DESC
                LIMIT 20
            """,

            "parameters": (
                params["customer_id"],
            ),
        },

        {
            "name": "Order date filtering",
            "table": "bench_orders",

            "index_name":
                "idx_bench_order_date",

            "index_type": "Single-column B-tree",

            "index_sql": """
                CREATE INDEX idx_bench_order_date
                ON pg_temp.bench_orders
                (order_date)
            """,

            "query": """
                SELECT
                    COUNT(*) AS total_orders,
                    SUM(total_amount) AS revenue
                FROM pg_temp.bench_orders
                WHERE order_date >= %s
                  AND order_date < %s
            """,

            "parameters": (
                params["order_start"],
                params["order_end"],
            ),
        },

        {
            "name": "Failed payment lookup",
            "table": "bench_payments",

            "index_name":
                "idx_bench_failed_payments",

            "index_type": "Partial B-tree",

            "index_sql": """
                CREATE INDEX idx_bench_failed_payments
                ON pg_temp.bench_payments
                (payment_date)
                WHERE payment_status = 'Failed'
            """,

            "query": """
                SELECT
                    COUNT(*) AS failed_payments,
                    SUM(payment_amount) AS failed_amount
                FROM pg_temp.bench_payments
                WHERE payment_status = 'Failed'
                  AND payment_date >= %s
                  AND payment_date < %s
            """,

            "parameters": (
                params["payment_start"],
                params["payment_end"],
            ),
        },

        {
            "name": "Product sales lookup",
            "table": "bench_order_items",

            "index_name":
                "idx_bench_product",

            "index_type": "Single-column B-tree",

            "index_sql": """
                CREATE INDEX idx_bench_product
                ON pg_temp.bench_order_items
                (product_id)
            """,

            "query": """
                SELECT
                    COUNT(*) AS order_items,
                    SUM(quantity) AS units_sold,
                    SUM(total_amount) AS sales_amount
                FROM pg_temp.bench_order_items
                WHERE product_id = %s
            """,

            "parameters": (
                params["product_id"],
            ),
        },
    ]


def extract_plan_nodes(plan):

    nodes = []

    node = {
        "node_type": plan.get("Node Type"),
        "relation_name": plan.get("Relation Name"),
        "index_name": plan.get("Index Name"),
        "estimated_rows": plan.get("Plan Rows"),
        "actual_rows": plan.get("Actual Rows"),
        "actual_loops": plan.get("Actual Loops"),
        "actual_total_time_ms": plan.get(
            "Actual Total Time"
        ),
        "rows_removed_by_filter": plan.get(
            "Rows Removed by Filter", 0
        ),
    }

    nodes.append(node)

    for child in plan.get("Plans", []):

        nodes.extend(
            extract_plan_nodes(child)
        )

    return nodes


def extract_buffer_usage(plan):

    keys = [
        "Shared Hit Blocks",
        "Shared Read Blocks",
        "Shared Dirtied Blocks",
        "Shared Written Blocks",
        "Local Hit Blocks",
        "Local Read Blocks",
        "Local Dirtied Blocks",
        "Local Written Blocks",
        "Temp Read Blocks",
        "Temp Written Blocks",
    ]

    return {
        key: plan.get(key, 0)
        for key in keys
    }


def execute_explain(conn, case):

    with conn.cursor() as cursor:

        cursor.execute(
            """
            EXPLAIN (
                ANALYZE,
                BUFFERS,
                FORMAT JSON
            )
            """
            + case["query"],

            case["parameters"],
        )

        explain = cursor.fetchone()[0]

    if isinstance(explain, str):

        explain = json.loads(explain)

    result = explain[0]

    root_plan = result["Plan"]

    return {
        "planning_time_ms":
            result.get("Planning Time", 0),

        "execution_time_ms":
            result["Execution Time"],

        "plan_nodes":
            extract_plan_nodes(root_plan),

        "buffer_usage":
            extract_buffer_usage(root_plan),

        "full_plan": result,
    }


def get_query_result(conn, case):

    with conn.cursor() as cursor:

        cursor.execute(
            case["query"],
            case["parameters"],
        )

        rows = cursor.fetchall()

    serialized = json.dumps(
        rows,
        default=str,
        ensure_ascii=False,
    )

    checksum = hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()

    return {
        "result_rows": len(rows),
        "checksum": checksum,
        "result": rows,
    }


def measure_query(conn, case, stage):

    # Warm-up execution is excluded.

    execute_explain(conn, case)

    trials = []

    for repetition in range(
        1,
        REPETITIONS + 1,
    ):

        result = execute_explain(
            conn,
            case,
        )

        result["repetition"] = repetition

        trials.append(result)

        print(
            f"  {stage:<15} | "
            f"Trial {repetition} | "
            f"{result['execution_time_ms']:>12.4f} ms"
        )

    execution_times = [
        trial["execution_time_ms"]
        for trial in trials
    ]

    planning_times = [
        trial["planning_time_ms"]
        for trial in trials
    ]

    median_time = statistics.median(
        execution_times
    )

    representative = min(
        trials,
        key=lambda trial: abs(
            trial["execution_time_ms"]
            - median_time
        ),
    )

    query_result = get_query_result(
        conn,
        case,
    )

    conn.commit()

    return {
        "stage": stage,
        "repetitions": REPETITIONS,

        "median_execution_ms":
            median_time,

        "average_execution_ms":
            statistics.mean(execution_times),

        "minimum_execution_ms":
            min(execution_times),

        "maximum_execution_ms":
            max(execution_times),

        "standard_deviation_ms":
            statistics.stdev(execution_times),

        "median_planning_ms":
            statistics.median(planning_times),

        "scan_types": [
            node["node_type"]
            for node in representative["plan_nodes"]
            if "Scan" in node["node_type"]
        ],

        "used_indexes": sorted({
            node["index_name"]
            for node in representative["plan_nodes"]
            if node["index_name"] is not None
        }),

        "representative_buffer_usage":
            representative["buffer_usage"],

        "representative_plan":
            representative["full_plan"],

        "query_result": query_result,

        "trials": trials,
    }


def create_index(conn, case):

    start = time.perf_counter()

    with conn.cursor() as cursor:

        cursor.execute(
            case["index_sql"]
        )

    conn.commit()

    elapsed = time.perf_counter() - start

    with conn.cursor() as cursor:

        cursor.execute(
            """
            SELECT pg_relation_size(
                %s::regclass
            )
            """,
            (
                f"pg_temp.{case['index_name']}",
            ),
        )

        index_bytes = cursor.fetchone()[0]

        cursor.execute(
            f"ANALYZE pg_temp.{case['table']}"
        )

    conn.commit()

    return {
        "index_name": case["index_name"],
        "index_type": case["index_type"],
        "creation_seconds": round(
            elapsed, 6
        ),
        "size_bytes": index_bytes,
        "size_mib": round(
            index_bytes / MIB, 4
        ),
    }


def drop_benchmark_index(conn, case):

    with conn.cursor() as cursor:

        cursor.execute(
            f"""
            DROP INDEX IF EXISTS
            pg_temp.{case['index_name']}
            """
        )

    conn.commit()


def run_benchmark_case(conn, case):

    print("\n" + "=" * 80)

    print(case["name"])

    print("=" * 80)

    before = measure_query(
        conn,
        case,
        "Before index",
    )

    index = create_index(
        conn,
        case,
    )

    print(
        f"  Index created: "
        f"{index['creation_seconds']:.4f}s | "
        f"{index['size_mib']:.4f} MiB"
    )

    after = measure_query(
        conn,
        case,
        "After index",
    )

    results_match = (
        before["query_result"]["checksum"]
        == after["query_result"]["checksum"]
    )

    if not results_match:

        raise RuntimeError(
            f"Query results changed: {case['name']}"
        )

    before_time = before["median_execution_ms"]

    after_time = after["median_execution_ms"]

    speedup = (
        before_time / after_time
        if after_time > 0
        else None
    )

    reduction = (
        (1 - after_time / before_time) * 100
        if before_time > 0
        else None
    )

    index_used = (
        case["index_name"]
        in after["used_indexes"]
    )

    result = {
        "benchmark": case["name"],
        "table": case["table"],
        "query": case["query"].strip(),
        "parameters": case["parameters"],
        "index_sql": case["index_sql"].strip(),

        "index": index,

        "before": before,
        "after": after,

        "speedup": (
            round(speedup, 4)
            if speedup is not None
            else None
        ),

        "execution_time_reduction_percent": (
            round(reduction, 4)
            if reduction is not None
            else None
        ),

        "index_used": index_used,

        "results_match": results_match,

        "status": "Passed",
    }

    # Remove only this temporary benchmark index.
    # Each benchmark starts independently.

    drop_benchmark_index(
        conn,
        case,
    )

    print(
        f"  Before median: "
        f"{before_time:.4f} ms"
    )

    print(
        f"  After median: "
        f"{after_time:.4f} ms"
    )

    print(f"  Speedup: {result['speedup']}x")

    print(f"  Index used: {index_used}")

    print(f"  Results match: {results_match}")

    print("  Verification: PASS")

    return result


def write_report(report):

    directory = REPORTS_DIR / "benchmarks"

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        directory
        / "index_benchmark_report.json"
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
            default=str,
        )

    temporary_path.replace(report_path)

    return report_path


def write_execution_plans(results):

    directory = (
        REPORTS_DIR
        / "benchmarks"
        / "execution_plans"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    for result in results:

        name = (
            result["benchmark"]
            .lower()
            .replace(" ", "_")
        )

        for stage in ["before", "after"]:

            path = (
                directory
                / f"{name}_{stage}.json"
            )

            with open(
                path,
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    result[stage][
                        "representative_plan"
                    ],
                    file,
                    indent=4,
                    default=str,
                )

    return directory


def print_summary(results):

    print("\n" + "=" * 110)

    print("INDEX PERFORMANCE SUMMARY")

    print("=" * 110)

    print(
        f"{'Benchmark':<28}"
        f"{'Before (ms)':>14}"
        f"{'After (ms)':>14}"
        f"{'Speedup':>12}"
        f"{'Index MiB':>12}"
        f"{'Index used':>12}"
        f"{'Result':>10}"
    )

    print("-" * 110)

    for result in results:

        before = result["before"][
            "median_execution_ms"
        ]

        after = result["after"][
            "median_execution_ms"
        ]

        speedup = result["speedup"]

        speedup_text = (
            f"{speedup:.2f}x"
            if speedup is not None
            else "N/A"
        )

        index_used = (
            "YES"
            if result["index_used"]
            else "NO"
        )

        print(
            f"{result['benchmark']:<28}"
            f"{before:>14.4f}"
            f"{after:>14.4f}"
            f"{speedup_text:>12}"
            f"{result['index']['size_mib']:>12.4f}"
            f"{index_used:>12}"
            f"{'PASS':>10}"
        )


def run_benchmarks():

    start = time.perf_counter()

    results = []

    print("\nPOSTGRESQL INDEX BENCHMARK")

    print("=" * 80)

    print("Data source: Existing core tables")

    print("Benchmark tables: Temporary")

    print(f"Repetitions per stage: {REPETITIONS}")

    print("Permanent index modification: Disabled")

    print("Planner settings: Default")

    with database_transaction() as conn:

        with conn.cursor() as cursor:

            cursor.execute("SELECT version()")

            postgres_version = cursor.fetchone()[0]

            cursor.execute(
                "SHOW enable_seqscan"
            )

            enable_seqscan = cursor.fetchone()[0]

            cursor.execute(
                "SHOW enable_indexscan"
            )

            enable_indexscan = cursor.fetchone()[0]

            cursor.execute(
                "SHOW enable_bitmapscan"
            )

            enable_bitmapscan = cursor.fetchone()[0]

        before_counts = get_core_counts(conn)

        if before_counts != EXPECTED_COUNTS:

            raise RuntimeError(
                f"Unexpected core counts: "
                f"{before_counts}"
            )

        print("\nCREATING BENCHMARK TABLES")

        print("-" * 80)

        table_results = (
            create_benchmark_tables(conn)
        )

        params = get_query_parameters(conn)

        cases = build_benchmark_cases(params)

        for case in cases:

            result = run_benchmark_case(
                conn,
                case,
            )

            results.append(result)

        with conn.cursor() as cursor:

            for table in BENCHMARK_TABLES:

                cursor.execute(
                    f"DROP TABLE pg_temp.{table}"
                )

        conn.commit()

        after_counts = get_core_counts(conn)

        if before_counts != after_counts:

            raise RuntimeError(
                "Core record counts changed"
            )

    passed = sum(
        result["status"] == "Passed"
        for result in results
    )

    indexes_used = sum(
        result["index_used"]
        for result in results
    )

    report = {
        "phase": 14,
        "package": "8C",

        "benchmark_name":
            "PostgreSQL Index Performance",

        "status": (
            "Passed"
            if passed == len(results)
            else "Failed"
        ),

        "postgresql_version":
            postgres_version,

        "configuration": {
            "table_type": "Temporary",
            "source": "Existing core data",
            "repetitions_per_stage": REPETITIONS,
            "warmup_per_stage": 1,
            "warmup_excluded": True,
            "independent_index_tests": True,
            "enable_seqscan": enable_seqscan,
            "enable_indexscan": enable_indexscan,
            "enable_bitmapscan": enable_bitmapscan,
            "index_creation_timed_separately": True,
        },

        "benchmark_tables": table_results,

        "total_benchmark_records": sum(
            item["records"]
            for item in table_results
        ),

        "query_parameters": params,

        "total_benchmarks": len(results),

        "passed_benchmarks": passed,

        "failed_benchmarks":
            len(results) - passed,

        "total_measured_query_trials":
            len(results) * REPETITIONS * 2,

        "indexes_used": indexes_used,

        "all_query_results_match": all(
            result["results_match"]
            for result in results
        ),

        "core_counts_before": before_counts,

        "core_counts_after": after_counts,

        "core_counts_preserved":
            before_counts == after_counts,

        "permanent_indexes_modified": False,

        "core_data_modified": False,

        "staging_data_modified": False,

        "audit_data_modified": False,

        "results": results,

        "total_execution_time_seconds": round(
            time.perf_counter() - start,
            4,
        ),
    }

    report_path = write_report(report)

    plans_directory = write_execution_plans(
        results
    )

    print_summary(results)

    print("\nEXECUTION PLAN COMPARISON")

    print("=" * 80)

    for result in results:

        print(f"\n{result['benchmark']}")

        print(
            f"  Before: "
            f"{result['before']['scan_types']}"
        )

        print(
            f"  After: "
            f"{result['after']['scan_types']}"
        )

    print("\nFINAL BENCHMARK VERIFICATION")

    print("=" * 80)

    print(f"Status: {report['status']}")

    print(f"Total benchmarks: {len(results)}")

    print(f"Passed benchmarks: {passed}")

    print(
        f"Failed benchmarks: "
        f"{report['failed_benchmarks']}"
    )

    print(
        f"Measured query trials: "
        f"{report['total_measured_query_trials']}"
    )

    print(
        f"Total benchmark records: "
        f"{report['total_benchmark_records']:,}"
    )

    print(f"Indexes used: {indexes_used}/5")

    print(
        f"All query results match: "
        f"{report['all_query_results_match']}"
    )

    print(
        f"Core counts preserved: "
        f"{report['core_counts_preserved']}"
    )

    print(
        f"Total execution time: "
        f"{report['total_execution_time_seconds']}s"
    )

    print("Permanent indexes modified: False")

    print("Core data modified: False")

    print("Staging data modified: False")

    print("Audit data modified: False")

    print(f"Report: {report_path}")

    print(f"Execution plans: {plans_directory}")

    return report


if __name__ == "__main__":

    run_benchmarks()