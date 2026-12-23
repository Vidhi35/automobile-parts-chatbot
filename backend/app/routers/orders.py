"""Public order tracking endpoint (Order ID + registered mobile number)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..rate_limit import rate_limit
from ..schemas import OrderPublicOut, TrackRequest
from ..serializers import order_public
from ..services.orders import track_order

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post(
    "/track",
    response_model=OrderPublicOut,
    dependencies=[Depends(rate_limit("track", "RATE_LIMIT_TRACK_PER_MINUTE"))],
)
def track(payload: TrackRequest, db: Session = Depends(get_db)) -> OrderPublicOut:
    order = track_order(db, payload.order_number, payload.mobile)
    if order is None:
        # Same generic message for a wrong order ID or a wrong mobile number (no information leak).
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found. Please check your Order ID and registered mobile number.",
        )
    return order_public(order)
