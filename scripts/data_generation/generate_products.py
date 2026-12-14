import json
import random
import time

from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP


# ==================================================
# 1. CONFIGURATION
# ==================================================

TOTAL_PRODUCTS = 100_000
RANDOM_SEED = 42
PROGRESS_INTERVAL = 10_000

random.seed(RANDOM_SEED)

START_DATE = datetime(2019, 1, 1)
REFERENCE_DATE = datetime(2026, 12, 1, 23, 59, 59)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_FILE = OUTPUT_DIR / "products.json"
TEMP_FILE = OUTPUT_DIR / "products.json.tmp"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ==================================================
# 2. PRODUCT CATEGORY REFERENCE DATA
# ==================================================

CATEGORIES = {
    "Electronics": {
        "code": "ELE",
        "weight": 20,
        "tax_rates": [18, 28],
        "subcategories": {
            "Smartphones": (
                "MOB", ["Samsung", "Apple", "OnePlus", "Xiaomi"],
                5000, 150000, 120, 350
            ),
            "Laptops": (
                "LAP", ["Dell", "HP", "Lenovo", "Apple", "Asus"],
                20000, 200000, 900, 3500
            ),
            "Headphones": (
                "HDP", ["Sony", "JBL", "boAt", "Bose"],
                299, 40000, 50, 800
            ),
            "Televisions": (
                "TEL", ["Samsung", "LG", "Sony", "TCL"],
                10000, 180000, 3000, 30000
            ),
            "Tablets": (
                "TAB", ["Apple", "Samsung", "Lenovo"],
                8000, 100000, 250, 1000
            )
        }
    },

    "Clothing": {
        "code": "CLO",
        "weight": 18,
        "tax_rates": [5, 12],
        "subcategories": {
            "T-Shirts": (
                "TSH", ["Puma", "Nike", "Allen Solly"],
                199, 3000, 100, 400
            ),
            "Jeans": (
                "JNS", ["Levi's", "Wrangler", "Lee"],
                599, 8000, 300, 900
            ),
            "Shirts": (
                "SHT", ["Allen Solly", "Peter England", "Van Heusen"],
                399, 5000, 150, 500
            ),
            "Jackets": (
                "JKT", ["Puma", "Adidas", "Roadster"],
                999, 8000, 400, 2000
            ),
            "Dresses": (
                "DRS", ["Biba", "W", "Generic"],
                499, 6000, 150, 1000
            )
        }
    },

    "Home & Kitchen": {
        "code": "HKT",
        "weight": 12,
        "tax_rates": [12, 18],
        "subcategories": {
            "Cookware": (
                "CKW", ["Prestige", "Hawkins", "Wonderchef"],
                299, 15000, 300, 8000
            ),
            "Dinnerware": (
                "DIN", ["Borosil", "Cello", "Corelle"],
                199, 10000, 200, 15000
            ),
            "Storage": (
                "STG", ["Milton", "Cello", "Tupperware"],
                99, 5000, 50, 3000
            ),
            "Kitchen Tools": (
                "KTL", ["Prestige", "Pigeon", "Generic"],
                99, 3000, 50, 2000
            )
        }
    },

    "Footwear": {
        "code": "FOO",
        "weight": 10,
        "tax_rates": [5, 12, 18],
        "subcategories": {
            "Running Shoes": (
                "RUN", ["Nike", "Adidas", "Asics", "Skechers"],
                799, 15000, 300, 1500
            ),
            "Casual Shoes": (
                "CAS", ["Puma", "Skechers", "Bata"],
                499, 10000, 300, 1800
            ),
            "Sandals": (
                "SAN", ["Bata", "Relaxo", "Sparx"],
                299, 4000, 200, 1000
            ),
            "Formal Shoes": (
                "FOR", ["Bata", "Red Tape", "Clarks"],
                799, 12000, 400, 2500
            )
        }
    },

    "Beauty & Personal Care": {
        "code": "BPC",
        "weight": 8,
        "tax_rates": [12, 18],
        "subcategories": {
            "Skincare": (
                "SKN", ["Nivea", "Himalaya", "Cetaphil"],
                99, 3000, 20, 1000
            ),
            "Haircare": (
                "HAR", ["Dove", "L'Oreal", "Tresemme"],
                99, 2500, 50, 2000
            ),
            "Cosmetics": (
                "COS", ["Lakme", "Maybelline", "Sugar"],
                149, 5000, 20, 500
            ),
            "Fragrances": (
                "FRG", ["Fogg", "Wild Stone", "Generic"],
                199, 5000, 50, 500
            )
        }
    },

    "Sports & Fitness": {
        "code": "SPT",
        "weight": 7,
        "tax_rates": [12, 18],
        "subcategories": {
            "Dumbbells": (
                "DMB", ["Decathlon", "Kore", "Generic"],
                299, 15000, 500, 40000
            ),
            "Yoga Mats": (
                "YOG", ["Decathlon", "Boldfit", "Generic"],
                149, 3000, 100, 2000
            ),
            "Cricket": (
                "CRI", ["SG", "SS", "Cosco", "Nivia"],
                199, 30000, 100, 5000
            ),
            "Fitness Equipment": (
                "FIT", ["Decathlon", "PowerMax", "Generic"],
                999, 75000, 1000, 100000
            )
        }
    },

    "Home Appliances": {
        "code": "HAP",
        "weight": 6,
        "tax_rates": [18, 28],
        "subcategories": {
            "Refrigerators": (
                "REF", ["LG", "Samsung", "Whirlpool"],
                10000, 150000, 20000, 150000
            ),
            "Washing Machines": (
                "WSH", ["LG", "Samsung", "IFB", "Bosch"],
                10000, 100000, 15000, 100000
            ),
            "Mixer Grinders": (
                "MIX", ["Philips", "Prestige", "Bajaj"],
                999, 15000, 1000, 8000
            ),
            "Air Conditioners": (
                "AIR", ["Voltas", "Daikin", "LG", "Blue Star"],
                20000, 100000, 15000, 100000
            )
        }
    },

    "Books & Stationery": {
        "code": "BKS",
        "weight": 5,
        "tax_rates": [0, 5, 12],
        "subcategories": {
            "Fiction": (
                "FIC", ["Penguin", "HarperCollins", "Rupa"],
                99, 3000, 100, 1500
            ),
            "Non-fiction": (
                "NFC", ["Penguin", "Hachette", "HarperCollins"],
                149, 3000, 100, 2000
            ),
            "Notebooks": (
                "NTB", ["Classmate", "Navneet", "Camlin"],
                20, 1000, 50, 1500
            ),
            "Pens": (
                "PEN", ["Parker", "Cello", "Reynolds"],
                20, 3000, 10, 200
            )
        }
    },

    "Furniture": {
        "code": "FUR",
        "weight": 4,
        "tax_rates": [18],
        "subcategories": {
            "Chairs": (
                "CHR", ["Nilkamal", "Godrej Interio", "Generic"],
                999, 30000, 2000, 25000
            ),
            "Tables": (
                "TBL", ["Godrej Interio", "Nilkamal", "Generic"],
                1999, 50000, 5000, 80000
            ),
            "Beds": (
                "BED", ["Godrej Interio", "Wakefit", "Generic"],
                5000, 100000, 15000, 150000
            ),
            "Sofas": (
                "SOF", ["Wakefit", "Godrej Interio", "Generic"],
                5000, 100000, 15000, 200000
            )
        }
    },

    "Grocery": {
        "code": "GRO",
        "weight": 4,
        "tax_rates": [0, 5, 12],
        "subcategories": {
            "Snacks": (
                "SNK", ["Britannia", "Haldiram's", "Parle"],
                20, 1000, 50, 2000
            ),
            "Beverages": (
                "BEV", ["Tata", "Amul", "Nestle"],
                20, 2000, 100, 5000
            ),
            "Rice": (
                "RIC", ["India Gate", "Daawat", "Fortune"],
                50, 5000, 500, 25000
            ),
            "Cooking Oil": (
                "OIL", ["Fortune", "Saffola", "Dhara"],
                99, 5000, 500, 15000
            )
        }
    },

    "Toys & Games": {
        "code": "TOY",
        "weight": 3,
        "tax_rates": [12, 18],
        "subcategories": {
            "Board Games": (
                "BRD", ["Funskool", "Hasbro", "Mattel"],
                199, 5000, 200, 3000
            ),
            "Puzzles": (
                "PUZ", ["Funskool", "Frank", "Generic"],
                99, 3000, 50, 2000
            ),
            "Action Figures": (
                "ACT", ["Mattel", "Hasbro", "LEGO"],
                199, 15000, 50, 10000
            )
        }
    },

    "Automotive": {
        "code": "AUT",
        "weight": 3,
        "tax_rates": [18, 28],
        "subcategories": {
            "Car Accessories": (
                "CAR", ["Bosch", "3M", "Generic"],
                199, 25000, 100, 30000
            ),
            "Bike Accessories": (
                "BIK", ["Bosch", "Studds", "Generic"],
                99, 15000, 100, 10000
            ),
            "Cleaning Products": (
                "CLN", ["3M", "Formula 1", "Generic"],
                99, 5000, 50, 5000
            )
        }
    }
}


