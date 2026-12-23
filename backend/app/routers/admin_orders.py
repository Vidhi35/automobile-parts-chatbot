"""Admin order management: list, detail, status transitions (stock reservation)."""
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_admin
from ..models import Customer, Order, User
from ..schemas import OrderAdminOut, OrderStatusUpdate, PaginatedOrders
from ..serializers import order_admin
from ..services.orders import update_order_status

router = APIRouter(prefix="/api/admin", tags=["admin-orders"], dependencies=[Depends(get_current_admin)])


@router.get("/orders", response_model=PaginatedOrders)
def admin_list_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedOrders:
    conditions = []
    if status_filter and status_filter != "all":
        conditions.append(Order.status == status_filter)
    if q and q.strip():
        like = f"%{q.strip()}%"
        conditions.append(
            or_(
                Order.order_number.ilike(like),
                Order.customer.has(or_(Customer.mobile.ilike(like), Customer.name.ilike(like))),
            )
        )

    total = db.scalar(select(func.count(Order.id)).where(*conditions)) or 0
    orders = list(
        db.scalars(
            select(Order)
            .where(*conditions)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique().all()
    )
    return PaginatedOrders(
        items=[order_admin(o) for o in orders],
        total=int(total),
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
    )


@router.get("/orders/{order_id}", response_model=OrderAdminOut)
def admin_get_order(order_id: int, db: Session = Depends(get_db)) -> OrderAdminOut:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order_admin(order)


@router.patch("/orders/{order_id}/status", response_model=OrderAdminOut)
def admin_update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> OrderAdminOut:
    order = update_order_status(db, order_id, payload.status, payload.note, user_id=admin.id)
    return order_admin(order)
