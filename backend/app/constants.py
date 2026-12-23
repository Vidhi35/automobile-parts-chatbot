"""Shared constants: order statuses, transitions, inventory movement types."""
from typing import Dict, List

ORDER_STATUSES: List[str] = [
    "new",
    "confirmed",
    "processing",
    "packed",
    "dispatched",
    "delivered",
    "cancelled",
]

ORDER_STATUS_LABELS: Dict[str, str] = {
    "new": "New",
    "confirmed": "Confirmed",
    "processing": "Processing",
    "packed": "Packed",
    "dispatched": "Dispatched",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}

# Customer-facing explanation of each status (English, used by the chatbot and tracking page).
ORDER_STATUS_MESSAGES: Dict[str, str] = {
    "new": "Your order has been received and is awaiting admin confirmation.",
    "confirmed": "Your order is confirmed and stock has been reserved.",
    "processing": "Your order is being prepared for packing.",
    "packed": "Your order is packed and ready for dispatch.",
    "dispatched": "Your order has been dispatched and will reach you soon.",
    "delivered": "Your order has been delivered. Thank you!",
    "cancelled": "This order has been cancelled.",
}

# Allowed admin status transitions. "delivered" and "cancelled" are terminal.
ALLOWED_TRANSITIONS: Dict[str, List[str]] = {
    "new": ["confirmed", "cancelled"],
    "confirmed": ["processing", "cancelled"],
    "processing": ["packed", "cancelled"],
    "packed": ["dispatched", "cancelled"],
    "dispatched": ["delivered"],
    "delivered": [],
    "cancelled": [],
}

# Orders whose value counts as confirmed revenue.
REVENUE_STATUSES: List[str] = ["confirmed", "processing", "packed", "dispatched", "delivered"]

# Inventory movement types
MOVEMENT_TYPES: List[str] = ["in", "out", "adjustment", "order", "order_cancel"]
