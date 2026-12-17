from datetime import date, datetime
from decimal import Decimal

import pytest

from src.cleaning.cleaning_utils import (
    clean_text,
    clean_integer,
    clean_decimal,
    clean_date,
    clean_timestamp,
    clean_category,
    clean_email,
    clean_phone,
    clean_pincode,
    clean_boolean,
    calculate_order_total,
    calculate_item_subtotal,
    calculate_item_tax,
    calculate_item_total,
    get_value_type,
    serialize_value,
    record_change,
    apply_cleaning,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        (" Rahul ", "Rahul"),
        ("Surat", "Surat"),
        ("", None),
        ("   ", None),
        (None, None),
        (123, None),
        ("A B", "A B"),
    ],
)
def test_clean_text(value, expected):
    assert clean_text(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("100", 100),
        (" 100 ", 100),
        ("+100", 100),
        ("-100", -100),
        ("0", 0),
        ("12.5", None),
        ("abc", None),
        ("", None),
        (None, None),
        (True, None),
        (False, None),
        ("1e3", None),
        ("001", 1),
    ],
)
def test_clean_integer(value, expected):
    assert clean_integer(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("0", None),
        ("1", 1),
        ("100", 100),
        ("101", None),
        ("-1", None),
    ],
)
def test_integer_boundaries(value, expected):
    assert clean_integer(
        value,
        minimum=1,
        maximum=100,
    ) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("100.00", Decimal("100.00")),
        ("100.125", Decimal("100.13")),
        ("100.124", Decimal("100.12")),
        ("0", Decimal("0.00")),
        ("-1.005", Decimal("-1.01")),
        ("abc", None),
        ("NaN", None),
        ("Infinity", None),
        ("-Infinity", None),
        (None, None),
        (True, None),
        ("", None),
    ],
)
def test_clean_decimal(value, expected):
    assert clean_decimal(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("-0.01", None),
        ("0", Decimal("0.00")),
        ("100", Decimal("100.00")),
        ("100.01", None),
    ],
)
def test_decimal_boundaries(value, expected):
    assert clean_decimal(
        value,
        minimum=0,
        maximum=100,
    ) == expected


def test_decimal_three_places():
    assert clean_decimal(
        "1.2345",
        decimal_places=3,
    ) == Decimal("1.235")


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2024-02-29", date(2024, 2, 29)),
        ("2023-02-29", None),
        ("2024-13-01", None),
        ("2024-01-32", None),
        ("01/01/2024", None),
        ("2024-1-1", None),
        ("", None),
        (None, None),
    ],
)
def test_clean_date(value, expected):
    assert clean_date(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (
            "2024-01-01 10:00:00",
            datetime(2024, 1, 1, 10, 0),
        ),
        (
            "2024-01-01T10:00:00",
            datetime(2024, 1, 1, 10, 0),
        ),
        (
            "2024-01-01 10:00:00.123456",
            datetime(2024, 1, 1, 10, 0, 0, 123456),
        ),
        ("2024-01-01", None),
        ("2024-01-01 25:00:00", None),
        ("2024-01-01T10:00:00Z", None),
        ("invalid", None),
        (None, None),
    ],
)
def test_clean_timestamp(value, expected):
    assert clean_timestamp(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("active", "Active"),
        (" ACTIVE ", "Active"),
        ("inactive", "Inactive"),
        ("SUSPENDED", "Suspended"),
        ("Deleted", None),
        ("", None),
        (None, None),
    ],
)
def test_clean_category(value, expected):
    assert clean_category(
        value,
        ("Active", "Inactive", "Suspended"),
    ) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (" TEST@EXAMPLE.COM ", "test@example.com"),
        ("a+b@example.com", "a+b@example.com"),
        ("invalid-email", None),
        ("test@example", None),
        ("test@@example.com", None),
        ("test user@example.com", None),
        ("", None),
        (None, None),
        ("a" * 151 + "@example.com", None),
    ],
)
def test_clean_email(value, expected):
    assert clean_email(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("9876543210", "9876543210"),
        ("+91 9876543210", "9876543210"),
        ("00919876543210", "9876543210"),
        ("98765-43210", "9876543210"),
        ("(98765) 43210", "9876543210"),
        ("1234567890", None),
        ("987654321", None),
        ("abcdefghij", None),
        (None, None),
    ],
)
def test_clean_phone(value, expected):
    assert clean_phone(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("395007", "395007"),
        (" 395007 ", "395007"),
        ("100000", "100000"),
        ("999999", "999999"),
        ("012345", None),
        ("12345", None),
        ("1234567", None),
        ("ABCDEF", None),
        (None, None),
    ],
)
def test_clean_pincode(value, expected):
    assert clean_pincode(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (True, True),
        (False, False),
        ("TRUE", True),
        (" false ", False),
        ("yes", None),
        ("1", None),
        (1, None),
        (0, None),
        (None, None),
    ],
)
def test_clean_boolean(value, expected):
    assert clean_boolean(value) is expected


