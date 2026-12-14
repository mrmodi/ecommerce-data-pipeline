
import time
import requests


BASE_URL = "http://127.0.0.1:8000"
EXPECTED_RECORDS = 100_000
TIMEOUT = 30

results = []


def check(name, condition):

    results.append(bool(condition))

    status = "PASSED" if condition else "FAILED"

    print(f"{name}: {status}")


def verify_page(
    session,
    name,
    params,
    expected_status,
    expected_count=None
):

    response = session.get(
        f"{BASE_URL}/products",
        params=params,
        timeout=TIMEOUT
    )

    if response.status_code != expected_status:

        check(name, False)

        print(
            f"  Expected HTTP {expected_status}, "
            f"received HTTP {response.status_code}"
        )

        return

    if expected_status != 200:

        check(
            name,
            "detail" in response.json()
        )

        return

    payload = response.json()

    page = params.get("page", 1)
    limit = params.get("limit", 1000)

    total_pages = (
        EXPECTED_RECORDS + limit - 1
    ) // limit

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

    valid = (
        set(payload.keys()) == expected_fields
        and payload.get("page") == page
        and payload.get("limit") == limit
        and payload.get("total_records")
        == EXPECTED_RECORDS
        and payload.get("total_pages")
        == total_pages
        and payload.get("returned_records")
        == expected_count
        and isinstance(payload.get("data"), list)
        and len(payload["data"]) == expected_count
        and payload.get("has_next")
        is (page < total_pages)
        and payload.get("has_previous")
        is (page > 1)
    )

    check(name, valid)


def main():

    start = time.perf_counter()

    print("PRODUCT API PAGINATION VERIFICATION")
    print("=" * 60)

    with requests.Session() as session:

        # Verify API version

        response = session.get(
            f"{BASE_URL}/",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        check(
            "API version 1.1.0",
            response.json().get("version") == "1.1.0"
        )

        # Verify Swagger/OpenAPI configuration

        response = session.get(
            f"{BASE_URL}/openapi.json",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        parameters = response.json()[
            "paths"
        ]["/products"]["get"]["parameters"]

        parameter_names = {
            parameter["name"]
            for parameter in parameters
        }

        check(
            "OpenAPI parameter configuration",
            parameter_names == {
                "page",
                "limit",
                "simulate",
                "delay_seconds"
            }
        )

        print("\nPOSITIVE PAGINATION TESTS")
        print("-" * 60)

        positive_tests = [
            ("Default request", {}, 1000),
            ("First page",
             {"page": 1, "limit": 1000}, 1000),
            ("Second page",
             {"page": 2, "limit": 1000}, 1000),
            ("Second-last page",
             {"page": 99, "limit": 1000}, 1000),
            ("Last page",
             {"page": 100, "limit": 1000}, 1000),
            ("Partial last page",
             {"page": 143, "limit": 700}, 600),
            ("Minimum limit",
             {"page": 1, "limit": 1}, 1)
        ]

        for name, params, count in positive_tests:

            verify_page(
                session,
                name,
                params,
                200,
                count
            )

        print("\nNEGATIVE AND BOUNDARY TESTS")
        print("-" * 60)

        negative_tests = [
            ("Beyond last page",
             {"page": 101, "limit": 1000}, 404),
            ("Beyond partial page",
             {"page": 144, "limit": 700}, 404),
            ("Zero page",
             {"page": 0, "limit": 1000}, 422),
            ("Negative page",
             {"page": -1, "limit": 1000}, 422),
            ("Zero limit",
             {"page": 1, "limit": 0}, 422),
            ("Negative limit",
             {"page": 1, "limit": -5}, 422),
            ("Excessive limit",
             {"page": 1, "limit": 1001}, 422),
            ("Invalid page type",
             {"page": "abc", "limit": 1000}, 422),
            ("Invalid limit type",
             {"page": 1, "limit": "abc"}, 422)
        ]

        for name, params, status in negative_tests:

            verify_page(
                session,
                name,
                params,
                status
            )

    elapsed = time.perf_counter() - start

    passed = sum(results)
    total = len(results)

    print("\n" + "=" * 60)
    print(f"Checks passed: {passed}/{total}")
    print(f"Execution time: {elapsed:.2f} seconds")

    if all(results) and total == 18:

        print(
            "FINAL RESULT: "
            "ALL PAGINATION CHECKS PASSED"
        )

    else:

        print(
            "FINAL RESULT: "
            "PAGINATION VERIFICATION FAILED"
        )

        raise SystemExit(1)


if __name__ == "__main__":

    try:
        main()

    except requests.exceptions.RequestException as error:

        print(f"API request failed: {error}")
        raise SystemExit(1)
