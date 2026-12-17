
import json
import re

from decimal import Decimal, InvalidOperation


AUDIT_COLUMNS = (
    "run_id",
    "batch_id",
    "staging_table",
    "staging_id",
    "record_key",
    "source_name",
    "source_type",
    "source_location",
    "source_record_number",
    "field_name",
    "operation_sequence",
    "source_data_type",
    "target_data_type",
    "original_value",
    "cleaned_value",
    "rule_code",
    "rule_category",
    "cleaning_status",
    "cleaning_method",
    "performed_by",
    "cleaning_reason",
    "evidence_reference"
)


RULE_CATEGORIES = {
    "NormalizeText": "Standardization",
    "ConvertInteger": "Type Conversion",
    "ConvertDecimal": "Type Conversion",
    "ConvertDate": "Type Conversion",
    "ConvertTimestamp": "Type Conversion",
    "ConvertBoolean": "Type Conversion",
    "StandardizeCategory": "Category Mapping",
    "NormalizeEmail": "Format Correction",
    "NormalizePhone": "Format Correction",
    "NormalizePincode": "Format Correction",
    "RecalculateOrderTotal": "Derived Correction",
    "RecalculateSubtotal": "Derived Correction",
    "RecalculateTax": "Derived Correction",
    "RecalculateItemTotal": "Derived Correction",
    "ClearInapplicableFailureReason": "Missing Value Treatment"
}


PRIMARY_KEYS = {
    "customers": "customer_id",
    "products": "product_id",
    "orders": "order_id",
    "order_items": "item_id",
    "payments": "payment_id"
}


SOURCE_TYPES = {
    "customers": "CSV",
    "products": "API",
    "orders": "JSON",
    "order_items": "CSV",
    "payments": "JSONL"
}


def encode_json_value(value, data_type):

    if value is None:
        return "null"

    if data_type in ("Integer", "Decimal"):

        number = Decimal(str(value))

        if not number.is_finite():
            raise ValueError("Non-finite numeric value")

        if data_type == "Integer":

            if number != number.to_integral_value():
                raise ValueError("Invalid integer value")

            return str(int(number))

        return format(number, "f")

    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False
    )


def is_routine_conversion(change):

    original = change["original_value"]
    cleaned = change["cleaned_value"]
    operation = change["operation"]

    if original is None or cleaned is None:
        return False

    if operation in (
        "ConvertInteger",
        "ConvertDecimal"
    ):

        try:

            return (
                Decimal(str(original))
                == Decimal(str(cleaned))
            )

        except (InvalidOperation, ValueError):

            return False

    if operation == "ConvertDate":

        return str(original) == str(cleaned)

    if operation == "ConvertTimestamp":

        return (
            str(original).replace("T", " ")
            == str(cleaned).replace("T", " ")
        )

    if operation == "ConvertBoolean":

        return (
            str(original).lower()
            == str(cleaned).lower()
        )

    return False


def generate_rule_code(operation):

    code = re.sub(
        r"(?<!^)(?=[A-Z])",
        "_",
        operation
    )

    return code.upper()


def get_evidence_reference(operation):

    evidence = {
        "RecalculateOrderTotal":
            "subtotal - discount_amount + tax_amount + shipping_charge",

        "RecalculateSubtotal":
            "quantity * unit_price",

        "RecalculateTax":
            "ROUND((subtotal - discount_amount) * tax_rate / 100, 2)",

        "RecalculateItemTotal":
            "subtotal - discount_amount + tax_amount"
    }

    return evidence.get(operation)


def build_audit_rows(
    run_id,
    dataset,
    metadata,
    original_record,
    cleaning_result
):

    audit_rows = []

    statistics = {
        "routine_conversions": 0,
        "substantive_changes": 0,
        "skipped_rejected_record_changes": 0
    }

    changes = cleaning_result["changes"]

    if cleaning_result["status"] == "Rejected":

        statistics[
            "skipped_rejected_record_changes"
        ] = len(changes)

        return audit_rows, statistics

    primary_key = PRIMARY_KEYS[dataset]

    record_key = original_record.get(primary_key)

    if record_key is not None:
        record_key = str(record_key)

    if dataset == "products":

        source_location = (
            metadata["source_endpoint"]
            + "?page="
            + str(metadata["page_number"])
        )

        source_record_number = metadata[
            "source_record_number"
        ]

    else:

        source_location = metadata["source_file"]

        source_record_number = metadata[
            "source_row_number"
        ]

    field_sequences = {}

    for change in changes:

        if is_routine_conversion(change):

            statistics["routine_conversions"] += 1

            continue

        field = change["field_name"]

        operation = change["operation"]

        original_type = change["original_type"]

        cleaned_type = change["cleaned_type"]

        original_value = change["original_value"]

        cleaned_value = change["cleaned_value"]

        if cleaned_type == "Timestamp":

            # Preserve timezone-naive timestamps as strings.
            # Do not invent a timezone.

            cleaned_type = "String"

        if original_type == "Timestamp":

            original_type = "String"

        original_json = encode_json_value(
            original_value,
            original_type
        )

        cleaned_json = encode_json_value(
            cleaned_value,
            cleaned_type
        )

        if (
            original_json == cleaned_json
            and original_type == cleaned_type
        ):

            statistics["routine_conversions"] += 1

            continue

        rule_category = RULE_CATEGORIES[operation]

        if cleaned_value is None:

            rule_category = "Missing Value Treatment"

        field_sequences[field] = (
            field_sequences.get(field, 0) + 1
        )

        audit_rows.append((
            run_id,
            metadata["batch_id"],
            f"staging.{dataset}",
            metadata["staging_id"],
            record_key,
            dataset,
            SOURCE_TYPES[dataset],
            source_location,
            source_record_number,
            field,
            field_sequences[field],
            original_type,
            cleaned_type,
            original_json,
            cleaned_json,
            generate_rule_code(operation),
            rule_category,
            "Success",
            "Automatic",
            "ecommerce_cleaning_pipeline",
            operation,
            get_evidence_reference(operation)
        ))

        statistics["substantive_changes"] += 1

    return audit_rows, statistics
