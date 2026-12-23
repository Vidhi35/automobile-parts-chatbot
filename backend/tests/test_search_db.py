"""Focused tests for database-backed product search (PostgreSQL path + SQLite fallback)."""
from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.dialects import postgresql

from app.chatbot import search as search_module
from app.chatbot.search import (
    _base_candidate_select,
    _compact_part_number_expr,
    _part_number_conditions,
    _text_conditions,
    load_active_products,
    search_catalog,
    search_catalog_db,
)


# ---------------------------------------------------------------------------
# Exact part-number search
# ---------------------------------------------------------------------------
def test_db_search_exact_part_number(db):
    hits, suggestions = search_catalog_db(db, part_number="AP-CLP-1037")
    assert [h.product.part_number for h in hits] == ["AP-CLP-1037"]
    assert suggestions == []
    assert float(hits[0].product.selling_price) == 590.0

    # Punctuation-insensitive exact lookup ("apclp1037")
    hits, suggestions = search_catalog_db(db, part_number="apclp1037")
    assert [h.product.part_number for h in hits] == ["AP-CLP-1037"]
    assert suggestions == []

    # Fuzzy/prefix part numbers still find look-alikes
    hits, suggestions = search_catalog_db(db, part_number="AP-CLP-104")
    found = {h.product.part_number for h in hits} | {s.product.part_number for s in suggestions}
    assert "AP-CLP-1040" in found
    assert len(found) >= 2


# ---------------------------------------------------------------------------
# Typo-tolerant free-text search
# ---------------------------------------------------------------------------
def test_db_search_typo_tolerant_text(db):
    hits, _ = search_catalog_db(db, product_text="break shoe")
    assert hits, "expected typo-tolerant matches for 'break shoe'"
    assert hits[0].product.category.name == "Brake Shoe"
    assert any(h.product.category.name == "Brake Shoe" for h in hits)

    # Truncated word
    hits, _ = search_catalog_db(db, product_text="clutch pla")
    assert hits
    assert any(h.product.category.name == "Clutch Plate" for h in hits)


# ---------------------------------------------------------------------------
# Vehicle compatibility
# ---------------------------------------------------------------------------
def test_db_search_verified_vehicle_compatibility(db):
    hits, suggestions = search_catalog_db(
        db, vehicle_company="Honda", vehicle_model="Activa 6G", category="Brake Shoe"
    )
    assert [h.product.part_number for h in hits] == ["AP-BSH-1024"]
    assert hits[0].compatible is True
    assert suggestions
    assert all(s.compatible is False for s in suggestions)


# ---------------------------------------------------------------------------
# Suggestions and no-match behaviour
# ---------------------------------------------------------------------------
def test_db_search_suggestions_are_unverified_and_no_match_is_empty(db):
    hits, suggestions = search_catalog_db(
        db, vehicle_company="Hero", vehicle_model="Splendor Plus", category="Wiper Blade"
    )
    assert hits == []
    assert suggestions
    assert all(s.compatible is False for s in suggestions)
    assert all(s.product.category.name == "Wiper Blade" for s in suggestions)

    hits, suggestions = search_catalog_db(
        db, vehicle_company="Hero", vehicle_model="Splendor Plus", product_text="turbocharger"
    )
    assert hits == []
    assert suggestions == []

    hits, suggestions = search_catalog_db(db, part_number="AP-FAKE-9999")
    assert hits == []
    assert suggestions == []


# ---------------------------------------------------------------------------
# SQLite fallback
# ---------------------------------------------------------------------------
def test_sqlite_fallback_matches_legacy_scoring(db, monkeypatch):
    def _postgres_should_not_run(*args, **kwargs):  # pragma: no cover - assertion guard
        raise AssertionError("PostgreSQL candidate retrieval must not run on SQLite")

    monkeypatch.setattr(search_module, "_postgres_candidates", _postgres_should_not_run)

    # db fixture is an in-memory SQLite session
    assert db.get_bind().dialect.name == "sqlite"
    catalog = load_active_products(db)
    cases = [
        dict(part_number="AP-CLP-1037"),
        dict(part_number="AP-CLP-104"),
        dict(vehicle_company="Honda", vehicle_model="Activa 6G", category="Brake Shoe"),
        dict(vehicle_company="Hero", vehicle_model="Splendor Plus", category="Wiper Blade"),
        dict(vehicle_company="Hero", vehicle_model="Splendor Plus", product_text="turbocharger"),
        dict(product_text="break shoe"),
        dict(category="Engine Oil"),
    ]
    for kwargs in cases:
        db_hits, db_sug = search_catalog_db(db, limit=5, **kwargs)
        legacy_hits, legacy_sug = search_catalog(catalog, limit=5, **kwargs)
        assert [h.product.part_number for h in db_hits] == [h.product.part_number for h in legacy_hits], kwargs
        assert [s.product.part_number for s in db_sug] == [s.product.part_number for s in legacy_sug], kwargs


# ---------------------------------------------------------------------------
# PostgreSQL candidate SQL is parameterized (no input embedded in SQL text)
# ---------------------------------------------------------------------------
def test_postgres_candidate_query_is_parameterized():
    hostile = "x%'; DROP TABLE products;--"
    cond = or_(*_text_conditions(hostile))
    stmt = _base_candidate_select().where(cond)
    compiled = stmt.compile(dialect=postgresql.dialect())
    sql_text = str(compiled)
    assert "DROP TABLE" not in sql_text.upper()
    assert hostile not in sql_text
    assert hostile.lower() in [str(v) for v in compiled.params.values()]

    pn_cond = _part_number_conditions("apclp104")
    pn_sql = str(_base_candidate_select().where(pn_cond).compile(dialect=postgresql.dialect()))
    assert "apclp104" not in pn_sql
    assert "regexp_replace" in pn_sql
    assert "lower" in pn_sql

    # Compact expression must lower-case before stripping non-alphanumerics.
    expr = str(_compact_part_number_expr().compile(dialect=postgresql.dialect()))
    assert "lower(regexp_replace(lower(products.part_number)" in expr
