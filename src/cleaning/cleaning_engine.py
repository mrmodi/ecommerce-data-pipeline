
from decimal import Decimal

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
    record_change,
    serialize_value
)


BIGINT_MAX = 9223372036854775807
INTEGER_MAX = 2147483647
MONEY_MAX = Decimal("9999999999.99")


class RecordCleaner:

    def __init__(self, record):

        self.original = record
        self.cleaned = {}
        self.changes = []
        self.errors = []
        self.warnings = []

    def reject(self, field, reason):

        error = {
            "field": field,
            "reason": reason
        }

        if error not in self.errors:
            self.errors.append(error)

    def warn(self, field, reason):

        self.warnings.append({
            "field": field,
            "reason": reason
        })

    def set_value(self, field, value, operation):

        original = self.original.get(field)

        self.cleaned[field] = value

        record_change(
            self.changes,
            field,
            original,
            value,
            operation
        )

        return value

    def apply(
        self,
        field,
        function,
        operation,
        required=True,
        allow_invalid_null=False,
        **kwargs
    ):

        original = self.original.get(field)

        cleaned = function(original, **kwargs)

        missing = (
            original is None
            or (
                isinstance(original, str)
                and not original.strip()
            )
        )

        if cleaned is None:

            if required:

                self.reject(
                    field,
                    "Missing or invalid required value"
                )

            elif not missing and not allow_invalid_null:

                self.reject(
                    field,
                    "Invalid optional value"
                )

            elif not missing:

                self.warn(
                    field,
                    "Invalid optional value replaced with NULL"
                )

        return self.set_value(
            field,
            cleaned,
            operation
        )

    def text(
        self,
        field,
        maximum_length=None,
        required=True,
        uppercase=False
    ):

        def normalize(value):

            value = clean_text(value)

            if value is None:
                return None

            if uppercase:
                value = value.upper()

            if (
                maximum_length is not None
                and len(value) > maximum_length
            ):
                return None

            return value

        return self.apply(
            field,
            normalize,
            "NormalizeText",
            required=required
        )

    def integer(
        self,
        field,
        minimum=1,
        maximum=BIGINT_MAX,
        required=True
    ):

        return self.apply(
            field,
            clean_integer,
            "ConvertInteger",
            required=required,
            minimum=minimum,
            maximum=maximum
        )

    def decimal(
        self,
        field,
        minimum=0,
        maximum=MONEY_MAX,
        decimal_places=2,
        required=True
    ):

        return self.apply(
            field,
            clean_decimal,
            "ConvertDecimal",
            required=required,
            minimum=minimum,
            maximum=maximum,
            decimal_places=decimal_places
        )

    def category(
        self,
        field,
        allowed_values,
        required=True
    ):

        return self.apply(
            field,
            clean_category,
            "StandardizeCategory",
            required=required,
            allowed_values=allowed_values
        )

    def date(self, field, required=True):

        return self.apply(
            field,
            clean_date,
            "ConvertDate",
            required=required
        )

    def timestamp(self, field, required=True):

        return self.apply(
            field,
            clean_timestamp,
            "ConvertTimestamp",
            required=required
        )

    def email(self, field):

        return self.apply(
            field,
            clean_email,
            "NormalizeEmail",
            required=False,
            allow_invalid_null=True
        )

    def phone(self, field):

        return self.apply(
            field,
            clean_phone,
            "NormalizePhone",
            required=False,
            allow_invalid_null=True
        )

    def pincode(self, field):

        return self.apply(
            field,
            clean_pincode,
            "NormalizePincode"
        )

    def boolean(self, field):

        return self.apply(
            field,
            clean_boolean,
            "ConvertBoolean"
        )

    def result(self):

        return {
            "status": (
                "Rejected"
                if self.errors
                else "Candidate"
            ),
            "cleaned_record": self.cleaned,
            "changes": self.changes,
            "errors": self.errors,
            "warnings": self.warnings
        }


def invalid_payload_result(reason):

    return {
        "status": "Rejected",
        "cleaned_record": {},
        "changes": [],
        "errors": [{
            "field": "raw_payload",
            "reason": reason
        }],
        "warnings": []
    }
