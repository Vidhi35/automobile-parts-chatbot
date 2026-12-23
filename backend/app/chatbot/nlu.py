"""Rule-based NLU for Hinglish / Hindi / English customer messages.

`analyze(text, catalog)` extracts intent signals and entities. It never touches
the database directly: `build_catalog(db)` snapshots the live catalogue
(vehicles, categories, part numbers) once per request so every new enquiry is
matched against current data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Category, Product, VehicleCompatibility
from ..utils import compact
from .lexicon import (
    CANCEL_PHRASES,
    CATEGORY_ALIASES,
    COMPANY_ALIASES,
    DELIVERY_WORDS,
    GREETING_WORDS,
    HELP_PHRASES,
    NO_WORDS,
    NUMBER_WORDS,
    ORDER_WORDS,
    PICKUP_WORDS,
    STOPWORDS,
    THANKS_WORDS,
    TRACK_KEYWORDS,
    VEHICLE_ALIASES,
    YES_WORDS,
)

ORDER_RE = re.compile(r"\bORD[\s\-_]?(\d{8})[\s\-_]?([A-Za-z0-9]{4})\b", re.IGNORECASE)
_MOBILE_RE = re.compile(r"(?<!\d)(?:0|(?:\+|00)?91)?([6-9]\d{9})(?!\d)")


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------
def normalize(text: str) -> str:
    """Lowercase and keep only a-z / 0-9 tokens separated by single spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (text or "").lower())).strip()


def _boundary(phrase: str) -> str:
    return rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])"


def _has_phrase(norm_text: str, phrase: str) -> bool:
    return re.search(_boundary(phrase), norm_text) is not None


def _find(norm_text: str, items: List[Tuple[str, object]]) -> Optional[Tuple[str, object]]:
    """Return the first (longest) alias present in the text as a whole word."""
    for alias, value in items:
        if _has_phrase(norm_text, alias):
            return alias, value
    return None


def _remove_phrase(norm_text: str, phrase: str) -> str:
    out = re.sub(_boundary(phrase), " ", norm_text, count=1)
    return re.sub(r"\s+", " ", out).strip()


def _remove_token_sequence(norm_text: str, seq: List[str]) -> str:
    if not seq:
        return norm_text
    pattern = r"(?<![a-z0-9])" + r"\s*".join(re.escape(t) for t in seq) + r"(?![a-z0-9])"
    out = re.sub(pattern, " ", norm_text, count=1)
    return re.sub(r"\s+", " ", out).strip()


# ---------------------------------------------------------------------------
# Catalog snapshot
# ---------------------------------------------------------------------------
@dataclass
class Catalog:
    vehicle_exact: List[Tuple[str, Tuple[str, str]]] = field(default_factory=list)
    vehicle_exact_map: Dict[str, Tuple[str, str]] = field(default_factory=dict)
    vehicle_fuzzy: List[Tuple[str, str, str]] = field(default_factory=list)
    company_exact: List[Tuple[str, str]] = field(default_factory=list)
    company_map: Dict[str, str] = field(default_factory=dict)
    category_exact: List[Tuple[str, str]] = field(default_factory=list)
    category_map: Dict[str, str] = field(default_factory=dict)
    categories: List[str] = field(default_factory=list)
    vehicles: List[Tuple[str, str]] = field(default_factory=list)
    part_numbers: List[str] = field(default_factory=list)
    brands: List[str] = field(default_factory=list)


