"""Unit tests for security helpers, NLU utilities, search, LLM validation and demo data."""
from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.chatbot import llm
from app.chatbot.llm import (
    _parse_json,
    llm_extract,
    llm_extract_image,
    llm_status,
    resolve_provider,
    validate_llm_result,
)
from app.chatbot.nlu import (
    analyze,
    build_catalog,
    clean_address,
    extract_mobile,
    extract_name,
    extract_order_number,
    extract_selection,
    parse_quantity,
    detect_delivery_preference,
)
from app.chatbot.search import load_active_products, search_catalog
from app.config import settings
from app.product_images import resolve_product_image_url
from app.security import create_access_token, decode_access_token, hash_password, verify_password
from app.seed_data import CATEGORIES, PRODUCTS
from app.serializers import product_public
from app.services.orders import generate_order_number, normalize_order_number
from app.uploads import MAX_PRODUCT_IMAGE_BYTES, detect_image_extension, save_product_image


# ===========================================================================
# Security
# ===========================================================================
def test_password_hashing_is_salted_and_verifiable():
    first = hash_password("Admin@123")
    second = hash_password("Admin@123")
    assert first != second  # random salt
    assert first.startswith("pbkdf2_sha256$")
    assert "Admin@123" not in first
    assert verify_password("Admin@123", first) is True
    assert verify_password("Admin@123", second) is True
    assert verify_password("admin@123", first) is False
    assert verify_password("", first) is False
    # malformed stored hashes never raise
    assert verify_password("Admin@123", "garbage") is False
    assert verify_password("Admin@123", "") is False


def test_jwt_roundtrip_and_rejection():
    token = create_access_token(subject="42", role="admin")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"

    assert decode_access_token("not-a-token") is None
    assert decode_access_token("") is None

    # Token signed with another secret is rejected
    forged = jwt.encode(
        {"sub": "1", "role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        "some-other-secret",
        algorithm="HS256",
    )
    assert decode_access_token(forged) is None

    # Expired token is rejected
    expired = jwt.encode(
        {"sub": "1", "role": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.JWT_SECRET_KEY,
        algorithm="HS256",
    )
    assert decode_access_token(expired) is None


# ===========================================================================
# Product image helpers
# ===========================================================================
def test_product_image_upload_validation_and_storage(tmp_path):
    assert detect_image_extension(b"\xff\xd8\xff\xe0" + b"0" * 8) == "jpg"
    assert detect_image_extension(b"\x89PNG\r\n\x1a\n" + b"0" * 8) == "png"
    assert detect_image_extension(b"RIFF\x10\x00\x00\x00WEBP" + b"0" * 8) == "webp"
    assert detect_image_extension(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>") is None

    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    url = save_product_image(png, upload_dir=tmp_path)
    assert re.fullmatch(r"/static/uploads/products/[0-9a-f]{32}\.png", url)
    assert (tmp_path / url.rsplit("/", 1)[-1]).read_bytes() == png

    for bad in (b"", b"<svg onload=alert(1)>", b"not an image"):
        with pytest.raises(ValueError):
            save_product_image(bad, upload_dir=tmp_path)
    with pytest.raises(ValueError):
        save_product_image(b"\xff\xd8\xff" + b"0" * MAX_PRODUCT_IMAGE_BYTES, upload_dir=tmp_path)


def test_legacy_svg_image_urls_resolve_to_bundled_photos():
    assert resolve_product_image_url("/static/products/battery.svg") == "/static/products/photos/battery.jpg"
    assert resolve_product_image_url("/static/uploads/products/custom.png") == "/static/uploads/products/custom.png"
    assert resolve_product_image_url("https://example.com/part.jpg") == "https://example.com/part.jpg"
    assert resolve_product_image_url("") == "/static/products/generic.svg"


# ===========================================================================
# Order helpers
# ===========================================================================
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("ORD-20261223-AB12", "ORD-20261223-AB12"),
        ("ord-20261223-ab12", "ORD-20261223-AB12"),
        ("ORD20261223AB12", "ORD-20261223-AB12"),
        ("  ord 20261223 ab12 ", "ORD-20261223-AB12"),
        ("ORD_20261223_AB12", "ORD-20261223-AB12"),
        ("ORD--20261223--AB12", "ORD-20261223-AB12"),
    ],
)
def test_normalize_order_number(raw, expected):
    assert normalize_order_number(raw) == expected


def test_generate_order_number_format_and_uniqueness(db):
    numbers = {generate_order_number(db) for _ in range(25)}
    assert len(numbers) == 25
    for number in numbers:
        assert re.fullmatch(r"ORD-\d{8}-[A-Z0-9]{4}", number)


# ===========================================================================
# NLU helpers
# ===========================================================================
@pytest.mark.parametrize(
    "text,expected",
    [
        ("9876543210", "9876543210"),
        ("+91 98765 43210", "9876543210"),
        ("91-9876543210", "9876543210"),
        ("09876543210", "9876543210"),
        ("Mera number 9123456789 hai", "9123456789"),
        ("Call 8123456789 or 7000000000", "8123456789"),
        ("12345", None),
        ("12345678901", None),  # 11 digits is not a valid Indian mobile
        ("5876543210", None),   # must start with 6-9
        ("no number here", None),
    ],
)
def test_extract_mobile(text, expected):
    assert extract_mobile(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("ORD-20261223-AB12", "ORD-20261223-AB12"),
        ("ord 20261223 ab12", "ORD-20261223-AB12"),
        ("ORD20261223AB12", "ORD-20261223-AB12"),
        ("order id ORD-20260101-XY9Z hai", "ORD-20260101-XY9Z"),
        ("no order id", None),
    ],
)
def test_extract_order_number(text, expected):
    assert extract_order_number(text) == expected


