import json
import re
import time
import sys

from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from pprint import pprint

from generate_products import CATEGORIES


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = PROJECT_ROOT / "data" / "raw" / "products.json"

EXPECTED_RECORDS = 100_000

START_DATE = datetime(2019, 1, 1)
REFERENCE_DATE = datetime(2026, 12, 1, 23, 59, 59)

DISTRIBUTION_TOLERANCE = 1.0

EXPECTED_COLUMNS = [
    "product_id",
    "sku",
    "product_name",
    "description",
    "category",
    "subcategory",
    "brand",
    "cost_price",
    "selling_price",
    "currency",
    "stock_quantity",
    "reorder_level",
    "tax_rate",
    "weight_kg",
    "rating",
    "is_active",
    "created_at",
    "updated_at"
]

NULLABLE_COLUMNS = {
    "description",
    "subcategory",
    "brand",
    "weight_kg",
    "rating"
}

INTEGER_COLUMNS = {
    "product_id",
    "stock_quantity",
    "reorder_level"
}

NUMERIC_COLUMNS = {
    "cost_price",
    "selling_price",
    "tax_rate",
    "weight_kg",
    "rating"
}

TEXT_LIMITS = {
    "sku": 50,
    "product_name": 200,
    "category": 100,
    "subcategory": 100,
    "brand": 100,
    "currency": 3
}

results = []


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def print_section(number, title):

    print("\n" + "=" * 70)
    print(f"{number}. {title}")
    print("=" * 70)


def check(name, violations):

    passed = violations == 0

    results.append(passed)

    status = "PASS" if passed else "FAIL"

    print(
        f"{status} | {name}: "
        f"{violations:,} violations"
    )


def is_number(value):

    return (
        type(value) in (int, Decimal)
        and Decimal(value).is_finite()
    )


def valid_decimal_scale(value, places):

    if not is_number(value):
        return False

    decimal_value = Decimal(value)

    return decimal_value == decimal_value.quantize(
        Decimal(1).scaleb(-places)
    )


def parse_timestamp(value):

    if not isinstance(value, str):
        raise ValueError("Invalid timestamp data type")

    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}",
        value
    ):
        raise ValueError("Invalid timestamp format")

    return datetime.strptime(
        value,
        "%Y-%m-%d %H:%M:%S"
    )


def validate_json_keys(pairs):

    obj = {}

    for key, value in pairs:

        if key in obj:
            raise ValueError(
                f"Duplicate JSON key: {key}"
            )

        obj[key] = value

    return obj


def reject_invalid_constant(value):

    raise ValueError(
        f"Invalid JSON constant: {value}"
    )


def verify_distribution(
    name,
    actual_counts,
    expected_percentages,
    total_records
):

    print(f"\n{name}")
    print("-" * 70)

    violations = 0

    for key, expected in expected_percentages.items():

        count = actual_counts[key]

        actual = count / total_records * 100

        difference = abs(actual - expected)

        if difference > DISTRIBUTION_TOLERANCE:
            violations += 1

        print(
            f"{str(key):25} "
            f"{count:>8,} | "
            f"Actual: {actual:>6.2f}% | "
            f"Target: {expected:>6.2f}%"
        )

    unexpected_keys = (
        set(actual_counts)
        - set(expected_percentages)
    )

    violations += len(unexpected_keys)

    check(name, violations)


# ==================================================
# 3. MAIN VERIFICATION FUNCTION
# ==================================================