def build_catalog(db: Session) -> Catalog:
    """Build alias maps from the live database (vehicles, categories, part numbers)."""
    pairs = db.execute(
        select(VehicleCompatibility.vehicle_company, VehicleCompatibility.vehicle_model).distinct()
    ).all()
    vehicles = sorted({(c.strip(), m.strip()) for c, m in pairs if c and m})
    categories = [c for c in db.scalars(select(Category.name).order_by(Category.name)).all() if c]
    part_numbers = [
        p for p in db.scalars(select(Product.part_number).where(Product.is_active.is_(True))).all() if p
    ]
    brands = [
        b
        for b in db.scalars(select(Product.brand).where(Product.is_active.is_(True)).distinct()).all()
        if b
    ]

    # ---- vehicles ----
    vmap: Dict[str, Tuple[str, str]] = {}
    for company, model in vehicles:
        raw_aliases = {model, f"{company} {model}"}
        raw_aliases.update(VEHICLE_ALIASES.get(f"{company}|{model}", []))
        for alias in raw_aliases:
            na = normalize(alias)
            if na and na not in vmap:
                vmap[na] = (company, model)
    vehicle_exact = sorted(vmap.items(), key=lambda kv: (-len(kv[0]), kv[0]))
    vehicle_fuzzy = [(alias, c, m) for alias, (c, m) in vehicle_exact if len(alias) >= 4]

    # ---- companies ----
    canon_companies = sorted({c for c, _ in vehicles})
    cmap: Dict[str, str] = {}
    for company in canon_companies:
        cmap[normalize(company)] = company
    for alias, target in COMPANY_ALIASES.items():
        if target in canon_companies:
            cmap.setdefault(normalize(alias), target)
    company_exact = sorted(cmap.items(), key=lambda kv: (-len(kv[0]), kv[0]))

    # ---- categories ----
    catmap: Dict[str, str] = {}
    for name in categories:
        raw_aliases = {name}
        raw_aliases.update(CATEGORY_ALIASES.get(name, []))
        if " " not in name.lower():
            raw_aliases.add(name.lower() + "s")
        for alias in raw_aliases:
            na = normalize(alias)
            if na and na not in catmap:
                catmap[na] = name
    category_exact = sorted(catmap.items(), key=lambda kv: (-len(kv[0]), kv[0]))

    return Catalog(
        vehicle_exact=vehicle_exact,
        vehicle_exact_map=vmap,
        vehicle_fuzzy=vehicle_fuzzy,
        company_exact=company_exact,
        company_map=cmap,
        category_exact=category_exact,
        category_map=catmap,
        categories=categories,
        vehicles=vehicles,
        part_numbers=sorted(part_numbers, key=len, reverse=True),
        brands=brands,
    )


# ---------------------------------------------------------------------------
# Entity extraction
# ---------------------------------------------------------------------------
@dataclass
class Entities:
    vehicle_company: Optional[str] = None
    vehicle_model: Optional[str] = None
    category: Optional[str] = None
    part_number: Optional[str] = None
    quantity: Optional[int] = None
    order_number: Optional[str] = None
    mobile: Optional[str] = None
    product_text: str = ""

    def has_product_signal(self) -> bool:
        return bool(
            self.vehicle_company or self.vehicle_model or self.category
            or self.part_number or self.product_text
        )

    def has_any(self) -> bool:
        return self.has_product_signal() or self.quantity is not None or bool(self.order_number or self.mobile)

    @property
    def vehicle_label(self) -> Optional[str]:
        if self.vehicle_company and self.vehicle_model:
            return f"{self.vehicle_company} {self.vehicle_model}"
        if self.vehicle_model:
            return self.vehicle_model
        if self.vehicle_company:
            return self.vehicle_company
        return None


def extract_mobile(raw: str) -> Optional[str]:
    """Find an Indian 10-digit mobile number (tolerates +91, 0 prefix and separators)."""
    text = ORDER_RE.sub(" ", raw or "")
    collapsed = re.sub(r"(?<=\d)[\s\-]+(?=\d)", "", text)
    match = _MOBILE_RE.search(collapsed)
    return match.group(1) if match else None


def extract_order_number(raw: str) -> Optional[str]:
    match = ORDER_RE.search(raw or "")
    if not match:
        return None
    return f"ORD-{match.group(1)}-{match.group(2).upper()}"


