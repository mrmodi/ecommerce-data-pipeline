
from psycopg2 import sql

from src.profiling.dataset_profiler import (
    build_rules,
    safe_cast,
    profile_dataset
)

from src.profiling.profiler import save_profiling_report


ORDER_ITEM_FIELDS = (
    "item_id",
    "order_id",
    "product_id",
    "quantity",
    "unit_price",
    "subtotal",
    "discount_amount",
    "tax_rate",
    "tax_amount",
    "total_amount",
    "created_at",
    "updated_at"
)


NUMERIC_LIMITS = {
    "item_id": ("bigint", "> 0"),
    "order_id": ("bigint", "> 0"),
    "product_id": ("bigint", "> 0"),
    "quantity": ("integer", "> 0"),
    "unit_price": ("numeric(12,2)", "> 0"),
    "subtotal": ("numeric(12,2)", ">= 0"),
    "discount_amount": ("numeric(12,2)", ">= 0"),
    "tax_rate": ("numeric(5,2)", "BETWEEN 0 AND 100"),
    "tax_amount": ("numeric(12,2)", ">= 0"),
    "total_amount": ("numeric(12,2)", ">= 0")
}


NORMALIZATIONS = {
    "item_id": safe_cast("item_id", "bigint")
}


def get_order_item_rules():

    rules = build_rules(
        fields=ORDER_ITEM_FIELDS,
        optional_fields=(),
        numeric_limits=NUMERIC_LIMITS,
        timestamp_fields=("created_at", "updated_at"),
        text_limits={},
        allowed_values={}
    )

    rules["invalid_subtotal_formula"] = sql.SQL("""
        {subtotal} <> {quantity} * {price}
    """).format(
        subtotal=safe_cast("subtotal", "numeric"),
        quantity=safe_cast("quantity", "numeric"),
        price=safe_cast("unit_price", "numeric")
    )

    rules["discount_exceeds_subtotal"] = sql.SQL("""
        {discount} > {subtotal}
    """).format(
        discount=safe_cast("discount_amount", "numeric"),
        subtotal=safe_cast("subtotal", "numeric")
    )

    rules["invalid_tax_formula"] = sql.SQL("""
        {tax_amount} <> ROUND(
            (
                {subtotal} - {discount}
            ) * {tax_rate} / 100,
            2
        )
    """).format(
        tax_amount=safe_cast("tax_amount", "numeric"),
        subtotal=safe_cast("subtotal", "numeric"),
        discount=safe_cast("discount_amount", "numeric"),
        tax_rate=safe_cast("tax_rate", "numeric")
    )

    rules["invalid_total_formula"] = sql.SQL("""
        {total} <>
        (
            {subtotal} - {discount} + {tax}
        )
    """).format(
        total=safe_cast("total_amount", "numeric"),
        subtotal=safe_cast("subtotal", "numeric"),
        discount=safe_cast("discount_amount", "numeric"),
        tax=safe_cast("tax_amount", "numeric")
    )

    rules["updated_before_created"] = sql.SQL("""
        {updated} < {created}
    """).format(
        updated=safe_cast("updated_at", "timestamp"),
        created=safe_cast("created_at", "timestamp")
    )

    return rules


def profile_order_items(conn, run_id):

    return profile_dataset(
        conn=conn,
        table_name="order_items",
        run_id=run_id,
        fields=ORDER_ITEM_FIELDS,
        rules=get_order_item_rules(),
        normalizations=NORMALIZATIONS,
        category_fields=("tax_rate", "quantity"),
        numeric_limits=NUMERIC_LIMITS
    )


def generate_order_item_profile(conn, run_id):

    report = profile_order_items(conn, run_id)

    return save_profiling_report(
        "order_items", run_id, report
    )
