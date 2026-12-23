"""Order lifecycle: creation, status transitions, stock reservation, tracking."""
from __future__ import annotations

import re
import secrets
import string
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..constants import ALLOWED_TRANSITIONS, ORDER_STATUS_LABELS, ORDER_STATUSES
from ..exceptions import ConflictError, InsufficientStockError, NotFoundError, ValidationError
from ..models import (
    Customer,
    InventoryMovement,
    Order,
    OrderItem,
    OrderStatusHistory,
    Product,
    utcnow,
)

_ORDER_NUMBER_RE = re.compile(r"^ORD-?(\d{8})-?([A-Z0-9]{4})$")


def normalize_order_number(raw: str) -> str:
    """'ord 20261223 ab12' / 'ORD20261223AB12' -> 'ORD-20261223-AB12'."""
    text = (raw or "").strip().upper().replace(" ", "-").replace("_", "-")
    text = re.sub(r"-+", "-", text)
    match = _ORDER_NUMBER_RE.match(text)
    if match:
        return f"ORD-{match.group(1)}-{match.group(2)}"
    return text


def generate_order_number(db: Session) -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(25):
        suffix = "".join(secrets.choice(alphabet) for _ in range(4))
        number = f"ORD-{date_part}-{suffix}"
        if not db.scalar(select(Order.id).where(Order.order_number == number)):
            return number
    raise RuntimeError("Could not generate a unique order number")


def get_or_create_customer(db: Session, name: str, mobile: str, address: str = "") -> Customer:
    """Find a customer by mobile or create one. Keeps the latest name/address."""
    customer = db.scalar(select(Customer).where(Customer.mobile == mobile))
    if customer is not None:
        if name:
            customer.name = name
        if address:
            customer.address = address
        customer.updated_at = utcnow()
        return customer
    customer = Customer(name=name, mobile=mobile, address=address or "")
    db.add(customer)
    db.flush()
    return customer


def create_order(
    db: Session,
    *,
    customer_name: str,
    mobile: str,
    delivery_type: str,
    delivery_address: str,
    product: Product,
    quantity: int,
    conversation_id: Optional[int] = None,
    notes: str = "",
) -> Order:
    """Create a 'new' order after re-checking live price and stock.

    Stock is NOT deducted here: it is reserved atomically when an admin confirms
    the order (`update_order_status`). Item price/name are snapshotted so later
    catalogue changes never alter this order.
    """
    customer_name = (customer_name or "").strip()
    mobile = (mobile or "").strip()
    delivery_address = (delivery_address or "").strip()

    if not customer_name:
        raise ValidationError("Customer name is required")
    if not re.fullmatch(r"[6-9]\d{9}", mobile):
        raise ValidationError("A valid 10-digit Indian mobile number is required")
    if delivery_type not in ("delivery", "pickup"):
        raise ValidationError("delivery_type must be 'delivery' or 'pickup'")
    if delivery_type == "delivery" and not delivery_address:
        raise ValidationError("Delivery address is required for home delivery")
    if not isinstance(quantity, int) or quantity < 1:
        raise ValidationError("Quantity must be at least 1")
    if quantity > 99:
        raise ValidationError("Maximum 99 pieces per order are allowed")

    # Always read the product fresh from the database.
    fresh = db.get(Product, product.id)
    if fresh is None or not fresh.is_active:
        raise NotFoundError("This product is no longer available")
    if quantity > fresh.stock:
        raise InsufficientStockError(
            f"Only {fresh.stock} piece(s) of '{fresh.name}' are in stock. Please reduce the quantity."
        )

    customer = get_or_create_customer(
        db, customer_name, mobile, delivery_address if delivery_type == "delivery" else ""
    )

    unit_price = Decimal(str(fresh.selling_price)).quantize(Decimal("0.01"))
    line_total = (unit_price * quantity).quantize(Decimal("0.01"))

    order = Order(
        order_number=generate_order_number(db),
        customer_id=customer.id,
        conversation_id=conversation_id,
        status="new",
        total_amount=line_total,
        delivery_type=delivery_type,
        delivery_address=delivery_address if delivery_type == "delivery" else "",
        notes=(notes or "")[:500],
    )
    db.add(order)
    db.flush()

    db.add(
        OrderItem(
            order_id=order.id,
            product_id=fresh.id,
            product_name=fresh.name,
            part_number=fresh.part_number,
            quantity=quantity,
            unit_price=unit_price,
            line_total=line_total,
        )
    )
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="new",
            note="Order placed via chatbot" if conversation_id else "Order placed",
            changed_by=None,
        )
    )
    db.commit()
    db.refresh(order)
    return order


