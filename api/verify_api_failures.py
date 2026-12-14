
import time

import requests


BASE_URL = "http://127.0.0.1:8000"
PRODUCTS_URL = f"{BASE_URL}/products"
TIMEOUT = 30

results = []


def check(name, condition):

    results.append(bool(condition))

    status = "PASSED" if condition else "FAILED"

    print(f"{name}: {status}")


def main():

    start = time.perf_counter()

    print("PRODUCT API FAILURE VERIFICATION")
    print("=" * 60)

    with requests.Session() as session:

        print("\nNORMAL REQUEST TEST")
        print("-" * 60)

        response = session.get(
            PRODUCTS_URL,
            params={"limit": 1},
            timeout=TIMEOUT
        )

        check(
            "Normal API request",
            response.status_code == 200
        )

        print("\nHTTP FAILURE SIMULATION TESTS")
        print("-" * 60)

        # HTTP 429 - Rate limit

        response = session.get(
            PRODUCTS_URL,
            params={"simulate": "rate_limit"},
            timeout=TIMEOUT
        )

        check(
            "Rate limit simulation (429)",
            response.status_code == 429
        )

        check(
            "Rate limit Retry-After header",
            response.headers.get("Retry-After") == "2"
        )

        # HTTP 500 - Internal server error

        response = session.get(
            PRODUCTS_URL,
            params={"simulate": "server_error"},
            timeout=TIMEOUT
        )

        check(
            "Internal server error simulation (500)",
            response.status_code == 500
        )

        # HTTP 503 - Service unavailable

        response = session.get(
            PRODUCTS_URL,
            params={"simulate": "unavailable"},
            timeout=TIMEOUT
        )

        check(
            "Service unavailable simulation (503)",
            response.status_code == 503
        )

        check(
            "Service unavailable Retry-After header",
            response.headers.get("Retry-After") == "5"
        )

        print("\nINVALID PARAMETER TESTS")
        print("-" * 60)

        invalid_tests = [
            (
                "Invalid simulation parameter",
                {"simulate": "invalid"}
            ),
            (
                "Negative response delay",
                {"delay_seconds": -1}
            ),
            (
                "Excessive response delay",
                {"delay_seconds": 31}
            )
        ]

        for name, params in invalid_tests:

            response = session.get(
                PRODUCTS_URL,
                params=params,
                timeout=TIMEOUT
            )

            check(
                name,
                response.status_code == 422
            )

        print("\nTIMEOUT SIMULATION TESTS")
        print("-" * 60)

        # Successful delayed response

        delay_start = time.perf_counter()

        response = session.get(
            PRODUCTS_URL,
            params={
                "limit": 1,
                "delay_seconds": 2
            },
            timeout=5
        )

        delay_elapsed = (
            time.perf_counter() - delay_start
        )

        check(
            "Delayed successful response",
            response.status_code == 200
            and delay_elapsed >= 2
        )

        print(
            f"  Response time: "
            f"{delay_elapsed:.2f} seconds"
        )

        # Client-side timeout

        timeout_occurred = False

        timeout_start = time.perf_counter()

        try:

            session.get(
                PRODUCTS_URL,
                params={
                    "limit": 1,
                    "delay_seconds": 5
                },
                timeout=1
            )

        except requests.exceptions.Timeout:

            timeout_occurred = True

        timeout_elapsed = (
            time.perf_counter() - timeout_start
        )

        check(
            "Client-side timeout",
            timeout_occurred
        )

        print(
            f"  Client waiting time: "
            f"{timeout_elapsed:.2f} seconds"
        )

        print("\nRECOVERY AND HEALTH TESTS")
        print("-" * 60)

        # Normal request after simulated failures

        response = session.get(
            PRODUCTS_URL,
            params={"limit": 1},
            timeout=TIMEOUT
        )

        check(
            "Normal request after failures",
            response.status_code == 200
            and response.json().get(
                "returned_records"
            ) == 1
        )

        # Server health after failures

        response = session.get(
            f"{BASE_URL}/health",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        health = response.json()

        check(
            "Server health after failures",
            health.get("status") == "healthy"
            and health.get("dataset_loaded") is True
            and health.get("total_records") == 100_000
        )

    elapsed = time.perf_counter() - start

    passed = sum(results)
    total = len(results)

    print("\n" + "=" * 60)
    print(f"Checks passed: {passed}/{total}")
    print(f"Execution time: {elapsed:.2f} seconds")

    if all(results) and total == 13:

        print(
            "FINAL RESULT: "
            "ALL FAILURE SIMULATION CHECKS PASSED"
        )

    else:

        print(
            "FINAL RESULT: "
            "FAILURE SIMULATION VERIFICATION FAILED"
        )

        raise SystemExit(1)


if __name__ == "__main__":

    try:

        main()

    except requests.exceptions.RequestException as error:

        print(f"Unexpected API request failure: {error}")

        raise SystemExit(1)
