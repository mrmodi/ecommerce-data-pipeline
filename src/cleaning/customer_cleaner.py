
from datetime import date

from src.cleaning.cleaning_engine import RecordCleaner


def clean_customer(record):

    cleaner = RecordCleaner(record)

    cleaner.integer("customer_id")

    cleaner.text("first_name", 50)

    cleaner.text(
        "last_name", 50, required=False
    )

    cleaner.email("email")

    cleaner.phone("phone")

    cleaner.category(
        "gender",
        ("Male", "Female", "Other"),
        required=False
    )

    birth_date = cleaner.date(
        "date_of_birth",
        required=False
    )

    cleaner.text("city", 100, required=False)

    cleaner.text("state", 100, required=False)

    cleaner.category(
        "country",
        ("India",),
        required=False
    )

    registration_date = cleaner.date(
        "registration_date"
    )

    cleaner.category(
        "status",
        ("Active", "Inactive", "Suspended")
    )

    updated_at = cleaner.timestamp("updated_at")

    if birth_date is not None:

        if birth_date > date.today():

            cleaner.reject(
                "date_of_birth",
                "Birth date is in the future"
            )

    if registration_date is not None:

        if registration_date > date.today():

            cleaner.reject(
                "registration_date",
                "Registration date is in the future"
            )

    if (
        birth_date is not None
        and registration_date is not None
        and birth_date > registration_date
    ):

        cleaner.reject(
            "date_of_birth",
            "Birth date is after registration date"
        )

    if (
        updated_at is not None
        and registration_date is not None
        and updated_at.date() < registration_date
    ):

        cleaner.reject(
            "updated_at",
            "Update date is before registration date"
        )

    for field in ("first_name", "last_name"):

        value = cleaner.cleaned.get(field)

        if value and value.casefold() in (
            "unknown", "null", "none", "n/a", "na"
        ):

            cleaner.reject(
                field,
                "Placeholder customer name"
            )

    return cleaner.result()
