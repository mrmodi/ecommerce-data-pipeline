import csv
import time
import ijson

from pathlib import Path
from datetime import datetime
from decimal import Decimal
from collections import Counter


# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "raw"

CUSTOMERS_FILE = DATA_DIR / "customers.csv"
ORDERS_FILE = DATA_DIR / "orders.json"

EXPECTED_ORDERS = 2_000_000
EXPECTED_CUSTOMERS = 500_000

PROGRESS_INTERVAL = 100_000

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

START_DATE = datetime(2020, 1, 1)
REFERENCE_DATE = datetime(2026, 12, 1, 23, 59, 59)

EXPECTED_FIELDS = {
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
    "shipped_at",
    "delivered_at",
    "updated_at"
}

EXPECTED_STATUS_COUNTS = {
    "Delivered": 1_500_000,
    "Cancelled": 160_000,
    "Returned": 100_000,
    "Shipped": 80_000,
    "Processing": 60_000,
    "Confirmed": 60_000,
    "Pending": 40_000
}

FINANCIAL_FIELDS = [
    "subtotal",
    "discount_amount",
    "tax_amount",
    "shipping_charge",
    "total_amount"
]

VALID_SHIPPING_CHARGES = {
    Decimal("0"),
    Decimal("49"),
    Decimal("99"),
    Decimal("149"),
    Decimal("199"),
    Decimal("299")
}

EXPECTED_FINANCIAL_TOTALS = {
    "subtotal": Decimal("169174603637.32"),
    "discount_amount": Decimal("11496165585.18"),
    "tax_amount": Decimal("33526759303.41"),
    "shipping_charge": Decimal("100901901.00"),
    "total_amount": Decimal("191306099256.55")
}

CENT = Decimal("0.01")


# ============================================================
# 2. LOAD CUSTOMER REFERENCE DATA
# ============================================================

