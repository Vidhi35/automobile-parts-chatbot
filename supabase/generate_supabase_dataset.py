# -*- coding: utf-8 -*-
"""Generate a Supabase / PostgreSQL dataset for AutoParts Hub.

Outputs (written next to this script):
    01_schema.sql   -- 20 tables (13 app tables + 8 new business tables -> 21? see below)
    02_seed.sql     -- deterministic demo data, exactly 2000 rows total
    03_verify.sql   -- row / column count checks

Usage:
    python supabase/generate_supabase_dataset.py

The 12 existing application tables keep their exact SQLAlchemy column layout.
Eight new business tables (15 columns each) are added:
    suppliers, purchase_orders, purchase_order_items, invoices, payments,
    product_reviews, notifications, audit_logs
Total: 20 tables.
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DB_PATH = ROOT / "backend" / "automobile_parts.db"

TARGET_ROWS = 2000
SEED = 20261223
rng = random.Random(SEED)

UTC = timezone.utc
NOW = datetime(2026, 12, 23, 6, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# SQL literal helpers
# ---------------------------------------------------------------------------
def q(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def S(v) -> str:
    return "NULL" if v is None else q(v)


def N(v) -> str:
    return "NULL" if v is None else str(v)


def B(v) -> str:
    return "TRUE" if v else "FALSE"


def DT(v: datetime | None) -> str:
    if v is None:
        return "NULL"
    if v.tzinfo is None:
        v = v.replace(tzinfo=UTC)
    return q(v.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00"))


def D(v: date | None) -> str:
    return "NULL" if v is None else q(v.isoformat())


def J(v, jsonb: bool = False) -> str:
    text = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return q(text) + ("::jsonb" if jsonb else "::json")


def money(v) -> Decimal:
    if not isinstance(v, Decimal):
        v = Decimal(str(v))
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def M(v) -> str:
    return "NULL" if v is None else format(money(v), "f")


def parse_sqlite_dt(value) -> datetime:
    dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def rand_dt(start: datetime, end: datetime) -> datetime:
    span = int((end - start).total_seconds())
    return start + timedelta(seconds=rng.randint(0, span))


def add_hours(dt: datetime, lo: float, hi: float) -> datetime:
    return dt + timedelta(hours=rng.uniform(lo, hi))


def insert_sql(table: str, columns: list[str], rows: list[list[str]], batch: int = 100) -> str:
    if not rows:
        return f"-- {table}: no rows\n"
    out = []
    cols = ", ".join(columns)
    for i in range(0, len(rows), batch):
        chunk = rows[i : i + batch]
        out.append(f"INSERT INTO {table} ({cols}) VALUES")
        out.append(",\n".join("  (" + ", ".join(r) + ")" for r in chunk) + ";")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Load the existing seeded app rows (users, categories, products, compat)
# ---------------------------------------------------------------------------
src = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
src.row_factory = sqlite3.Row

users_raw = [dict(r) for r in src.execute("SELECT * FROM users ORDER BY id")]
cats_raw = [dict(r) for r in src.execute("SELECT * FROM categories ORDER BY id")]
prods_raw = [dict(r) for r in src.execute("SELECT * FROM products ORDER BY id")]
compat_raw = [dict(r) for r in src.execute("SELECT * FROM vehicle_compatibility ORDER BY id")]
src.close()

assert len(users_raw) == 1, "expected 1 admin user"
assert len(cats_raw) == 23, "expected 23 categories"
assert len(prods_raw) == 115, "expected 115 products"
assert len(compat_raw) == 341, "expected 341 compatibility rows"

ADMIN_ID = users_raw[0]["id"]
products = []
for p in prods_raw:
    products.append(
        {
            "id": p["id"],
            "name": p["name"],
            "part_number": p["part_number"],
            "brand": p["brand"],
            "purchase_price": money(p["purchase_price"]),
            "selling_price": money(p["selling_price"]),
            "stock": int(p["stock"]),
            "min_stock_alert": int(p["min_stock_alert"]),
        }
    )
in_stock_products = [p for p in products if p["stock"] > 0]
assert len(in_stock_products) == 114

compat_by_product: dict[int, list[dict]] = {}
for c in compat_raw:
    compat_by_product.setdefault(c["product_id"], []).append(c)


# ---------------------------------------------------------------------------
# 1. users / categories / products / vehicle_compatibility (copied as-is)
# ---------------------------------------------------------------------------
rows_users = [
    [
        N(u["id"]),
        S(u["name"]),
        S(u["email"]),
        S(u["hashed_password"]),
        S(u["role"]),
        B(bool(u["is_active"])),
        DT(parse_sqlite_dt(u["created_at"])),
    ]
    for u in users_raw
]

rows_categories = [
    [N(c["id"]), S(c["name"]), S(c["slug"]), S(c["description"]), S(c["icon"]), DT(parse_sqlite_dt(c["created_at"]))]
    for c in cats_raw
]

rows_products = [
    [
        N(p["id"]),
        S(p["name"]),
        S(p["part_number"]),
        S(p["brand"]),
        N(p["category_id"]),
        M(p["purchase_price"]),
        M(p["selling_price"]),
        N(p["stock"]),
        N(p["min_stock_alert"]),
        S(p["description"]),
        S(p["image_url"]),
        B(bool(p["is_active"])),
        DT(parse_sqlite_dt(p["created_at"])),
        DT(parse_sqlite_dt(p["updated_at"])),
    ]
    for p in prods_raw
]

rows_compat = [
    [
        N(c["id"]),
        N(c["product_id"]),
        S(c["vehicle_company"]),
        S(c["vehicle_model"]),
        N(c["year_from"]),
        N(c["year_to"]),
        S(c["notes"]),
    ]
    for c in compat_raw
]


# ---------------------------------------------------------------------------
# 2. suppliers (40 rows, 15 columns)
# ---------------------------------------------------------------------------
CITIES = [
    ("Mumbai", "Maharashtra", "400"),
    ("Pune", "Maharashtra", "411"),
    ("Delhi", "Delhi", "110"),
    ("Gurugram", "Haryana", "122"),
    ("Jaipur", "Rajasthan", "302"),
    ("Ahmedabad", "Gujarat", "380"),
    ("Surat", "Gujarat", "395"),
    ("Indore", "Madhya Pradesh", "452"),
    ("Bhopal", "Madhya Pradesh", "462"),
    ("Lucknow", "Uttar Pradesh", "226"),
    ("Kanpur", "Uttar Pradesh", "208"),
    ("Noida", "Uttar Pradesh", "201"),
    ("Ludhiana", "Punjab", "141"),
    ("Chandigarh", "Chandigarh", "160"),
    ("Bengaluru", "Karnataka", "560"),
    ("Hyderabad", "Telangana", "500"),
    ("Chennai", "Tamil Nadu", "600"),
    ("Coimbatore", "Tamil Nadu", "641"),
    ("Kochi", "Kerala", "682"),
    ("Kolkata", "West Bengal", "700"),
]
STATE_CODES = {
    "Maharashtra": "27",
    "Delhi": "07",
    "Haryana": "06",
    "Rajasthan": "08",
    "Gujarat": "24",
    "Madhya Pradesh": "23",
    "Uttar Pradesh": "09",
    "Punjab": "03",
    "Chandigarh": "04",
    "Karnataka": "29",
    "Telangana": "36",
    "Tamil Nadu": "33",
    "Kerala": "32",
    "West Bengal": "19",
}
SUPPLIER_PREFIXES = [
    "Bharat", "Sharma", "Krishna", "Elite", "Supreme", "National", "United", "Star", "Prime",
    "Royal", "Metro", "Global", "Sunrise", "Balaji", "Ganesh", "Om", "Shree", "Jai", "New", "Apex",
    "Velocity", "Titan", "Speed", "AutoPro", "Moto", "Rider", "Urban", "Highway", "Genuine", "Master",
    "Pioneer", "Zenith", "Orbit", "Falcon", "Crown", "Diamond", "Gold", "Silver", "PrimeLine", "TruePart",
]
SUPPLIER_SUFFIXES = ["Auto Components", "Spares & Parts", "Motors Supply", "Parts Distributors", "Auto Traders"]
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Rohan", "Rahul", "Amit", "Sanjay", "Vikram", "Deepak", "Manoj",
    "Rajesh", "Suresh", "Anil", "Sunil", "Pankaj", "Nitin", "Gaurav", "Karan", "Arjun", "Rakesh",
    "Priya", "Ananya", "Neha", "Pooja", "Kavita", "Sneha", "Meera", "Divya", "Shweta", "Ritu",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Patel", "Reddy", "Nair", "Iyer", "Joshi", "Mehta", "Shah",
    "Singh", "Yadav", "Chauhan", "Rathore", "Kulkarni", "Deshmukh", "Bansal", "Agarwal", "Mishra", "Tiwari",
]
PAYMENT_TERMS = ["Net 15", "Net 30", "Net 45", "Advance 50%", "Net 7", "COD"]
supplier_names_used: set[str] = set()
suppliers = []
for i in range(1, 41):
    name = f"{SUPPLIER_PREFIXES[i - 1]} {rng.choice(SUPPLIER_SUFFIXES)}"
    if name in supplier_names_used:
        name = f"{SUPPLIER_PREFIXES[i - 1]} {rng.choice(SUPPLIER_SUFFIXES)} {i}"
    supplier_names_used.add(name)
    city, state, pin_prefix = rng.choice(CITIES)
    contact_person = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
    pincode = pin_prefix + f"{rng.randint(0, 999):03d}"
    slug_local = "".join(ch for ch in name.lower() if ch.isalnum())[:18]
    email = f"contact@{slug_local}.in"
    phone_digits = rng.choice("6789") + "".join(str(rng.randint(0, 9)) for _ in range(9))
    while any(s["phone"] == "+91" + phone_digits for s in suppliers):
        phone_digits = rng.choice("6789") + "".join(str(rng.randint(0, 9)) for _ in range(9))
    phone = "+91" + phone_digits
    pan_letters = "".join(ch for ch in name.upper() if ch.isalpha())[:3].ljust(3, "X") + "".join(
        rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(2)
    )
    pan = pan_letters + f"{i:04d}" + rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    gstin = f"{STATE_CODES[state]}{pan}{rng.randint(1, 9)}Z{rng.randint(0, 9)}"
    address = f"Plot {rng.randint(10, 250)}, {rng.choice(['MIDC Industrial Area', 'Auto Market', 'Transport Nagar', 'Industrial Estate', 'Spare Parts Lane'])}"
    lead = rng.randint(2, 21)
    rating = Decimal(str(rng.randint(32, 50))) / Decimal("10")
    created = rand_dt(datetime(2024, 6, 1, tzinfo=UTC), datetime(2025, 12, 31, tzinfo=UTC))
    suppliers.append(
        {
            "id": i,
            "name": name,
            "contact_person": contact_person,
            "email": email,
            "phone": phone,
            "address": address,
            "city": city,
            "state": state,
            "pincode": pincode,
            "gstin": gstin,
            "payment_terms": rng.choice(PAYMENT_TERMS),
            "lead_time_days": lead,
            "rating": rating,
            "is_active": rng.random() > 0.1,
            "created_at": created,
        }
    )

rows_suppliers = [
    [
        N(s["id"]),
        S(s["name"]),
        S(s["contact_person"]),
        S(s["email"]),
        S(s["phone"]),
        S(s["address"]),
        S(s["city"]),
        S(s["state"]),
        S(s["pincode"]),
        S(s["gstin"]),
        S(s["payment_terms"]),
        N(s["lead_time_days"]),
        M(s["rating"]),
        B(s["is_active"]),
        DT(s["created_at"]),
    ]
    for s in suppliers
]


# ---------------------------------------------------------------------------
# 3. customers (30 rows)
# ---------------------------------------------------------------------------
CUSTOMER_NAMES = [
    "Aarav Mehta", "Priya Sharma", "Rohan Verma", "Ananya Iyer", "Vikram Singh", "Neha Patel",
    "Karan Malhotra", "Sneha Reddy", "Arjun Nair", "Pooja Desai", "Rahul Kulkarni", "Divya Joshi",
    "Sanjay Gupta", "Meera Pillai", "Amit Chauhan", "Kavita Rao", "Nitin Bansal", "Shweta Mishra",
    "Deepak Yadav", "Ritu Agarwal", "Manish Tiwari", "Swati Pandey", "Harish Rathore", "Nisha Kapoor",
    "Suresh Naidu", "Anjali Saxena", "Pankaj Dubey", "Rekha Menon", "Gaurav Bhatia", "Tanvi Ghosh",
]
STREETS = [
    "Shastri Nagar", "Gandhi Road", "Nehru Colony", "MG Road", "Station Road", "Sector 12",
    "Rajendra Nagar", "Laxmi Park", "Shivaji Marg", "Vivekananda Street", "Lake View Road", "Park Street",
    "Subhash Chowk", "Indira Nagar", "Sardar Patel Road",
]
customers = []
mobiles_used: set[str] = set()
for i, name in enumerate(CUSTOMER_NAMES, start=1):
    city, state, pin_prefix = CITIES[(i - 1) % len(CITIES)]
    pincode = pin_prefix + f"{rng.randint(0, 999):03d}"
    mobile = rng.choice("6789") + "".join(str(rng.randint(0, 9)) for _ in range(9))
    while mobile in mobiles_used:
        mobile = rng.choice("6789") + "".join(str(rng.randint(0, 9)) for _ in range(9))
    mobiles_used.add(mobile)
    address = (
        f"House {rng.randint(1, 180)}, {rng.choice(STREETS)}, {city}, {state} {pincode}"
    )
    created = rand_dt(datetime(2026, 1, 5, tzinfo=UTC), datetime(2026, 8, 1, tzinfo=UTC))
    customers.append(
        {
            "id": i,
            "name": name,
            "mobile": mobile,
            "address": address,
            "created_at": created,
            "city": city,
            "state": state,
            "pincode": pincode,
        }
    )

rows_customers = [
    [N(c["id"]), S(c["name"]), S(c["mobile"]), S(c["address"]), DT(c["created_at"]), DT(c["created_at"])]
    for c in customers
]


# ---------------------------------------------------------------------------
# 4. conversations (20) + chat_messages (60)
# ---------------------------------------------------------------------------
def blank_state(customer: dict) -> dict:
    return {
        "stage": "idle",
        "results": [],
        "suggestions": False,
        "selected_product_id": None,
        "quantity": None,
        "hint_quantity": None,
        "customer_name": customer["name"],
        "mobile": customer["mobile"],
        "delivery_type": None,
        "address": None,
        "track_order_number": None,
        "customer_id": customer["id"],
    }


conversations = []
for i in range(1, 21):
    customer = customers[i - 1]
    created = rand_dt(datetime(2026, 9, 1, tzinfo=UTC), datetime(2026, 12, 15, tzinfo=UTC))
    session_id = f"11111111-1111-4111-8111-{i:012d}"
    conversations.append(
        {
            "id": i,
            "session_id": session_id,
            "customer_id": customer["id"],
            "customer": customer,
            "created_at": created,
            "updated_at": created,
            "messages": [],
        }
    )

rows_chat_messages = []
msg_id = 0
for c in conversations:
    product = rng.choice(in_stock_products)
    t = c["created_at"]
    idx = c["id"]
    if idx % 2 == 0:
        # 4-message conversation: product search -> selection -> order status -> answer
        script = [
            ("customer", f"{product['name']} price and stock?", "search", {}),
            (
                "bot",
                f"{product['name']} (Part No. {product['part_number']}) - Price: Rs. {product['selling_price']:.2f} | Stock: {product['stock']} available. Want to order? Type 'yes'.",
                "search",
                {"products": [product["id"]]},
            ),
            ("customer", "Track my order", "track_order", {}),
            (
                "bot",
                "To track your order, please share your Order ID and registered mobile number.",
                "track_order",
                {"quick_replies": []},
            ),
        ]
    else:
        # 2-message conversation: greeting / order help
        script = [
            ("customer", rng.choice(["Hello", "Hi, I need a spare part", "What can you do?", "Help"]), "greeting", {}),
            (
                "bot",
                "Hello! Which spare part are you looking for? You can type a product name, part number or vehicle model.",
                "greeting",
                {"quick_replies": ["Splendor brake shoe", "Activa 6G engine oil", "Pulsar 150 air filter", "Track my order"]},
            ),
        ]
    for sender, text, intent, meta in script:
        msg_id += 1
        t = t + timedelta(seconds=rng.randint(8, 90))
        c["messages"].append((msg_id, sender, text, intent, meta, t))
        rows_chat_messages.append(
            [
                N(msg_id),
                N(c["id"]),
                S(sender),
                S(text),
                S(intent),
                J(meta),
                DT(t),
            ]
        )
    c["updated_at"] = t

assert len(rows_chat_messages) == 60

rows_conversations = [
    [
        N(c["id"]),
        S(c["session_id"]),
        N(c["customer_id"]),
        J(blank_state(c["customer"])),
        DT(c["created_at"]),
        DT(c["updated_at"]),
    ]
    for c in conversations
]


# ---------------------------------------------------------------------------
# 5. orders (50), order_items (80), order_status_history
# ---------------------------------------------------------------------------
STATUS_POOL = (
    ["delivered"] * 28
    + ["dispatched"] * 5
    + ["packed"] * 4
    + ["processing"] * 3
    + ["confirmed"] * 5
    + ["new"] * 3
    + ["cancelled"] * 2
)
rng.shuffle(STATUS_POOL)

ITEM_COUNT_POOL = [2] * 30 + [1] * 20
rng.shuffle(ITEM_COUNT_POOL)

ALNUM = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

STATUS_NOTES = {
    "new": ["Order placed via chatbot"],
    "confirmed": ["Order confirmed by admin", "Stock reserved, packing soon", "Confirmed and stock reserved"],
    "processing": ["Order is being prepared", "Packing started"],
    "packed": ["Order packed and ready for dispatch", "Packed at warehouse"],
    "dispatched": ["Handed over to courier", "Out for delivery", "Dispatched via courier"],
    "delivered": ["Delivered to customer", "Order delivered successfully"],
    "cancelled": ["Cancelled on customer request", "Cancelled by admin"],
}
STATUS_FLOW = ["new", "confirmed", "processing", "packed", "dispatched", "delivered"]
STATUS_INDEX = {s: i for i, s in enumerate(STATUS_FLOW)}

ORDER_NOTES = [
    "",
    "",
    "",
    "Please call before delivery",
    "Deliver before 6 PM",
    "Gift wrap requested",
    "Urgent - needed for a road trip",
    "Leave with security if not at home",
]

orders = []
order_items = []
status_history = []
order_numbers_used: set[str] = set()
hist_id = 0
item_id = 0

active_deducted: dict[int, int] = {}  # product_id -> qty reserved by active confirmations
order_movements = []  # (ts, product_id, change, movement_type, reason, reference)

conv_by_customer = {c["customer_id"]: c for c in conversations}

for oid in range(1, 51):
    customer = rng.choice(customers)
    created = rand_dt(datetime(2026, 8, 1, tzinfo=UTC), datetime(2026, 12, 10, 18, 0, tzinfo=UTC))
    while True:
        suffix = "".join(rng.choice(ALNUM) for _ in range(4))
        order_number = f"ORD-{created.strftime('%Y%m%d')}-{suffix}"
        if order_number not in order_numbers_used:
            order_numbers_used.add(order_number)
            break

    status = STATUS_POOL[oid - 1]
    n_items = ITEM_COUNT_POOL[oid - 1]
    chosen_products = rng.sample(in_stock_products, n_items)

    items = []
    total = Decimal("0.00")
    for p in chosen_products:
        item_id += 1
        qty = rng.randint(1, 4)
        unit_price = p["selling_price"]
        line_total = money(unit_price * qty)
        total = money(total + line_total)
        items.append(
            {
                "id": item_id,
                "order_id": oid,
                "product_id": p["id"],
                "product_name": p["name"],
                "part_number": p["part_number"],
                "quantity": qty,
                "unit_price": unit_price,
                "line_total": line_total,
                "product": p,
            }
        )

    # ---- build status history ----
    events: list[tuple[str, datetime]] = [("new", created)]
    cancelled_via_confirmed = False
    if status == "cancelled":
        if oid % 2 == 1:
            # new -> cancelled (no stock ever reserved)
            events.append(("cancelled", add_hours(created, 1, 10)))
        else:
            # new -> confirmed -> cancelled (stock reserved, then restored)
            t_conf = add_hours(created, 1, 6)
            events.append(("confirmed", t_conf))
            events.append(("cancelled", add_hours(t_conf, 2, 20)))
            cancelled_via_confirmed = True
    else:
        t = created
        for step in STATUS_FLOW[1 : STATUS_INDEX[status] + 1]:
            t = add_hours(t, 2, 24)
            events.append((step, t))

    # keep all history in the past
    last_ts = max(ev[1] for ev in events)
    if last_ts > NOW:
        shift = last_ts - NOW + timedelta(hours=1)
        events = [(s, ts - shift) for s, ts in events]
        created = events[0][1]

    updated_at = events[-1][1]
    delivery_type = "pickup" if rng.random() < 0.3 else "delivery"
    delivery_address = "" if delivery_type == "pickup" else customer["address"]
    notes = rng.choice(ORDER_NOTES)

    orders.append(
        {
            "id": oid,
            "order_number": order_number,
            "customer_id": customer["id"],
            "conversation_id": conv_by_customer.get(customer["id"], {}).get("id"),
            "status": status,
            "total_amount": total,
            "delivery_type": delivery_type,
            "delivery_address": delivery_address,
            "notes": notes,
            "created_at": created,
            "updated_at": updated_at,
            "events": events,
            "items": items,
        }
    )

    for ev_status, ts in events:
        hist_id += 1
        note = rng.choice(STATUS_NOTES[ev_status])
        changed_by = "NULL" if ev_status == "new" else N(ADMIN_ID)
        status_history.append([N(hist_id), N(oid), S(ev_status), S(note), changed_by, DT(ts)])

    # stock movements for confirmed stages
    if status != "new":
        confirmed_ts = next((ts for s, ts in events if s == "confirmed"), None)
        if confirmed_ts is not None:
            for it in items:
                order_movements.append(
                    (
                        confirmed_ts,
                        it["product_id"],
                        -it["quantity"],
                        "order",
                        f"Order {order_number} confirmed",
                        order_number,
                    )
                )
                if status == "cancelled":
                    cancel_ts = next(ts for s, ts in events if s == "cancelled")
                    order_movements.append(
                        (
                            cancel_ts,
                            it["product_id"],
                            it["quantity"],
                            "order_cancel",
                            f"Order {order_number} cancelled - stock restored",
                            order_number,
                        )
                    )
                else:
                    active_deducted[it["product_id"]] = active_deducted.get(it["product_id"], 0) + it["quantity"]

rows_orders = [
    [
        N(o["id"]),
        S(o["order_number"]),
        N(o["customer_id"]),
        N(o["conversation_id"]),
        S(o["status"]),
        M(o["total_amount"]),
        S(o["delivery_type"]),
        S(o["delivery_address"]),
        S(o["notes"]),
        DT(o["created_at"]),
        DT(o["updated_at"]),
    ]
    for o in orders
]

rows_order_items = []
for o in orders:
    for it in o["items"]:
        rows_order_items.append(
            [
                N(it["id"]),
                N(it["order_id"]),
                N(it["product_id"]),
                S(it["product_name"]),
                S(it["part_number"]),
                N(it["quantity"]),
                M(it["unit_price"]),
                M(it["line_total"]),
            ]
        )

assert len(rows_order_items) == 80, len(rows_order_items)
assert len(rows_orders) == 50


# ---------------------------------------------------------------------------
# 6. inventory ledger (opening stock + order movements), balances to product stock
# ---------------------------------------------------------------------------
rows_inventory: list[list[str]] = []
inv_id = 0
OPENING_TS = datetime(2026, 7, 1, 0, 0, tzinfo=UTC)
for p in products:
    if p["stock"] <= 0 and active_deducted.get(p["id"], 0) == 0:
        continue
    opening = p["stock"] + active_deducted.get(p["id"], 0)
    if opening <= 0:
        continue
    inv_id += 1
    rows_inventory.append(
        [
            N(inv_id),
            N(p["id"]),
            N(opening),
            S("in"),
            S("Opening stock (demo data)"),
            S("seed"),
            "NULL",
            DT(OPENING_TS),
        ]
    )

for ts, pid, change, mtype, reason, reference in sorted(order_movements, key=lambda x: (x[0], x[1])):
    inv_id += 1
    rows_inventory.append(
        [
            N(inv_id),
            N(pid),
            N(change),
            S(mtype),
            S(reason),
            S(reference),
            N(ADMIN_ID),
            DT(ts),
        ]
    )

# invariant: ledger sum per product == product.stock
ledger_sum: dict[int, int] = {}
for row in rows_inventory:
    pid = int(row[1])
    ledger_sum[pid] = ledger_sum.get(pid, 0) + int(row[2])
for p in products:
    assert ledger_sum.get(p["id"], 0) == p["stock"], (p["id"], ledger_sum.get(p["id"], 0), p["stock"])

# invariant: order total == sum of line totals
for o in orders:
    assert o["total_amount"] == money(sum((it["line_total"] for it in o["items"]), Decimal("0.00")))


# ---------------------------------------------------------------------------
# 7. enquiries (20 rows)
# ---------------------------------------------------------------------------
ENQUIRY_QUERIES = [
    "Hero Splendor Plus turbocharger",
    "AP-EXH-9999 exhaust muffler",
    "Honda Activa 6G seat cover",
    "Bajaj Pulsar 150 ABS module",
    "Royal Enfield Classic 350 alloy wheel",
    "TVS Apache RTR 160 LED headlight",
    "Yamaha FZ-S V3 chain lube",
    "Suzuki Access 125 speedometer cable",
    "Hero HF Deluxe side mirror set",
    "Honda Shine 125 fuel tank",
    "Bajaj Dominar 400 radiator fan",
    "TVS Jupiter front fork oil seal",
    "Hero Glamour 125 clutch cable",
    "Honda CB Shine spark plug",
    "Bajaj Avenger 220 backrest",
    "Royal Enfield Bullet 350 silencer",
    "Yamaha R15 V4 tail light",
    "Suzuki Gixxer 150 brake lever",
    "Hero Passion Pro speedometer",
    "Honda Dio 125 body panel",
]
rows_enquiries = []
for i in range(1, 21):
    conv = conversations[i - 1]
    created = rand_dt(conv["created_at"], datetime(2026, 12, 22, tzinfo=UTC))
    resolved = i <= 12
    matched = rng.choice(in_stock_products)["id"] if resolved and i % 3 != 0 else None
    resolved_at = add_hours(created, 2, 48) if resolved else None
    if resolved_at and resolved_at > NOW:
        resolved_at = NOW
    rows_enquiries.append(
        [
            N(i),
            N(conv["id"]),
            S(conv["session_id"]),
            S(ENQUIRY_QUERIES[i - 1]),
            S("search"),
            N(matched),
            S("resolved" if resolved else "open"),
            DT(created),
            DT(resolved_at),
        ]
    )


# ---------------------------------------------------------------------------
# 8. purchase_orders (100) + purchase_order_items (250)
# ---------------------------------------------------------------------------
PO_STATUS_POOL = (
    ["received"] * 60
    + ["partially_received"] * 15
    + ["sent"] * 10
    + ["draft"] * 8
    + ["cancelled"] * 7
)
rng.shuffle(PO_STATUS_POOL)
PO_ITEM_COUNTS = [3] * 50 + [2] * 50
rng.shuffle(PO_ITEM_COUNTS)
TAX_RATES = [Decimal("18.00")] * 12 + [Decimal("28.00")] * 4 + [Decimal("12.00")] * 3 + [Decimal("5.00")] * 1
SHIPPING_CHOICES = [Decimal("0.00"), Decimal("0.00"), Decimal("150.00"), Decimal("250.00"), Decimal("400.00"), Decimal("600.00")]
WAREHOUSES = ["Rack A-1", "Rack A-2", "Rack B-1", "Rack B-2", "Bay 3", "Bay 4", "Cold Zone", "Bulk Store"]
PO_NOTES = ["", "", "", "Standard delivery", "Urgent restock", "Partial dispatch allowed", "Quality check on receipt"]

purchase_orders = []
po_items = []
po_item_id = 0
for po_id in range(1, 101):
    supplier = rng.choice(suppliers)
    status = PO_STATUS_POOL[po_id - 1]
    order_date = rand_dt(datetime(2026, 3, 1, tzinfo=UTC), datetime(2026, 12, 10, tzinfo=UTC)).date()
    expected_date = order_date + timedelta(days=supplier["lead_time_days"] + rng.randint(0, 5))
    received_date = None
    if status == "received":
        received_date = expected_date + timedelta(days=rng.randint(-2, 4))
        if received_date > NOW.date():
            received_date = NOW.date()
        if received_date < order_date:
            received_date = order_date
    n_items = PO_ITEM_COUNTS[po_id - 1]
    chosen = rng.sample(products, n_items)
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    items_for_po = []
    for p in chosen:
        po_item_id += 1
        qty = rng.randint(5, 40)
        unit_cost = p["purchase_price"]
        line_total = money(unit_cost * qty)
        if status == "received":
            received_qty = qty
            condition = "new"
        elif status == "partially_received":
            received_qty = max(1, int(qty * rng.uniform(0.3, 0.8)))
            if received_qty >= qty:
                received_qty = qty - 1
            condition = "new"
        else:
            received_qty = 0
            condition = "new"
        if status == "received" and po_item_id % 41 == 0:
            condition = "damaged"
        tax_rate = rng.choice(TAX_RATES)
        line_tax = money(line_total * tax_rate / Decimal("100"))
        subtotal = money(subtotal + line_total)
        tax_total = money(tax_total + line_tax)
        item_ts = datetime.combine(order_date, datetime.min.time(), tzinfo=UTC) + timedelta(hours=rng.randint(9, 18), minutes=rng.randint(0, 59))
        batch = f"B{order_date.strftime('%y%m')}-{po_id:03d}-{len(items_for_po) + 1}"
        items_for_po.append(
            {
                "id": po_item_id,
                "purchase_order_id": po_id,
                "product_id": p["id"],
                "part_number": p["part_number"],
                "product_name": p["name"],
                "quantity": qty,
                "received_quantity": received_qty,
                "unit_cost": unit_cost,
                "tax_rate": tax_rate,
                "line_total": line_total,
                "warehouse_location": rng.choice(WAREHOUSES),
                "batch_number": batch,
                "condition": condition,
                "notes": "" if condition == "new" else "Damaged in transit - claim raised",
                "created_at": item_ts,
            }
        )
    shipping = rng.choice(SHIPPING_CHOICES)
    total_amount = money(subtotal + tax_total + shipping)
    created_at = datetime.combine(order_date, datetime.min.time(), tzinfo=UTC) + timedelta(hours=rng.randint(9, 12))
    po = {
        "id": po_id,
        "po_number": f"PO-{order_date.year}-{po_id:04d}",
        "supplier_id": supplier["id"],
        "status": status,
        "order_date": order_date,
        "expected_date": expected_date,
        "received_date": received_date,
        "subtotal": subtotal,
        "tax_amount": tax_total,
        "shipping_cost": shipping,
        "total_amount": total_amount,
        "currency": "INR",
        "notes": rng.choice(PO_NOTES),
        "created_by": ADMIN_ID if rng.random() < 0.85 else None,
        "created_at": created_at,
        "items": items_for_po,
    }
    assert po["total_amount"] == money(po["subtotal"] + po["tax_amount"] + po["shipping_cost"])
    purchase_orders.append(po)
    for it in items_for_po:
        po_items.append(it)

assert len(po_items) == 250, len(po_items)

rows_purchase_orders = [
    [
        N(po["id"]),
        S(po["po_number"]),
        N(po["supplier_id"]),
        S(po["status"]),
        D(po["order_date"]),
        D(po["expected_date"]),
        D(po["received_date"]),
        M(po["subtotal"]),
        M(po["tax_amount"]),
        M(po["shipping_cost"]),
        M(po["total_amount"]),
        S(po["currency"]),
        S(po["notes"]),
        N(po["created_by"]),
        DT(po["created_at"]),
    ]
    for po in purchase_orders
]

rows_purchase_order_items = [
    [
        N(it["id"]),
        N(it["purchase_order_id"]),
        N(it["product_id"]),
        S(it["part_number"]),
        S(it["product_name"]),
        N(it["quantity"]),
        N(it["received_quantity"]),
        M(it["unit_cost"]),
        M(it["tax_rate"]),
        M(it["line_total"]),
        S(it["warehouse_location"]),
        S(it["batch_number"]),
        S(it["condition"]),
        S(it["notes"]),
        DT(it["created_at"]),
    ]
    for it in po_items
]


# ---------------------------------------------------------------------------
# 9. invoices (45) + payments (70)
# ---------------------------------------------------------------------------
INVOICE_STATUS_BY_ORDER = {
    "delivered": "paid",
    "dispatched": "partially_paid",
    "packed": "partially_paid",
    "processing": "unpaid",
    "confirmed": "unpaid",
}
invoice_eligible_orders = [o for o in orders if o["status"] in INVOICE_STATUS_BY_ORDER]
assert len(invoice_eligible_orders) == 45, len(invoice_eligible_orders)

PAY_METHODS = ["upi", "card", "netbanking", "cod", "cash"]
GATEWAYS = {"upi": "razorpay", "card": "razorpay", "netbanking": "payu", "cod": "cash", "cash": "none"}
invoices = []
for inv_id, o in enumerate(invoice_eligible_orders, start=1):
    inv_status = INVOICE_STATUS_BY_ORDER[o["status"]]
    if o["delivery_type"] == "pickup" and inv_status == "paid":
        method = rng.choice(["cash", "upi", "card"])
    elif inv_status == "unpaid":
        method = rng.choice(["cod", "upi", "netbanking"])
    elif inv_status == "partially_paid":
        method = rng.choice(["upi", "card", "cod"])
    else:
        method = rng.choice(["upi", "card", "netbanking", "cash"])
    total = o["total_amount"]
    base = money(total / Decimal("1.18"))
    tax_amt = money(total - base)
    if inv_status == "paid":
        amount_paid = total
    elif inv_status == "partially_paid":
        amount_paid = money(total * Decimal("0.50"))
    else:
        amount_paid = Decimal("0.00")
    invoice_date = o["created_at"] + timedelta(hours=rng.randint(1, 8))
    due_date = (invoice_date + timedelta(days=rng.choice([7, 15, 30]))).date()
    if inv_status == "unpaid":
        inv_status = "overdue" if due_date < NOW.date() else "unpaid"
    invoices.append(
        {
            "id": inv_id,
            "invoice_number": f"INV-{invoice_date.strftime('%Y%m')}-{inv_id:04d}",
            "order_id": o["id"],
            "customer_id": o["customer_id"],
            "invoice_date": invoice_date.date(),
            "due_date": due_date,
            "status": inv_status,
            "subtotal": base,
            "discount_amount": Decimal("0.00"),
            "tax_amount": tax_amt,
            "shipping_amount": Decimal("0.00"),
            "total_amount": total,
            "amount_paid": amount_paid,
            "payment_method": method,
            "created_at": invoice_date,
            "order_status": o["status"],
        }
    )

assert len(invoices) == 45

rows_invoices = [
    [
        N(inv["id"]),
        S(inv["invoice_number"]),
        N(inv["order_id"]),
        N(inv["customer_id"]),
        D(inv["invoice_date"]),
        D(inv["due_date"]),
        S(inv["status"]),
        M(inv["subtotal"]),
        M(inv["discount_amount"]),
        M(inv["tax_amount"]),
        M(inv["shipping_amount"]),
        M(inv["total_amount"]),
        M(inv["amount_paid"]),
        S(inv["payment_method"]),
        DT(inv["created_at"]),
    ]
    for inv in invoices
]

payments = []


def add_payment(inv: dict, amount: Decimal, status: str, method: str | None = None, paid_at: datetime | None = None,
                notes: str = "", refunded: Decimal = Decimal("0.00")):
    pid = len(payments) + 1
    method = method or inv["payment_method"]
    gateway = GATEWAYS.get(method, "razorpay")
    created = inv["created_at"] + timedelta(hours=rng.randint(1, 24))
    if created > NOW:
        created = NOW - timedelta(hours=1)
    ref = f"PAY-{created.strftime('%Y%m%d')}-{pid:04d}"
    txn = f"TXN{created.strftime('%y%m%d')}{pid:06d}{rng.randint(100, 999)}"
    payments.append(
        {
            "id": pid,
            "payment_reference": ref,
            "invoice_id": inv["id"],
            "order_id": inv["order_id"],
            "customer_id": inv["customer_id"],
            "amount": money(amount),
            "currency": "INR",
            "method": method,
            "status": status,
            "gateway": gateway,
            "transaction_id": txn,
            "paid_at": paid_at,
            "refunded_amount": money(refunded),
            "notes": notes,
            "created_at": created,
        }
    )


# base payment per invoice (45 rows)
for inv in invoices:
    total = inv["total_amount"]
    if inv["status"] == "paid":
        paid_at = inv["created_at"] + timedelta(hours=rng.randint(1, 12))
        if paid_at > NOW:
            paid_at = NOW - timedelta(minutes=30)
        add_payment(inv, total, "success", paid_at=paid_at, notes="Full payment received")
    elif inv["status"] == "partially_paid":
        paid_at = inv["created_at"] + timedelta(hours=rng.randint(1, 10))
        if paid_at > NOW:
            paid_at = NOW - timedelta(minutes=30)
        add_payment(inv, inv["amount_paid"], "success", paid_at=paid_at, notes="Advance payment received")
    else:
        method = "cod" if inv["payment_method"] == "cod" else inv["payment_method"]
        add_payment(inv, total, "pending", method=method, notes="Awaiting payment")

assert len(payments) == 45

# 25 extra attempt/retry rows -> total 70
paid_invoices = [inv for inv in invoices if inv["status"] == "paid"]
partial_invoices = [inv for inv in invoices if inv["status"] == "partially_paid"]
unpaid_invoices = [inv for inv in invoices if inv["status"] in ("unpaid", "overdue")]

# 10 failed attempts on paid invoices
for inv in paid_invoices[:10]:
    add_payment(inv, inv["total_amount"], "failed", notes="Payment attempt failed at bank")
# 9 pending balance payments on partially paid invoices
for inv in partial_invoices[:9]:
    remaining = money(inv["total_amount"] - inv["amount_paid"])
    add_payment(inv, remaining, "pending", notes="Balance payment link sent to customer")
# 6 failed retries on unpaid/overdue invoices
for inv in unpaid_invoices[:6]:
    add_payment(inv, inv["total_amount"], "failed", notes="Auto-debit retry failed")

assert len(payments) == 70, len(payments)

rows_payments = [
    [
        N(pay["id"]),
        S(pay["payment_reference"]),
        N(pay["invoice_id"]),
        N(pay["order_id"]),
        N(pay["customer_id"]),
        M(pay["amount"]),
        S(pay["currency"]),
        S(pay["method"]),
        S(pay["status"]),
        S(pay["gateway"]),
        S(pay["transaction_id"]),
        DT(pay["paid_at"]),
        M(pay["refunded_amount"]),
        S(pay["notes"]),
        DT(pay["created_at"]),
    ]
    for pay in payments
]


# ---------------------------------------------------------------------------
# 10. product_reviews (100 rows)
# ---------------------------------------------------------------------------
REVIEW_TITLES = [
    "Works perfectly", "Great quality part", "Exact fit", "Good value for money", "Genuine product",
    "Better than expected", "Solid build quality", "Perfect replacement", "Recommended", "Decent quality",
    "Fit was tight", "Average product", "Delivery was quick", "Good packaging", "Will buy again",
]
REVIEW_COMMENTS = [
    "Fitted without any modification and working smoothly.",
    "Quality feels genuine and the price is fair.",
    "Exact match for my bike, very happy with the purchase.",
    "Received in good packaging. Working as expected.",
    "Mechanic confirmed it is the correct part for my model.",
    "Good performance so far, would recommend to others.",
    "Took a little effort to fit but works fine now.",
    "Value for money. Delivery was on time.",
    "Product quality is decent for the price.",
    "Replaced the old part and the ride feels much better.",
    "Finish and build quality are impressive.",
    "No issues after two weeks of use.",
    "Correct part number and quick delivery.",
    "Works well, though the packaging could be better.",
    "Genuine feel and proper fitment on my vehicle.",
]
delivered_orders = [o for o in orders if o["status"] == "delivered"]
delivered_items = [(o, it) for o in delivered_orders for it in o["items"]]
reviews = []
for rv_id in range(1, 101):
    verified = rv_id <= 60
    if verified:
        o, it = delivered_items[(rv_id - 1) % len(delivered_items)]
        product_id = it["product_id"]
        customer_id = o["customer_id"]
        order_id = o["id"]
        created = add_hours(o["updated_at"], 6, 72)
        if created > NOW:
            created = NOW - timedelta(hours=rng.randint(1, 24))
        customer = next(c for c in customers if c["id"] == customer_id)
        reviewer_name = customer["name"]
    else:
        product = rng.choice(products)
        product_id = product["id"]
        customer = rng.choice(customers)
        customer_id = customer["id"]
        order_id = None
        created = rand_dt(datetime(2026, 8, 15, tzinfo=UTC), datetime(2026, 12, 20, tzinfo=UTC))
        reviewer_name = customer["name"]
    product = next(p for p in products if p["id"] == product_id)
    compat = compat_by_product.get(product_id) or []
    vehicle_model = f"{compat[0]['vehicle_company']} {compat[0]['vehicle_model']}" if compat else ""
    rating = rng.choices([1, 2, 3, 4, 5], weights=[2, 4, 12, 34, 48], k=1)[0]
    title = rng.choice(REVIEW_TITLES)
    comment = rng.choice(REVIEW_COMMENTS)
    fitment_match = True if rating >= 4 else rng.choice([True, False])
    helpful = rng.randint(0, 40) if rng.random() < 0.6 else 0
    published = rng.random() > 0.05
    reviews.append(
        {
            "id": rv_id,
            "product_id": product_id,
            "customer_id": customer_id,
            "order_id": order_id,
            "rating": rating,
            "title": title,
            "comment": comment,
            "is_verified_purchase": verified,
            "is_published": published,
            "helpful_count": helpful,
            "fitment_match": fitment_match,
            "vehicle_model": vehicle_model,
            "reviewer_name": reviewer_name,
            "created_at": created,
        }
    )

assert len(reviews) == 100

rows_reviews = [
    [
        N(r["id"]),
        N(r["product_id"]),
        N(r["customer_id"]),
        N(r["order_id"]),
        N(r["rating"]),
        S(r["title"]),
        S(r["comment"]),
        B(r["is_verified_purchase"]),
        B(r["is_published"]),
        N(r["helpful_count"]),
        B(r["fitment_match"]),
        S(r["vehicle_model"]),
        S(r["reviewer_name"]),
        DT(r["created_at"]),
        # 15th column? see below
    ]
    for r in reviews
]
# The reviews table has 15 columns: id, product_id, customer_id, order_id, rating,
# title, comment, is_verified_purchase, is_published, helpful_count, fitment_match,
# vehicle_model, reviewer_name, created_at, updated_at
for r, row in zip(reviews, rows_reviews):
    row.append(DT(r["created_at"]))
assert all(len(r) == 15 for r in rows_reviews)


# ---------------------------------------------------------------------------
# 11. notifications (100 rows)
# ---------------------------------------------------------------------------
CHANNELS = ["sms", "email", "whatsapp", "push", "in_app"]
NOTIF_TYPES = ["order_update", "payment", "promotion", "stock_alert", "enquiry", "system"]
PRIORITIES = ["low", "normal", "normal", "normal", "high", "urgent"]
notifications = []
for nid in range(1, 101):
    kind = NOTIF_TYPES[(nid - 1) % len(NOTIF_TYPES)]
    created = rand_dt(datetime(2026, 8, 1, tzinfo=UTC), datetime(2026, 12, 22, 22, 0, tzinfo=UTC))
    if kind in ("order_update", "payment", "promotion"):
        target_type = "customer"
    else:
        target_type = "user"
    order = rng.choice(orders)
    invoice = rng.choice(invoices)
    product = rng.choice(products)
    enquiry = rng.choice(rows_enquiries)
    if kind == "order_update":
        channel = rng.choice(["sms", "whatsapp", "email", "push"])
        title = f"Order {order['order_number']} update"
        body = f"Your order {order['order_number']} is now {order['status']}. Track it anytime on the Track Order page."
        ref_type, ref_id = "order", order["id"]
        customer_id, user_id = order["customer_id"], None
        status = rng.choice(["sent", "delivered", "read", "failed"])
    elif kind == "payment":
        channel = rng.choice(["email", "sms", "whatsapp"])
        title = f"Payment update for {invoice['invoice_number']}"
        body = f"Payment of Rs. {invoice['amount_paid']:.2f} recorded against invoice {invoice['invoice_number']} (total Rs. {invoice['total_amount']:.2f})."
        ref_type, ref_id = "invoice", invoice["id"]
        customer_id, user_id = invoice["customer_id"], None
        status = rng.choice(["sent", "delivered", "read"])
    elif kind == "promotion":
        channel = rng.choice(["sms", "email", "push", "whatsapp"])
        title = rng.choice(["Festive offer on spare parts", "Weekend discount on engine oils", "Free delivery this week"])
        body = rng.choice([
            "Get up to 15% off on selected spare parts. Offer valid till this weekend.",
            "Fresh stock of genuine parts has arrived. Order via chatbot for live prices.",
            "Free home delivery on orders above Rs. 999. Shop now.",
        ])
        ref_type, ref_id = "product", product["id"]
        customer_id, user_id = rng.choice(customers)["id"], None
        status = rng.choice(["queued", "sent", "delivered", "read"])
    elif kind == "stock_alert":
        channel = rng.choice(["in_app", "email", "push"])
        title = f"Low stock: {product['name']}"
        body = f"{product['name']} ({product['part_number']}) is at {product['stock']} units, at or below the minimum alert level of {product['min_stock_alert']}."
        ref_type, ref_id = "product", product["id"]
        customer_id, user_id = None, ADMIN_ID
        status = rng.choice(["sent", "delivered", "read"])
    elif kind == "enquiry":
        channel = rng.choice(["in_app", "email"])
        title = "New open enquiry"
        body = rng.choice([
            "A customer asked for a part that is not in the catalogue. Please review the enquiry.",
            "An out-of-stock part was requested through the chatbot. Follow up with the customer.",
            "An unresolved product enquiry needs attention in the admin panel.",
        ])
        ref_type, ref_id = "enquiry", int(enquiry[0])
        customer_id, user_id = None, ADMIN_ID
        status = rng.choice(["queued", "sent", "read"])
    else:
        channel = rng.choice(["in_app", "email"])
        title = rng.choice(["Daily sales summary ready", "Inventory ledger reconciled", "Backup completed"])
        body = rng.choice([
            "Your daily business summary is ready in the admin dashboard.",
            "All stock movements for today are recorded in the inventory ledger.",
            "The database backup completed successfully.",
        ])
        ref_type, ref_id = "system", None
        customer_id, user_id = None, ADMIN_ID
        status = rng.choice(["sent", "delivered", "read"])
    sent_at = None
    read_at = None
    if status in ("sent", "delivered", "read"):
        sent_at = created + timedelta(seconds=rng.randint(5, 300))
        if sent_at > NOW:
            sent_at = NOW
    if status == "read":
        read_at = sent_at + timedelta(minutes=rng.randint(1, 240))
        if read_at > NOW:
            read_at = NOW
    notifications.append(
        {
            "id": nid,
            "customer_id": customer_id,
            "user_id": user_id,
            "channel": channel,
            "type": kind,
            "title": title,
            "body": body,
            "status": status,
            "priority": rng.choice(PRIORITIES),
            "reference_type": ref_type,
            "reference_id": ref_id,
            "sent_at": sent_at,
            "read_at": read_at,
            "created_at": created,
            "updated_at": read_at or sent_at or created,
        }
    )

assert len(notifications) == 100

rows_notifications = [
    [
        N(n["id"]),
        N(n["customer_id"]),
        N(n["user_id"]),
        S(n["channel"]),
        S(n["type"]),
        S(n["title"]),
        S(n["body"]),
        S(n["status"]),
        S(n["priority"]),
        S(n["reference_type"]),
        N(n["reference_id"]),
        DT(n["sent_at"]),
        DT(n["read_at"]),
        DT(n["created_at"]),
        DT(n["updated_at"]),
    ]
    for n in notifications
]
assert all(len(r) == 15 for r in rows_notifications)


# ---------------------------------------------------------------------------
# 12. audit_logs -- filler so that the grand total is exactly TARGET_ROWS
# ---------------------------------------------------------------------------
base_counts = {
    "users": len(rows_users),
    "categories": len(rows_categories),
    "products": len(rows_products),
    "vehicle_compatibility": len(rows_compat),
    "inventory": len(rows_inventory),
    "customers": len(rows_customers),
    "conversations": len(rows_conversations),
    "chat_messages": len(rows_chat_messages),
    "orders": len(rows_orders),
    "order_items": len(rows_order_items),
    "order_status_history": len(status_history),
    "enquiries": len(rows_enquiries),
    "suppliers": len(rows_suppliers),
    "purchase_orders": len(rows_purchase_orders),
    "purchase_order_items": len(rows_purchase_order_items),
    "invoices": len(rows_invoices),
    "payments": len(rows_payments),
    "product_reviews": len(rows_reviews),
    "notifications": len(rows_notifications),
}
audit_count = TARGET_ROWS - sum(base_counts.values())
assert audit_count >= 20, f"audit_logs would only have {audit_count} rows; adjust demo data sizes"

AUDIT_ACTIONS = [
    ("create", "product", "POST", "/api/admin/products", 201),
    ("update", "product", "PATCH", "/api/admin/products/{}", 200),
    ("price_update", "product", "PATCH", "/api/admin/products/{}/price", 200),
    ("stock_adjust", "product", "POST", "/api/admin/products/{}/stock", 200),
    ("status_change", "order", "PATCH", "/api/admin/orders/{}/status", 200),
    ("create", "order", "POST", "/api/chat/message", 200),
    ("update", "order", "PATCH", "/api/admin/orders/{}/status", 200),
    ("create", "purchase_order", "POST", "/api/admin/purchase-orders", 201),
    ("update", "purchase_order", "PATCH", "/api/admin/purchase-orders/{}", 200),
    ("create", "supplier", "POST", "/api/admin/suppliers", 201),
    ("update", "supplier", "PATCH", "/api/admin/suppliers/{}", 200),
    ("create", "payment", "POST", "/api/payments", 201),
    ("update", "invoice", "PATCH", "/api/admin/invoices/{}", 200),
    ("status_change", "enquiry", "PATCH", "/api/admin/enquiries/{}/status", 200),
    ("login", "user", "POST", "/api/admin/login", 200),
    ("logout", "user", "POST", "/api/admin/logout", 200),
    ("export", "product", "GET", "/api/admin/products/export", 200),
    ("delete", "product", "DELETE", "/api/admin/products/{}", 200),
]
ENTITY_TABLES = {
    "product": "id",
    "order": "id",
    "purchase_order": "id",
    "supplier": "id",
    "payment": "id",
    "invoice": "id",
    "enquiry": "id",
    "user": "id",
    "customer": "id",
}
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/605.1.15 Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/125.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148",
    "python-httpx/0.27",
]
audit_logs = []
for log_id in range(1, audit_count + 1):
    action, entity_type, method, path_tpl, default_status = AUDIT_ACTIONS[(log_id - 1) % len(AUDIT_ACTIONS)]
    created = rand_dt(datetime(2026, 8, 1, tzinfo=UTC), datetime(2026, 12, 22, 22, 0, tzinfo=UTC))
    # realistic entity id range per entity type
    ranges = {
        "product": (1, len(products)),
        "order": (1, len(orders)),
        "purchase_order": (1, len(purchase_orders)),
        "supplier": (1, len(suppliers)),
        "payment": (1, len(payments)),
        "invoice": (1, len(invoices)),
        "enquiry": (1, len(rows_enquiries)),
        "user": (1, len(users_raw)),
        "customer": (1, len(customers)),
    }
    lo, hi = ranges[entity_type]
    entity_id = rng.randint(lo, hi)
    path = path_tpl.format(entity_id) if "{}" in path_tpl else path_tpl
    old_values = None
    new_values = None
    if action == "price_update":
        p = products[entity_id - 1]
        old_values = {"selling_price": float(p["selling_price"])}
        new_values = {"selling_price": float(money(p["selling_price"] + Decimal("10.00")))}
    elif action == "status_change":
        if entity_type == "order":
            old_values = {"status": "new"}
            new_values = {"status": "confirmed"}
        else:
            old_values = {"status": "open"}
            new_values = {"status": "resolved"}
    elif action == "stock_adjust":
        p = products[entity_id - 1]
        old_values = {"stock": p["stock"]}
        new_values = {"stock": p["stock"] + rng.randint(-3, 10)}
    elif action == "update":
        old_values = {"is_active": True}
        new_values = {"is_active": rng.choice([True, False])}
    elif action == "create":
        new_values = {"created": True}
    elif action == "delete":
        old_values = {"deleted": False}
        new_values = {"deleted": True}
    status_code = default_status
    if log_id % 23 == 0:
        status_code = rng.choice([400, 404, 409])
    metadata = {"source": "admin_panel" if action not in ("create", "login", "logout") or entity_type != "order" else "chatbot",
                "request_id": f"req-{log_id:06d}"}
    audit_logs.append(
        {
            "id": log_id,
            "user_id": ADMIN_ID if rng.random() < 0.9 else None,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "old_values": old_values,
            "new_values": new_values,
            "ip_address": rng.choice(["127.0.0.1", "192.168.1.25", "10.0.0.14", "49.36.182.77"]),
            "user_agent": rng.choice(USER_AGENTS),
            "request_method": method,
            "request_path": path,
            "status_code": status_code,
            "duration_ms": rng.randint(4, 950),
            "created_at": created,
            "metadata": metadata,
        }
    )

rows_audit_logs = [
    [
        N(a["id"]),
        N(a["user_id"]),
        S(a["action"]),
        S(a["entity_type"]),
        N(a["entity_id"]),
        J(a["old_values"], jsonb=True),
        J(a["new_values"], jsonb=True),
        S(a["ip_address"]),
        S(a["user_agent"]),
        S(a["request_method"]),
        S(a["request_path"]),
        N(a["status_code"]),
        N(a["duration_ms"]),
        DT(a["created_at"]),
        J(a["metadata"], jsonb=True),
    ]
    for a in audit_logs
]
assert all(len(r) == 15 for r in rows_audit_logs)

counts = dict(base_counts)
counts["audit_logs"] = len(rows_audit_logs)
assert len(counts) == 20, len(counts)
assert sum(counts.values()) == TARGET_ROWS, f"total rows = {sum(counts.values())}, expected {TARGET_ROWS}"


# ---------------------------------------------------------------------------
# Write 01_schema.sql
# ---------------------------------------------------------------------------
SCHEMA_SQL = r"""-- ============================================================================
-- AutoParts Hub -- Supabase / PostgreSQL schema (20 tables)
-- Run this first in Supabase Dashboard -> SQL Editor -> New query -> Run.
-- WARNING: this drops and recreates all 20 tables (public schema).
-- ============================================================================
SET client_encoding = 'UTF8';