def update_order_status(
    db: Session,
    order_id: int,
    new_status: str,
    note: str = "",
    user_id: Optional[int] = None,
) -> Order:
    """Change an order's status inside a single transaction.

    * new -> confirmed: atomically verifies and deducts stock for every item
      (prevents overselling). If any item lacks stock the whole change fails.
    * confirmed/processing/packed -> cancelled: restores the reserved stock.
    """
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise NotFoundError("Order not found")
    if new_status not in ORDER_STATUSES:
        raise ValidationError(f"Invalid order status '{new_status}'")

    current = order.status
    if new_status == current:
        raise ValidationError(f"Order is already '{ORDER_STATUS_LABELS[current]}'")
    allowed = ALLOWED_TRANSITIONS.get(current, [])
    if new_status not in allowed:
        raise ConflictError(
            f"Cannot change order from '{ORDER_STATUS_LABELS[current]}' to '{ORDER_STATUS_LABELS[new_status]}'."
        )

    try:
        if new_status == "confirmed":
            # Lock every product row first and validate all items before mutating anything.
            locked: List[Product] = []
            for item in order.items:
                product = db.scalar(select(Product).where(Product.id == item.product_id).with_for_update())
                if product is None:
                    raise ConflictError(f"Product '{item.product_name}' no longer exists")
                if product.stock < item.quantity:
                    raise InsufficientStockError(
                        f"Insufficient stock for '{item.product_name}': available {product.stock}, "
                        f"required {item.quantity}. Order was not confirmed."
                    )
                locked.append(product)
            for product, item in zip(locked, order.items):
                product.stock -= item.quantity
                product.updated_at = utcnow()
                db.add(
                    InventoryMovement(
                        product_id=product.id,
                        change=-item.quantity,
                        movement_type="order",
                        reason=f"Order {order.order_number} confirmed",
                        reference=order.order_number,
                        created_by=user_id,
                    )
                )

        elif new_status == "cancelled" and current in ("confirmed", "processing", "packed"):
            for item in order.items:
                product = db.scalar(select(Product).where(Product.id == item.product_id).with_for_update())
                if product is not None:
                    product.stock += item.quantity
                    product.updated_at = utcnow()
                    db.add(
                        InventoryMovement(
                            product_id=product.id,
                            change=item.quantity,
                            movement_type="order_cancel",
                            reason=f"Order {order.order_number} cancelled - stock restored",
                            reference=order.order_number,
                            created_by=user_id,
                        )
                    )

        order.status = new_status
        order.updated_at = utcnow()
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status=new_status,
                note=(note or "").strip()[:255] or f"Status changed to {ORDER_STATUS_LABELS[new_status]}",
                changed_by=user_id,
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    return order


def track_order(db: Session, order_number: str, mobile: str) -> Optional[Order]:
    """Return the order only when BOTH order number and customer mobile match."""
    number = normalize_order_number(order_number)
    digits = re.sub(r"\D", "", mobile or "")
    if len(digits) > 10:
        digits = digits[-10:]
    if not number or len(digits) != 10:
        return None
    order = db.scalar(select(Order).where(func.upper(Order.order_number) == number))
    if order is None or order.customer is None or order.customer.mobile != digits:
        return None
    return order
