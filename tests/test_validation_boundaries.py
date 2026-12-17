import pytest

from src.cleaning.cleaning_engine import (
    RecordCleaner,
    invalid_payload_result,
    BIGINT_MAX,
)

from src.cleaning.cleaning_utils import clean_integer


def test_required_field_missing():
    cleaner = RecordCleaner({})

    cleaner.text("name")

    assert cleaner.result()["status"] == "Rejected"


def test_optional_field_missing():
    cleaner = RecordCleaner({})

    cleaner.text("name", required=False)

    assert cleaner.result()["status"] == "Candidate"
    assert cleaner.cleaned["name"] is None


def test_invalid_optional_field_rejected():
    cleaner = RecordCleaner({"quantity": "invalid"})

    cleaner.integer("quantity", required=False)

    assert cleaner.result()["status"] == "Rejected"


def test_invalid_optional_field_allowed_as_null():
    cleaner = RecordCleaner({"quantity": "invalid"})

    cleaner.apply(
        "quantity",
        clean_integer,
        "ConvertInteger",
        required=False,
        allow_invalid_null=True,
    )

    assert cleaner.result()["status"] == "Candidate"
    assert cleaner.cleaned["quantity"] is None
    assert len(cleaner.warnings) == 1


def test_duplicate_errors_not_added():
    cleaner = RecordCleaner({})

    cleaner.reject("name", "Missing value")
    cleaner.reject("name", "Missing value")

    assert len(cleaner.errors) == 1


def test_multiple_errors_preserved():
    cleaner = RecordCleaner({})

    cleaner.reject("name", "Missing value")
    cleaner.reject("email", "Invalid format")

    assert len(cleaner.errors) == 2


def test_warning_does_not_reject_record():
    cleaner = RecordCleaner({})

    cleaner.warn("price", "Below cost")

    assert cleaner.result()["status"] == "Candidate"
    assert len(cleaner.warnings) == 1


def test_uppercase_text_conversion():
    cleaner = RecordCleaner({"sku": " abc-100 "})

    cleaner.text("sku", uppercase=True)

    assert cleaner.cleaned["sku"] == "ABC-100"


@pytest.mark.parametrize(
    "value, expected_status",
    [
        ("1", "Candidate"),
        (str(BIGINT_MAX), "Candidate"),
        (str(BIGINT_MAX + 1), "Rejected"),
        ("0", "Rejected"),
        ("-1", "Rejected"),
    ],
)
def test_bigint_boundary(value, expected_status):
    cleaner = RecordCleaner({"id": value})

    cleaner.integer("id")

    assert cleaner.result()["status"] == expected_status


@pytest.mark.parametrize(
    "value, expected_status",
    [
        ("9999999999.99", "Candidate"),
        ("10000000000.00", "Rejected"),
        ("0.00", "Candidate"),
        ("-0.01", "Rejected"),
    ],
)
def test_money_precision_boundary(value, expected_status):
    cleaner = RecordCleaner({"amount": value})

    cleaner.decimal("amount")

    assert cleaner.result()["status"] == expected_status


def test_invalid_payload_structure():
    result = invalid_payload_result("Malformed JSON")

    assert result["status"] == "Rejected"
    assert result["cleaned_record"] == {}
    assert result["changes"] == []
    assert result["warnings"] == []

    assert result["errors"] == [
        {
            "field": "raw_payload",
            "reason": "Malformed JSON",
        }
    ]