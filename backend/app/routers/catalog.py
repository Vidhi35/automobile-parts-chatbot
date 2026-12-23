"""Public catalogue endpoints: meta, health, categories, products, filters."""
import math
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from .. import __version__
from ..chatbot.llm import llm_status
from ..config import settings
from ..database import get_db
from ..models import Category, Product
from ..rate_limit import rate_limit
from ..schemas import (
    CategoryOut,
    MetaOut,
    PaginatedProducts,
    ProductFilterMeta,
    ProductPublicOut,
)
from ..serializers import category_out, product_public
from ..services.products import get_filter_meta, list_public_products

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "version": __version__}


@router.get("/meta", response_model=MetaOut)
def meta() -> MetaOut:
    llm = llm_status()
    return MetaOut(
        app_name=settings.APP_NAME,
        business_name=settings.BUSINESS_NAME,
        tagline=settings.BUSINESS_TAGLINE,
        address=settings.BUSINESS_ADDRESS,
        phone=settings.BUSINESS_PHONE,
        llm_enabled=bool(llm["enabled"]),
        llm_provider=str(llm["provider"]),
        version=__version__,
    )


def _categories_with_counts(db: Session):
    return db.execute(
        select(Category, func.count(Product.id))
        .outerjoin(Product, and_(Product.category_id == Category.id, Product.is_active.is_(True)))
        .group_by(Category.id)
        .order_by(Category.name.asc())
    ).all()


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> List[CategoryOut]:
    return [category_out(category, int(count)) for category, count in _categories_with_counts(db)]


@router.get(
    "/products",
    response_model=PaginatedProducts,
    dependencies=[Depends(rate_limit("public", "RATE_LIMIT_PUBLIC_PER_MINUTE"))],
)
def list_products(
    q: Optional[str] = Query(default=None, max_length=120),
    category_id: Optional[int] = Query(default=None),
    brand: Optional[str] = Query(default=None, max_length=100),
    vehicle_company: Optional[str] = Query(default=None, max_length=80),
    vehicle_model: Optional[str] = Query(default=None, max_length=120),
    in_stock: Optional[bool] = Query(default=None),
    sort: Literal["relevance", "price_asc", "price_desc", "name", "newest"] = Query(default="relevance"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=60),
    db: Session = Depends(get_db),
) -> PaginatedProducts:
    items, total = list_public_products(
        db,
        q=q,
        category_id=category_id,
        brand=brand,
        vehicle_company=vehicle_company,
        vehicle_model=vehicle_model,
        in_stock=in_stock,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    pages = max(1, math.ceil(total / page_size)) if total else 1
    return PaginatedProducts(
        items=[product_public(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/products/filters", response_model=ProductFilterMeta)
def product_filters(db: Session = Depends(get_db)) -> ProductFilterMeta:
    data = get_filter_meta(db)
    return ProductFilterMeta(
        categories=[category_out(category, int(count)) for category, count in data["categories"]],
        brands=data["brands"],
        vehicles=data["vehicles"],
        min_price=data["min_price"],
        max_price=data["max_price"],
    )


@router.get("/products/{product_id}", response_model=ProductPublicOut)
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductPublicOut:
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id, Product.is_active.is_(True))
        .options(selectinload(Product.compatibilities))
    )
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product_public(product)
