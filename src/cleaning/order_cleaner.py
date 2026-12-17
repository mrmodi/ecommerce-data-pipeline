
from decimal import Decimal

from src.cleaning.cleaning_engine import (
    RecordCleaner,
    MONEY_MAX
)

from src.cleaning.cleaning_utils import (
    clean_decimal,
    calculate_order_total
)


ORDER_STATUSES = (
    "Pending",
    "Confirmed",
    "Processing",
    "Shipped",
    "Delivered",
    "Cancelled",
    "Returned"
)


def clean_order(record):

    cleaner = RecordCleaner(record)

    cleaner.integer("order_id")

    cleaner.integer("customer_id")

    order_date = cleaner.timestamp("order_date")

    status = cleaner.category(
        "order_status",
        ORDER_STATUSES
    )

    subtotal = cleaner.decimal("subtotal")

    discount = cleaner.decimal("discount_amount")

    tax = cleaner.decimal("tax_amount")

    shipping = cleaner.decimal(
        "shipping_charge",
        maximum=Decimal("99999999.99")
    )

    expected_total = calculate_order_total(
        subtotal,
        discount,
        tax,
        shipping
    )

    original_total = clean_decimal(
        record.get("total_amount"),
        minimum=0,
        maximum=MONEY_MAX
    )

    if expected_total is None:

        cleaner.reject(
            "total_amount",
            "Cannot calculate total from invalid components"
        )

        cleaner.set_value(
            "total_amount",
            original_total,
            "ConvertDecimal"
        )

    elif expected_total > MONEY_MAX:

        cleaner.reject(
            "total_amount",
            "Calculated total exceeds database precision"
        )

        cleaner.set_value(
            "total_amount",
            original_total,
            "ConvertDecimal"
        )

    else:

        operation = (
            "RecalculateOrderTotal"
            if original_total != expected_total
            else "ConvertDecimal"
        )

        cleaner.set_value(
            "total_amount",
            expected_total,
            operation
        )

    cleaner.category("currency", ("INR",))

    cleaner.text("shipping_city", 100)

    cleaner.text("shipping_state", 100)

    cleaner.pincode("shipping_pincode")

    shipped_at = cleaner.timestamp(
        "shipped_at",
        required=False
    )

    delivered_at = cleaner.timestamp(
        "delivered_at",
        required=False
    )

    updated_at = cleaner.timestamp("updated_at")

    if (
        subtotal is not None
        and discount is not None
        and discount > subtotal
    ):

        cleaner.reject(
            "discount_amount",
            "Discount exceeds subtotal"
        )

    if (
        shipped_at is not None
        and order_date is not None
        and shipped_at < order_date
    ):

        cleaner.reject(
            "shipped_at",
            "Shipping occurred before order date"
        )

    if delivered_at is not None:

        if shipped_at is None:

            cleaner.reject(
                "delivered_at",
                "Delivery without shipping timestamp"
            )

        elif delivered_at < shipped_at:

            cleaner.reject(
                "delivered_at",
                "Delivery occurred before shipping"
            )

    if status == "Delivered" and delivered_at is None:

        cleaner.reject(
            "delivered_at",
            "Delivered order has no delivery timestamp"
        )

    if (
        updated_at is not None
        and order_date is not None
        and updated_at < order_date
    ):

        cleaner.reject(
            "updated_at",
            "Update occurred before order date"
        )

    return cleaner.result()
