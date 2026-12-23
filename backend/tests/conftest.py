"""Shared pytest fixtures.

Every test gets a brand-new in-memory SQLite database seeded with the default
admin and the full demo catalogue, plus a FastAPI TestClient wired to it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402
from app.seed import seed_database  # noqa: E402

ADMIN_EMAIL = "admin@autopartshub.local"
ADMIN_PASSWORD = "Admin@123"


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    yield factory
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    session = session_factory()
    seed_database(session, include_demo=True)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db, session_factory, monkeypatch):
    """TestClient bound to the test database with rate limits disabled and LLM off."""

    def _override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    for attr in (
        "RATE_LIMIT_CHAT_PER_MINUTE",
        "RATE_LIMIT_TRACK_PER_MINUTE",
        "RATE_LIMIT_LOGIN_PER_MINUTE",
        "RATE_LIMIT_PUBLIC_PER_MINUTE",
    ):
        monkeypatch.setattr(settings, attr, 100000, raising=False)
    monkeypatch.setattr(settings, "SERVE_FRONTEND", False, raising=False)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "none", raising=False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "", raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "", raising=False)
    limiter.reset()

    # NOTE: intentionally NOT used as a context manager so the production lifespan
    # (which would seed the real on-disk database) does not run during tests.
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        limiter.reset()


@pytest.fixture()
def admin_headers(client):
    response = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def chat(client):
    """Send a chat message and return the parsed JSON response."""

    def _chat(message: str = "", session_id: str = "pytest-session", action: str | None = None, product_id: int | None = None):
        payload: dict = {"session_id": session_id, "message": message}
        if action is not None:
            payload["action"] = action
        if product_id is not None:
            payload["product_id"] = product_id
        response = client.post("/api/chat/message", json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    return _chat


@pytest.fixture()
def place_order(chat):
    """Run the complete chatbot order flow for the given search message and return the order card."""

    def _place(
        search_message: str,
        *,
        session_id: str = "pytest-session",
        quantity: str = "2",
        name: str = "Rahul Sharma",
        mobile: str = "9876543210",
        delivery: str = "pickup",
        address: str = "12 MG Road, Pune 411001",
    ) -> dict:
        first = chat(search_message, session_id=session_id)
        # Use the card button action (works for both single and multiple results).
        assert first["products"], first
        selected = chat(session_id=session_id, action="select_product", product_id=first["products"][0]["id"])
        assert selected["stage"] == "awaiting_quantity", selected
        assert chat(quantity, session_id=session_id)["stage"] == "awaiting_name"
        assert chat(name, session_id=session_id)["stage"] == "awaiting_mobile"
        assert chat(mobile, session_id=session_id)["stage"] == "awaiting_delivery_type"
        nxt = chat(delivery, session_id=session_id)
        if delivery.lower() in ("pickup", "shop pickup"):
            assert nxt["stage"] == "awaiting_confirm", nxt
        else:
            assert nxt["stage"] == "awaiting_address", nxt
            assert chat(address, session_id=session_id)["stage"] == "awaiting_confirm"
        done = chat("haan", session_id=session_id)
        assert done["intent"] == "order_created", done
        assert done["order"] is not None
        return done["order"]

    return _place
