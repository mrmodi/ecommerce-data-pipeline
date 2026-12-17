from psycopg2 import sql

from src.profiling.profiler import (
    get_table_structure,
    get_record_count,
    profile_missing_values,
    profile_duplicates,
    profile_column_distribution,
    profile_multiple_rules,
    profile_normalized_duplicates,
    profile_column_combinations,
    profile_category_conflicts,
    profile_consolidated_issues,
    save_profiling_report
)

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
    "updated_at"
)


DUPLICATE_COLUMNS = (
    "customer_id",
    "email",
    "phone"
)


CATEGORY_COLUMNS = (
    "gender",
    "city",
    "state",
    "country",
    "status"
)

CUSTOMER_NORMALIZATIONS = {

    "customer_id": sql.SQL("""
        CASE
            WHEN pg_input_is_valid(
                s.customer_id, 'bigint'
            )
            THEN s.customer_id::bigint
            ELSE NULL
        END
    """),

    "email": sql.SQL("""
        LOWER(TRIM(s.email))
    """),

    "phone": sql.SQL("""
        REGEXP_REPLACE(
            s.phone,
            '[[:space:]-]',
            '',
            'g'
        )
    """)
}


def get_customer_profiling_rules():

    rules = {

        # Customer ID checks

        "invalid_customer_id": sql.SQL("""
            NOT pg_input_is_valid(
                s.customer_id, 'bigint'
            )
            OR s.customer_id !~ '^[0-9]+$'
        """),

        "non_positive_customer_id": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.customer_id, 'bigint'
                )
                THEN s.customer_id::bigint <= 0
                ELSE FALSE
            END
        """),

        # Name checks

        "placeholder_first_name": sql.SQL("""
            LOWER(TRIM(s.first_name))
            IN ('unknown', 'null', 'none', 'n/a', 'na')
        """),

        "placeholder_last_name": sql.SQL("""
            LOWER(TRIM(s.last_name))
            IN ('unknown', 'null', 'none', 'n/a', 'na')
        """),

        # Contact checks

        "invalid_email_format": sql.SQL("""
            TRIM(s.email) !~
            '^[^[:space:]@]+@[^[:space:]@.]+([.][^[:space:]@.]+)+$'
        """),

        "invalid_phone_format": sql.SQL("""
            TRIM(s.phone) !~ '^[6-9][0-9]{9}$'
        """),

        # Category checks

        "invalid_gender": sql.SQL("""
            LOWER(TRIM(s.gender))
            NOT IN ('male', 'female', 'other')
        """),

        "invalid_country": sql.SQL("""
            LOWER(TRIM(s.country)) <> 'india'
        """),

        "invalid_status": sql.SQL("""
            LOWER(TRIM(s.status))
            NOT IN ('active', 'inactive', 'suspended')
        """),

        # Date and timestamp validity

        "invalid_date_of_birth": sql.SQL("""
            s.date_of_birth !~
                '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            OR NOT pg_input_is_valid(
                s.date_of_birth, 'date'
            )
        """),

        "invalid_registration_date": sql.SQL("""
            s.registration_date !~
                '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            OR NOT pg_input_is_valid(
                s.registration_date, 'date'
            )
        """),

        "invalid_updated_at": sql.SQL("""
            s.updated_at !~
                '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?$'
            OR NOT pg_input_is_valid(
                s.updated_at,
                'timestamp without time zone'
            )
        """),

        # Date range checks

        "future_date_of_birth": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.date_of_birth, 'date'
                )
                THEN s.date_of_birth::date
                     > CURRENT_DATE
                ELSE FALSE
            END
        """),

        "future_registration_date": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.registration_date, 'date'
                )
                THEN s.registration_date::date
                     > CURRENT_DATE
                ELSE FALSE
            END
        """),

        "unusual_customer_age": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.date_of_birth, 'date'
                )
                THEN s.date_of_birth::date
                     < CURRENT_DATE - INTERVAL '120 years'
                ELSE FALSE
            END
        """),

        # Cross-field consistency

        "birth_registration_conflict": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.date_of_birth, 'date'
                )
                AND pg_input_is_valid(
                    s.registration_date, 'date'
                )
                THEN s.date_of_birth::date
                     >= s.registration_date::date
                ELSE FALSE
            END
        """),

        "updated_registration_conflict": sql.SQL("""
            CASE
                WHEN pg_input_is_valid(
                    s.updated_at,
                    'timestamp without time zone'
                )
                AND pg_input_is_valid(
                    s.registration_date, 'date'
                )
                THEN s.updated_at::timestamp
                     < s.registration_date::date
                ELSE FALSE
            END
        """)
    }

    # Whitespace checks for all business columns

    for column in CUSTOMER_COLUMNS:

        rule_name = f"whitespace_{column}"

        rules[rule_name] = sql.SQL("""
            {column} ~ '^[[:space:]]|[[:space:]]$'
        """).format(
            column=sql.Identifier("s", column)
        )

    return rules


def profile_customers(conn, run_id):

    table_name = "customers"

    report = {
        "table_name": table_name,
        "run_id": run_id
    }

    report["table_structure"] = get_table_structure(
        conn,
        table_name
    )

    report["total_records"] = get_record_count(
        conn,
        table_name,
        run_id
    )

    report["missing_values"] = profile_missing_values(
        conn,
        table_name,
        run_id,
        CUSTOMER_COLUMNS
    )

    report["duplicates"] = {}

    for column in DUPLICATE_COLUMNS:

        report["duplicates"][column] = profile_duplicates(
            conn,
            table_name,
            run_id,
            column
        )

    report["category_distributions"] = {}

    for column in CATEGORY_COLUMNS:

        report["category_distributions"][column] = (
            profile_column_distribution(
                conn,
                table_name,
                run_id,
                column
            )
        )

        rules = get_customer_profiling_rules()

        report["advanced_profiling"] = profile_multiple_rules(
                                        conn,
                                        table_name,
                                        run_id,
                                        rules
                                             )

        report["normalized_duplicates"] = {}

    for column, normalization in CUSTOMER_NORMALIZATIONS.items():

        report["normalized_duplicates"][column] = (
        profile_normalized_duplicates(
            conn,
            table_name,
            run_id,
            column,
            normalization
            )
        )


    report["geographical_profiling"] = {
    "city_state_distribution": profile_column_combinations(
        conn,
        table_name,
        run_id,
        ("city", "state")
    ),
    "city_state_conflicts": profile_category_conflicts(
        conn,
        table_name,
        run_id,
        "city",
        "state"
    )
}    

    report["consolidated_profiling"] = (
    profile_consolidated_issues(
        conn,
        table_name,
        run_id,
        rules,
        CUSTOMER_COLUMNS,
        CUSTOMER_NORMALIZATIONS
    )
)

    return report


def generate_customer_profile(conn, run_id):

    report = profile_customers(conn, run_id)

    file_path = save_profiling_report(
        "customers",
        run_id,
        report
    )

    return file_path