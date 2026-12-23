# AutoParts Hub — API Reference

Base URL (local): `http://localhost:8000` · Interactive docs (Swagger UI): `/docs` · OpenAPI JSON: `/openapi.json`

- All request/response bodies are JSON (except bulk upload multipart and CSV downloads).
- Timestamps are UTC ISO-8601 strings. Money values are INR floats.
- Admin endpoints require `Authorization: Bearer <access_token>` (obtained from `POST /api/auth/login`).
- Error shape: `{"detail": "message"}` (validation errors from FastAPI use `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`).
- Common status codes: `400` business/validation rule · `401` not authenticated / invalid token · `403` inactive admin · `404` not found · `409` conflict · `413` upload too large · `422` schema validation · `429` rate limited (`Retry-After` header in seconds).

---

## 1. Public — health & meta

### `GET /api/health`
```json
{"status": "ok", "app": "AutoParts Hub", "version": "1.0.0"}
```

### `GET /api/meta`
```json
{
  "app_name": "AutoParts Hub",
  "business_name": "AutoParts Hub",
  "tagline": "Genuine spare parts for every ride",
  "address": "Shop 14, MG Road, Pune, Maharashtra 411001",
  "phone": "+91 98765 43210",
  "currency": "INR",
  "llm_enabled": false,
  "llm_provider": "none",
  "version": "1.0.0"
}
```
Every response carries an `X-Process-Time-Ms` header.

---

## 2. Public — catalogue

### `GET /api/categories`
Returns all categories with live product counts (active products only):
```json
[{"id": 4, "name": "Brake Shoe", "slug": "brake-shoe", "description": "...", "icon": "disc", "product_count": 7}]
```

### `GET /api/products`
Query parameters:

| Param | Type | Default | Notes |
|---|---|---|---|
| `q` | string | – | Free text over name, part number, brand (fuzzy, relevance-scored) |
| `category_id` | int | – | |
| `brand` | string | – | Case-insensitive exact brand |
| `vehicle_company` | string | – | Compatibility filter (must match the same compatibility row as `vehicle_model`) |
| `vehicle_model` | string | – | |
| `in_stock` | bool | – | `true` → stock > 0, `false` → stock = 0 |
| `sort` | enum | `relevance` | `relevance`, `price_asc`, `price_desc`, `name`, `newest` |
| `page` | int ≥ 1 | `1` | |
| `page_size` | int 1–60 | `12` | |

Response (`PaginatedProducts`):
```json
{
  "items": [
    {
      "id": 37, "name": "Hero Splendor Plus Clutch Plate Kit", "part_number": "AP-CLP-1037",
      "brand": "Hero", "category_id": 6, "category_name": "Clutch Plate",
      "selling_price": 590.0, "stock": 22, "in_stock": true,
      "description": "...", "image_url": "/static/products/clutch-plate.svg",
      "compatibility": [
        {"id": 120, "vehicle_company": "Hero", "vehicle_model": "Splendor Plus", "year_from": 2010, "year_to": 2026, "notes": ""}
      ],
      "compatibility_summary": "Hero Splendor Plus (2010-2026)",
      "updated_at": "2026-12-23T00:10:00"
    }
  ],
  "total": 115, "page": 1, "page_size": 12, "pages": 10
}
```
Only **active** products are returned. Admin-only fields (`purchase_price`, `min_stock_alert`, `is_active`, `low_stock`) are never present in public payloads (including chat cards).

### `GET /api/products/filters`
```json
{
  "categories": [ /* CategoryOut[] */ ],
  "brands": ["Bajaj", "Bosch", "..."],
  "vehicles": [{"company": "Hero", "models": ["Splendor Plus", "HF Deluxe", "..."]}],
  "min_price": 90.0,
  "max_price": 5690.0
}
```

### `GET /api/products/{product_id}`
Returns one public product (same shape as list items). `404` if missing or inactive.

---

## 3. Public — chatbot

### `GET /api/chat/config`
```json
{
  "business_name": "AutoParts Hub",
  "tagline": "Genuine spare parts for every ride",
  "welcome": "Namaste! 🙏 ...",
  "suggestions": ["Splendor brake shoe", "..."],
  "llm_enabled": false,
  "llm_provider": "none",
  "business_address": "Shop 14, MG Road, Pune, Maharashtra 411001",
  "business_phone": "+91 98765 43210"
}
```

