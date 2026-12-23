"""Generate a 50-table, 5000-rows-per-table, 15-columns-per-table automobile
spare-parts sample dataset (SQLite database + CSV files).

Every table has exactly 15 columns (including `id`) and exactly --rows rows.
Foreign keys point to real `id` values (1..rows) of the parent table.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/generate_dataset.py
    .venv/Scripts/python.exe scripts/generate_dataset.py --rows 5000 --seed 42
    .venv/Scripts/python.exe scripts/generate_dataset.py --rows 100 --output tmp_dataset

Outputs (default: <repo>/dataset/):
    automobile_parts_dataset.db      SQLite database with 50 tables
    csv/<table>.csv                  one CSV per table
    data_dictionary.md               tables, columns, types and foreign keys
    README.md                        dataset overview
"""
from __future__ import annotations

import argparse
import csv
import random
import shutil
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

TABLE_COUNT = 50
COLUMN_COUNT = 15

# ---------------------------------------------------------------------------
# Reference lists (realistic automobile spare-parts domain values)
# ---------------------------------------------------------------------------
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Rohan", "Rahul", "Amit", "Sumit", "Karan", "Nikhil", "Rajesh", "Suresh", "Manoj", "Deepak",
    "Priya", "Ananya", "Aadhya", "Diya", "Isha", "Kavya", "Neha", "Pooja", "Sneha", "Ritu",
    "Vidhi", "Meera", "Tanvi", "Nisha", "Shreya", "Anjali", "Komal", "Swati", "Rekha", "Pallavi",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Patel", "Singh", "Yadav", "Kumar", "Reddy", "Nair", "Iyer",
    "Joshi", "Deshmukh", "Kulkarni", "Chauhan", "Rathore", "Mehta", "Shah", "Agarwal", "Mishra", "Pandey",
    "Sahu", "Netam", "Soni", "Tiwari", "Dubey", "Bhat", "Naidu", "Rao", "Pawar", "Jain",
]
CITIES = [
    ("Mumbai", "Maharashtra"), ("Pune", "Maharashtra"), ("Nagpur", "Maharashtra"), ("Nashik", "Maharashtra"),
    ("Delhi", "Delhi"), ("New Delhi", "Delhi"), ("Bengaluru", "Karnataka"), ("Mysuru", "Karnataka"),
    ("Hyderabad", "Telangana"), ("Chennai", "Tamil Nadu"), ("Coimbatore", "Tamil Nadu"), ("Kolkata", "West Bengal"),
    ("Ahmedabad", "Gujarat"), ("Surat", "Gujarat"), ("Jaipur", "Rajasthan"), ("Jodhpur", "Rajasthan"),
    ("Lucknow", "Uttar Pradesh"), ("Noida", "Uttar Pradesh"), ("Kanpur", "Uttar Pradesh"), ("Indore", "Madhya Pradesh"),
    ("Bhopal", "Madhya Pradesh"), ("Raipur", "Chhattisgarh"), ("Bhilai", "Chhattisgarh"), ("Patna", "Bihar"),
    ("Ranchi", "Jharkhand"), ("Bhubaneswar", "Odisha"), ("Guwahati", "Assam"), ("Kochi", "Kerala"),
    ("Chandigarh", "Chandigarh"), ("Dehradun", "Uttarakhand"),
]
COUNTRIES = ["India", "Japan", "Germany", "South Korea", "USA", "Italy", "France", "UK", "Sweden", "Czech Republic"]

COMPANIES = [
    "Maruti Suzuki", "Hyundai", "Tata Motors", "Mahindra", "Honda", "Toyota", "Kia", "Renault",
    "Skoda", "Volkswagen", "MG Motor", "Ford", "Nissan", "Chevrolet", "BMW", "Mercedes-Benz",
    "Audi", "Bajaj Auto", "Hero MotoCorp", "TVS Motor", "Ashok Leyland", "Eicher Motors",
]
MODELS = [
    "Swift", "Baleno", "Dzire", "Brezza", "Ertiga", "Creta", "Venue", "i20", "Nexon", "Harrier",
    "Punch", "Scorpio", "Thar", "XUV700", "City", "Amaze", "Innova Crysta", "Fortuna", "Seltos",
    "Sonet", "Kwid", "Triber", "Slavia", "Kushaq", "Virtus", "Taigun", "Hector", "Asta", "Endeavour",
    "Magnite", "Beetle", "3 Series", "5 Series", "E-Class", "C-Class", "A4", "A6", "Q3", "Pulsar",
    "Apache", "Splendor", "Shine", "Duke", "Classic 350", "Polo", "Vento",
]
BODY_TYPES = ["Hatchback", "Sedan", "SUV", "Compact SUV", "MPV", "MUV", "Coupe", "Convertible", "Pickup", "Motorcycle"]
FUEL_TYPES = ["Petrol", "Diesel", "CNG", "Electric", "Hybrid", "LPG"]
TRANSMISSIONS = ["Manual", "Automatic", "AMT", "CVT", "DCT", "DSG", "Single Speed"]
SEGMENTS = ["Budget", "Mid-Range", "Premium", "Luxury", "Commercial", "Entry-Level"]
COLORS = ["Pearl White", "Midnight Black", "Silver", "Grey", "Fire Red", "Ocean Blue", "Forest Green", "Bronze", "Orange", "Yellow", "Purple", "Matte Black"]
PAINT_TYPES = ["Solid", "Metallic", "Pearl", "Matte", "Glossy"]
CATEGORIES = [
    "Brakes", "Engine Parts", "Suspension", "Electrical", "Filters", "Transmission", "Steering",
    "Cooling System", "Exhaust", "Body Parts", "Interior", "Lighting", "Tyres & Wheels", "Battery",
    "Oils & Lubricants", "Clutch", "Bearings", "Wipers", "Mirrors", "Sensors", "Belts", "Hoses", "Ignition",
]
BRANDS = [
    "Bosch", "Denso", "ACDelco", "Minda", "Lumax", "Gabriel", "Monroe", "Valeo", "SKF", "Timken",
    "NGK", "Exide", "Amaron", "Castrol", "Shell", "Mobil", "Mahle", "Febi", "Anand", "TVS",
]
PART_WORDS = [
    "Brake Pad", "Brake Disc", "Oil Filter", "Air Filter", "Fuel Filter", "Spark Plug", "Shock Absorber",
    "Coil Spring", "Clutch Plate", "Pressure Plate", "Bearing", "Radiator", "Water Pump", "Fuel Pump",
    "Headlight", "Tail Light", "Indicator", "Mirror", "Wiper Blade", "Battery", "Alternator", "Starter Motor",
    "Timing Belt", "Serpentine Belt", "Hose Pipe", "Cabin Filter", "Ignition Coil", "Oxygen Sensor",
    "ABS Sensor", "Control Arm", "Ball Joint", "Tie Rod End", "Steering Rack", "Silencer", "Muffler",
    "Piston", "Piston Ring", "Crankshaft", "Camshaft", "Valve", "Gasket", "Turbocharger", "Condenser",
    "Compressor", "Fuse Box", "Relay", "Horn", "Speedometer", "Fuel Injector", "Drive Shaft",
]
UNITS = ["Piece", "Set", "Pair", "Kit", "Litre", "Kg", "Box", "Pack", "Metre"]
ORDER_STATUSES = ["new", "confirmed", "processing", "packed", "shipped", "delivered", "cancelled", "returned"]
ORDER_SOURCES = ["website", "chat_bot", "phone", "walk_in", "whatsapp", "marketplace"]
PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Net Banking", "Cash on Delivery", "Wallet", "Cheque", "NEFT"]
PAYMENT_STATUSES = ["pending", "paid", "failed", "refunded", "partially_paid"]
SHIPMENT_STATUSES = ["pending", "picked_up", "in_transit", "out_for_delivery", "delivered", "returned", "failed"]
MOVEMENT_TYPES = ["purchase_in", "sale_out", "return_in", "damage_out", "transfer_in", "transfer_out", "adjustment", "opening_stock"]
ADJUSTMENT_TYPES = ["stock_in", "stock_out", "set_exact", "damage", "expired", "theft", "found"]
RETURN_REASONS = ["Damaged product", "Wrong item delivered", "Not compatible", "Customer changed mind", "Delayed delivery", "Defective part"]
REVIEW_TITLES = ["Great product", "Value for money", "Works perfectly", "Highly recommended", "Average quality", "Not as expected", "Good fit", "Excellent build quality", "Fast delivery", "Will buy again"]
SENTENCE_WORDS = [
    "genuine", "aftermarket", "durable", "quality", "premium", "OEM", "replacement", "spare", "part",
    "vehicle", "engine", "brake", "suspension", "electrical", "warranty", "performance", "reliable",
    "fitment", "compatible", "certified", "fast", "shipping", "discount", "customer", "service", "order",
]
PERMISSION_MODULES = ["products", "orders", "inventory", "customers", "enquiries", "reports", "users", "settings", "payments", "suppliers"]
CHANNELS = ["email", "sms", "push", "whatsapp", "in_app"]
NOTIFICATION_TYPES = ["order_update", "payment_received", "low_stock", "new_enquiry", "return_request", "shipment_update", "promotion"]
DEVICE_TYPES = ["mobile", "desktop", "tablet", "smart_tv", "other"]
BROWSERS = ["Chrome", "Firefox", "Safari", "Edge", "Opera", "Samsung Internet", "Android WebView"]
SERVICE_TYPES = ["General Service", "Brake Service", "Engine Overhaul", "Oil Change", "Wheel Alignment", "AC Service", "Battery Replacement", "Denting & Painting"]
SERVICE_CENTERS = [
    "AutoCare Service Hub", "Speedy Motors Workshop", "Trusted Wheels Garage", "Prime Auto Service",
    "Highway Car Care", "Metro Motor Works", "Star Auto Clinic", "Guru Auto Solutions",
]


