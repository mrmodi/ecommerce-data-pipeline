from copy import deepcopy
from datetime import date
from decimal import Decimal

import pytest

from src.cleaning.customer_cleaner import clean_customer
from src.cleaning.product_cleaner import clean_product
from src.cleaning.order_cleaner import clean_order
from src.cleaning.order_item_cleaner import clean_order_item
from src.cleaning.payment_cleaner import clean_payment


def assert_rejected(result, field):
    assert result["status"] == "Rejected"

    assert any(
        error["field"] == field
        for error in result["errors"]
    )


def assert_candidate(result):
    assert result["status"] == "Candidate"
    assert result["errors"] == []


# ============================================================
# CUSTOMER TESTS
# ============================================================


def test_valid_customer(customer_record):
    result = clean_customer(customer_record)

    assert_candidate(result)

    cleaned = result["cleaned_record"]

    assert cleaned["customer_id"] == 1001
    assert cleaned["first_name"] == "Rahul"
    assert cleaned["email"] == "rahul@example.com"
    assert cleaned["phone"] == "9876543210"
    assert cleaned["gender"] == "Male"
    assert cleaned["country"] == "India"
    assert cleaned["status"] == "Active"


@pytest.mark.parametrize(
    "field, value",
    [
        ("customer_id", "0"),
        ("customer_id", "-1"),
        ("customer_id", "abc"),
        ("customer_id", "9223372036854775808"),
        ("first_name", ""),
        ("first_name", None),
        ("first_name", "Unknown"),
        ("first_name", "N/A"),
        ("first_name", "A" * 51),
        ("gender", "Invalid"),
        ("country", "USA"),
        ("status", "Deleted"),
        ("registration_date", None),
        ("registration_date", "9999-01-01"),
        ("date_of_birth", "9999-01-01"),
        ("date_of_birth", "2025-01-01"),
        ("updated_at", "2023-01-01 10:00:00"),
    ],
)
def test_invalid_customer(customer_record, field, value):
    customer_record[field] = value

    result = clean_customer(customer_record)

    assert_rejected(result, field)


@pytest.mark.parametrize(
    "field, value",
    [
        ("email", "invalid-email"),
        ("phone", "12345"),
    ],
)
def test_invalid_optional_customer_contact(
    customer_record, field, value
):
    customer_record[field] = value

    result = clean_customer(customer_record)

    assert_candidate(result)
    assert result["cleaned_record"][field] is None

    assert any(
        warning["field"] == field
        for warning in result["warnings"]
    )


def test_missing_optional_customer_fields(customer_record):
    for field in (
        "email",
        "phone",
        "last_name",
        "gender",
        "date_of_birth",
        "city",
        "state",
        "country",
    ):
        customer_record[field] = None

    result = clean_customer(customer_record)

    assert_candidate(result)


def test_customer_date_conversion(customer_record):
    result = clean_customer(customer_record)

    assert result["cleaned_record"]["date_of_birth"] == date(
        1995, 5, 10
    )


# ============================================================
# PRODUCT TESTS
# ============================================================


def test_valid_product(product_record):
    result = clean_product(product_record)

    assert_candidate(result)

    cleaned = result["cleaned_record"]

    assert cleaned["product_id"] == 2001
    assert cleaned["sku"] == "SKU-2001"
    assert cleaned["product_name"] == "Laptop"
    assert cleaned["selling_price"] == Decimal("50000.00")
    assert cleaned["stock_quantity"] == 100
    assert cleaned["is_active"] is True


@pytest.mark.parametrize(
    "field, value",
    [
        ("product_id", "0"),
        ("sku", ""),
        ("sku", "A" * 51),
        ("product_name", None),
        ("category", ""),
        ("cost_price", "-1"),
        ("selling_price", "0"),
        ("selling_price", "-1"),
        ("stock_quantity", "-1"),
        ("stock_quantity", "2147483648"),
        ("reorder_level", "-1"),
        ("tax_rate", "101"),
        ("tax_rate", "-1"),
        ("rating", "5.01"),
        ("rating", "-0.01"),
        ("weight_kg", "0"),
        ("is_active", "yes"),
        ("currency", "USD"),
        ("updated_at", "2023-01-01 10:00:00"),
    ],
)
def test_invalid_product(product_record, field, value):
    product_record[field] = value

    result = clean_product(product_record)

    assert_rejected(result, field)


def test_product_below_cost_warning(product_record):
    product_record["selling_price"] = "30000"

    result = clean_product(product_record)

    assert_candidate(result)

    assert any(
        warning["field"] == "selling_price"
        for warning in result["warnings"]
    )


