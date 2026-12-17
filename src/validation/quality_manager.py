import argparse
import json
from decimal import Decimal

from psycopg2.extras import Json, RealDictCursor

from src.config.settings import REPORTS_DIR
from src.database.transaction import database_transaction

from src.validation.quality_scoring import (
    DIMENSION_WEIGHTS,
    calculate_dimension_score,
    calculate_overall_score,
    classify_quality,
)

from src.validation.quality_gate import (
    evaluate_quality_gate,
)


SOURCE_TYPES = {
    "customers": "CSV",
    "products": "API",
    "orders": "JSON",
    "order_items": "CSV",
    "payments": "JSONL",
}


# Verified results from SQL script 15.
VERIFIED_COUNTS = {
    "customers": (496419, 2482095),
    "products": (98752, 1283776),
    "orders": (1966457, 27530398),
    "order_items": (4806314, 57675768),
    "payments": (2329619, 27955428),
}


REQUIRED_FIELDS = {
    "customers": [
        "customer_id",
        "first_name",
        "registration_date",
        "status",
        "updated_at",
    ],

    "products": [
        "product_id",
        "sku",
        "product_name",
        "category",
        "cost_price",
        "selling_price",
        "currency",
        "stock_quantity",
        "reorder_level",
        "tax_rate",
        "is_active",
        "created_at",
        "updated_at",
    ],

    "orders": [
        "order_id",
        "customer_id",
        "order_date",
        "order_status",
        "subtotal",
        "discount_amount",
        "tax_amount",
        "shipping_charge",
        "total_amount",
        "currency",
        "shipping_city",
        "shipping_state",
        "shipping_pincode",
        "updated_at",
    ],

    "order_items": [
        "item_id",
        "order_id",
        "product_id",
        "quantity",
        "unit_price",
        "subtotal",
        "discount_amount",
        "tax_rate",
        "tax_amount",
        "total_amount",
        "created_at",
        "updated_at",
    ],

    "payments": [
        "payment_id",
        "order_id",
        "transaction_id",
        "payment_amount",
        "currency",
        "payment_method",
        "payment_status",
        "transaction_type",
        "payment_gateway",
        "payment_date",
        "created_at",
        "updated_at",
    ],
}


UNIQUE_FIELDS = {
    "customers": ["customer_id", "email"],
    "products": ["product_id", "sku"],
    "orders": ["order_id"],
    "order_items": ["item_id"],
    "payments": ["payment_id", "transaction_id"],
}


CONSISTENCY_RULES = {
    "customers": [],

    "products": [
        "selling_price_below_cost",
    ],

    "orders": [
        "invalid_total_formula",
    ],

    "order_items": [
        "invalid_subtotal_formula",
        "invalid_total_formula",
    ],

    "payments": [
        "non_failed_with_reason",
    ],
}


def json_serializer(value):
    if isinstance(value, Decimal):
        return float(value)

    if hasattr(value, "isoformat"):
        return value.isoformat()

    raise TypeError(
        f"Unsupported JSON type: {type(value)}"
    )


def load_profiling_findings(run_id):
    file_path = (
        REPORTS_DIR
        / "profiling"
        / f"profiling_run_{run_id}_findings.json"
    )

    with open(file_path, "r", encoding="utf-8") as file:
        findings = json.load(file)

    if findings["run_id"] != run_id:
        raise ValueError("Profiling run ID mismatch")

    return findings["datasets"]


def get_missing_counts(profile):
    missing_values = profile["missing_values"]

    if isinstance(missing_values, dict):
        return {
            field: result["total_missing"]
            for field, result in missing_values.items()
        }

    return {
        result["field_name"]: (
            result["missing_keys"]
            + result["json_nulls"]
            + result["empty_strings"]
            + result["whitespace_only"]
        )
        for result in missing_values
    }


def conservative_failure_count(counts, total):
    return min(sum(counts), total)


