
from decimal import Decimal

from src.cleaning.cleaning_engine import (
    RecordCleaner,
    INTEGER_MAX,
    invalid_payload_result
)


def clean_product(record):

    if not isinstance(record, dict):

        return invalid_payload_result(
            "Product payload is not a JSON object"
        )

    cleaner = RecordCleaner(record)

    cleaner.integer("product_id")

    cleaner.text(
        "sku",
        50,
        uppercase=True
    )

    cleaner.text("product_name", 200)

    cleaner.text(
        "description",
        required=False
    )

    cleaner.text("category", 100)

    cleaner.text(
        "subcategory",
        100,
        required=False
    )

    cleaner.text(
        "brand",
        100,
        required=False
    )

    cost_price = cleaner.decimal("cost_price")

    selling_price = cleaner.decimal(
        "selling_price",
        minimum=Decimal("0.01")
    )

    cleaner.category("currency", ("INR",))

    cleaner.integer(
        "stock_quantity",
        minimum=0,
        maximum=INTEGER_MAX
    )

    cleaner.integer(
        "reorder_level",
        minimum=0,
        maximum=INTEGER_MAX
    )

    cleaner.decimal(
        "tax_rate",
        minimum=0,
        maximum=100
    )

    cleaner.decimal(
        "weight_kg",
        minimum=Decimal("0.001"),
        maximum=Decimal("9999999.999"),
        decimal_places=3,
        required=False
    )

    cleaner.decimal(
        "rating",
        minimum=0,
        maximum=5,
        required=False
    )

    cleaner.boolean("is_active")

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

    if (
        cost_price is not None
        and selling_price is not None
        and selling_price < cost_price
    ):

        cleaner.warn(
            "selling_price",
            "Selling price is below cost price"
        )

    return cleaner.result()
