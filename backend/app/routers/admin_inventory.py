"""Admin inventory endpoints: stock movements ledger, low-stock list, manual adjustments."""
import math
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_admin
from ..models import InventoryMovement, Product, User
from ..schemas import InventoryAdjust, InventoryMovementOut, PaginatedMovements, ProductAdminOut
from ..serializers import product_admin
from ..services.products import adjust_stock

router = APIRouter(prefix="/api/admin", tags=["admin-inventory"], dependencies=[Depends(get_current_admin)])


@router.get("/inventory/movements", response_model=PaginatedMovements)
def list_movements(
    product_id: Optional[int] = Query(default=None),
    movement_type: Optional[Literal["in", "out", "adjustment", "order", "order_cancel"]] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedMovements:
    conditions = []
    if product_id is not None:
        conditions.append(InventoryMovement.product_id == product_id)
    if movement_type:
        conditions.append(InventoryMovement.movement_type == movement_type)

    total = db.scalar(select(func.count(InventoryMovement.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(InventoryMovement)
        .where(*conditions)
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        InventoryMovementOut(
            id=m.id,
            product_id=m.product_id,
            product_name=m.product.name if m.product else "(deleted product)",
            part_number=m.product.part_number if m.product else "",
            change=m.change,
            movement_type=m.movement_type,
            reason=m.reason,
            reference=m.reference,
            created_by_name=m.created_by_user.name if m.created_by_user else None,
            created_at=m.created_at,
        )
        for m in rows
    ]
    return PaginatedMovements(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
    )


@router.get("/inventory/low-stock", response_model=List[ProductAdminOut])
def low_stock_products(
    include_out_of_stock: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[ProductAdminOut]:
    conditions = [Product.is_active.is_(True), Product.stock <= Product.min_stock_alert]
    if not include_out_of_stock:
        conditions.append(Product.stock > 0)
    products = list(
        db.scalars(
            select(Product)
            .where(*conditions)
            .options(selectinload(Product.compatibilities))
            .order_by(Product.stock.asc(), Product.name.asc())
            .limit(limit)
        ).unique().all()
    )
    return [product_admin(p) for p in products]


@router.post("/inventory/adjust", response_model=ProductAdminOut)
def adjust_inventory(
    payload: InventoryAdjust,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductAdminOut:
    product = db.scalar(
        select(Product).where(Product.id == payload.product_id).options(selectinload(Product.compatibilities))
    )
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    updated = adjust_stock(db, product, payload.change, payload.reason, user_id=admin.id)
    return product_admin(updated)