def calculate_raw_dimensions(source, profile):
    total = profile["total_records"]

    missing_counts = get_missing_counts(profile)

    completeness_failed = conservative_failure_count(
        [
            missing_counts[field]
            for field in REQUIRED_FIELDS[source]
        ],
        total,
    )

    duplicates = profile["normalized_duplicates"]

    uniqueness_failed = conservative_failure_count(
        [
            duplicates[field]["affected_records"]
            for field in UNIQUE_FIELDS[source]
        ],
        total,
    )

    rules = profile["detected_rules"]

    validity_rules = [
        rule
        for rule in rules
        if (
            rule.startswith("invalid_")
            and rule not in CONSISTENCY_RULES[source]
        )
        or rule == "malformed_json"
    ]

    validity_failed = conservative_failure_count(
        [
            rules[rule]["affected_records"]
            for rule in validity_rules
        ],
        total,
    )

    consistency_rules = CONSISTENCY_RULES[source]

    consistency_failed = conservative_failure_count(
        [
            rules[rule]["affected_records"]
            for rule in consistency_rules
        ],
        total,
    )

    return {
        "completeness": calculate_dimension_score(
            total,
            completeness_failed,
        ),

        "uniqueness": calculate_dimension_score(
            total,
            uniqueness_failed,
        ),

        "validity": calculate_dimension_score(
            total if validity_rules else 0,
            validity_failed,
        ),

        "consistency": calculate_dimension_score(
            total if consistency_rules else 0,
            consistency_failed,
        ),
    }


def get_database_counts(cursor, run_id):
    cursor.execute(
        """
        SELECT
            source_name,
            SUM(records_processed) AS total_records,
            SUM(rejected_records) AS cleaning_rejected
        FROM staging.cleaning_checkpoints
        WHERE run_id = %s
        GROUP BY source_name
        """,
        (run_id,),
    )

    counts = {
        row["source_name"]: {
            "total_records": int(row["total_records"]),
            "cleaning_rejected": int(
                row["cleaning_rejected"]
            ),
        }
        for row in cursor.fetchall()
    }

    cursor.execute(
        """
        SELECT
            r.source_name,
            COUNT(*) AS rejected_records,

            COUNT(*) FILTER (
                WHERE r.severity = 'Critical'
            ) AS critical_rejected_records,

            SUM(r.reason_count) AS rejection_reasons

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b
            ON b.batch_id = r.batch_id

        WHERE b.run_id = %s

        GROUP BY r.source_name
        """,
        (run_id,),
    )

    for row in cursor.fetchall():
        source = row["source_name"]

        counts[source].update({
            "rejected_records": int(
                row["rejected_records"]
            ),
            "critical_rejected_records": int(
                row["critical_rejected_records"]
            ),
            "rejection_reasons": int(
                row["rejection_reasons"]
            ),
        })

    cursor.execute(
        """
        SELECT
            source_name,
            COUNT(*) AS eligible_records

        FROM staging.eligible_records

        WHERE run_id = %s

        GROUP BY source_name
        """,
        (run_id,),
    )

    for row in cursor.fetchall():
        source = row["source_name"]

        counts[source]["eligible_records"] = int(
            row["eligible_records"]
        )

    return counts


def calculate_cleaned_dimensions(source, counts):
    accepted = counts["eligible_records"]
    rejected = counts["rejected_records"]
    total = counts["total_records"]

    verified_records, field_checks = (
        VERIFIED_COUNTS[source]
    )

    if accepted != verified_records:
        raise ValueError(
            f"{source}: verified record count changed"
        )

    if accepted + rejected != total:
        raise ValueError(
            f"{source}: record reconciliation failed"
        )

    dimensions = {
        name: calculate_dimension_score(
            accepted,
            0,
        )
        for name in DIMENSION_WEIGHTS
    }

    metadata = {
        "evaluation_population": "Eligible records only",

        "required_field_checks": field_checks,

        "required_field_failures": 0,

        "type_compatibility_failures": 0,

        "critical_quarantined_records": (
            counts["critical_rejected_records"]
        ),

        "rejection_reasons": (
            counts["rejection_reasons"]
        ),

        "acceptance_rate": round(
            accepted * 100 / total,
            5,
        ),

        "verification_scripts": [
            "09 - Uniqueness validation",
            "11 - Foreign key validation",
            "12 - Financial validation",
            "15 - Completeness and type verification",
        ],

        "limitations": [
            "Scores cover implemented validation rules",
            "Quarantined records are excluded",
            "No external accuracy ground truth",
            "Order-level reconciliation is pending",
        ],
    }

    return dimensions, metadata


