"""Chatbot + order-flow tests covering the 12 real-world scenarios from the spec."""
from __future__ import annotations

import re

import pytest

from app.chatbot import engine as engine_module
from app.config import settings

ORDER_RE = re.compile(r"^ORD-\d{8}-[A-Z0-9]{4}$")


def _product_by_part(client, part_number: str) -> dict:
    response = client.get("/api/products", params={"q": part_number, "page_size": 60})
    assert response.status_code == 200
    for item in response.json()["items"]:
        if item["part_number"] == part_number:
            return item
    raise AssertionError(f"Product {part_number} not found via public API")


# ===========================================================================
# Scenario 1: search by product name
# ===========================================================================
def test_scenario_01_search_by_product_name(chat):
    data = chat("Mujhe brake shoe chahiye")
    assert data["intent"] == "search"
    assert data["stage"] == "awaiting_selection"
    assert 1 <= len(data["products"]) <= 5
    assert all(p["category_name"] == "Brake Shoe" for p in data["products"])
    # Multi-result replies list options; exact prices/stock are on the product cards
    assert "Brake Shoe" in data["reply"]
    assert f"1-{len(data['products'])}" in data["reply"]
    first = data["products"][0]
    assert first["selling_price"] > 0
    assert "selling_price" in first and "stock" in first
    assert data["quick_replies"] == [str(i) for i in range(1, len(data["products"]) + 1)]


# ===========================================================================
# Scenario 2: search by part number
# ===========================================================================
def test_scenario_02_search_by_part_number(chat):
    data = chat("AP-CLP-1037 available hai?")
    assert data["intent"] == "search"
    assert [p["part_number"] for p in data["products"]] == ["AP-CLP-1037"]
    assert data["products"][0]["name"] == "Hero Splendor Plus Clutch Plate Kit"
    assert data["products"][0]["selling_price"] == 590.0
    assert "590" in data["reply"]
    assert "Stock: 22" in data["reply"]


# ===========================================================================
# Scenario 3: search by vehicle model
# ===========================================================================
@pytest.mark.parametrize(
    "message,part_number,vehicle",
    [
        ("Honda Activa 6G ka brake shoe chahiye", "AP-BSH-1024", "Honda Activa 6G"),
        ("Mere paas Pulsar 150 hai, iska air filter available hai?", "AP-AFL-1018", "Bajaj Pulsar 150"),
        ("Hero Splendor ke engine oil ka price?", "AP-OIL-1001", "Hero Splendor Plus"),
    ],
)
def test_scenario_03_search_by_vehicle_model(chat, message, part_number, vehicle):
    data = chat(message)
    assert data["intent"] == "search"
    assert data["products"], data["reply"]
    assert data["products"][0]["part_number"] == part_number
    compat = [f"{c['vehicle_company']} {c['vehicle_model']}" for c in data["products"][0]["compatibility"]]
    assert vehicle in compat
    assert vehicle in data["reply"]
    # No unverified-suggestion warning for verified fitments
    assert "not verified" not in data["reply"]


# ===========================================================================
# Scenario 4: incomplete / misspelled product name
# ===========================================================================
@pytest.mark.parametrize(
    "message,part_number",
    [
        ("Activa ka break shoe chahiye", "AP-BSH-1024"),   # "break shoe" typo
        ("Splendor clutch pla", "AP-CLP-1037"),            # truncated "plate"
    ],
)
def test_scenario_04_incomplete_product_name(chat, message, part_number):
    data = chat(message)
    assert data["intent"] == "search"
    assert data["products"], data["reply"]
    assert data["products"][0]["part_number"] == part_number
    assert data["stage"] == "awaiting_selection"


# ===========================================================================
# Scenario 5: unavailable product (not in catalogue + out of stock)
# ===========================================================================
def test_scenario_05_unavailable_product_not_in_catalogue(chat, client, admin_headers):
    data = chat("Splendor ka turbocharger chahiye")
    assert data["intent"] == "search"
    assert data["products"] == []
    assert "couldn't find" in data["reply"]
    assert data["stage"] == "idle"

    # The unresolved enquiry is logged for the admin
    response = client.get("/api/admin/enquiries", params={"status": "open"}, headers=admin_headers)
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["query"] == "Splendor ka turbocharger chahiye"
    assert items[0]["status"] == "open"
    assert items[0]["matched_product_id"] is None


