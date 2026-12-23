"""Optional LLM integration (Groq / Google Gemini) for natural-language understanding.

IMPORTANT: the LLM is used ONLY to turn a free-form customer message into a
small, validated JSON of intent + entities (vehicle, category, part number,
quantity ...). It never produces prices, stock, availability or order data -
those always come from the database. If no API key is configured, or the
provider fails, the rule-based NLU is used and the chatbot keeps working.

Supported providers (free tiers available):
  * Groq  - https://console.groq.com/keys          (OpenAI-compatible API)
  * Gemini - https://aistudio.google.com/app/apikey
"""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Dict, Optional, Tuple

import httpx
from rapidfuzz import fuzz

from ..config import settings
from ..utils import compact
from .nlu import Catalog, extract_mobile, extract_order_number, normalize

logger = logging.getLogger("app.chatbot.llm")

ALLOWED_INTENTS = {"search", "track_order", "order_request", "greeting", "thanks", "help", "other"}

SYSTEM_PROMPT = """You are the language-understanding module of an automobile spare-parts shop chatbot in India.
Customers write in Hinglish (Hindi written in Latin script), Hindi or English.
Your ONLY job is to extract the customer's intent and product search entities from ONE message.
Return ONLY a valid JSON object (no markdown, no explanation) with exactly these keys:
{
  "intent": "search" | "track_order" | "order_request" | "greeting" | "thanks" | "help" | "other",
  "vehicle_company": string | null,
  "vehicle_model": string | null,
  "category": string | null,
  "product_name": string | null,
  "part_number": string | null,
  "quantity": integer | null,
  "order_number": string | null,
  "mobile": string | null
}
Rules:
- vehicle_company / vehicle_model / category MUST be copied from the catalogue lists in the user message. If unsure use null.
- product_name is free text for the part the customer asks for when no category fits (e.g. "clutch lever"), else null.
- quantity is the number of pieces wanted (e.g. "10 pieces" -> 10), else null.
- NEVER answer the question, NEVER guess or invent prices, stock, products, part numbers or order IDs.
- Examples:
  "Splendor ka clutch plate kitne ka hai?" -> intent search, vehicle_company Hero, vehicle_model Splendor Plus, category Clutch Plate, quantity null
  "Activa ke 2 brake shoe chahiye" -> intent search, vehicle_company Honda, vehicle_model Activa 6G, category Brake Shoe, quantity 2
  "Mera order kahan tak pahuncha?" -> intent track_order
  "Order place karna hai" -> intent order_request
"""


# ---------------------------------------------------------------------------
# Provider resolution
# ---------------------------------------------------------------------------
def resolve_provider() -> Optional[Tuple[str, str]]:
    """Return (provider, model) for the configured LLM, or None when disabled."""
    provider = (settings.LLM_PROVIDER or "auto").strip().lower()
    groq_key = (settings.GROQ_API_KEY or "").strip()
    gemini_key = (settings.GEMINI_API_KEY or "").strip()

    if provider == "none":
        return None
    if provider == "groq":
        return ("groq", settings.GROQ_MODEL) if groq_key else None
    if provider == "gemini":
        return ("gemini", settings.GEMINI_MODEL) if gemini_key else None
    # auto
    if groq_key:
        return ("groq", settings.GROQ_MODEL)
    if gemini_key:
        return ("gemini", settings.GEMINI_MODEL)
    return None


def llm_status() -> Dict[str, Any]:
    resolved = resolve_provider()
    if not resolved:
        return {"enabled": False, "provider": "none", "model": None}
    return {"enabled": True, "provider": resolved[0], "model": resolved[1]}


