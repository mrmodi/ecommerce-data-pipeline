# ==================================================
# SHARED ORDER ITEM GENERATION UTILITIES
# ==================================================

import random

from bisect import bisect_right
from math import gcd


# ==================================================
# 1. SHARED CONFIGURATION
# ==================================================

RANDOM_SEED = 42

TOTAL_ORDERS = 2_000_000
TOTAL_ORDER_ITEMS = 5_000_000


ITEM_COUNT_DISTRIBUTION = {
    1: 600_000,
    2: 500_000,
    3: 400_000,
    4: 300_000,
    5: 200_000
}


QUANTITY_VALUES = [1, 2, 3, 4, 5]
QUANTITY_WEIGHTS = [65, 20, 10, 4, 1]


DISCOUNT_VALUES = [0, 5, 10, 15, 20, 30]
DISCOUNT_WEIGHTS = [40, 20, 20, 10, 7, 3]


PRICE_SCENARIOS = [
    "Same",
    "Lower",
    "Higher"
]

PRICE_WEIGHTS = [70, 20, 10]

MIN_PRICE_ADJUSTMENT = 1
MAX_PRICE_ADJUSTMENT = 15

# ==================================================
# 2. EXACT ITEM COUNT DISTRIBUTION
# ==================================================

ITEM_COUNT_MULTIPLIER = 7919
ITEM_COUNT_OFFSET = 104729


def prepare_item_count_distribution():

    item_counts = []
    cumulative_counts = []

    total_orders = 0
    total_items = 0

    for item_count, order_count in (
        ITEM_COUNT_DISTRIBUTION.items()
    ):

        total_orders += order_count

        total_items += item_count * order_count

        item_counts.append(item_count)

        cumulative_counts.append(total_orders)

    if total_orders != TOTAL_ORDERS:
        raise ValueError(
            "Invalid total order count"
        )

    if total_items != TOTAL_ORDER_ITEMS:
        raise ValueError(
            "Invalid total order item count"
        )

    if gcd(
        ITEM_COUNT_MULTIPLIER,
        TOTAL_ORDERS
    ) != 1:

        raise ValueError(
            "Item count multiplier must be "
            "coprime with total orders"
        )

    return item_counts, cumulative_counts


ITEM_COUNTS, ITEM_COUNT_BOUNDARIES = (
    prepare_item_count_distribution()
)

def get_item_count(order_id):

    if not 1 <= order_id <= TOTAL_ORDERS:
        raise ValueError(
            f"Invalid order ID: {order_id}"
        )

    position = (
        (order_id - 1) * ITEM_COUNT_MULTIPLIER
        + ITEM_COUNT_OFFSET
    ) % TOTAL_ORDERS

    index = bisect_right(
        ITEM_COUNT_BOUNDARIES,
        position
    )

    return ITEM_COUNTS[index]

# ==================================================
# 3. DETERMINISTIC ITEM INPUT GENERATION
# ==================================================

def generate_item_inputs(
    order_id,
    order_date,
    products,
    product_creation_dates
):

    rng = random.Random(
        RANDOM_SEED + order_id
    )

    item_count = get_item_count(order_id)

    eligible_count = bisect_right(
        product_creation_dates,
        order_date
    )

    if eligible_count == 0:
        raise ValueError(
            f"No eligible products for order {order_id}"
        )

    items = []

    for _ in range(item_count):

        product_index = rng.randrange(
            eligible_count
        )

        product = products[product_index]

        quantity = rng.choices(
            QUANTITY_VALUES,
            weights=QUANTITY_WEIGHTS,
            k=1
        )[0]

        discount_percentage = rng.choices(
            DISCOUNT_VALUES,
            weights=DISCOUNT_WEIGHTS,
            k=1
        )[0]

        price_scenario = rng.choices(
            PRICE_SCENARIOS,
            weights=PRICE_WEIGHTS,
            k=1
        )[0]

        unit_price_paise = product[
            "selling_price_paise"
        ]

        if price_scenario != "Same":

            adjustment = rng.randint(
                MIN_PRICE_ADJUSTMENT,
                MAX_PRICE_ADJUSTMENT
            )

            if price_scenario == "Lower":

                price_factor = 100 - adjustment

            else:

                price_factor = 100 + adjustment

            unit_price_paise = (
                unit_price_paise * price_factor + 50
            ) // 100

        items.append({
            "product_id": product["product_id"],
            "quantity": quantity,
            "unit_price_paise": unit_price_paise,
            "discount_percentage": discount_percentage,
            "tax_rate_basis_points": product[
                "tax_rate_basis_points"
            ]
        })

    return items

# ==================================================
# 4. FINANCIAL CALCULATION FUNCTIONS
# ==================================================

def round_half_up(numerator, denominator):

    if numerator < 0:
        raise ValueError(
            "Numerator must be non-negative"
        )

    if denominator <= 0:
        raise ValueError(
            "Denominator must be positive"
        )

    return (
        numerator + denominator // 2
    ) // denominator

def calculate_item_financials(item):

    quantity = item["quantity"]

    unit_price_paise = item[
        "unit_price_paise"
    ]

    discount_percentage = item[
        "discount_percentage"
    ]

    tax_rate_basis_points = item[
        "tax_rate_basis_points"
    ]

    # Calculate item subtotal

    subtotal_paise = (
        quantity * unit_price_paise
    )

    # Calculate discount amount

    discount_paise = round_half_up(
        subtotal_paise * discount_percentage,
        100
    )

    # Calculate taxable amount

    taxable_amount_paise = (
        subtotal_paise - discount_paise
    )

    # Calculate tax amount

    tax_paise = round_half_up(
        taxable_amount_paise * tax_rate_basis_points,
        10000
    )

    # Calculate final item total

    total_paise = (
        taxable_amount_paise + tax_paise
    )

    return {
        **item,
        "subtotal_paise": subtotal_paise,
        "discount_amount_paise": discount_paise,
        "taxable_amount_paise": taxable_amount_paise,
        "tax_amount_paise": tax_paise,
        "total_amount_paise": total_paise
    }

def generate_order_items(
    order_id,
    order_date,
    products,
    product_creation_dates
):

    item_inputs = generate_item_inputs(
        order_id,
        order_date,
        products,
        product_creation_dates
    )

    items = [
        calculate_item_financials(item)
        for item in item_inputs
    ]

    return items