@pytest.mark.parametrize(
    "text,count,expected",
    [
        ("1", 3, 1),
        ("2", 3, 2),
        ("3", 3, 3),
        ("4", 3, None),
        ("0", 3, None),
        ("option 2", 5, 2),
        ("doosra", 5, 2),
        ("second wala", 5, 2),
        ("pehla", 5, 1),
        ("teesra", 5, 3),
        ("last", 5, 5),
        ("aakhri", 5, 5),
        ("mujhe pehla chahiye", 5, 1),
        ("", 5, None),
        ("1", 0, None),
    ],
)
def test_extract_selection(text, count, expected):
    assert extract_selection(text, count) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2", 2),
        ("10", 10),
        ("do", 2),
        ("teen", 3),
        ("paanch", 5),
        ("twenty five", 25),
        ("mujhe das pieces chahiye", 10),
        ("0", None),
        ("kitne", None),
        ("", None),
    ],
)
def test_parse_quantity(text, expected):
    assert parse_quantity(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Rahul Sharma", "Rahul Sharma"),
        ("rahul sharma", "Rahul Sharma"),
        ("Mera naam Rahul Sharma hai", "Rahul Sharma"),
        ("my name is priya verma", "Priya Verma"),
        ("main amit hoon", "Amit"),
        ("12345", None),
        ("a", None),
        ("Rahul 9876543210", "Rahul"),
        ("", None),
    ],
)
def test_extract_name(text, expected):
    assert extract_name(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("12 MG Road, Pune 411001", "12 MG Road, Pune 411001"),
        ("Mera address hai Flat 5, Shanti Apartments, FC Road, Pune 411004", "Flat 5, Shanti Apartments, FC Road, Pune 411004"),
        ("pune", None),
        ("1234567890", None),
        ("", None),
        ("x" * 400, None),
    ],
)
def test_clean_address(text, expected):
    assert clean_address(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("home delivery", "delivery"),
        ("ghar bhej do", "delivery"),
        ("delivery chahiye", "delivery"),
        ("shop pickup", "pickup"),
        ("main dukaan se le lunga", "pickup"),
        ("pickup", "pickup"),
        ("maybe", None),
        ("", None),
    ],
)
def test_detect_delivery_preference(text, expected):
    assert detect_delivery_preference(text) == expected