### `POST /api/chat/message`
Rate limited per IP (`RATE_LIMIT_CHAT_PER_MINUTE`, default 40/min; `0` disables).

Request (`ChatRequest`):
```json
{
  "session_id": "optional-uuid-or-null",
  "message": "Splendor ka clutch plate kitne ka hai?",
  "action": "optional: 'select_product'",
  "product_id": 37
}
```
- `message`: 1–1000 chars, required unless `action="select_product"` (then `product_id` is required).
- `session_id`: ≤ 64 chars; omit on the first message and the server generates one (returned in the response).
- `action="select_product"` is what the **Select** button on product cards sends (works from any stage, including idle, so “Order via chat” from the storefront works).

Response (`ChatResponse`):
```json
{
  "session_id": "6f1c...",
  "reply": "Hero Splendor Plus ke liye Clutch Plate available hai:\n...",
  "intent": "search",
  "stage": "awaiting_selection",
  "products": [ /* ProductPublicOut[] — max 5 cards */ ],
  "order": null,
  "quick_replies": ["1", "2"],
  "llm_used": false
}
```

`stage` values: `idle`, `awaiting_selection`, `awaiting_quantity`, `awaiting_name`, `awaiting_mobile`, `awaiting_delivery_type`, `awaiting_address`, `awaiting_confirm`, `awaiting_track_order_id`, `awaiting_track_mobile`.

`intent` values include: `search`, `select_product`, `order_created`, `track_order`, `order_request`, `greeting`, `thanks`, `help`, `cancel`, `reset`, `fallback`.

`order` is an `OrderPublicOut` when an order was just created (`intent="order_created"`, `stage="idle"`) or when tracking succeeded.

### `GET /api/chat/history/{session_id}`
```json
{
  "session_id": "6f1c...",
  "messages": [
    {
      "id": 1, "sender": "customer", "text": "Splendor ka clutch plate...", "intent": "search",
      "products": [], "order": null, "quick_replies": [], "created_at": "..."
    },
    {
      "id": 2, "sender": "bot", "text": "Hero Splendor Plus ke liye...", "intent": "search",
      "products": [ /* product cards */ ], "order": null, "quick_replies": ["1"], "created_at": "..."
    }
  ]
}
```
`404` if the session does not exist.

### `POST /api/chat/reset`
Body `{"session_id": "..."}` (4–64 chars). Clears conversation state and returns a `ChatResponse` (`intent="reset"`, `stage="idle"`, welcome text).

---

## 4. Public — order tracking

### `POST /api/orders/track`
Rate limited per IP (`RATE_LIMIT_TRACK_PER_MINUTE`, default 20/min).

```json
{"order_number": "ORD-20261223-AB12", "mobile": "9876543210"}
```
- Order number is normalised (case, spaces, missing hyphens); mobile accepts `+91`, spaces, leading `0`.
- Both must match the same order → otherwise `404` with `"Order not found. Please check your Order ID and registered mobile number."` (same message for a wrong order ID or a wrong mobile, so nothing leaks).

Response (`OrderPublicOut`):
```json
{
  "order_number": "ORD-20261223-AB12",
  "status": "confirmed",
  "status_label": "Confirmed",
  "status_message": "Order confirm ho gaya hai aur stock reserve kar liya gaya hai.",
  "total_amount": 1180.0,
  "delivery_type": "delivery",
  "delivery_address": "Flat 5, Shanti Apartments, FC Road, Pune 411004",
  "customer_name": "Rahul Sharma",
  "mobile": "9876543210",
  "created_at": "...", "updated_at": "...",
  "items": [
    {"id": 1, "product_id": 37, "product_name": "Hero Splendor Plus Clutch Plate Kit", "part_number": "AP-CLP-1037",
     "quantity": 2, "unit_price": 590.0, "line_total": 1180.0}
  ],
  "status_history": [
    {"id": 1, "status": "new", "status_label": "New", "note": "Order placed via chatbot", "changed_by_name": null, "created_at": "..."},
    {"id": 2, "status": "confirmed", "status_label": "Confirmed", "note": "Stock reserved", "changed_by_name": "Store Admin", "created_at": "..."}
  ]
}
```
`status_history` is chronological. `delivery_type` is `"delivery"` or `"pickup"` (pickup orders have `delivery_address: ""`).

---

## 5. Auth

