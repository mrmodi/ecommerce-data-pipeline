"""PostgreSQL connection helpers for the e-commerce data pipeline.

Connection settings come from validated environment configuration.
Importing this module does not connect to the database.
"""

import psycopg2

from src.config.environment import get_environment_config


DB_CONNECT_TIMEOUT = 10


def get_connection(database_name=None):
    """Open and return a new PostgreSQL connection.

    If database_name is provided, connect to that database.
    Otherwise, use DB_NAME from the environment configuration.

    The caller is responsible for closing the connection.
    """

    config = get_environment_config()

    selected_database = (
        config["DB_NAME"]
        if database_name is None
        else database_name
    )

    return psycopg2.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=selected_database,
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        connect_timeout=DB_CONNECT_TIMEOUT,
    )


def check_database_connection():
    """Verify whether the configured PostgreSQL database is accessible."""

    conn = None

    try:
        conn = get_connection()

        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            result = cur.fetchone()

        return result == (1,)

    except psycopg2.Error:
        return False

    finally:
        if conn is not None:
            conn.close()