CATEGORY_NAMES = list(CATEGORIES.keys())

CATEGORY_WEIGHTS = [
    CATEGORIES[category]["weight"]
    for category in CATEGORY_NAMES
]

# ==================================================
# 3. GENERATION DISTRIBUTIONS
# ==================================================

PRODUCT_VARIANTS = [
    "Classic",
    "Premium",
    "Essential",
    "Standard",
    "Advanced",
    "Deluxe",
    "Compact",
    "Elite",
    "Select",
    "Pro"
]


MARGIN_SCENARIOS = [
    "Low Margin",
    "Normal Margin",
    "High Margin",
    "Break Even",
    "Loss Making"
]

MARGIN_WEIGHTS = [20, 55, 20, 3, 2]


INVENTORY_SCENARIOS = [
    "Healthy Stock",
    "Low Stock",
    "At Reorder Level",
    "Out of Stock"
]

INVENTORY_WEIGHTS = [70, 15, 10, 5]


RATING_GROUPS = [
    (100, 199),
    (200, 299),
    (300, 399),
    (400, 449),
    (450, 500),
    None
]

RATING_WEIGHTS = [2, 5, 18, 40, 25, 10]


# ==================================================
# 4. HELPER FUNCTIONS
# ==================================================

def random_timestamp(start, end):

    total_seconds = int(
        (end - start).total_seconds()
    )

    return start + timedelta(
        seconds=random.randint(0, total_seconds)
    )


