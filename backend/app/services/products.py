"""Product catalogue services: CRUD, price/stock updates, bulk CSV/XLSX upsert, export."""
from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz import fuzz
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from ..exceptions import ConflictError, NotFoundError, ValidationError
from ..models import (
    Category,
    InventoryMovement,
    OrderItem,
    Product,
    VehicleCompatibility,
    utcnow,
)
from ..product_images import category_image_url
from ..schemas import ProductCreate, ProductUpdate
from ..utils import compact, slugify
from .inventory import record_movement

SPREADSHEET_COLUMNS: List[str] = [
    "name", "part_number", "brand", "category", "purchase_price", "selling_price", "stock",
    "min_stock_alert", "description", "image_url", "is_active", "vehicle_company",
    "vehicle_model", "year_from", "year_to", "compatibility_notes",
]

HEADER_ALIASES: Dict[str, str] = {
    "product_name": "name", "product": "name", "part_name": "name", "title": "name",
    "part_no": "part_number", "partno": "part_number", "partnumber": "part_number", "part": "part_number", "sku": "part_number",
    "make": "brand", "manufacturer": "brand",
    "category_name": "category", "product_category": "category", "type": "category",
    "cost_price": "purchase_price", "cost": "purchase_price", "buy_price": "purchase_price",
    "price": "selling_price", "mrp": "selling_price", "sale_price": "selling_price", "selling": "selling_price",
    "qty": "stock", "quantity": "stock", "available_stock": "stock", "available": "stock", "inventory": "stock",
    "min_stock": "min_stock_alert", "low_stock_alert": "min_stock_alert", "alert": "min_stock_alert",
    "desc": "description", "details": "description",
    "image": "image_url", "image_link": "image_url", "photo": "image_url",
    "active": "is_active", "status": "is_active",
    "company": "vehicle_company", "vehicle_brand": "vehicle_company", "vehicle_make": "vehicle_company",
    "model": "vehicle_model", "vehicle": "vehicle_model",
    "year_from": "year_from", "from_year": "year_from", "year_to": "year_to", "to_year": "year_to",
    "compat_notes": "compatibility_notes", "notes": "compatibility_notes", "compatibility": "compatibility_notes",
}


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
def get_or_create_category(db: Session, name: str, icon: str = "wrench", description: str = "") -> Category:
    clean = re.sub(r"\s+", " ", (name or "").strip())
    if not clean:
        raise ValidationError("Category name is required")
    slug = slugify(clean)
    existing = db.scalar(
        select(Category).where((func.lower(Category.name) == clean.lower()) | (Category.slug == slug))
    )
    if existing:
        return existing
    category = Category(name=clean[:100], slug=slug[:120], description=description or "", icon=icon or "wrench")
    db.add(category)
    db.flush()
    return category


def resolve_category(db: Session, category_id: Optional[int], category_name: Optional[str]) -> Category:
    if category_id is not None:
        category = db.get(Category, category_id)
        if category is None:
            raise NotFoundError(f"Category {category_id} not found")
        return category
    if category_name and category_name.strip():
        return get_or_create_category(db, category_name)
    raise ValidationError("Either category_id or category_name is required")


def _default_image_url(category: Category) -> str:
    return category_image_url(category.slug)