# ---------------------------------------------------------------------------
# Prompt building
# ---------------------------------------------------------------------------
def build_catalog_context(catalog: Catalog) -> str:
    by_company: Dict[str, list] = {}
    for company, model in catalog.vehicles:
        by_company.setdefault(company, []).append(model)
    vehicle_lines = [f"- {company}: {', '.join(sorted(models))}" for company, models in sorted(by_company.items())]
    part_numbers = ", ".join(catalog.part_numbers[:150])
    return (
        "VEHICLE CATALOGUE (company: models):\n"
        + "\n".join(vehicle_lines)
        + "\n\nCATEGORIES:\n- "
        + "\n- ".join(catalog.categories)
        + f"\n\nKNOWN PART NUMBERS (format AP-XXX-0000): {part_numbers}\n"
    )


def build_user_prompt(message: str, catalog: Catalog) -> str:
    return f"{build_catalog_context(catalog)}\nCUSTOMER MESSAGE:\n{message}\n\nReturn only the JSON object."


# ---------------------------------------------------------------------------
# Provider calls (sync httpx; called from FastAPI's threadpool)
# ---------------------------------------------------------------------------
def _call_groq(model: str, user_prompt: str) -> str:
    url = settings.GROQ_BASE_URL.rstrip("/") + "/chat/completions"
    response = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY.strip()}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
            "max_tokens": 400,
            "response_format": {"type": "json_object"},
        },
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"] or ""


def _call_gemini(model: str, user_prompt: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )
    response = httpx.post(
        url,
        headers={
            "x-goog-api-key": settings.GEMINI_API_KEY.strip(),
            "Content-Type": "application/json",
        },
        json={
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 400,
                "responseMimeType": "application/json",
            },
        },
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"] or ""


def _call_gemini_image(model: str, user_prompt: str, image_bytes: bytes, mime_type: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    image_b64 = base64.b64encode(image_bytes).decode("ascii")
    response = httpx.post(
        url,
        headers={
            "x-goog-api-key": settings.GEMINI_API_KEY.strip(),
            "Content-Type": "application/json",
        },
        json={
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"inlineData": {"mimeType": mime_type, "data": image_b64}},
                        {"text": user_prompt},
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 400,
                "responseMimeType": "application/json",
            },
        },
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"] or ""


def _parse_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except (ValueError, TypeError):
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(cleaned[start:end + 1])
            return data if isinstance(data, dict) else None
        except (ValueError, TypeError):
            return None
    return None


# ---------------------------------------------------------------------------
# Validation against the live catalogue (never trust raw LLM output)
# ---------------------------------------------------------------------------
def _clean_str(value: Any, max_len: int = 120) -> Optional[str]:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > max_len:
        return None
    return value


def _canonical_vehicle(company: Any, model: Any, catalog: Catalog) -> Tuple[Optional[str], Optional[str]]:
    company_s = _clean_str(company)
    model_s = _clean_str(model)
    if not company_s and not model_s:
        return None, None

    # exact / alias lookup first
    for candidate in (f"{company_s or ''} {model_s or ''}".strip(), model_s or "", company_s or ""):
        if not candidate:
            continue
        hit = catalog.vehicle_exact_map.get(normalize(candidate))
        if hit:
            return hit
    # fuzzy model match
    if model_s:
        target = normalize(f"{company_s or ''} {model_s}".strip())
        best = None
        for alias, (c, m) in catalog.vehicle_exact_map.items():
            score = fuzz.ratio(target, alias)
            if score >= 85 and (best is None or score > best[0]):
                best = (score, c, m)
        if best:
            return best[1], best[2]
    # company only
    if company_s:
        hit_c = catalog.company_map.get(normalize(company_s))
        if hit_c:
            return hit_c, None
    return None, None


def _canonical_category(value: Any, catalog: Catalog) -> Optional[str]:
    name = _clean_str(value, 80)
    if not name:
        return None
    target = normalize(name)
    for category in catalog.categories:
        if normalize(category) == target:
            return category
    best = None
    for category in catalog.categories:
        score = fuzz.ratio(target, normalize(category))
        if score >= 85 and (best is None or score > best[0]):
            best = (score, category)
    return best[1] if best else None


