
import json
import hashlib
import platform
import time

from pathlib import Path
from datetime import datetime, timezone


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REPORT_DIR = PROJECT_ROOT / "reports" / "benchmarks"

JSON_OUTPUT = REPORT_DIR / "consolidated_performance_report.json"

MARKDOWN_OUTPUT = REPORT_DIR / "consolidated_performance_report.md"

REPORT_FILES = {
    "8A": "insertion_benchmark_report.json",
    "8B": "chunk_memory_benchmark_report.json",
    "8C": "index_benchmark_report.json",
    "8D": "pipeline_throughput_benchmark_report.json",
}

EXPECTED_RECORDS = 10_000_000

EXPECTED_CORE_COUNTS = {
    "customers": 496969,
    "products": 98752,
    "orders": 1966457,
    "order_items": 4806314,
    "payments": 2329619,
}

EXPECTED_CORE_TOTAL = sum(EXPECTED_CORE_COUNTS.values())


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def heading(title):

    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)


def number(value, decimals=2):

    if value is None:
        return "N/A"

    return f"{float(value):,.{decimals}f}"


def integer(value):

    if value is None:
        return "N/A"

    return f"{int(value):,}"


def percentage(value):

    if value is None:
        return "N/A"

    return f"{float(value):.4f}%"


def markdown_table(headers, rows):

    def clean(value):

        if value is None:
            return "N/A"

        return (
            str(value)
            .replace("|", "\\|")
            .replace("\n", " ")
            .replace("\r", " ")
        )

    lines = [
        "| " + " | ".join(map(clean, headers)) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]

    for row in rows:

        lines.append(
            "| " + " | ".join(map(clean, row)) + " |"
        )

    return "\n".join(lines)


def file_checksum(path):

    return hashlib.sha256(path.read_bytes()).hexdigest()


def status_passed(value):

    return str(value).strip().lower() in {
        "pass",
        "passed",
        "success",
        "successful",
        "completed",
    }


def get_metric(data, *keys):

    if not isinstance(data, dict):
        return None

    for key in keys:

        if key in data and data[key] is not None:
            return data[key]

    return None


# ============================================================
# LOAD SOURCE REPORTS
# ============================================================

