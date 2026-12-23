"""ORM -> Pydantic serializers.

Keeping serialization in one place guarantees that admin-only fields
(purchase_price, min_stock_alert, is_active) never leak into public payloads.
"""
from decimal import Decimal
from typing import List, Optional

from .constants import ALLOWED_TRANSITIONS, ORDER_STATUS_LABELS, ORDER_STATUS_MESSAGES
from .models import Customer, Enquiry, Order, Product, VehicleCompatibility
from .product_images import resolve_product_image_url
from .schemas import (
    CategoryOut,
    CompatOut,
    CustomerAdminOut,
    EnquiryOut,
    OrderAdminOut,
    OrderItemOut,
    OrderPublicOut,
    OrderStatusHistoryOut,
    ProductAdminOut,
    ProductPublicOut,
)


def _money(value: Optional[Decimal]) -> float:
    return round(float(value or 0), 2)


def compatibility_summary(compatibilities: List[VehicleCompatibility], max_items: int = 4) -> str:
    labels: List[str] = []
    seen = set()
    for c in compatibilities:
        label = f"{c.vehicle_company} {c.vehicle_model}"
        if label not in seen:
            seen.add(label)
            labels.append(label)
    if not labels:
        return "Universal / not specified"
    if len(labels) > max_items:
        return ", ".join(labels[:max_items]) + f" +{len(labels) - max_items} more"
    return ", ".join(labels)


def compat_list(product: Product) -> List[CompatOut]:
    return [
        CompatOut(
            id=c.id,
            vehicle_company=c.vehicle_company,
            vehicle_model=c.vehicle_model,
            year_from=c.year_from,
            year_to=c.year_to,
            notes=c.notes,
        )
        for c in product.compatibilities
    ]


def product_public(p: Product) -> ProductPublicOut:
    return ProductPublicOut(
        id=p.id,
        name=p.name,
        part_number=p.part_number,
        brand=p.brand,
        category_id=p.category_id,
        category_name=p.category.name if p.category else "",
        selling_price=_money(p.selling_price),
        stock=p.stock,
        in_stock=p.stock > 0,
        description=p.description,
        image_url=resolve_product_image_url(p.image_url, p.category.slug if p.category else ""),
        compatibility=compat_list(p),
        compatibility_summary=compatibility_summary(p.compatibilities),
        updated_at=p.updated_at,
    )


def product_admin(p: Product) -> ProductAdminOut:
    return ProductAdminOut(
        id=p.id,
        name=p.name,
        part_number=p.part_number,
        brand=p.brand,
        category_id=p.category_id,
        category_name=p.category.name if p.category else "",
        purchase_price=_money(p.purchase_price),
        selling_price=_money(p.selling_price),
        stock=p.stock,
        min_stock_alert=p.min_stock_alert,
        low_stock=p.stock <= p.min_stock_alert,
        in_stock=p.stock > 0,
        description=p.description,
        image_url=resolve_product_image_url(p.image_url, p.category.slug if p.category else ""),
        is_active=p.is_active,
        compatibility=compat_list(p),
        compatibility_summary=compatibility_summary(p.compatibilities),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def category_out(category, product_count: int = 0) -> CategoryOut:
    return CategoryOut(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
        icon=category.icon,
        product_count=product_count,
    )


def order_public(o: Order) -> OrderPublicOut:
    customer = o.customer
    return OrderPublicOut(
        order_number=o.order_number,
        status=o.status,
        status_label=ORDER_STATUS_LABELS.get(o.status, o.status.title()),
        status_message=ORDER_STATUS_MESSAGES.get(o.status, ""),
        total_amount=_money(o.total_amount),
        delivery_type=o.delivery_type,
        delivery_address=o.delivery_address,
        customer_name=customer.name if customer else "",
        mobile=customer.mobile if customer else "",
        created_at=o.created_at,
        updated_at=o.updated_at,
        items=[
            OrderItemOut(
                id=i.id,
                product_id=i.product_id,
                product_name=i.product_name,
                part_number=i.part_number,
                quantity=i.quantity,
                unit_price=_money(i.unit_price),
                line_total=_money(i.line_total),
            )
            for i in o.items
        ],
        status_history=[
            OrderStatusHistoryOut(
                id=h.id,
                status=h.status,
                status_label=ORDER_STATUS_LABELS.get(h.status, h.status.title()),
                note=h.note,
                changed_by_name=h.changed_by_user.name if h.changed_by_user else None,
                created_at=h.created_at,
            )
            for h in o.status_history
        ],
    )


def order_admin(o: Order) -> OrderAdminOut:
    base = order_public(o).model_dump()
    return OrderAdminOut(
        **base,
        id=o.id,
        customer_id=o.customer_id,
        conversation_id=o.conversation_id,
        notes=o.notes,
        allowed_next_statuses=ALLOWED_TRANSITIONS.get(o.status, []),
    )


def customer_admin(c: Customer, total_orders: int, total_spent: float, last_order_at) -> CustomerAdminOut:
    return CustomerAdminOut(
        id=c.id,
        name=c.name,
        mobile=c.mobile,
        address=c.address,
        total_orders=total_orders,
        total_spent=round(float(total_spent or 0), 2),
        last_order_at=last_order_at,
        created_at=c.created_at,
    )


def enquiry_out(e: Enquiry) -> EnquiryOut:
    return EnquiryOut(
        id=e.id,
        conversation_id=e.conversation_id,
        session_id=e.session_id,
        query=e.query,
        intent=e.intent,
        matched_product_id=e.matched_product_id,
        matched_product_name=e.matched_product.name if e.matched_product else None,
        status=e.status,
        created_at=e.created_at,
        resolved_at=e.resolved_at,
    )