@pytest.mark.parametrize(
    "subtotal, discount, tax, shipping, expected",
    [
        (1000, 100, 162, 50, Decimal("1112.00")),
        (0, 0, 0, 0, Decimal("0.00")),
        (100, 100, 0, 0, Decimal("0.00")),
        (100, 101, 0, 0, None),
        (100, -1, 0, 0, None),
        (100, 0, -1, 0, None),
        (100, 0, 0, -1, None),
        (None, 0, 0, 0, None),
    ],
)
def test_calculate_order_total(
    subtotal, discount, tax, shipping, expected
):
    assert calculate_order_total(
        subtotal,
        discount,
        tax,
        shipping,
    ) == expected


@pytest.mark.parametrize(
    "quantity, price, expected",
    [
        (2, Decimal("500"), Decimal("1000.00")),
        (1, Decimal("0.01"), Decimal("0.01")),
        (0, Decimal("500"), None),
        (-1, Decimal("500"), None),
        (2, Decimal("0"), None),
        (2, Decimal("-1"), None),
        (None, Decimal("500"), None),
    ],
)
def test_calculate_item_subtotal(quantity, price, expected):
    assert calculate_item_subtotal(
        quantity, price
    ) == expected


@pytest.mark.parametrize(
    "subtotal, discount, rate, expected",
    [
        (1000, 100, 18, Decimal("162.00")),
        (100, 0, 0, Decimal("0.00")),
        (100, 0, 100, Decimal("100.00")),
        (100, 101, 18, None),
        (100, 0, 101, None),
        (100, 0, -1, None),
        (-100, 0, 18, None),
        (None, 0, 18, None),
    ],
)
def test_calculate_item_tax(
    subtotal, discount, rate, expected
):
    assert calculate_item_tax(
        subtotal,
        discount,
        rate,
    ) == expected


@pytest.mark.parametrize(
    "subtotal, discount, tax, expected",
    [
        (1000, 100, 162, Decimal("1062.00")),
        (0, 0, 0, Decimal("0.00")),
        (100, 101, 0, None),
        (100, -1, 0, None),
        (100, 0, -1, None),
        (None, 0, 0, None),
    ],
)
def test_calculate_item_total(
    subtotal, discount, tax, expected
):
    assert calculate_item_total(
        subtotal,
        discount,
        tax,
    ) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, "Null"),
        (True, "Boolean"),
        (100, "Integer"),
        (1.5, "Decimal"),
        (Decimal("1.50"), "Decimal"),
        ("hello", "String"),
        (date(2024, 1, 1), "Date"),
        (datetime(2024, 1, 1), "Timestamp"),
        ({}, "Object"),
        ([], "Array"),
        ((), "Array"),
    ],
)
def test_get_value_type(value, expected):
    assert get_value_type(value) == expected


def test_nested_serialization():
    original = {
        "amount": Decimal("100.50"),
        "date": date(2024, 1, 1),
        "items": [
            Decimal("20.00"),
            datetime(2024, 1, 1, 10, 0),
        ],
    }

    expected = {
        "amount": "100.50",
        "date": "2024-01-01",
        "items": [
            "20.00",
            "2024-01-01 10:00:00",
        ],
    }

    assert serialize_value(original) == expected


def test_unchanged_value_not_audited():
    changes = []

    record_change(
        changes, "name", "Rahul", "Rahul", "NormalizeText"
    )

    assert changes == []


def test_data_type_change_audited():
    changes = []

    record_change(
        changes, "quantity", "10", 10, "ConvertInteger"
    )

    assert len(changes) == 1
    assert changes[0]["original_type"] == "String"
    assert changes[0]["cleaned_type"] == "Integer"
    assert changes[0]["cleaned_value"] == 10


def test_apply_cleaning():
    original = {"name": " Rahul "}
    cleaned = {}
    changes = []

    result = apply_cleaning(
        original,
        cleaned,
        changes,
        "name",
        clean_text,
        "NormalizeText",
    )

    assert result == "Rahul"
    assert cleaned["name"] == "Rahul"
    assert original["name"] == " Rahul "
    assert len(changes) == 1