def test_catalog_built_from_live_database(db):
    catalog = build_catalog(db)
    assert len(catalog.vehicles) == 32
    assert len(catalog.categories) == 23
    assert len(catalog.part_numbers) == 115
    assert catalog.vehicle_exact_map["splendor"] == ("Hero", "Splendor Plus")
    assert catalog.vehicle_exact_map["activa 6g"] == ("Honda", "Activa 6G")
    assert catalog.company_map["hero"] == "Hero"
    assert catalog.category_map["brake shoe"] == "Brake Shoe"
    assert catalog.category_map["brake shoes"] == "Brake Shoe"  # plural alias


def test_nlu_analysis_examples(db):
    catalog = build_catalog(db)

    r = analyze("Splendor ka clutch plate kitne ka hai?", catalog)
    assert r.intent == "search"
    assert (r.entities.vehicle_company, r.entities.vehicle_model) == ("Hero", "Splendor Plus")
    assert r.entities.category == "Clutch Plate"
    assert r.entities.quantity is None

    r = analyze("Honda Activa 6G ka brake shoe chahiye", catalog)
    assert (r.entities.vehicle_company, r.entities.vehicle_model) == ("Honda", "Activa 6G")
    assert r.entities.category == "Brake Shoe"

    r = analyze("Mere paas Pulsar 150 hai, iska air filter available hai?", catalog)
    assert (r.entities.vehicle_company, r.entities.vehicle_model) == ("Bajaj", "Pulsar 150")
    assert r.entities.category == "Air Filter"

    r = analyze("Splendor ke 2 brake shoe chahiye", catalog)
    assert r.entities.quantity == 2
    assert r.entities.category == "Brake Shoe"

    r = analyze("Order place karna hai", catalog)
    assert r.intent == "order_request"
    assert not r.entities.has_product_signal()

    r = analyze("Mera order kahan tak pahuncha?", catalog)
    assert r.intent == "track_order"

    r = analyze("cancel", catalog)
    assert r.is_cancel is True and r.intent == "cancel"

    r = analyze("haan", catalog)
    assert r.yes_no == "yes"
    r = analyze("nahi", catalog)
    assert r.yes_no == "no"

    r = analyze("Mera naam Rahul Sharma hai", catalog)
    assert r.entities.product_text == "naam rahul sharma"  # handled by extract_name in the name stage

    r = analyze("AP-CLP-1037", catalog)
    assert r.entities.part_number == "AP-CLP-1037"
    assert r.entities.category is None

    r = analyze("Splendor ka wiper blade", catalog)
    assert r.entities.category == "Wiper Blade"


# ===========================================================================
# Search
# ===========================================================================
def test_search_part_number_exact_only(db):
    products = load_active_products(db)
    hits, suggestions = search_catalog(products, part_number="AP-CLP-1037")
    assert [h.product.part_number for h in hits] == ["AP-CLP-1037"]
    assert suggestions == []
    # punctuation-insensitive
    hits, _ = search_catalog(products, part_number="apclp1037")
    assert [h.product.part_number for h in hits] == ["AP-CLP-1037"]


def test_search_part_number_fuzzy_prefix(db):
    products = load_active_products(db)
    hits, suggestions = search_catalog(products, part_number="AP-CLP-104")
    found = {h.product.part_number for h in hits} | {h.product.part_number for h in suggestions}
    assert "AP-CLP-1040" in found
    assert len(found) >= 2


