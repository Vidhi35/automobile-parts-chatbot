"""API tests: auth, public catalogue privacy, admin CRUD, bulk upload, orders, customers,
enquiries, dashboard, static assets and rate limiting."""
from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.config import settings
from app.rate_limit import limiter

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_CSV = BACKEND_DIR / "sample_data" / "products_sample_upload.csv"

ADMIN_ONLY_FIELDS = {"purchase_price", "min_stock_alert", "is_active", "low_stock"}


def _product_by_part(client, part_number: str) -> dict:
    response = client.get("/api/products", params={"q": part_number, "page_size": 60})
    for item in response.json()["items"]:
        if item["part_number"] == part_number:
            return item
    raise AssertionError(f"Product {part_number} not found")


# ===========================================================================
# Health, meta, static assets
# ===========================================================================
def test_health_meta_and_static_images(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    meta = client.get("/api/meta").json()
    assert meta["business_name"] == "AutoParts Hub"
    assert meta["llm_enabled"] is False
    assert meta["llm_provider"] == "none"
    assert "X-Process-Time-Ms" in client.get("/api/health").headers

    svg = client.get("/static/products/brake-shoe.svg")
    assert svg.status_code == 200
    assert "svg" in svg.headers["content-type"]
    assert "Brake Shoe" in svg.text

    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["docs"] == "/docs"
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


# ===========================================================================
# Authentication & authorization
# ===========================================================================
def test_login_and_me(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@autopartshub.local"
    assert me.json()["role"] == "admin"
    assert "hashed_password" not in me.json()


def test_login_is_case_insensitive_for_email(client):
    response = client.post(
        "/api/auth/login", json={"email": "  ADMIN@AutoPartsHub.local ", "password": "Admin@123"}
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["admin"]["email"] == "admin@autopartshub.local"


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "admin@autopartshub.local", "password": "wrong-password"},
        {"email": "nobody@autopartshub.local", "password": "Admin@123"},
    ],
)
def test_login_rejects_bad_credentials(client, payload):
    response = client.post("/api/auth/login", json=payload)
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_admin_endpoints_require_valid_token(client):
    protected = [
        ("get", "/api/admin/dashboard/stats"),
        ("get", "/api/admin/dashboard/analytics"),
        ("get", "/api/admin/products"),
        ("post", "/api/admin/products"),
        ("get", "/api/admin/orders"),
        ("get", "/api/admin/customers"),
        ("get", "/api/admin/enquiries"),
        ("get", "/api/admin/inventory/movements"),
        ("get", "/api/admin/inventory/low-stock"),
        ("get", "/api/admin/products/export"),
        ("post", "/api/admin/products/bulk-upload"),
    ]
    for method, url in protected:
        response = getattr(client, method)(url)
        assert response.status_code in (401, 403), (method, url, response.status_code)
        bad = getattr(client, method)(url, headers={"Authorization": "Bearer not-a-real-token"})
        assert bad.status_code == 401, (method, url, bad.status_code)


def test_inactive_admin_cannot_login_or_use_token(client, db, admin_headers):
    from app.models import User

    user = db.query(User).filter(User.email == "admin@autopartshub.local").one()
    user.is_active = False
    db.commit()

    assert client.post(
        "/api/auth/login", json={"email": "admin@autopartshub.local", "password": "Admin@123"}
    ).status_code == 403
    me = client.get("/api/auth/me", headers=admin_headers)
    assert me.status_code == 401
    assert "inactive" in me.json()["detail"].lower()


# ===========================================================================
# Public catalogue
# ===========================================================================
def test_categories_and_filters(client):
    categories = client.get("/api/categories").json()
    assert len(categories) == 23
    names = {c["name"] for c in categories}
    assert {"Engine Oil", "Brake Shoe", "Clutch Plate", "Battery", "Tyre"} <= names
    total_counted = sum(c["product_count"] for c in categories)
    assert total_counted == 115
    brake = next(c for c in categories if c["name"] == "Brake Shoe")
    assert brake["slug"] == "brake-shoe"
    assert brake["product_count"] == 7

    filters = client.get("/api/products/filters").json()
    assert len(filters["categories"]) == 23
    assert "Hero" in filters["brands"] and "Bosch" in filters["brands"]
    vehicle_map = {v["company"]: v["models"] for v in filters["vehicles"]}
    assert len(vehicle_map) == 8
    assert "Splendor Plus" in vehicle_map["Hero"]
    assert "Activa 6G" in vehicle_map["Honda"]
    assert filters["min_price"] > 0
    assert filters["max_price"] >= filters["min_price"]


