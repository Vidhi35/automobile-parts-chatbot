"""Dashboard metrics and sales analytics (computed with portable SQL + Python bucketing)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..constants import ORDER_STATUSES, ORDER_STATUS_LABELS, REVENUE_STATUSES
from ..models import Category, Customer, Enquiry, Order, OrderItem, Product
from ..schemas import (
    AnalyticsOut,
    CategorySale,
    DashboardStats,
    LowStockItem,
    SalesPoint,
    StatusCount,
    TopProduct,
)
from ..serializers import order_admin


def dashboard_stats(db: Session) -> DashboardStats:
    active = Product.is_active.is_(True)

    total_products = db.scalar(select(func.count(Product.id)).where(active)) or 0
    total_inventory = db.scalar(select(func.coalesce(func.sum(Product.stock), 0)).where(active)) or 0
    low_stock_products = (
        db.scalar(select(func.count(Product.id)).where(active, Product.stock <= Product.min_stock_alert)) or 0
    )
    total_customers = db.scalar(select(func.count(Customer.id))) or 0
    new_enquiries = db.scalar(select(func.count(Enquiry.id)).where(Enquiry.status == "open")) or 0

    status_rows = db.execute(select(Order.status, func.count(Order.id)).group_by(Order.status)).all()
    counts = {status: int(count) for status, count in status_rows}
    total_orders = sum(counts.values())
    pending_orders = sum(counts.get(s, 0) for s in ("new", "confirmed", "processing", "packed", "dispatched"))
    completed_orders = counts.get("delivered", 0)
    cancelled_orders = counts.get("cancelled", 0)

    total_sales = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(Order.status.in_(REVENUE_STATUSES))
    ) or 0
    inventory_value = db.scalar(
        select(func.coalesce(func.sum(Product.stock * Product.selling_price), 0)).where(active)
    ) or 0

    return DashboardStats(
        total_products=int(total_products),
        total_inventory=int(total_inventory),
        low_stock_products=int(low_stock_products),
        total_customers=int(total_customers),
        new_enquiries=int(new_enquiries),
        pending_orders=int(pending_orders),
        completed_orders=int(completed_orders),
        total_sales=round(float(total_sales), 2),
        total_orders=int(total_orders),
        cancelled_orders=int(cancelled_orders),
        inventory_value=round(float(inventory_value), 2),
    )


def analytics(db: Session, days: int = 14) -> AnalyticsOut:
    days = max(1, min(int(days or 14), 90))
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    # ---- sales per day (revenue-recognised orders) ----
    revenue_orders = list(
        db.scalars(
            select(Order).where(Order.created_at >= start_dt, Order.status.in_(REVENUE_STATUSES))
        ).unique().all()
    )
    daily = {
        (start_date + timedelta(days=i)).isoformat(): {"revenue": 0.0, "orders": 0} for i in range(days)
    }
    for order in revenue_orders:
        created = order.created_at
        key = (created.date() if created else today).isoformat()
        if key in daily:
            daily[key]["revenue"] += float(order.total_amount)
            daily[key]["orders"] += 1
    sales_by_day = [
        SalesPoint(date=day, revenue=round(values["revenue"], 2), orders=values["orders"])
        for day, values in daily.items()
    ]

    # ---- top products by revenue ----
    top_rows = db.execute(
        select(
            OrderItem.product_id,
            func.max(OrderItem.product_name),
            func.max(OrderItem.part_number),
            func.sum(OrderItem.quantity),
            func.sum(OrderItem.line_total),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status.in_(REVENUE_STATUSES))
        .group_by(OrderItem.product_id)
        .order_by(func.sum(OrderItem.line_total).desc())
        .limit(5)
    ).all()
    top_products = [
        TopProduct(
            product_id=row[0], name=row[1], part_number=row[2],
            quantity_sold=int(row[3] or 0), revenue=round(float(row[4] or 0), 2),
        )
        for row in top_rows
    ]

    # ---- sales by category ----
    category_rows = db.execute(
        select(
            func.coalesce(Category.name, "Uncategorised"),
            func.sum(OrderItem.quantity),
            func.sum(OrderItem.line_total),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .outerjoin(Category, Category.id == Product.category_id)
        .where(Order.status.in_(REVENUE_STATUSES))
        .group_by(Category.name)
        .order_by(func.sum(OrderItem.line_total).desc())
    ).all()
    category_sales = [
        CategorySale(category=row[0], quantity_sold=int(row[1] or 0), revenue=round(float(row[2] or 0), 2))
        for row in category_rows
    ]

    # ---- order status breakdown ----
    status_rows = db.execute(select(Order.status, func.count(Order.id)).group_by(Order.status)).all()
    counts = {status: int(count) for status, count in status_rows}
    status_breakdown = [
        StatusCount(status=s, label=ORDER_STATUS_LABELS[s], count=counts.get(s, 0)) for s in ORDER_STATUSES
    ]

    # ---- low stock list ----
    low_products = list(
        db.scalars(
            select(Product)
            .where(Product.is_active.is_(True), Product.stock <= Product.min_stock_alert)
            .order_by(Product.stock.asc(), Product.name.asc())
            .limit(10)
        ).unique().all()
    )
    low_stock = [
        LowStockItem(
            id=p.id, name=p.name, part_number=p.part_number,
            category_name=p.category.name if p.category else "", stock=p.stock,
            min_stock_alert=p.min_stock_alert, brand=p.brand,
        )
        for p in low_products
    ]

    # ---- recent orders ----
    recent = list(
        db.scalars(select(Order).order_by(Order.created_at.desc(), Order.id.desc()).limit(6)).unique().all()
    )
    recent_orders = [order_admin(o) for o in recent]

    return AnalyticsOut(
        days=days,
        sales_by_day=sales_by_day,
        top_products=top_products,
        category_sales=category_sales,
        status_breakdown=status_breakdown,
        low_stock=low_stock,
        recent_orders=recent_orders,
    )
