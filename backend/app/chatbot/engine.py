"""Conversation engine: deterministic state machine + live database answers.

Rules that are never broken:
  * Prices, stock, availability, compatibility and order status ALWAYS come from
    the database at the moment of the message (never from the LLM, never cached).
  * Suggestions for non-compatible vehicles are clearly labelled as unverified.
  * An order is only created after an explicit "yes" confirmation.
"""
from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..constants import ORDER_STATUS_LABELS, ORDER_STATUS_MESSAGES
from ..exceptions import InsufficientStockError, ServiceError
from ..models import Order, Product
from ..services.orders import create_order, track_order
from ..utils import format_inr
from .llm import llm_extract, llm_extract_image, llm_status
from .nlu import (
    Catalog,
    Entities,
    NLUResult,
    analyze,
    build_catalog,
    clean_address,
    detect_delivery_preference,
    extract_mobile,
    extract_name,
    extract_order_number,
    extract_selection,
    normalize,
    parse_quantity,
)
from .search import SearchHit, search_catalog_db

logger = logging.getLogger("app.chatbot.engine")

SUGGESTIONS: List[str] = [
    "Splendor brake shoe",
    "Activa 6G engine oil",
    "Pulsar 150 air filter",
    "Track my order",
]

HELP_TEXT = (
    "Here's what I can help you with:\n"
    "• Product search — by product name, part number, vehicle or category "
    "(e.g. 'Splendor clutch plate' or 'AP-BSH-1023')\n"
    "• Price & stock — always live from the database\n"
    "• Vehicle compatibility — which part fits your vehicle\n"
    "• Order — select a product, then share quantity, name, mobile and address\n"
    "• Order tracking — with your Order ID and registered mobile number\n\n"
    "You can type in English or Hinglish."
)

STAGES = {
    "idle",
    "awaiting_selection",
    "awaiting_quantity",
    "awaiting_name",
    "awaiting_mobile",
    "awaiting_delivery_type",
    "awaiting_address",
    "awaiting_confirm",
    "awaiting_track_order_id",
    "awaiting_track_mobile",
}

_LOOSE_ORDER_RE = re.compile(r"(?<!\d)(\d{8})[\s\-_]?([A-Za-z0-9]{4})(?!\d)")


@dataclass
class EngineResult:
    reply: str
    intent: str
    stage: str
    products: List[Product] = field(default_factory=list)
    order: Optional[Order] = None
    quick_replies: List[str] = field(default_factory=list)
    state: Dict[str, Any] = field(default_factory=dict)
    llm_used: bool = False
    enquiry: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------
def _blank_state() -> Dict[str, Any]:
    return {
        "stage": "idle",
        "results": [],
        "suggestions": False,
        "selected_product_id": None,
        "quantity": None,
        "hint_quantity": None,
        "customer_name": None,
        "mobile": None,
        "delivery_type": None,
        "address": None,
        "track_order_number": None,
        "customer_id": None,
    }


