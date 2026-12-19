"""Source and destination database connections for the analytics warehouse."""

from src.database.connection import get_connection


SOURCE_DATABASE = "ecommerce_db"
WAREHOUSE_DATABASE = "ecommerce_analytics_db"


def _create_connection(database_name, readonly):
    """Create a connection with the required transaction mode."""

    conn = get_connection(database_name)

    try:
        conn.set_session(
            readonly=readonly,
            autocommit=False
        )

        return conn

    except Exception:
        conn.close()
        raise


def get_source_connection():
    """Return a read-only connection to the source database."""

    return _create_connection(
        database_name=SOURCE_DATABASE,
        readonly=True
    )


def get_warehouse_connection():
    """Return a read-write connection to the analytics warehouse."""

    return _create_connection(
        database_name=WAREHOUSE_DATABASE,
        readonly=False
    )


def _verify_connection(
    connection_function,
    expected_database,
    expected_readonly,
    label
):
    """Verify the database name, transaction mode and autocommit."""

    conn = None

    try:
        conn = connection_function()

        with conn.cursor() as cur:

            cur.execute("SELECT current_database();")
            actual_database = cur.fetchone()[0]

            cur.execute("SHOW transaction_read_only;")
            actual_readonly = cur.fetchone()[0]

        database_valid = actual_database == expected_database

        readonly_valid = actual_readonly == expected_readonly

        autocommit_valid = conn.autocommit is False

        passed = (
            database_valid
            and readonly_valid
            and autocommit_valid
        )

        print(f"{label} database: {actual_database}")
        print(f"Expected database: {expected_database}")
        print(f"Read-only: {actual_readonly}")
        print(f"Expected read-only: {expected_readonly}")
        print(f"Autocommit: {conn.autocommit}")
        print(f"Connection: {'PASS' if passed else 'FAIL'}")

        return passed

    except Exception as exc:
        print(f"{label} database: {expected_database}")
        print(f"Error type: {type(exc).__name__}")
        print("Connection: FAIL")

        return False

    finally:
        if conn is not None:
            conn.close()


def verify_connections():
    """Verify source and warehouse database connections."""

    print("\n" + "=" * 60)
    print("WAREHOUSE CONNECTION VERIFICATION")
    print("=" * 60)

    source_passed = _verify_connection(
        connection_function=get_source_connection,
        expected_database=SOURCE_DATABASE,
        expected_readonly="on",
        label="Source"
    )

    print("-" * 60)

    warehouse_passed = _verify_connection(
        connection_function=get_warehouse_connection,
        expected_database=WAREHOUSE_DATABASE,
        expected_readonly="off",
        label="Target"
    )

    passed_checks = sum([
        source_passed,
        warehouse_passed
    ])

    all_passed = source_passed and warehouse_passed

    print("=" * 60)
    print(f"Passed connections: {passed_checks}/2")
    print(f"Verification: {'PASSED' if all_passed else 'FAILED'}")
    print("Database records modified: None")
    print("=" * 60)

    return all_passed


if __name__ == "__main__":
    raise SystemExit(0 if verify_connections() else 1)