def _fuzzy_vehicle(tokens: List[str], catalog: Catalog) -> Optional[Tuple[float, str, str, str]]:
    best: Optional[Tuple[float, str, str, str]] = None
    if not tokens:
        return None
    for n in (1, 2, 3):
        for i in range(0, max(0, len(tokens) - n + 1)):
            ngram = " ".join(tokens[i:i + n])
            if len(ngram) < 4:
                continue
            for alias, company, model in catalog.vehicle_fuzzy:
                score = fuzz.ratio(ngram, alias)
                if score >= 88 and (
                    best is None
                    or score > best[0]
                    or (score == best[0] and len(alias) > len(best[1]))
                ):
                    best = (score, alias, company, model)
    return best


def _fuzzy_category(tokens: List[str], catalog: Catalog) -> Optional[Tuple[float, str, str]]:
    best: Optional[Tuple[float, str, str]] = None
    if not tokens:
        return None
    for alias, name in catalog.category_exact:
        if len(alias) < 4:
            continue
        width = len(alias.split())
        for i in range(0, max(0, len(tokens) - width + 1)):
            ngram = " ".join(tokens[i:i + width])
            score = fuzz.ratio(ngram, alias)
            if score >= 86 and (
                best is None
                or score > best[0]
                or (score == best[0] and len(alias) > len(best[1]))
            ):
                best = (score, alias, name)
    return best


def _match_yes_no(words: List[str], norm: str) -> Optional[str]:
    """Return 'no', 'yes' or None. 'No' wins when both appear (e.g. 'haan nahi')."""
    for phrase in sorted(NO_WORDS, key=len, reverse=True):
        if " " in phrase and _has_phrase(norm, phrase):
            return "no"
    if any(w in NO_WORDS for w in words):
        return "no"
    for phrase in sorted(YES_WORDS, key=len, reverse=True):
        if " " in phrase and _has_phrase(norm, phrase):
            return "yes"
    if any(w in YES_WORDS for w in words):
        return "yes"
    return None


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------
@dataclass
class NLUResult:
    raw_text: str
    normalized: str
    intent: str
    entities: Entities
    is_greeting: bool = False
    is_thanks: bool = False
    is_help: bool = False
    is_cancel: bool = False
    yes_no: Optional[str] = None  # "yes" | "no" | None
    cleaned_text: str = ""