def build_quality_record(
    run_id,
    source,
    stage,
    total,
    dimensions,
    critical_issues,
    metadata,
    accepted=None,
    rejected=None,
):
    overall = calculate_overall_score(dimensions)

    gate = evaluate_quality_gate(
        dimensions,
        overall,
        critical_issues,
    )

    if overall is None or critical_issues is None:
        gate_status = "Not Evaluated"

    elif gate["passed"]:
        gate_status = "Passed"

    else:
        gate_status = "Failed"

    record = {
        "run_id": run_id,
        "source_name": source,
        "source_type": SOURCE_TYPES[source],
        "score_scope": "Dataset",
        "evaluation_stage": stage,
        "validation_version": "1.0.0",
        "scoring_version": "1.0.0",
        "total_records": total,
        "records_accepted": accepted,
        "records_rejected": rejected,
        "critical_issue_count": critical_issues,
        "quality_level": classify_quality(overall),
        "quality_gate_status": gate_status,
        "quality_gate_reasons": gate["reasons"],
        "metadata": metadata,
    }

    for name, result in dimensions.items():
        for metric in [
            "evaluated",
            "passed",
            "failed",
        ]:
            record[f"{name}_{metric}"] = (
                result[metric]
            )

        record[f"{name}_weight"] = (
            DIMENSION_WEIGHTS[name]
        )

    return record


def save_quality_record(cursor, record):
    columns = list(record.keys())

    values = [
        Json(value)
        if isinstance(value, (dict, list))
        else value
        for value in record.values()
    ]

    column_names = ", ".join(columns)

    placeholders = ", ".join(
        ["%s"] * len(columns)
    )

    cursor.execute(
        f"""
        INSERT INTO audit.quality_scores (
            {column_names}
        )
        VALUES (
            {placeholders}
        )
        """,
        values,
    )


def generate_report(cursor, run_id):
    cursor.execute(
        """
        SELECT
            source_name,
            source_type,
            evaluation_stage,
            total_records,
            records_accepted,
            records_rejected,
            critical_issue_count,
            completeness_score,
            uniqueness_score,
            validity_score,
            consistency_score,
            overall_quality_score,
            quality_level,
            quality_gate_status,
            quality_gate_reasons,
            metadata,
            evaluated_at

        FROM audit.quality_scores

        WHERE run_id = %s
            AND score_scope = 'Dataset'
            AND validation_version = '1.0.0'
            AND scoring_version = '1.0.0'

        ORDER BY
            source_name,
            evaluation_stage DESC
        """,
        (run_id,),
    )

    results = [
        dict(row)
        for row in cursor.fetchall()
    ]

    cleaned = [
        row
        for row in results
        if row["evaluation_stage"] == "Cleaned"
    ]

    total = sum(
        row["total_records"]
        for row in cleaned
    )

    accepted = sum(
        row["records_accepted"]
        for row in cleaned
    )

    rejected = sum(
        row["records_rejected"]
        for row in cleaned
    )

    release_passed = (
        len(cleaned) == len(SOURCE_TYPES)
        and all(
            row["quality_gate_status"] == "Passed"
            for row in cleaned
        )
    )

    return {
        "run_id": run_id,
        "total_records": total,
        "accepted_records": accepted,
        "rejected_records": rejected,

        "acceptance_rate": round(
            accepted * 100 / total,
            5,
        ) if total else None,

        "quality_gate_status": (
            "Passed" if release_passed else "Failed"
        ),

        "quality_gate_scope": (
            "Release to core layer"
        ),

        "datasets": results,
    }