def test_public_products_pagination_sorting_and_filters(client):
    page1 = client.get("/api/products", params={"page": 1, "page_size": 12}).json()
    assert page1["total"] == 115
    assert page1["pages"] == 10
    assert len(page1["items"]) == 12
    page2 = client.get("/api/products", params={"page": 2, "page_size": 12}).json()
    assert {p["id"] for p in page1["items"]}.isdisjoint({p["id"] for p in page2["items"]})

    # category filter
    brake = next(c for c in client.get("/api/categories").json() if c["name"] == "Brake Shoe")
    in_brake = client.get("/api/products", params={"category_id": brake["id"], "page_size": 50}).json()
    assert in_brake["total"] == 7
    assert all(p["category_name"] == "Brake Shoe" for p in in_brake["items"])

    # brand filter
    ngk = client.get("/api/products", params={"brand": "ngk", "page_size": 50}).json()
    assert ngk["total"] >= 4
    assert all(p["brand"] == "NGK" for p in ngk["items"])

    # vehicle filter (company + model must match the same compatibility row)
    activa = client.get(
        "/api/products", params={"vehicle_company": "Honda", "vehicle_model": "Activa 6G", "page_size": 60}
    ).json()
    assert activa["total"] > 10
    for p in activa["items"]:
        compat = [(c["vehicle_company"], c["vehicle_model"]) for c in p["compatibility"]]
        assert ("Honda", "Activa 6G") in compat

    # in-stock filter: exactly the one seeded out-of-stock product is excluded
    out = client.get("/api/products", params={"in_stock": "false", "page_size": 60}).json()
    assert out["total"] == 1
    assert out["items"][0]["part_number"] == "AP-SLN-1095"
    in_stock = client.get("/api/products", params={"in_stock": "true", "page_size": 1}).json()
    assert in_stock["total"] == 114

    # sorting
    cheap = client.get("/api/products", params={"sort": "price_asc", "page_size": 60}).json()["items"]
    prices = [p["selling_price"] for p in cheap]
    assert prices == sorted(prices)
    assert cheap[0]["part_number"] == "AP-CBL-1088"  # ₹90 accelerator cable
    expensive = client.get("/api/products", params={"sort": "price_desc", "page_size": 5}).json()["items"]
    assert expensive[0]["part_number"] == "AP-BAT-1061"  # ₹5,690 battery
    by_name = client.get("/api/products", params={"sort": "name", "page_size": 60}).json()["items"]
    names = [p["name"].lower() for p in by_name]
    assert names == sorted(names)

    # free-text search
    search = client.get("/api/products", params={"q": "brake shoe"}).json()
    assert search["total"] >= 1
    assert any(p["part_number"] == "AP-BSH-1023" for p in search["items"])


def test_public_product_payload_never_exposes_admin_only_fields(client, chat):
    listing = client.get("/api/products", params={"page_size": 50}).json()["items"]
    assert listing
    for item in listing:
        assert ADMIN_ONLY_FIELDS.isdisjoint(item.keys())

    product = _product_by_part(client, "AP-CLP-1037")
    detail = client.get(f"/api/products/{product['id']}").json()
    assert ADMIN_ONLY_FIELDS.isdisjoint(detail.keys())
    assert "hashed_password" not in detail

    # Chat product cards are public payloads too
    data = chat("Splendor ka clutch plate", session_id="privacy-check")
    assert data["products"]
    for card in data["products"]:
        assert ADMIN_ONLY_FIELDS.isdisjoint(card.keys())

    # Unknown product -> 404
    assert client.get("/api/products/999999").status_code == 404


