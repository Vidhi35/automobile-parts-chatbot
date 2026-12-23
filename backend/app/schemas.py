"""Pydantic schemas for request validation and API responses."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

OrderStatus = Literal["new", "confirmed", "processing", "packed", "dispatched", "delivered", "cancelled"]


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class AdminLogin(BaseModel):
    # Plain string (not EmailStr) so internal domains such as ".local" work for the default admin.
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("email", mode="before")
    @classmethod
    def _strip_email(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin: AdminOut


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    icon: str = Field(default="wrench", max_length=40)


class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str = ""
    icon: str = "wrench"
    product_count: int = 0


# ---------------------------------------------------------------------------
# Vehicle compatibility
# ---------------------------------------------------------------------------
class CompatIn(BaseModel):
    vehicle_company: str = Field(min_length=1, max_length=80)
    vehicle_model: str = Field(min_length=1, max_length=120)
    year_from: Optional[int] = Field(default=None, ge=1950, le=2100)
    year_to: Optional[int] = Field(default=None, ge=1950, le=2100)
    notes: str = Field(default="", max_length=255)

    @field_validator("vehicle_company", "vehicle_model", "notes", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _check_years(self) -> "CompatIn":
        if self.year_from and self.year_to and self.year_from > self.year_to:
            raise ValueError("year_from cannot be greater than year_to")
        return self


class CompatOut(BaseModel):
    id: Optional[int] = None
    vehicle_company: str
    vehicle_model: str
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    notes: str = ""


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    part_number: str = Field(min_length=2, max_length=60)
    brand: str = Field(default="", max_length=100)
    category_id: Optional[int] = None
    category_name: Optional[str] = Field(default=None, max_length=100)
    purchase_price: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=2)
    selling_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock: int = Field(default=0, ge=0, le=1_000_000)
    min_stock_alert: int = Field(default=5, ge=0, le=100_000)
    description: str = Field(default="", max_length=4000)
    image_url: str = Field(default="", max_length=500)
    is_active: bool = True
    compatibility: List[CompatIn] = Field(default_factory=list)

    @field_validator("name", "part_number", "brand", "description", "image_url", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _need_category(self) -> "ProductCreate":
        if self.category_id is None and not (self.category_name and self.category_name.strip()):
            raise ValueError("Either category_id or category_name is required")
        return self


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    part_number: Optional[str] = Field(default=None, min_length=2, max_length=60)
    brand: Optional[str] = Field(default=None, max_length=100)
    category_id: Optional[int] = None
    category_name: Optional[str] = Field(default=None, max_length=100)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    selling_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    stock: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    min_stock_alert: Optional[int] = Field(default=None, ge=0, le=100_000)
    description: Optional[str] = Field(default=None, max_length=4000)
    image_url: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None
    compatibility: Optional[List[CompatIn]] = None

    @field_validator("name", "part_number", "brand", "description", "image_url", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v


class PriceUpdate(BaseModel):
    selling_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class StockUpdate(BaseModel):
    stock: int = Field(ge=0, le=1_000_000)
    reason: str = Field(default="Manual stock update", max_length=255)


class StockAdjust(BaseModel):
    change: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(default="Manual adjustment", max_length=255)

    @field_validator("change")
    @classmethod
    def _non_zero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("change must not be zero")
        return v


class InventoryAdjust(StockAdjust):
    product_id: int


class ProductPublicOut(BaseModel):
    id: int
    name: str
    part_number: str
    brand: str
    category_id: int
    category_name: str
    selling_price: float
    stock: int
    in_stock: bool
    description: str = ""
    image_url: str = ""
    compatibility: List[CompatOut] = Field(default_factory=list)
    compatibility_summary: str = ""
    updated_at: Optional[datetime] = None


class ProductAdminOut(ProductPublicOut):
    purchase_price: float
    min_stock_alert: int
    low_stock: bool
    is_active: bool
    created_at: Optional[datetime] = None


class PaginatedProducts(BaseModel):
    items: List[ProductPublicOut]
    total: int
    page: int
    page_size: int
    pages: int


class PaginatedAdminProducts(BaseModel):
    items: List[ProductAdminOut]
    total: int
    page: int
    page_size: int
    pages: int


class VehicleGroup(BaseModel):
    company: str
    models: List[str]


class ProductFilterMeta(BaseModel):
    categories: List[CategoryOut]
    brands: List[str]
    vehicles: List[VehicleGroup]
    min_price: float
    max_price: float


class BulkUploadResult(BaseModel):
    total_rows: int
    created: int
    updated: int
    skipped: int
    compatibilities_added: int
    errors: List[str]


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------
class InventoryMovementOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    part_number: str
    change: int
    movement_type: str
    reason: str
    reference: str
    created_by_name: Optional[str] = None
    created_at: datetime


class PaginatedMovements(BaseModel):
    items: List[InventoryMovementOut]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=64)
    message: str = Field(default="", max_length=1000)
    action: Optional[Literal["select_product"]] = None
    product_id: Optional[int] = None

    @model_validator(mode="after")
    def _validate(self) -> "ChatRequest":
        self.message = (self.message or "").strip()
        if self.action == "select_product":
            if self.product_id is None:
                raise ValueError("product_id is required for select_product")
        elif not self.message:
            raise ValueError("message must not be empty")
        return self


class ChatResetRequest(BaseModel):
    session_id: str = Field(min_length=4, max_length=64)


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    intent: str
    stage: str
    products: List[ProductPublicOut] = Field(default_factory=list)
    order: Optional["OrderPublicOut"] = None
    quick_replies: List[str] = Field(default_factory=list)
    llm_used: bool = False


class ChatHistoryMessage(BaseModel):
    id: int
    sender: str
    text: str
    intent: Optional[str] = None
    products: List[ProductPublicOut] = Field(default_factory=list)
    order: Optional["OrderPublicOut"] = None
    quick_replies: List[str] = Field(default_factory=list)
    image_url: str = ""
    created_at: datetime


class ChatHistoryOut(BaseModel):
    session_id: str
    messages: List[ChatHistoryMessage]


class ChatConfigOut(BaseModel):
    business_name: str
    tagline: str
    welcome: str
    suggestions: List[str]
    llm_enabled: bool
    llm_provider: str
    business_address: str
    business_phone: str


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class OrderItemOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    part_number: str
    quantity: int
    unit_price: float
    line_total: float


class OrderStatusHistoryOut(BaseModel):
    id: int
    status: str
    status_label: str
    note: str
    changed_by_name: Optional[str] = None
    created_at: datetime


class OrderPublicOut(BaseModel):
    order_number: str
    status: str
    status_label: str
    status_message: str
    total_amount: float
    delivery_type: str
    delivery_address: str
    customer_name: str
    mobile: str
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemOut] = Field(default_factory=list)
    status_history: List[OrderStatusHistoryOut] = Field(default_factory=list)


class OrderAdminOut(OrderPublicOut):
    id: int
    customer_id: int
    conversation_id: Optional[int] = None
    notes: str = ""
    allowed_next_statuses: List[str] = Field(default_factory=list)


class PaginatedOrders(BaseModel):
    items: List[OrderAdminOut]
    total: int
    page: int
    page_size: int
    pages: int


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    note: str = Field(default="", max_length=255)


class TrackRequest(BaseModel):
    order_number: str = Field(min_length=4, max_length=40)
    mobile: str = Field(min_length=6, max_length=20)


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
class CustomerAdminOut(BaseModel):
    id: int
    name: str
    mobile: str
    address: str = ""
    total_orders: int = 0
    total_spent: float = 0.0
    last_order_at: Optional[datetime] = None
    created_at: datetime


class CustomerDetailOut(CustomerAdminOut):
    orders: List[OrderAdminOut] = Field(default_factory=list)


class PaginatedCustomers(BaseModel):
    items: List[CustomerAdminOut]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------------------
# Enquiries
# ---------------------------------------------------------------------------
class EnquiryOut(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    session_id: str = ""
    query: str
    intent: str
    matched_product_id: Optional[int] = None
    matched_product_name: Optional[str] = None
    status: str
    created_at: datetime
    resolved_at: Optional[datetime] = None


class EnquiryUpdate(BaseModel):
    status: Literal["open", "resolved"]


class PaginatedEnquiries(BaseModel):
    items: List[EnquiryOut]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------------------
# Dashboard / reports
# ---------------------------------------------------------------------------
class DashboardStats(BaseModel):
    total_products: int
    total_inventory: int
    low_stock_products: int
    total_customers: int
    new_enquiries: int
    pending_orders: int
    completed_orders: int
    total_sales: float
    total_orders: int
    cancelled_orders: int
    inventory_value: float


class LowStockItem(BaseModel):
    id: int
    name: str
    part_number: str
    category_name: str
    stock: int
    min_stock_alert: int
    brand: str


class SalesPoint(BaseModel):
    date: str
    revenue: float
    orders: int


class TopProduct(BaseModel):
    product_id: int
    name: str
    part_number: str
    quantity_sold: int
    revenue: float


class CategorySale(BaseModel):
    category: str
    quantity_sold: int
    revenue: float


class StatusCount(BaseModel):
    status: str
    label: str
    count: int


class AnalyticsOut(BaseModel):
    days: int
    sales_by_day: List[SalesPoint]
    top_products: List[TopProduct]
    category_sales: List[CategorySale]
    status_breakdown: List[StatusCount]
    low_stock: List[LowStockItem]
    recent_orders: List[OrderAdminOut]


class MetaOut(BaseModel):
    app_name: str
    business_name: str
    tagline: str
    address: str
    phone: str
    currency: str = "INR"
    llm_enabled: bool
    llm_provider: str
    version: str


# Resolve forward references
ChatResponse.model_rebuild()
ChatHistoryMessage.model_rebuild()