# ---------------------------------------------------------------------------
# Compatibility helpers
# ---------------------------------------------------------------------------
def _dedupe_compat(items) -> List[Any]:
    seen = set()
    result = []
    for c in items:
        key = (c.vehicle_company.strip().lower(), c.vehicle_model.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        result.append(c)
    return result


def _add_compatibilities(db: Session, product: Product, items) -> int:
    added = 0
    for c in _dedupe_compat(items):
        db.add(
            VehicleCompatibility(
                product_id=product.id,
                vehicle_company=c.vehicle_company.strip()[:80],
                vehicle_model=c.vehicle_model.strip()[:120],
                year_from=c.year_from,
                year_to=c.year_to,
                notes=(c.notes or "").strip()[:255],
            )
        )
        added += 1
    return added


def _replace_compatibilities(db: Session, product: Product, items) -> int:
    db.query(VehicleCompatibility).filter(VehicleCompatibility.product_id == product.id).delete(
        synchronize_session=False
    )
    db.flush()
    db.expire(product, ["compatibilities"])
    return _add_compatibilities(db, product, items)


# ---------------------------------------------------------------------------
# Create / update / delete
# ---------------------------------------------------------------------------
def _ensure_part_number_unique(db: Session, part_number: str, exclude_id: Optional[int] = None) -> None:
    stmt = select(Product.id).where(func.lower(Product.part_number) == part_number.lower())
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if db.scalar(stmt):
        raise ConflictError(f"Part number '{part_number}' already exists. Use a unique part number.")


def create_product(db: Session, data: ProductCreate, user_id: Optional[int] = None) -> Product:
    category = resolve_category(db, data.category_id, data.category_name)
    part_number = data.part_number.strip()
    _ensure_part_number_unique(db, part_number)

    product = Product(
        name=data.name.strip(),
        part_number=part_number,
        brand=(data.brand or "").strip(),
        category_id=category.id,
        purchase_price=data.purchase_price,
        selling_price=data.selling_price,
        stock=data.stock,
        min_stock_alert=data.min_stock_alert,
        description=(data.description or "").strip(),
        image_url=(data.image_url or "").strip() or _default_image_url(category),
        is_active=data.is_active,
    )
    db.add(product)
    db.flush()
    _add_compatibilities(db, product, data.compatibility)
    if data.stock > 0:
        record_movement(
            db, product, data.stock, "in", reason="Initial stock", reference="product_create", user_id=user_id
        )
    db.commit()
    db.refresh(product)
    return product


def update_product(
    db: Session, product: Product, data: ProductUpdate, user_id: Optional[int] = None
) -> Product:
    fields = data.model_dump(exclude_unset=True, exclude={"compatibility", "category_id", "category_name"})

    new_part = fields.pop("part_number", None)
    if new_part is not None and new_part.strip() and new_part.strip().lower() != product.part_number.lower():
        _ensure_part_number_unique(db, new_part.strip(), exclude_id=product.id)
        product.part_number = new_part.strip()

    if data.category_id is not None or (data.category_name and data.category_name.strip()):
        category = resolve_category(db, data.category_id, data.category_name)
        product.category_id = category.id

    new_stock = fields.pop("stock", None)
    if new_stock is not None and int(new_stock) != product.stock:
        delta = int(new_stock) - product.stock
        product.stock = int(new_stock)
        record_movement(
            db, product, delta, "adjustment",
            reason="Stock updated via product edit", reference="product_update", user_id=user_id,
        )

    for key, value in fields.items():
        if value is not None:
            setattr(product, key, value)

    if data.compatibility is not None:
        _replace_compatibilities(db, product, data.compatibility)

    product.updated_at = utcnow()
    db.commit()
    db.refresh(product)
    return product


def set_price(
    db: Session,
    product: Product,
    selling_price: Decimal,
    purchase_price: Optional[Decimal] = None,
) -> Product:
    if selling_price is None or selling_price <= 0:
        raise ValidationError("selling_price must be greater than 0")
    product.selling_price = selling_price
    if purchase_price is not None:
        if purchase_price < 0:
            raise ValidationError("purchase_price cannot be negative")
        product.purchase_price = purchase_price
    product.updated_at = utcnow()
    db.commit()
    db.refresh(product)
    return product


def set_stock(db: Session, product: Product, new_stock: int, reason: str, user_id: Optional[int] = None) -> Product:
    if new_stock < 0:
        raise ValidationError("Stock cannot be negative")
    delta = int(new_stock) - product.stock
    if delta != 0:
        product.stock = int(new_stock)
        product.updated_at = utcnow()
        record_movement(
            db, product, delta, "adjustment", reason=reason or "Manual stock update",
            reference="stock_update", user_id=user_id,
        )
    db.commit()
    db.refresh(product)
    return product


def adjust_stock(db: Session, product: Product, change: int, reason: str, user_id: Optional[int] = None) -> Product:
    if change == 0:
        raise ValidationError("Stock change must not be zero")
    new_stock = product.stock + int(change)
    if new_stock < 0:
        raise ValidationError(
            f"Stock cannot go below zero for '{product.name}' (current stock: {product.stock})."
        )
    product.stock = new_stock
    product.updated_at = utcnow()
    record_movement(
        db, product, change, "in" if change > 0 else "out",
        reason=reason or "Manual adjustment", reference="stock_adjust", user_id=user_id,
    )
    db.commit()
    db.refresh(product)
    return product


def set_active(db: Session, product: Product, is_active: bool) -> Product:
    product.is_active = is_active
    product.updated_at = utcnow()
    db.commit()
    db.refresh(product)
    return product


def delete_product(db: Session, product: Product, permanent: bool = False) -> None:
    if permanent:
        ordered = db.scalar(select(OrderItem.id).where(OrderItem.product_id == product.id).limit(1))
        if ordered:
            raise ConflictError(
                "This product appears in existing orders and cannot be permanently deleted. "
                "Deactivate it instead."
            )
        db.delete(product)
        db.commit()
        return
    product.is_active = False
    product.updated_at = utcnow()
    db.commit()


# ---------------------------------------------------------------------------
# Bulk upload (CSV / XLSX)
# ---------------------------------------------------------------------------
def _canonical_header(header: Any) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", str(header or "").strip().lower()).strip("_")
    return HEADER_ALIASES.get(key, key)


def parse_spreadsheet(filename: str, content: bytes) -> List[Dict[str, Any]]:
    """Parse CSV or XLSX bytes into a list of dicts with canonical column names."""
    if not content:
        raise ValidationError("The uploaded file is empty")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    rows: List[Dict[str, Any]] = []

    if ext in ("xlsx", "xlsm"):
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise ValidationError(f"Could not read Excel file: {exc}")
        sheet = workbook.active
        iterator = sheet.iter_rows(values_only=True)
        header_row = next(iterator, None)
        if not header_row:
            return []
        headers = [_canonical_header(h) for h in header_row]
        for values in iterator:
            if values is None or all(v is None or str(v).strip() == "" for v in values):
                continue
            row = {
                headers[i]: values[i]
                for i in range(min(len(headers), len(values)))
                if headers[i]
            }
            rows.append(row)
        workbook.close()
        return rows

    if ext in ("csv", "txt", ""):
        text = content.decode("utf-8-sig", errors="replace")
        parsed = list(csv.reader(io.StringIO(text)))
        if not parsed:
            return []
        headers = [_canonical_header(h) for h in parsed[0]]
        for values in parsed[1:]:
            if not values or all(str(v).strip() == "" for v in values):
                continue
            rows.append(
                {headers[i]: (values[i] if i < len(values) else None) for i in range(len(headers)) if headers[i]}
            )
        return rows

    raise ValidationError("Unsupported file type. Please upload a .csv or .xlsx file.")


def _filled(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _parse_decimal(value: Any, field: str) -> Decimal:
    try:
        raw = str(value).strip().replace(",", "").replace("₹", "").replace("rs", "").replace("RS", "").strip()
        number = Decimal(raw)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field} must be a number (got '{value}')")
    if not number.is_finite():
        raise ValueError(f"{field} must be a finite number")
    return number.quantize(Decimal("0.01"))


def _parse_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a whole number")
    try:
        number = float(str(value).strip())
        if not number.is_integer():
            raise ValueError
        return int(number)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a whole number (got '{value}')")


def _parse_bool(value: Any) -> Optional[bool]:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "y", "active", "enabled"):
        return True
    if text in ("false", "0", "no", "n", "inactive", "disabled"):
        return False
    raise ValueError(f"is_active must be true/false (got '{value}')")


