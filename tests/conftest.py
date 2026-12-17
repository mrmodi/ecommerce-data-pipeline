import pytest


@pytest.fixture
def customer_record():
    return {
        "customer_id": "1001",
        "first_name": " Rahul ",
        "last_name": "Patel",
        "email": "RAHUL@EXAMPLE.COM",
        "phone": "+91 9876543210",
        "gender": "male",
        "date_of_birth": "1995-05-10",
        "city": "Surat",
        "state": "Gujarat",
        "country": "india",
        "registration_date": "2024-01-01",
        "status": "active",
        "updated_at": "2024-01-02 10:00:00",
    }


@pytest.fixture
def product_record():
    return {
        "product_id": "2001",
        "sku": " sku-2001 ",
        "product_name": " Laptop ",
        "description": "Test product",
        "category": "Electronics",
        "subcategory": "Laptops",
        "brand": "Example",
        "cost_price": "40000.00",
        "selling_price": "50000.00",
        "currency": "inr",
        "stock_quantity": "100",
        "reorder_level": "10",
        "tax_rate": "18",
        "weight_kg": "1.500",
        "rating": "4.50",
        "is_active": "true",
        "created_at": "2024-01-01 10:00:00",
        "updated_at": "2024-01-02 10:00:00",
    }


@pytest.fixture
def order_record():
    return {
        "order_id": "3001",
        "customer_id": "1001",
        "order_date": "2024-02-01 10:00:00",
        "order_status": "delivered",
        "subtotal": "1000.00",
        "discount_amount": "100.00",
        "tax_amount": "162.00",
        "shipping_charge": "50.00",
        "total_amount": "1112.00",
        "currency": "inr",
        "shipping_city": "Surat",
        "shipping_state": "Gujarat",
        "shipping_pincode": "395007",
        "shipped_at": "2024-02-02 10:00:00",
        "delivered_at": "2024-02-04 10:00:00",
        "updated_at": "2024-02-04 12:00:00",
    }


@pytest.fixture
def order_item_record():
    return {
        "item_id": "4001",
        "order_id": "3001",
        "product_id": "2001",
        "quantity": "2",
        "unit_price": "500.00",
        "subtotal": "1000.00",
        "discount_amount": "100.00",
        "tax_rate": "18.00",
        "tax_amount": "162.00",
        "total_amount": "1062.00",
        "created_at": "2024-02-01 10:00:00",
        "updated_at": "2024-02-02 10:00:00",
    }


@pytest.fixture
def payment_record():
    return {
        "payment_id": "5001",
        "order_id": "3001",
        "transaction_id": " txn-5001 ",
        "payment_amount": "1112.00",
        "currency": "inr",
        "payment_method": "upi",
        "payment_status": "success",
        "transaction_type": "payment",
        "payment_gateway": "razorpay",
        "payment_date": "2024-02-01 10:05:00",
        "failure_reason": None,
        "original_payment_id": None,
        "created_at": "2024-02-01 10:05:00",
        "updated_at": "2024-02-01 10:06:00",
    }