# ---------------------------------------------------------------------------
# Column helpers
# ---------------------------------------------------------------------------
def c(name: str, kind: str, *args):
    """Column definition: name, generator kind, generator args."""
    return (name, kind, args)


def table(name: str, cols: list):
    assert len(cols) == COLUMN_COUNT, f"{name} has {len(cols)} columns, expected {COLUMN_COUNT}"
    return (name, cols)


def _random_date(rng: random.Random, start_year: int = 2018, end_year: int = 2026) -> str:
    start = date(start_year, 1, 1)
    end = date(end_year, 12, 20)
    return (start + timedelta(days=rng.randint(0, (end - start).days))).isoformat()


def _random_datetime(rng: random.Random, start_year: int = 2018, end_year: int = 2026) -> str:
    d = _random_date(rng, start_year, end_year)
    return f"{d} {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"


def _sentence(rng: random.Random, words: int = 7) -> str:
    picked = rng.choices(SENTENCE_WORDS, k=words)
    return " ".join(picked).capitalize() + "."


def _hex(rng: random.Random) -> str:
    return "#" + "".join(rng.choice("0123456789ABCDEF") for _ in range(6))


def _random_ip(rng: random.Random) -> str:
    return f"{rng.choice([10, 172, 192, 49, 103, 106])}.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}"


def _gst(rng: random.Random) -> str:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return (
        f"{rng.randint(1, 36):02d}{''.join(rng.choices(letters, k=5))}"
        f"{rng.randint(1000, 9999)}{rng.choice(letters)}{rng.randint(1, 9)}"
        f"{rng.choice(letters)}{rng.randint(1, 9)}"
    )


def _city_state(rng: random.Random):
    return rng.choice(CITIES)


def make_value(kind: str, args, i: int, rows: int, rng: random.Random, cache: dict):
    if kind == "id":
        return i
    if kind == "fk":
        return rng.randint(1, rows)
    if kind == "int":
        return rng.randint(args[0], args[1])
    if kind == "year":
        return rng.randint(args[0], args[1])
    if kind == "float":
        return round(rng.uniform(args[0], args[1]), args[2] if len(args) > 2 else 2)
    if kind in ("money", "decimal"):
        return round(rng.uniform(args[0], args[1]), 2)
    if kind == "rating":
        return round(rng.uniform(1.0, 5.0), 1)
    if kind == "percent":
        return round(rng.uniform(args[0], args[1]), 2)
    if kind == "lat":
        return round(rng.uniform(8.0, 35.0), 6)
    if kind == "lng":
        return round(rng.uniform(68.0, 92.0), 6)
    if kind == "bool":
        return rng.randint(0, 1)
    if kind == "choice":
        return rng.choice(args[0])
    if kind == "weighted_choice":
        values, weights = args
        return rng.choices(values, weights=weights, k=1)[0]
    if kind == "code":
        prefix, width = args
        return f"{prefix}-{i:0{width}d}"
    if kind == "partno":
        return f"PN-{i:05d}-{rng.randint(0, 9)}"
    if kind == "hex":
        return _hex(rng)
    if kind == "first_name":
        return rng.choice(FIRST_NAMES)
    if kind == "last_name":
        return rng.choice(LAST_NAMES)
    if kind == "full_name":
        return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
    if kind == "company":
        first = rng.choice(FIRST_NAMES + LAST_NAMES + ["Auto", "Metro", "Prime", "Star", "National", "Supreme", "Royal", "Global"])
        second = rng.choice(["Auto Parts", "Motors", "Spares", "Enterprises", "Traders", "Distributors", "Automotive", "Solutions", "Industries", "Garage"])
        suffix = rng.choice(["Pvt Ltd", "LLP", "and Sons", "India Pvt Ltd"])
        return f"{first} {second} {suffix}"
    if kind == "email":
        first = rng.choice(FIRST_NAMES).lower()
        last = rng.choice(LAST_NAMES).lower()
        domain = rng.choice(["example.com", "autopartshub.in", "example.org", "samplemail.co.in"])
        return f"{first}.{last}{i}@{domain}"
    if kind == "phone":
        return f"{rng.choice('6789')}{(100000000 + i * 7 + rng.randint(0, 6)) % 1000000000:09d}"
    if kind == "city":
        return _city_state(rng)[0]
    if kind == "state":
        return _city_state(rng)[1]
    if kind == "pincode":
        return f"{rng.randint(110001, 799999):06d}"
    if kind == "address":
        return f"{rng.randint(1, 250)}, {rng.choice(['MG Road', 'Station Road', 'Main Market', 'Industrial Area', 'Ring Road', 'Gandhi Nagar', 'Shivaji Chowk', 'Nehru Street', 'Sector 12', 'Old Highway'])}, {rng.choice(CITIES)[0]}"
    if kind == "gst":
        return _gst(rng)
    if kind == "date":
        return _random_date(rng, args[0] if args else 2018, args[1] if len(args) > 1 else 2026)
    if kind == "datetime":
        return _random_datetime(rng, args[0] if args else 2018, args[1] if len(args) > 1 else 2026)
    if kind == "text":
        return _sentence(rng, args[0] if args else 7)
    if kind == "url":
        slug = "-".join(rng.choices(SENTENCE_WORDS, k=3))
        return f"https://cdn.autopartshub.example/{args[0] if args else 'files'}/{slug}-{i}.jpg"
    if kind == "ip":
        return _random_ip(rng)
    if kind == "token":
        return f"{rng.getrandbits(128):032x}"
    if kind == "password_hash":
        salt = f"{rng.getrandbits(64):016x}"
        digest = f"{rng.getrandbits(160):040x}"
        return f"pbkdf2_sha256$600000${salt}${digest}"
    if kind == "part_name":
        return rng.choice(PART_WORDS)
    if kind == "model_name":
        return rng.choice(MODELS)
    if kind == "time":
        return f"{rng.randint(7, 21):02d}:{rng.choice(['00', '30'])}:00"
    if kind == "year_range":
        return rng.randint(args[0], args[1])
    raise ValueError(f"unknown generator kind: {kind}")


