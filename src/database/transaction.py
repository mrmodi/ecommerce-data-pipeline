"""Transaction management context manager for PostgreSQL connections."""

from contextlib import contextmanager
from src.database.connection import get_connection


@contextmanager
def database_transaction():
    """Manage a transactional database connection lifecycle.

    Acquires a connection via get_connection(), yields it to the caller block,
    commits on clean completion, rolls back and re-raises on any exception if
    a connection was obtained, and closes the connection in finally.
    """
    conn = None
    try:
        conn = get_connection()
        yield conn
        conn.commit()
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()