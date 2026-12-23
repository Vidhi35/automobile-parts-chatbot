"""Inventory ledger helpers. Every stock change goes through this module."""
from typing import Optional

from sqlalchemy.orm import Session

from ..exceptions import ValidationError
from ..models import InventoryMovement, Product


def record_movement(
    db: Session,
    product: Product,
    change: int,
    movement_type: str,
    reason: str = "",
    reference: str = "",
    user_id: Optional[int] = None,
) -> InventoryMovement:
    """Add an InventoryMovement row (does not commit)."""
    movement = InventoryMovement(
        product_id=product.id,
        change=int(change),
        movement_type=movement_type,
        reason=(reason or "")[:255],
        reference=str(reference or "")[:80],
        created_by=user_id,
    )
    db.add(movement)
    return movement


def apply_stock_change(
    db: Session,
    product: Product,
    change: int,
    movement_type: str,
    reason: str = "",
    reference: str = "",
    user_id: Optional[int] = None,
) -> InventoryMovement:
    """Apply a signed stock change and record it. Raises if stock would go negative."""
    new_stock = product.stock + int(change)
    if new_stock < 0:
        raise ValidationError(
            f"Stock cannot go below zero for '{product.name}' (current stock: {product.stock})."
        )
    product.stock = new_stock
    return record_movement(db, product, change, movement_type, reason, reference, user_id)
