import csv
import random
import time

from pathlib import Path
from datetime import date, datetime, timedelta
from collections import Counter
from faker import Faker


# ==================================================
# 1. CONFIGURATION
# ==================================================

TOTAL_CUSTOMERS = 500_000
RANDOM_SEED = 42
PROGRESS_INTERVAL = 50_000

START_DATE = date(2020, 1, 1)
REFERENCE_DATE = date(2026, 12, 1)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_FILE = (
    PROJECT_ROOT / "data" / "raw" / "customers.csv"
)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)


# ==================================================
# 2. REPRODUCIBILITY
# ==================================================

random.seed(RANDOM_SEED)

fake = Faker("en_IN")
fake.seed_instance(RANDOM_SEED)


# ==================================================
# 3. INDIAN STATE AND CITY MAPPING
# ==================================================

LOCATIONS = {
    "Gujarat": [
        "Surat", "Ahmedabad", "Vadodara",
        "Rajkot", "Gandhinagar"
    ],
    "Maharashtra": [
        "Mumbai", "Pune", "Nagpur",
        "Nashik", "Thane"
    ],
    "Rajasthan": [
        "Jaipur", "Udaipur", "Jodhpur",
        "Kota", "Ajmer"
    ],
    "Karnataka": [
        "Bengaluru", "Mysuru",
        "Mangaluru", "Hubballi"
    ],
    "Tamil Nadu": [
        "Chennai", "Coimbatore",
        "Madurai", "Salem"
    ],
    "Uttar Pradesh": [
        "Lucknow", "Kanpur", "Noida",
        "Agra", "Varanasi"
    ],
    "West Bengal": [
        "Kolkata", "Durgapur", "Siliguri"
    ],
    "Telangana": [
        "Hyderabad", "Warangal", "Karimnagar"
    ],
    "Madhya Pradesh": [
        "Indore", "Bhopal", "Jabalpur", "Gwalior"
    ],
    "Punjab": [
        "Ludhiana", "Amritsar", "Jalandhar"
    ],
    "Kerala": [
        "Kochi", "Thiruvananthapuram", "Kozhikode"
    ],
    "Delhi": [
        "New Delhi", "Delhi"
    ],
    "Haryana": [
        "Gurugram", "Faridabad", "Panipat"
    ],
    "Bihar": [
        "Patna", "Gaya", "Muzaffarpur"
    ],
    "Odisha": [
        "Bhubaneswar", "Cuttack", "Rourkela"
    ]
}

STATES = list(LOCATIONS.keys())


# ==================================================
# 4. DATA DISTRIBUTIONS
# ==================================================

GENDERS = ["Male", "Female", "Other"]
GENDER_WEIGHTS = [49, 49, 2]

STATUSES = ["Active", "Inactive", "Suspended"]
STATUS_WEIGHTS = [85, 12, 3]

AGE_GROUPS = [
    (18, 24),
    (25, 34),
    (35, 44),
    (45, 54),
    (55, 80)
]

AGE_WEIGHTS = [15, 35, 25, 15, 10]


# ==================================================
# 5. CSV COLUMN DEFINITIONS
# ==================================================

COLUMNS = [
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
    "updated_at"
]


# ==================================================
# 6. DATE GENERATION FUNCTIONS
# ==================================================

def generate_registration_date():

    total_days = (REFERENCE_DATE - START_DATE).days

    return START_DATE + timedelta(
        days=random.randint(0, total_days)
    )


def generate_date_of_birth(registration_date):

    age_group = random.choices(
        AGE_GROUPS,
        weights=AGE_WEIGHTS,
        k=1
    )[0]

    age = random.randint(
        age_group[0],
        age_group[1]
    )

    birth_year = registration_date.year - age

    try:
        date_of_birth = registration_date.replace(
            year=birth_year
        )

    except ValueError:
        # Handle February 29 in non-leap years
        date_of_birth = registration_date.replace(
            year=birth_year,
            day=28
        )

    return date_of_birth


def generate_updated_at(registration_date):

    start_datetime = datetime.combine(
        registration_date,
        datetime.min.time()
    )

    end_datetime = datetime.combine(
        REFERENCE_DATE,
        datetime.max.time()
    )

    total_seconds = int(
        (end_datetime - start_datetime).total_seconds()
    )

    return start_datetime + timedelta(
        seconds=random.randint(0, total_seconds)
    )


# ==================================================
# 7. GENERATE INDIVIDUAL CUSTOMER
# ==================================================

