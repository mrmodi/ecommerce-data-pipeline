
from src.cleaning.cleaning_audit import (
    encode_json_value,
    is_routine_conversion,
    generate_rule_code,
    get_evidence_reference
)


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