### `POST /api/auth/login`
Rate limited per IP (`RATE_LIMIT_LOGIN_PER_MINUTE`, default 10/min).
```json
{"email": "admin@autopartshub.local", "password": "Admin@123"}
```
Email is trimmed and matched case-insensitively. `200`:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "admin": {"id": 1, "name": "Store Admin", "email": "admin@autopartshub.local", "role": "admin", "is_active": true, "created_at": "..."}
}
```
Errors: `401` `"Invalid email or password"` (wrong email or password) · `403` inactive admin.

### `GET /api/auth/me` 🔒
Returns the current `AdminOut`. `401` for missing/invalid/expired token or inactive admin.

---

## 6. Admin — products & categories 🔒

All `/api/admin/*` routes require a valid Bearer token.

### `GET /api/admin/categories`
`CategoryOut[]` with product counts (includes inactive products).

### `POST /api/admin/categories`
```json
{"name": "Mirror Cap", "description": "Rear view mirror caps", "icon": "wrench"}
```
`201` → `CategoryOut`. `409` if the name/slug already exists.

### `GET /api/admin/products`
| Param | Values | Notes |
|---|---|---|
| `q` | string | name / part number / brand (contains, case-insensitive) |
| `category_id` | int | |
| `brand` | string | case-insensitive exact |
| `status` | `all` (default), `active`, `inactive`, `low_stock`, `out_of_stock` | `low_stock` = active products with `stock <= min_stock_alert`; `out_of_stock` = active with `stock = 0` |
| `page`, `page_size` | 1–100 (default 20) | |

Returns `PaginatedAdminProducts` — public fields **plus** `purchase_price`, `min_stock_alert`, `low_stock`, `is_active`, `created_at`.

### `POST /api/admin/products`
```json
{
  "name": "Hero Splendor Plus LED Headlight Bulb",
  "part_number": "AP-LED-9001",
  "brand": "Osram",
  "category_id": 11,
  "category_name": "Headlight",
  "purchase_price": 320,
  "selling_price": 499,
  "stock": 15,
  "min_stock_alert": 4,
  "description": "Bright LED bulb for Splendor Plus",
  "image_url": "",
  "is_active": true,
  "compatibility": [
    {"vehicle_company": "Hero", "vehicle_model": "Splendor Plus", "year_from": 2015, "year_to": 2026, "notes": ""}
  ]
}
```
- Provide `category_id` **or** `category_name` (created automatically if new). One of them is required.
- `selling_price` > 0, `purchase_price` ≥ 0, `stock` ≥ 0, `min_stock_alert` ≥ 0.
- Part number is unique case-insensitively → duplicate returns `409`.
- Opening stock > 0 writes an `in` inventory movement (reason "Initial stock", reference "product_create").
- `image_url` defaults to the category image when left empty.
- Duplicate compatibility rows in the same request are ignored.
- `201` → `ProductAdminOut`.

### `GET /api/admin/products/{product_id}` → `ProductAdminOut` (`404` if missing)

### `PUT /api/admin/products/{product_id}`
Partial update — send only the fields to change (`name`, `part_number`, `brand`, `category_id`/`category_name`, `purchase_price`, `selling_price`, `stock`, `min_stock_alert`, `description`, `image_url`, `is_active`, `compatibility`).
- Sending `compatibility` **replaces** the whole list (send `[]` to clear).
- Changing `stock` writes an adjustment ledger row.
- `200` → `ProductAdminOut`.

### `PATCH /api/admin/products/{product_id}/price`
```json
{"selling_price": 649, "purchase_price": 410}
```
`purchase_price` optional. Returns `ProductAdminOut`. Takes effect immediately in the storefront and chatbot; existing orders keep their snapshotted `unit_price`.

### `PATCH /api/admin/products/{product_id}/stock`
Set **absolute** stock:
```json
{"stock": 25, "reason": "Physical stock count"}
```
`reason` optional (default "Manual stock update"). Stock cannot go below 0. Writes an `adjustment` movement with the delta. Returns `ProductAdminOut`.

### `POST /api/admin/products/{product_id}/stock/adjust`
Relative change:
```json
{"change": -2, "reason": "Damaged in transit"}
```
`change` non-zero integer; result must stay ≥ 0 (`400` otherwise). Positive → `in` movement, negative → `out` movement. Returns `ProductAdminOut`.

### `POST /api/admin/products/{product_id}/activate` · `POST /api/admin/products/{product_id}/deactivate`
Returns `ProductAdminOut`. Inactive products disappear from the storefront, public catalogue and chatbot.

### `DELETE /api/admin/products/{product_id}?permanent=false`
- Default (`permanent=false`): soft delete = deactivate. `{"detail": "Product deactivated", "permanent": false, "product_id": 37}`
- `permanent=true`: hard delete; allowed only if the product has never appeared in an order (`409` otherwise). `{"detail": "Product permanently deleted", "permanent": true, "product_id": 37}`

### `POST /api/admin/products/bulk-upload`
`multipart/form-data` with field `file` (`.csv`, `.xlsx`, `.xlsm`; ≤ 5 MB; ≤ 5000 data rows).
Response:
```json
{"total_rows": 6, "created": 1, "updated": 1, "skipped": 4, "compatibilities_added": 1, "errors": ["Row 4: invalid selling_price 'not-a-price'", "..."]}
```
See README §11 for the column reference. Unsupported extension / empty file / too many rows → `400`; too large → `413`.

### `GET /api/admin/products/template`
CSV attachment (`products_upload_template.csv`) with header + sample rows.

### `GET /api/admin/products/export`
CSV attachment (`products_<UTC timestamp>.csv`), one row per product/compatibility combination; the same format is accepted by bulk upload (round-trip safe).

---

## 7. Admin — inventory 🔒

### `GET /api/admin/inventory/movements`
| Param | Values | Notes |
|---|---|---|
| `product_id` | int | Filter to one product |
| `movement_type` | `in`, `out`, `adjustment`, `order`, `order_cancel` | |
| `page`, `page_size` | default 20, max 100 | |

Response (`PaginatedMovements`):
```json
{
  "items": [
    {"id": 12, "product_id": 37, "product_name": "Hero Splendor Plus Clutch Plate Kit", "part_number": "AP-CLP-1037",
     "change": -2, "movement_type": "order", "reason": "Order ORD-20261223-AB12 confirmed", "reference": "ORD-20261223-AB12",
     "created_by_name": "Store Admin", "created_at": "..."}
  ],
  "total": 1, "page": 1, "page_size": 20, "pages": 1
}
```
`created_by_name` is `null` for system/seed movements.

### `GET /api/admin/inventory/low-stock?include_out_of_stock=true&limit=100`
Returns `ProductAdminOut[]` for active products with `stock <= min_stock_alert`, most critical first (stock 0 first). `limit` 1–500.

### `POST /api/admin/inventory/adjust`
```json
{"product_id": 37, "change": 10, "reason": "Restock from supplier"}
```
Same rules as `POST /api/admin/products/{id}/stock/adjust`. `404` unknown product, `400` if stock would go negative. Returns `ProductAdminOut`.

---

## 8. Admin — orders 🔒

### `GET /api/admin/orders`
| Param | Values |
|---|---|
| `status` | `new`, `confirmed`, `processing`, `packed`, `dispatched`, `delivered`, `cancelled` |
| `q` | order number, customer name or mobile (contains) |
| `page`, `page_size` | default 20, max 100 |

Response: `PaginatedOrders` with `OrderAdminOut` items = `OrderPublicOut` + `id`, `customer_id`, `conversation_id`, `notes`, `allowed_next_statuses`. Newest first.

### `GET /api/admin/orders/{order_id}` → `OrderAdminOut` (`404` if missing)

### `PATCH /api/admin/orders/{order_id}/status`
```json
{"status": "confirmed", "note": "Stock reserved, packing soon"}
```
- `status` must be one of the 7 statuses (`422` otherwise).
- Only transitions allowed by the workflow are accepted (`409` otherwise):

| From | Allowed next |
|---|---|
| `new` | `confirmed`, `cancelled` |
| `confirmed` | `processing`, `cancelled` |
| `processing` | `packed`, `cancelled` |
| `packed` | `dispatched`, `cancelled` |
| `dispatched` | `delivered`, `cancelled` |
| `delivered`, `cancelled` | — (terminal) |

- `new → confirmed`: atomically checks and deducts stock for every item; if any item has insufficient stock → `409` with `"Insufficient stock for <name>: ..."`, nothing changes. On success writes `order` movements (`reference = order_number`).
- `* → cancelled` from `confirmed`/`processing`/`packed`/`dispatched`: restores stock and writes `order_cancel` movements. From `new`: no stock change.
- Each transition appends an `order_status_history` row (with `changed_by` = current admin and the optional `note`, max 255 chars).
- Response: updated `OrderAdminOut` (with the new `allowed_next_statuses`).

---

## 9. Admin — customers 🔒

### `GET /api/admin/customers?q=&page=1&page_size=20`
`q` searches name or mobile. Response (`PaginatedCustomers`):
```json
{
  "items": [
    {"id": 1, "name": "Rahul Sharma", "mobile": "9876543210", "address": "12 MG Road, Pune 411001",
     "total_orders": 2, "total_spent": 2360.0, "last_order_at": "...", "created_at": "..."}
  ],
  "total": 1, "page": 1, "page_size": 20, "pages": 1
}
```
`total_spent` counts non-cancelled orders. Customers are created/reused by mobile number during chat checkout.

### `GET /api/admin/customers/{customer_id}`
`CustomerAdminOut` + `orders: OrderAdminOut[]` (newest first). `404` if missing.

---

## 10. Admin — enquiries 🔒

Every chatbot product search is logged as an enquiry. Queries with no matching product (or that need follow-up) are stored with `status = "open"`.

### `GET /api/admin/enquiries?status=all|open|resolved&q=&page=1&page_size=20`
```json
{
  "items": [
    {"id": 1, "conversation_id": 5, "session_id": "enq-1", "query": "Splendor ka turbocharger chahiye",
     "intent": "search", "matched_product_id": null, "matched_product_name": null,
     "status": "open", "created_at": "...", "resolved_at": null}
  ],
  "total": 1, "page": 1, "page_size": 20, "pages": 1
}
```

### `PATCH /api/admin/enquiries/{enquiry_id}`
```json
{"status": "resolved"}
```
`status`: `"open"` or `"resolved"` (`422` otherwise). Resolving sets `resolved_at`; reopening clears it. Returns `EnquiryOut`; `404` if missing.

---

## 11. Admin — dashboard & reports 🔒

### `GET /api/admin/dashboard/stats`
```json
{
  "total_products": 115,
  "total_inventory": 1931,
  "low_stock_products": 14,
  "total_customers": 0,
  "new_enquiries": 0,
  "pending_orders": 0,
  "completed_orders": 0,
  "total_sales": 0.0,
  "total_orders": 0,
  "cancelled_orders": 0,
  "inventory_value": 1002285.0
}
```
- `total_products`: all products (including inactive) · `total_inventory`: sum of stock · `low_stock_products`: active products with `stock <= min_stock_alert`.
- `pending_orders`: statuses `new`, `confirmed`, `processing`, `packed`, `dispatched` · `completed_orders`: `delivered` · `total_sales`: sum of `total_amount` of all non-cancelled orders · `inventory_value`: Σ `purchase_price × stock`.

### `GET /api/admin/dashboard/analytics?days=14`
`days` 1–90 (default 14). Response (`AnalyticsOut`):
```json
{
  "days": 14,
  "sales_by_day": [{"date": "2026-12-10", "revenue": 0.0, "orders": 0}, "..."],
  "top_products": [{"product_id": 37, "name": "Hero Splendor Plus Clutch Plate Kit", "part_number": "AP-CLP-1037", "quantity_sold": 2, "revenue": 1180.0}],
  "category_sales": [{"category": "Clutch Plate", "quantity_sold": 2, "revenue": 1180.0}],
  "status_breakdown": [{"status": "new", "label": "New", "count": 1}, "..."],
  "low_stock": [{"id": 94, "name": "...", "part_number": "AP-SLN-1095", "category_name": "Silencer", "stock": 0, "min_stock_alert": 5, "brand": "Bajaj"}],
  "recent_orders": [ /* OrderAdminOut[] — latest 10 */ ]
}
```
- `sales_by_day` always has exactly `days` points ending today (UTC), ordered oldest → newest; revenue/orders include non-cancelled orders grouped by order creation date within the period.
- `top_products` (top 5 by revenue) and `category_sales` (by revenue) are computed over **all non-cancelled orders** (not limited to the `days` window).
- `status_breakdown`: all-time order counts for every status (all 7 statuses always present, zero-filled).
- `low_stock`: 10 most critical active products with `stock <= min_stock_alert` (lowest stock first).
- `recent_orders`: latest 6 orders overall.

---

## 12. Root endpoints

- `GET /` → `{"app": "AutoParts Hub", "version": "1.0.0", "docs": "/docs", "health": "/api/health"}`
- `GET /static/products/<slug>.svg` → category illustrations (`generic.svg` fallback)
- `GET /docs`, `GET /redoc`, `GET /openapi.json` → API documentation