def verify_products():

    results.clear()

    start_time = time.perf_counter()

    # ==============================================
    # VERIFICATION 1: FILE LOADING
    # ==============================================

    print_section(
        1,
        "FILE LOADING AND SAMPLE INSPECTION"
    )

    print(f"Input file: {INPUT_FILE}")

    with INPUT_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        products = json.load(
            file,
            parse_float=Decimal,
            object_pairs_hook=validate_json_keys,
            parse_constant=reject_invalid_constant
        )

    if (
        not isinstance(products, list)
        or not products
        or any(
            not isinstance(product, dict)
            for product in products
        )
    ):
        raise ValueError(
            "Expected a nonempty JSON array of objects"
        )

    check("Valid JSON structure", 0)

    total_records = len(products)

    print(f"Root data type: {type(products).__name__}")
    print(f"Record data type: {type(products[0]).__name__}")
    print(f"Total records: {total_records:,}")
    print(f"Columns in first record: {len(products[0])}")

    print("\nFIRST PRODUCT")
    print("-" * 70)

    pprint(products[0], sort_dicts=False)

    print("\nLAST PRODUCT")
    print("-" * 70)

    pprint(products[-1], sort_dicts=False)


    # ==============================================
    # VERIFICATION 2: COUNT AND UNIQUENESS
    # ==============================================

    print_section(
        2,
        "RECORD COUNT, UNIQUENESS AND COMPLETENESS"
    )

    check(
        "Expected record count",
        abs(total_records - EXPECTED_RECORDS)
    )

    for column in ["product_id", "sku"]:

        values = [
            json.dumps(
                product.get(column),
                sort_keys=True,
                default=str
            )
            for product in products
        ]

        unique_values = len(set(values))

        duplicate_values = (
            total_records - unique_values
        )

        print(
            f"Unique {column}: {unique_values:,}"
        )

        check(
            f"Duplicate {column}",
            duplicate_values
        )

    actual_ids = {
        product["product_id"]
        for product in products
        if type(product.get("product_id")) is int
    }

    expected_ids = set(
        range(1, EXPECTED_RECORDS + 1)
    )

    check(
        "Sequential product ID coverage",
        len(expected_ids ^ actual_ids)
    )

    if actual_ids:

        print(f"Minimum product ID: {min(actual_ids):,}")
        print(f"Maximum product ID: {max(actual_ids):,}")

    unique_records = len({
        json.dumps(
            product,
            sort_keys=True,
            default=str
        )
        for product in products
    })

    check(
        "Duplicate complete records",
        total_records - unique_records
    )

    mandatory_nulls = sum(
        product.get(column) is None
        for product in products
        for column in EXPECTED_COLUMNS
        if column not in NULLABLE_COLUMNS
    )

    check(
        "Missing mandatory values",
        mandatory_nulls
    )


    # ==============================================
    # VERIFICATION 3: STRUCTURE AND DATA TYPES
    # ==============================================

    print_section(
        3,
        "COLUMN STRUCTURE AND JSON DATA TYPES"
    )

    invalid_structures = sum(
        set(product) != set(EXPECTED_COLUMNS)
        for product in products
    )

    check(
        "Exact 18-column structure",
        invalid_structures
    )

    errors = Counter()

    category_counts = Counter()
    subcategory_counts = Counter()
    activity_counts = Counter()
    null_counts = Counter()
    tax_counts = Counter()
    inventory_counts = Counter()
    margin_counts = Counter()
    rating_counts = Counter()

    selling_prices = []
    cost_prices = []
    stock_quantities = []
    valid_ratings = []

    for product in products:

        # ------------------------------------------
        # JSON DATA TYPE VALIDATION
        # ------------------------------------------

        for column in EXPECTED_COLUMNS:

            value = product.get(column)

            if (
                value is None
                and column in NULLABLE_COLUMNS
            ):

                null_counts[column] += 1

                continue

            if column in INTEGER_COLUMNS:

                valid = type(value) is int

            elif column in NUMERIC_COLUMNS:

                valid = is_number(value)

            elif column == "is_active":

                valid = type(value) is bool

            else:

                valid = isinstance(value, str)

            if not valid:

                errors[f"JSON type: {column}"] += 1


        # ------------------------------------------
        # TEXT LENGTH AND EMPTY STRING VALIDATION
        # ------------------------------------------

        for column, limit in TEXT_LIMITS.items():

            value = product.get(column)

            if value is not None:

                if (
                    not isinstance(value, str)
                    or not value.strip()
                    or len(value) > limit
                ):

                    errors[
                        f"Text length/blank: {column}"
                    ] += 1


        # ------------------------------------------
        # CATEGORY AND SKU VALIDATION
        # ------------------------------------------

        product_id = product.get("product_id")
        category = product.get("category")
        subcategory = product.get("subcategory")
        brand = product.get("brand")

        if (
            type(product_id) is not int
            or not 1 <= product_id <= EXPECTED_RECORDS
        ):

            errors["Product ID range"] += 1

        category_data = (
            CATEGORIES.get(category)
            if isinstance(category, str)
            else None
        )

        subcategory_data = (
            category_data["subcategories"].get(subcategory)
            if category_data
            and isinstance(subcategory, str)
            else None
        )

        if not category_data or not subcategory_data:

            errors["Category/subcategory mapping"] += 1

        else:

            category_counts[category] += 1

            subcategory_counts[
                (category, subcategory)
            ] += 1

            (
                subcategory_code,
                allowed_brands,
                min_price,
                max_price,
                min_weight,
                max_weight
            ) = subcategory_data

            if (
                brand is not None
                and brand not in allowed_brands
            ):

                errors["Brand mapping"] += 1

            if type(product_id) is int:

                expected_sku = (
                    f"{category_data['code']}-"
                    f"{subcategory_code}-"
                    f"{product_id:06d}"
                )

                if product.get("sku") != expected_sku:

                    errors["SKU format/mapping"] += 1

            else:

                errors["SKU format/mapping"] += 1

            selling_price = product.get("selling_price")

            if (
                not is_number(selling_price)
                or not min_price <= selling_price <= max_price
            ):

                errors["Category price range"] += 1

            weight = product.get("weight_kg")

            if weight is not None:

                minimum_kg = Decimal(min_weight) / 1000
                maximum_kg = Decimal(max_weight) / 1000

                if (
                    not is_number(weight)
                    or not minimum_kg <= weight <= maximum_kg
                ):

                    errors["Category weight range"] += 1

            tax_rate = product.get("tax_rate")

            if (
                not is_number(tax_rate)
                or tax_rate not in category_data["tax_rates"]
            ):

                errors["Category tax mapping"] += 1


        # ------------------------------------------
        # FINANCIAL VALIDATION
        # ------------------------------------------

        cost_price = product.get("cost_price")
        selling_price = product.get("selling_price")
        tax_rate = product.get("tax_rate")

        if (
            not valid_decimal_scale(cost_price, 2)
            or not 0 <= cost_price < 10**10
        ):

            errors["Cost price validity"] += 1

        else:

            cost_prices.append(cost_price)

        if (
            not valid_decimal_scale(selling_price, 2)
            or not 0 < selling_price < 10**10
        ):

            errors["Selling price validity"] += 1

        else:

            selling_prices.append(selling_price)

        if product.get("currency") != "INR":

            errors["Currency validity"] += 1

        if (
            not valid_decimal_scale(tax_rate, 2)
            or not 0 <= tax_rate <= 100
        ):

            errors["Tax rate validity"] += 1

        else:

            tax_counts[tax_rate] += 1


        # ------------------------------------------
        # PROFIT MARGIN VALIDATION
        # ------------------------------------------

        if (
            is_number(cost_price)
            and is_number(selling_price)
            and selling_price > 0
        ):

            profit_margin = (
                (Decimal(selling_price) - Decimal(cost_price))
                / Decimal(selling_price)
            ) * 100

            rounding_tolerance = (
                Decimal("0.005")
                / Decimal(selling_price)
            ) * 100

            if cost_price == selling_price:

                margin_counts["Break Even"] += 1

            elif cost_price > selling_price:

                margin_counts["Loss Making"] += 1

                if not (
                    -10 - rounding_tolerance
                    <= profit_margin
                    <= -1 + rounding_tolerance
                ):

                    errors["Profit margin range"] += 1

            else:

                margin_counts["Profitable"] += 1

                if not (
                    5 - rounding_tolerance
                    <= profit_margin
                    <= 60 + rounding_tolerance
                ):

                    errors["Profit margin range"] += 1


        # ------------------------------------------
        # INVENTORY VALIDATION
        # ------------------------------------------

        stock_quantity = product.get("stock_quantity")
        reorder_level = product.get("reorder_level")

        if (
            type(stock_quantity) is not int
            or type(reorder_level) is not int
            or not 0 <= stock_quantity <= 5000
            or not 5 <= reorder_level <= 100
        ):

            errors["Inventory range"] += 1

        else:

            stock_quantities.append(stock_quantity)

            if stock_quantity == 0:

                inventory_counts["Out of Stock"] += 1

            elif stock_quantity < reorder_level:

                inventory_counts["Low Stock"] += 1

            elif stock_quantity == reorder_level:

                inventory_counts["At Reorder Level"] += 1

            else:

                inventory_counts["Healthy Stock"] += 1


        # ------------------------------------------
        # WEIGHT VALIDATION
        # ------------------------------------------

        weight = product.get("weight_kg")

        if weight is not None:

            if (
                not valid_decimal_scale(weight, 3)
                or not 0 < weight < 10**7
            ):

                errors["Weight validity"] += 1


        # ------------------------------------------
        # RATING VALIDATION
        # ------------------------------------------

        rating = product.get("rating")

        if rating is None:

            rating_counts["NULL"] += 1

        elif (
            not valid_decimal_scale(rating, 2)
            or not 1 <= rating <= 5
        ):

            errors["Rating validity"] += 1

        else:

            valid_ratings.append(rating)

            if rating < 2:

                rating_counts["1.00-1.99"] += 1

            elif rating < 3:

                rating_counts["2.00-2.99"] += 1

            elif rating < 4:

                rating_counts["3.00-3.99"] += 1

            elif rating < Decimal("4.5"):

                rating_counts["4.00-4.49"] += 1

            else:

                rating_counts["4.50-5.00"] += 1


        # ------------------------------------------
        # PRODUCT ACTIVITY VALIDATION
        # ------------------------------------------

        is_active = product.get("is_active")

        if type(is_active) is bool:

            if is_active:

                activity_counts["Active"] += 1

            else:

                activity_counts["Inactive"] += 1


        # ------------------------------------------
        # TIMESTAMP VALIDATION
        # ------------------------------------------

        try:

            created_at = parse_timestamp(
                product.get("created_at")
            )

            updated_at = parse_timestamp(
                product.get("updated_at")
            )

            if not (
                START_DATE
                <= created_at
                <= updated_at
                <= REFERENCE_DATE
            ):

                errors["Timestamp chronology/range"] += 1

        except (ValueError, TypeError):

            errors["Timestamp format"] += 1


    # ==============================================
    # DISPLAY DATA TYPE VALIDATION RESULTS
    # ==============================================

    for column in EXPECTED_COLUMNS:

        check(
            f"JSON type: {column}",
            errors[f"JSON type: {column}"]
        )

    for column in TEXT_LIMITS:

        check(
            f"Text length/blank: {column}",
            errors[f"Text length/blank: {column}"]
        )


    # ==============================================
    # VERIFICATION 4: CATALOG RELATIONSHIPS
    # ==============================================

    print_section(
        4,
        "CATEGORY, SUBCATEGORY, BRAND AND SKU"
    )

    for rule in [
        "Product ID range",
        "Category/subcategory mapping",
        "Brand mapping",
        "SKU format/mapping"
    ]:

        check(rule, errors[rule])

    check(
        "All 12 categories available",
        len(set(CATEGORIES) ^ set(category_counts))
    )

    expected_combinations = {
        (category, subcategory)
        for category, config in CATEGORIES.items()
        for subcategory in config["subcategories"]
    }

    check(
        "All category-subcategory combinations",
        len(
            expected_combinations
            ^ set(subcategory_counts)
        )
    )

    print(
        f"Unique categories: "
        f"{len(category_counts)}"
    )

    print(
        f"Unique category-subcategory combinations: "
        f"{len(subcategory_counts)}"
    )


    # ==============================================
    # VERIFICATION 5: FINANCIAL RESULTS
    # ==============================================

    print_section(
        5,
        "PRICE, PROFIT MARGIN AND TAX VALIDATION"
    )

    for rule in [
        "Cost price validity",
        "Selling price validity",
        "Category price range",
        "Currency validity",
        "Tax rate validity",
        "Category tax mapping",
        "Profit margin range"
    ]:

        check(rule, errors[rule])

    if selling_prices:

        print("\nSELLING PRICE STATISTICS")
        print("-" * 70)

        print(
            f"Minimum selling price: "
            f"INR {min(selling_prices):,.2f}"
        )

        print(
            f"Maximum selling price: "
            f"INR {max(selling_prices):,.2f}"
        )

        print(
            f"Average selling price: "
            f"INR {sum(selling_prices) / len(selling_prices):,.2f}"
        )

    if cost_prices:

        print("\nCOST PRICE STATISTICS")
        print("-" * 70)

        print(
            f"Minimum cost price: "
            f"INR {min(cost_prices):,.2f}"
        )

        print(
            f"Maximum cost price: "
            f"INR {max(cost_prices):,.2f}"
        )

        print(
            f"Average cost price: "
            f"INR {sum(cost_prices) / len(cost_prices):,.2f}"
        )


    # ==============================================
    # VERIFICATION 6: INVENTORY AND PRODUCT ATTRIBUTES
    # ==============================================

    print_section(
        6,
        "INVENTORY, WEIGHT, RATING AND ACTIVITY"
    )

    for rule in [
        "Inventory range",
        "Weight validity",
        "Category weight range",
        "Rating validity"
    ]:

        check(rule, errors[rule])

    products_requiring_reorder = (
        inventory_counts["Low Stock"]
        + inventory_counts["At Reorder Level"]
        + inventory_counts["Out of Stock"]
    )

    print(
        f"\nProducts requiring replenishment: "
        f"{products_requiring_reorder:,}"
    )

    print(
        f"Replenishment percentage: "
        f"{products_requiring_reorder / total_records * 100:.2f}%"
    )

    if stock_quantities:

        print("\nINVENTORY STATISTICS")
        print("-" * 70)

        print(
            f"Minimum stock: "
            f"{min(stock_quantities):,}"
        )

        print(
            f"Maximum stock: "
            f"{max(stock_quantities):,}"
        )

        print(
            f"Average stock: "
            f"{sum(stock_quantities) / len(stock_quantities):,.2f}"
        )

        print(
            f"Total inventory units: "
            f"{sum(stock_quantities):,}"
        )

    if valid_ratings:

        print("\nRATING STATISTICS")
        print("-" * 70)

        print(
            f"Minimum rating: "
            f"{min(valid_ratings):.2f}"
        )

        print(
            f"Maximum rating: "
            f"{max(valid_ratings):.2f}"
        )

        print(
            f"Average rating: "
            f"{sum(valid_ratings) / len(valid_ratings):.2f}"
        )

        print(
            f"Rated products: "
            f"{len(valid_ratings):,}"
        )


    # ==============================================
    # VERIFICATION 7: TIMESTAMPS
    # ==============================================

    print_section(
        7,
        "TIMESTAMP VALIDATION"
    )

    check(
        "Timestamp format",
        errors["Timestamp format"]
    )

    check(
        "Timestamp chronology and date range",
        errors["Timestamp chronology/range"]
    )


    # ==============================================
    # VERIFICATION 8: DISTRIBUTIONS
    # ==============================================

    print_section(
        8,
        "DISTRIBUTION AND PERFORMANCE VERIFICATION"
    )

    expected_category_distribution = {
        category: config["weight"]
        for category, config in CATEGORIES.items()
    }

    verify_distribution(
        "CATEGORY DISTRIBUTION",
        category_counts,
        expected_category_distribution,
        total_records
    )

    verify_distribution(
        "PROFIT MARGIN DISTRIBUTION",
        margin_counts,
        {
            "Profitable": 95,
            "Break Even": 3,
            "Loss Making": 2
        },
        total_records
    )

    verify_distribution(
        "INVENTORY DISTRIBUTION",
        inventory_counts,
        {
            "Healthy Stock": 70,
            "Low Stock": 15,
            "At Reorder Level": 10,
            "Out of Stock": 5
        },
        total_records
    )

    verify_distribution(
        "PRODUCT ACTIVITY DISTRIBUTION",
        activity_counts,
        {
            "Active": 92,
            "Inactive": 8
        },
        total_records
    )

    verify_distribution(
        "RATING DISTRIBUTION",
        rating_counts,
        {
            "1.00-1.99": 2,
            "2.00-2.99": 5,
            "3.00-3.99": 18,
            "4.00-4.49": 40,
            "4.50-5.00": 25,
            "NULL": 10
        },
        total_records
    )


    # ----------------------------------------------
    # NULL DISTRIBUTION
    # ----------------------------------------------

    print("\nVALID NULL DISTRIBUTION")
    print("-" * 70)

    expected_null_percentages = {
        "description": 3,
        "subcategory": 0,
        "brand": 5,
        "weight_kg": 2,
        "rating": 10
    }

    for column, expected in expected_null_percentages.items():

        count = null_counts[column]

        actual = count / total_records * 100

        difference = abs(actual - expected)

        print(
            f"{column:20} "
            f"{count:>8,} | "
            f"Actual: {actual:>6.2f}% | "
            f"Target: {expected:>6.2f}%"
        )

        if expected == 0:

            violations = int(count != 0)

        else:

            violations = int(
                difference > DISTRIBUTION_TOLERANCE
            )

        check(
            f"NULL distribution: {column}",
            violations
        )

    print(
        f"\nTotal valid NULL field values: "
        f"{sum(null_counts.values()):,}"
    )


    # ----------------------------------------------
    # TAX RATE DISTRIBUTION
    # ----------------------------------------------

    print("\nTAX RATE DISTRIBUTION")
    print("-" * 70)

    for tax_rate, count in sorted(tax_counts.items()):

        percentage = count / total_records * 100

        print(
            f"{tax_rate:>6.2f}% "
            f"{count:>10,} "
            f"({percentage:>6.2f}%)"
        )


    # ==============================================
    # 4. FINAL VERIFICATION SUMMARY
    # ==============================================

    elapsed_time = time.perf_counter() - start_time

    file_size = INPUT_FILE.stat().st_size / 1024**2

    throughput = total_records / elapsed_time

    total_checks = len(results)
    passed_checks = sum(results)
    failed_checks = total_checks - passed_checks

    verification_score = (
        passed_checks / total_checks
    ) * 100

    print("\n" + "=" * 70)
    print("FINAL PRODUCT DATASET VERIFICATION SUMMARY")
    print("=" * 70)

    print(f"Total products: {total_records:,}")
    print(f"Expected columns: {len(EXPECTED_COLUMNS)}")
    print(f"Unique categories: {len(category_counts)}")

    print(
        f"Category-subcategory combinations: "
        f"{len(subcategory_counts)}"
    )

    print(f"File size: {file_size:.2f} MiB")
    print(f"Verification time: {elapsed_time:.2f} seconds")
    print(f"Verification throughput: {throughput:,.2f} records/second")

    print("-" * 70)

    print(f"Total checks: {total_checks}")
    print(f"Passed checks: {passed_checks}")
    print(f"Failed checks: {failed_checks}")
    print(f"Verification score: {verification_score:.2f}%")

    print("-" * 70)

    if failed_checks == 0:

        print("FINAL STATUS: PASS")
        print("All product dataset verification checks passed.")

    else:

        print("FINAL STATUS: FAIL")
        print("Review the failed validation checks.")

    print("=" * 70)

    return failed_checks == 0


# ==================================================
# 5. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":

    try:

        success = verify_products()

        sys.exit(0 if success else 1)

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError
    ) as error:

        print("\n" + "=" * 70)
        print("PRODUCT DATASET VERIFICATION FAILED")
        print("=" * 70)

        print(f"Error: {error}")

        sys.exit(1)