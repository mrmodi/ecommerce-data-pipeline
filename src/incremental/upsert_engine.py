from psycopg2 import sql
from psycopg2.extras import Json

from src.cleaning.cleaning_utils import (
    serialize_value,
)


CUSTOMER_COLUMNS = [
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
]


def upsert_customer(cursor, payload):

    customer_id = payload["customer_id"]

    cursor.execute(
    """
    SELECT
        c.updated_at,
        c IS NOT DISTINCT FROM
            jsonb_populate_record(
                NULL::core.customers,
                %s::jsonb
            ) AS identical

    FROM core.customers AS c

    WHERE c.customer_id = %s

    FOR UPDATE OF c
    """,
    (
        Json(serialize_value(payload)),
        customer_id,
    ),
)

    existing = cursor.fetchone()

    if existing is not None:

        if existing["identical"]:

            return "Unchanged"

        cursor.execute(
            """
            SELECT
                (
                    jsonb_populate_record(
                        NULL::core.customers,
                        %s::jsonb
                    )
                ).updated_at AS updated_at
            """,
            (Json(serialize_value(payload)),),
        )

        incoming_timestamp = (
            cursor.fetchone()["updated_at"]
        )

        if incoming_timestamp < existing["updated_at"]:

            return "Unchanged"

        if incoming_timestamp == existing["updated_at"]:

            raise ValueError(
                f"Conflicting customer version: "
                f"{customer_id}"
            )

    update_columns = [
        column
        for column in CUSTOMER_COLUMNS
        if column != "customer_id"
    ]

    assignments = sql.SQL(", ").join(
        sql.SQL("{} = EXCLUDED.{}").format(
            sql.Identifier(column),
            sql.Identifier(column),
        )
        for column in update_columns
    )

    query = sql.SQL(
        """
        INSERT INTO core.customers

        SELECT (
            jsonb_populate_record(
                NULL::core.customers,
                %s::jsonb
            )
        ).*

        ON CONFLICT (customer_id)

        DO UPDATE SET {}

        WHERE EXCLUDED.updated_at
            > core.customers.updated_at

        RETURNING customer_id
        """
    ).format(assignments)

    cursor.execute(
        query,
        (Json(serialize_value(payload)),),
    )

    if cursor.fetchone() is None:

        raise RuntimeError(
            f"Unexpected UPSERT result: "
            f"{customer_id}"
        )

    if existing is None:

        return "Inserted"

    return "Updated"