def generate_customer(customer_id):

    gender = random.choices(
        GENDERS,
        weights=GENDER_WEIGHTS,
        k=1
    )[0]

    if gender == "Male":
        first_name = fake.first_name_male()

    elif gender == "Female":
        first_name = fake.first_name_female()

    else:
        first_name = fake.first_name()

    last_name = fake.last_name()

    email = f"customer{customer_id}@example.com"

    # Unique fictional phone placeholder
    phone = str(6000000000 + customer_id)

    state = random.choice(STATES)
    city = random.choice(LOCATIONS[state])

    registration_date = generate_registration_date()

    date_of_birth = generate_date_of_birth(
        registration_date
    )

    updated_at = generate_updated_at(
        registration_date
    )

    status = random.choices(
        STATUSES,
        weights=STATUS_WEIGHTS,
        k=1
    )[0]

    return {
        "customer_id": customer_id,
        "first_name": first_name[:50],
        "last_name": last_name[:50],
        "email": email,
        "phone": phone,
        "gender": gender,
        "date_of_birth": date_of_birth.isoformat(),
        "city": city,
        "state": state,
        "country": "India",
        "registration_date": registration_date.isoformat(),
        "status": status,
        "updated_at": updated_at.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    }


# ==================================================
# 8. GENERATE AND WRITE CUSTOMER DATASET
# ==================================================

def generate_customers():

    start_time = time.perf_counter()

    status_counts = Counter()
    gender_counts = Counter()
    state_counts = Counter()

    print("=" * 60)
    print("CUSTOMER DATASET GENERATION")
    print("=" * 60)

    print(f"Target records : {TOTAL_CUSTOMERS:,}")
    print(f"Output file    : {OUTPUT_FILE}")
    print(f"Random seed    : {RANDOM_SEED}")
    print("-" * 60)

    temporary_file = OUTPUT_FILE.with_suffix(".csv.tmp")

    with open(
        temporary_file,
        mode="w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=COLUMNS
        )

        writer.writeheader()

        for customer_id in range(
            1, TOTAL_CUSTOMERS + 1
        ):

            customer = generate_customer(customer_id)

            writer.writerow(customer)

            status_counts[customer["status"]] += 1
            gender_counts[customer["gender"]] += 1
            state_counts[customer["state"]] += 1

            if customer_id % PROGRESS_INTERVAL == 0:

                percentage = (
                    customer_id / TOTAL_CUSTOMERS
                ) * 100

                print(
                    f"Generated: {customer_id:,} / "
                    f"{TOTAL_CUSTOMERS:,} "
                    f"({percentage:.1f}%)"
                )

    temporary_file.replace(OUTPUT_FILE)

    elapsed_time = time.perf_counter() - start_time

    file_size_mb = (
        OUTPUT_FILE.stat().st_size / (1024 ** 2)
    )

    records_per_second = (
        TOTAL_CUSTOMERS / elapsed_time
    )


    # ==================================================
    # 9. GENERATION SUMMARY
    # ==================================================

    print("\n" + "=" * 60)
    print("GENERATION COMPLETED SUCCESSFULLY")
    print("=" * 60)

    print(f"Total records      : {TOTAL_CUSTOMERS:,}")
    print(f"Total columns      : {len(COLUMNS)}")
    print(f"File size          : {file_size_mb:.2f} MB")
    print(f"Execution time     : {elapsed_time:.2f} seconds")
    print(f"Records per second : {records_per_second:,.2f}")
    print(f"Output file        : {OUTPUT_FILE}")

    print("\nCUSTOMER STATUS DISTRIBUTION")
    print("-" * 60)

    for status, count in status_counts.items():

        percentage = count / TOTAL_CUSTOMERS * 100

        print(f"{status:<15}: {count:>10,} ({percentage:.2f}%)")

    print("\nGENDER DISTRIBUTION")
    print("-" * 60)

    for gender, count in gender_counts.items():

        percentage = count / TOTAL_CUSTOMERS * 100

        print(f"{gender:<15}: {count:>10,} ({percentage:.2f}%)")

    print("\nSTATE DISTRIBUTION")
    print("-" * 60)

    for state, count in state_counts.most_common():

        percentage = count / TOTAL_CUSTOMERS * 100

        print(f"{state:<20}: {count:>10,} ({percentage:.2f}%)")

    print("=" * 60)


# ==================================================
# 10. MAIN ENTRY POINT
# ==================================================

if __name__ == "__main__":

    generate_customers()
