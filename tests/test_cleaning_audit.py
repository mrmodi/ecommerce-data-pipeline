
from src.cleaning.cleaning_audit import (
    encode_json_value,
    is_routine_conversion,
    generate_rule_code,
    get_evidence_reference
)

import json
import pytest

from src.cleaning.cleaning_audit import (
    AUDIT_COLUMNS,
    build_audit_rows,
)

from src.cleaning.customer_cleaner import clean_customer


def test_decimal_json():

    assert encode_json_value(
        "1499.50", "Decimal"
    ) == "1499.50"


def test_integer_json():

    assert encode_json_value(
        "25", "Integer"
    ) == "25"


def test_null_json():

    assert encode_json_value(
        None, "Null"
    ) == "null"


def test_string_json():

    assert encode_json_value(
        "Active", "String"
    ) == '"Active"'


def test_boolean_json():

    assert encode_json_value(
        True, "Boolean"
    ) == "true"


def test_routine_conversion():

    change = {
        "original_value": "100.00",
        "cleaned_value": "100.00",
        "operation": "ConvertDecimal"
    }

    assert is_routine_conversion(change)


def test_substantive_correction():

    change = {
        "original_value": "invalid-email",
        "cleaned_value": None,
        "operation": "NormalizeEmail"
    }

    assert not is_routine_conversion(change)


def test_rule_code():

    assert generate_rule_code(
        "RecalculateOrderTotal"
    ) == "RECALCULATE_ORDER_TOTAL"


def test_derived_evidence():

    assert get_evidence_reference(
        "RecalculateOrderTotal"
    ) is not None

    import json
import pytest

from src.cleaning.cleaning_audit import (
    AUDIT_COLUMNS,
    build_audit_rows,
)

from src.cleaning.customer_cleaner import clean_customer


@pytest.mark.parametrize(
    "value, data_type",
    [
        ("NaN", "Decimal"),
        ("Infinity", "Decimal"),
        ("12.5", "Integer"),
    ],
)
def test_invalid_numeric_audit_value(value, data_type):
    with pytest.raises(ValueError):
        encode_json_value(value, data_type)


@pytest.mark.parametrize(
    "operation, original, cleaned",
    [
        ("ConvertInteger", "001", 1),
        ("ConvertDecimal", "100.0", "100.00"),
        ("ConvertDate", "2024-01-01", "2024-01-01"),
        (
            "ConvertTimestamp",
            "2024-01-01T10:00:00",
            "2024-01-01 10:00:00",
        ),
        ("ConvertBoolean", "TRUE", True),
    ],
)
def test_additional_routine_conversions(
    operation, original, cleaned
):
    change = {
        "operation": operation,
        "original_value": original,
        "cleaned_value": cleaned,
    }

    assert is_routine_conversion(change)


def test_substantive_audit_rows(customer_record):
    result = clean_customer(customer_record)

    metadata = {
        "batch_id": 1,
        "staging_id": 1,
        "source_file": "customers.csv",
        "source_row_number": 1,
    }

    rows, statistics = build_audit_rows(
        5,
        "customers",
        metadata,
        customer_record,
        result,
    )

    assert len(rows) > 0
    assert statistics["substantive_changes"] == len(rows)
    assert statistics["routine_conversions"] > 0

    audit_records = [
        dict(zip(AUDIT_COLUMNS, row))
        for row in rows
    ]

    name_change = next(
        record
        for record in audit_records
        if record["field_name"] == "first_name"
    )

    assert name_change["run_id"] == 5
    assert name_change["batch_id"] == 1
    assert name_change["record_key"] == "1001"
    assert name_change["staging_table"] == "staging.customers"

    assert json.loads(
        name_change["original_value"]
    ) == " Rahul "

    assert json.loads(
        name_change["cleaned_value"]
    ) == "Rahul"

    assert name_change["rule_code"] == "NORMALIZE_TEXT"
    assert name_change["operation_sequence"] == 1


def test_rejected_record_audit_changes_skipped(customer_record):
    customer_record["customer_id"] = "0"

    result = clean_customer(customer_record)

    rows, statistics = build_audit_rows(
        5,
        "customers",
        {},
        customer_record,
        result,
    )

    assert result["status"] == "Rejected"
    assert rows == []

    assert statistics[
        "skipped_rejected_record_changes"
    ] == len(result["changes"])

    assert statistics["substantive_changes"] == 0


def test_unknown_evidence_reference():
    assert get_evidence_reference("NormalizeText") is None