@pytest.mark.parametrize("value", ["0", "5"])
def test_product_rating_boundary(product_record, value):
    product_record["rating"] = value

    assert_candidate(clean_product(product_record))


def test_zero_product_stock(product_record):
    product_record["stock_quantity"] = "0"

    result = clean_product(product_record)

    assert_candidate(result)
    assert result["cleaned_record"]["stock_quantity"] == 0


def test_missing_optional_product_fields(product_record):
    for field in (
        "description",
        "subcategory",
        "brand",
        "weight_kg",
        "rating",
    ):
        product_record[field] = None

    assert_candidate(clean_product(product_record))


@pytest.mark.parametrize("payload", [None, [], "invalid", 123])
def test_invalid_product_payload(payload):
    assert_rejected(clean_product(payload), "raw_payload")


# ============================================================
# ORDER TESTS
# ============================================================


def test_valid_order(order_record):
    result = clean_order(order_record)

    assert_candidate(result)

    assert result["cleaned_record"]["order_status"] == "Delivered"

    assert result["cleaned_record"]["total_amount"] == Decimal(
        "1112.00"
    )


@pytest.mark.parametrize(
    "value",
    ["0", "9999", None, "invalid"],
)
def test_order_total_recalculation(order_record, value):
    order_record["total_amount"] = value

    result = clean_order(order_record)

    assert_candidate(result)

    assert result["cleaned_record"]["total_amount"] == Decimal(
        "1112.00"
    )

    assert any(
        change["operation"] == "RecalculateOrderTotal"
        for change in result["changes"]
    )


@pytest.mark.parametrize(
    "field, value",
    [
        ("order_id", "0"),
        ("customer_id", "-1"),
        ("order_status", "Unknown"),
        ("order_date", "invalid"),
        ("subtotal", "-1"),
        ("discount_amount", "1001"),
        ("tax_amount", "-1"),
        ("shipping_charge", "-1"),
        ("shipping_charge", "100000000"),
        ("currency", "USD"),
        ("shipping_city", ""),
        ("shipping_state", None),
        ("shipping_pincode", "12345"),
        ("shipped_at", "2024-01-01 10:00:00"),
        ("delivered_at", "2024-02-01 10:00:00"),
        ("delivered_at", None),
        ("updated_at", "2023-01-01 10:00:00"),
    ],
)
def test_invalid_order(order_record, field, value):
    order_record[field] = value

    assert_rejected(clean_order(order_record), field)


def test_delivery_without_shipping(order_record):
    order_record["shipped_at"] = None

    assert_rejected(
        clean_order(order_record),
        "delivered_at",
    )


def test_pending_order_without_shipping(order_record):
    order_record["order_status"] = "Pending"
    order_record["shipped_at"] = None
    order_record["delivered_at"] = None

    assert_candidate(clean_order(order_record))


def test_order_total_precision_overflow(order_record):
    order_record["subtotal"] = "9999999999.99"
    order_record["discount_amount"] = "0"

    assert_rejected(
        clean_order(order_record),
        "total_amount",
    )


# ============================================================
# ORDER ITEM TESTS
# ============================================================


def test_valid_order_item(order_item_record):
    result = clean_order_item(order_item_record)

    assert_candidate(result)

    cleaned = result["cleaned_record"]

    assert cleaned["quantity"] == 2
    assert cleaned["subtotal"] == Decimal("1000.00")
    assert cleaned["tax_amount"] == Decimal("162.00")
    assert cleaned["total_amount"] == Decimal("1062.00")


@pytest.mark.parametrize(
    "field, expected, operation",
    [
        ("subtotal", "1000.00", "RecalculateSubtotal"),
        ("tax_amount", "162.00", "RecalculateTax"),
        ("total_amount", "1062.00", "RecalculateItemTotal"),
    ],
)
def test_item_financial_recalculation(
    order_item_record, field, expected, operation
):
    order_item_record[field] = "9999"

    result = clean_order_item(order_item_record)

    assert_candidate(result)

    assert result["cleaned_record"][field] == Decimal(expected)

    assert any(
        change["operation"] == operation
        for change in result["changes"]
    )


@pytest.mark.parametrize(
    "field, value",
    [
        ("item_id", "0"),
        ("order_id", "-1"),
        ("product_id", None),
        ("quantity", "0"),
        ("quantity", "-1"),
        ("quantity", "1.5"),
        ("quantity", "2147483648"),
        ("unit_price", "0"),
        ("unit_price", "-1"),
        ("discount_amount", "1001"),
        ("tax_rate", "-1"),
        ("tax_rate", "101"),
        ("created_at", "invalid"),
        ("updated_at", "2023-01-01 10:00:00"),
    ],
)
def test_invalid_order_item(order_item_record, field, value):
    order_item_record[field] = value

    assert_rejected(clean_order_item(order_item_record), field)