def bulk_upsert_products(db: Session, rows: List[Dict[str, Any]], user_id: Optional[int] = None) -> Dict[str, Any]:
    """Create new products or update existing ones (matched by part_number).

    One row = one product + at most one compatibility entry. Multiple rows with
    the same part_number add multiple compatibility entries to the same product.
    Each row runs in its own SAVEPOINT so a bad row never breaks the whole file.
    """
    result: Dict[str, Any] = {
        "total_rows": len(rows), "created": 0, "updated": 0, "skipped": 0,
        "compatibilities_added": 0, "errors": [],
    }

    for index, row in enumerate(rows, start=2):  # row 1 is the header
        part_number = str(row.get("part_number") or "").strip()
        if not part_number:
            if any(_filled(v) for v in row.values()):
                result["errors"].append(f"Row {index}: part_number is required")
                result["skipped"] += 1
            continue

        try:
            with db.begin_nested():
                existing = db.scalar(
                    select(Product).where(func.lower(Product.part_number) == part_number.lower())
                )
                created = existing is None

                name = str(row.get("name") or "").strip()
                brand = str(row.get("brand") or "").strip() if _filled(row.get("brand")) else None
                category_name = str(row.get("category") or "").strip() if _filled(row.get("category")) else None
                purchase_price = _parse_decimal(row.get("purchase_price"), "purchase_price") if _filled(row.get("purchase_price")) else None
                selling_price = _parse_decimal(row.get("selling_price"), "selling_price") if _filled(row.get("selling_price")) else None
                stock = _parse_int(row.get("stock"), "stock") if _filled(row.get("stock")) else None
                min_alert = _parse_int(row.get("min_stock_alert"), "min_stock_alert") if _filled(row.get("min_stock_alert")) else None
                description = str(row.get("description") or "").strip() if _filled(row.get("description")) else None
                image_url = str(row.get("image_url") or "").strip() if _filled(row.get("image_url")) else None
                is_active = _parse_bool(row.get("is_active"))

                if stock is not None and stock < 0:
                    raise ValueError("stock cannot be negative")
                if min_alert is not None and min_alert < 0:
                    raise ValueError("min_stock_alert cannot be negative")
                if purchase_price is not None and purchase_price < 0:
                    raise ValueError("purchase_price cannot be negative")
                if selling_price is not None and selling_price <= 0:
                    raise ValueError("selling_price must be greater than 0")

                if created:
                    if not name:
                        raise ValueError("name is required for a new product")
                    if not category_name:
                        raise ValueError("category is required for a new product")
                    if selling_price is None:
                        raise ValueError("selling_price is required for a new product")
                    category = get_or_create_category(db, category_name)
                    product = Product(
                        name=name,
                        part_number=part_number,
                        brand=brand or "",
                        category_id=category.id,
                        purchase_price=purchase_price or Decimal("0"),
                        selling_price=selling_price,
                        stock=stock or 0,
                        min_stock_alert=min_alert if min_alert is not None else 5,
                        description=description or "",
                        image_url=image_url or _default_image_url(category),
                        is_active=is_active if is_active is not None else True,
                    )
                    db.add(product)
                    db.flush()
                    if product.stock > 0:
                        record_movement(
                            db, product, product.stock, "in", reason="Initial stock (bulk upload)",
                            reference="bulk_upload", user_id=user_id,
                        )
                else:
                    product = existing
                    if name:
                        product.name = name
                    if brand is not None:
                        product.brand = brand
                    if category_name:
                        product.category_id = get_or_create_category(db, category_name).id
                    if purchase_price is not None:
                        product.purchase_price = purchase_price
                    if selling_price is not None:
                        product.selling_price = selling_price
                    if min_alert is not None:
                        product.min_stock_alert = min_alert
                    if description is not None:
                        product.description = description
                    if image_url is not None:
                        product.image_url = image_url
                    if is_active is not None:
                        product.is_active = is_active
                    if stock is not None and stock != product.stock:
                        delta = stock - product.stock
                        product.stock = stock
                        record_movement(
                            db, product, delta, "adjustment", reason="Stock updated (bulk upload)",
                            reference="bulk_upload", user_id=user_id,
                        )
                    product.updated_at = utcnow()

                # compatibility (one entry per row)
                vc = str(row.get("vehicle_company") or "").strip()
                vm = str(row.get("vehicle_model") or "").strip()
                if vc and vm:
                    if vc.lower() == "universal":
                        vc, vm = "Universal", vm
                    existing_keys = {
                        (c.vehicle_company.lower(), c.vehicle_model.lower()) for c in product.compatibilities
                    }
                    if (vc.lower(), vm.lower()) not in existing_keys:
                        year_from = _parse_int(row.get("year_from"), "year_from") if _filled(row.get("year_from")) else None
                        year_to = _parse_int(row.get("year_to"), "year_to") if _filled(row.get("year_to")) else None
                        if year_from and year_to and year_from > year_to:
                            raise ValueError("year_from cannot be greater than year_to")
                        db.add(
                            VehicleCompatibility(
                                product_id=product.id,
                                vehicle_company=vc[:80],
                                vehicle_model=vm[:120],
                                year_from=year_from,
                                year_to=year_to,
                                notes=str(row.get("compatibility_notes") or "").strip()[:255],
                            )
                        )
                        result["compatibilities_added"] += 1

                if created:
                    result["created"] += 1
                else:
                    result["updated"] += 1
        except Exception as exc:  # noqa: BLE001 - report per-row errors to the admin
            result["skipped"] += 1
            message = str(getattr(exc, "orig", None) or exc)
            result["errors"].append(f"Row {index}: {message[:300]}")

    db.commit()
    return result


