"""Admin catalogue endpoints: categories, products CRUD, price/stock, bulk upload, export."""
import math
from datetime import datetime, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_admin
from ..exceptions import ConflictError
from ..models import Category, Product, User
from ..schemas import (
    BulkUploadResult,
    CategoryCreate,
    CategoryOut,
    PaginatedAdminProducts,
    PriceUpdate,
    ProductAdminOut,
    ProductCreate,
    ProductUpdate,
    StockAdjust,
    StockUpdate,
)
from ..serializers import category_out, product_admin
from ..uploads import MAX_PRODUCT_IMAGE_BYTES, save_product_image
from ..services.products import (
    adjust_stock,
    bulk_upsert_products,
    create_product,
    delete_product,
    export_products_csv,
    get_or_create_category,
    parse_spreadsheet,
    product_template_csv,
    resolve_category,
    set_active,
    set_price,
    set_stock,
    update_product,
)
from ..utils import slugify

router = APIRouter(prefix="/api/admin", tags=["admin-catalog"], dependencies=[Depends(get_current_admin)])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.scalar(
        select(Product).where(Product.id == product_id).options(selectinload(Product.compatibilities))
    )
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
@router.get("/categories", response_model=List[CategoryOut])
def admin_categories(db: Session = Depends(get_db)) -> List[CategoryOut]:
    rows = db.execute(
        select(Category, func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.name.asc())
    ).all()
    return [category_out(category, int(count)) for category, count in rows]


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def admin_create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> CategoryOut:
    name = payload.name.strip()
    slug = slugify(name)
    existing = db.scalar(
        select(Category).where((func.lower(Category.name) == name.lower()) | (Category.slug == slug))
    )
    if existing:
        raise ConflictError(f"Category '{existing.name}' already exists")
    category = get_or_create_category(db, name, payload.icon, payload.description)
    db.commit()
    db.refresh(category)
    return category_out(category, 0)


# ---------------------------------------------------------------------------
# Products: list / export / template / bulk upload (declared before /{product_id})
# ---------------------------------------------------------------------------
@router.get("/products", response_model=PaginatedAdminProducts)
def admin_list_products(
    q: Optional[str] = Query(default=None, max_length=120),
    category_id: Optional[int] = Query(default=None),
    brand: Optional[str] = Query(default=None, max_length=100),
    status_filter: Literal["all", "active", "inactive", "low_stock", "out_of_stock"] = Query(default="all", alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedAdminProducts:
    conditions = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        conditions.append(
            or_(Product.name.ilike(like), Product.part_number.ilike(like), Product.brand.ilike(like))
        )
    if category_id is not None:
        conditions.append(Product.category_id == category_id)
    if brand and brand.strip():
        conditions.append(func.lower(Product.brand) == brand.strip().lower())
    if status_filter == "active":
        conditions.append(Product.is_active.is_(True))
    elif status_filter == "inactive":
        conditions.append(Product.is_active.is_(False))
    elif status_filter == "low_stock":
        conditions.extend([Product.is_active.is_(True), Product.stock <= Product.min_stock_alert])
    elif status_filter == "out_of_stock":
        conditions.extend([Product.is_active.is_(True), Product.stock == 0])

    total = db.scalar(select(func.count(Product.id)).where(*conditions)) or 0
    products = list(
        db.scalars(
            select(Product)
            .where(*conditions)
            .options(selectinload(Product.compatibilities))
            .order_by(Product.updated_at.desc(), Product.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique().all()
    )
    return PaginatedAdminProducts(
        items=[product_admin(p) for p in products],
        total=int(total),
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
    )


@router.get("/products/export")
def admin_export_products(db: Session = Depends(get_db)) -> Response:
    csv_text = export_products_csv(db)
    filename = f"products_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/products/template")
def admin_product_template() -> Response:
    return Response(
        content=product_template_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="products_upload_template.csv"'},
    )


@router.post("/products/bulk-upload", response_model=BulkUploadResult)
async def admin_bulk_upload(
    file: UploadFile = File(...),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> BulkUploadResult:
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith((".csv", ".xlsx", ".xlsm")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Please upload a .csv or .xlsx file.",
        )
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File is too large (max 5 MB).")
    rows = parse_spreadsheet(filename, content)
    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No data rows found in the file.")
    if len(rows) > 5000:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Too many rows (max 5000 per upload).")
    result = bulk_upsert_products(db, rows, user_id=admin.id)
    return BulkUploadResult(**result)


@router.post("/products/upload-image")
async def admin_upload_product_image(file: UploadFile = File(...)) -> dict:
    """Upload an admin product image and return its public URL.

    Accepts JPG, PNG, WebP or GIF files up to 5 MB. The stored filename is
    generated server-side; the client never controls the path.
    """
    content = await file.read(MAX_PRODUCT_IMAGE_BYTES + 1)
    if len(content) > MAX_PRODUCT_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image is too large. Maximum allowed size is 5 MB.",
        )
    try:
        image_url = save_product_image(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"image_url": image_url}


# ---------------------------------------------------------------------------
# Products: single-resource operations
# ---------------------------------------------------------------------------
@router.post("/products", response_model=ProductAdminOut, status_code=status.HTTP_201_CREATED)
def admin_create_product(
    payload: ProductCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = create_product(db, payload, user_id=admin.id)
    return product_admin(_get_product_or_404(db, product.id))


@router.get("/products/{product_id}", response_model=ProductAdminOut)
def admin_get_product(product_id: int, db: Session = Depends(get_db)) -> ProductAdminOut:
    return product_admin(_get_product_or_404(db, product_id))


@router.put("/products/{product_id}", response_model=ProductAdminOut)
def admin_update_product(
    product_id: int,
    payload: ProductUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    updated = update_product(db, product, payload, user_id=admin.id)
    return product_admin(_get_product_or_404(db, updated.id))


@router.patch("/products/{product_id}/price", response_model=ProductAdminOut)
def admin_update_price(
    product_id: int,
    payload: PriceUpdate,
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    updated = set_price(db, product, payload.selling_price, payload.purchase_price)
    return product_admin(_get_product_or_404(db, updated.id))


@router.patch("/products/{product_id}/stock", response_model=ProductAdminOut)
def admin_update_stock(
    product_id: int,
    payload: StockUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    updated = set_stock(db, product, payload.stock, payload.reason, user_id=admin.id)
    return product_admin(_get_product_or_404(db, updated.id))


@router.post("/products/{product_id}/stock/adjust", response_model=ProductAdminOut)
def admin_adjust_stock(
    product_id: int,
    payload: StockAdjust,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    updated = adjust_stock(db, product, payload.change, payload.reason, user_id=admin.id)
    return product_admin(_get_product_or_404(db, updated.id))


@router.post("/products/{product_id}/activate", response_model=ProductAdminOut)
def admin_activate_product(product_id: int, db: Session = Depends(get_db)) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    return product_admin(set_active(db, product, True))


@router.post("/products/{product_id}/deactivate", response_model=ProductAdminOut)
def admin_deactivate_product(product_id: int, db: Session = Depends(get_db)) -> ProductAdminOut:
    product = _get_product_or_404(db, product_id)
    return product_admin(set_active(db, product, False))


@router.delete("/products/{product_id}")
def admin_delete_product(
    product_id: int,
    permanent: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict:
    product = _get_product_or_404(db, product_id)
    delete_product(db, product, permanent=permanent)
    return {
        "detail": "Product permanently deleted" if permanent else "Product deactivated",
        "permanent": permanent,
        "product_id": product_id,
    }


# Keep the import used (resolve_category is part of the public service API for completeness)
_ = resolve_category