def test_search_strict_compatibility_and_labelled_suggestions(db):
    products = load_active_products(db)

    hits, suggestions = search_catalog(
        products, vehicle_company="Honda", vehicle_model="Activa 6G", category="Brake Shoe"
    )
    assert [h.product.part_number for h in hits] == ["AP-BSH-1024"]
    assert hits[0].compatible is True

    # No verified wiper blade for Splendor -> only unverified suggestions
    hits, suggestions = search_catalog(
        products, vehicle_company="Hero", vehicle_model="Splendor Plus", category="Wiper Blade"
    )
    assert hits == []
    assert suggestions, "expected relaxed suggestions"
    assert all(s.compatible is False for s in suggestions)
    assert all(s.product.category.name == "Wiper Blade" for s in suggestions)


def test_search_free_text_threshold(db):
    products = load_active_products(db)
    hits, suggestions = search_catalog(
        products, vehicle_company="Hero", vehicle_model="Splendor Plus", product_text="turbocharger"
    )
    assert hits == []
    assert suggestions == []


# ===========================================================================
# LLM: parsing, validation, provider resolution (no network)
# ===========================================================================
def test_parse_json_handles_code_fences_and_garbage():
    assert _parse_json('{"a": 1}') == {"a": 1}
    assert _parse_json('```json\n{"a": 2}\n```') == {"a": 2}
    assert _parse_json('Sure! {"a": 3} hope this helps') == {"a": 3}
    assert _parse_json("not json at all") is None
    assert _parse_json("[1, 2, 3]") is None
    assert _parse_json("") is None
    assert _parse_json(None) is None


def test_validate_llm_result_canonicalises_and_rejects_hallucinations(db):
    catalog = build_catalog(db)

    cleaned = validate_llm_result(
        {
            "intent": "SEARCH",
            "vehicle_company": "hero",
            "vehicle_model": "splendor plus",
            "category": "clutch plate",
            "product_name": "  clutch kit  ",
            "part_number": "ap-clp-1037",
            "quantity": 2,
            "order_number": "ord 20261223 ab12",
            "mobile": "+91 98765 43210",
            # extra fields from a misbehaving model are dropped
            "selling_price": 1,
            "stock": 999,
        },
        catalog,
    )
    assert cleaned == {
        "intent": "search",
        "vehicle_company": "Hero",
        "vehicle_model": "Splendor Plus",
        "category": "Clutch Plate",
        "product_name": "clutch kit",
        "part_number": "AP-CLP-1037",
        "quantity": 2,
        "order_number": "ORD-20261223-AB12",
        "mobile": "9876543210",
    }

    # Hallucinated values are rejected / nulled
    bogus = validate_llm_result(
        {
            "intent": "make_up_intent",
            "vehicle_company": "Tesla",
            "vehicle_model": "Model X",
            "category": "Rocket Engine",
            "part_number": "AP-FAKE-0000",
            "quantity": -4,
            "order_number": "not-an-order",
            "mobile": "12345",
            "product_name": "x" * 500,
        },
        catalog,
    )
    assert bogus["intent"] == "other"
    assert bogus["vehicle_company"] is None and bogus["vehicle_model"] is None
    assert bogus["category"] is None
    assert bogus["part_number"] is None
    assert bogus["quantity"] is None
    assert bogus["order_number"] is None
    assert bogus["mobile"] is None
    assert bogus["product_name"] is None

    # Typos are fuzzy-corrected to catalogue values
    fuzzy = validate_llm_result(
        {"intent": "search", "vehicle_company": "Honda", "vehicle_model": "Activa", "category": "brake show"},
        catalog,
    )
    assert (fuzzy["vehicle_company"], fuzzy["vehicle_model"]) == ("Honda", "Activa 6G")
    assert fuzzy["category"] == "Brake Shoe"

    # Company-only match
    company_only = validate_llm_result({"intent": "search", "vehicle_company": "Bajaj"}, catalog)
    assert company_only["vehicle_company"] == "Bajaj"
    assert company_only["vehicle_model"] is None

    # Boolean / huge quantity rejected
    assert validate_llm_result({"intent": "search", "quantity": True}, catalog)["quantity"] is None
    assert validate_llm_result({"intent": "search", "quantity": 1000}, catalog)["quantity"] is None


