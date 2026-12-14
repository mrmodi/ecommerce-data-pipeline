
import csv
import json
import time
from pathlib import Path

import ijson


ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"

DATASETS = {
    "customers.csv": (500_000, {"customer_id"}),
    "products.json": (100_000, {"product_id"}),
    "orders.json": (2_000_000, {"order_id", "customer_id"}),
    "order_items.csv": (
        5_000_000,
        {"item_id", "order_id", "product_id"}
    ),
    "payments.jsonl": (
        2_400_000,
        {"payment_id", "order_id", "original_payment_id"}
    ),
}


def verify_dataset(filename, expected_count, required_fields):
    path = RAW_DIR / filename

    if not path.is_file():
        raise FileNotFoundError(filename)

    count = 0
    observed_fields = set()

    if path.suffix == ".csv":
        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as source:

            reader = csv.DictReader(source)
            observed_fields.update(reader.fieldnames or [])

            for row in reader:
                count += 1

    elif path.suffix == ".json":
        with path.open("rb") as source:

            for record in ijson.items(source, "item"):
                count += 1

                if isinstance(record, dict):
                    observed_fields.update(record.keys())

    elif path.suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as source:

            for line in source:
                count += 1

                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    # Preserve source positions for later profiling.
                    continue

                if isinstance(record, dict):
                    observed_fields.update(record.keys())

    count_valid = count == expected_count
    fields_available = required_fields.issubset(
        observed_fields
    )

    return count, count_valid, fields_available


def main():
    start = time.perf_counter()
    total = 0
    all_passed = True

    print("RAW DATASET READINESS VERIFICATION")
    print("=" * 60)

    for filename, config in DATASETS.items():
        expected_count, required_fields = config

        try:
            count, count_valid, fields_available = (
                verify_dataset(
                    filename,
                    expected_count,
                    required_fields
                )
            )

            total += count
            passed = count_valid and fields_available
            all_passed = all_passed and passed

            print(f"\nDataset: {filename}")
            print(f"Expected positions: {expected_count:,}")
            print(f"Actual positions:   {count:,}")
            print(
                "Record count:",
                "PASSED" if count_valid else "FAILED"
            )
            print(
                "Relationship fields:",
                "AVAILABLE" if fields_available else "FAILED"
            )
            print(
                "Readiness:",
                "PASSED" if passed else "FAILED"
            )

        except Exception:
            all_passed = False
            print(f"\nDataset: {filename}")
            print("Readiness: FAILED")

    elapsed = time.perf_counter() - start
    all_passed = all_passed and total == 10_000_000

    print("\n" + "=" * 60)
    print(f"Total positions: {total:,}")
    print(f"Execution time: {elapsed:.2f} seconds")
    print(f"Throughput: {total / elapsed:,.2f} records/s")

    if all_passed:
        print("FINAL RESULT: ALL READINESS CHECKS PASSED")
    else:
        print("FINAL RESULT: READINESS CHECK FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