def test_item_subtotal_precision_overflow(order_item_record):
    order_item_record["quantity"] = "2"
    order_item_record["unit_price"] = "9999999999.99"

    assert_rejected(
        clean_order_item(order_item_record),
        "subtotal",
    )


def test_item_zero_tax(order_item_record):
    order_item_record["tax_rate"] = "0"

    result = clean_order_item(order_item_record)

    assert_candidate(result)
    assert result["cleaned_record"]["tax_amount"] == Decimal("0.00")
    assert result["cleaned_record"]["total_amount"] == Decimal("900.00")


# ============================================================
# PAYMENT TESTS
# ============================================================


def test_valid_payment(payment_record):
    result = clean_payment(payment_record)

    assert_candidate(result)

    cleaned = result["cleaned_record"]

    assert cleaned["payment_id"] == 5001
    assert cleaned["transaction_id"] == "TXN-5001"
    assert cleaned["payment_method"] == "UPI"
    assert cleaned["payment_status"] == "Success"
    assert cleaned["payment_gateway"] == "Razorpay"


@pytest.mark.parametrize(
    "field, value",
    [
        ("payment_id", "0"),
        ("order_id", "-1"),
        ("transaction_id", ""),
        ("transaction_id", "A" * 101),
        ("payment_amount", "0"),
        ("payment_amount", "-1"),
        ("payment_amount", "NaN"),
        ("currency", "USD"),
        ("payment_method", "Invalid"),
        ("payment_status", "Unknown"),
        ("transaction_type", "Unknown"),
        ("payment_gateway", "Unknown"),
        ("payment_date", "invalid"),
        ("original_payment_id", "5000"),
        ("updated_at", "2023-01-01 10:00:00"),
    ],
)
def test_invalid_payment(payment_record, field, value):
    payment_record[field] = value

    assert_rejected(clean_payment(payment_record), field)


@pytest.mark.parametrize("reason", [None, "", "   "])
def test_failed_payment_without_reason(payment_record, reason):
    payment_record["payment_status"] = "Failed"
    payment_record["failure_reason"] = reason

    assert_rejected(
        clean_payment(payment_record),
        "failure_reason",
    )


def test_valid_failed_payment(payment_record):
    payment_record["payment_status"] = "Failed"
    payment_record["failure_reason"] = "Insufficient funds"

    assert_candidate(clean_payment(payment_record))


@pytest.mark.parametrize(
    "status",
    ["Success", "Pending", "Cancelled"],
)
def test_remove_inapplicable_failure_reason(payment_record, status):
    payment_record["payment_status"] = status
    payment_record["failure_reason"] = "Old reason"

    result = clean_payment(payment_record)

    assert_candidate(result)
    assert result["cleaned_record"]["failure_reason"] is None

    assert any(
        warning["field"] == "failure_reason"
        for warning in result["warnings"]
    )


def test_valid_refund(payment_record):
    payment_record["transaction_type"] = "Refund"
    payment_record["original_payment_id"] = "5000"

    result = clean_payment(payment_record)

    assert_candidate(result)
    assert result["cleaned_record"]["original_payment_id"] == 5000


def test_refund_without_original_payment(payment_record):
    payment_record["transaction_type"] = "Refund"

    assert_rejected(
        clean_payment(payment_record),
        "original_payment_id",
    )


def test_self_referencing_refund(payment_record):
    payment_record["transaction_type"] = "Refund"
    payment_record["original_payment_id"] = "5001"

    assert_rejected(
        clean_payment(payment_record),
        "original_payment_id",
    )


@pytest.mark.parametrize("payload", [None, [], "invalid", 123])
def test_invalid_payment_payload(payload):
    assert_rejected(clean_payment(payload), "raw_payload")


# ============================================================
# INPUT IMMUTABILITY
# ============================================================


@pytest.mark.parametrize(
    "fixture_name, cleaner",
    [
        ("customer_record", clean_customer),
        ("product_record", clean_product),
        ("order_record", clean_order),
        ("order_item_record", clean_order_item),
        ("payment_record", clean_payment),
    ],
)
def test_original_record_preserved(request, fixture_name, cleaner):
    record = request.getfixturevalue(fixture_name)

    original = deepcopy(record)

    cleaner(record)

    assert record == original