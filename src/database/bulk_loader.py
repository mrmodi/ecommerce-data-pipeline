
"""Reusable PostgreSQL bulk loading utilities."""

from io import StringIO

from psycopg2 import sql


def serialize_csv_value(value):
    """Preserve SQL NULL and escape non-null CSV values."""

    if value is None:
        return r"\N"

    text = str(value)
    escaped_text = text.replace('"', '""')

    return f'"{escaped_text}"'


def bulk_copy(conn, schema_name, table_name, columns, records):
    """Bulk-load tuple records using the caller's transaction."""

    if not records:
        return 0

    with StringIO() as buffer:

        for record in records:
            if len(record) != len(columns):
                raise ValueError(
                    "Record length does not match column count."
                )

            row = ",".join(
                serialize_csv_value(value)
                for value in record
            )

            buffer.write(row + "\n")

        buffer.seek(0)

        column_identifiers = sql.SQL(", ").join(
            sql.Identifier(col) for col in columns
        )

        query = sql.SQL(
            "COPY {schema}.{table} ({columns}) "
            "FROM STDIN WITH (FORMAT CSV, NULL {null_value});"
        ).format(
            schema=sql.Identifier(schema_name),
            table=sql.Identifier(table_name),
            columns=column_identifiers,
            null_value=sql.Literal(r"\N"),
        )

        with conn.cursor() as cur:
            cur.copy_expert(query, buffer)

    return len(records)
