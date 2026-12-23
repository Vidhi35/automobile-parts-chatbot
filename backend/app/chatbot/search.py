"""Product search over the live catalogue.

Two-stage design:
  1. Candidate retrieval (bounded, database-side):
       * PostgreSQL uses pg_trgm indexes for typo-tolerant product/part-number
         matching plus indexed category / vehicle-compatibility filters.
       * SQLite (local development and tests) falls back to loading the active
         catalogue, which keeps the tiny local dataset simple and exact.
  2. Re-ranking in Python (RapidFuzz) over only the retrieved candidates, so the
     existing scoring, top-results limit and response semantics are preserved.

The search is intentionally strict about compatibility:
  * `matches`    -> products verified for the requested vehicle/category/part
  * `suggestions`-> similar products when no exact match exists; these are
                    flagged `compatible=False` when a vehicle was specified so
                    the chatbot never claims unverified compatibility.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from rapidfuzz import fuzz
from sqlalchemy import and_, case, column, desc, func, literal, or_, select, table
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from ..models import Category, Product, VehicleCompatibility
from ..utils import compact

logger = logging.getLogger("app.chatbot.search")

# Lightweight table definition to check pg_extension without raw SQL.
_PG_EXTENSION = table("pg_extension", column("extname"), schema="pg_catalog")

# Maximum rows fetched from PostgreSQL per candidate query. Normal catalogue
# searches have a top-N limit of 5, so this leaves ample room for re-ranking
# while keeping memory/query cost independent of total catalogue size.
_CANDIDATE_LIMIT = 120


@dataclass
class SearchHit:
    product: Product
    score: float
    compatible: Optional[bool]  # True verified, False not verified, None no vehicle asked
    reason: str = "match"


def load_active_products(db: Session) -> List[Product]:
    stmt = (
        select(Product)
        .where(Product.is_active.is_(True))
        .options(selectinload(Product.compatibilities))
        .order_by(Product.name.asc())
    )
    return list(db.scalars(stmt).unique().all())


def _compat_state(product: Product, company: Optional[str], model: Optional[str]) -> Optional[bool]:
    """True if verified for the vehicle, False if not, None if no vehicle was given."""
    if not company and not model:
        return None
    for c in product.compatibilities:
        comp_match = (not company) or c.vehicle_company.lower() == company.lower()
        model_match = (not model) or c.vehicle_model.lower() == model.lower()
        if comp_match and model_match:
            return True
    return False


# ---------------------------------------------------------------------------
# PostgreSQL candidate retrieval (pg_trgm + indexed filters)
# ---------------------------------------------------------------------------
def _compact_part_number_expr():
    """Punctuation-insensitive lower-case part number expression (matches the index)."""
    return func.lower(func.regexp_replace(func.lower(Product.part_number), "[^a-z0-9]", "", "g"))


def _category_name_expr():
    return select(Category.name).where(Category.id == Product.category_id).scalar_subquery()


def _product_haystack_expr():
    return func.lower(
        Product.name
        + " "
        + func.coalesce(Product.brand, "")
        + " "
        + func.coalesce(_category_name_expr(), "")
    )


def _text_conditions(query: str):
    """Index-friendly pg_trgm / substring conditions for the free-text query.

    All values are bound parameters - no text from the customer or LLM is ever
    interpolated into SQL.
    """
    q = (query or "").strip().lower()
    conditions = []
    fields = [
        func.lower(Product.name),
        func.lower(Product.brand),
        func.lower(_category_name_expr()),
    ]
    for field in fields:
        # `%` = trigram similarity, `%>` = word_similarity(query, field);
        # both are supported by gin_trgm_ops indexes.
        conditions.append(field.op("%")(q))
        conditions.append(field.op("%>")(q))
    tokens = [t for t in q.split() if len(t) >= 3][:8]
    for token in tokens:
        pattern = f"%{token}%"
        for field in fields:
            conditions.append(field.like(pattern))
    return conditions


def _part_number_conditions(pn_compact: str):
    expr = _compact_part_number_expr()
    return or_(
        expr == pn_compact,
        expr.like(f"{pn_compact}%"),
        expr.like(f"%{pn_compact}%"),
        func.strpos(literal(pn_compact), expr) > 0,
        expr.op("%")(pn_compact),
        expr.op("%>")(pn_compact),
    )


def _base_candidate_select():
    return (
        select(Product)
        .where(Product.is_active.is_(True))
        .options(selectinload(Product.compatibilities))
    )


def _vehicle_condition(company: Optional[str], model: Optional[str]):
    conditions = []
    if company:
        conditions.append(func.lower(VehicleCompatibility.vehicle_company) == company)
    if model:
        conditions.append(func.lower(VehicleCompatibility.vehicle_model) == model)
    return Product.compatibilities.any(and_(*conditions))


def _ordered_candidates(stmt, *, text: str, part_number: Optional[str]):
    in_stock_first = case((Product.stock > 0, 0), else_=1)
    if part_number:
        order = [desc(func.similarity(_compact_part_number_expr(), part_number)), in_stock_first, Product.name.asc()]
    elif text:
        relevance = func.word_similarity(literal(text), _product_haystack_expr())
        order = [desc(relevance), desc(func.similarity(func.lower(Product.name), text)), in_stock_first, Product.name.asc()]
    else:
        order = [in_stock_first, Product.name.asc()]
    return stmt.order_by(*order).limit(_CANDIDATE_LIMIT)


def _postgres_candidates(
    db: Session,
    *,
    company: Optional[str],
    model: Optional[str],
    category: Optional[str],
    text: str,
    part_number: Optional[str],
) -> List[Product]:
    pn_compact = compact(part_number) if part_number else None
    vehicle_specified = bool(company or model)

    # ---- exact (punctuation-insensitive) part number --------------------
    if pn_compact:
        exact_stmt = (
            _base_candidate_select()
            .where(_compact_part_number_expr() == pn_compact)
            .limit(_CANDIDATE_LIMIT)
        )
        exact = list(db.scalars(exact_stmt).unique().all())
        if exact:
            # When a full part number exists, only that product is considered
            # (the Python scorer will label it primary or unverified suggestion).
            return exact

    candidates: List[Product] = []
    seen_ids: set[int] = set()

    def _collect(stmt) -> None:
        for product in db.scalars(stmt).unique().all():
            if product.id not in seen_ids:
                seen_ids.add(product.id)
                candidates.append(product)

    if pn_compact:
        # Fuzzy / prefix part-number candidates. Category & vehicle are applied
        # later by the scorer (look-alike suggestions may be outside them).
        stmt = _base_candidate_select().where(_part_number_conditions(pn_compact))
        _collect(_ordered_candidates(stmt, text="", part_number=pn_compact))
        return candidates

    if category:
        category_condition = Product.category.has(func.lower(Category.name) == category)
    else:
        category_condition = None

    # A category filter already bounds the candidate set; keep the existing
    # behaviour where every product in that category is a primary match (text
    # is used for ordering/scoring, not for excluding category results).
    apply_text_filter = bool(text) and not category

    # ---- verified-vehicle candidates (primaries) ------------------------
    stmt = _base_candidate_select()
    if category_condition is not None:
        stmt = stmt.where(category_condition)
    if vehicle_specified:
        stmt = stmt.where(_vehicle_condition(company, model))
    if apply_text_filter:
        stmt = stmt.where(or_(*_text_conditions(text)))
    _collect(_ordered_candidates(stmt, text=text, part_number=None))

    # ---- relaxed candidates (unverified suggestions) --------------------
    # Only needed when a vehicle was specified and we may have to show similar
    # products outside that vehicle's verified fitments.
    if vehicle_specified and (category or text):
        relaxed = _base_candidate_select()
        if category_condition is not None:
            relaxed = relaxed.where(category_condition)
        if apply_text_filter:
            relaxed = relaxed.where(or_(*_text_conditions(text)))
        _collect(_ordered_candidates(relaxed, text=text, part_number=None))

    return candidates


def _pg_trgm_available(db: Session) -> bool:
    cached = db.info.get("pg_trgm_available")
    if cached is not None:
        return bool(cached)
    try:
        available = (
            db.scalar(
                select(_PG_EXTENSION.c.extname).where(_PG_EXTENSION.c.extname == literal("pg_trgm"))
            )
            is not None
        )
    except Exception:  # pragma: no cover - defensive
        available = False
    db.info["pg_trgm_available"] = available
    return available


def search_catalog_db(
    db: Session,
    *,
    vehicle_company: Optional[str] = None,
    vehicle_model: Optional[str] = None,
    category: Optional[str] = None,
    product_text: str = "",
    part_number: Optional[str] = None,
    limit: int = 5,
) -> Tuple[List[SearchHit], List[SearchHit]]:
    """Search the live catalogue using the best path for the active database."""
    company = vehicle_company.strip().lower() if vehicle_company else None
    model = vehicle_model.strip().lower() if vehicle_model else None
    cat = category.strip().lower() if category else None
    text = (product_text or "").strip().lower()

    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else ""

    candidates: Optional[List[Product]] = None
    if dialect == "postgresql" and _pg_trgm_available(db):
        try:
            candidates = _postgres_candidates(
                db,
                company=company,
                model=model,
                category=cat,
                text=text,
                part_number=part_number,
            )
        except SQLAlchemyError:
            logger.warning("PostgreSQL candidate retrieval failed; falling back to full scan", exc_info=True)
            db.rollback()
            candidates = None

    if candidates is None:
        # SQLite / PostgreSQL without pg_trgm: bounded local catalog scan with
        # the original Python scoring for exact behavioural compatibility.
        candidates = load_active_products(db)

    return search_catalog(
        candidates,
        vehicle_company=vehicle_company,
        vehicle_model=vehicle_model,
        category=category,
        product_text=product_text,
        part_number=part_number,
        limit=limit,
    )


def search_catalog(
    products: Sequence[Product],
    *,
    vehicle_company: Optional[str] = None,
    vehicle_model: Optional[str] = None,
    category: Optional[str] = None,
    product_text: str = "",
    part_number: Optional[str] = None,
    limit: int = 5,
) -> Tuple[List[SearchHit], List[SearchHit]]:
    company = vehicle_company.strip().lower() if vehicle_company else None
    model = vehicle_model.strip().lower() if vehicle_model else None
    cat = category.strip().lower() if category else None
    pn_compact = compact(part_number) if part_number else None
    text = (product_text or "").strip().lower()

    vehicle_specified = bool(company or model)
    category_specified = bool(cat)

    # When the customer typed a full part number, only that exact product is a primary
    # match (fuzzy look-alike part numbers are not shown as suggestions either).
    exact_pn_ids = set()
    if pn_compact:
        exact_pn_ids = {p.id for p in products if compact(p.part_number) == pn_compact}

    primaries: List[SearchHit] = []
    suggestions: List[SearchHit] = []

    for p in products:
        compat_state = _compat_state(p, company, model)
        cat_name = p.category.name if p.category else ""
        cat_ok = (not category_specified) or (cat_name.lower() == cat)
        hay = f"{p.name} {p.brand} {cat_name}".lower()
        text_score = float(fuzz.token_set_ratio(text, hay)) if text else 0.0

        # ---- part number score ----
        pn_score = 0.0
        pn_ok = True
        if pn_compact:
            pc = compact(p.part_number)
            if pc == pn_compact:
                pn_score = 100.0
            elif exact_pn_ids:
                pn_ok = False
            elif pn_compact in pc or pc in pn_compact:
                pn_score = 85.0
            else:
                ratio = float(fuzz.ratio(pn_compact, pc))
                if ratio >= 82.0:
                    pn_score = ratio
                else:
                    pn_ok = False

        # ---- primary (strict) match ----
        primary_ok = pn_ok and cat_ok and (compat_state is True if vehicle_specified else True)
        if primary_ok and not category_specified and not pn_compact:
            # Vehicle-only / free-text queries need a reasonable textual match, so
            # "Splendor ka turbocharger" never returns unrelated Splendor parts.
            # (No text at all = "Splendor ke parts" -> list everything for the vehicle.)
            primary_ok = (not text) or text_score >= 50.0

        if primary_ok:
            score = 0.0
            if vehicle_specified:
                score += 60.0
            if category_specified:
                score += 45.0
            if pn_compact:
                score += pn_score * 0.9
            score += text_score * 0.35
            if text and p.brand and p.brand.lower() in text:
                score += 15.0
            if text and text in hay:
                score += 10.0
            if p.stock > 0:
                score += 3.0
            primaries.append(
                SearchHit(product=p, score=round(score, 2), compatible=True if vehicle_specified else None, reason="match")
            )
            continue

        # ---- suggestion (relaxed) ----
        suggestion_score = 0.0
        if pn_compact:
            suggestion_score = pn_score
        elif category_specified and cat_ok:
            suggestion_score = 70.0 + (text_score * 0.2 if text else 0.0)
            if text and text_score < 30.0:
                suggestion_score -= 15.0
        elif text:
            suggestion_score = text_score if text_score >= 60.0 else 0.0
        if suggestion_score > 0.0:
            if p.stock > 0:
                suggestion_score += 2.0
            suggestions.append(
                SearchHit(
                    product=p,
                    score=round(suggestion_score, 2),
                    compatible=False if vehicle_specified else None,
                    reason="suggested",
                )
            )

    def _sort_key(hit: SearchHit):
        return (-hit.score, 0 if hit.product.stock > 0 else 1, hit.product.name.lower())

    primaries.sort(key=_sort_key)
    suggestions.sort(key=_sort_key)
    return primaries[:limit], suggestions[:limit]
