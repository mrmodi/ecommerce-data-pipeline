import csv
import json
import random

from datetime import datetime, timedelta

from faker import Faker
from psycopg2.extras import RealDictCursor

from src.config.settings import (
    DATA_DIR,
    REPORTS_DIR,
)

from src.database.transaction import (
    database_transaction,
)


fake = Faker("en_IN")

Faker.seed(42)
random.seed(42)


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


def get_existing_customers(cursor):

    cursor.execute(
        """
        SELECT *
        FROM core.customers
        ORDER BY customer_id
        LIMIT 450
        """
    )

    customers = [
        dict(row)
        for row in cursor.fetchall()
    ]

    if len(customers) != 450:

        raise RuntimeError(
            "Expected 450 existing customers"
        )

    return customers


def get_source_boundary(cursor):

    cursor.execute(
        """
        SELECT
            MAX(
                CASE
                    WHEN BTRIM(customer_id)
                        ~ '^[0-9]{1,18}$'
                    THEN BTRIM(customer_id)::BIGINT
                END
            ) AS max_customer_id

        FROM staging.customers
        """
    )

    max_id = cursor.fetchone()[
        "max_customer_id"
    ]

    cursor.execute(
        """
        SELECT MAX(updated_at)
            AS max_updated_at

        FROM core.customers
        """
    )

    max_timestamp = cursor.fetchone()[
        "max_updated_at"
    ]

    return max_id, max_timestamp


def create_new_customer(
    customer_id,
    updated_at,
):

    return {

        "customer_id": customer_id,

        "first_name": fake.first_name(),

        "last_name": fake.last_name(),

        "email":
            f"incremental_{customer_id}@example.com",

        "phone": str(
            random.randint(
                6000000000,
                9999999999,
            )
        ),

        "gender": random.choice(
            ["Male", "Female"]
        ),

        "date_of_birth": None,

        "city": "Surat",

        "state": "Gujarat",

        "country": "India",

        "registration_date":
            updated_at.date(),

        "status": "Active",

        "updated_at": updated_at,

    }


def create_modified_customers(
    customers,
    updated_at,
):

    modified = []

    for customer in customers:

        record = customer.copy()

        record["status"] = (

            "Inactive"

            if customer["status"] == "Active"

            else "Active"

        )

        record["updated_at"] = updated_at

        modified.append(record)

    return modified


def write_csv(records, file_path):

    with open(
        file_path,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=CUSTOMER_COLUMNS,
        )

        writer.writeheader()

        writer.writerows(records)


def generate_incremental_dataset():

    output_dir = (
        DATA_DIR / "incremental"
    )

    report_dir = (
        REPORTS_DIR / "incremental"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = (
        output_dir
        / "customers_incremental.csv"
    )

    report_path = (
        report_dir
        / "incremental_generation_report.json"
    )

    if file_path.exists() or report_path.exists():

        raise RuntimeError(
            "Incremental dataset already exists. "
            "Do not regenerate the test dataset."
        )

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            existing = get_existing_customers(
                cursor
            )

            max_id, max_timestamp = (
                get_source_boundary(cursor)
            )

    new_timestamp = max(

        datetime.now(),

        max_timestamp + timedelta(seconds=1),

    ).replace(microsecond=0)

    new_timestamp = max(
        new_timestamp,
        max_timestamp + timedelta(seconds=1),
    )

    new_records = [

        create_new_customer(
            max_id + i,
            new_timestamp,
        )

        for i in range(1, 501)

    ]

    modified_records = (
        create_modified_customers(
            existing[:300],
            new_timestamp,
        )
    )

    unchanged_records = [

        customer.copy()

        for customer in existing[300:450]

    ]

    invalid_records = []

    for i in range(501, 551):

        record = create_new_customer(
            max_id + i,
            new_timestamp,
        )

        record["status"] = "INVALID_STATUS"

        invalid_records.append(record)

    all_records = (

        new_records
        + modified_records
        + unchanged_records
        + invalid_records

    )

    random.shuffle(all_records)

    if len(all_records) != 1000:

        raise RuntimeError(
            "Invalid generated record count"
        )

    unique_ids = {

        record["customer_id"]

        for record in all_records

    }

    if len(unique_ids) != 1000:

        raise RuntimeError(
            "Duplicate customer IDs generated"
        )

    write_csv(
        all_records,
        file_path,
    )

    report = {

        "source_name": "customers",

        "total_records": len(all_records),

        "new_records": len(new_records),

        "modified_records":
            len(modified_records),

        "unchanged_records":
            len(unchanged_records),

        "invalid_records":
            len(invalid_records),

        "previous_max_customer_id":
            max_id,

        "previous_max_updated_at":
            max_timestamp.isoformat(),

        "incremental_updated_at":
            new_timestamp.isoformat(),

        "output_file": str(file_path),

        "expected_delta_records": 850,

        "expected_delta_accepted": 800,

        "expected_delta_rejected": 50,

    }

    with open(
        report_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
        )

    print("\nINCREMENTAL DATASET GENERATION")
    print("=" * 55)

    print("Total records: 1,000")
    print("New customers: 500")
    print("Modified customers: 300")
    print("Unchanged customers: 150")
    print("Invalid customers: 50")

    print(f"\nDataset: {file_path}")
    print(f"Report: {report_path}")


if __name__ == "__main__":

    generate_incremental_dataset()