def analyze(text: str, catalog: Catalog) -> NLUResult:
    raw = (text or "").strip()
    norm = normalize(raw)
    words = norm.split()
    e = Entities()

    # ---- identifiers from the raw text ----
    e.order_number = extract_order_number(raw)
    e.mobile = extract_mobile(raw)
    working = norm

    # ---- part number (exact catalogue lookup, punctuation-insensitive) ----
    compact_raw = compact(raw)
    for pn in catalog.part_numbers:
        cp = compact(pn)
        if cp and cp in compact_raw:
            e.part_number = pn
            working = _remove_token_sequence(working, normalize(pn).split())
            break

    # ---- vehicle ----
    veh = _find(working, catalog.vehicle_exact)
    if veh:
        alias, (company, model) = veh  # type: ignore[misc]
        e.vehicle_company, e.vehicle_model = company, model
        working = _remove_phrase(working, alias)
        comp = _find(working, catalog.company_exact)
        if comp:
            working = _remove_phrase(working, comp[0])
    else:
        comp = _find(working, catalog.company_exact)
        if comp:
            e.vehicle_company = comp[1]  # type: ignore[assignment]
            working = _remove_phrase(working, comp[0])
        else:
            fuzzy = _fuzzy_vehicle(working.split(), catalog)
            if fuzzy:
                _, alias, company, model = fuzzy
                e.vehicle_company, e.vehicle_model = company, model
                working = _remove_phrase(working, alias)

    # ---- category ----
    cat = _find(working, catalog.category_exact)
    if cat:
        e.category = cat[1]  # type: ignore[assignment]
        working = _remove_phrase(working, cat[0])
    else:
        fuzzy_cat = _fuzzy_category(working.split(), catalog)
        if fuzzy_cat:
            _, alias, name = fuzzy_cat
            e.category = name
            working = _remove_phrase(working, alias)

    # ---- generic part-number-looking token (e.g. "AP-BSH-9999") ----
    if not e.part_number and not e.vehicle_model and not e.category and not e.vehicle_company:
        m = re.search(r"\b([A-Za-z]{2,5}[-_ ]?\d{3,6})\b", raw)
        if m:
            e.part_number = m.group(1).upper().replace(" ", "-").replace("_", "-")
            working = _remove_token_sequence(working, normalize(e.part_number).split())

    # ---- quantity (only from what is left after removing names/codes) ----
    m = re.search(r"(?<![a-z0-9])(\d{1,3})(?![a-z0-9])", working)
    if m:
        e.quantity = int(m.group(1))
        working = _remove_phrase(working, m.group(1))
    else:
        for token in working.split():
            if token in NUMBER_WORDS:
                e.quantity = NUMBER_WORDS[token]
                working = _remove_phrase(working, token)
                break

    # ---- remaining meaningful words = free-text product description ----
    product_tokens = [
        t for t in working.split() if t not in STOPWORDS and len(t) > 1
    ]
    e.product_text = " ".join(product_tokens)

    # ---- signals ----
    is_greeting = False
    if norm in GREETING_WORDS:
        is_greeting = True
    elif words and words[0] in GREETING_WORDS and len(words) <= 4:
        is_greeting = True
    else:
        for phrase in GREETING_WORDS:
            if " " in phrase and (norm == phrase or norm.startswith(phrase + " ")) and len(words) <= 5:
                is_greeting = True
                break

    is_thanks = norm in THANKS_WORDS or (len(words) <= 5 and any(w in THANKS_WORDS for w in words))
    is_help = any(_has_phrase(norm, phrase) for phrase in HELP_PHRASES)

    strong_track = any(
        _has_phrase(norm, k)
        for k in ("track", "tracking", "order id", "mera order", "my order", "delivery status",
                  "shipment", "dispatched", "dispatch", "pahunch", "pahuche", "pahuncha", "pahunchi")
    )
    weak_track = any(_has_phrase(norm, k) for k in ("kahan", "kaha", "status", "kahan tak", "kaha tak"))
    has_track = strong_track or (
        weak_track and ("order" in words or e.order_number is not None or e.mobile is not None)
    )
    # An Order ID on its own is an unambiguous tracking signal (e.g. "ORD-20261223-AB12 9876543210")
    if e.order_number is not None:
        has_track = True

    is_cancel = any(_has_phrase(norm, phrase) for phrase in CANCEL_PHRASES) and not has_track

    yes_no = _match_yes_no(words, norm)

    is_order_request = any(w in ORDER_WORDS for w in words) or "lena hai" in norm or "le lena" in norm

    if is_cancel:
        intent = "cancel"
    elif has_track:
        intent = "track_order"
    elif is_greeting:
        intent = "greeting"
    elif is_thanks:
        intent = "thanks"
    elif is_help:
        intent = "help"
    elif e.has_product_signal():
        intent = "search"
    elif is_order_request:
        intent = "order_request"
    elif e.quantity is not None and len(words) <= 3:
        intent = "quantity"
    elif yes_no == "yes":
        intent = "yes"
    elif yes_no == "no":
        intent = "no"
    else:
        intent = "unknown"

    return NLUResult(
        raw_text=raw,
        normalized=norm,
        intent=intent,
        entities=e,
        is_greeting=is_greeting,
        is_thanks=is_thanks,
        is_help=is_help,
        is_cancel=is_cancel,
        yes_no=yes_no,
        cleaned_text=" ".join(working.split()),
    )