def test_scenario_05_out_of_stock_product_is_reported(chat):
    data = chat("Pulsar 150 ka silencer chahiye")
    assert data["products"][0]["part_number"] == "AP-SLN-1095"
    assert data["products"][0]["stock"] == 0
    assert data["products"][0]["in_stock"] is False
    assert "out of stock" in data["reply"]

    # Selecting an out-of-stock product is refused
    selected = chat(action="select_product", product_id=data["products"][0]["id"])
    assert "out of stock" in selected["reply"]
    assert selected["stage"] == "idle"
    assert selected["products"] == []


# ===========================================================================
# Scenario 6 + 7: admin updates price -> customer immediately sees new price
# ===========================================================================
def test_scenario_06_07_price_update_reflected_immediately(chat, client, admin_headers):
    product = _product_by_part(client, "AP-CLP-1037")
    pid = product["id"]

    # Before the update the chatbot quotes the seeded price
    before = chat("Splendor ka clutch plate kitne ka hai?", session_id="price-before")
    assert before["products"][0]["selling_price"] == 590.0
    assert "590" in before["reply"]

    # Scenario 6: admin updates the price
    response = client.patch(
        f"/api/admin/products/{pid}/price",
        json={"selling_price": 649, "purchase_price": 410},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["selling_price"] == 649.0
    assert updated["purchase_price"] == 410.0

    # Scenario 7: the very next customer message shows the updated price
    after = chat("Splendor ka clutch plate kitne ka hai?", session_id="price-after")
    assert after["products"][0]["selling_price"] == 649.0
    assert "649" in after["reply"]
    assert "590" not in after["reply"]

    # Public catalogue endpoint also returns the new price, never the purchase price
    public = client.get(f"/api/products/{pid}")
    assert public.status_code == 200
    assert public.json()["selling_price"] == 649.0
    assert "purchase_price" not in public.json()


# ===========================================================================
# Scenario 8: admin updates stock -> chatbot reports live stock
# ===========================================================================
def test_scenario_08_stock_update_reflected_in_chat_and_ledger(chat, client, admin_headers):
    product = _product_by_part(client, "AP-BSH-1023")
    pid = product["id"]
    assert product["stock"] == 42

    # Set absolute stock
    response = client.patch(
        f"/api/admin/products/{pid}/stock",
        json={"stock": 7, "reason": "Physical stock count"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["stock"] == 7
    assert response.json()["low_stock"] is False  # min_stock_alert for this product is 5, so 7 is still fine

    data = chat("Splendor ka brake shoe chahiye")
    assert data["products"][0]["stock"] == 7
    assert "Stock: 7 available" in data["reply"]

    # Relative adjustment
    adjust = client.post(
        f"/api/admin/products/{pid}/stock/adjust",
        json={"change": -2, "reason": "Damaged in transit"},
        headers=admin_headers,
    )
    assert adjust.status_code == 200
    assert adjust.json()["stock"] == 5
    assert adjust.json()["low_stock"] is True

    # Cannot go below zero
    too_much = client.post(
        f"/api/admin/products/{pid}/stock/adjust",
        json={"change": -99, "reason": "Invalid"},
        headers=admin_headers,
    )
    assert too_much.status_code == 400

    # Ledger records both changes
    movements = client.get(
        "/api/admin/inventory/movements", params={"product_id": pid}, headers=admin_headers
    ).json()["items"]
    changes = sorted((m["change"], m["movement_type"]) for m in movements if m["reference"] != "seed")
    assert changes == [(-35, "adjustment"), (-2, "out")]
    assert any(m["change"] == 42 and m["movement_type"] == "in" and m["reference"] == "seed" for m in movements)

    # Chat reflects the latest stock immediately
    latest = chat("Splendor ka brake shoe chahiye", session_id="stock-check-2")
    assert latest["products"][0]["stock"] == 5
    assert "Stock: 5 available" in latest["reply"]


# ===========================================================================
# Scenario 9: customer tries to order more than available stock
# ===========================================================================
def test_scenario_09_order_more_than_available_stock(chat, client, admin_headers):
    first = chat("Splendor ka brake shoe chahiye", session_id="oversell-1")
    pid = first["products"][0]["id"]
    assert first["products"][0]["stock"] == 42

    selected = chat(action="select_product", product_id=pid, session_id="oversell-1")
    assert selected["stage"] == "awaiting_quantity"

    # Asking for more than stock keeps the bot in the quantity step
    too_many = chat("50", session_id="oversell-1")
    assert too_many["stage"] == "awaiting_quantity"
    assert "only 42 pieces" in too_many["reply"]
    assert too_many["order"] is None

    # More than the per-order cap is rejected as well
    over_cap = chat("150", session_id="oversell-1")
    assert over_cap["stage"] == "awaiting_quantity"
    assert "between 1 and 99" in over_cap["reply"]

    # A valid quantity is accepted
    ok = chat("10", session_id="oversell-1")
    assert ok["stage"] == "awaiting_name"
    assert "10 piece" in ok["reply"]

    # --- race condition: stock drops between selection and confirmation ---
    first = chat("Splendor ka clutch plate chahiye", session_id="oversell-2")
    pid2 = first["products"][0]["id"]
    chat(action="select_product", product_id=pid2, session_id="oversell-2")
    chat("2", session_id="oversell-2")
    chat("Rahul Sharma", session_id="oversell-2")
    chat("9876543210", session_id="oversell-2")
    confirm = chat("pickup", session_id="oversell-2")
    assert confirm["stage"] == "awaiting_confirm"

    # Admin reduces stock to 1 while the customer is on the summary screen
    client.patch(f"/api/admin/products/{pid2}/stock", json={"stock": 1}, headers=admin_headers)
    rejected = chat("haan", session_id="oversell-2")
    assert rejected["order"] is None
    assert rejected["stage"] == "awaiting_quantity"
    assert "Only 1 piece" in rejected["reply"]

    # No order was created
    orders = client.get("/api/admin/orders", headers=admin_headers).json()
    assert orders["total"] == 0


# ===========================================================================
# Scenario 10: customer places an order successfully
# ===========================================================================
def test_scenario_10_place_order_successfully(chat, client, admin_headers):
    sid = "order-success"
    first = chat("Splendor ka clutch plate kitne ka hai?", session_id=sid)
    assert first["products"][0]["part_number"] == "AP-CLP-1037"
    pid = first["products"][0]["id"]

    selected = chat(action="select_product", product_id=pid, session_id=sid)
    assert selected["stage"] == "awaiting_quantity"
    assert "590" in selected["reply"]

    qty = chat("2", session_id=sid)
    assert qty["stage"] == "awaiting_name"
    name = chat("Mera naam Rahul Sharma hai", session_id=sid)
    assert name["stage"] == "awaiting_mobile"
    assert "Rahul Sharma" in name["reply"]
    mobile = chat("9876543210", session_id=sid)
    assert mobile["stage"] == "awaiting_delivery_type"
    delivery = chat("Home Delivery", session_id=sid)
    assert delivery["stage"] == "awaiting_address"
    address = chat("Flat 5, Shanti Apartments, FC Road, Pune 411004", session_id=sid)
    assert address["stage"] == "awaiting_confirm"
    assert "Order summary" in address["reply"]
    assert "₹1,180.00" in address["reply"]

    done = chat("haan", session_id=sid)
    assert done["intent"] == "order_created"
    assert done["stage"] == "idle"
    order = done["order"]
    assert ORDER_RE.match(order["order_number"])
    assert order["status"] == "new"
    assert order["status_label"] == "New"
    assert order["total_amount"] == 1180.0
    assert order["delivery_type"] == "delivery"
    assert order["delivery_address"] == "Flat 5, Shanti Apartments, FC Road, Pune 411004"
    assert order["customer_name"] == "Rahul Sharma"
    assert order["mobile"] == "9876543210"
    assert order["items"][0]["part_number"] == "AP-CLP-1037"
    assert order["items"][0]["quantity"] == 2
    assert order["items"][0]["unit_price"] == 590.0
    assert order["items"][0]["line_total"] == 1180.0
    assert [h["status"] for h in order["status_history"]] == ["new"]
    assert order["status_history"][0]["note"] == "Order placed via chatbot"
    assert order["order_number"] in done["reply"]

    # Stock is reserved only on admin confirmation, so it is unchanged for now
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 22

    # Admin sees the order and the customer
    admin_orders = client.get("/api/admin/orders", headers=admin_headers).json()
    assert admin_orders["total"] == 1
    admin_order = admin_orders["items"][0]
    assert admin_order["order_number"] == order["order_number"]
    assert admin_order["allowed_next_statuses"] == ["confirmed", "cancelled"]

    customers = client.get("/api/admin/customers", headers=admin_headers).json()
    assert customers["total"] == 1
    assert customers["items"][0]["name"] == "Rahul Sharma"
    assert customers["items"][0]["total_orders"] == 1
    assert customers["items"][0]["total_spent"] == 1180.0

    # Chat history persists the bot card so the UI can re-render it
    history = client.get(f"/api/chat/history/{sid}").json()["messages"]
    bot_order_messages = [m for m in history if m["sender"] == "bot" and m["order"]]
    assert len(bot_order_messages) == 1
    assert bot_order_messages[0]["order"]["order_number"] == order["order_number"]


def test_pickup_order_skips_address_and_price_is_snapshotted(chat, client, admin_headers):
    # Full pickup flow
    sid = "pickup-order"
    first = chat("Honda Activa 6G ka brake shoe chahiye", session_id=sid)
    pid = first["products"][0]["id"]
    chat(action="select_product", product_id=pid, session_id=sid)
    chat("3", session_id=sid)
    chat("Priya Verma", session_id=sid)
    chat("+91 91234 56789", session_id=sid)
    summary = chat("Shop Pickup", session_id=sid)
    assert summary["stage"] == "awaiting_confirm"
    assert "Shop Pickup" in summary["reply"]
    done = chat("haan", session_id=sid)
    placed = done["order"]
    assert placed["delivery_type"] == "pickup"
    assert placed["delivery_address"] == ""
    assert placed["mobile"] == "9123456789"
    assert placed["total_amount"] == 585.0  # 195 x 3

    # Later price change must NOT alter the existing order (price snapshot)
    client.patch(f"/api/admin/products/{pid}/price", json={"selling_price": 999}, headers=admin_headers)
    tracked = client.post(
        "/api/orders/track", json={"order_number": placed["order_number"], "mobile": "9123456789"}
    )
    assert tracked.status_code == 200
    assert tracked.json()["total_amount"] == 585.0
    assert tracked.json()["items"][0]["unit_price"] == 195.0


# ===========================================================================
# Scenario 11: admin updates order status (stock reservation, transitions)
# ===========================================================================
def test_scenario_11_admin_updates_order_status_with_stock_reservation(place_order, client, admin_headers):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="status-flow")
    order_number = order["order_number"]
    pid = order["items"][0]["product_id"]
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 22

    admin_order = client.get("/api/admin/orders", headers=admin_headers).json()["items"][0]
    order_id = admin_order["id"]

    def change(status: str, note: str = ""):
        return client.patch(
            f"/api/admin/orders/{order_id}/status", json={"status": status, "note": note}, headers=admin_headers
        )

    # Illegal jump: new -> delivered
    illegal = change("delivered")
    assert illegal.status_code == 409
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 22

    # new -> confirmed deducts stock atomically
    confirmed = change("confirmed", "Stock reserved")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 20
    movements = client.get("/api/admin/inventory/movements", params={"product_id": pid}, headers=admin_headers).json()["items"]
    assert movements[0]["movement_type"] == "order"
    assert movements[0]["change"] == -2
    assert movements[0]["reference"] == order_number

    # Confirming twice is rejected
    assert change("confirmed").status_code == 400

    # Walk the rest of the happy path
    for status in ("processing", "packed", "dispatched", "delivered"):
        response = change(status)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 20

    final = client.get(f"/api/admin/orders/{order_id}", headers=admin_headers).json()
    assert [h["status"] for h in final["status_history"]] == [
        "new", "confirmed", "processing", "packed", "dispatched", "delivered",
    ]
    assert final["status_history"][1]["note"] == "Stock reserved"
    assert final["status_history"][1]["changed_by_name"] == "Store Admin"
    assert final["allowed_next_statuses"] == []

    # Delivered is terminal
    assert change("cancelled").status_code == 409

    # Dashboard now recognises the revenue
    stats = client.get("/api/admin/dashboard/stats", headers=admin_headers).json()
    assert stats["total_orders"] == 1
    assert stats["completed_orders"] == 1
    assert stats["pending_orders"] == 0
    assert stats["total_sales"] == 1180.0


def test_cancel_confirmed_order_restores_stock(place_order, client, admin_headers):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="cancel-flow")
    pid = order["items"][0]["product_id"]
    admin_order = client.get("/api/admin/orders", headers=admin_headers).json()["items"][0]
    order_id = admin_order["id"]

    def change(status: str):
        return client.patch(f"/api/admin/orders/{order_id}/status", json={"status": status}, headers=admin_headers)

    assert change("confirmed").status_code == 200
    assert change("processing").status_code == 200
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 20

    cancelled = change("cancelled")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 22  # restored

    movements = client.get("/api/admin/inventory/movements", params={"product_id": pid}, headers=admin_headers).json()["items"]
    order_movements = {m["movement_type"]: m["change"] for m in movements if m["movement_type"] != "in"}
    assert order_movements == {"order": -2, "order_cancel": 2}
    assert any(m["movement_type"] == "in" and m["change"] == 22 and m["reference"] == "seed" for m in movements)

    # Cancelled orders are terminal and excluded from revenue
    assert change("confirmed").status_code == 409
    stats = client.get("/api/admin/dashboard/stats", headers=admin_headers).json()
    assert stats["total_sales"] == 0.0
    assert stats["cancelled_orders"] == 1


def test_cancel_new_order_does_not_touch_stock(place_order, client, admin_headers):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="cancel-new")
    admin_order = client.get("/api/admin/orders", headers=admin_headers).json()["items"][0]
    response = client.patch(
        f"/api/admin/orders/{admin_order['id']}/status", json={"status": "cancelled"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 22


def test_confirm_fails_when_stock_is_insufficient(place_order, client, admin_headers):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="confirm-fail", quantity="5")
    admin_order = client.get("/api/admin/orders", headers=admin_headers).json()["items"][0]
    order_id = admin_order["id"]
    pid = order["items"][0]["product_id"]

    # Someone else buys almost all stock before this order is confirmed
    client.patch(f"/api/admin/products/{pid}/stock", json={"stock": 2}, headers=admin_headers)

    response = client.patch(
        f"/api/admin/orders/{order_id}/status", json={"status": "confirmed"}, headers=admin_headers
    )
    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]

    # Nothing changed: stock intact, order still "new", no deduction movement
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 2
    detail = client.get(f"/api/admin/orders/{order_id}", headers=admin_headers).json()
    assert detail["status"] == "new"
    assert [h["status"] for h in detail["status_history"]] == ["new"]
    movements = client.get("/api/admin/inventory/movements", params={"product_id": pid}, headers=admin_headers).json()["items"]
    assert all(m["movement_type"] != "order" for m in movements)