def _coerce_state(state: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    base = _blank_state()
    if isinstance(state, dict):
        for key in base:
            if key in state:
                base[key] = state[key]
    if base["stage"] not in STAGES:
        base["stage"] = "idle"
    if not isinstance(base["results"], list):
        base["results"] = []
    return base


def _clear_flow(state: Dict[str, Any]) -> Dict[str, Any]:
    """Reset the conversation flow but keep the linked customer id."""
    fresh = _blank_state()
    fresh["customer_id"] = state.get("customer_id")
    return fresh


def welcome_text() -> str:
    return (
        f"Hello! 👋 I'm the smart assistant for {settings.BUSINESS_NAME}.\n"
        "Ask me about spare-part prices, stock and vehicle compatibility, or place an order — "
        "everything comes live from the database.\n\n"
        "You can type in English or Hinglish."
    )


def _money(value: Any) -> str:
    return f"₹{format_inr(float(value or 0))}"


def _result(
    state: Dict[str, Any],
    reply: str,
    intent: str,
    *,
    products: Optional[List[Product]] = None,
    order: Optional[Order] = None,
    quick: Optional[List[str]] = None,
    llm_used: bool = False,
    enquiry: Optional[Dict[str, Any]] = None,
) -> EngineResult:
    return EngineResult(
        reply=reply,
        intent=intent,
        stage=state["stage"],
        products=list(products or []),
        order=order,
        quick_replies=list(quick or []),
        state=state,
        llm_used=llm_used,
        enquiry=enquiry,
    )


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
def _get_product(db: Session, product_id: Any) -> Optional[Product]:
    if not product_id:
        return None
    try:
        pid = int(product_id)
    except (TypeError, ValueError):
        return None
    return db.scalar(
        select(Product).where(Product.id == pid).options(selectinload(Product.compatibilities))
    )


def _load_products_by_ids(db: Session, ids: List[int]) -> List[Product]:
    if not ids:
        return []
    rows = db.scalars(
        select(Product).where(Product.id.in_(ids)).options(selectinload(Product.compatibilities))
    ).unique().all()
    by_id = {p.id: p for p in rows}
    return [by_id[i] for i in ids if i in by_id]


def _llm_enabled() -> bool:
    return bool(llm_status()["enabled"])


# ---------------------------------------------------------------------------
# LLM merge (entities only - validated against the catalogue)
# ---------------------------------------------------------------------------
def _merge_llm(e: Entities, data: Dict[str, Any], override_text: bool = False) -> bool:
    changed = False
    if not e.vehicle_company and not e.vehicle_model and (data.get("vehicle_company") or data.get("vehicle_model")):
        e.vehicle_company = data.get("vehicle_company")
        e.vehicle_model = data.get("vehicle_model")
        changed = True
    if not e.category and data.get("category"):
        e.category = data["category"]
        changed = True
    if not e.part_number and data.get("part_number"):
        e.part_number = data["part_number"]
        changed = True
    llm_text = normalize(data.get("product_name") or "")
    if llm_text and not e.product_text:
        e.product_text = llm_text
        changed = True
    elif llm_text and override_text and not e.category and not e.part_number and llm_text != e.product_text:
        e.product_text = llm_text
        changed = True
    if e.quantity is None and data.get("quantity"):
        e.quantity = int(data["quantity"])
        changed = True
    if not e.order_number and data.get("order_number"):
        e.order_number = data["order_number"]
        changed = True
    if not e.mobile and data.get("mobile"):
        e.mobile = data["mobile"]
        changed = True
    return changed


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def handle_message(
    db: Session,
    state: Optional[Dict[str, Any]],
    message: str = "",
    action: Optional[str] = None,
    product_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
) -> EngineResult:
    state = _coerce_state(copy.deepcopy(state))
    text = (message or "").strip()
    catalog = build_catalog(db)

    # Direct product selection from a UI card button ("Select" / "Order via chat")
    if action == "select_product" and product_id is not None:
        return _select_product(db, state, int(product_id), catalog)

    nlu = analyze(text, catalog)

    # Reset / cancel works in every stage (in the confirm stage it aborts the order)
    if nlu.is_cancel:
        state = _clear_flow(state)
        return _result(
            state,
            "Okay! 👍 Tell me which part you need — product name, part number or vehicle model.",
            "cancel",
            quick=SUGGESTIONS,
        )

    handlers = {
        "awaiting_track_order_id": _handle_track_order_id,
        "awaiting_track_mobile": _handle_track_mobile,
        "awaiting_selection": _handle_selection,
        "awaiting_quantity": _handle_quantity,
        "awaiting_name": _handle_name,
        "awaiting_mobile": _handle_mobile,
        "awaiting_delivery_type": _handle_delivery_type,
        "awaiting_address": _handle_address,
        "awaiting_confirm": _handle_confirm,
    }
    handler = handlers.get(state["stage"])
    if handler is not None:
        result = handler(db, state, nlu, text, catalog, conversation_id)
        if result is not None:
            return result

    # ---- fresh intents ----
    if nlu.is_greeting:
        reply = (
            "Hello! 👋 Which spare part are you looking for? You can type a product name, "
            "part number or vehicle model — for example 'Splendor brake shoe' or 'Activa 6G engine oil'."
        )
        return _result(state, reply, "greeting", quick=SUGGESTIONS)
    if nlu.is_thanks:
        return _result(
            state,
            "You're welcome! 😊 Let me know if you need anything else.",
            "thanks",
            quick=SUGGESTIONS,
        )
    if nlu.is_help:
        return _result(state, HELP_TEXT, "help", quick=SUGGESTIONS)
    if nlu.intent == "track_order":
        return _start_track(db, state, nlu)

    return _handle_search(db, state, nlu, catalog, text, conversation_id)


def handle_photo_message(
    db: Session,
    state: Optional[Dict[str, Any]],
    *,
    image_bytes: bytes,
    image_mime: str,
    caption: str = "",
    conversation_id: Optional[int] = None,
) -> EngineResult:
    """Handle a customer photo: identify the part with vision, then search the live DB."""
    state = _coerce_state(copy.deepcopy(state))
    text = (caption or "").strip()
    catalog = build_catalog(db)
    vision_data = llm_extract_image(image_bytes, image_mime, catalog, text)

    if vision_data is None:
        if text:
            caption_nlu = analyze(text, catalog)
            if caption_nlu.entities.has_product_signal():
                return handle_message(db, state, message=text, conversation_id=conversation_id)
        return _result(
            state,
            "Photo mil gayi, lekin main isse part pehchan nahi paya. "
            "Kripya product ka naam, part number ya vehicle model type karein "
            "(e.g. 'Splendor brake shoe' or 'Activa 6G engine oil').",
            "photo",
            quick=SUGGESTIONS,
        )

    entities = Entities()
    _merge_llm(entities, vision_data, override_text=True)
    caption_nlu = analyze(text, catalog) if text else None
    if caption_nlu is not None:
        cap = caption_nlu.entities
        if not entities.vehicle_company and not entities.vehicle_model:
            entities.vehicle_company = cap.vehicle_company
            entities.vehicle_model = cap.vehicle_model
        if not entities.category:
            entities.category = cap.category
        if not entities.part_number:
            entities.part_number = cap.part_number
        if entities.quantity is None:
            entities.quantity = cap.quantity
        if not entities.has_product_signal() and cap.has_product_signal():
            entities.product_text = cap.product_text

    if not entities.has_product_signal():
        if text and caption_nlu is not None and caption_nlu.entities.has_product_signal():
            return handle_message(db, state, message=text, conversation_id=conversation_id)
        return _result(
            state,
            "Photo mil gayi, lekin usme koi spare part clearly nahi dikha. "
            "Kripya product ka naam, part number ya vehicle model type karein.",
            "photo",
            quick=SUGGESTIONS,
        )

    nlu = NLUResult(
        raw_text=text,
        normalized=normalize(text),
        intent="search",
        entities=entities,
        cleaned_text=text,
    )
    label = entities.category or entities.product_text or entities.part_number or "spare part"
    vehicle = entities.vehicle_label
    prefix = f"Photo se pehchana: {label}" + (f" ({vehicle})" if vehicle else "") + ".\n\n"
    search_text = text or f"photo {label} {vehicle or ''}".strip()
    result = _handle_search(db, state, nlu, catalog, search_text, conversation_id)
    result.reply = prefix + result.reply
    result.llm_used = True
    if result.enquiry:
        result.enquiry["query"] = (text or f"Photo: {label}")[:1000]
    return result


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
def _build_search_reply(entities: Entities, chosen: List[SearchHit], is_suggestion: bool) -> str:
    vehicle = entities.vehicle_label
    count = len(chosen)
    lines: List[str] = []

    if is_suggestion:
        if vehicle and entities.category:
            lines.append(
                f"We couldn't find an exact {entities.category} match for '{vehicle}'. "
                "These are similar products — their compatibility with your vehicle is not verified in our database, "
                "so please confirm before ordering:"
            )
        elif vehicle:
            lines.append(
                f"We couldn't find an exact match for '{vehicle}'. These are similar products — "
                "their compatibility is not verified:"
            )
        elif entities.part_number:
            lines.append(f"We couldn't find an exact match for part number '{entities.part_number}'. These are similar products:")
        else:
            lines.append("We couldn't find an exact match. These are similar products:")
    else:
        if vehicle and entities.category:
            lines.append(
                f"{entities.category} is available for {vehicle}:" if count == 1
                else f"Found {count} {entities.category} options for {vehicle}:"
            )
        elif vehicle:
            lines.append(f"These parts are available for {vehicle}:")
        elif entities.category:
            lines.append(f"{entities.category} is available:" if count == 1 else f"{entities.category} options:")
        elif entities.part_number:
            lines.append(f"Result for part number {entities.part_number}:")
        else:
            lines.append("Here are the matching products:")

    if all(hit.product.stock <= 0 for hit in chosen):
        lines.append("⚠️ This product is currently out of stock." if count == 1 else "⚠️ These products are currently out of stock.")

    if count == 1:
        product = chosen[0].product
        if product.stock > 0:
            lines.append(
                f"Price: {_money(product.selling_price)} | Stock: {product.stock} available. "
                "Want to order? Type 'yes' or click Select on the product card."
            )
        else:
            lines.append("You can search for another product.")
    else:
        lines.append(f"To order, reply with the option number (1-{count}).")
    return "\n".join(lines)


def _handle_search(
    db: Session,
    state: Dict[str, Any],
    nlu: NLUResult,
    catalog: Catalog,
    text: str,
    conversation_id: Optional[int],
) -> EngineResult:
    entities = nlu.entities
    llm_used = False
    llm_enabled = _llm_enabled()

    # "Order place karna hai" without any product -> ask which product
    if nlu.intent == "order_request" and not entities.has_product_signal():
        state = _clear_flow(state)
        return _result(
            state,
            "Sure! Which product would you like to order? Tell me the product name or vehicle model — "
            "for example 'Splendor brake shoe' or 'Activa 6G engine oil'.",
            "order_request",
            quick=SUGGESTIONS,
        )

    # Rule-based NLU found nothing usable -> optionally ask the LLM for intent/entities
    if not entities.has_product_signal() and llm_enabled and nlu.intent in ("unknown", "quantity", "yes", "no"):
        data = llm_extract(text, catalog)
        if data:
            llm_used = True
            _merge_llm(entities, data)
            if data.get("intent") == "track_order" and (entities.order_number or entities.mobile):
                return _start_track(db, state, nlu)
            if not entities.has_product_signal() and data.get("intent") == "greeting":
                return _result(state, "Hello! 👋 Which spare part are you looking for?", "greeting", quick=SUGGESTIONS, llm_used=True)
            if not entities.has_product_signal() and data.get("intent") == "help":
                return _result(state, HELP_TEXT, "help", quick=SUGGESTIONS, llm_used=True)

    if not entities.has_product_signal():
        state = _clear_flow(state)
        return _result(
            state,
            "Sorry, I didn't understand that. Please tell me the product name, part number or vehicle model — "
            "for example 'Splendor brake shoe' or 'Activa 6G engine oil'.",
            "fallback",
            quick=SUGGESTIONS,
            llm_used=llm_used,
        )

    def _run_search() -> tuple:
        return search_catalog_db(
            db,
            vehicle_company=entities.vehicle_company,
            vehicle_model=entities.vehicle_model,
            category=entities.category,
            product_text=entities.product_text,
            part_number=entities.part_number,
            limit=5,
        )

    hits, suggestions = _run_search()

    # No exact match -> one more attempt with the LLM's structured reading of the message
    if not hits and not suggestions and llm_enabled and not llm_used:
        data = llm_extract(text, catalog)
        if data:
            llm_used = True
            if _merge_llm(entities, data, override_text=True):
                hits, suggestions = _run_search()

    chosen: List[SearchHit] = hits or suggestions
    is_suggestion = not hits and bool(suggestions)

    if not chosen:
        state = _clear_flow(state)
        vehicle = entities.vehicle_label
        what = entities.category or entities.part_number or entities.product_text or "this product"
        if vehicle:
            reply = f"Sorry, we couldn't find '{what}' for {vehicle} right now. You can try another product or vehicle model."
        else:
            reply = f"Sorry, we couldn't find '{what}' right now. You can search with another name, part number or vehicle model."
        reply += (
            "\n\nYou can also browse our categories — for example Engine Oil, Brake Shoe, "
            "Clutch Plate, Battery or Tyre."
        )
        return _result(
            state,
            reply,
            "search",
            quick=SUGGESTIONS,
            llm_used=llm_used,
            enquiry={"query": text, "matched_product_id": None, "status": "open"},
        )

    chosen_products = [hit.product for hit in chosen]
    state = _clear_flow(state)
    state["stage"] = "awaiting_selection"
    state["results"] = [p.id for p in chosen_products]
    state["suggestions"] = is_suggestion
    state["hint_quantity"] = (
        entities.quantity if (entities.quantity is not None and 1 <= entities.quantity <= 99) else None
    )

    if len(chosen_products) == 1:
        quick = ["Yes, place order"] if chosen_products[0].stock > 0 else SUGGESTIONS
    else:
        quick = [str(i) for i in range(1, len(chosen_products) + 1)]

    return _result(
        state,
        _build_search_reply(entities, chosen, is_suggestion),
        "search",
        products=chosen_products,
        quick=quick,
        llm_used=llm_used,
        enquiry={
            "query": text,
            "matched_product_id": chosen_products[0].id,
            "status": "resolved",
        },
    )


# ---------------------------------------------------------------------------
# Selection & quantity
# ---------------------------------------------------------------------------
def _select_product(db: Session, state: Dict[str, Any], product_id: int, catalog: Catalog) -> EngineResult:
    product = _get_product(db, product_id)
    if product is None or not product.is_active:
        remaining = [pid for pid in (state.get("results") or []) if pid != product_id]
        state["results"] = remaining
        if not remaining:
            state = _clear_flow(state)
        return _result(
            state,
            "This product is no longer available. Please choose another product or start a new search.",
            "select_product",
            quick=SUGGESTIONS,
        )

    if product.stock <= 0:
        reply = f"'{product.name}' is currently out of stock (stock: 0). Please choose another option or search for a different product."
        remaining = [pid for pid in (state.get("results") or []) if pid != product_id]
        state["results"] = remaining
        if remaining and state["stage"] == "awaiting_selection":
            remaining_products = _load_products_by_ids(db, remaining)
            state["results"] = [p.id for p in remaining_products]
            return _result(
                state,
                reply,
                "select_product",
                products=remaining_products,
                quick=[str(i) for i in range(1, len(remaining_products) + 1)],
            )
        state = _clear_flow(state)
        return _result(state, reply, "select_product", quick=SUGGESTIONS)

    was_suggestion = bool(state.get("suggestions"))
    hint = state.get("hint_quantity")
    price = float(product.selling_price)

    state["selected_product_id"] = product.id
    state["stage"] = "awaiting_quantity"
    state["quantity"] = None
    state["hint_quantity"] = None

    warning = ""
    if was_suggestion:
        warning = (
            "\n⚠️ Note: this product's compatibility with your vehicle is not verified in our database. "
            "Please confirm with your vehicle before ordering."
        )

    if isinstance(hint, int) and 1 <= hint <= 99:
        if hint <= product.stock:
            state["quantity"] = hint
            state["stage"] = "awaiting_name"
            reply = (
                f"Selected: {product.name} (Part No. {product.part_number}) — "
                f"{_money(price)} × {hint} = {_money(price * hint)}.{warning}\n"
                f"In stock ({product.stock} pcs). Now please tell me your full name for the order:"
            )
            return _result(state, reply, "select_product", products=[product])
        reply = (
            f"Selected: {product.name} (Part No. {product.part_number}) — {_money(price)}.{warning}\n"
            f"You asked for {hint} pieces, but only {product.stock} pieces are in stock. How many pieces do you need?"
        )
        return _result(state, reply, "select_product", products=[product], quick=[str(product.stock)])

    reply = (
        f"Selected: {product.name} (Part No. {product.part_number}) — {_money(price)} | "
        f"Stock: {product.stock} available.{warning}\n\n"
        "How many pieces do you need? (enter a number, e.g. 2)"
    )
    return _result(state, reply, "select_product", products=[product], quick=["1", "2", "5"])


def _handle_selection(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    result_ids = [int(i) for i in (state.get("results") or [])]
    if not result_ids:
        state["stage"] = "idle"
        return None

    products = _load_products_by_ids(db, result_ids)
    if not products:
        state = _clear_flow(state)
        return _result(state, "These products are no longer available. Please start a new search.", "search", quick=SUGGESTIONS)

    valid_ids = [p.id for p in products]
    state["results"] = valid_ids
    quick = [str(i) for i in range(1, len(valid_ids) + 1)]

    index = extract_selection(nlu.normalized, len(valid_ids))
    if index is not None:
        return _select_product(db, state, valid_ids[index - 1], catalog)

    if nlu.yes_no == "yes" or nlu.intent == "order_request":
        if len(valid_ids) == 1:
            return _select_product(db, state, valid_ids[0], catalog)
        return _result(
            state,
            f"Which option would you like? Enter a number (1-{len(valid_ids)}).",
            "selection",
            products=products,
            quick=quick,
        )

    if nlu.yes_no == "no":
        state = _clear_flow(state)
        return _result(state, "Okay! Would you like to look for another product? Tell me a name or vehicle model.", "cancel", quick=SUGGESTIONS)

    # A new product description / greeting / tracking request -> handle as a fresh message
    if nlu.entities.has_product_signal() or nlu.is_greeting or nlu.is_thanks or nlu.is_help or nlu.intent == "track_order":
        structured = bool(
            nlu.entities.vehicle_company or nlu.entities.vehicle_model
            or nlu.entities.category or nlu.entities.part_number
        )
        if structured or nlu.is_greeting or nlu.is_thanks or nlu.is_help or nlu.intent == "track_order":
            return None
        # Free text only (no vehicle/category/part number): start a new search only
        # when it actually matches something, otherwise keep the current options.
        text_hits, text_suggestions = search_catalog_db(
            db, product_text=nlu.entities.product_text, limit=1
        )
        if text_hits or text_suggestions:
            return None

    return _result(
        state,
        f"Please enter the option number (1-{len(valid_ids)}) or search for a new product.",
        "selection",
        products=products,
        quick=quick,
    )


def _handle_quantity(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    product = _get_product(db, state.get("selected_product_id"))
    if product is None or not product.is_active:
        state = _clear_flow(state)
        return _result(state, "This product is no longer available. Please search for a new product.", "order_flow", quick=SUGGESTIONS)

    entities = nlu.entities
    # Customer described a different part -> treat it as a new search
    if entities.vehicle_company or entities.vehicle_model or entities.category or entities.part_number:
        return None

    quantity = entities.quantity if entities.quantity is not None else parse_quantity(nlu.normalized)

    if quantity is None:
        if nlu.yes_no == "no":
            state = _clear_flow(state)
            return _result(state, "Okay, order cancelled. Would you like to look for another product?", "order_flow", quick=SUGGESTIONS)
        return _result(
            state,
            f"How many pieces do you need? Please enter only a number (e.g. 1, 2, 5). {product.stock} pieces are in stock.",
            "order_flow",
            quick=["1", "2", "5"],
        )

    if quantity < 1 or quantity > 99:
        return _result(state, "You can order between 1 and 99 pieces in a single order. How many pieces do you need?", "order_flow")

    if quantity > product.stock:
        if product.stock <= 0:
            state = _clear_flow(state)
            return _result(state, f"'{product.name}' is currently out of stock. Please search for another product.", "order_flow", quick=SUGGESTIONS)
        return _result(
            state,
            f"Sorry, only {product.stock} pieces of '{product.name}' are in stock. "
            f"Please enter {product.stock} or fewer.",
            "order_flow",
            quick=[str(product.stock)],
        )

    state["quantity"] = quantity
    state["stage"] = "awaiting_name"
    return _result(state, f"{quantity} piece(s) noted! ✅ Now please tell me your full name for the order:", "order_flow")


# ---------------------------------------------------------------------------
# Order collection: name -> mobile -> delivery -> address -> confirm
# ---------------------------------------------------------------------------
def _handle_name(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    if nlu.yes_no == "no":
        state = _clear_flow(state)
        return _result(state, "Okay, order cancelled. Let me know if you need any other product.", "order_flow", quick=SUGGESTIONS)
    name = extract_name(text)
    if not name:
        return _result(state, "Please enter your valid name (letters only, e.g. 'Rahul Sharma').", "order_flow")
    state["customer_name"] = name
    state["stage"] = "awaiting_mobile"
    return _result(
        state,
        f"Thank you, {name}! Now please share your 10-digit mobile number (e.g. 9876543210). "
        "You'll use this number to track your order.",
        "order_flow",
    )


def _handle_mobile(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    mobile = nlu.entities.mobile or extract_mobile(text)
    if not mobile:
        return _result(
            state,
            "That mobile number doesn't look valid. Please enter a 10-digit number starting with 6-9 (e.g. 9876543210).",
            "order_flow",
        )
    state["mobile"] = mobile
    state["stage"] = "awaiting_delivery_type"
    return _result(state, "Would you like home delivery or shop pickup?", "order_flow", quick=["Home Delivery", "Shop Pickup"])


def _summary_text(db: Session, state: Dict[str, Any]) -> str:
    product = _get_product(db, state.get("selected_product_id"))
    if product is None:
        return "📋 Order summary:"
    quantity = int(state.get("quantity") or 0)
    total = float(product.selling_price) * quantity
    lines = [
        "📋 Order summary:",
        f"• Product: {product.name} (Part No. {product.part_number})",
        f"• Quantity: {quantity}",
        f"• Price: {_money(product.selling_price)} × {quantity} = {_money(total)}",
        f"• Name: {state.get('customer_name')}",
        f"• Mobile: {state.get('mobile')}",
    ]
    if state.get("delivery_type") == "pickup":
        lines.append(f"• Delivery: Shop Pickup — {settings.BUSINESS_ADDRESS}")
    else:
        lines.append(f"• Delivery: Home Delivery — {state.get('address')}")
    return "\n".join(lines)


def _handle_delivery_type(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    preference = detect_delivery_preference(nlu.normalized)
    if preference is None:
        return _result(
            state,
            "Please choose — 'Home Delivery' or 'Shop Pickup'? (Type 'delivery' for home delivery or 'pickup' for shop pickup)",
            "order_flow",
            quick=["Home Delivery", "Shop Pickup"],
        )
    state["delivery_type"] = preference
    if preference == "pickup":
        state["address"] = ""
        state["stage"] = "awaiting_confirm"
        return _result(
            state,
            _summary_text(db, state) + "\n\nConfirm this order? Type 'yes' or 'no'.",
            "order_flow",
            quick=["Yes, confirm", "No, cancel"],
        )
    state["stage"] = "awaiting_address"
    return _result(state, "Please share your full delivery address (house no., street, area, city, pincode).", "order_flow")


def _handle_address(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    address = clean_address(text)
    if not address:
        return _result(
            state,
            "That address looks too short. Please share your full address (house no., street, area, city, pincode).",
            "order_flow",
        )
    state["address"] = address
    state["stage"] = "awaiting_confirm"
    return _result(
        state,
        _summary_text(db, state) + "\n\nConfirm this order? Type 'yes' or 'no'.",
        "order_flow",
        quick=["Yes, confirm", "No, cancel"],
    )


def _handle_confirm(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    if nlu.yes_no == "no":
        state = _clear_flow(state)
        return _result(state, "Okay, the order has been cancelled. Let me know if you need any other product.", "order_flow", quick=SUGGESTIONS)
    if nlu.yes_no != "yes":
        return _result(
            state,
            "To confirm the order, type 'yes'; to cancel, type 'no'.",
            "order_flow",
            quick=["Yes, confirm", "No, cancel"],
        )

    product = _get_product(db, state.get("selected_product_id"))
    if product is None or not product.is_active:
        state = _clear_flow(state)
        return _result(state, "Sorry, this product is no longer available. Please search for a new product.", "order_flow", quick=SUGGESTIONS)

    try:
        order = create_order(
            db,
            customer_name=state.get("customer_name") or "",
            mobile=state.get("mobile") or "",
            delivery_type=state.get("delivery_type") or "",
            delivery_address=state.get("address") or "",
            product=product,
            quantity=int(state.get("quantity") or 0),
            conversation_id=conversation_id,
        )
    except InsufficientStockError as exc:
        # Stock changed between selection and confirmation -> go back to quantity
        fresh = _get_product(db, product.id)
        if fresh is None or fresh.stock <= 0:
            state = _clear_flow(state)
            return _result(
                state,
                f"'{product.name}' is now out of stock. Please search for another product.",
                "order_flow",
                quick=SUGGESTIONS,
            )
        state["stage"] = "awaiting_quantity"
        state["quantity"] = None
        return _result(state, f"{exc.message} Please enter the new quantity.", "order_flow", quick=[str(fresh.stock)])
    except ServiceError as exc:
        return _result(state, f"Could not place the order: {exc.message}", "order_flow")

    customer_id = order.customer_id
    state = _clear_flow(state)
    state["customer_id"] = customer_id

    item = order.items[0]
    reply = "\n".join(
        [
            "✅ Order placed! 🎉",
            f"Order ID: {order.order_number}",
            f"Product: {item.product_name} × {item.quantity}",
            f"Total: {_money(order.total_amount)}",
            f"Status: {ORDER_STATUS_LABELS[order.status]} — {ORDER_STATUS_MESSAGES[order.status]}",
            "",
            "Our team will call you shortly to confirm. To check your order status, "
            "type 'Track my order' or visit the Track Order page with your Order ID and mobile number.",
        ]
    )
    return _result(
        state,
        reply,
        "order_created",
        order=order,
        quick=["Track my order", "New search"],
    )


# ---------------------------------------------------------------------------
# Order tracking
# ---------------------------------------------------------------------------
def _loose_order_number(text: str) -> Optional[str]:
    match = _LOOSE_ORDER_RE.search(text or "")
    if not match:
        return None
    return f"ORD-{match.group(1)}-{match.group(2).upper()}"


def _start_track(db: Session, state: Dict[str, Any], nlu: NLUResult) -> EngineResult:
    entities = nlu.entities
    order_number = entities.order_number or extract_order_number(nlu.raw_text)
    mobile = entities.mobile
    state = _clear_flow(state)
    state["stage"] = "awaiting_track_order_id"

    if order_number and mobile:
        return _verify_track(db, state, order_number, mobile)
    if order_number:
        state["track_order_number"] = order_number
        return _result(
            state,
            f"Got your Order ID: {order_number}. Now please share the 10-digit mobile number registered with this order.",
            "track_order",
        )
    if mobile:
        state["mobile"] = mobile
        return _result(
            state,
            "Got your mobile number. Now please share your Order ID (e.g. ORD-20261223-AB12).",
            "track_order",
        )
    return _result(
        state,
        "To track your order, please share your Order ID and registered mobile number.\n"
        "Order ID format: ORD-YYYYMMDD-XXXX (you received it when the order was placed).",
        "track_order",
    )


def _handle_track_order_id(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    entities = nlu.entities
    order_number = entities.order_number or extract_order_number(text) or _loose_order_number(text)
    mobile = entities.mobile or extract_mobile(text) or state.get("mobile")
    if not order_number:
        if nlu.is_greeting or nlu.is_thanks or nlu.is_help:
            return None
        return _result(
            state,
            "I couldn't read that Order ID. Format: ORD-YYYYMMDD-XXXX (e.g. ORD-20261223-AB12). Please try again.",
            "track_order",
        )
    if mobile:
        return _verify_track(db, state, order_number, mobile)
    state["track_order_number"] = order_number
    state["stage"] = "awaiting_track_mobile"
    return _result(
        state,
        f"Order ID: {order_number}. Now please share the 10-digit mobile number registered with this order.",
        "track_order",
    )


def _handle_track_mobile(
    db: Session, state: Dict[str, Any], nlu: NLUResult, text: str, catalog: Catalog, conversation_id: Optional[int]
) -> Optional[EngineResult]:
    mobile = nlu.entities.mobile or extract_mobile(text)
    if not mobile:
        if nlu.is_greeting or nlu.is_thanks or nlu.is_help:
            return None
        return _result(
            state,
            "That mobile number doesn't look valid. Please enter the 10-digit registered mobile number (e.g. 9876543210).",
            "track_order",
        )
    return _verify_track(db, state, state.get("track_order_number") or "", mobile)


def _verify_track(db: Session, state: Dict[str, Any], order_number: str, mobile: str) -> EngineResult:
    order = track_order(db, order_number, mobile)
    if order is None:
        state = _clear_flow(state)
        state["stage"] = "awaiting_track_order_id"
        return _result(
            state,
            "The Order ID and mobile number did not match. Please check both and try again — "
            "for example: ORD-20261223-AB12 9876543210",
            "track_order",
        )

    state = _clear_flow(state)
    lines = [
        f"📦 Order {order.order_number}",
        f"Status: {ORDER_STATUS_LABELS[order.status]} — {ORDER_STATUS_MESSAGES[order.status]}",
    ]
    for item in order.items:
        lines.append(f"• {item.product_name} × {item.quantity} — {_money(item.line_total)}")
    lines.append(f"Total: {_money(order.total_amount)}")
    if order.delivery_type == "pickup":
        lines.append(f"Delivery: Shop Pickup — {settings.BUSINESS_ADDRESS}")
    else:
        lines.append(f"Delivery: {order.delivery_address}")
    lines.append(f"Order date: {order.created_at.strftime('%d %b %Y, %I:%M %p')} UTC")
    return _result(state, "\n".join(lines), "track_order", order=order, quick=["New search"])