def generate_prices(min_price, max_price):

    # Generate selling price in integer paise
    selling_paise = random.randint(
        min_price * 100,
        max_price * 100
    )

    selling_price = (
        Decimal(selling_paise) / Decimal("100")
    )

    scenario = random.choices(
        MARGIN_SCENARIOS,
        weights=MARGIN_WEIGHTS,
        k=1
    )[0]

    if scenario == "Low Margin":
        margin = random.randint(5, 15)

    elif scenario == "Normal Margin":
        margin = random.randint(15, 35)

    elif scenario == "High Margin":
        margin = random.randint(35, 60)

    elif scenario == "Break Even":
        margin = 0

    else:
        margin = random.randint(-10, -1)

    cost_price = (
        selling_price
        * (
            Decimal("1")
            - Decimal(margin) / Decimal("100")
        )
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    return (
        float(cost_price),
        float(selling_price),
        scenario
    )


def generate_inventory():

    reorder_level = random.randint(5, 100)

    scenario = random.choices(
        INVENTORY_SCENARIOS,
        weights=INVENTORY_WEIGHTS,
        k=1
    )[0]

    if scenario == "Healthy Stock":

        stock_quantity = random.randint(
            reorder_level + 1,
            5000
        )

    elif scenario == "Low Stock":

        stock_quantity = random.randint(
            1,
            reorder_level - 1
        )

    elif scenario == "At Reorder Level":

        stock_quantity = reorder_level

    else:

        stock_quantity = 0

    return stock_quantity, reorder_level, scenario


def generate_rating():

    rating_group = random.choices(
        RATING_GROUPS,
        weights=RATING_WEIGHTS,
        k=1
    )[0]

    if rating_group is None:
        return None

    minimum, maximum = rating_group

    return random.randint(
        minimum,
        maximum
    ) / 100


# ==================================================
# 5. GENERATE INDIVIDUAL PRODUCT
# ==================================================

def generate_product(product_id):

    category = random.choices(
        CATEGORY_NAMES,
        weights=CATEGORY_WEIGHTS,
        k=1
    )[0]

    category_data = CATEGORIES[category]

    subcategory = random.choice(
        list(category_data["subcategories"].keys())
    )

    (
        subcategory_code,
        brands,
        min_price,
        max_price,
        min_weight,
        max_weight
    ) = category_data["subcategories"][subcategory]

    selected_brand = random.choice(brands)

    variant = random.choice(PRODUCT_VARIANTS)

    # Unique synthetic model identifier
    model = f"M{product_id:06d}"

    product_name = (
        f"{selected_brand} {variant} "
        f"{subcategory} {model}"
    )[:200]

    sku = (
        f"{category_data['code']}-"
        f"{subcategory_code}-"
        f"{product_id:06d}"
    )

    description = (
        f"{product_name}. "
        f"Synthetic catalog product belonging to "
        f"the {category} category."
    )

    cost_price, selling_price, margin_scenario = (
        generate_prices(min_price, max_price)
    )

    stock_quantity, reorder_level, inventory_scenario = (
        generate_inventory()
    )

    tax_rate = float(
        random.choice(category_data["tax_rates"])
    )

    # Convert grams into kilograms
    weight_kg = random.randint(
        min_weight,
        max_weight
    ) / 1000

    rating = generate_rating()

    is_active = random.random() < 0.92

    created_at = random_timestamp(
        START_DATE,
        REFERENCE_DATE
    )

    updated_at = random_timestamp(
        created_at,
        REFERENCE_DATE
    )

    # Generate valid optional NULL values

    if random.random() < 0.03:
        description = None

    brand = selected_brand

    if random.random() < 0.05:
        brand = None

    if random.random() < 0.02:
        weight_kg = None

    product = {
        "product_id": product_id,
        "sku": sku,
        "product_name": product_name,
        "description": description,
        "category": category,
        "subcategory": subcategory,
        "brand": brand,
        "cost_price": cost_price,
        "selling_price": selling_price,
        "currency": "INR",
        "stock_quantity": stock_quantity,
        "reorder_level": reorder_level,
        "tax_rate": tax_rate,
        "weight_kg": weight_kg,
        "rating": rating,
        "is_active": is_active,
        "created_at": created_at.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "updated_at": updated_at.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    }

    return product, margin_scenario, inventory_scenario


# ==================================================
# 6. GENERATE PRODUCT DATASET
# ==================================================

def generate_products():

    random.seed(RANDOM_SEED)

    start_time = time.perf_counter()

    category_counts = Counter()
    subcategory_counts = Counter()
    margin_counts = Counter()
    inventory_counts = Counter()
    activity_counts = Counter()
    null_counts = Counter()
    tax_counts = Counter()

    nullable_columns = [
        "description",
        "subcategory",
        "brand",
        "weight_kg",
        "rating"
    ]

    print("=" * 65)
    print("PRODUCT DATA GENERATION STARTED")
    print("=" * 65)

    print(f"Target records: {TOTAL_PRODUCTS:,}")
    print(f"Random seed: {RANDOM_SEED}")
    print(f"Output file: {OUTPUT_FILE}")

    try:

        with TEMP_FILE.open(
            "w",
            encoding="utf-8"
        ) as file:

            # Opening JSON array
            file.write("[\n")

            for product_id in range(
                1,
                TOTAL_PRODUCTS + 1
            ):

                (
                    product,
                    margin_scenario,
                    inventory_scenario
                ) = generate_product(product_id)

                # Add comma before every record except first
                if product_id > 1:
                    file.write(",\n")

                json.dump(
                    product,
                    file,
                    ensure_ascii=False,
                    allow_nan=False,
                    separators=(",", ":")
                )

                # Update distribution counters

                category_counts[
                    product["category"]
                ] += 1

                subcategory_counts[
                    (
                        product["category"],
                        product["subcategory"]
                    )
                ] += 1

                margin_counts[
                    margin_scenario
                ] += 1

                inventory_counts[
                    inventory_scenario
                ] += 1

                activity_counts[
                    product["is_active"]
                ] += 1

                tax_counts[
                    product["tax_rate"]
                ] += 1

                for column in nullable_columns:

                    if product[column] is None:

                        null_counts[column] += 1

                if (
                    product_id % PROGRESS_INTERVAL == 0
                    or product_id == TOTAL_PRODUCTS
                ):

                    progress = (
                        product_id
                        / TOTAL_PRODUCTS
                        * 100
                    )

                    print(
                        f"Generated: {product_id:,} / "
                        f"{TOTAL_PRODUCTS:,} "
                        f"({progress:.2f}%)"
                    )

            # Closing JSON array
            file.write("\n]\n")

        # Replace final file only after successful generation
        TEMP_FILE.replace(OUTPUT_FILE)

    except BaseException:

        # Remove incomplete temporary file
        TEMP_FILE.unlink(missing_ok=True)

        raise

    elapsed_time = time.perf_counter() - start_time

    file_size = (
        OUTPUT_FILE.stat().st_size / 1024**2
    )

    throughput = (
        TOTAL_PRODUCTS / elapsed_time
    )

    # ==================================================
    # 7. GENERATION SUMMARY
    # ==================================================

    print("\n" + "=" * 65)
    print("PRODUCT DATA GENERATION COMPLETED")
    print("=" * 65)

    print(f"Total products: {TOTAL_PRODUCTS:,}")
    print("Total columns: 18")
    print(f"Execution time: {elapsed_time:.2f} seconds")
    print(f"Throughput: {throughput:,.2f} records/second")
    print(f"File size: {file_size:.2f} MiB")
    print(f"Output file: {OUTPUT_FILE}")

    print("\nCATEGORY DISTRIBUTION")
    print("-" * 65)

    for category, count in category_counts.most_common():

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{category:<25} "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print("\nPROFIT MARGIN DISTRIBUTION")
    print("-" * 65)

    for scenario, count in margin_counts.most_common():

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{scenario:<25} "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print("\nINVENTORY DISTRIBUTION")
    print("-" * 65)

    for scenario, count in inventory_counts.most_common():

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{scenario:<25} "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print("\nPRODUCT ACTIVITY DISTRIBUTION")
    print("-" * 65)

    for status, count in activity_counts.most_common():

        label = "Active" if status else "Inactive"

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{label:<25} "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print("\nVALID NULL DISTRIBUTION")
    print("-" * 65)

    for column in nullable_columns:

        count = null_counts[column]

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{column:<25} "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print("\nTAX RATE DISTRIBUTION")
    print("-" * 65)

    for rate, count in sorted(tax_counts.items()):

        percentage = count / TOTAL_PRODUCTS * 100

        print(
            f"{rate:>5.2f}% "
            f"{count:>8,} "
            f"({percentage:>6.2f}%)"
        )

    print(
        "\nUnique category-subcategory combinations:",
        len(subcategory_counts)
    )

    print("=" * 65)


# ==================================================
# 8. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":

    generate_products()