-- Clean slate (safe to re-run)
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS notifications CASCADE;
DROP TABLE IF EXISTS product_reviews CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS invoices CASCADE;
DROP TABLE IF EXISTS purchase_order_items CASCADE;
DROP TABLE IF EXISTS purchase_orders CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;
DROP TABLE IF EXISTS enquiries CASCADE;
DROP TABLE IF EXISTS order_status_history CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS chat_messages CASCADE;
DROP TABLE IF EXISTS conversations CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS inventory CASCADE;
DROP TABLE IF EXISTS vehicle_compatibility CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS users CASCADE;

-- ----------------------------------------------------------------------------
-- 1. users (admin accounts)
-- ----------------------------------------------------------------------------
CREATE TABLE users (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(120) NOT NULL,
  email           VARCHAR(255) NOT NULL,
  hashed_password VARCHAR(255) NOT NULL,
  role            VARCHAR(30)  NOT NULL DEFAULT 'admin',
  is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_users_email ON users (email);

-- ----------------------------------------------------------------------------
-- 2. categories
-- ----------------------------------------------------------------------------
CREATE TABLE categories (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  slug        VARCHAR(120) NOT NULL,
  description TEXT         NOT NULL DEFAULT '',
  icon        VARCHAR(40)  NOT NULL DEFAULT 'wrench',
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_categories_name ON categories (name);
CREATE UNIQUE INDEX ix_categories_slug ON categories (slug);

-- ----------------------------------------------------------------------------
-- 3. products
-- ----------------------------------------------------------------------------
CREATE TABLE products (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(200)  NOT NULL,
  part_number     VARCHAR(60)   NOT NULL,
  brand           VARCHAR(100)  NOT NULL DEFAULT '',
  category_id     INTEGER       NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
  purchase_price  NUMERIC(10,2) NOT NULL DEFAULT 0,
  selling_price   NUMERIC(10,2) NOT NULL DEFAULT 0,
  stock           INTEGER       NOT NULL DEFAULT 0,
  min_stock_alert INTEGER       NOT NULL DEFAULT 5,
  description     TEXT          NOT NULL DEFAULT '',
  image_url       VARCHAR(500)  NOT NULL DEFAULT '',
  is_active       BOOLEAN       NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_products_part_number ON products (part_number);
CREATE INDEX ix_products_name ON products (name);
CREATE INDEX ix_products_category_id ON products (category_id);
CREATE INDEX ix_products_is_active ON products (is_active);
CREATE INDEX ix_products_category_active ON products (category_id, is_active);
CREATE INDEX ix_products_brand ON products (brand);

-- ----------------------------------------------------------------------------
-- 4. vehicle_compatibility
-- ----------------------------------------------------------------------------
CREATE TABLE vehicle_compatibility (
  id              SERIAL PRIMARY KEY,
  product_id      INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  vehicle_company VARCHAR(80)  NOT NULL,
  vehicle_model   VARCHAR(120) NOT NULL,
  year_from       INTEGER,
  year_to         INTEGER,
  notes           VARCHAR(255) NOT NULL DEFAULT '',
  CONSTRAINT uq_product_vehicle UNIQUE (product_id, vehicle_company, vehicle_model)
);
CREATE INDEX ix_vehicle_compatibility_product_id ON vehicle_compatibility (product_id);
CREATE INDEX ix_vehicle_compat_lookup ON vehicle_compatibility (vehicle_company, vehicle_model);

-- ----------------------------------------------------------------------------
-- 5. inventory (stock movement ledger)
-- ----------------------------------------------------------------------------
CREATE TABLE inventory (
  id            SERIAL PRIMARY KEY,
  product_id    INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  change        INTEGER      NOT NULL,
  movement_type VARCHAR(30)  NOT NULL,
  reason        VARCHAR(255) NOT NULL DEFAULT '',
  reference     VARCHAR(80)  NOT NULL DEFAULT '',
  created_by    INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_inventory_product_id ON inventory (product_id);
CREATE INDEX ix_inventory_product_created ON inventory (product_id, created_at);

-- ----------------------------------------------------------------------------
-- 6. customers
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
  id         SERIAL PRIMARY KEY,
  name       VARCHAR(120) NOT NULL,
  mobile     VARCHAR(15)  NOT NULL,
  address    TEXT         NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_customers_mobile ON customers (mobile);

-- ----------------------------------------------------------------------------
-- 7. conversations
-- ----------------------------------------------------------------------------
CREATE TABLE conversations (
  id          SERIAL PRIMARY KEY,
  session_id  VARCHAR(64) NOT NULL,
  customer_id INTEGER     REFERENCES customers (id) ON DELETE SET NULL,
  state       JSON        NOT NULL DEFAULT '{}'::json,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_conversations_session_id ON conversations (session_id);
CREATE INDEX ix_conversations_customer_id ON conversations (customer_id);

-- ----------------------------------------------------------------------------
-- 8. chat_messages
-- ----------------------------------------------------------------------------
CREATE TABLE chat_messages (
  id              SERIAL PRIMARY KEY,
  conversation_id INTEGER     NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
  sender          VARCHAR(16) NOT NULL,
  message         TEXT        NOT NULL DEFAULT '',
  intent          VARCHAR(40),
  meta            JSON        NOT NULL DEFAULT '{}'::json,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_chat_messages_conversation_id ON chat_messages (conversation_id);
CREATE INDEX ix_chat_messages_conv_created ON chat_messages (conversation_id, created_at);

-- ----------------------------------------------------------------------------
-- 9. orders
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
  id               SERIAL PRIMARY KEY,
  order_number     VARCHAR(40)   NOT NULL,
  customer_id      INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  conversation_id  INTEGER       REFERENCES conversations (id) ON DELETE SET NULL,
  status           VARCHAR(20)   NOT NULL DEFAULT 'new',
  total_amount     NUMERIC(12,2) NOT NULL DEFAULT 0,
  delivery_type    VARCHAR(20)   NOT NULL DEFAULT 'delivery',
  delivery_address TEXT          NOT NULL DEFAULT '',
  notes            TEXT          NOT NULL DEFAULT '',
  created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_orders_order_number ON orders (order_number);
CREATE INDEX ix_orders_customer_id ON orders (customer_id);
CREATE INDEX ix_orders_status ON orders (status);
CREATE INDEX ix_orders_status_created ON orders (status, created_at);

-- ----------------------------------------------------------------------------
-- 10. order_items
-- ----------------------------------------------------------------------------
CREATE TABLE order_items (
  id           SERIAL PRIMARY KEY,
  order_id     INTEGER       NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
  product_id   INTEGER       NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
  product_name VARCHAR(200)  NOT NULL,
  part_number  VARCHAR(60)   NOT NULL,
  quantity     INTEGER       NOT NULL,
  unit_price   NUMERIC(10,2) NOT NULL,
  line_total   NUMERIC(12,2) NOT NULL
);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);
CREATE INDEX ix_order_items_product_id ON order_items (product_id);

-- ----------------------------------------------------------------------------
-- 11. order_status_history
-- ----------------------------------------------------------------------------
CREATE TABLE order_status_history (
  id         SERIAL PRIMARY KEY,
  order_id   INTEGER      NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
  status     VARCHAR(20)  NOT NULL,
  note       VARCHAR(255) NOT NULL DEFAULT '',
  changed_by INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_order_status_history_order_id ON order_status_history (order_id);
CREATE INDEX ix_order_history_order_created ON order_status_history (order_id, created_at);

-- ----------------------------------------------------------------------------
-- 12. enquiries
-- ----------------------------------------------------------------------------
CREATE TABLE enquiries (
  id                 SERIAL PRIMARY KEY,
  conversation_id    INTEGER     REFERENCES conversations (id) ON DELETE SET NULL,
  session_id         VARCHAR(64) NOT NULL DEFAULT '',
  query              TEXT        NOT NULL,
  intent             VARCHAR(40) NOT NULL DEFAULT 'search',
  matched_product_id INTEGER     REFERENCES products (id) ON DELETE SET NULL,
  status             VARCHAR(20) NOT NULL DEFAULT 'open',
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at        TIMESTAMPTZ
);
CREATE INDEX ix_enquiries_session_id ON enquiries (session_id);
CREATE INDEX ix_enquiries_status ON enquiries (status);
CREATE INDEX ix_enquiries_status_created ON enquiries (status, created_at);
CREATE INDEX ix_enquiries_conversation_id ON enquiries (conversation_id);
CREATE INDEX ix_enquiries_matched_product_id ON enquiries (matched_product_id);

-- ============================================================================
-- New business tables (8 tables x 15 columns each)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 13. suppliers (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE suppliers (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(160) NOT NULL,
  contact_person  VARCHAR(120) NOT NULL,
  email           VARCHAR(160) NOT NULL,
  phone           VARCHAR(20)  NOT NULL,
  address         TEXT         NOT NULL,
  city            VARCHAR(80)  NOT NULL,
  state           VARCHAR(80)  NOT NULL,
  pincode         VARCHAR(10)  NOT NULL,
  gstin           VARCHAR(20)  NOT NULL,
  payment_terms   VARCHAR(60)  NOT NULL,
  lead_time_days  INTEGER      NOT NULL DEFAULT 0,
  rating          NUMERIC(2,1) NOT NULL DEFAULT 0,
  is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_suppliers_name ON suppliers (name);
CREATE UNIQUE INDEX ix_suppliers_email ON suppliers (email);
CREATE UNIQUE INDEX ix_suppliers_gstin ON suppliers (gstin);
CREATE INDEX ix_suppliers_city ON suppliers (city);
CREATE INDEX ix_suppliers_is_active ON suppliers (is_active);

-- ----------------------------------------------------------------------------
-- 14. purchase_orders (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE purchase_orders (
  id            SERIAL PRIMARY KEY,
  po_number     VARCHAR(40)   NOT NULL,
  supplier_id   INTEGER       NOT NULL REFERENCES suppliers (id) ON DELETE RESTRICT,
  status        VARCHAR(20)   NOT NULL DEFAULT 'draft',
  order_date    DATE          NOT NULL,
  expected_date DATE          NOT NULL,
  received_date DATE,
  subtotal      NUMERIC(12,2) NOT NULL DEFAULT 0,
  tax_amount    NUMERIC(12,2) NOT NULL DEFAULT 0,
  shipping_cost NUMERIC(12,2) NOT NULL DEFAULT 0,
  total_amount  NUMERIC(12,2) NOT NULL DEFAULT 0,
  currency      VARCHAR(3)    NOT NULL DEFAULT 'INR',
  notes         TEXT          NOT NULL DEFAULT '',
  created_by    INTEGER       REFERENCES users (id) ON DELETE SET NULL,
  created_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_purchase_orders_po_number ON purchase_orders (po_number);
CREATE INDEX ix_purchase_orders_supplier_id ON purchase_orders (supplier_id);
CREATE INDEX ix_purchase_orders_status ON purchase_orders (status);
CREATE INDEX ix_purchase_orders_order_date ON purchase_orders (order_date);

-- ----------------------------------------------------------------------------
-- 15. purchase_order_items (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE purchase_order_items (
  id                 SERIAL PRIMARY KEY,
  purchase_order_id  INTEGER       NOT NULL REFERENCES purchase_orders (id) ON DELETE CASCADE,
  product_id         INTEGER       NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
  part_number        VARCHAR(60)   NOT NULL,
  product_name       VARCHAR(200)  NOT NULL,
  quantity           INTEGER       NOT NULL,
  received_quantity  INTEGER       NOT NULL DEFAULT 0,
  unit_cost          NUMERIC(10,2) NOT NULL,
  tax_rate           NUMERIC(5,2)  NOT NULL DEFAULT 18,
  line_total         NUMERIC(12,2) NOT NULL,
  warehouse_location VARCHAR(60)   NOT NULL DEFAULT '',
  batch_number       VARCHAR(40)   NOT NULL DEFAULT '',
  condition          VARCHAR(20)   NOT NULL DEFAULT 'new',
  notes              VARCHAR(255)  NOT NULL DEFAULT '',
  created_at         TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE INDEX ix_po_items_po_id ON purchase_order_items (purchase_order_id);
CREATE INDEX ix_po_items_product_id ON purchase_order_items (product_id);

-- ----------------------------------------------------------------------------
-- 16. invoices (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE invoices (
  id              SERIAL PRIMARY KEY,
  invoice_number  VARCHAR(40)   NOT NULL,
  order_id        INTEGER       REFERENCES orders (id) ON DELETE SET NULL,
  customer_id     INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  invoice_date    DATE          NOT NULL,
  due_date        DATE          NOT NULL,
  status          VARCHAR(20)   NOT NULL DEFAULT 'unpaid',
  subtotal        NUMERIC(12,2) NOT NULL DEFAULT 0,
  discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
  tax_amount      NUMERIC(12,2) NOT NULL DEFAULT 0,
  shipping_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
  total_amount    NUMERIC(12,2) NOT NULL DEFAULT 0,
  amount_paid     NUMERIC(12,2) NOT NULL DEFAULT 0,
  payment_method  VARCHAR(20)   NOT NULL DEFAULT 'upi',
  created_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_invoices_invoice_number ON invoices (invoice_number);
CREATE INDEX ix_invoices_order_id ON invoices (order_id);
CREATE INDEX ix_invoices_customer_id ON invoices (customer_id);
CREATE INDEX ix_invoices_status ON invoices (status);
CREATE INDEX ix_invoices_invoice_date ON invoices (invoice_date);

-- ----------------------------------------------------------------------------
-- 17. payments (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE payments (
  id                SERIAL PRIMARY KEY,
  payment_reference VARCHAR(50)   NOT NULL,
  invoice_id        INTEGER       NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
  order_id          INTEGER       REFERENCES orders (id) ON DELETE SET NULL,
  customer_id       INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  amount            NUMERIC(12,2) NOT NULL,
  currency          VARCHAR(3)    NOT NULL DEFAULT 'INR',
  method            VARCHAR(20)   NOT NULL,
  status            VARCHAR(20)   NOT NULL DEFAULT 'pending',
  gateway           VARCHAR(30)   NOT NULL DEFAULT 'razorpay',
  transaction_id    VARCHAR(60)   NOT NULL,
  paid_at           TIMESTAMPTZ,
  refunded_amount   NUMERIC(12,2) NOT NULL DEFAULT 0,
  notes             TEXT          NOT NULL DEFAULT '',
  created_at        TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_payments_payment_reference ON payments (payment_reference);
CREATE INDEX ix_payments_invoice_id ON payments (invoice_id);
CREATE INDEX ix_payments_order_id ON payments (order_id);
CREATE INDEX ix_payments_customer_id ON payments (customer_id);
CREATE INDEX ix_payments_status ON payments (status);

-- ----------------------------------------------------------------------------
-- 18. product_reviews (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE product_reviews (
  id                   SERIAL PRIMARY KEY,
  product_id           INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  customer_id          INTEGER      REFERENCES customers (id) ON DELETE SET NULL,
  order_id             INTEGER      REFERENCES orders (id) ON DELETE SET NULL,
  rating               INTEGER      NOT NULL CHECK (rating BETWEEN 1 AND 5),
  title                VARCHAR(160) NOT NULL DEFAULT '',
  comment              TEXT         NOT NULL DEFAULT '',
  is_verified_purchase BOOLEAN      NOT NULL DEFAULT FALSE,
  is_published         BOOLEAN      NOT NULL DEFAULT TRUE,
  helpful_count        INTEGER      NOT NULL DEFAULT 0,
  fitment_match        BOOLEAN,
  vehicle_model        VARCHAR(160) NOT NULL DEFAULT '',
  reviewer_name        VARCHAR(120) NOT NULL DEFAULT '',
  created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_product_reviews_product_id ON product_reviews (product_id);
CREATE INDEX ix_product_reviews_customer_id ON product_reviews (customer_id);
CREATE INDEX ix_product_reviews_order_id ON product_reviews (order_id);
CREATE INDEX ix_product_reviews_rating ON product_reviews (rating);
CREATE INDEX ix_product_reviews_published ON product_reviews (is_published);

-- ----------------------------------------------------------------------------
-- 19. notifications (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE notifications (
  id             SERIAL PRIMARY KEY,
  customer_id    INTEGER      REFERENCES customers (id) ON DELETE CASCADE,
  user_id        INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  channel        VARCHAR(20)  NOT NULL,
  type           VARCHAR(30)  NOT NULL,
  title          VARCHAR(200) NOT NULL,
  body           TEXT         NOT NULL,
  status         VARCHAR(20)  NOT NULL DEFAULT 'queued',
  priority       VARCHAR(20)  NOT NULL DEFAULT 'normal',
  reference_type VARCHAR(30)  NOT NULL DEFAULT '',
  reference_id   INTEGER,
  sent_at        TIMESTAMPTZ,
  read_at        TIMESTAMPTZ,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_notifications_customer_id ON notifications (customer_id);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);
CREATE INDEX ix_notifications_status ON notifications (status);
CREATE INDEX ix_notifications_type ON notifications (type);
CREATE INDEX ix_notifications_created_at ON notifications (created_at);

-- ----------------------------------------------------------------------------
-- 20. audit_logs (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE audit_logs (
  id             SERIAL PRIMARY KEY,
  user_id        INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  action         VARCHAR(40)  NOT NULL,
  entity_type    VARCHAR(40)  NOT NULL,
  entity_id      INTEGER,
  old_values     JSONB,
  new_values     JSONB,
  ip_address     VARCHAR(45)  NOT NULL DEFAULT '',
  user_agent     VARCHAR(255) NOT NULL DEFAULT '',
  request_method VARCHAR(10)  NOT NULL DEFAULT '',
  request_path   VARCHAR(255) NOT NULL DEFAULT '',
  status_code    INTEGER      NOT NULL DEFAULT 200,
  duration_ms    INTEGER      NOT NULL DEFAULT 0,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  metadata       JSONB        NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);
CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

-- ----------------------------------------------------------------------------
-- Row Level Security: enabled with no policies, so Supabase's anon /
-- authenticated Data API keys cannot read or write these tables.
-- The FastAPI backend connects directly with the Postgres connection string
-- (postgres role, table owner) and is unaffected by RLS.
-- If you WANT Supabase Data API access, add policies or disable RLS per table.
-- ----------------------------------------------------------------------------
ALTER TABLE users                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories            ENABLE ROW LEVEL SECURITY;
ALTER TABLE products              ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicle_compatibility ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory             ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers             ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations         ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages         ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders                ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items           ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_status_history  ENABLE ROW LEVEL SECURITY;
ALTER TABLE enquiries             ENABLE ROW LEVEL SECURITY;
ALTER TABLE suppliers             ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_orders       ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_order_items  ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices              ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments              ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_reviews       ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications         ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs            ENABLE ROW LEVEL SECURITY;
"""

(HERE / "01_schema.sql").write_text(SCHEMA_SQL, encoding="utf-8", newline="\n")

# ---------------------------------------------------------------------------
# Write 02_seed.sql
# ---------------------------------------------------------------------------
seed_parts: list[str] = []
seed_parts.append(
    "-- ============================================================================\n"
    "-- AutoParts Hub -- Supabase / PostgreSQL seed data\n"
    f"-- Generated by generate_supabase_dataset.py (deterministic, seed={SEED})\n"
    f"-- Total: {TARGET_ROWS} rows across 20 tables.\n"
    "-- Run 01_schema.sql FIRST, then run this file in Supabase SQL Editor.\n"
    "-- ============================================================================\n"
    "SET client_encoding = 'UTF8';\n"
    "BEGIN;\n"
)

TABLES: list[tuple[str, list[str], list[list[str]]]] = [
    ("users", ["id", "name", "email", "hashed_password", "role", "is_active", "created_at"], rows_users),
    ("categories", ["id", "name", "slug", "description", "icon", "created_at"], rows_categories),
    (
        "products",
        [
            "id", "name", "part_number", "brand", "category_id", "purchase_price", "selling_price",
            "stock", "min_stock_alert", "description", "image_url", "is_active", "created_at", "updated_at",
        ],
        rows_products,
    ),
    (
        "vehicle_compatibility",
        ["id", "product_id", "vehicle_company", "vehicle_model", "year_from", "year_to", "notes"],
        rows_compat,
    ),
    (
        "inventory",
        ["id", "product_id", "change", "movement_type", "reason", "reference", "created_by", "created_at"],
        rows_inventory,
    ),
    ("customers", ["id", "name", "mobile", "address", "created_at", "updated_at"], rows_customers),
    (
        "conversations",
        ["id", "session_id", "customer_id", "state", "created_at", "updated_at"],
        rows_conversations,
    ),
    (
        "chat_messages",
        ["id", "conversation_id", "sender", "message", "intent", "meta", "created_at"],
        rows_chat_messages,
    ),
    (
        "orders",
        [
            "id", "order_number", "customer_id", "conversation_id", "status", "total_amount",
            "delivery_type", "delivery_address", "notes", "created_at", "updated_at",
        ],
        rows_orders,
    ),
    (
        "order_items",
        ["id", "order_id", "product_id", "product_name", "part_number", "quantity", "unit_price", "line_total"],
        rows_order_items,
    ),
    (
        "order_status_history",
        ["id", "order_id", "status", "note", "changed_by", "created_at"],
        status_history,
    ),
    (
        "enquiries",
        [
            "id", "conversation_id", "session_id", "query", "intent", "matched_product_id",
            "status", "created_at", "resolved_at",
        ],
        rows_enquiries,
    ),
    (
        "suppliers",
        [
            "id", "name", "contact_person", "email", "phone", "address", "city", "state", "pincode",
            "gstin", "payment_terms", "lead_time_days", "rating", "is_active", "created_at",
        ],
        rows_suppliers,
    ),
    (
        "purchase_orders",
        [
            "id", "po_number", "supplier_id", "status", "order_date", "expected_date", "received_date",
            "subtotal", "tax_amount", "shipping_cost", "total_amount", "currency", "notes",
            "created_by", "created_at",
        ],
        rows_purchase_orders,
    ),
    (
        "purchase_order_items",
        [
            "id", "purchase_order_id", "product_id", "part_number", "product_name", "quantity",
            "received_quantity", "unit_cost", "tax_rate", "line_total", "warehouse_location",
            "batch_number", "condition", "notes", "created_at",
        ],
        rows_purchase_order_items,
    ),
    (
        "invoices",
        [
            "id", "invoice_number", "order_id", "customer_id", "invoice_date", "due_date", "status",
            "subtotal", "discount_amount", "tax_amount", "shipping_amount", "total_amount",
            "amount_paid", "payment_method", "created_at",
        ],
        rows_invoices,
    ),
    (
        "payments",
        [
            "id", "payment_reference", "invoice_id", "order_id", "customer_id", "amount", "currency",
            "method", "status", "gateway", "transaction_id", "paid_at", "refunded_amount", "notes",
            "created_at",
        ],
        rows_payments,
    ),
    (
        "product_reviews",
        [
            "id", "product_id", "customer_id", "order_id", "rating", "title", "comment",
            "is_verified_purchase", "is_published", "helpful_count", "fitment_match",
            "vehicle_model", "reviewer_name", "created_at", "updated_at",
        ],
        rows_reviews,
    ),
    (
        "notifications",
        [
            "id", "customer_id", "user_id", "channel", "type", "title", "body", "status", "priority",
            "reference_type", "reference_id", "sent_at", "read_at", "created_at", "updated_at",
        ],
        rows_notifications,
    ),
    (
        "audit_logs",
        [
            "id", "user_id", "action", "entity_type", "entity_id", "old_values", "new_values",
            "ip_address", "user_agent", "request_method", "request_path", "status_code",
            "duration_ms", "created_at", "metadata",
        ],
        rows_audit_logs,
    ),
]

for table, columns, table_rows in TABLES:
    seed_parts.append(f"-- {table}: {len(table_rows)} row(s)\n")
    seed_parts.append(insert_sql(table, columns, table_rows))

seed_parts.append("COMMIT;\n\n")

# Reset sequences so future inserts from the app do not collide with seeded ids
seed_parts.append("-- Reset serial sequences to MAX(id) + 1\n")
for table, _, table_rows in TABLES:
    seed_parts.append(
        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
        f"COALESCE((SELECT MAX(id) FROM {table}), 0) + 1, false);\n"
    )

seed_parts.append("\n-- Row count summary (should total 2000)\n")
seed_parts.append("SELECT 'users' AS table_name, COUNT(*) AS rows FROM users\n")
for table, _, _ in TABLES[1:]:
    seed_parts.append(f"UNION ALL SELECT '{table}', COUNT(*) FROM {table}\n")
seed_parts.append("ORDER BY table_name;\n")

(HERE / "02_seed.sql").write_text("".join(seed_parts), encoding="utf-8", newline="\n")

# ---------------------------------------------------------------------------
# Write 03_verify.sql
# ---------------------------------------------------------------------------
verify_sql = """-- ============================================================================
-- AutoParts Hub -- Supabase dataset verification
-- Expected: 20 tables, 2000 total rows.
-- New business tables each have exactly 15 columns.
-- ============================================================================
SELECT table_name, COUNT(*) AS columns
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN (
    'users','categories','products','vehicle_compatibility','inventory','customers',
    'conversations','chat_messages','orders','order_items','order_status_history','enquiries',
    'suppliers','purchase_orders','purchase_order_items','invoices','payments',
    'product_reviews','notifications','audit_logs'
  )
GROUP BY table_name
ORDER BY table_name;

SELECT 'users' AS table_name, COUNT(*) AS rows FROM users
UNION ALL SELECT 'categories', COUNT(*) FROM categories
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'vehicle_compatibility', COUNT(*) FROM vehicle_compatibility
UNION ALL SELECT 'inventory', COUNT(*) FROM inventory
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'conversations', COUNT(*) FROM conversations
UNION ALL SELECT 'chat_messages', COUNT(*) FROM chat_messages
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'order_status_history', COUNT(*) FROM order_status_history
UNION ALL SELECT 'enquiries', COUNT(*) FROM enquiries
UNION ALL SELECT 'suppliers', COUNT(*) FROM suppliers
UNION ALL SELECT 'purchase_orders', COUNT(*) FROM purchase_orders
UNION ALL SELECT 'purchase_order_items', COUNT(*) FROM purchase_order_items
UNION ALL SELECT 'invoices', COUNT(*) FROM invoices
UNION ALL SELECT 'payments', COUNT(*) FROM payments
UNION ALL SELECT 'product_reviews', COUNT(*) FROM product_reviews
UNION ALL SELECT 'notifications', COUNT(*) FROM notifications
UNION ALL SELECT 'audit_logs', COUNT(*) FROM audit_logs
ORDER BY table_name;

-- Grand total (expected 2000)
SELECT SUM(rows) AS total_rows FROM (
  SELECT COUNT(*) AS rows FROM users
  UNION ALL SELECT COUNT(*) FROM categories
  UNION ALL SELECT COUNT(*) FROM products
  UNION ALL SELECT COUNT(*) FROM vehicle_compatibility
  UNION ALL SELECT COUNT(*) FROM inventory
  UNION ALL SELECT COUNT(*) FROM customers
  UNION ALL SELECT COUNT(*) FROM conversations
  UNION ALL SELECT COUNT(*) FROM chat_messages
  UNION ALL SELECT COUNT(*) FROM orders
  UNION ALL SELECT COUNT(*) FROM order_items
  UNION ALL SELECT COUNT(*) FROM order_status_history
  UNION ALL SELECT COUNT(*) FROM enquiries
  UNION ALL SELECT COUNT(*) FROM suppliers
  UNION ALL SELECT COUNT(*) FROM purchase_orders
  UNION ALL SELECT COUNT(*) FROM purchase_order_items
  UNION ALL SELECT COUNT(*) FROM invoices
  UNION ALL SELECT COUNT(*) FROM payments
  UNION ALL SELECT COUNT(*) FROM product_reviews
  UNION ALL SELECT COUNT(*) FROM notifications
  UNION ALL SELECT COUNT(*) FROM audit_logs
) AS counts;

-- Data integrity checks (all should return 0 rows)
SELECT p.id, p.part_number, p.stock, SUM(i.change) AS ledger_balance
FROM products p
JOIN inventory i ON i.product_id = p.id
GROUP BY p.id, p.part_number, p.stock
HAVING p.stock <> SUM(i.change);

SELECT o.id, o.order_number, o.total_amount, SUM(oi.line_total) AS items_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
GROUP BY o.id, o.order_number, o.total_amount
HAVING o.total_amount <> SUM(oi.line_total);

SELECT po.id, po.po_number, po.total_amount, SUM(poi.line_total) AS items_total
FROM purchase_orders po
JOIN purchase_order_items poi ON poi.purchase_order_id = po.id
GROUP BY po.id, po.po_number, po.total_amount
HAVING po.total_amount < SUM(poi.line_total);
"""
(HERE / "03_verify.sql").write_text(verify_sql, encoding="utf-8", newline="\n")

# ---------------------------------------------------------------------------
# Summary + machine-readable manifest
# ---------------------------------------------------------------------------
column_counts = {
    "users": 7, "categories": 6, "products": 14, "vehicle_compatibility": 7, "inventory": 8,
    "customers": 6, "conversations": 6, "chat_messages": 7, "orders": 11, "order_items": 8,
    "order_status_history": 6, "enquiries": 9, "suppliers": 15, "purchase_orders": 15,
    "purchase_order_items": 15, "invoices": 15, "payments": 15, "product_reviews": 15,
    "notifications": 15, "audit_logs": 15,
}
manifest = {
    "generated_at": NOW.isoformat(),
    "seed": SEED,
    "tables": {
        t: {"rows": counts[t], "columns": column_counts[t]} for t in column_counts
    },
    "totals": {"tables": len(counts), "rows": sum(counts.values())},
}
(HERE / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

print("Generated Supabase dataset files in", HERE)
print(f"Tables: {len(counts)}  Rows: {sum(counts.values())}")
for t, c in counts.items():
    print(f"  {t:24s} rows={c:4d}  cols={column_counts[t]}")
print("Files: 01_schema.sql, 02_seed.sql, 03_verify.sql, dataset_manifest.json")
