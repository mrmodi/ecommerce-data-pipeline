
from psycopg2 import sql

from src.profiling.dataset_profiler import (
    build_rules,
    safe_cast,
    profile_dataset
)

from src.profiling.profiler import save_profiling_report


ORDER_FIELDS = (
    "order_id",
    "customer_id",
    "order_date",
    "order_status",
    "subtotal",
    "discount_amount",
    "tax_amount",
    "shipping_charge",
    "total_amount",
    "currency",
    "shipping_city",
    "shipping_state",
    "shipping_pincode",
    "shipped_at",
    "delivered_at",
    "updated_at"
)


OPTIONAL_FIELDS = (
    "shipped_at",
    "delivered_at"
)


NUMERIC_LIMITS = {
    "order_id": ("bigint", "> 0"),
    "customer_id": ("bigint", "> 0"),
    "subtotal": ("numeric(12,2)", ">= 0"),
    "discount_amount": ("numeric(12,2)", ">= 0"),
    "tax_amount": ("numeric(12,2)", ">= 0"),
    "shipping_charge": ("numeric(10,2)", ">= 0"),
    "total_amount": ("numeric(12,2)", ">= 0")
}


TIMESTAMP_FIELDS = (
    "order_date",
    "shipped_at",
    "delivered_at",
    "updated_at"
)


TEXT_LIMITS = {
    "order_status": 20,
    "currency": 3,
    "shipping_city": 100,
    "shipping_state": 100,
    "shipping_pincode": 10
}


ALLOWED_VALUES = {
    "order_status": (
        "Pending",
        "Confirmed",
        "Processing",
        "Shipped",
        "Delivered",
        "Cancelled",
        "Returned"
    ),
    "currency": ("INR",)
}


CATEGORY_FIELDS = (
    "order_status",
    "currency",
    "shipping_city",
    "shipping_state"
)


NORMALIZATIONS = {
    "order_id": safe_cast("order_id", "bigint")
}


def get_order_rules():

    rules = build_rules(
        ORDER_FIELDS,
        OPTIONAL_FIELDS,
        NUMERIC_LIMITS,
        TIMESTAMP_FIELDS,
        TEXT_LIMITS,
        ALLOWED_VALUES
    )

    rules["invalid_shipping_pincode"] = sql.SQL("""
        TRIM(s.shipping_pincode)
            !~ '^[1-9][0-9]{5}$'
    """)

    rules["discount_exceeds_subtotal"] = sql.SQL("""
        {discount} > {subtotal}
    """).format(
        discount=safe_cast("discount_amount", "numeric"),
        subtotal=safe_cast("subtotal", "numeric")
    )

    rules["invalid_total_formula"] = sql.SQL("""
        {total} <>
        (
            {subtotal}
            - {discount}
            + {tax}
            + {shipping}
        )
    """).format(
        total=safe_cast("total_amount", "numeric"),
        subtotal=safe_cast("subtotal", "numeric"),
        discount=safe_cast("discount_amount", "numeric"),
        tax=safe_cast("tax_amount", "numeric"),
        shipping=safe_cast("shipping_charge", "numeric")
    )

    rules["shipped_before_order"] = sql.SQL("""
        {shipped} < {ordered}
    """).format(
        shipped=safe_cast("shipped_at", "timestamp"),
        ordered=safe_cast("order_date", "timestamp")
    )

    rules["delivered_before_shipped"] = sql.SQL("""
        {delivered} < {shipped}
    """).format(
        delivered=safe_cast("delivered_at", "timestamp"),
        shipped=safe_cast("shipped_at", "timestamp")
    )

    rules["delivery_without_shipping"] = sql.SQL("""
        {delivered} IS NOT NULL
        AND {shipped} IS NULL
    """).format(
        delivered=safe_cast("delivered_at", "timestamp"),
        shipped=safe_cast("shipped_at", "timestamp")
    )

    rules["updated_before_order"] = sql.SQL("""
        {updated} < {ordered}
    """).format(
        updated=safe_cast("updated_at", "timestamp"),
        ordered=safe_cast("order_date", "timestamp")
    )

    rules["delivered_status_missing_date"] = sql.SQL("""
        LOWER(TRIM(s.order_status)) = 'delivered'
        AND (
            s.delivered_at IS NULL
            OR s.delivered_at ~ '^[[:space:]]*$'
        )
    """)

    return rules


def profile_orders(conn, run_id):

    return profile_dataset(
        conn=conn,
        table_name="orders",
        run_id=run_id,
        fields=ORDER_FIELDS,
        rules=get_order_rules(),
        normalizations=NORMALIZATIONS,
        category_fields=CATEGORY_FIELDS,
        numeric_limits=NUMERIC_LIMITS
    )


def generate_order_profile(conn, run_id):

    report = profile_orders(conn, run_id)

    return save_profiling_report(
        "orders", run_id, report
    )