def load_customer_reference():

    customers = {}

    with CUSTOMERS_FILE.open(
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            customer_id = int(row["customer_id"])

            if customer_id in customers:
                raise ValueError(
                    f"Duplicate customer ID: {customer_id}"
                )

            customers[customer_id] = datetime.strptime(
                row["registration_date"],
                "%Y-%m-%d"
            )

    if len(customers) != EXPECTED_CUSTOMERS:
        raise ValueError("Customer reference count mismatch")

    return customers


# ============================================================
# 3. VALIDATION HELPERS
# ============================================================

def require(condition, message):

    if not condition:
        raise ValueError(message)


def parse_timestamp(value):

    if value is None:
        return None

    return datetime.strptime(
        value,
        TIMESTAMP_FORMAT
    )


# ============================================================
# 4. STRUCTURE AND RELATIONSHIP VALIDATION
# ============================================================

def validate_structure(order, customers):

    require(
        isinstance(order, dict),
        "Record must be a JSON object"
    )

    require(
        set(order.keys()) == EXPECTED_FIELDS,
        "Unexpected or missing columns"
    )

    require(
        type(order["order_id"]) is int,
        "Invalid order ID data type"
    )

    require(
        1 <= order["order_id"] <= EXPECTED_ORDERS,
        "Order ID outside expected range"
    )

    require(
        type(order["customer_id"]) is int,
        "Invalid customer ID data type"
    )

    require(
        order["customer_id"] in customers,
        "Customer reference does not exist"
    )

    require(
        order["order_status"] in EXPECTED_STATUS_COUNTS,
        "Invalid order status"
    )

    require(
        order["currency"] == "INR",
        "Invalid currency"
    )


# ============================================================
# 5. FINANCIAL VALIDATION
# ============================================================

def validate_financials(order):

    amounts = {}

    for field in FINANCIAL_FIELDS:

        value = order[field]

        require(
            type(value) in (int, Decimal),
            f"Invalid numeric type: {field}"
        )

        amount = Decimal(value)

        require(
            amount.is_finite(),
            f"Non-finite amount: {field}"
        )

        require(
            amount >= 0,
            f"Negative amount: {field}"
        )

        require(
            amount == amount.quantize(CENT),
            f"Invalid decimal precision: {field}"
        )

        require(
            amount < (
                Decimal("100000000")
                if field == "shipping_charge"
                else Decimal("10000000000")
            ),
            f"Database numeric precision exceeded: {field}"
        )

        amounts[field] = amount

    require(
        amounts["discount_amount"] <= amounts["subtotal"],
        "Discount exceeds subtotal"
    )

    require(
        amounts["shipping_charge"] in VALID_SHIPPING_CHARGES,
        "Unexpected shipping charge"
    )

    expected_total = (
        amounts["subtotal"]
        - amounts["discount_amount"]
        + amounts["tax_amount"]
        + amounts["shipping_charge"]
    )

    require(
        amounts["total_amount"] == expected_total,
        "Order total calculation mismatch"
    )

    return amounts


# ============================================================
# 6. TIMESTAMP AND LIFECYCLE VALIDATION
# ============================================================

def validate_lifecycle(order, customers):

    order_date = parse_timestamp(order["order_date"])

    shipped_at = parse_timestamp(order["shipped_at"])

    delivered_at = parse_timestamp(order["delivered_at"])

    updated_at = parse_timestamp(order["updated_at"])

    status = order["order_status"]

    require(
        order_date is not None,
        "Missing order date"
    )

    require(
        updated_at is not None,
        "Missing updated timestamp"
    )

    require(
        START_DATE <= order_date <= REFERENCE_DATE,
        "Order date outside expected range"
    )

    require(
        customers[order["customer_id"]] <= order_date,
        "Order placed before customer registration"
    )

    require(
        order_date <= updated_at <= REFERENCE_DATE,
        "Invalid updated timestamp"
    )

    if shipped_at is not None:

        require(
            order_date <= shipped_at <= updated_at,
            "Invalid shipping timestamp"
        )

    if delivered_at is not None:

        require(
            shipped_at is not None,
            "Delivery without shipping"
        )

        require(
            shipped_at <= delivered_at <= updated_at,
            "Invalid delivery timestamp"
        )

    if status in {
        "Pending",
        "Confirmed",
        "Processing",
        "Cancelled"
    }:

        require(
            shipped_at is None and delivered_at is None,
            "Unexpected shipping or delivery timestamp"
        )

    elif status == "Shipped":

        require(
            shipped_at is not None and delivered_at is None,
            "Invalid shipped order lifecycle"
        )

        require(
            updated_at == shipped_at,
            "Shipped order update mismatch"
        )

    elif status in {"Delivered", "Returned"}:

        require(
            shipped_at is not None
            and delivered_at is not None,
            "Missing shipping or delivery timestamp"
        )

        if status == "Delivered":

            require(
                updated_at == delivered_at,
                "Delivered order update mismatch"
            )

        else:

            require(
                updated_at > delivered_at,
                "Return occurred before delivery"
            )

    if status == "Pending":

        require(
            updated_at == order_date,
            "Pending order update mismatch"
        )

    return order_date


# ============================================================
# 7. SHIPPING VALIDATION
# ============================================================

def validate_shipping(order):

    for field in ["shipping_city", "shipping_state"]:

        value = order[field]

        require(
            isinstance(value, str)
            and bool(value.strip()),
            f"Missing or invalid {field}"
        )

        require(
            len(value) <= 100,
            f"Maximum length exceeded: {field}"
        )

    pincode = order["shipping_pincode"]

    require(
        isinstance(pincode, str),
        "Pincode must be a string"
    )

    require(
        len(pincode) == 6
        and pincode.isascii()
        and pincode.isdigit()
        and pincode[0] != "0",
        "Invalid pincode format"
    )


# ============================================================
# 8. STREAMING DATASET VERIFICATION
# ============================================================

def verify_orders(customers):

    start_time = time.perf_counter()

    # One byte per possible order ID.
    # More memory-efficient than storing all orders.

    seen_ids = bytearray(EXPECTED_ORDERS + 1)

    status_counts = Counter()
    year_counts = Counter()
    error_counts = Counter()

    error_samples = []

    financial_totals = {
        field: Decimal("0.00")
        for field in FINANCIAL_FIELDS
    }

    total_records = 0
    valid_records = 0
    invalid_records = 0
    unique_ids = 0
    duplicate_ids = 0

    null_shipped = 0
    null_delivered = 0

    earliest_date = None
    latest_date = None

    minimum_value = None
    maximum_value = None

    with ORDERS_FILE.open("rb") as file:

        # Verify top-level JSON array.

        first_byte = file.read(1)

        while first_byte and first_byte in b" \t\r\n":
            first_byte = file.read(1)

        require(
            first_byte == b"[",
            "Expected a top-level JSON array"
        )

        file.seek(0)

        for order in ijson.items(file, "item"):

            total_records += 1

            try:

                validate_structure(order, customers)

                order_id = order["order_id"]

                if seen_ids[order_id]:

                    duplicate_ids += 1

                    raise ValueError("Duplicate order ID")

                seen_ids[order_id] = 1
                unique_ids += 1

                amounts = validate_financials(order)

                order_date = validate_lifecycle(
                    order,
                    customers
                )

                validate_shipping(order)

                valid_records += 1

                status_counts[order["order_status"]] += 1

                year_counts[order_date.year] += 1

                for field, amount in amounts.items():

                    financial_totals[field] += amount

                if order["shipped_at"] is None:
                    null_shipped += 1

                if order["delivered_at"] is None:
                    null_delivered += 1

                if (
                    earliest_date is None
                    or order_date < earliest_date
                ):
                    earliest_date = order_date

                if (
                    latest_date is None
                    or order_date > latest_date
                ):
                    latest_date = order_date

                value = amounts["total_amount"]

                if (
                    minimum_value is None
                    or value < minimum_value
                ):
                    minimum_value = value

                if (
                    maximum_value is None
                    or value > maximum_value
                ):
                    maximum_value = value

            except (
                ValueError,
                TypeError,
                KeyError,
                ArithmeticError
            ) as error:

                invalid_records += 1

                error_counts[str(error)] += 1

                if len(error_samples) < 10:

                    error_samples.append({
                        "row": total_records,
                        "order_id": (
                            order.get("order_id")
                            if isinstance(order, dict)
                            else None
                        ),
                        "error": str(error)
                    })

            if total_records % PROGRESS_INTERVAL == 0:

                elapsed = time.perf_counter() - start_time

                throughput = total_records / elapsed

                print(
                    f"{total_records:,}/{EXPECTED_ORDERS:,}"
                    f" | Valid: {valid_records:,}"
                    f" | Invalid: {invalid_records:,}"
                    f" | {throughput:,.0f} records/s"
                )

    elapsed = time.perf_counter() - start_time

    return {
        "total_records": total_records,
        "valid_records": valid_records,
        "invalid_records": invalid_records,
        "unique_ids": unique_ids,
        "duplicate_ids": duplicate_ids,
        "status_counts": status_counts,
        "year_counts": year_counts,
        "financial_totals": financial_totals,
        "null_shipped": null_shipped,
        "null_delivered": null_delivered,
        "earliest_date": earliest_date,
        "latest_date": latest_date,
        "minimum_value": minimum_value,
        "maximum_value": maximum_value,
        "error_counts": error_counts,
        "error_samples": error_samples,
        "elapsed": elapsed
    }


# ============================================================
# 9. FINAL VERIFICATION REPORT
# ============================================================

def print_verification_report(stats):

    totals = stats["financial_totals"]

    calculated_total = (
        totals["subtotal"]
        - totals["discount_amount"]
        + totals["tax_amount"]
        + totals["shipping_charge"]
    )

    checks = {
        "Total record count":
            stats["total_records"] == EXPECTED_ORDERS,

        "Valid record count":
            stats["valid_records"] == EXPECTED_ORDERS,

        "Invalid records":
            stats["invalid_records"] == 0,

        "Unique order IDs":
            stats["unique_ids"] == EXPECTED_ORDERS,

        "Duplicate order IDs":
            stats["duplicate_ids"] == 0,

        "Order status distribution":
            stats["status_counts"]
            == Counter(EXPECTED_STATUS_COUNTS),

        "NULL shipped_at":
            stats["null_shipped"] == 320_000,

        "NULL delivered_at":
            stats["null_delivered"] == 400_000,

        "Aggregate financial reconciliation":
            calculated_total == totals["total_amount"]
    }

    for field, expected in EXPECTED_FINANCIAL_TOTALS.items():

        checks[f"Source-to-report reconciliation: {field}"] = (
            totals[field] == expected
        )

    print("\n" + "=" * 65)
    print("INDEPENDENT ORDER DATASET VERIFICATION")
    print("=" * 65)

    print("\nRecord statistics:")

    for key in [
        "total_records",
        "valid_records",
        "invalid_records",
        "unique_ids",
        "duplicate_ids",
        "null_shipped",
        "null_delivered"
    ]:

        print(f"  {key}: {stats[key]:,}")

    print("\nOrder status distribution:")

    for status, count in stats["status_counts"].most_common():

        print(f"  {status}: {count:,}")

    print("\nOrder year distribution:")

    for year, count in sorted(stats["year_counts"].items()):

        print(f"  {year}: {count:,}")

    print("\nFinancial reconciliation:")

    for field, amount in totals.items():

        print(f"  {field}: INR {amount:,.2f}")

    print(
        f"  Reconciliation difference: "
        f"INR {calculated_total - totals['total_amount']:,.2f}"
    )

    print("\nDataset ranges:")

    print(f"  Earliest order: {stats['earliest_date']}")
    print(f"  Latest order: {stats['latest_date']}")
    print(f"  Minimum order value: {stats['minimum_value']}")
    print(f"  Maximum order value: {stats['maximum_value']}")

    if stats["valid_records"]:

        average = (
            totals["total_amount"]
            / stats["valid_records"]
        )

        print(f"  Average order value: INR {average:,.2f}")

    print("\nValidation results:")

    for name, passed in checks.items():

        result = "PASSED" if passed else "FAILED"

        print(f"  {name}: {result}")

    passed_count = sum(checks.values())

    failed_count = len(checks) - passed_count

    print("\nError summary:")

    if stats["error_counts"]:

        for error, count in stats["error_counts"].most_common():

            print(f"  {error}: {count:,}")

        print("\nError samples:")

        for sample in stats["error_samples"]:

            print(sample)

    else:

        print("  No errors detected")

    file_size = ORDERS_FILE.stat().st_size / (1024 ** 2)

    throughput = (
        stats["total_records"] / stats["elapsed"]
        if stats["elapsed"] > 0
        else 0
    )

    print("\nPerformance:")

    print(f"  File size: {file_size:,.2f} MiB")
    print(f"  Verification time: {stats['elapsed']:.2f}s")
    print(f"  Throughput: {throughput:,.2f} records/s")

    print("\nFinal score:")

    print(f"  Passed: {passed_count}/{len(checks)}")
    print(f"  Failed: {failed_count}")

    if failed_count == 0:

        print("\nFINAL RESULT: ALL VERIFICATION CHECKS PASSED")

    else:

        print("\nFINAL RESULT: DATASET VERIFICATION FAILED")

    print("=" * 65)

    return failed_count == 0


# ============================================================
# 10. MAIN EXECUTION
# ============================================================

def main():

    start_time = time.perf_counter()

    print("=" * 65)
    print("E-COMMERCE ORDERS - INDEPENDENT VERIFICATION")
    print("=" * 65)

    require(
        CUSTOMERS_FILE.is_file(),
        "customers.csv not found"
    )

    require(
        ORDERS_FILE.is_file(),
        "orders.json not found"
    )

    print("\nLoading customer reference data...")

    customers = load_customer_reference()

    print(f"Customers loaded: {len(customers):,}")

    print("\nStreaming and validating orders...")

    stats = verify_orders(customers)

    passed = print_verification_report(stats)

    print(
        f"\nTotal execution time: "
        f"{time.perf_counter() - start_time:.2f}s"
    )

    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":

    main()