def test_resolve_provider_priority(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "", raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "", raising=False)
    assert resolve_provider() is None
    assert llm_status() == {"enabled": False, "provider": "none", "model": None}

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "gem-key", raising=False)
    assert resolve_provider() == ("gemini", settings.GEMINI_MODEL)
    assert llm_status()["provider"] == "gemini"

    # Groq wins in auto mode when both are present
    monkeypatch.setattr(settings, "GROQ_API_KEY", "groq-key", raising=False)
    assert resolve_provider() == ("groq", settings.GROQ_MODEL)
    assert llm_status()["provider"] == "groq"

    # Explicit provider selection
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini", raising=False)
    assert resolve_provider() == ("gemini", settings.GEMINI_MODEL)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq", raising=False)
    assert resolve_provider() == ("groq", settings.GROQ_MODEL)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "none", raising=False)
    assert resolve_provider() is None

    # Explicit provider without a key is disabled (no silent fallback to the other provider)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini", raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "", raising=False)
    assert resolve_provider() is None


def test_llm_extract_with_mocked_groq_and_gemini(db, monkeypatch):
    catalog = build_catalog(db)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-groq-key", raising=False)

    calls = {}

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["url"] = url
        calls["headers"] = headers
        calls["json"] = json
        calls["timeout"] = timeout
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": '{"intent":"search","vehicle_company":"Hero","vehicle_model":"Splendor Plus",'
                            '"category":"Clutch Plate","product_name":null,"part_number":null,"quantity":2,'
                            '"order_number":null,"mobile":null}'
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    result = llm_extract("mera splendor ka clutch wala part 2 chahiye", catalog)
    assert result["intent"] == "search"
    assert result["vehicle_company"] == "Hero"
    assert result["vehicle_model"] == "Splendor Plus"
    assert result["category"] == "Clutch Plate"
    assert result["quantity"] == 2
    # Request shape: Groq OpenAI-compatible chat completions with JSON mode
    assert calls["url"] == settings.GROQ_BASE_URL.rstrip("/") + "/chat/completions"
    assert calls["headers"]["Authorization"] == "Bearer test-groq-key"
    assert calls["json"]["model"] == settings.GROQ_MODEL
    assert calls["json"]["response_format"] == {"type": "json_object"}
    # Catalogue context is sent to the model, never prices
    user_prompt = calls["json"]["messages"][1]["content"]
    assert "Splendor Plus" in user_prompt
    assert "AP-CLP-1037" in user_prompt
    assert "590" not in user_prompt

    # Gemini provider
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini", raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key", raising=False)

    def fake_gemini_post(url, headers=None, json=None, timeout=None):
        calls["gemini_url"] = url
        calls["gemini_headers"] = headers
        return FakeResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '```json\n{"intent":"track_order","order_number":"ORD-20261223-AB12",'
                                    '"mobile":"9876543210"}\n```'
                                }
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(llm.httpx, "post", fake_gemini_post)
    gemini_result = llm_extract("order kahan hai", catalog)
    assert gemini_result["intent"] == "track_order"
    assert gemini_result["order_number"] == "ORD-20261223-AB12"
    assert gemini_result["mobile"] == "9876543210"
    assert "gemini-2.5-flash" in calls["gemini_url"]
    assert calls["gemini_headers"]["x-goog-api-key"] == "test-gemini-key"


