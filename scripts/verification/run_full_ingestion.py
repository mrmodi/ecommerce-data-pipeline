
"""Execute and measure full staging ingestion."""

import json
import time

from src.ingestion.ingestion_manager import run_ingestion


def main():

    start_time = time.perf_counter()

    result = run_ingestion()

    elapsed_time = time.perf_counter() - start_time

    throughput = result["total_staged"] / elapsed_time

    print("\n" + "=" * 65)
    print("FULL STAGING INGESTION SUMMARY")
    print("=" * 65)

    print(json.dumps(result, indent=4))

    print(f"\nExecution time: {elapsed_time:.2f} seconds")
    print(f"Execution time: {elapsed_time / 60:.2f} minutes")
    print(f"Throughput: {throughput:,.2f} records/second")

    print("=" * 65)


if __name__ == "__main__":
    main()