def test_deactivated_product_disappears_from_public_catalogue(client, admin_headers):
    product = _product_by_part(client, "AP-CLP-1037")
    pid = product["id"]

    response = client.delete(f"/api/admin/products/{pid}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["permanent"] is False

    assert client.get(f"/api/products/{pid}").status_code == 404
    search = client.get("/api/products", params={"q": "AP-CLP-1037"}).json()
    assert all(p["id"] != pid for p in search["items"])
    assert client.get("/api/products", params={"page_size": 1}).json()["total"] == 114

    # Admin still sees it, flagged inactive
    admin_item = client.get(f"/api/admin/products/{pid}", headers=admin_headers).json()
    assert admin_item["is_active"] is False
    inactive = client.get("/api/admin/products", params={"status": "inactive"}, headers=admin_headers).json()
    assert inactive["total"] == 1

    # Reactivate -> visible again
    assert client.post(f"/api/admin/products/{pid}/activate", headers=admin_headers).json()["is_active"] is True
    assert client.get(f"/api/products/{pid}").status_code == 200


# ===========================================================================
# Admin products CRUD
# ===========================================================================
def test_admin_products_listing_and_search(client, admin_headers):
    all_products = client.get("/api/admin/products", params={"page_size": 10}, headers=admin_headers).json()
    assert all_products["total"] == 115
    assert len(all_products["items"]) == 10
    assert "purchase_price" in all_products["items"][0]

    search = client.get("/api/admin/products", params={"q": "clutch"}, headers=admin_headers).json()
    # 7 Clutch Plate products + 4 products whose name contains "Clutch" (clutch cables)
    assert search["total"] == 11
    assert all("clutch" in p["name"].lower() for p in search["items"])

    low = client.get("/api/admin/products", params={"status": "low_stock", "page_size": 100}, headers=admin_headers).json()
    assert low["total"] == 14  # 13 low-stock + 1 out-of-stock
    assert all(p["stock"] <= p["min_stock_alert"] for p in low["items"])
    # (each product is unique in the listing)

    out = client.get("/api/admin/products", params={"status": "out_of_stock"}, headers=admin_headers).json()
    assert out["total"] == 1
    assert out["items"][0]["part_number"] == "AP-SLN-1095"

    by_category = client.get(
        "/api/admin/products", params={"category_id": low["items"][0]["category_id"], "page_size": 100}, headers=admin_headers
    ).json()
    assert all(p["category_id"] == low["items"][0]["category_id"] for p in by_category["items"])


def test_admin_product_image_upload(client, admin_headers, monkeypatch, tmp_path):
    import app.uploads as uploads

    monkeypatch.setattr(uploads, "PRODUCT_IMAGE_DIR", tmp_path)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

    unauth = client.post(
        "/api/admin/products/upload-image",
        files={"file": ("photo.png", png, "image/png")},
    )
    assert unauth.status_code in (401, 403)

    bad = client.post(
        "/api/admin/products/upload-image",
        files={"file": ("evil.svg", b"<svg onload=alert(1)>", "image/svg+xml")},
        headers=admin_headers,
    )
    assert bad.status_code == 400

    ok = client.post(
        "/api/admin/products/upload-image",
        files={"file": ("photo.png", png, "image/png")},
        headers=admin_headers,
    )
    assert ok.status_code == 200, ok.text
    image_url = ok.json()["image_url"]
    assert re.fullmatch(r"/static/uploads/products/[0-9a-f]{32}\.png", image_url)
    assert (tmp_path / image_url.rsplit("/", 1)[-1]).read_bytes() == png


def test_admin_create_update_and_validate_product(client, admin_headers, chat):
    payload = {
        "name": "Hero Splendor Plus LED Headlight Bulb",
        "part_number": "AP-LED-9001",
        "brand": "Osram",
        "category_name": "Headlight",
        "purchase_price": 320,
        "selling_price": 499,
        "stock": 15,
        "min_stock_alert": 4,
        "description": "Bright LED bulb for Splendor Plus",
        "compatibility": [
            {"vehicle_company": "Hero", "vehicle_model": "Splendor Plus", "year_from": 2015, "year_to": 2026},
            {"vehicle_company": "Hero", "vehicle_model": "Splendor Plus"},  # duplicate is ignored
            {"vehicle_company": "Hero", "vehicle_model": "HF Deluxe"},
        ],
    }
    created = client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert created.status_code == 201, created.text
    product = created.json()
    pid = product["id"]
    assert product["category_name"] == "Headlight"
    assert product["purchase_price"] == 320.0
    assert product["selling_price"] == 499.0
    assert product["stock"] == 15
    assert product["low_stock"] is False
    assert len(product["compatibility"]) == 2
    assert product["image_url"] == "/static/products/photos/headlight.jpg"

    # Initial stock is recorded in the inventory ledger
    movements = client.get("/api/admin/inventory/movements", params={"product_id": pid}, headers=admin_headers).json()
    assert movements["total"] == 1
    assert movements["items"][0]["change"] == 15
    assert movements["items"][0]["movement_type"] == "in"
    assert movements["items"][0]["created_by_name"] == "Store Admin"

    # Duplicate part number (case-insensitive) -> 409
    duplicate = client.post(
        "/api/admin/products",
        json={**payload, "part_number": "ap-led-9001", "compatibility": []},
        headers=admin_headers,
    )
    assert duplicate.status_code == 409

    # Validation errors -> 422
    bad_price = client.post(
        "/api/admin/products", json={**payload, "part_number": "AP-LED-9002", "selling_price": 0}, headers=admin_headers
    )
    assert bad_price.status_code == 422
    no_category = client.post(
        "/api/admin/products",
        json={"name": "No category", "part_number": "AP-LED-9003", "selling_price": 10},
        headers=admin_headers,
    )
    assert no_category.status_code == 422

    # Immediately searchable in chat (live catalogue + NLU catalogue refresh)
    found = chat("Splendor ka LED headlight bulb", session_id="new-product")
    assert any(p["part_number"] == "AP-LED-9001" for p in found["products"]), found["reply"]

    # Update name, brand, prices and replace compatibility list
    updated = client.put(
        f"/api/admin/products/{pid}",
        json={
            "name": "Hero Splendor Plus LED Headlight Bulb (12V)",
            "selling_price": 549,
            "compatibility": [{"vehicle_company": "Hero", "vehicle_model": "Glamour"}],
        },
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["name"].endswith("(12V)")
    assert body["selling_price"] == 549.0
    assert [(c["vehicle_company"], c["vehicle_model"]) for c in body["compatibility"]] == [("Hero", "Glamour")]

    # Price endpoint
    priced = client.patch(
        f"/api/admin/products/{pid}/price", json={"selling_price": 575.5, "purchase_price": 330}, headers=admin_headers
    )
    assert priced.status_code == 200
    assert priced.json()["selling_price"] == 575.5
    assert priced.json()["purchase_price"] == 330.0
    assert client.patch(f"/api/admin/products/{pid}/price", json={"selling_price": -5}, headers=admin_headers).status_code == 422

    # Stock endpoints (absolute + relative through the inventory router)
    stock = client.patch(f"/api/admin/products/{pid}/stock", json={"stock": 3, "reason": "Recount"}, headers=admin_headers)
    assert stock.status_code == 200
    assert stock.json()["stock"] == 3
    assert stock.json()["low_stock"] is True
    adjusted = client.post(
        "/api/admin/inventory/adjust", json={"product_id": pid, "change": 10, "reason": "Restock"}, headers=admin_headers
    )
    assert adjusted.status_code == 200
    assert adjusted.json()["stock"] == 13
    assert client.post(
        "/api/admin/inventory/adjust", json={"product_id": 999999, "change": 1}, headers=admin_headers
    ).status_code == 404
    assert client.post(
        "/api/admin/inventory/adjust", json={"product_id": pid, "change": 0}, headers=admin_headers
    ).status_code == 422

    # Permanent delete is allowed while the product has never been ordered
    deleted = client.delete(f"/api/admin/products/{pid}", params={"permanent": "true"}, headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["permanent"] is True
    assert client.get(f"/api/admin/products/{pid}", headers=admin_headers).status_code == 404


def test_permanent_delete_blocked_for_ordered_product(client, admin_headers, place_order):
    order = place_order("Splendor ka clutch plate kitne ka hai?", session_id="delete-guard")
    pid = order["items"][0]["product_id"]
    response = client.delete(f"/api/admin/products/{pid}", params={"permanent": "true"}, headers=admin_headers)
    assert response.status_code == 409
    assert "cannot be permanently deleted" in response.json()["detail"]
    # Still present
    assert client.get(f"/api/admin/products/{pid}", headers=admin_headers).status_code == 200


def test_admin_category_create_and_duplicate(client, admin_headers):
    created = client.post(
        "/api/admin/categories", json={"name": "Mirror Cap", "description": "Rear view mirror caps"}, headers=admin_headers
    )
    assert created.status_code == 201
    assert created.json()["slug"] == "mirror-cap"
    duplicate = client.post("/api/admin/categories", json={"name": "mirror cap"}, headers=admin_headers)
    assert duplicate.status_code == 409
    # New empty category shows up in filters/categories
    assert any(c["name"] == "Mirror Cap" for c in client.get("/api/categories").json())


def test_low_stock_and_inventory_endpoints(client, admin_headers):
    low = client.get("/api/admin/inventory/low-stock", headers=admin_headers).json()
    assert len(low) == 14
    assert low[0]["stock"] == 0
    assert {p["part_number"] for p in low} >= {"AP-SLN-1095", "AP-BAT-1061", "AP-HLD-1072"}

    without_out = client.get(
        "/api/admin/inventory/low-stock", params={"include_out_of_stock": "false"}, headers=admin_headers
    ).json()
    assert len(without_out) == 13
    assert all(p["stock"] > 0 for p in without_out)

    all_movements = client.get("/api/admin/inventory/movements", params={"page_size": 100}, headers=admin_headers).json()
    assert all_movements["total"] == 114  # 114 products with stock > 0 got an initial "in" movement
    only_in = client.get("/api/admin/inventory/movements", params={"movement_type": "in"}, headers=admin_headers).json()
    assert only_in["total"] == 114


# ===========================================================================
# Bulk upload / export / template
# ===========================================================================
def test_bulk_upload_csv_creates_updates_and_reports_errors(client, admin_headers):
    csv_content = SAMPLE_CSV.read_bytes()
    response = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("products_sample_upload.csv", csv_content, "text/csv")},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["total_rows"] == 4
    assert result["created"] == 3
    assert result["updated"] == 1  # second row of AP-BSH-9001 adds another compatibility entry
    assert result["skipped"] == 0
    assert result["compatibilities_added"] == 4
    assert result["errors"] == []

    shoe = _product_by_part(client, "AP-BSH-9001")
    assert shoe["name"] == "Hero Splendor Plus Brake Shoe (Rear)"
    assert shoe["selling_price"] == 175.0
    assert shoe["stock"] == 40
    assert {(c["vehicle_company"], c["vehicle_model"]) for c in shoe["compatibility"]} == {
        ("Hero", "Splendor Plus"), ("Hero", "HF Deluxe")
    }

    # Second upload: update price/stock of existing rows and add one new row + one bad row
    second = (
        "part_number,name,category,selling_price,purchase_price,stock,vehicle_company,vehicle_model\n"
        "AP-BSH-9001,Hero Splendor Plus Brake Shoe (Rear),Brake Shoe,199,120,35,Hero,Splendor Plus\n"
        "AP-XYZ-9009,New Test Cable,Cable,150,90,10,Hero,Passion Pro\n"
        "AP-BAD-9010,Bad Row,Cable,not-a-price,50,5,Hero,Passion Pro\n"
        "AP-BAD-9011,,Cable,100,50,5,Hero,Passion Pro\n"
        "AP-BAD-9012,Bad Stock,Cable,100,50,-3,Hero,Passion Pro\n"
        ",Missing Part Number,Cable,100,50,5,Hero,Passion Pro\n"
    ).encode("utf-8")
    response = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("second.csv", second, "text/csv")},
        headers=admin_headers,
    )
    assert response.status_code == 200
    result = response.json()
    assert result["total_rows"] == 6
    assert result["created"] == 1
    assert result["updated"] == 1
    assert result["skipped"] == 4
    assert len(result["errors"]) == 4
    assert any("selling_price" in e for e in result["errors"])
    assert any("name is required" in e for e in result["errors"])
    assert any("stock cannot be negative" in e for e in result["errors"])
    assert any("part_number is required" in e for e in result["errors"])

    updated = _product_by_part(client, "AP-BSH-9001")
    assert updated["selling_price"] == 199.0
    assert updated["stock"] == 35
    new = _product_by_part(client, "AP-XYZ-9009")
    assert new["category_name"] == "Cable"
    assert new["compatibility_summary"] == "Hero Passion Pro"

    # Stock change from the bulk update is in the ledger
    movements = client.get(
        "/api/admin/inventory/movements", params={"product_id": updated["id"]}, headers=admin_headers
    ).json()["items"]
    assert any(m["change"] == -5 and m["reference"] == "bulk_upload" for m in movements)

    # Total products now 115 + 3 created + 1 new = 119
    assert client.get("/api/products", params={"page_size": 1}).json()["total"] == 119


