"""Product image URL helpers.

Databases seeded by older versions point at per-category SVG placeholders
(``/static/products/<slug>.svg``).  Realistic dummy photos are bundled at
``/static/products/photos/<slug>.jpg``.  Resolve legacy paths at read time so
existing databases (including Render's managed Postgres) show the photos
without needing a data migration first.
"""
from __future__ import annotations

import re

from .config import STATIC_DIR

PHOTO_DIR = STATIC_DIR / "products" / "photos"
_LEGACY_CATEGORY_SVG = re.compile(r"^/static/products/([a-z0-9][a-z0-9-]*)\.svg$")


def _photo_url(slug: str) -> str:
    clean = (slug or "").strip().lower()
    if clean and (PHOTO_DIR / f"{clean}.jpg").is_file():
        return f"/static/products/photos/{clean}.jpg"
    return ""


def category_image_url(slug: str) -> str:
    """Default product image for a category slug (photo when available)."""
    clean = (slug or "").strip().lower()
    return _photo_url(clean) or f"/static/products/{clean}.svg"


def resolve_product_image_url(image_url: str, category_slug: str = "") -> str:
    """Return a displayable image URL for a product row."""
    url = (image_url or "").strip()
    if not url:
        return _photo_url(category_slug) or "/static/products/generic.svg"

    legacy = _LEGACY_CATEGORY_SVG.match(url)
    if legacy:
        return _photo_url(legacy.group(1)) or url
    return url
