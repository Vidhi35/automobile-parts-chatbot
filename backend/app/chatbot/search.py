"""Fuzzy product search over the live catalogue.

The search is intentionally strict about compatibility:
  * `matches`    -> products verified for the requested vehicle/category/part
  * `suggestions`-> similar products when no exact match exists; these are
                    flagged `compatible=False` when a vehicle was specified so
                    the chatbot never claims unverified compatibility.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import Product
from ..utils import compact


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
