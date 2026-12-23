"""Database seeding: default admin user + demo catalogue.

Run manually:
    python -m app.seed              # create missing admin + demo data (idempotent)
    python -m app.seed --reset      # drop all tables and recreate everything
    python -m app.seed --no-demo    # only the admin user
"""
from __future__ import annotations

import argparse
from typing import Any, Dict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine
from .models import Category, InventoryMovement, Product, User, VehicleCompatibility
from .product_images import category_image_url
from .security import hash_password
from .seed_data import CATEGORIES, PRODUCTS
from .utils import slugify


def seed_admin(db: Session) -> bool:
    """Create the default admin user if it does not exist. Returns True if created."""
    email = settings.ADMIN_EMAIL.strip().lower()
    existing = db.scalar(select(User).where(func.lower(User.email) == email))
    if existing:
        return False
    admin = User(
        name=settings.ADMIN_NAME,
        email=email,
        hashed_password=hash_password(settings.ADMIN_PASSWORD),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.flush()
    return True


def seed_demo_data(db: Session) -> Dict[str, int]:
    """Insert categories + products + compatibility rows when the catalogue is empty."""
    existing_products = db.scalar(select(func.count(Product.id))) or 0
    if existing_products > 0:
        return {"categories": 0, "products": 0, "compatibilities": 0}

    category_by_name = {}
    for cat in CATEGORIES:
        category = Category(
            name=cat["name"],
            slug=slugify(cat["name"]),
            description=cat.get("description", ""),
            icon=cat.get("icon", "wrench"),
        )
        db.add(category)
        category_by_name[cat["name"]] = category
    db.flush()

    product_count = 0
    compat_count = 0
    for item in PRODUCTS:
        category = category_by_name[item["category"]]
        product = Product(
            name=item["name"],
            part_number=item["part_number"],
            brand=item["brand"],
            category_id=category.id,
            purchase_price=item["purchase_price"],
            selling_price=item["selling_price"],
            stock=item["stock"],
            min_stock_alert=item.get("min_stock_alert", 5),
            description=item.get("description", ""),
            image_url=category_image_url(category.slug),
            is_active=True,
        )
        db.add(product)
        db.flush()
        if product.stock > 0:
            db.add(
                InventoryMovement(
                    product_id=product.id,
                    change=product.stock,
                    movement_type="in",
                    reason="Opening stock (demo data)",
                    reference="seed",
                    created_by=None,
                )
            )
        seen = set()
        for company, model, year_from, year_to, note in item["compat"]:
            key = (company.lower(), model.lower())
            if key in seen:
                continue
            seen.add(key)
            db.add(
                VehicleCompatibility(
                    product_id=product.id,
                    vehicle_company=company,
                    vehicle_model=model,
                    year_from=year_from,
                    year_to=year_to,
                    notes=note,
                )
            )
            compat_count += 1
        product_count += 1

    db.flush()
    return {"categories": len(CATEGORIES), "products": product_count, "compatibilities": compat_count}


def seed_database(db: Session, include_demo: bool = True) -> Dict[str, Any]:
    """Idempotently seed the admin user and (optionally) the demo catalogue."""
    result: Dict[str, Any] = {"admin_created": seed_admin(db)}
    if include_demo:
        result.update(seed_demo_data(db))
    else:
        result.update({"categories": 0, "products": 0, "compatibilities": 0})
    db.commit()
    return result


def init_db(reset: bool = False) -> None:
    """Create tables and seed. Called from app startup and from the CLI."""
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    if not settings.AUTO_SEED:
        return
    db = SessionLocal()
    try:
        seed_database(db, include_demo=settings.SEED_DEMO_DATA)
    finally:
        db.close()


def main() -> None:  # pragma: no cover - CLI entry point
    parser = argparse.ArgumentParser(description="Seed the AutoParts Hub database")
    parser.add_argument("--reset", action="store_true", help="Drop all tables before seeding")
    parser.add_argument("--no-demo", action="store_true", help="Skip the demo catalogue")
    args = parser.parse_args()

    if args.reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        result = seed_database(db, include_demo=not args.no_demo)
    finally:
        db.close()

    print("Seed complete:")
    for key, value in result.items():
        print(f"  {key}: {value}")
    if result.get("admin_created"):
        print(f"  admin login: {settings.ADMIN_EMAIL} / {settings.ADMIN_PASSWORD}")


if __name__ == "__main__":  # pragma: no cover
    main()
