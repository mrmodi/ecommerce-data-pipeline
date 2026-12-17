
from decimal import Decimal

from src.cleaning.cleaning_engine import (
    RecordCleaner,
    INTEGER_MAX,
    MONEY_MAX
)

from src.cleaning.cleaning_utils import (
    clean_decimal,
    calculate_item_subtotal,
    calculate_item_tax,
    calculate_item_total
)


def clean_order_item(record):

    cleaner = RecordCleaner(record)

    cleaner.integer("item_id")

    cleaner.integer("order_id")

    cleaner.integer("product_id")

    quantity = cleaner.integer(
        "quantity",
        minimum=1,
        maximum=INTEGER_MAX
    )

    unit_price = cleaner.decimal(
        "unit_price",
        minimum=Decimal("0.01")
    )

    expected_subtotal = calculate_item_subtotal(
        quantity,
        unit_price
    )

    original_subtotal = clean_decimal(
        record.get("subtotal"),
        minimum=0,
        maximum=MONEY_MAX
    )

    if (
        expected_subtotal is None
        or expected_subtotal > MONEY_MAX
    ):

        cleaner.reject(
            "subtotal",
            "Cannot calculate valid subtotal"
        )

        subtotal = cleaner.set_value(
            "subtotal",
            original_subtotal,
            "ConvertDecimal"
        )

    else:

        subtotal = cleaner.set_value(
            "subtotal",
            expected_subtotal,
            (
                "RecalculateSubtotal"
                if original_subtotal != expected_subtotal
                else "ConvertDecimal"
            )
        )

    discount = cleaner.decimal("discount_amount")

    tax_rate = cleaner.decimal(
        "tax_rate",
        minimum=0,
        maximum=100
    )

    expected_tax = calculate_item_tax(
        subtotal,
        discount,
        tax_rate
    )

    original_tax = clean_decimal(
        record.get("tax_amount"),
        minimum=0,
        maximum=MONEY_MAX
    )

    if (
        expected_tax is None
        or expected_tax > MONEY_MAX
    ):

        cleaner.reject(
            "tax_amount",
            "Cannot calculate valid tax"
        )

        tax = cleaner.set_value(
            "tax_amount",
            original_tax,
            "ConvertDecimal"
        )

    else:

        tax = cleaner.set_value(
            "tax_amount",
            expected_tax,
            (
                "RecalculateTax"
                if original_tax != expected_tax
                else "ConvertDecimal"
            )
        )

    expected_total = calculate_item_total(
        subtotal,
        discount,
        tax
    )

    original_total = clean_decimal(
        record.get("total_amount"),
        minimum=0,
        maximum=MONEY_MAX
    )

    if (
        expected_total is None
        or expected_total > MONEY_MAX
    ):

        cleaner.reject(
            "total_amount",
            "Cannot calculate valid item total"
        )

        cleaner.set_value(
            "total_amount",
            original_total,
            "ConvertDecimal"
        )

    else:

        cleaner.set_value(
            "total_amount",
            expected_total,
            (
                "RecalculateItemTotal"
                if original_total != expected_total
                else "ConvertDecimal"
            )
        )

    if (
        subtotal is not None
        and discount is not None
        and discount > subtotal
    ):

        cleaner.reject(
            "discount_amount",
            "Discount exceeds subtotal"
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
