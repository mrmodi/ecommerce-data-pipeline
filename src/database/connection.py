"""PostgreSQL connection helpers for the e-commerce data pipeline.

Connection settings come from the validated environment configuration, so no
credentials are hardcoded or printed here. Importing this module does not
connect to the database.
"""

import psycopg2
from src.config.environment import get_environment_config

DB_CONNECT_TIMEOUT = 10


def get_connection():
   
    """Open and return a new PostgreSQL connection.

    Reads the validated, unmasked configuration from get_environment_config()
    and connects with psycopg2. The connection is returned open; the caller
    must close it. Configuration and connection exceptions propagate.
    """
    config = get_environment_config()
    return psycopg2.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=config["DB_NAME"],
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        connect_timeout=DB_CONNECT_TIMEOUT,
    )

def check_database_connection():
    """Check whether PostgreSQL is accessible by running a lightweight query.

    Calls get_connection() first so configuration validation exceptions
    propagate naturally. Opens a cursor via a context manager, executes
    SELECT 1, and returns True only when fetchone() returns (1,). Returns
    False on psycopg2.Error failures while ensuring any opened connection is
    closed in a finally block without logging credentials or raw exceptions.
    """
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