def sql_type(kind: str) -> str:
    if kind in ("id", "fk", "int", "year", "bool"):
        return "INTEGER"
    if kind in ("float", "money", "decimal", "rating", "percent", "lat", "lng"):
        return "REAL"
    return "TEXT"


# ---------------------------------------------------------------------------
# 50-table schema (each table = exactly 15 columns)
# ---------------------------------------------------------------------------
SCHEMA = [
    table("vehicle_companies", [
        c("id", "id"), c("company_code", "code", "VC", 4), c("company_name", "choice", COMPANIES),
        c("country", "choice", COUNTRIES), c("founded_year", "int", 1940, 2015),
        c("headquarters", "city"), c("website", "url", "brands"), c("contact_email", "email"),
        c("contact_phone", "phone"), c("is_active", "bool"), c("rating", "rating"),
        c("description", "text", 10), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("annual_revenue", "money", 1000000, 5000000000),
    ]),
    table("vehicle_models", [
        c("id", "id"), c("model_code", "code", "VM", 4), c("model_name", "choice", MODELS),
        c("company_id", "fk", "vehicle_companies"), c("body_type", "choice", BODY_TYPES),
        c("fuel_type", "choice", FUEL_TYPES), c("transmission", "choice", TRANSMISSIONS),
        c("segment", "choice", SEGMENTS), c("seating_capacity", "int", 2, 7),
        c("launch_year", "int", 2000, 2025), c("price_range", "money", 300000, 8000000),
        c("is_active", "bool"), c("description", "text", 10), c("created_at", "datetime"),
        c("updated_at", "datetime"),
    ]),
    table("vehicle_variants", [
        c("id", "id"), c("variant_code", "code", "VV", 5), c("variant_name", "choice", ["VXi", "ZXi", "LXi", "SX", "GT", "Sport", "Adventure", "Titanium", "Eco", "Plus", "Max", "Prime"]),
        c("model_id", "fk", "vehicle_models"), c("engine_cc", "int", 800, 3500),
        c("power_bhp", "float", 50, 500, 1), c("torque_nm", "int", 80, 700),
        c("transmission_type", "choice", TRANSMISSIONS), c("fuel_type", "choice", FUEL_TYPES),
        c("emission_standard", "choice", ["BS4", "BS6", "BS6 Phase 2", "Euro 6"]),
        c("seating_capacity", "int", 2, 7), c("price", "money", 300000, 9000000),
        c("launch_date", "date", 2018, 2026), c("is_active", "bool"), c("created_at", "datetime"),
    ]),
    table("vehicle_colors", [
        c("id", "id"), c("color_code", "code", "CLR", 4), c("color_name", "choice", COLORS),
        c("hex_code", "hex"), c("model_id", "fk", "vehicle_models"), c("is_metallic", "bool"),
        c("is_premium", "bool"), c("extra_price", "money", 0, 25000),
        c("paint_type", "choice", PAINT_TYPES), c("stock_units", "int", 0, 500),
        c("launch_year", "int", 2018, 2026), c("is_active", "bool"), c("description", "text", 7),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("product_categories", [
        c("id", "id"), c("category_code", "code", "CAT", 3), c("category_name", "choice", CATEGORIES),
        c("parent_category_id", "fk", "product_categories"), c("description", "text", 9),
        c("icon_name", "choice", ["brake", "engine", "suspension", "bolt", "filter", "gear", "steering", "cooling", "exhaust", "body", "seat", "bulb", "tyre", "battery", "oil", "clutch"]),
        c("display_order", "int", 1, 100), c("is_active", "bool"), c("tax_percent", "percent", 5, 28),
        c("warranty_months", "int", 0, 36), c("min_stock_alert", "int", 1, 20),
        c("default_discount", "percent", 0, 20), c("created_at", "datetime"),
        c("updated_at", "datetime"), c("total_products", "int", 0, 500),
    ]),
    table("part_brands", [
        c("id", "id"), c("brand_code", "code", "BR", 4), c("brand_name", "choice", BRANDS),
        c("manufacturer", "company"), c("country", "choice", COUNTRIES), c("website", "url", "brands"),
        c("support_email", "email"), c("support_phone", "phone"), c("is_active", "bool"),
        c("rating", "rating"), c("warranty_months", "int", 0, 36), c("description", "text", 9),
        c("logo_url", "url", "logos"), c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("suppliers", [
        c("id", "id"), c("supplier_code", "code", "SUP", 4), c("supplier_name", "company"),
        c("contact_person", "full_name"), c("email", "email"), c("phone", "phone"),
        c("address", "address"), c("city", "city"), c("state", "state"), c("pincode", "pincode"),
        c("gst_number", "gst"), c("rating", "rating"), c("is_active", "bool"),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("warehouses", [
        c("id", "id"), c("warehouse_code", "code", "WH", 3),
        c("warehouse_name", "choice", ["Central Warehouse", "North Hub", "South Hub", "East Depot", "West Depot", "Main Store", "Regional Depot", "Express Hub"]),
        c("address", "address"), c("city", "city"), c("state", "state"), c("pincode", "pincode"),
        c("manager_name", "full_name"), c("phone", "phone"), c("email", "email"),
        c("capacity_sqft", "int", 1000, 200000), c("current_utilization", "percent", 10, 95),
        c("latitude", "lat"), c("longitude", "lng"), c("is_active", "bool"),
    ]),
    table("products", [
        c("id", "id"), c("part_number", "code", "PN", 6), c("product_name", "part_name"),
        c("category_id", "fk", "product_categories"), c("brand_id", "fk", "part_brands"),
        c("supplier_id", "fk", "suppliers"), c("vehicle_company_id", "fk", "vehicle_companies"),
        c("vehicle_model_id", "fk", "vehicle_models"), c("unit", "choice", UNITS),
        c("selling_price", "money", 50, 50000), c("purchase_price", "money", 20, 40000),
        c("mrp", "money", 60, 60000), c("stock", "int", 0, 500),
        c("reorder_level", "int", 5, 50), c("is_active", "bool"),
    ]),
    table("product_prices", [
        c("id", "id"), c("product_id", "fk", "products"),
        c("price_type", "choice", ["regular", "dealer", "wholesale", "promotional", "festival"]),
        c("mrp", "money", 60, 60000), c("selling_price", "money", 50, 50000),
        c("purchase_price", "money", 20, 40000), c("discount_percent", "percent", 0, 40),
        c("effective_from", "date", 2020, 2024), c("effective_to", "date", 2024, 2026),
        c("currency", "choice", ["INR", "INR", "INR", "USD"]),
        c("price_list_name", "choice", ["Standard", "Diwali Offer", "Year End Sale", "Monsoon Offer", "New Year Sale"]),
        c("is_active", "bool"), c("changed_by", "fk", "users"), c("created_at", "datetime"),
        c("updated_at", "datetime"),
    ]),
    table("product_images", [
        c("id", "id"), c("product_id", "fk", "products"), c("image_url", "url", "products"),
        c("alt_text", "text", 5), c("image_type", "choice", ["front", "side", "back", "top", "detail", "package", "lifestyle"]),
        c("file_size_kb", "int", 10, 5000), c("width_px", "int", 200, 2000),
        c("height_px", "int", 200, 2000), c("format", "choice", ["jpg", "jpeg", "png", "webp", "avif"]),
        c("is_primary", "bool"), c("sort_order", "int", 1, 20), c("uploaded_by", "fk", "employees"),
        c("uploaded_at", "datetime"), c("cdn_url", "url", "cdn"), c("is_active", "bool"),
    ]),
    table("product_specifications", [
        c("id", "id"), c("product_id", "fk", "products"),
        c("spec_key", "choice", ["Material", "Weight", "Dimensions", "Warranty", "Color", "Voltage", "Capacity", "Length", "Diameter", "Thread Size"]),
        c("spec_value", "text", 3), c("unit", "choice", UNITS), c("is_filterable", "bool"),
        c("display_order", "int", 1, 30), c("is_active", "bool"), c("created_at", "datetime"),
        c("updated_at", "datetime"), c("source", "choice", ["manual", "supplier", "catalogue", "import"]),
        c("verified_by", "fk", "employees"), c("verified_at", "datetime"), c("notes", "text", 6),
        c("group_name", "choice", ["General", "Electrical", "Mechanical", "Performance", "Safety"]),
    ]),
    table("product_compatibility", [
        c("id", "id"), c("product_id", "fk", "products"),
        c("vehicle_model_id", "fk", "vehicle_models"), c("variant_id", "fk", "vehicle_variants"),
        c("year_from", "int", 2000, 2020), c("year_to", "int", 2001, 2026),
        c("compatibility_type", "choice", ["direct_fit", "minor_modification", "universal"]),
        c("is_verified", "bool"), c("notes", "text", 6), c("created_at", "datetime"),
        c("updated_at", "datetime"), c("verified_by", "fk", "employees"),
        c("confidence_score", "rating"), c("source", "choice", ["catalogue", "manual", "customer_feedback", "supplier"]),
        c("is_active", "bool"),
    ]),
    table("product_suppliers", [
        c("id", "id"), c("product_id", "fk", "products"), c("supplier_id", "fk", "suppliers"),
        c("supplier_part_number", "code", "SPN", 6), c("purchase_price", "money", 20, 40000),
        c("moq", "int", 1, 100), c("lead_time_days", "int", 1, 30), c("is_preferred", "bool"),
        c("last_supply_date", "date", 2020, 2026), c("rating", "rating"),
        c("payment_terms", "choice", ["Advance", "Net 15", "Net 30", "Net 45", "Cash on Delivery", "Credit 60 Days"]),
        c("is_active", "bool"), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("remarks", "text", 6),
    ]),
    table("inventory_stock", [
        c("id", "id"), c("product_id", "fk", "products"), c("warehouse_id", "fk", "warehouses"),
        c("quantity", "int", 0, 500), c("reserved_quantity", "int", 0, 50),
        c("available_quantity", "int", 0, 500), c("reorder_level", "int", 5, 50),
        c("max_stock", "int", 100, 1000),
        c("bin_location", "choice", ["A-01-A", "A-02-B", "B-01-A", "B-03-C", "C-02-A", "C-04-B", "D-01-A", "D-05-C"]),
        c("last_restocked_at", "datetime"), c("last_counted_at", "datetime"),
        c("is_active", "bool"), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("updated_by", "fk", "employees"),
    ]),
    table("stock_movements", [
        c("id", "id"), c("movement_code", "code", "SM", 6), c("product_id", "fk", "products"),
        c("warehouse_id", "fk", "warehouses"), c("movement_type", "choice", MOVEMENT_TYPES),
        c("quantity", "int", -100, 100),
        c("reference_type", "choice", ["order", "purchase_order", "return", "adjustment", "transfer", "manual"]),
        c("reference_id", "fk", "orders"), c("unit_cost", "money", 20, 40000),
        c("total_value", "money", 100, 500000), c("balance_after", "int", 0, 1000),
        c("reason", "text", 5), c("performed_by", "fk", "employees"),
        c("created_at", "datetime"), c("notes", "text", 6),
    ]),
    table("stock_adjustments", [
        c("id", "id"), c("adjustment_code", "code", "ADJ", 5), c("product_id", "fk", "products"),
        c("warehouse_id", "fk", "warehouses"), c("adjustment_type", "choice", ADJUSTMENT_TYPES),
        c("previous_quantity", "int", 0, 500), c("adjusted_quantity", "int", 0, 500),
        c("difference", "int", -100, 100), c("reason", "choice", ["Physical count", "Damaged goods", "Expired stock", "Data correction", "Theft", "Supplier return", "System error"]),
        c("approved_by", "fk", "employees"), c("approved_at", "datetime"),
        c("status", "choice", ["pending", "approved", "rejected", "completed"]),
        c("notes", "text", 6), c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("purchase_orders", [
        c("id", "id"), c("po_number", "code", "PO", 6), c("supplier_id", "fk", "suppliers"),
        c("warehouse_id", "fk", "warehouses"), c("order_date", "date", 2020, 2026),
        c("expected_delivery_date", "date", 2020, 2026),
        c("status", "choice", ["draft", "sent", "acknowledged", "partially_received", "received", "cancelled", "closed"]),
        c("subtotal", "money", 1000, 500000), c("tax_amount", "money", 100, 90000),
        c("discount_amount", "money", 0, 25000), c("shipping_amount", "money", 0, 5000),
        c("total_amount", "money", 1000, 600000),
        c("payment_status", "choice", PAYMENT_STATUSES), c("created_by", "fk", "employees"),
        c("created_at", "datetime"),
    ]),
    table("purchase_order_items", [
        c("id", "id"), c("purchase_order_id", "fk", "purchase_orders"), c("product_id", "fk", "products"),
        c("quantity", "int", 1, 200), c("unit_cost", "money", 20, 40000),
        c("tax_percent", "percent", 5, 28), c("discount_amount", "money", 0, 10000),
        c("line_total", "money", 100, 500000), c("received_quantity", "int", 0, 200),
        c("pending_quantity", "int", 0, 200),
        c("status", "choice", ["pending", "partial", "received", "cancelled"]),
        c("remarks", "text", 5), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("warehouse_id", "fk", "warehouses"),
    ]),
    table("goods_receipts", [
        c("id", "id"), c("grn_number", "code", "GRN", 6), c("purchase_order_id", "fk", "purchase_orders"),
        c("supplier_id", "fk", "suppliers"), c("warehouse_id", "fk", "warehouses"),
        c("received_date", "date", 2020, 2026), c("received_by", "fk", "employees"),
        c("invoice_number", "code", "GINV", 6), c("invoice_date", "date", 2020, 2026),
        c("vehicle_number", "code", "MH12", 4),
        c("status", "choice", ["draft", "received", "partially_accepted", "rejected", "completed"]),
        c("total_quantity", "int", 1, 1000), c("total_value", "money", 1000, 600000),
        c("remarks", "text", 6), c("created_at", "datetime"),
    ]),
    table("goods_receipt_items", [
        c("id", "id"), c("goods_receipt_id", "fk", "goods_receipts"), c("product_id", "fk", "products"),
        c("purchase_order_item_id", "fk", "purchase_order_items"), c("ordered_quantity", "int", 1, 200),
        c("received_quantity", "int", 0, 200), c("rejected_quantity", "int", 0, 20),
        c("unit_cost", "money", 20, 40000), c("tax_percent", "percent", 5, 28),
        c("total_amount", "money", 100, 500000), c("batch_number", "code", "BAT", 5),
        c("expiry_date", "date", 2026, 2032),
        c("condition_status", "choice", ["good", "damaged", "expired", "short"]),
        c("remarks", "text", 5), c("created_at", "datetime"),
    ]),
    table("customers", [
        c("id", "id"), c("customer_code", "code", "CUST", 5), c("first_name", "first_name"),
        c("last_name", "last_name"), c("email", "email"), c("phone", "phone"),
        c("company_name", "company"),
        c("customer_type", "choice", ["retail", "wholesale", "workshop", "fleet", "dealer"]),
        c("gst_number", "gst"), c("address", "address"), c("city", "city"), c("state", "state"),
        c("pincode", "pincode"), c("is_active", "bool"), c("created_at", "datetime"),
    ]),
    table("customer_addresses", [
        c("id", "id"), c("customer_id", "fk", "customers"),
        c("address_type", "choice", ["home", "work", "billing", "shipping", "other"]),
        c("address_line", "address"), c("city", "city"), c("state", "state"), c("pincode", "pincode"),
        c("landmark", "choice", ["Near Bus Stand", "Opposite Petrol Pump", "Behind Temple", "Next to Bank", "Near Railway Station", "Main Market"]),
        c("country", "choice", ["India", "India", "India", "Nepal", "UAE"]), c("is_default", "bool"),
        c("latitude", "lat"), c("longitude", "lng"), c("contact_name", "full_name"),
        c("contact_phone", "phone"), c("created_at", "datetime"),
    ]),
    table("customer_vehicles", [
        c("id", "id"), c("customer_id", "fk", "customers"), c("vehicle_model_id", "fk", "vehicle_models"),
        c("variant_id", "fk", "vehicle_variants"), c("registration_number", "code", "REG", 6),
        c("vin_number", "code", "VIN", 8), c("purchase_year", "int", 2005, 2026),
        c("color", "choice", COLORS), c("fuel_type", "choice", FUEL_TYPES),
        c("insurance_expiry", "date", 2026, 2032), c("puc_expiry", "date", 2026, 2028),
        c("odometer_km", "int", 0, 200000), c("is_primary", "bool"),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("employees", [
        c("id", "id"), c("employee_code", "code", "EMP", 4), c("first_name", "first_name"),
        c("last_name", "last_name"), c("email", "email"), c("phone", "phone"),
        c("department_id", "fk", "departments"), c("role_id", "fk", "roles"),
        c("manager_id", "fk", "employees"),
        c("designation", "choice", ["Sales Executive", "Store Manager", "Warehouse Supervisor", "Accountant", "Support Agent", "Technician", "Inventory Clerk", "HR Executive", "Delivery Coordinator"]),
        c("salary", "money", 15000, 250000), c("hire_date", "date", 2015, 2026),
        c("status", "choice", ["active", "on_leave", "resigned", "terminated"]),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("departments", [
        c("id", "id"), c("department_code", "code", "DEP", 3),
        c("department_name", "choice", ["Sales", "Inventory", "Accounts", "Customer Support", "Warehouse", "Logistics", "IT", "HR", "Purchase", "Marketing"]),
        c("manager_id", "fk", "employees"), c("location", "city"), c("floor", "int", 1, 5),
        c("budget", "money", 100000, 10000000), c("headcount", "int", 1, 100),
        c("description", "text", 8), c("is_active", "bool"), c("created_at", "datetime"),
        c("updated_at", "datetime"), c("cost_center", "code", "CC", 4), c("phone", "phone"),
        c("email", "email"),
    ]),
    table("users", [
        c("id", "id"), c("username", "code", "user", 5), c("email", "email"),
        c("password_hash", "password_hash"), c("full_name", "full_name"), c("role_id", "fk", "roles"),
        c("is_active", "bool"), c("is_locked", "bool"), c("last_login_at", "datetime"),
        c("login_attempts", "int", 0, 5), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("created_by", "fk", "users"), c("phone", "phone"), c("department_id", "fk", "departments"),
    ]),
    table("roles", [
        c("id", "id"), c("role_code", "code", "ROLE", 3),
        c("role_name", "choice", ["Super Admin", "Admin", "Store Manager", "Sales Executive", "Warehouse Manager", "Support Agent", "Accountant", "Auditor", "Delivery Staff"]),
        c("description", "text", 8), c("permission_level", "int", 1, 5), c("is_system", "bool"),
        c("is_active", "bool"), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("created_by", "fk", "users"), c("max_login_attempts", "int", 3, 10),
        c("session_timeout_minutes", "int", 15, 720), c("department_id", "fk", "departments"),
        c("notes", "text", 6), c("priority", "int", 1, 10),
    ]),
    table("role_permissions", [
        c("id", "id"), c("role_id", "fk", "roles"), c("permission_code", "code", "PERM", 5),
        c("module_name", "choice", PERMISSION_MODULES), c("can_view", "bool"), c("can_create", "bool"),
        c("can_edit", "bool"), c("can_delete", "bool"), c("can_export", "bool"),
        c("can_approve", "bool"), c("is_active", "bool"), c("created_at", "datetime"),
        c("updated_at", "datetime"), c("granted_by", "fk", "users"), c("notes", "text", 5),
    ]),
    table("user_sessions", [
        c("id", "id"), c("user_id", "fk", "users"), c("session_token", "token"),
        c("ip_address", "ip"), c("user_agent", "choice", BROWSERS), c("device_type", "choice", DEVICE_TYPES),
        c("login_at", "datetime"), c("expires_at", "datetime"), c("is_active", "bool"),
        c("logout_at", "datetime"),
        c("status", "choice", ["active", "expired", "logged_out", "revoked"]),
        c("created_at", "datetime"), c("last_activity_at", "datetime"), c("location", "city"),
        c("browser", "choice", BROWSERS),
    ]),
    table("orders", [
        c("id", "id"), c("order_number", "code", "ORD", 6), c("customer_id", "fk", "customers"),
        c("employee_id", "fk", "employees"), c("order_date", "datetime"),
        c("status", "choice", ORDER_STATUSES), c("subtotal", "money", 100, 100000),
        c("discount_amount", "money", 0, 10000), c("tax_amount", "money", 0, 20000),
        c("shipping_amount", "money", 0, 2000), c("total_amount", "money", 100, 130000),
        c("payment_status", "choice", PAYMENT_STATUSES),
        c("delivery_type", "choice", ["home_delivery", "store_pickup", "express", "courier"]),
        c("shipping_address", "address"), c("created_at", "datetime"),
    ]),
    table("order_items", [
        c("id", "id"), c("order_id", "fk", "orders"), c("product_id", "fk", "products"),
        c("quantity", "int", 1, 20), c("unit_price", "money", 50, 50000),
        c("discount_amount", "money", 0, 5000), c("tax_percent", "percent", 5, 28),
        c("line_total", "money", 50, 100000), c("hsn_code", "code", "HSN", 4),
        c("warranty_months", "int", 0, 36),
        c("status", "choice", ["pending", "confirmed", "shipped", "delivered", "returned", "cancelled"]),
        c("remarks", "text", 5), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("warehouse_id", "fk", "warehouses"),
    ]),
    table("order_status_history", [
        c("id", "id"), c("order_id", "fk", "orders"), c("old_status", "choice", ORDER_STATUSES),
        c("new_status", "choice", ORDER_STATUSES), c("changed_by", "fk", "users"),
        c("change_reason", "text", 6), c("changed_at", "datetime"), c("notification_sent", "bool"),
        c("ip_address", "ip"), c("source", "choice", ORDER_SOURCES), c("remarks", "text", 5),
        c("created_at", "datetime"), c("updated_at", "datetime"), c("warehouse_id", "fk", "warehouses"),
        c("priority", "int", 1, 5),
    ]),
    table("payments", [
        c("id", "id"), c("payment_reference", "code", "PAY", 6), c("order_id", "fk", "orders"),
        c("customer_id", "fk", "customers"), c("amount", "money", 100, 130000),
        c("payment_method", "choice", PAYMENT_METHODS), c("payment_status", "choice", PAYMENT_STATUSES),
        c("transaction_id", "token"),
        c("gateway", "choice", ["Razorpay", "Paytm", "PhonePe", "Stripe", "CCAvenue", "Cash", "Bank Transfer"]),
        c("gateway_response", "text", 8), c("paid_at", "datetime"),
        c("currency", "choice", ["INR", "INR", "INR", "USD"]), c("remarks", "text", 5),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("refunds", [
        c("id", "id"), c("refund_reference", "code", "REF", 6), c("payment_id", "fk", "payments"),
        c("order_id", "fk", "orders"), c("return_id", "fk", "returns"),
        c("amount", "money", 50, 100000), c("reason", "choice", RETURN_REASONS),
        c("status", "choice", ["requested", "approved", "processing", "completed", "rejected"]),
        c("requested_by", "fk", "customers"), c("approved_by", "fk", "employees"),
        c("approved_at", "datetime"), c("refund_method", "choice", PAYMENT_METHODS),
        c("transaction_id", "token"), c("notes", "text", 6), c("created_at", "datetime"),
    ]),
    table("returns", [
        c("id", "id"), c("return_number", "code", "RET", 6), c("order_id", "fk", "orders"),
        c("customer_id", "fk", "customers"), c("return_date", "date", 2020, 2026),
        c("reason", "choice", RETURN_REASONS),
        c("status", "choice", ["requested", "approved", "picked_up", "received", "inspected", "refunded", "rejected"]),
        c("total_amount", "money", 100, 100000), c("refund_amount", "money", 0, 100000),
        c("pickup_required", "bool"), c("pickup_address", "address"),
        c("inspected_by", "fk", "employees"), c("inspection_notes", "text", 6),
        c("created_at", "datetime"), c("warehouse_id", "fk", "warehouses"),
    ]),
    table("return_items", [
        c("id", "id"), c("return_id", "fk", "returns"), c("order_item_id", "fk", "order_items"),
        c("product_id", "fk", "products"), c("quantity", "int", 1, 10),
        c("reason", "choice", RETURN_REASONS),
        c("condition", "choice", ["unopened", "opened", "damaged", "defective", "used"]),
        c("unit_price", "money", 50, 50000), c("refund_amount", "money", 0, 50000),
        c("restock", "bool"),
        c("inspection_status", "choice", ["pending", "passed", "failed", "partial"]),
        c("remarks", "text", 5), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("warehouse_id", "fk", "warehouses"),
    ]),
    table("invoices", [
        c("id", "id"), c("invoice_number", "code", "INV", 6), c("order_id", "fk", "orders"),
        c("customer_id", "fk", "customers"), c("invoice_date", "date", 2020, 2026),
        c("due_date", "date", 2020, 2027), c("subtotal", "money", 100, 100000),
        c("tax_amount", "money", 0, 20000), c("discount_amount", "money", 0, 10000),
        c("total_amount", "money", 100, 130000), c("amount_paid", "money", 0, 130000),
        c("balance_due", "money", 0, 130000),
        c("status", "choice", ["draft", "issued", "partially_paid", "paid", "overdue", "cancelled"]),
        c("gst_number", "gst"), c("created_at", "datetime"),
    ]),
    table("shipments", [
        c("id", "id"), c("shipment_number", "code", "SHP", 6), c("order_id", "fk", "orders"),
        c("delivery_partner_id", "fk", "delivery_partners"), c("warehouse_id", "fk", "warehouses"),
        c("shipment_date", "date", 2020, 2026), c("expected_delivery_date", "date", 2020, 2027),
        c("actual_delivery_date", "date", 2020, 2027), c("status", "choice", SHIPMENT_STATUSES),
        c("tracking_number", "code", "TRK", 8), c("shipping_cost", "money", 30, 5000),
        c("weight_kg", "float", 0.1, 50.0, 2),
        c("dimensions", "choice", ["10x10x10 cm", "20x15x10 cm", "30x25x20 cm", "40x30x30 cm", "60x40x40 cm", "100x50x50 cm"]),
        c("recipient_name", "full_name"), c("created_at", "datetime"),
    ]),
    table("shipment_tracking", [
        c("id", "id"), c("shipment_id", "fk", "shipments"), c("status", "choice", SHIPMENT_STATUSES),
        c("location", "city"), c("latitude", "lat"), c("longitude", "lng"),
        c("remarks", "text", 6), c("event_time", "datetime"), c("updated_by", "fk", "employees"),
        c("courier_name", "company"), c("contact_phone", "phone"), c("is_exception", "bool"),
        c("exception_reason", "choice", ["Address not found", "Customer unavailable", "Weather delay", "Vehicle breakdown", "Customs hold", "None"]),
        c("created_at", "datetime"), c("updated_at", "datetime"),
    ]),
    table("delivery_partners", [
        c("id", "id"), c("partner_code", "code", "DP", 4), c("partner_name", "company"),
        c("contact_person", "full_name"), c("phone", "phone"), c("email", "email"),
        c("address", "address"), c("city", "city"), c("state", "state"), c("pincode", "pincode"),
        c("service_type", "choice", ["local_delivery", "intercity", "same_day", "next_day", "freight", "courier"]),
        c("vehicle_type", "choice", ["Bike", "Tempo", "Mini Truck", "Truck", "Van", "Car"]),
        c("rating", "rating"), c("is_active", "bool"), c("created_at", "datetime"),
    ]),
    table("chat_sessions", [
        c("id", "id"), c("session_token", "token"), c("customer_id", "fk", "customers"),
        c("channel", "choice", ["website", "mobile_app", "whatsapp", "messenger", "voice"]),
        c("started_at", "datetime"), c("ended_at", "datetime"),
        c("status", "choice", ["active", "closed", "abandoned", "converted", "escalated"]),
        c("message_count", "int", 1, 100),
        c("last_intent", "choice", ["search_product", "track_order", "check_price", "check_stock", "place_order", "cancel_order", "greeting", "help", "fallback"]),
        c("resolution_status", "choice", ["resolved", "unresolved", "pending", "escalated"]),
        c("assigned_to", "fk", "employees"), c("device_type", "choice", DEVICE_TYPES),
        c("ip_address", "ip"), c("city", "city"), c("created_at", "datetime"),
    ]),
    table("chat_messages", [
        c("id", "id"), c("session_id", "fk", "chat_sessions"),
        c("sender_type", "choice", ["customer", "bot", "agent", "system"]),
        c("message_text", "text", 8), c("intent", "choice", ["search_product", "track_order", "check_price", "check_stock", "place_order", "cancel_order", "greeting", "help", "fallback"]),
        c("confidence_score", "float", 0, 1, 2), c("entities_json", "text", 5),
        c("product_id", "fk", "products"), c("response_text", "text", 9),
        c("response_time_ms", "int", 50, 5000), c("is_helpful", "bool"),
        c("feedback_rating", "int", 1, 5), c("created_at", "datetime"),
        c("updated_at", "datetime"),
        c("model_used", "choice", ["rule_based", "groq", "gemini", "none"]),
    ]),
    table("enquiries", [
        c("id", "id"), c("enquiry_number", "code", "ENQ", 6), c("customer_id", "fk", "customers"),
        c("product_id", "fk", "products"), c("vehicle_model_id", "fk", "vehicle_models"),
        c("message", "text", 10), c("status", "choice", ["open", "in_progress", "resolved", "closed"]),
        c("source", "choice", ORDER_SOURCES), c("assigned_to", "fk", "employees"),
        c("priority", "choice", ["low", "medium", "high", "urgent"]), c("contact_phone", "phone"),
        c("contact_email", "email"), c("response", "text", 10), c("resolved_at", "datetime"),
        c("created_at", "datetime"),
    ]),
    table("product_reviews", [
        c("id", "id"), c("product_id", "fk", "products"), c("customer_id", "fk", "customers"),
        c("order_id", "fk", "orders"), c("rating", "int", 1, 5), c("title", "choice", REVIEW_TITLES),
        c("review_text", "text", 12), c("is_verified_purchase", "bool"), c("is_approved", "bool"),
        c("helpful_count", "int", 0, 200), c("created_at", "datetime"),
        c("reviewed_by", "fk", "employees"),
        c("status", "choice", ["pending", "approved", "rejected", "hidden"]),
        c("images_count", "int", 0, 5), c("response_text", "text", 8),
    ]),
    table("coupons", [
        c("id", "id"), c("coupon_code", "code", "CPN", 5), c("description", "text", 8),
        c("discount_type", "choice", ["flat", "percentage", "free_shipping", "buy_one_get_one"]),
        c("discount_value", "money", 10, 5000), c("minimum_order_amount", "money", 100, 10000),
        c("maximum_discount", "money", 50, 5000), c("usage_limit", "int", 10, 1000),
        c("used_count", "int", 0, 1000), c("valid_from", "date", 2021, 2026),
        c("valid_to", "date", 2026, 2028), c("is_active", "bool"),
        c("applicable_category_id", "fk", "product_categories"), c("created_by", "fk", "employees"),
        c("created_at", "datetime"),
    ]),
    table("coupon_redemptions", [
        c("id", "id"), c("coupon_id", "fk", "coupons"), c("customer_id", "fk", "customers"),
        c("order_id", "fk", "orders"), c("redeemed_at", "datetime"),
        c("discount_amount", "money", 10, 5000), c("order_amount", "money", 100, 130000),
        c("status", "choice", ["applied", "confirmed", "cancelled", "expired"]),
        c("ip_address", "ip"), c("device_type", "choice", DEVICE_TYPES),
        c("notes", "text", 5), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("created_by", "fk", "users"), c("updated_by", "fk", "users"),
    ]),
    table("notifications", [
        c("id", "id"), c("user_id", "fk", "users"), c("customer_id", "fk", "customers"),
        c("notification_type", "choice", NOTIFICATION_TYPES), c("channel", "choice", CHANNELS),
        c("title", "text", 5), c("message", "text", 9),
        c("reference_type", "choice", ["order", "payment", "product", "enquiry", "return", "shipment"]),
        c("reference_id", "fk", "orders"), c("is_read", "bool"), c("is_sent", "bool"),
        c("sent_at", "datetime"), c("created_at", "datetime"), c("updated_at", "datetime"),
        c("priority", "choice", ["low", "normal", "high", "urgent"]),
    ]),
    table("audit_logs", [
        c("id", "id"), c("user_id", "fk", "users"),
        c("action", "choice", ["create", "update", "delete", "login", "logout", "view", "export", "approve", "cancel"]),
        c("entity_type", "choice", ["product", "order", "customer", "inventory", "payment", "user", "supplier", "coupon", "enquiry"]),
        c("entity_id", "int", 1, 5000), c("old_values", "text", 8), c("new_values", "text", 8),
        c("ip_address", "ip"), c("user_agent", "choice", BROWSERS),
        c("status", "choice", ["success", "failed", "warning"]), c("description", "text", 8),
        c("created_at", "datetime"), c("module", "choice", PERMISSION_MODULES),
        c("severity", "choice", ["info", "low", "medium", "high", "critical"]),
        c("request_id", "token"),
    ]),
    table("service_centers", [
        c("id", "id"), c("center_code", "code", "SC", 4), c("center_name", "choice", SERVICE_CENTERS),
        c("address", "address"), c("city", "city"), c("state", "state"), c("pincode", "pincode"),
        c("phone", "phone"), c("email", "email"), c("manager_name", "full_name"),
        c("opening_time", "time"), c("closing_time", "time"),
        c("service_types", "choice", SERVICE_TYPES), c("rating", "rating"), c("is_active", "bool"),
    ]),
]

assert len(SCHEMA) == TABLE_COUNT, f"expected {TABLE_COUNT} tables, got {len(SCHEMA)}"
assert len({name for name, _ in SCHEMA}) == TABLE_COUNT, "duplicate table names"
TABLE_NAMES = {name for name, _ in SCHEMA}


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
def generate_database(rows: int, seed: int, output_dir: Path, verbose: bool = True) -> dict:
    if rows < 1:
        raise ValueError("rows must be >= 1")
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_dir = output_dir / "csv"
    if csv_dir.exists():
        shutil.rmtree(csv_dir)
    csv_dir.mkdir(parents=True)
    db_path = output_dir / "automobile_parts_dataset.db"
    if db_path.exists():
        db_path.unlink()

    rng = random.Random(seed)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")

    summary = []
    started = time.time()
    for table_index, (table_name, columns) in enumerate(SCHEMA, start=1):
        col_names = [col[0] for col in columns]
        col_defs = []
        for col_name, kind, args in columns:
            if kind == "id":
                col_defs.append('"id" INTEGER PRIMARY KEY')
            elif kind == "fk" and args and args[0] in TABLE_NAMES:
                col_defs.append(f'"{col_name}" INTEGER REFERENCES "{args[0]}"("id")')
            else:
                col_defs.append(f'"{col_name}" {sql_type(kind)}')

        conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
        conn.execute(f'CREATE TABLE "{table_name}" ({", ".join(col_defs)})')

        insert_sql = (
            f'INSERT INTO "{table_name}" (' + ", ".join(f'"{n}"' for n in col_names) + ") "
            "VALUES (" + ", ".join("?" for _ in col_names) + ")"
        )
        csv_path = csv_dir / f"{table_name}.csv"
        batch_size = min(rows, 1000)
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(col_names)
            batch = []
            for i in range(1, rows + 1):
                row = [make_value(kind, args, i, rows, rng, {}) for _n, kind, args in columns]
                batch.append(row)
                if len(batch) >= batch_size:
                    writer.writerows(batch)
                    conn.executemany(insert_sql, batch)
                    batch = []
            if batch:
                writer.writerows(batch)
                conn.executemany(insert_sql, batch)

        # Helpful indexes for SQL exploration (FK columns)
        for col_name, kind, args in columns:
            if kind == "fk":
                idx = f"idx_{table_name}_{col_name}"
                conn.execute(f'CREATE INDEX "{idx}" ON "{table_name}" ("{col_name}")')

        summary.append((table_name, len(columns), rows, csv_path.stat().st_size))
        if verbose:
            print(f"[{table_index:02d}/{TABLE_COUNT}] {table_name:<28} {len(columns)} cols x {rows} rows  ({csv_path.stat().st_size / 1024:.0f} KB)")

    conn.commit()
    conn.execute("PRAGMA foreign_keys=ON")
    fk_issues = conn.execute("PRAGMA foreign_key_check").fetchall()
    conn.execute("PRAGMA optimize")
    conn.commit()
    conn.close()

    if fk_issues:
        raise RuntimeError(f"foreign key check failed for {len(fk_issues)} rows: {fk_issues[:5]}")

    write_docs(output_dir)
    if verbose:
        total_csv = sum(s[3] for s in summary)
        print("-" * 72)
        print(f"Tables: {TABLE_COUNT} | Rows/table: {rows} | Total rows: {TABLE_COUNT * rows} | Columns/table: {COLUMN_COUNT}")
        print(f"SQLite DB: {db_path} ({db_path.stat().st_size / (1024 * 1024):.2f} MB)")
        print(f"CSV files: {csv_dir} ({total_csv / (1024 * 1024):.2f} MB, {len(summary)} files)")
        print(f"Done in {time.time() - started:.1f}s")
    return {"db_path": db_path, "csv_dir": csv_dir, "rows": rows, "tables": TABLE_COUNT, "columns": COLUMN_COUNT}


def write_docs(output_dir: Path) -> None:
    lines = [
        "# AutoParts Hub — Sample Dataset",
        "",
        f"- **Tables:** {TABLE_COUNT}",
        "- **Rows per table:** configurable via `--rows` (default **5000**)",
        f"- **Columns per table:** {COLUMN_COUNT} (including `id`)",
        "- **Domain:** automobile spare-parts retail & inventory management",
        "- **Files:** `automobile_parts_dataset.db` (SQLite) and `csv/<table>.csv`",
        "",
        "## Tables",
        "",
        "| # | Table | Columns | Foreign keys |",
        "|---:|---|---:|---|",
    ]
    for idx, (name, cols) in enumerate(SCHEMA, start=1):
        fks = ", ".join(f"`{col}` → `{args[0]}.id`" for col, kind, args in cols if kind == "fk")
        lines.append(f"| {idx} | `{name}` | {len(cols)} | {fks or '—'} |")
    lines += ["", "## Columns", ""]
    for name, cols in SCHEMA:
        lines.append(f"### `{name}`")
        lines.append("")
        lines.append("| Column | Type | Notes |")
        lines.append("|---|---|---|")
        for col, kind, args in cols:
            note = f"FK → `{args[0]}.id`" if kind == "fk" else (f"values: {', '.join(map(str, args[0]))}" if kind == "choice" else "")
            if len(note) > 90:
                note = note[:87] + "..."
            lines.append(f"| `{col}` | {sql_type(kind)} | {note} |")
        lines.append("")
    (output_dir / "data_dictionary.md").write_text("\n".join(lines), encoding="utf-8")

    readme = f"""# AutoParts Hub Sample Dataset

Generated by `backend/scripts/generate_dataset.py`.

- **{TABLE_COUNT} tables**, **{COLUMN_COUNT} columns per table**, **5000 rows per table** (250,000 rows total by default)
- Domain: automobile spare parts (vehicles, products, inventory, orders, payments, shipments, chatbot, admin)
- `automobile_parts_dataset.db` — SQLite database (all tables + indexes, foreign keys valid)
- `csv/<table_name>.csv` — one CSV per table with header row
- `data_dictionary.md` — all tables, columns, types and foreign keys

Regenerate with different size:

```powershell
cd backend
.\\.venv\\Scripts\\python.exe scripts\\generate_dataset.py --rows 5000 --seed 42
```

Example queries:

```sql
SELECT COUNT(*) FROM products;
SELECT p.product_name, c.category_name, p.selling_price, p.stock
FROM products p JOIN product_categories c ON c.id = p.category_id
LIMIT 10;
SELECT status, COUNT(*) FROM orders GROUP BY status;
```
"""
    (output_dir / "README.md").write_text(readme, encoding="utf-8")


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Generate the 50-table automobile spare-parts sample dataset")
    parser.add_argument("--rows", type=int, default=5000, help="rows per table (default: 5000)")
    parser.add_argument("--seed", type=int, default=42, help="random seed (default: 42)")
    parser.add_argument("--output", type=Path, default=repo_root / "dataset", help="output directory (default: <repo>/dataset)")
    args = parser.parse_args()
    generate_database(args.rows, args.seed, args.output.resolve())


if __name__ == "__main__":
    main()