def validate_llm_result(data: Dict[str, Any], catalog: Catalog) -> Dict[str, Any]:
    intent = data.get("intent") if isinstance(data.get("intent"), str) else "other"
    intent = intent.strip().lower()
    if intent not in ALLOWED_INTENTS:
        intent = "other"

    company, model = _canonical_vehicle(data.get("vehicle_company"), data.get("vehicle_model"), catalog)
    category = _canonical_category(data.get("category"), catalog)

    part_number = _clean_str(data.get("part_number"), 60)
    if part_number:
        # only accept part numbers that exist in the catalogue
        cp = compact(part_number)
        matched = next((pn for pn in catalog.part_numbers if compact(pn) == cp), None)
        part_number = matched  # None if it does not exist

    quantity = data.get("quantity")
    if isinstance(quantity, bool) or not isinstance(quantity, (int, float)):
        quantity = None
    else:
        quantity = int(quantity)
        if quantity < 1 or quantity > 999:
            quantity = None

    product_name = _clean_str(data.get("product_name"), 120)

    order_number = None
    if isinstance(data.get("order_number"), str):
        order_number = extract_order_number(data["order_number"])
    mobile = None
    if isinstance(data.get("mobile"), (str, int)):
        mobile = extract_mobile(str(data["mobile"]))

    return {
        "intent": intent,
        "vehicle_company": company,
        "vehicle_model": model,
        "category": category,
        "product_name": product_name,
        "part_number": part_number,
        "quantity": quantity,
        "order_number": order_number,
        "mobile": mobile,
    }


def llm_extract(message: str, catalog: Catalog) -> Optional[Dict[str, Any]]:
    """Ask the configured LLM to extract structured entities. Returns None on any failure."""
    resolved = resolve_provider()
    if not resolved:
        return None
    provider, model = resolved
    user_prompt = build_user_prompt(message, catalog)
    try:
        if provider == "groq":
            raw_text = _call_groq(model, user_prompt)
        elif provider == "gemini":
            raw_text = _call_gemini(model, user_prompt)
        else:
            return None
    except Exception as exc:  # network error, bad key, quota exceeded, timeout ...
        logger.warning("LLM provider '%s' failed, falling back to rule-based NLU: %s", provider, exc)
        return None

    data = _parse_json(raw_text)
    if data is None:
        logger.warning("LLM provider '%s' returned non-JSON output", provider)
        return None
    return validate_llm_result(data, catalog)


def vision_enabled() -> bool:
    """Gemini vision is available when Gemini is enabled/auto and a key is configured."""
    provider = (settings.LLM_PROVIDER or "auto").strip().lower()
    if provider not in ("auto", "gemini"):
        return False
    return bool((settings.GEMINI_API_KEY or "").strip())


def llm_extract_image(
    image_bytes: bytes,
    mime_type: str,
    catalog: Catalog,
    caption: str = "",
) -> Optional[Dict[str, Any]]:
    """Identify a spare part from a customer photo using Gemini vision.

    Returns validated intent/entities (never prices or stock) or None when
    vision is disabled or the provider fails.
    """
    if not vision_enabled():
        return None
    model = settings.GEMINI_MODEL
    image_prompt = (
        f"{build_catalog_context(catalog)}\n"
        "The customer sent a PHOTO of an automobile spare part. Identify the part shown "
        "and, if visible, the vehicle/company it belongs to. Use the catalogue categories "
        "above for the category field. If no category matches, put a short part description "
        "in product_name. Never guess prices, stock, part numbers or order IDs.\n"
        f"CUSTOMER CAPTION: {caption or '(none)'}\n\n"
        "Return only the JSON object."
    )
    try:
        raw_text = _call_gemini_image(model, image_prompt, image_bytes, mime_type)
    except Exception as exc:
        logger.warning("Gemini vision failed, falling back to text/rule NLU: %s", exc)
        return None
    data = _parse_json(raw_text)
    if data is None:
        logger.warning("Gemini vision returned non-JSON output")
        return None
    return validate_llm_result(data, catalog)