# ---------------------------------------------------------------------------
# Stage-specific parsers
# ---------------------------------------------------------------------------
_ORDINALS: Dict[str, int] = {
    "first": 1, "pehla": 1, "pehli": 1, "1st": 1,
    "second": 2, "dusra": 2, "doosra": 2, "dusri": 2, "doosri": 2, "2nd": 2,
    "third": 3, "teesra": 3, "tisra": 3, "3rd": 3,
    "fourth": 4, "chautha": 4, "chauta": 4, "4th": 4,
    "fifth": 5, "panchva": 5, "panchwa": 5, "5th": 5,
}


def extract_selection(norm_text: str, count: int) -> Optional[int]:
    """Interpret '2', 'option 2', 'doosra', 'second wala' as a 1-based option index."""
    if count <= 0:
        return None
    tokens = (norm_text or "").split()
    if not tokens or len(tokens) > 7:
        return None
    for token in tokens:
        if token in ("last", "aakhri", "akhri"):
            return count
        if token in _ORDINALS:
            value = _ORDINALS[token]
            if 1 <= value <= count:
                return value
    for token in tokens:
        if token.isdigit():
            value = int(token)
            if 1 <= value <= count:
                return value
    return None


def parse_quantity(norm_text: str) -> Optional[int]:
    """Parse a positive integer quantity from digits or Hinglish/English number words."""
    tokens = (norm_text or "").split()
    for token in tokens:
        if token.isdigit():
            value = int(token)
            return value if value > 0 else None
    # multi-word number phrases first (e.g. "twenty five")
    for phrase, value in NUMBER_WORDS.items():
        if " " in phrase and phrase in norm_text:
            return value
    for token in tokens:
        if token in NUMBER_WORDS:
            return NUMBER_WORDS[token]
    return None


def extract_name(raw: str) -> Optional[str]:
    """Clean 'mera naam rahul hai' -> 'Rahul'. Returns None when it does not look like a name."""
    text = re.sub(r"[^A-Za-z\s.'-]", " ", raw or "")
    text = re.sub(r"\s+", " ", text).strip()
    low = text.lower()
    prefixes = [
        "my name is", "mera naam hai", "mera naam", "meri naam", "naam hai", "naam",
        "i am", "i'm", "im", "this is", "main", "mai", "myself",
    ]
    for prefix in prefixes:
        if low.startswith(prefix + " ") or low == prefix:
            text = text[len(prefix):].strip(" ,.-")
            low = text.lower()
            break
    for suffix in (" hai", " hoon", " hu", " here"):
        if low.endswith(suffix):
            text = text[: -len(suffix)].strip()
            low = text.lower()
    text = text.strip(" .,'-")
    if len(text) < 2 or len(text) > 60:
        return None
    if len(text.split()) > 6 or not re.search(r"[A-Za-z]{2}", text):
        return None
    return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in text.split())


def clean_address(raw: str) -> Optional[str]:
    """Basic cleaning/validation for a delivery address."""
    text = re.sub(r"\s+", " ", (raw or "").strip())
    low = text.lower()
    for prefix in ("mera address hai", "mera address", "my address is", "delivery address", "address", "pata", "ghar"):
        if low.startswith(prefix + " ") or low == prefix:
            text = text[len(prefix):].strip(" ,.:-")
            break
    text = text.strip(" ,.-")
    if len(text) < 8 or len(text) > 300:
        return None
    if not re.search(r"[A-Za-z]{2}", text):
        return None
    return text


def detect_delivery_preference(norm_text: str) -> Optional[str]:
    """Return 'pickup', 'delivery' or None from a normalized reply."""
    if any(_has_phrase(norm_text, w) for w in PICKUP_WORDS):
        return "pickup"
    if any(_has_phrase(norm_text, w) for w in DELIVERY_WORDS):
        return "delivery"
    return None