def write_report(report):
    report_dir = REPORTS_DIR / "quality"

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = (
        report_dir
        / f"quality_run_{report['run_id']}_report.json"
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
            default=json_serializer,
            allow_nan=False,
        )

    temporary_path.replace(file_path)

    return file_path


def run_quality_scoring(run_id):
    if run_id != 5:
        raise ValueError(
            "This scoring implementation uses "
            "verified evidence from run 5 only"
        )

    profiles = load_profiling_findings(run_id)

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(%s, %s)
                """,
                (15005, run_id),
            )

            database_counts = get_database_counts(
                cursor,
                run_id,
            )

            if set(database_counts) != set(SOURCE_TYPES):
                raise ValueError(
                    "Unexpected dataset population"
                )

            if sum(
                result["total_records"]
                for result in database_counts.values()
            ) != 10000000:

                raise ValueError(
                    "Unexpected total record count"
                )

            cursor.execute(
                """
                DELETE FROM audit.quality_scores

                WHERE run_id = %s
                    AND score_scope = 'Dataset'
                    AND validation_version = '1.0.0'
                    AND scoring_version = '1.0.0'
                """,
                (run_id,),
            )

            for source in SOURCE_TYPES:

                print(f"Scoring {source}...")

                profile = profiles[source]
                counts = database_counts[source]

                total = counts["total_records"]

                if profile["total_records"] != total:
                    raise ValueError(
                        f"{source}: profiling count mismatch"
                    )

                raw_dimensions = (
                    calculate_raw_dimensions(
                        source,
                        profile,
                    )
                )

                raw_metadata = {
                    "evaluation_population": (
                        "All raw records"
                    ),

                    "measurement_method": (
                        "Conservative profiling estimates"
                    ),

                    "overlapping_failure_counts": (
                        "May overestimate unique failures"
                    ),

                    "profiling_summary": (
                        profile["consolidated_profiling"]
                    ),

                    "limitations": [
                        "Not all cross-table rules evaluated",
                        "Critical issue count not established",
                        "Raw gate is diagnostic only",
                    ],
                }

                raw_record = build_quality_record(
                    run_id,
                    source,
                    "Raw",
                    total,
                    raw_dimensions,
                    None,
                    raw_metadata,
                )

                save_quality_record(
                    cursor,
                    raw_record,
                )

                cleaned_dimensions, metadata = (
                    calculate_cleaned_dimensions(
                        source,
                        counts,
                    )
                )

                cleaned_record = build_quality_record(
                    run_id,
                    source,
                    "Cleaned",
                    total,
                    cleaned_dimensions,
                    0,
                    metadata,
                    accepted=counts["eligible_records"],
                    rejected=counts["rejected_records"],
                )

                save_quality_record(
                    cursor,
                    cleaned_record,
                )

            report = generate_report(
                cursor,
                run_id,
            )

            if len(report["datasets"]) != 10:
                raise ValueError(
                    "Expected ten quality score records"
                )

    file_path = write_report(report)

    print("\nQUALITY SCORING COMPLETED")
    print("-" * 50)

    print(
        f"Total records: "
        f"{report['total_records']:,}"
    )

    print(
        f"Accepted records: "
        f"{report['accepted_records']:,}"
    )

    print(
        f"Rejected records: "
        f"{report['rejected_records']:,}"
    )

    print(
        f"Acceptance rate: "
        f"{report['acceptance_rate']}%"
    )

    print(
        f"Quality gate: "
        f"{report['quality_gate_status']}"
    )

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

    run_quality_scoring(args.run_id)