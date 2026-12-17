
import json

from src.config.settings import REPORTS_DIR


DATASETS = (
    "customers",
    "products",
    "orders",
    "order_items",
    "payments"
)


def collect_findings(run_id):

    directory = REPORTS_DIR / "profiling"

    findings = {
        "run_id": run_id,
        "datasets": {}
    }

    for dataset in DATASETS:

        path = (
            directory
            / f"{dataset}_run_{run_id}_profile.json"
        )

        with path.open("r", encoding="utf-8") as file:

            report = json.load(file)

        rules = report["advanced_profiling"]["rules"]

        detected_rules = {
            name: result
            for name, result in rules.items()
            if result["affected_records"] > 0
        }

        findings["datasets"][dataset] = {
            "total_records": report["total_records"],

            "detected_rules": detected_rules,

            "missing_values": report.get(
                "missing_values", {}
            ),

            "duplicates": report.get(
                "duplicates", {}
            ),

            "normalized_duplicates": report.get(
                "normalized_duplicates", {}
            ),

            "numeric_ranges": report.get(
                "numeric_ranges", {}
            ),

            "category_distributions": report.get(
                "category_distributions", {}
            ),

            "json_structure": report.get(
                "json_structure", {}
            ),

            "consolidated_profiling": report[
                "consolidated_profiling"
            ]
        }

        print("\n" + "=" * 60)
        print(dataset.upper())
        print("=" * 60)

        for name, result in detected_rules.items():

            count = result["affected_records"]

            print(f"{name}: {count:,}")

    output_path = (
        directory
        / f"profiling_run_{run_id}_findings.json"
    )

    with output_path.open("w", encoding="utf-8") as file:

        json.dump(
            findings,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\nFindings report:", output_path)

    return output_path


if __name__ == "__main__":

    collect_findings(5)