def test_bulk_upload_xlsx_and_rejects_bad_files(client, admin_headers):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append([
        "name", "part_number", "brand", "category", "purchase_price", "selling_price", "stock",
        "min_stock_alert", "vehicle_company", "vehicle_model", "year_from", "year_to",
    ])
    sheet.append(["TVS Raider 125 Chain Sprocket Kit", "AP-CHN-9500", "TVS", "Chain Sprocket", 600, 899, 8, 3, "TVS", "Raider 125", 2021, 2026])
    sheet.append(["Honda Shine 125 Air Filter", "AP-AFL-9501", "Honda", "Air Filter", 130, 199, 20, 5, "Honda", "Shine 125", 2018, 2026])
    buffer = io.BytesIO()
    workbook.save(buffer)

    response = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("products.xlsx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["created"] == 2
    assert result["skipped"] == 0
    assert _product_by_part(client, "AP-CHN-9500")["selling_price"] == 899.0

    # Unsupported extension
    bad = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("products.pdf", b"%PDF-1.4", "application/pdf")},
        headers=admin_headers,
    )
    assert bad.status_code == 400

    # Empty CSV
    empty = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("empty.csv", b"part_number,name\n", "text/csv")},
        headers=admin_headers,
    )
    assert empty.status_code == 400
    assert "No data rows" in empty.json()["detail"]


