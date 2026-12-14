
import hashlib
import json
import time

from pathlib import Path

import requests


BASE_URL = "http://127.0.0.1:8000"

EXPECTED_RECORDS = 100_000
PAGE_SIZE = 1000
EXPECTED_PAGES = 100
TIMEOUT = 30

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PRODUCTS_FILE = (
    PROJECT_ROOT / "data" / "raw" / "products.json"
)

results = []


def check(name, condition):

    results.append(bool(condition))

    status = "PASSED" if condition else "FAILED"

    print(f"{name}: {status}")


def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with file_path.open("rb") as source:

        for chunk in iter(
            lambda: source.read(1024 * 1024),
            b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest()


def canonical_json(value):

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    )


def main():

    start = time.perf_counter()

    print("COMPLETE PRODUCT API VERIFICATION")
    print("=" * 60)

    # Preserve original source file fingerprint

    original_hash = calculate_file_hash(
        PRODUCTS_FILE
    )

    with PRODUCTS_FILE.open(
        "r", encoding="utf-8"
    ) as source:

        raw_products = json.load(source)

    print("\nSOURCE AND API READINESS")
    print("-" * 60)

    with requests.Session() as session:

        # 1. API version

        response = session.get(
            f"{BASE_URL}/",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        check(
            "API version",
            response.json().get("version") == "1.1.0"
        )

        # 2. API health

        response = session.get(
            f"{BASE_URL}/health",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        health = response.json()

        check(
            "API health",
            health.get("status") == "healthy"
            and health.get("dataset_loaded") is True
        )

        # 3. Raw source count

        check(
            "Raw source record count",
            isinstance(raw_products, list)
            and len(raw_products) == EXPECTED_RECORDS
        )

        # 4. API source count

        check(
            "API total record count",
            health.get("total_records")
            == EXPECTED_RECORDS
        )

        # 5. Total pages

        expected_pages = (
            len(raw_products) + PAGE_SIZE - 1
        ) // PAGE_SIZE

        check(
            "Total expected pages",
            expected_pages == EXPECTED_PAGES
        )

        print("\nCOMPLETE DATA EXTRACTION")
        print("-" * 60)

        extracted_count = 0
        successful_pages = 0

        metadata_valid = True
        page_counts_valid = True
        source_preserved = True
        source_order_preserved = True
        pagination_termination_valid = True

        expected_fields = {
            "page",
            "limit",
            "total_records",
            "total_pages",
            "returned_records",
            "has_next",
            "has_previous",
            "data"
        }

        extraction_start = time.perf_counter()

        page = 1

        while page <= EXPECTED_PAGES:

            response = session.get(
                f"{BASE_URL}/products",
                params={
                    "page": page,
                    "limit": PAGE_SIZE
                },
                timeout=TIMEOUT
            )

            response.raise_for_status()

            successful_pages += 1

            payload = response.json()

            records = payload.get("data")

            if not isinstance(records, list):

                raise ValueError(
                    "Invalid API data structure."
                )

            offset = (page - 1) * PAGE_SIZE

            expected_records = raw_products[
                offset:offset + PAGE_SIZE
            ]

            # Verify pagination metadata

            metadata_valid = (
                metadata_valid
                and set(payload.keys())
                == expected_fields
                and payload.get("page") == page
                and payload.get("limit") == PAGE_SIZE
                and payload.get("total_records")
                == EXPECTED_RECORDS
                and payload.get("total_pages")
                == EXPECTED_PAGES
                and payload.get("returned_records")
                == len(records)
                and payload.get("has_previous")
                is (page > 1)
            )

            # Verify page record count

            page_counts_valid = (
                page_counts_valid
                and len(records) == PAGE_SIZE
                and len(records)
                == len(expected_records)
            )

            # Compare records without exposing values

            actual_serialized = [
                canonical_json(record)
                for record in records
            ]

            expected_serialized = [
                canonical_json(record)
                for record in expected_records
            ]

            # Verify content including duplicates

            source_preserved = (
                source_preserved
                and sorted(actual_serialized)
                == sorted(expected_serialized)
            )

            # Verify exact source ordering

            source_order_preserved = (
                source_order_preserved
                and actual_serialized
                == expected_serialized
            )

            extracted_count += len(records)

            # Verify pagination termination

            expected_has_next = (
                page < EXPECTED_PAGES
            )

            actual_has_next = payload.get("has_next")

            pagination_termination_valid = (
                pagination_termination_valid
                and actual_has_next
                is expected_has_next
            )

            if page % 10 == 0 or page == 1:

                print(
                    f"Pages processed: "
                    f"{page}/{EXPECTED_PAGES} | "
                    f"Records extracted: "
                    f"{extracted_count:,}"
                )

            if actual_has_next is not True:
                break

            page += 1

        extraction_elapsed = (
            time.perf_counter() - extraction_start
        )

        print("\nEXTRACTION VERIFICATION")
        print("-" * 60)

        # 6. Successful page requests

        check(
            "Successful page requests",
            successful_pages == EXPECTED_PAGES
        )

        # 7. Metadata verification

        check(
            "Pagination metadata",
            metadata_valid
        )

        # 8. Page record counts

        check(
            "Page record counts",
            page_counts_valid
        )

        # 9. Source data preservation

        check(
            "Source data preservation",
            source_preserved
            and successful_pages == EXPECTED_PAGES
        )

        # 10. Original source ordering

        check(
            "Original source ordering",
            source_order_preserved
            and successful_pages == EXPECTED_PAGES
        )

        # 11. Total extracted count

        check(
            "Total extracted records",
            extracted_count == EXPECTED_RECORDS
        )

        # 12. Pagination termination

        check(
            "Pagination termination",
            pagination_termination_valid
            and successful_pages == EXPECTED_PAGES
        )

        # 13. Beyond-last-page request

        response = session.get(
            f"{BASE_URL}/products",
            params={
                "page": EXPECTED_PAGES + 1,
                "limit": PAGE_SIZE
            },
            timeout=TIMEOUT
        )

        check(
            "Beyond-last-page handling",
            response.status_code == 404
        )

    # 14. Verify source file integrity

    final_hash = calculate_file_hash(
        PRODUCTS_FILE
    )

    check(
        "Source file integrity",
        original_hash == final_hash
    )

    elapsed = time.perf_counter() - start

    throughput = (
        extracted_count / extraction_elapsed
        if extraction_elapsed > 0
        else 0
    )

    passed = sum(results)
    total = len(results)

    print("\nPERFORMANCE SUMMARY")
    print("-" * 60)

    print(
        f"Total source records: "
        f"{len(raw_products):,}"
    )

    print(
        f"Total extracted records: "
        f"{extracted_count:,}"
    )

    print(
        f"Successful pages: "
        f"{successful_pages}/{EXPECTED_PAGES}"
    )

    print(
        f"Extraction and comparison time: "
        f"{extraction_elapsed:.2f} seconds"
    )

    print(
        f"Extraction and verification throughput: "
        f"{throughput:,.2f} records/second"
    )

    print(
        f"Total verification time: "
        f"{elapsed:.2f} seconds"
    )

    print("\n" + "=" * 60)

    print(f"Checks passed: {passed}/{total}")

    if all(results) and total == 14:

        print(
            "FINAL RESULT: "
            "ALL COMPLETE API VERIFICATION CHECKS PASSED"
        )

    else:

        print(
            "FINAL RESULT: "
            "COMPLETE API VERIFICATION FAILED"
        )

        raise SystemExit(1)


if __name__ == "__main__":

    try:

        main()

    except requests.exceptions.RequestException:

        print("API request failed.")
        raise SystemExit(1)

    except (OSError, ValueError, TypeError):

        print("Source or response verification failed.")
        raise SystemExit(1)