def test_llm_extract_image_with_mocked_gemini(db, monkeypatch):
    catalog = build_catalog(db)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "", raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key", raising=False)
    png = b"\x89PNG\r\n\x1a\n" + b"photo-bytes"
    calls = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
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
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["url"] = url
        calls["headers"] = headers
        calls["json"] = json
        return FakeResponse()

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    result = llm_extract_image(png, "image/png", catalog, "ye kya part hai?")
    assert result["category"] == "Brake Shoe"
    assert (result["vehicle_company"], result["vehicle_model"]) == ("Hero", "Splendor Plus")
    parts = calls["json"]["contents"][0]["parts"]
    assert parts[0]["inlineData"]["mimeType"] == "image/png"
    assert parts[0]["inlineData"]["data"] == base64.b64encode(png).decode("ascii")
    assert "ye kya part hai?" in parts[1]["text"]
    assert "Brake Shoe" in parts[1]["text"]
    assert calls["headers"]["x-goog-api-key"] == "test-gemini-key"

    # Vision is Gemini-only; Groq/none simply return None without a network call.
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq", raising=False)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not be called")))
    assert llm_extract_image(png, "image/png", catalog) is None


def test_llm_extract_returns_none_on_errors_and_disabled(db, monkeypatch):
    catalog = build_catalog(db)

    # Disabled -> no network call at all
    monkeypatch.setattr(settings, "LLM_PROVIDER", "none", raising=False)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not be called")))
    assert llm_extract("anything", catalog) is None

    # Network failure -> None (rule-based fallback keeps working)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "groq", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key", raising=False)

    def failing_post(*args, **kwargs):
        raise llm.httpx.ConnectTimeout("timeout")

    monkeypatch.setattr(llm.httpx, "post", failing_post)
    assert llm_extract("anything", catalog) is None

    # Non-JSON output -> None
    class BadJson:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "I think the price is 500 rupees"}}]}

    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: BadJson())
    assert llm_extract("anything", catalog) is None


# ===========================================================================
# Demo dataset & public serialization
# ===========================================================================
def test_demo_dataset_shape_and_integrity():
    assert len(CATEGORIES) == 23
    assert len(PRODUCTS) == 115
    category_names = [c["name"] for c in CATEGORIES]
    assert len(set(category_names)) == len(CATEGORIES)

    part_numbers = [p["part_number"] for p in PRODUCTS]
    assert len(set(part_numbers)) == 115
    for pn in part_numbers:
        assert re.fullmatch(r"AP-[A-Z]{3}-\d{4}", pn), pn

    product_names = [p["name"] for p in PRODUCTS]
    assert len(set(product_names)) == 115

    out_of_stock = [p for p in PRODUCTS if p["stock"] == 0]
    assert [p["part_number"] for p in out_of_stock] == ["AP-SLN-1095"]

    low_stock = [p for p in PRODUCTS if 0 < p["stock"] <= p.get("min_stock_alert", 5)]
    assert len(low_stock) == 13

    for p in PRODUCTS:
        assert p["category"] in category_names
        assert p["purchase_price"] > 0
        assert p["selling_price"] > p["purchase_price"], p["part_number"]
        assert p["stock"] >= 0
        assert p["compat"], p["part_number"]
        for company, model, year_from, year_to, _note in p["compat"]:
            assert company and model
            assert year_from <= year_to

    companies = {c[0] for p in PRODUCTS for c in p["compat"]}
    assert companies == {"Hero", "Honda", "Bajaj", "TVS", "Royal Enfield", "Yamaha", "Suzuki", "Maruti Suzuki"}


def test_public_serializer_hides_admin_fields(db):
    from app.models import Product

    product = db.query(Product).filter(Product.part_number == "AP-CLP-1037").one()
    public = product_public(product).model_dump()
    assert set(public.keys()) == {
        "id", "name", "part_number", "brand", "category_id", "category_name", "selling_price",
        "stock", "in_stock", "description", "image_url", "compatibility", "compatibility_summary",
        "updated_at",
    }
    assert "purchase_price" not in public
    assert "min_stock_alert" not in public
    assert "is_active" not in public
    assert public["compatibility_summary"].startswith("Hero Splendor Plus")
