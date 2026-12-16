
"""Map extracted records to PostgreSQL staging tables."""

import json

from src.database.bulk_loader import bulk_copy


CUSTOMER_COLUMNS = (
    "customer_id",
    "first_name",
    "last_name",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "city",
    "state",
    "country",
    "registration_date",
    "status",
    "updated_at",
)

ORDER_COLUMNS = (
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
    "updated_at",
)

ORDER_ITEM_COLUMNS = (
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
    "updated_at",
)

FILE_METADATA_COLUMNS = (
    "batch_id",
    "source_file",
    "source_row_number",
)

PRODUCT_STAGING_COLUMNS = (
    "raw_payload",
    "batch_id",
    "source_endpoint",
    "page_number",
    "source_record_number",
    "http_status_code",
)

PAYMENT_STAGING_COLUMNS = (
    "raw_payload",
    "parsed_payload",
    "is_valid_json",
    "parse_error",
) + FILE_METADATA_COLUMNS


def load_csv_batch(
    conn,
    table_name,
    chunk,
    data_columns,
    batch_id,
    source_file,
    start_row,
):
    """Load a single CSV DataFrame chunk into a staging table with row metadata.

    Selects required columns in exact order, appends batch and row-number
    metadata across the chunk starting at start_row, and delegates bulk
    loading to bulk_copy() using the caller's transaction.
    """

    selected_chunk = chunk[list(data_columns)]
    records = [
        row + (batch_id, source_file, row_number)
        for row_number, row in enumerate(
            selected_chunk.itertuples(index=False, name=None),
            start=start_row,
        )
    ]
    columns = tuple(data_columns) + FILE_METADATA_COLUMNS
    return bulk_copy(conn, "staging", table_name, columns, records)


def load_json_batch(conn, batch, batch_id, source_file):
    """Load extracted JSON orders into the staging table."""

    records = []

    for record in batch:
        payload = record["raw_payload"]

        if not isinstance(payload, dict):
            raise ValueError("Order payload must be a dictionary.")

        row = tuple(
            payload.get(column)
            for column in ORDER_COLUMNS
        )

        metadata = (
            batch_id,
            source_file,
            record["source_row_number"],
        )

        records.append(row + metadata)

    columns = ORDER_COLUMNS + FILE_METADATA_COLUMNS

    return bulk_copy(
        conn,
        "staging",
        "orders",
        columns,
        records,
    )


def load_api_page(
    conn,
    page_data,
    batch_id,
    source_endpoint,
    http_status_code=200,
):
    """Load one API response page into staging.products."""

    records = []
    page_number = page_data["page"]

    for record_number, payload in enumerate(
        page_data["data"],
        start=1,
    ):
        row = (
            json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
            ),
            batch_id,
            source_endpoint,
            page_number,
            record_number,
            http_status_code,
        )

        records.append(row)

    return bulk_copy(
        conn,
        "staging",
        "products",
        PRODUCT_STAGING_COLUMNS,
        records,
    )



def load_jsonl_batch(conn, batch, batch_id, source_file):
    """Load valid and malformed JSONL records into staging."""

    records = []

    for record in batch:

        if record["is_valid_json"]:
            parsed_payload = record["raw_payload"]
        else:
            parsed_payload = None

        row = (
            record["raw_payload"],
            parsed_payload,
            record["is_valid_json"],
            record["parse_error"],
            batch_id,
            source_file,
            record["source_row_number"],
        )

        records.append(row)

    return bulk_copy(
        conn,
        "staging",
        "payments",
        PAYMENT_STAGING_COLUMNS,
        records,
    )