def test_export_and_template(client, admin_headers):
    template = client.get("/api/admin/products/template", headers=admin_headers)
    assert template.status_code == 200
    assert "text/csv" in template.headers["content-type"]
    assert "attachment" in template.headers["content-disposition"]
    lines = template.text.strip().splitlines()
    assert lines[0].startswith("name,part_number,brand,category,purchase_price,selling_price,stock")
    assert "AP-BSH-9001" in template.text

    export = client.get("/api/admin/products/export", headers=admin_headers)
    assert export.status_code == 200
    assert "AP-CLP-1037" in export.text
    assert "Hero Splendor Plus Clutch Plate Kit" in export.text
    # Header + one row per product/compatibility combination (>= 115 data rows)
    assert len(export.text.strip().splitlines()) >= 116

    # Exported file can be fed straight back into bulk upload
    upload = client.post(
        "/api/admin/products/bulk-upload",
        files={"file": ("roundtrip.csv", export.content, "text/csv")},
        headers=admin_headers,
    )
    assert upload.status_code == 200
    result = upload.json()
    assert result["created"] == 0
    assert result["updated"] == 341  # one row per product/compatibility combination
    assert result["skipped"] == 0
    assert client.get("/api/products", params={"page_size": 1}).json()["total"] == 115


# ===========================================================================
# Orders admin, customers, enquiries, dashboard
# ===========================================================================
def test_admin_order_listing_search_and_detail(place_order, client, admin_headers):
    first = place_order("Splendor ka clutch plate kitne ka hai?", session_id="cust-1", mobile="9876543210")
    second = place_order("Honda Activa 6G ka brake shoe chahiye", session_id="cust-2", mobile="9123456789", name="Priya Verma")
    third = place_order("Splendor ka clutch plate kitne ka hai?", session_id="cust-1", mobile="9876543210")  # same customer again

    listing = client.get("/api/admin/orders", headers=admin_headers).json()
    assert listing["total"] == 3
    numbers = {o["order_number"] for o in listing["items"]}
    assert numbers == {first["order_number"], second["order_number"], third["order_number"]}
    assert all("allowed_next_statuses" in o for o in listing["items"])

    # Search by order number and by customer mobile / name
    by_number = client.get("/api/admin/orders", params={"q": first["order_number"]}, headers=admin_headers).json()
    assert by_number["total"] == 1
    by_mobile = client.get("/api/admin/orders", params={"q": "9123456789"}, headers=admin_headers).json()
    assert by_mobile["total"] == 1
    assert by_mobile["items"][0]["customer_name"] == "Priya Verma"
    by_name = client.get("/api/admin/orders", params={"q": "priya"}, headers=admin_headers).json()
    assert by_name["total"] == 1

    # Status filter
    order_id = by_mobile["items"][0]["id"]
    client.patch(f"/api/admin/orders/{order_id}/status", json={"status": "confirmed"}, headers=admin_headers)
    confirmed = client.get("/api/admin/orders", params={"status": "confirmed"}, headers=admin_headers).json()
    assert confirmed["total"] == 1
    assert client.get("/api/admin/orders", params={"status": "new"}, headers=admin_headers).json()["total"] == 2

    # Detail + 404 + schema validation
    detail = client.get(f"/api/admin/orders/{order_id}", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == order_id
    assert detail.json()["customer_id"] == by_mobile["items"][0]["customer_id"]
    assert client.get("/api/admin/orders/999999", headers=admin_headers).status_code == 404
    assert client.patch(
        f"/api/admin/orders/{order_id}/status", json={"status": "shipped"}, headers=admin_headers
    ).status_code == 422
    assert client.patch(
        "/api/admin/orders/999999/status", json={"status": "confirmed"}, headers=admin_headers
    ).status_code == 404

    # Customers: same mobile reuses the customer record
    customers = client.get("/api/admin/customers", headers=admin_headers).json()
    assert customers["total"] == 2
    rahul = next(c for c in customers["items"] if c["mobile"] == "9876543210")
    assert rahul["total_orders"] == 2
    assert rahul["total_spent"] == 2360.0  # 2 x (590 * 2)
    detail_customer = client.get(f"/api/admin/customers/{rahul['id']}", headers=admin_headers).json()
    assert len(detail_customer["orders"]) == 2
    assert client.get("/api/admin/customers/999999", headers=admin_headers).status_code == 404
    searched = client.get("/api/admin/customers", params={"q": "priya"}, headers=admin_headers).json()
    assert searched["total"] == 1


def test_enquiries_are_logged_and_manageable(client, admin_headers, chat):
    chat("Splendor ka clutch plate kitne ka hai?", session_id="enq-1")       # resolved
    chat("Splendor ka turbocharger chahiye", session_id="enq-1")             # open, no match
    chat("Activa ka engine oil", session_id="enq-2")                          # resolved

    listing = client.get("/api/admin/enquiries", headers=admin_headers).json()
    assert listing["total"] == 3
    open_items = client.get("/api/admin/enquiries", params={"status": "open"}, headers=admin_headers).json()
    assert open_items["total"] == 1
    enquiry = open_items["items"][0]
    assert enquiry["query"] == "Splendor ka turbocharger chahiye"
    assert enquiry["matched_product_id"] is None
    assert enquiry["matched_product_name"] is None
    assert enquiry["session_id"] == "enq-1"

    resolved_items = client.get("/api/admin/enquiries", params={"status": "resolved"}, headers=admin_headers).json()
    assert resolved_items["total"] == 2
    assert all(e["matched_product_name"] for e in resolved_items["items"])

    # Mark the open enquiry as resolved, then re-open it
    updated = client.patch(f"/api/admin/enquiries/{enquiry['id']}", json={"status": "resolved"}, headers=admin_headers)
    assert updated.status_code == 200
    assert updated.json()["status"] == "resolved"
    assert updated.json()["resolved_at"] is not None
    assert client.get("/api/admin/enquiries", params={"status": "open"}, headers=admin_headers).json()["total"] == 0

    reopened = client.patch(f"/api/admin/enquiries/{enquiry['id']}", json={"status": "open"}, headers=admin_headers)
    assert reopened.json()["status"] == "open"
    assert reopened.json()["resolved_at"] is None

    assert client.patch("/api/admin/enquiries/999999", json={"status": "resolved"}, headers=admin_headers).status_code == 404
    assert client.patch(f"/api/admin/enquiries/{enquiry['id']}", json={"status": "closed"}, headers=admin_headers).status_code == 422

    # Search by text
    found = client.get("/api/admin/enquiries", params={"q": "turbo"}, headers=admin_headers).json()
    assert found["total"] == 1


def test_dashboard_stats_and_analytics(client, admin_headers, place_order):
    # Fresh database KPIs
    stats = client.get("/api/admin/dashboard/stats", headers=admin_headers).json()
    assert stats == {
        "total_products": 115,
        "total_inventory": 1931,
        "low_stock_products": 14,
        "total_customers": 0,
        "new_enquiries": 0,
        "pending_orders": 0,
        "completed_orders": 0,
        "total_sales": 0.0,
        "total_orders": 0,
        "cancelled_orders": 0,
        "inventory_value": 1002285.0,
    }

    # Create and progress two orders
    first = place_order("Splendor ka clutch plate kitne ka hai?", session_id="dash-1")   # 590 x 2 = 1180
    second = place_order("Honda Activa 6G ka brake shoe chahiye", session_id="dash-2", quantity="4", mobile="9123456789")  # 195 x 4 = 780
    orders = {o["order_number"]: o for o in client.get("/api/admin/orders", headers=admin_headers).json()["items"]}

    def set_status(order_number: str, status: str):
        response = client.patch(
            f"/api/admin/orders/{orders[order_number]['id']}/status", json={"status": status}, headers=admin_headers
        )
        assert response.status_code == 200, response.text

    set_status(first["order_number"], "confirmed")
    set_status(first["order_number"], "processing")
    set_status(first["order_number"], "packed")
    set_status(first["order_number"], "dispatched")
    set_status(first["order_number"], "delivered")
    set_status(second["order_number"], "confirmed")
    set_status(second["order_number"], "cancelled")  # stock restored, not revenue

    stats = client.get("/api/admin/dashboard/stats", headers=admin_headers).json()
    assert stats["total_orders"] == 2
    assert stats["completed_orders"] == 1
    assert stats["cancelled_orders"] == 1
    assert stats["pending_orders"] == 0
    assert stats["total_sales"] == 1180.0
    assert stats["total_customers"] == 2
    # Inventory unchanged for the delivered order's product (stock was deducted at confirmation)
    assert _product_by_part(client, "AP-CLP-1037")["stock"] == 20

    analytics = client.get("/api/admin/dashboard/analytics", params={"days": 7}, headers=admin_headers).json()
    assert analytics["days"] == 7
    assert len(analytics["sales_by_day"]) == 7
    assert sum(point["revenue"] for point in analytics["sales_by_day"]) == 1180.0
    assert sum(point["orders"] for point in analytics["sales_by_day"]) == 1
    assert analytics["sales_by_day"][-1]["revenue"] == 1180.0

    assert analytics["top_products"][0]["part_number"] == "AP-CLP-1037"
    assert analytics["top_products"][0]["quantity_sold"] == 2
    assert analytics["top_products"][0]["revenue"] == 1180.0
    assert len(analytics["top_products"]) == 1  # cancelled order is excluded

    assert analytics["category_sales"] == [{"category": "Clutch Plate", "quantity_sold": 2, "revenue": 1180.0}]

    status_counts = {s["status"]: s["count"] for s in analytics["status_breakdown"]}
    assert status_counts["delivered"] == 1
    assert status_counts["cancelled"] == 1
    assert sum(status_counts.values()) == 2

    assert len(analytics["low_stock"]) == 10  # limited to the 10 most critical
    assert analytics["low_stock"][0]["part_number"] == "AP-SLN-1095"
    assert len(analytics["recent_orders"]) == 2
    assert client.get("/api/admin/dashboard/analytics", params={"days": 0}, headers=admin_headers).status_code == 422
    assert client.get("/api/admin/dashboard/analytics", params={"days": 500}, headers=admin_headers).status_code == 422


# ===========================================================================
# Rate limiting
# ===========================================================================
def test_chat_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_CHAT_PER_MINUTE", 2, raising=False)
    limiter.reset()
    for index in range(2):
        response = client.post("/api/chat/message", json={"session_id": "rl", "message": f"Splendor brake shoe {index}"})
        assert response.status_code == 200
    blocked = client.post("/api/chat/message", json={"session_id": "rl", "message": "Splendor brake shoe"})
    assert blocked.status_code == 429
    assert "Too many requests" in blocked.json()["detail"]
    assert int(blocked.headers["Retry-After"]) >= 1

    # The limiter is per scope: tracking still works
    assert client.post("/api/orders/track", json={"order_number": "ORD-20260101-AAAA", "mobile": "9876543210"}).status_code == 404

    # 0 disables the limit
    monkeypatch.setattr(settings, "RATE_LIMIT_CHAT_PER_MINUTE", 0, raising=False)
    limiter.reset()
    for _ in range(4):
        assert client.post("/api/chat/message", json={"session_id": "rl", "message": "Splendor brake shoe"}).status_code == 200


def test_login_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_LOGIN_PER_MINUTE", 2, raising=False)
    limiter.reset()
    for _ in range(2):
        assert client.post("/api/auth/login", json={"email": "admin@autopartshub.local", "password": "nope"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "admin@autopartshub.local", "password": "Admin@123"})
    assert blocked.status_code == 429
