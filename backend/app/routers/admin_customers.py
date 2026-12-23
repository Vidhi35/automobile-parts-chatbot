"""Admin customer management: list with aggregates + detail with order history."""
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_admin
from ..models import Customer, Order
from ..schemas import CustomerAdminOut, CustomerDetailOut, PaginatedCustomers
from ..serializers import customer_admin, order_admin

router = APIRouter(prefix="/api/admin", tags=["admin-customers"], dependencies=[Depends(get_current_admin)])


def _customer_aggregate_subquery():
    return (
        select(
            Order.customer_id.label("customer_id"),
            func.count(Order.id).label("total_orders"),
            func.coalesce(
                func.sum(case((Order.status != "cancelled", Order.total_amount), else_=0)), 0
            ).label("total_spent"),
            func.max(Order.created_at).label("last_order_at"),
        )
        .group_by(Order.customer_id)
        .subquery()
    )


@router.get("/customers", response_model=PaginatedCustomers)
def admin_list_customers(
    q: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedCustomers:
    agg = _customer_aggregate_subquery()
    conditions = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        conditions.append(or_(Customer.name.ilike(like), Customer.mobile.ilike(like)))

    total = db.scalar(select(func.count(Customer.id)).where(*conditions)) or 0
    rows = db.execute(
        select(
            Customer,
            func.coalesce(agg.c.total_orders, 0),
            func.coalesce(agg.c.total_spent, 0),
            agg.c.last_order_at,
        )
        .outerjoin(agg, agg.c.customer_id == Customer.id)
        .where(*conditions)
        .order_by(Customer.created_at.desc(), Customer.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [customer_admin(c, int(total_orders), float(total_spent), last_order_at) for c, total_orders, total_spent, last_order_at in rows]
    return PaginatedCustomers(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
    )


@router.get("/customers/{customer_id}", response_model=CustomerDetailOut)
def admin_get_customer(customer_id: int, db: Session = Depends(get_db)) -> CustomerDetailOut:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    orders = list(
        db.scalars(
            select(Order).where(Order.customer_id == customer_id).order_by(Order.created_at.desc(), Order.id.desc())
        ).unique().all()
    )
    total_orders = len(orders)
    total_spent = sum(float(o.total_amount) for o in orders if o.status != "cancelled")
    last_order_at = orders[0].created_at if orders else None

    return CustomerDetailOut(
        **customer_admin(customer, total_orders, total_spent, last_order_at).model_dump(),
        orders=[order_admin(o) for o in orders],
    )
