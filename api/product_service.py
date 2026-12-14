
import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PRODUCTS_FILE = (
    PROJECT_ROOT / "data" / "raw" / "products.json"
)

EXPECTED_PRODUCT_COUNT = 100_000


class ProductService:

    def __init__(self):
        self.products: list[Any] = []
        self.is_loaded = False

    def load_products(self) -> None:

        if not PRODUCTS_FILE.is_file():
            raise FileNotFoundError(
                f"Product source file not found: {PRODUCTS_FILE}"
            )

        with PRODUCTS_FILE.open(
            "r", encoding="utf-8"
        ) as source:
            products = json.load(source)

        if not isinstance(products, list):
            raise ValueError(
                "Product source must contain a JSON array."
            )

        if len(products) != EXPECTED_PRODUCT_COUNT:
            raise ValueError(
                "Unexpected product source record count."
            )

        self.products = products
        self.is_loaded = True

    def get_total_records(self) -> int:
        return len(self.products)

    def get_products(
        self,
        offset: int = 0,
        limit: int = 10
    ) -> list[Any]:

        if not self.is_loaded:
            raise RuntimeError(
                "Product dataset has not been loaded."
            )

        return self.products[offset:offset + limit]

    def get_total_pages(self, limit: int) -> int:

        if limit < 1 or limit > 1000:
            raise ValueError(
                "Limit must be between 1 and 1000."
            )

        total_records = self.get_total_records()

        return (total_records + limit - 1) // limit

    def get_paginated_products(
        self,
        page: int = 1,
        limit: int = 1000
    ) -> dict[str, Any]:

        if not self.is_loaded:
            raise RuntimeError(
                "Product dataset has not been loaded."
            )

        if page < 1:
            raise ValueError(
                "Page must be greater than or equal to 1."
            )

        total_records = self.get_total_records()
        total_pages = self.get_total_pages(limit)

        if page > total_pages:
            raise IndexError(
                "Requested page does not exist."
            )

        offset = (page - 1) * limit

        products = self.get_products(
            offset=offset,
            limit=limit
        )

        return {
            "page": page,
            "limit": limit,
            "total_records": total_records,
            "total_pages": total_pages,
            "returned_records": len(products),
            "has_next": page < total_pages,
            "has_previous": page > 1,
            "data": products
        }

    def clear_products(self) -> None:
        self.products.clear()
        self.is_loaded = False


product_service = ProductService()
