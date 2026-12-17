
from decimal import Decimal

from src.cleaning.cleaning_engine import (
    RecordCleaner,
    invalid_payload_result
)


PAYMENT_METHODS = (
    "UPI",
    "Credit Card",
    "Debit Card",
    "Net Banking",
    "Wallet",
    "COD"
)


PAYMENT_STATUSES = (
    "Success",
    "Failed",
    "Pending",
    "Cancelled"
)


PAYMENT_GATEWAYS = (
    "Razorpay",
    "PayU",
    "Cashfree",
    "Stripe",
    "Internal"
)


def clean_payment(record):

    if not isinstance(record, dict):

        return invalid_payload_result(
            "Payment payload is not a valid JSON object"
        )

    cleaner = RecordCleaner(record)

    payment_id = cleaner.integer("payment_id")

    cleaner.integer("order_id")

    cleaner.text(
        "transaction_id",
        100,
        uppercase=True
    )

    cleaner.decimal(
        "payment_amount",
        minimum=Decimal("0.01")
    )

    cleaner.category("currency", ("INR",))

    cleaner.category(
        "payment_method",
        PAYMENT_METHODS
    )

    status = cleaner.category(
        "payment_status",
        PAYMENT_STATUSES
    )

    transaction_type = cleaner.category(
        "transaction_type",
        ("Payment", "Refund")
    )

    cleaner.category(
        "payment_gateway",
        PAYMENT_GATEWAYS
    )

    cleaner.timestamp("payment_date")

    if status == "Failed":

        cleaner.text(
            "failure_reason",
            200,
            required=True
        )

    elif status in ("Success", "Pending", "Cancelled"):

        original_reason = record.get("failure_reason")

        cleaner.set_value(
            "failure_reason",
            None,
            "ClearInapplicableFailureReason"
        )

        if original_reason not in (None, ""):

            cleaner.warn(
                "failure_reason",
                "Removed failure reason from non-failed transaction"
            )

    else:

        cleaner.text(
            "failure_reason",
            200,
            required=False
        )

    original_payment_id = cleaner.integer(
        "original_payment_id",
        required=(transaction_type == "Refund")
    )

    if (
        transaction_type == "Payment"
        and original_payment_id is not None
    ):

        cleaner.reject(
            "original_payment_id",
            "Payment cannot reference an original payment"
        )

    if (
        payment_id is not None
        and original_payment_id is not None
        and payment_id == original_payment_id
    ):

        cleaner.reject(
            "original_payment_id",
            "Payment cannot reference itself"
        )

    created_at = cleaner.timestamp("created_at")

    updated_at = cleaner.timestamp("updated_at")

    if (
        created_at is not None
        and updated_at is not None
        and updated_at < created_at
    ):

        cleaner.reject(
            "updated_at",
            "Update timestamp is before creation"
        )

    return cleaner.result()