# ===========================================================================
# Scenario 12: customer tracks the order
# ===========================================================================
def test_scenario_12_track_order_api_and_chat(place_order, chat, client, admin_headers):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="track-flow")
    order_number = order["order_number"]

    # Public API: both order id + registered mobile are required
    ok = client.post("/api/orders/track", json={"order_number": order_number, "mobile": "9876543210"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["order_number"] == order_number
    assert body["status"] == "new"
    assert body["status_message"]

    wrong_mobile = client.post("/api/orders/track", json={"order_number": order_number, "mobile": "9000000000"})
    assert wrong_mobile.status_code == 404
    wrong_order = client.post("/api/orders/track", json={"order_number": "ORD-20260101-ZZZZ", "mobile": "9876543210"})
    assert wrong_order.status_code == 404
    # Normalised / lowercase / spaced input is accepted
    loose = client.post("/api/orders/track", json={"order_number": order_number.lower().replace("-", " "), "mobile": "+91 98765 43210"})
    assert loose.status_code == 200

    # Chatbot tracking: order id first, then mobile
    start = chat("Mera order kahan tak pahuncha?", session_id="track-chat")
    assert start["intent"] == "track_order"
    assert start["stage"] == "awaiting_track_order_id"
    ask_mobile = chat(order_number, session_id="track-chat")
    assert ask_mobile["stage"] == "awaiting_track_mobile"
    assert order_number in ask_mobile["reply"]
    tracked = chat("9876543210", session_id="track-chat")
    assert tracked["intent"] == "track_order"
    assert tracked["order"]["order_number"] == order_number
    assert "New" in tracked["reply"]
    assert "Your order has been received" in tracked["reply"]

    # One-shot tracking in a single message
    one_shot = chat(f"{order_number} 9876543210", session_id="track-one-shot")
    assert one_shot["order"]["order_number"] == order_number

    # Wrong mobile in chat does not reveal the order
    bad = chat(f"Track {order_number} 9000000000", session_id="track-bad")
    assert bad["order"] is None
    assert "did not match" in bad["reply"]

    # After the admin dispatches the order, the customer sees the new status
    admin_order = client.get("/api/admin/orders", headers=admin_headers).json()["items"][0]
    oid = admin_order["id"]
    for status in ("confirmed", "processing", "packed", "dispatched"):
        response = client.patch(f"/api/admin/orders/{oid}/status", json={"status": status}, headers=admin_headers)
        assert response.status_code == 200, response.text

    later = chat(f"Track my order {order_number} mobile 9876543210", session_id="track-later")
    assert later["order"]["status"] == "dispatched"
    assert "Dispatched" in later["reply"]
    assert "has been dispatched" in later["reply"]

    api_later = client.post("/api/orders/track", json={"order_number": order_number, "mobile": "9876543210"}).json()
    assert api_later["status"] == "dispatched"
    assert [h["status"] for h in api_later["status_history"]] == ["new", "confirmed", "processing", "packed", "dispatched"]


# ===========================================================================
# Additional conversation-flow tests
# ===========================================================================
def test_hint_quantity_in_search_skips_quantity_question(chat):
    data = chat("Splendor ke 2 brake shoe chahiye", session_id="hint")
    assert data["products"][0]["part_number"] == "AP-BSH-1023"
    picked = chat("haan", session_id="hint")
    assert picked["stage"] == "awaiting_name"
    assert "× 2" in picked["reply"]
    assert "350" in picked["reply"]  # 175 x 2


def test_hint_quantity_larger_than_stock_asks_again(chat):
    # AP-HLD-1072 (Swift headlight) has stock 4
    data = chat("Swift headlight 10 chahiye", session_id="hint-over")
    assert data["products"][0]["part_number"] == "AP-HLD-1072"
    picked = chat("haan", session_id="hint-over")
    assert picked["stage"] == "awaiting_quantity"
    assert "only 4 pieces" in picked["reply"]


def test_selection_by_number_and_reprompt(chat):
    data = chat("brake shoe chahiye", session_id="multi")
    assert len(data["products"]) >= 2
    first_part = data["products"][0]["part_number"]

    # Gibberish keeps the same options on screen
    reprompt = chat("hmm hmm", session_id="multi")
    assert reprompt["stage"] == "awaiting_selection"
    assert [p["part_number"] for p in reprompt["products"]] == [p["part_number"] for p in data["products"]]

    # "1" selects the first option
    picked = chat("1", session_id="multi")
    assert picked["stage"] == "awaiting_quantity"
    assert picked["products"][0]["part_number"] == first_part

    # A new product description during selection starts a fresh search
    fresh = chat("Activa ka engine oil", session_id="multi")
    assert fresh["intent"] == "search"
    assert fresh["stage"] == "awaiting_selection"
    assert fresh["products"][0]["part_number"] == "AP-OIL-1002"


def test_cancel_resets_flow_in_any_stage(chat):
    data = chat("Splendor ka clutch plate", session_id="cancel-chat")
    chat(action="select_product", product_id=data["products"][0]["id"], session_id="cancel-chat")
    cancelled = chat("cancel", session_id="cancel-chat")
    assert cancelled["intent"] == "cancel"
    assert cancelled["stage"] == "idle"
    assert cancelled["products"] == []

    # Cancel at confirmation aborts the order
    again = chat("Splendor ka clutch plate", session_id="cancel-confirm")
    chat(action="select_product", product_id=again["products"][0]["id"], session_id="cancel-confirm")
    chat("1", session_id="cancel-confirm")
    chat("Rahul", session_id="cancel-confirm")
    chat("9876543210", session_id="cancel-confirm")
    summary = chat("pickup", session_id="cancel-confirm")
    assert summary["stage"] == "awaiting_confirm"
    aborted = chat("nahi", session_id="cancel-confirm")
    assert aborted["order"] is None
    assert aborted["stage"] == "idle"
    assert "cancel" in aborted["reply"].lower()


def test_validation_reprompts_for_name_mobile_address_and_quantity(chat):
    sid = "validation"
    data = chat("Splendor ka clutch plate", session_id=sid)
    chat(action="select_product", product_id=data["products"][0]["id"], session_id=sid)

    # invalid quantity text
    q = chat("kitne", session_id=sid)
    assert q["stage"] == "awaiting_quantity"
    assert "only a number" in q["reply"]
    # Hinglish number word works
    q2 = chat("do", session_id=sid)
    assert q2["stage"] == "awaiting_name"

    # invalid name (digits only)
    n = chat("12345", session_id=sid)
    assert n["stage"] == "awaiting_name"
    assert "name" in n["reply"].lower()
    chat("Rahul", session_id=sid)

    # invalid mobile
    m = chat("12345", session_id=sid)
    assert m["stage"] == "awaiting_mobile"
    assert "doesn't look valid" in m["reply"]
    chat("9876543210", session_id=sid)

    # invalid address (too short)
    a = chat("home delivery", session_id=sid)
    assert a["stage"] == "awaiting_address"
    short = chat("pune", session_id=sid)
    assert short["stage"] == "awaiting_address"
    assert "address looks too short" in short["reply"]

    # unrecognised delivery answer re-asks
    other = chat("Splendor ka clutch plate", session_id="delivery-unknown")
    chat(action="select_product", product_id=other["products"][0]["id"], session_id="delivery-unknown")
    chat("1", session_id="delivery-unknown")
    chat("Rahul", session_id="delivery-unknown")
    chat("9876543210", session_id="delivery-unknown")
    unknown = chat("maybe later bro", session_id="delivery-unknown")
    assert unknown["stage"] == "awaiting_delivery_type"
    assert "Home Delivery" in unknown["reply"]


def test_suggestions_are_labelled_as_unverified_compatibility(chat):
    data = chat("Splendor ka wiper blade chahiye", session_id="suggest")
    assert data["intent"] == "search"
    assert data["products"], data["reply"]
    assert all(p["category_name"] == "Wiper Blade" for p in data["products"])
    # None of the wiper blades is actually compatible with Hero Splendor Plus
    for product in data["products"]:
        compat = [f"{c['vehicle_company']} {c['vehicle_model']}" for c in product["compatibility"]]
        assert "Hero Splendor Plus" not in compat
    assert "not verified" in data["reply"]

    # Selecting a suggestion shows the warning again and still asks for quantity
    picked = chat(action="select_product", product_id=data["products"][0]["id"], session_id="suggest")
    assert picked["stage"] == "awaiting_quantity"
    assert "not verified" in picked["reply"]


def test_greeting_help_thanks_and_fallback(chat):
    hello = chat("Namaste", session_id="small-talk")
    assert hello["intent"] == "greeting"
    assert "Hello" in hello["reply"]

    help_ = chat("help", session_id="small-talk")
    assert help_["intent"] == "help"
    assert "Product search" in help_["reply"]

    thanks = chat("thanks bhai", session_id="small-talk")
    assert thanks["intent"] == "thanks"

    fallback = chat("...", session_id="small-talk")
    assert fallback["intent"] == "fallback"
    assert fallback["products"] == []
    assert "didn't understand" in fallback["reply"]

    # Unknown words are treated as an unmet product enquiry (useful for the admin)
    gibberish = chat("asdfghjkl", session_id="small-talk")
    assert gibberish["intent"] == "search"
    assert gibberish["products"] == []
    assert "couldn't find" in gibberish["reply"]


def test_vehicle_only_query_lists_parts_for_that_vehicle(chat):
    data = chat("Splendor ke parts dikhao", session_id="vehicle-only")
    assert data["intent"] == "search"
    assert data["products"], data["reply"]
    for product in data["products"]:
        compat = [f"{c['vehicle_company']} {c['vehicle_model']}" for c in product["compatibility"]]
        assert "Hero Splendor Plus" in compat


def test_order_request_without_product_asks_for_product(chat):
    data = chat("Order place karna hai", session_id="order-req")
    assert data["intent"] == "order_request"
    assert data["products"] == []
    assert "Which product" in data["reply"]


def test_chat_config_reset_and_history(client, chat):
    config = client.get("/api/chat/config").json()
    assert config["business_name"]
    assert config["suggestions"]
    assert config["welcome"]

    sid = "history-session"
    chat("Splendor ka brake shoe", session_id=sid)
    chat("1", session_id=sid)
    reset = client.post("/api/chat/reset", json={"session_id": sid})
    assert reset.status_code == 200
    assert reset.json()["intent"] == "reset"
    assert reset.json()["stage"] == "idle"

    # After reset the bot treats a bare quantity as a fresh (unknown) message
    after = chat("2", session_id=sid)
    assert after["stage"] == "idle"

    history = client.get(f"/api/chat/history/{sid}").json()["messages"]
    assert len(history) == 7  # search (2) + select (2) + reset (1) + unknown (2)
    senders = [m["sender"] for m in history]
    assert senders.count("customer") == 3
    assert senders.count("bot") == 4
    assert history[1]["products"], "bot search card must be stored in history meta"

    missing = client.get("/api/chat/history/does-not-exist")
    assert missing.status_code == 404


def test_empty_message_is_rejected(client):
    response = client.post("/api/chat/message", json={"session_id": "x", "message": "   "})
    assert response.status_code == 422


# ===========================================================================
# Camera / photo upload in chat
# ===========================================================================
def test_chat_photo_identifies_part_and_stores_image(client, monkeypatch, tmp_path):
    import app.uploads as uploads

    monkeypatch.setattr(uploads, "CHAT_IMAGE_DIR", tmp_path)
    captured = {}

    def fake_vision(image_bytes, mime_type, catalog, caption=""):
        captured.update(image_bytes=image_bytes, mime_type=mime_type, caption=caption)
        return {
            "intent": "search",
            "vehicle_company": "Hero",
            "vehicle_model": "Splendor Plus",
            "category": "Brake Shoe",
            "product_name": None,
            "part_number": None,
            "quantity": None,
            "order_number": None,
            "mobile": None,
        }

    monkeypatch.setattr(engine_module, "llm_extract_image", fake_vision)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    response = client.post(
        "/api/chat/photo",
        data={"session_id": "photo-session", "message": ""},
        files={"file": ("part.png", png, "image/png")},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["intent"] == "search"
    assert data["llm_used"] is True
    assert data["products"] and data["products"][0]["part_number"] == "AP-BSH-1023"
    assert "Photo se pehchana" in data["reply"]
    assert captured["image_bytes"] == png
    assert captured["mime_type"] == "image/png"

    history = client.get("/api/chat/history/photo-session").json()["messages"]
    customer = next(m for m in history if m["sender"] == "customer")
    assert customer["image_url"].startswith("/static/uploads/chat/")
    saved = tmp_path / customer["image_url"].rsplit("/", 1)[-1]
    assert saved.read_bytes() == png

    bad = client.post(
        "/api/chat/photo",
        data={"session_id": "photo-session"},
        files={"file": ("part.svg", b"<svg onload=alert(1)>", "image/svg+xml")},
    )
    assert bad.status_code == 400


def test_chat_photo_without_vision_asks_for_product_details(client, monkeypatch, tmp_path):
    import app.uploads as uploads

    monkeypatch.setattr(uploads, "CHAT_IMAGE_DIR", tmp_path)
    monkeypatch.setattr(engine_module, "llm_extract_image", lambda *a, **k: None)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    response = client.post(
        "/api/chat/photo",
        data={"session_id": "photo-fallback"},
        files={"file": ("part.png", png, "image/png")},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["intent"] == "photo"
    assert data["products"] == []
    assert "part number" in data["reply"].lower()


# ===========================================================================
# Optional LLM behaviour (mocked - no network access needed)
# ===========================================================================
def test_llm_fallback_only_supplies_entities_and_never_prices(chat, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key", raising=False)

    captured = {}

    def fake_llm_extract(message, catalog):
        captured["message"] = message
        return {
            "intent": "search",
            "vehicle_company": "Hero",
            "vehicle_model": "Splendor Plus",
            "category": "Clutch Plate",
            "product_name": None,
            "part_number": None,
            "quantity": 3,
            "order_number": None,
            "mobile": None,
            # A malicious / hallucinated price field must be ignored
            "selling_price": 1.0,
            "reply": "Price is ₹1",
        }

    monkeypatch.setattr(engine_module, "llm_extract", fake_llm_extract)

    data = chat("mera splendor ki gear badalne wali cheez chahiye", session_id="llm-1")
    assert data["llm_used"] is True
    assert captured["message"] == "mera splendor ki gear badalne wali cheez chahiye"
    # Result comes from the live DB, not from the LLM payload
    assert data["products"][0]["part_number"] == "AP-CLP-1037"
    assert data["products"][0]["selling_price"] == 590.0
    assert "590" in data["reply"]
    assert "₹1 " not in data["reply"]


def test_llm_not_called_when_rules_already_understand(chat, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key", raising=False)
    called = {"count": 0}

    def fake_llm_extract(message, catalog):
        called["count"] += 1
        return None

    monkeypatch.setattr(engine_module, "llm_extract", fake_llm_extract)
    data = chat("Splendor ka clutch plate kitne ka hai?", session_id="llm-2")
    assert data["products"][0]["part_number"] == "AP-CLP-1037"
    assert data["llm_used"] is False
    assert called["count"] == 0


def test_llm_failure_falls_back_to_rules(chat, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key", raising=False)

    def boom(message, catalog):
        raise RuntimeError("provider down")

    monkeypatch.setattr(engine_module, "llm_extract", boom)
    data = chat("Splendor ka clutch plate", session_id="llm-3")
    assert data["products"][0]["part_number"] == "AP-CLP-1037"


def test_llm_suggestion_after_empty_rule_search(chat, monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key", raising=False)

    def fake_llm_extract(message, catalog):
        # Rules extracted some meaningless text; the LLM maps it to a real category
        return {
            "intent": "search",
            "vehicle_company": "Bajaj",
            "vehicle_model": "Pulsar 150",
            "category": "Air Filter",
            "product_name": None,
            "part_number": None,
            "quantity": None,
            "order_number": None,
            "mobile": None,
        }

    monkeypatch.setattr(engine_module, "llm_extract", fake_llm_extract)
    data = chat("pulsar wali gaadi ka saans lene wala part", session_id="llm-4")
    assert data["llm_used"] is True
    assert data["products"][0]["part_number"] == "AP-AFL-1018"
    assert data["products"][0]["selling_price"] == 225.0