# ---------------------------------------------------------------------------
# Export / template
# ---------------------------------------------------------------------------
def export_products_csv(db: Session) -> str:
    products = list(
        db.scalars(select(Product).order_by(Product.id.asc())).unique().all()
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(SPREADSHEET_COLUMNS)
    for p in products:
        base = [
            p.name, p.part_number, p.brand, p.category.name if p.category else "",
            f"{float(p.purchase_price):.2f}", f"{float(p.selling_price):.2f}", p.stock,
            p.min_stock_alert, p.description, p.image_url, "true" if p.is_active else "false",
        ]
        if p.compatibilities:
            for c in p.compatibilities:
                writer.writerow(base + [c.vehicle_company, c.vehicle_model, c.year_from or "", c.year_to or "", c.notes])
        else:
            writer.writerow(base + ["", "", "", "", ""])
    return out.getvalue()


def product_template_csv() -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(SPREADSHEET_COLUMNS)
    writer.writerow([
        "Hero Splendor Plus Brake Shoe (Rear)", "AP-BSH-9001", "Hero", "Brake Shoe", "115", "175", "40", "5",
        "Rear drum brake shoe set", "", "true", "Hero", "Splendor Plus", "2010", "2026", "Verified fitment",
    ])
    writer.writerow([
        "Hero Splendor Plus Brake Shoe (Rear)", "AP-BSH-9001", "Hero", "Brake Shoe", "115", "175", "40", "5",
        "Rear drum brake shoe set", "", "true", "Hero", "HF Deluxe", "2010", "2026", "Verified fitment",
    ])
    writer.writerow([
        "Motul 3000 4T 20W-40 Engine Oil (1L)", "AP-OIL-9002", "Motul", "Engine Oil", "390", "480", "25", "5",
        "Mineral engine oil, 1 litre", "", "true", "Hero", "Splendor Plus", "2010", "2026", "Verified fitment",
    ])
    return out.getvalue()


# ---------------------------------------------------------------------------
# Public catalogue queries
# ---------------------------------------------------------------------------
def _sort_products(items: List[Product], sort: str) -> List[Product]:
    if sort == "price_asc":
        return sorted(items, key=lambda p: (float(p.selling_price), p.name.lower()))
    if sort == "price_desc":
        return sorted(items, key=lambda p: (-float(p.selling_price), p.name.lower()))
    if sort == "newest":
        return sorted(items, key=lambda p: (p.updated_at or p.created_at, p.id), reverse=True)
    return sorted(items, key=lambda p: p.name.lower())


def list_public_products(
    db: Session,
    *,
    q: Optional[str] = None,
    category_id: Optional[int] = None,
    brand: Optional[str] = None,
    vehicle_company: Optional[str] = None,
    vehicle_model: Optional[str] = None,
    in_stock: Optional[bool] = None,
    sort: str = "relevance",
    page: int = 1,
    page_size: int = 12,
) -> Tuple[List[Product], int]:
    """Filtered, optionally fuzzy-ranked public catalogue listing. Returns (items, total)."""
    stmt = (
        select(Product)
        .where(Product.is_active.is_(True))
        .options(selectinload(Product.compatibilities))
    )
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if brand:
        stmt = stmt.where(func.lower(Product.brand) == brand.strip().lower())
    if vehicle_company and vehicle_model:
        # Both filters must match the SAME compatibility row.
        stmt = stmt.where(
            Product.compatibilities.any(
                and_(
                    func.lower(VehicleCompatibility.vehicle_company) == vehicle_company.strip().lower(),
                    func.lower(VehicleCompatibility.vehicle_model) == vehicle_model.strip().lower(),
                )
            )
        )
    elif vehicle_company:
        stmt = stmt.where(
            Product.compatibilities.any(
                func.lower(VehicleCompatibility.vehicle_company) == vehicle_company.strip().lower()
            )
        )
    elif vehicle_model:
        stmt = stmt.where(
            Product.compatibilities.any(
                func.lower(VehicleCompatibility.vehicle_model) == vehicle_model.strip().lower()
            )
        )
    if in_stock is True:
        stmt = stmt.where(Product.stock > 0)
    elif in_stock is False:
        stmt = stmt.where(Product.stock == 0)

    products = list(db.scalars(stmt).unique().all())

    query = (q or "").strip()
    if query:
        query_lower = query.lower()
        query_compact = compact(query)
        scored: List[Tuple[float, Product]] = []
        for p in products:
            compat_text = " ".join(f"{c.vehicle_company} {c.vehicle_model}" for c in p.compatibilities)
            hay = f"{p.name} {p.brand} {p.part_number} {p.category.name if p.category else ''} {compat_text}".lower()
            score = float(fuzz.token_set_ratio(query_lower, hay))
            if query_compact and query_compact in compact(p.part_number):
                score = 100.0
            if query_lower in p.name.lower():
                score = max(score, 95.0)
            if score >= 45.0:
                scored.append((score, p))
        if sort == "relevance":
            scored.sort(key=lambda sp: (-sp[0], 0 if sp[1].stock > 0 else 1, sp[1].name.lower()))
            ordered = [p for _, p in scored]
        else:
            ordered = _sort_products([p for _, p in scored], sort)
    else:
        ordered = _sort_products(products, sort if sort != "relevance" else "name")

    total = len(ordered)
    start = max(0, (page - 1) * page_size)
    return ordered[start:start + page_size], total


def get_filter_meta(db: Session) -> Dict[str, Any]:
    """Categories (with active product counts), brands, vehicle groups and price range."""
    category_rows = db.execute(
        select(Category, func.count(Product.id))
        .outerjoin(Product, and_(Product.category_id == Category.id, Product.is_active.is_(True)))
        .group_by(Category.id)
        .order_by(Category.name.asc())
    ).all()
    brands = [
        b for b in db.scalars(
            select(Product.brand).where(Product.is_active.is_(True)).distinct().order_by(Product.brand.asc())
        ).all() if b
    ]
    vehicle_rows = db.execute(
        select(VehicleCompatibility.vehicle_company, VehicleCompatibility.vehicle_model)
        .join(Product, Product.id == VehicleCompatibility.product_id)
        .where(Product.is_active.is_(True))
        .distinct()
        .order_by(VehicleCompatibility.vehicle_company.asc(), VehicleCompatibility.vehicle_model.asc())
    ).all()
    grouped: Dict[str, List[str]] = {}
    for company, model in vehicle_rows:
        grouped.setdefault(company, []).append(model)
    min_price, max_price = db.execute(
        select(func.coalesce(func.min(Product.selling_price), 0), func.coalesce(func.max(Product.selling_price), 0))
        .where(Product.is_active.is_(True))
    ).one()
    return {
        "categories": category_rows,
        "brands": brands,
        "vehicles": [{"company": c, "models": m} for c, m in grouped.items()],
        "min_price": float(min_price or 0),
        "max_price": float(max_price or 0),
    }