def load_reports():

    reports = {}
    provenance = {}

    for package, filename in REPORT_FILES.items():

        path = REPORT_DIR / filename

        if not path.is_file():

            raise FileNotFoundError(
                f"Required benchmark report missing: {path}"
            )

        raw = path.read_bytes()

        report = json.loads(
            raw.decode("utf-8-sig")
        )

        if not isinstance(report, dict):

            raise ValueError(
                f"Invalid JSON report structure: {filename}"
            )

        reports[package] = report

        provenance[package] = {
            "filename": filename,
            "relative_path": (
                f"reports/benchmarks/{filename}"
            ),
            "file_size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }

        print(f"Loaded {package}: {filename}")

    return reports, provenance


# ============================================================
# PACKAGE 8A — DATABASE INSERTION BENCHMARK
# ============================================================

def summarize_insertion(report):

    summaries = report["summary"]

    dataset_sizes = sorted({
        row["dataset_size"]
        for row in summaries
    })

    winners = []

    for size in dataset_sizes:

        candidates = [
            row for row in summaries
            if row["dataset_size"] == size
        ]

        winner = min(
            candidates,
            key=lambda row: row["median_seconds"],
        )

        winners.append({
            "dataset_size": size,
            "fastest_method": winner["method"],
            "median_seconds": winner["median_seconds"],
            "median_records_per_second":
                winner["median_records_per_second"],
            "speedup_vs_insert":
                winner["speedup_vs_insert"],
        })

    largest_dataset = max(dataset_sizes)

    largest_winner = next(
        row for row in winners
        if row["dataset_size"] == largest_dataset
    )

    return {
        "status": report["status"],
        "configuration": report["configuration"],
        "total_trials": report["total_benchmark_trials"],
        "passed_trials": report["passed_trials"],
        "failed_trials": report["failed_trials"],
        "total_records_loaded":
            report["total_records_loaded_across_trials"],
        "dataset_sizes": dataset_sizes,
        "winners": winners,
        "largest_dataset_winner": largest_winner,
        "summary": summaries,
        "execution_seconds":
            report["total_execution_time_seconds"],
    }


# ============================================================
# PACKAGE 8B — CHUNK SIZE AND MEMORY
# ============================================================

def summarize_chunk_memory(report):

    recommendation = report["recommendation"]

    fastest_size = recommendation["fastest_chunk_size"]

    recommended_size = recommendation[
        "recommended_chunk_size"
    ]

    fastest = next(
        row for row in report["summary"]
        if row["chunk_size"] == fastest_size
    )

    recommended = next(
        row for row in report["summary"]
        if row["chunk_size"] == recommended_size
    )

    fastest_memory = fastest["peak_python_memory_mib"]

    recommended_memory = recommended[
        "peak_python_memory_mib"
    ]

    memory_reduction = None

    if fastest_memory > 0:

        memory_reduction = round(
            (
                fastest_memory - recommended_memory
            ) / fastest_memory * 100,
            4,
        )

    return {
        "status": report["status"],
        "configuration": report["configuration"],
        "timing_trials": report["timing_trials"],
        "memory_trials": report["memory_trials"],
        "total_trials": report["total_trials"],
        "passed_trials": report["passed_trials"],
        "failed_trials": report["failed_trials"],
        "total_records_loaded":
            report["total_records_loaded_across_trials"],
        "recommendation": recommendation,
        "fastest_configuration": fastest,
        "recommended_configuration": recommended,
        "memory_reduction_vs_fastest_percent":
            memory_reduction,
        "summary": report["summary"],
        "execution_seconds":
            report["total_execution_time_seconds"],
    }


# ============================================================
# PACKAGE 8C — INDEX PERFORMANCE
# ============================================================

def summarize_indexing(report):

    results = report["results"]

    strongest = max(
        results,
        key=lambda row: row["speedup"],
    )

    weakest = min(
        results,
        key=lambda row: row["speedup"],
    )

    return {
        "status": report["status"],
        "configuration": report["configuration"],
        "benchmark_tables": report["benchmark_tables"],
        "total_benchmark_records":
            report["total_benchmark_records"],
        "total_benchmarks": report["total_benchmarks"],
        "passed_benchmarks": report["passed_benchmarks"],
        "failed_benchmarks": report["failed_benchmarks"],
        "total_measured_query_trials":
            report["total_measured_query_trials"],
        "indexes_used": report["indexes_used"],
        "all_query_results_match":
            report["all_query_results_match"],
        "core_counts_preserved":
            report["core_counts_preserved"],
        "permanent_indexes_modified":
            report["permanent_indexes_modified"],
        "maximum_speedup": strongest["speedup"],
        "maximum_speedup_benchmark":
            strongest["benchmark"],
        "minimum_speedup": weakest["speedup"],
        "minimum_speedup_benchmark":
            weakest["benchmark"],
        "results": results,
        "execution_seconds":
            report["total_execution_time_seconds"],
    }


# ============================================================
# PACKAGE 8D — PIPELINE THROUGHPUT
# ============================================================

def summarize_pipeline(report):

    evaluation = report["full_volume_evaluation"]

    full_run = evaluation["full_run"]

    timing = report["batch_timing_interpretation"]

    storage = report["storage_metrics"]

    runs = []

    for run in report["pipeline_runs"]:

        runs.append({
            "run_id": run["run_id"],
            "run_label": run["run_label"],
            "load_type": run["load_type"],
            "status": run["status"],
            "records_processed": run["records_processed"],
            "records_accepted": run["records_accepted"],
            "records_rejected": run["records_rejected"],
            "duration_seconds": run["duration_seconds"],
            "elapsed_throughput": run["elapsed_throughput"],
        })

    return {
        "status": evaluation["status"],
        "measurement_mode": report["measurement_mode"],
        "full_run_id": full_run["run_id"],
        "records_extracted": full_run["records_extracted"],
        "records_staged": full_run["records_staged"],
        "records_processed": full_run["records_processed"],
        "records_accepted": full_run["records_accepted"],
        "records_rejected": full_run["records_rejected"],
        "acceptance_rate": full_run["acceptance_rate"],
        "rejection_rate": full_run["rejection_rate"],
        "successful_batches": full_run["successful_batches"],
        "failed_batches": full_run["failed_batches"],
        "total_batches": full_run["total_batches"],
        "batch_success_rate": full_run["batch_success_rate"],
        "audit_elapsed_seconds": full_run["duration_seconds"],
        "audit_elapsed_throughput":
            full_run["elapsed_throughput"],
        "active_full_pipeline_throughput":
            timing["active_full_pipeline_throughput"],
        "batch_timing_interpretation": timing,
        "batch_timing_coverage_percentage":
            evaluation["batch_timing_coverage_percentage"],
        "current_core_counts":
            report["current_core_counts"],
        "database_size_gib":
            storage["database"]["database_size_gib"],
        "storage_by_schema": storage["schemas"],
        "storage_by_table": storage["tables"],
        "pipeline_runs": runs,
        "source_metrics": report["source_metrics"],
        "passed_checks": evaluation["passed_checks"],
        "total_checks": evaluation["total_checks"],
        "verification": evaluation["verification"],
        "limitations": report["limitations"],
        "execution_seconds":
            report["benchmark_execution_seconds"],
    }


# ============================================================
# ENGINEERING DECISIONS
# ============================================================

def build_engineering_decisions(
    insertion,
    chunk,
    indexing,
):

    winner = insertion["largest_dataset_winner"]

    recommendation = chunk["recommendation"]

    return [
        {
            "decision": "Bulk loading strategy",
            "selected_method": winner["fastest_method"],
            "evidence": (
                f"Lowest measured median duration at "
                f"{winner['dataset_size']:,} records."
            ),
            "scope": "Tested insertion benchmark workload",
        },
        {
            "decision": "Recommended database batch size",
            "selected_chunk_size":
                recommendation["recommended_chunk_size"],
            "evidence": recommendation["selection_rule"],
            "scope": "Tested chunk configurations",
        },
        {
            "decision": "Memory and throughput trade-off",
            "memory_reduction_vs_fastest_percent":
                chunk["memory_reduction_vs_fastest_percent"],
            "slowdown_vs_fastest_percent":
                recommendation["recommended_slowdown_percent"],
            "scope": "Measured Python memory only",
        },
        {
            "decision": "Workload-specific indexing",
            "evidence": (
                f"{indexing['indexes_used']} tested queries "
                "used their benchmark indexes."
            ),
            "scope": (
                "Temporary benchmark tables and tested queries"
            ),
        },
        {
            "decision": "Historical throughput analysis",
            "evidence": (
                "Use recorded pipeline elapsed duration "
                "without rerunning the full pipeline."
            ),
            "scope": "Historical execution evidence",
        },
        {
            "decision": "Exclude invalid active batch timing",
            "evidence": (
                "All full-run batches share a completion "
                "timestamp. Their lifecycle durations overlap."
            ),
            "scope": (
                "Do not infer active throughput or processing "
                "bottlenecks from cumulative lifecycle durations."
            ),
        },
    ]


# ============================================================
# BENCHMARK LIMITATIONS
# ============================================================

def build_limitations():

    return [
        (
            "Insertion and chunk benchmarks represent the "
            "tested synthetic datasets and configurations."
        ),
        (
            "Benchmark timing boundaries differ between "
            "experiments. Consult the original configurations."
        ),
        (
            "Python memory measurements exclude PostgreSQL "
            "server memory and some native allocations."
        ),
        (
            "Chunk memory was measured once per configuration. "
            "The selection tolerance is an engineering criterion, "
            "not a universally optimal threshold."
        ),
        (
            "Index benchmarks used temporary copies of selected "
            "core tables rather than modifying permanent indexes."
        ),
        (
            "Caching, planner behavior, data distribution and "
            "temporary-table characteristics affect index results."
        ),
        (
            "Index maintenance overhead during production writes "
            "was not measured by the query benchmark."
        ),
        (
            "Historical full-run elapsed time may include manual "
            "development, verification and execution pauses."
        ),
        (
            "Cumulative batch lifecycle durations overlap and "
            "cannot establish active processing throughput."
        ),
        (
            "Incremental, replay, recovery and reprocessing "
            "operations represent different workloads."
        ),
        (
            "Database storage measurements include subsequent "
            "incremental and reprocessing operations."
        ),
        (
            "Preserved row counts do not independently prove "
            "that every stored field remained unchanged."
        ),
        (
            "Consolidation verifies existing reports; it does "
            "not independently rerun their original experiments."
        ),
    ]


# ============================================================
# CONSOLIDATED VERIFICATION
# ============================================================

def verify_reports(reports, summaries):

    a = reports["8A"]
    b = reports["8B"]
    c = reports["8C"]
    d = reports["8D"]

    pipeline = summaries["pipeline"]

    evaluation = d["full_volume_evaluation"]

    timing = d["batch_timing_interpretation"]

    full_run = evaluation["full_run"]

    counts = d["current_core_counts"]

    checks = {}

    # Package 8A

    checks["8A_report_passed"] = status_passed(
        a["status"]
    )

    checks["8A_all_trials_passed"] = (
        a["total_benchmark_trials"] > 0
        and a["passed_trials"] == a["total_benchmark_trials"]
        and a["failed_trials"] == 0
    )

    checks["8A_trial_count_consistent"] = (
        len(a["individual_results"])
        == a["total_benchmark_trials"]
    )

    # Package 8B

    checks["8B_report_passed"] = status_passed(
        b["status"]
    )

    checks["8B_all_trials_passed"] = (
        b["total_trials"] > 0
        and b["passed_trials"] == b["total_trials"]
        and b["failed_trials"] == 0
    )

    checks["8B_trial_count_consistent"] = (
        len(b["timing_results"]) == b["timing_trials"]
        and len(b["memory_results"]) == b["memory_trials"]
        and b["timing_trials"] + b["memory_trials"]
        == b["total_trials"]
    )

    checks["8B_recommended_chunk_exists"] = (
        b["recommendation"]["recommended_chunk_size"]
        in [
            row["chunk_size"]
            for row in b["summary"]
        ]
    )

    # Package 8C

    checks["8C_report_passed"] = status_passed(
        c["status"]
    )

    checks["8C_all_benchmarks_passed"] = (
        c["total_benchmarks"] > 0
        and c["passed_benchmarks"] == c["total_benchmarks"]
        and c["failed_benchmarks"] == 0
    )

    checks["8C_result_count_consistent"] = (
        len(c["results"]) == c["total_benchmarks"]
    )

    checks["8C_all_query_results_match"] = (
        c["all_query_results_match"] is True
        and all(
            row["results_match"] is True
            for row in c["results"]
        )
    )

    checks["8C_all_benchmark_indexes_used"] = (
        c["indexes_used"] == c["total_benchmarks"]
        and all(
            row["index_used"] is True
            for row in c["results"]
        )
    )

    checks["8C_core_counts_preserved"] = (
        c["core_counts_preserved"] is True
        and c["core_counts_before"]
        == c["core_counts_after"]
    )

    checks["8C_permanent_indexes_preserved"] = (
        c["permanent_indexes_modified"] is False
    )

    # Package 8D

    checks["8D_report_passed"] = status_passed(
        evaluation["status"]
    )

    checks["8D_all_original_checks_passed"] = (
        evaluation["total_checks"] > 0
        and evaluation["passed_checks"]
        == evaluation["total_checks"]
        and len(evaluation["verification"])
        == evaluation["total_checks"]
        and all(
            value is True
            for value in evaluation["verification"].values()
        )
    )

    checks["8D_expected_volume_processed"] = (
        full_run["records_extracted"] == EXPECTED_RECORDS
        and full_run["records_staged"] == EXPECTED_RECORDS
        and full_run["records_processed"] == EXPECTED_RECORDS
    )

    checks["8D_record_accounting_valid"] = (
        full_run["records_processed"]
        == full_run["records_accepted"]
        + full_run["records_rejected"]
    )

    checks["8D_accepted_accounting_valid"] = (
        full_run["records_accepted"]
        == full_run["records_inserted"]
        + full_run["records_updated"]
        + full_run["records_unchanged"]
    )

    checks["8D_all_full_run_batches_successful"] = (
        full_run["total_batches"] > 0
        and full_run["successful_batches"]
        == full_run["total_batches"]
        and full_run["failed_batches"] == 0
    )

    checks["8D_core_counts_match_verified_baseline"] = all(
        counts.get(table) == expected
        for table, expected in EXPECTED_CORE_COUNTS.items()
    )

    checks["8D_core_total_valid"] = (
        counts["total"] == EXPECTED_CORE_TOTAL
        and counts["total"] == sum(
            counts[table]
            for table in EXPECTED_CORE_COUNTS
        )
    )

    checks["8D_read_only_analysis"] = (
        d["database_read_only"] is True
        and d["full_pipeline_rerun"] is False
    )

    checks["8D_batch_lifecycle_timing_verified"] = (
        timing["shared_completion_timestamp_verified"]
        is True
        and timing["active_processing_timing_valid"]
        is False
        and timing["batch_throughput_valid"]
        is False
    )

    checks["8D_invalid_active_throughput_excluded"] = (
        timing["active_full_pipeline_throughput"] is None
        and timing["bottleneck_identification_valid"]
        is False
    )

    checks["8D_database_storage_available"] = (
        pipeline["database_size_gib"] > 0
        and all(
            schema in pipeline["storage_by_schema"]
            for schema in ["core", "staging", "audit"]
        )
    )

    # Cross-package checks

    checks["cross_package_no_reported_data_modifications"] = all(
        report[field] is False
        for report in [a, b, c]
        for field in [
            "core_data_modified",
            "staging_data_modified",
            "audit_data_modified",
        ]
    )

    checks["cross_package_core_counts_consistent"] = all(
        c["core_counts_after"].get(table)
        == counts.get(table)
        for table in EXPECTED_CORE_COUNTS
    )

    checks["cross_package_all_reports_available"] = (
        set(reports) == set(REPORT_FILES)
    )

    return {
        "checks": checks,
        "passed_checks": sum(checks.values()),
        "failed_checks": sum(
            not value
            for value in checks.values()
        ),
        "total_checks": len(checks),
        "status": (
            "Passed"
            if all(checks.values())
            else "Review Required"
        ),
    }


# ============================================================
# MARKDOWN REPORT GENERATION
# ============================================================

def generate_markdown(report):

    a = report["benchmarks"]["insertion"]
    b = report["benchmarks"]["chunk_memory"]
    c = report["benchmarks"]["indexing"]
    d = report["benchmarks"]["pipeline"]

    recommendation = b["recommendation"]

    verification = report["verification"]

    lines = []

    def add(text=""):

        lines.append(text)

    add("# E-commerce Data Engineering Pipeline")
    add("## Consolidated Performance Report")
    add()
    add("**Phase 14 | Package 8E | Exercise 118**")
    add()
    add(f"Generated: {report['generated_at']}")
    add()
    add(f"Verification status: **{verification['status']}**")
    add()
    add("---")

    # --------------------------------------------------------
    # EXECUTIVE SUMMARY
    # --------------------------------------------------------

    add()
    add("## 1. Executive Summary")
    add()

    add(
        "This report consolidates database loading, chunk size "
        "optimization, Python memory analysis, PostgreSQL "
        "index benchmarking, execution plans and historical "
        "pipeline throughput measurements."
    )

    add()

    add(markdown_table(
        ["Metric", "Verified result"],
        [
            ["Raw records processed",
             integer(d["records_processed"])],

            ["Accepted records",
             integer(d["records_accepted"])],

            ["Rejected records",
             integer(d["records_rejected"])],

            ["Acceptance rate",
             percentage(d["acceptance_rate"])],

            ["Successful full-run batches",
             integer(d["successful_batches"])],

            ["Current core records",
             integer(d["current_core_counts"]["total"])],

            ["Database size",
             f"{number(d['database_size_gib'], 4)} GiB"],

            ["Insertion benchmark trials",
             f"{a['passed_trials']}/{a['total_trials']}"],

            ["Chunk and memory benchmark trials",
             f"{b['passed_trials']}/{b['total_trials']}"],

            ["Index benchmark scenarios",
             f"{c['passed_benchmarks']}/{c['total_benchmarks']}"],

            ["Maximum observed index speedup",
             f"{number(c['maximum_speedup'])}x"],

            ["Consolidated verification",
             f"{verification['passed_checks']}/"
             f"{verification['total_checks']}"],
        ],
    ))

    # --------------------------------------------------------
    # ENVIRONMENT
    # --------------------------------------------------------

    add()
    add("## 2. System Environment")
    add()

    environment = report["environment"]

    add(markdown_table(
        ["Component", "Configuration"],
        [
            ["Operating system",
             environment["operating_system"]],

            ["Python version",
             environment["python_version"]],

            ["PostgreSQL version",
             environment["postgresql_version"]],

            ["Processor (project environment)",
             environment["reported_processor"]],

            ["RAM (project environment)",
             environment["reported_ram"]],

            ["Database", "ecommerce_db"],

            ["Database schemas", "core, staging, audit"],
        ],
    ))

    add()
    add(
        "Hardware details are previously reported project "
        "environment specifications, not independently "
        "measured by this consolidation script."
    )

    # --------------------------------------------------------
    # DATASET SCALE
    # --------------------------------------------------------

    add()
    add("## 3. Dataset Scale and Record Accounting")
    add()

    add(markdown_table(
        ["Source", "Processed", "Accepted", "Rejected", "Batches"],
        [
            [
                row["source_name"],
                integer(row["records_processed"]),
                integer(row["records_accepted"]),
                integer(row["records_rejected"]),
                integer(row["total_batches"]),
            ]
            for row in d["source_metrics"]
        ] + [
            [
                "Total",
                integer(d["records_processed"]),
                integer(d["records_accepted"]),
                integer(d["records_rejected"]),
                integer(d["total_batches"]),
            ]
        ],
    ))

    add()
    add(
        "All processed records are accounted for by the "
        "accepted and rejected record totals."
    )

    # --------------------------------------------------------
    # INSERTION BENCHMARK
    # --------------------------------------------------------

    add()
    add("## 4. Database Loading Performance")
    add()

    add(markdown_table(
        [
            "Dataset size",
            "Method",
            "Median seconds",
            "Rows/sec",
            "Speedup vs INSERT",
        ],
        [
            [
                integer(row["dataset_size"]),
                row["method"],
                number(row["median_seconds"], 4),
                number(row["median_records_per_second"]),
                number(row["speedup_vs_insert"], 4),
            ]
            for row in sorted(
                a["summary"],
                key=lambda row: (
                    row["dataset_size"],
                    row["median_seconds"],
                ),
            )
        ],
    ))

    add()
    add("### Fastest Method by Dataset Size")
    add()

    add(markdown_table(
        ["Dataset size", "Method", "Median seconds", "Rows/sec"],
        [
            [
                integer(row["dataset_size"]),
                row["fastest_method"],
                number(row["median_seconds"], 4),
                number(row["median_records_per_second"]),
            ]
            for row in a["winners"]
        ],
    ))

    # --------------------------------------------------------
    # CHUNK SIZE AND MEMORY
    # --------------------------------------------------------

    add()
    add("## 5. Chunk Size Optimization and Memory Analysis")
    add()

    add(markdown_table(
        [
            "Chunk size",
            "Median seconds",
            "Rows/sec",
            "Peak Python MiB",
            "Slowdown %",
            "Recommended",
        ],
        [
            [
                integer(row["chunk_size"]),
                number(row["median_seconds"], 4),
                number(row["median_records_per_second"]),
                number(row["peak_python_memory_mib"], 4),
                percentage(row["slowdown_vs_fastest_percent"]),
                "Yes" if row["recommended"] else "No",
            ]
            for row in b["summary"]
        ],
    ))

    add()
    add("### Recommended Configuration")
    add()

    add(markdown_table(
        ["Metric", "Result"],
        [
            ["Fastest chunk size",
             integer(recommendation["fastest_chunk_size"])],

            ["Recommended chunk size",
             integer(recommendation["recommended_chunk_size"])],

            ["Recommended median duration",
             number(recommendation["recommended_median_seconds"], 4)],

            ["Recommended rows/sec",
             number(recommendation["recommended_records_per_second"])],

            ["Recommended peak Python memory (MiB)",
             number(recommendation["recommended_peak_memory_mib"], 4)],

            ["Slowdown vs fastest",
             percentage(recommendation["recommended_slowdown_percent"])],

            ["Memory reduction vs fastest",
             percentage(b["memory_reduction_vs_fastest_percent"])],

            ["Selection rule",
             recommendation["selection_rule"]],
        ],
    ))

    # --------------------------------------------------------
    # INDEX PERFORMANCE
    # --------------------------------------------------------

    add()
    add("## 6. PostgreSQL Index Performance")
    add()

    index_rows = []

    for row in c["results"]:

        before = row["before"]
        after = row["after"]

        before_ms = get_metric(
            before,
            "median_execution_time_ms",
            "median_execution_ms",
            "median_time_ms",
            "median_ms",
            "median_execution_seconds_ms",
        )

        after_ms = get_metric(
            after,
            "median_execution_time_ms",
            "median_execution_ms",
            "median_time_ms",
            "median_ms",
            "median_execution_seconds_ms",
        )

        index_rows.append([
            row["benchmark"],
            number(before_ms, 4),
            number(after_ms, 4),
            f"{number(row['speedup'], 4)}x",
            percentage(
                row["execution_time_reduction_percent"]
            ),
            "Yes" if row["index_used"] else "No",
            "Yes" if row["results_match"] else "No",
        ])

    add(markdown_table(
        [
            "Benchmark",
            "Before (ms)",
            "After (ms)",
            "Speedup",
            "Time reduction",
            "Index used",
            "Results match",
        ],
        index_rows,
    ))

    add()
    add(
        f"Maximum observed speedup: "
        f"**{number(c['maximum_speedup'], 4)}x** "
        f"({c['maximum_speedup_benchmark']})."
    )

    add()
    add(
        f"Minimum observed speedup: "
        f"**{number(c['minimum_speedup'], 4)}x** "
        f"({c['minimum_speedup_benchmark']})."
    )

    add()
    add(
        "Missing optional nested timing fields are shown as "
        "N/A rather than inferred or fabricated."
    )

    # --------------------------------------------------------
    # EXECUTION PLANS
    # --------------------------------------------------------

    add()
    add("## 7. Execution Plans and Index Details")
    add()

    for row in c["results"]:

        add(f"### {row['benchmark']}")
        add()

        add("**Index definition:**")
        add()
        add("```sql")
        add(str(row["index_sql"]))
        add("```")
        add()

        for label, details in [
            ("Index metadata", row["index"]),
            ("Before indexing", row["before"]),
            ("After indexing", row["after"]),
        ]:

            add(f"**{label}:**")
            add()
            add("<details>")
            add("<summary>View recorded benchmark details</summary>")
            add()
            add("```json")
            add(json.dumps(
                details,
                indent=2,
                ensure_ascii=False,
            ))
            add("```")
            add()
            add("</details>")
            add()

    add(
        "Original execution plan files remain available in "
        "`reports/benchmarks/execution_plans/`."
    )

    # --------------------------------------------------------
    # THROUGHPUT
    # --------------------------------------------------------

    add()
    add("## 8. Historical Pipeline Throughput")
    add()

    add(markdown_table(
        [
            "Run",
            "Operation",
            "Status",
            "Processed",
            "Elapsed seconds",
            "Elapsed rows/sec",
        ],
        [
            [
                row["run_id"],
                row["run_label"],
                row["status"],
                integer(row["records_processed"]),
                number(row["duration_seconds"], 4),
                number(row["elapsed_throughput"], 4),
            ]
            for row in d["pipeline_runs"]
        ],
    ))

    add()
    add(
        "> Full-run elapsed throughput is not an independently "
        "measured uninterrupted processing rate. Active "
        "full-pipeline throughput has not been established."
    )

    add()
    add(
        "All full-run batches share a completion timestamp. "
        "Their overlapping lifecycle durations are excluded "
        "from active throughput and bottleneck conclusions."
    )

    # --------------------------------------------------------
    # FULL-VOLUME EVALUATION
    # --------------------------------------------------------

    add()
    add("## 9. Ten-Million-Record Performance Evaluation")
    add()

    add(markdown_table(
        ["Metric", "Result"],
        [
            ["Records extracted",
             integer(d["records_extracted"])],

            ["Records staged",
             integer(d["records_staged"])],

            ["Records processed",
             integer(d["records_processed"])],

            ["Records accepted",
             integer(d["records_accepted"])],

            ["Records rejected",
             integer(d["records_rejected"])],

            ["Successful batches",
             integer(d["successful_batches"])],

            ["Failed batches",
             integer(d["failed_batches"])],

            ["Batch success rate",
             percentage(d["batch_success_rate"])],

            ["Historical elapsed duration (seconds)",
             number(d["audit_elapsed_seconds"], 3)],

            ["Historical elapsed throughput",
             number(d["audit_elapsed_throughput"], 4)],

            ["Active full-pipeline throughput",
             "Not established"],
        ],
    ))

    # --------------------------------------------------------
    # STORAGE
    # --------------------------------------------------------

    add()
    add("## 10. Database Storage Analysis")
    add()

    add(markdown_table(
        [
            "Schema",
            "Tables",
            "Table MiB",
            "Index MiB",
            "Total MiB",
        ],
        [
            [
                schema,
                values["table_count"],
                number(values["table_bytes"] / 1024 ** 2),
                number(values["index_bytes"] / 1024 ** 2),
                number(values["total_bytes"] / 1024 ** 2),
            ]
            for schema, values in sorted(
                d["storage_by_schema"].items()
            )
        ],
    ))

    add()
    add(
        f"Total database size: "
        f"**{number(d['database_size_gib'], 4)} GiB**."
    )

    add()
    add("### Current Core Table Counts")
    add()

    add(markdown_table(
        ["Table", "Records"],
        [
            [table, integer(count)]
            for table, count
            in d["current_core_counts"].items()
        ],
    ))

    # --------------------------------------------------------
    # ENGINEERING DECISIONS
    # --------------------------------------------------------

    add()
    add("## 11. Engineering Decisions")
    add()

    for decision in report["engineering_decisions"]:

        add(f"### {decision['decision']}")
        add()

        for key, value in decision.items():

            if key != "decision":

                label = key.replace("_", " ").capitalize()

                add(f"- **{label}:** {value}")

        add()

    # --------------------------------------------------------
    # LIMITATIONS
    # --------------------------------------------------------

    add("## 12. Benchmark Limitations")
    add()

    for limitation in report["limitations"]:

        add(f"- {limitation}")

    # --------------------------------------------------------
    # VERIFICATION
    # --------------------------------------------------------

    add()
    add("## 13. Consolidated Verification")
    add()

    add(markdown_table(
        ["Verification", "Result"],
        [
            [
                name.replace("_", " "),
                "PASS" if passed else "REVIEW",
            ]
            for name, passed
            in verification["checks"].items()
        ],
    ))

    add()
    add(
        f"**Passed: {verification['passed_checks']}/"
        f"{verification['total_checks']}**"
    )

    # --------------------------------------------------------
    # SOURCE REPORTS
    # --------------------------------------------------------

    add()
    add("## 14. Benchmark Report Provenance")
    add()

    add(markdown_table(
        ["Package", "Source report", "SHA-256"],
        [
            [
                package,
                f"[{item['filename']}]({item['filename']})",
                f"`{item['sha256']}`",
            ]
            for package, item
            in report["source_reports"].items()
        ],
    ))

    # --------------------------------------------------------
    # CONCLUSION
    # --------------------------------------------------------

    add()
    add("## 15. Conclusion")
    add()

    add(
        "The project demonstrates full-volume record "
        "processing, database loading comparisons, "
        "memory-aware batch selection, workload-specific "
        "index optimization, historical throughput analysis "
        "and reproducible performance reporting."
    )

    add()
    add(
        "Performance conclusions are limited to the "
        "measured workloads and documented timing boundaries."
    )

    add()
    add("---")
    add()
    add(
        "*Generated automatically from the original "
        "benchmark JSON reports.*"
    )

    return "\n".join(lines) + "\n"


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    started = time.perf_counter()

    heading("CONSOLIDATED PERFORMANCE REPORT")

    print("Phase: 14")
    print("Package: 8E")
    print("Exercise: 118")
    print("Database connection: Not required")
    print("Benchmark reruns: Disabled")

    try:

        heading("LOAD ORIGINAL BENCHMARK REPORTS")

        reports, provenance = load_reports()

        heading("CONSOLIDATE BENCHMARK RESULTS")

        insertion = summarize_insertion(reports["8A"])

        chunk = summarize_chunk_memory(reports["8B"])

        indexing = summarize_indexing(reports["8C"])

        pipeline = summarize_pipeline(reports["8D"])

        summaries = {
            "insertion": insertion,
            "chunk_memory": chunk,
            "indexing": indexing,
            "pipeline": pipeline,
        }

        print(
            f"8A insertion trials: "
            f"{insertion['passed_trials']}/"
            f"{insertion['total_trials']}"
        )

        print(
            f"8B chunk and memory trials: "
            f"{chunk['passed_trials']}/"
            f"{chunk['total_trials']}"
        )

        print(
            f"8C index benchmarks: "
            f"{indexing['passed_benchmarks']}/"
            f"{indexing['total_benchmarks']}"
        )

        print(
            f"8D full-volume checks: "
            f"{pipeline['passed_checks']}/"
            f"{pipeline['total_checks']}"
        )

        heading("ENGINEERING PERFORMANCE SUMMARY")

        winner = insertion["largest_dataset_winner"]

        recommendation = chunk["recommendation"]

        print(
            "Fastest method at largest dataset: "
            f"{winner['fastest_method']}"
        )

        print(
            "Largest insertion dataset: "
            f"{winner['dataset_size']:,}"
        )

        print(
            "Recommended chunk size: "
            f"{recommendation['recommended_chunk_size']:,}"
        )

        print(
            "Recommended median throughput: "
            f"{recommendation['recommended_records_per_second']:,.2f}"
            " rows/sec"
        )

        print(
            "Recommended peak Python memory: "
            f"{recommendation['recommended_peak_memory_mib']:.4f}"
            " MiB"
        )

        print(
            "Memory reduction vs fastest: "
            f"{percentage(chunk['memory_reduction_vs_fastest_percent'])}"
        )

        print(
            "Maximum index speedup: "
            f"{indexing['maximum_speedup']:,.4f}x"
        )

        print(
            "Minimum index speedup: "
            f"{indexing['minimum_speedup']:,.4f}x"
        )

        print(
            "Full-volume records processed: "
            f"{pipeline['records_processed']:,}"
        )

        print(
            "Accepted records: "
            f"{pipeline['records_accepted']:,}"
        )

        print(
            "Rejected records: "
            f"{pipeline['records_rejected']:,}"
        )

        print(
            "Database size: "
            f"{pipeline['database_size_gib']:.4f} GiB"
        )

        print(
            "Active full-pipeline throughput: "
            "Not established"
        )

        heading("CONSOLIDATED VERIFICATION")

        verification = verify_reports(
            reports,
            summaries,
        )

        for name, passed in verification["checks"].items():

            status = "PASS" if passed else "REVIEW"

            print(f"{name:<70} | {status}")

        print("-" * 100)

        print(
            f"Passed checks: "
            f"{verification['passed_checks']}/"
            f"{verification['total_checks']}"
        )

        print(f"Status: {verification['status']}")

        consolidated = {
            "project": "E-commerce Data Engineering Pipeline",
            "phase": 14,
            "package": "8E",
            "exercise": 118,
            "report_name": "Consolidated Performance Report",
            "generated_at":
                datetime.now(timezone.utc).isoformat(),
            "status": verification["status"],
            "environment": {
                "operating_system": platform.platform(),
                "python_version": platform.python_version(),
                "postgresql_version":
                    reports["8A"]["postgresql_version"],
                "reported_processor":
                    "Intel Core i7-1185G7",
                "reported_ram": "16 GB",
                "hardware_details_source":
                    "Previously reported project environment",
            },
            "source_reports": provenance,
            "benchmarks": summaries,
            "engineering_decisions":
                build_engineering_decisions(
                    insertion,
                    chunk,
                    indexing,
                ),
            "limitations": build_limitations(),
            "verification": verification,
            "database_connection_required": False,
            "benchmark_reruns_performed": False,
            "original_reports_modified": False,
        }

        markdown = generate_markdown(consolidated)

        # Verify that the original reports have not changed.

        original_reports_preserved = all(
            file_checksum(
                REPORT_DIR / item["filename"]
            ) == item["sha256"]
            for item in provenance.values()
        )

        if not original_reports_preserved:

            raise RuntimeError(
                "A source report changed during consolidation."
            )

        consolidated["original_reports_preserved"] = True

        consolidated["consolidation_execution_seconds"] = round(
            time.perf_counter() - started,
            4,
        )

        REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        with JSON_OUTPUT.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                consolidated,
                file,
                indent=4,
                ensure_ascii=False,
            )

        MARKDOWN_OUTPUT.write_text(
            markdown,
            encoding="utf-8",
        )

        heading("REPORT GENERATION COMPLETE")

        print(f"JSON report: {JSON_OUTPUT}")

        print(f"Markdown report: {MARKDOWN_OUTPUT}")

        print(
            f"JSON size: "
            f"{JSON_OUTPUT.stat().st_size:,} bytes"
        )

        print(
            f"Markdown size: "
            f"{MARKDOWN_OUTPUT.stat().st_size:,} bytes"
        )

        print("Original benchmark reports preserved: True")
        print("Database modifications: None")
        print("Benchmark reruns: None")

        print(
            f"Execution time: "
            f"{time.perf_counter() - started:.4f}s"
        )

        return (
            0
            if verification["status"] == "Passed"
            else 1
        )

    except Exception as error:

        print(f"\nREPORT GENERATION FAILED: {error}")

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
