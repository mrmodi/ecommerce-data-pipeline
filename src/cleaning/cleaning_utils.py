
import re

from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def clean_text(value):

    if value is None:
        return None

    if not isinstance(value, str):
        return None

    value = value.strip()

    return value if value else None


def clean_integer(value, minimum=None, maximum=None):

    if value is None or isinstance(value, bool):
        return None

    value = str(value).strip()

    if not re.fullmatch(r"[+-]?[0-9]+", value):
        return None

    try:
        result = int(value)
    except ValueError:
        return None

    if minimum is not None and result < minimum:
        return None

    if maximum is not None and result > maximum:
        return None

    return result


def clean_decimal(
    value,
    decimal_places=2,
    minimum=None,
    maximum=None
):

    if value is None or isinstance(value, bool):
        return None

    try:

        result = Decimal(str(value).strip())

        if not result.is_finite():
            return None

        if minimum is not None:
            if result < Decimal(str(minimum)):
                return None

        if maximum is not None:
            if result > Decimal(str(maximum)):
                return None

        precision = Decimal("1").scaleb(
            -decimal_places
        )

        return result.quantize(
            precision,
            rounding=ROUND_HALF_UP
        )

    except (InvalidOperation, ValueError, OverflowError):

        return None


def clean_date(value):

    value = clean_text(value)

    if value is None:
        return None

    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
        value
    ):
        return None

    try:
        return date.fromisoformat(value)

    except ValueError:
        return None


def clean_timestamp(value):

    value = clean_text(value)

    if value is None:
        return None

    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[ T]"
        r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(\.[0-9]{1,6})?",
        value
    ):
        return None

    try:
        return datetime.fromisoformat(value)

    except ValueError:
        return None


def clean_category(value, allowed_values):

    value = clean_text(value)

    if value is None:
        return None

    mapping = {
        item.casefold(): item
        for item in allowed_values
    }

    return mapping.get(value.casefold())


def clean_email(value):

    value = clean_text(value)

    if value is None:
        return None

    value = value.lower()

    if len(value) > 150:
        return None

    pattern = (
        r"[^@\s]+@[^@\s.]+"
        r"(?:\.[^@\s.]+)+"
    )

    if not re.fullmatch(pattern, value):
        return None

    return value


def clean_phone(value):

    value = clean_text(value)

    if value is None:
        return None

    value = re.sub(r"[\s()-]", "", value)

    if value.startswith("+91") and len(value) == 13:

        value = value[3:]

    elif value.startswith("0091") and len(value) == 14:

        value = value[4:]

    if not re.fullmatch(r"[6-9][0-9]{9}", value):
        return None

    return value


def clean_pincode(value):

    value = clean_text(value)

    if value is None:
        return None

    if not re.fullmatch(r"[1-9][0-9]{5}", value):
        return None

    return value


def clean_boolean(value):

    if isinstance(value, bool):
        return value

    if isinstance(value, str):

        value = value.strip().lower()

        if value == "true":
            return True

        if value == "false":
            return False

    return None


def calculate_order_total(
    subtotal,
    discount,
    tax,
    shipping
):

    values = (
        subtotal,
        discount,
        tax,
        shipping
    )

    if any(value is None for value in values):
        return None

    if any(value < 0 for value in values):
        return None

    if discount > subtotal:
        return None

    return clean_decimal(
        subtotal - discount + tax + shipping
    )


def calculate_item_subtotal(quantity, unit_price):

    if quantity is None or unit_price is None:
        return None

    if quantity <= 0 or unit_price <= 0:
        return None

    return clean_decimal(quantity * unit_price)


def calculate_item_tax(
    subtotal,
    discount,
    tax_rate
):

    values = (subtotal, discount, tax_rate)

    if any(value is None for value in values):
        return None

    if subtotal < 0 or discount < 0:
        return None

    if discount > subtotal:
        return None

    if not 0 <= tax_rate <= 100:
        return None

    return clean_decimal(
        (subtotal - discount)
        * tax_rate
        / Decimal("100")
    )


def calculate_item_total(subtotal, discount, tax):

    values = (subtotal, discount, tax)

    if any(value is None for value in values):
        return None

    if any(value < 0 for value in values):
        return None

    if discount > subtotal:
        return None

    return clean_decimal(
        subtotal - discount + tax
    )


def get_value_type(value):

    if value is None:
        return "Null"

    if isinstance(value, bool):
        return "Boolean"

    if isinstance(value, int):
        return "Integer"

    if isinstance(value, (Decimal, float)):
        return "Decimal"

    if isinstance(value, datetime):
        return "Timestamp"

    if isinstance(value, date):
        return "Date"

    if isinstance(value, str):
        return "String"

    if isinstance(value, dict):
        return "Object"

    if isinstance(value, (list, tuple)):
        return "Array"

    return type(value).__name__


def serialize_value(value):

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, datetime):
        return value.isoformat(sep=" ")

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, dict):

        return {
            key: serialize_value(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):

        return [
            serialize_value(item)
            for item in value
        ]

    return value


def record_change(
    changes,
    field,
    original,
    cleaned,
    operation
):

    original_type = get_value_type(original)

    cleaned_type = get_value_type(cleaned)

    if (
        original == cleaned
        and original_type == cleaned_type
    ):
        return

    changes.append({
        "field_name": field,
        "original_value": serialize_value(original),
        "cleaned_value": serialize_value(cleaned),
        "original_type": original_type,
        "cleaned_type": cleaned_type,
        "operation": operation
    })


def apply_cleaning(
    record,
    cleaned_record,
    changes,
    field,
    cleaner,
    operation,
    **kwargs
):

    original = record.get(field)

    cleaned = cleaner(original, **kwargs)

    cleaned_record[field] = cleaned

    record_change(
        changes,
        field,
        original,
        cleaned,
        operation
    )

    return cleaned
