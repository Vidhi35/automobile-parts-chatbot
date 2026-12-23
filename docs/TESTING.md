# AutoParts Hub — Testing Guide

Two ways to test:

1. **Automated tests** — 143 pytest tests covering the API, chatbot and units.
2. **Manual testing** — checklist below, done in the browser against the running app.

## 0. Start the app

```powershell
# Terminal 1 (backend)
cd C:\Users\DELL\Desktop\chatbot\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Terminal 2 (frontend)
cd C:\Users\DELL\Desktop\chatbot\frontend
npm run dev
```

| URL | What |
|---|---|
| http://localhost:5173 | Customer website + chat widget |
| http://localhost:5173/track | Order tracking page |
| http://localhost:5173/admin | Admin panel (login: `admin@autopartshub.local` / `Admin@123`) |
| http://localhost:8000/docs | Swagger API docs |

**Reset demo data before a clean run** (stop backend first, then restart it after):

```powershell
cd C:\Users\DELL\Desktop\chatbot\backend
.\.venv\Scripts\python.exe -m app.seed --reset
```

Expected: `admin_created: True · categories: 23 · products: 115 · compatibilities: 341`.

Fresh dashboard numbers: **115 products · 1931 units in stock · 14 low stock · inventory value ₹10,02,285 · 0 orders**.

---

## 1. Automated tests

```powershell
cd C:\Users\DELL\Desktop\chatbot\backend
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: **143 passed**. Run only the 12 spec scenarios:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_chatbot.py -q
```

> Tests use an in-memory database and never touch `automobile_parts.db` or the network (LLM calls are mocked/disabled).

---

## 2. Demo data cheat-sheet

| Part number | Product | Price | Stock |
|---|---|---|---|
| `AP-CLP-1037` | Hero Splendor Plus Clutch Plate Kit | ₹590 | 22 |
| `AP-BSH-1023` | Hero Splendor Plus Brake Shoe (Rear) | ₹175 | 42 |
| `AP-BSH-1024` | Honda Activa 6G Brake Shoe (Rear) | ₹195 | 36 |
| `AP-AFL-1018` | Bajaj Pulsar 150 Air Filter | ₹225 | 19 |
| `AP-OIL-1001` | Hero 4T Plus 20W-40 Engine Oil (1L) | ₹395 | 48 |
| `AP-SLN-1095` | Bajaj Pulsar 150 Exhaust Muffler | ₹2,990 | **0 (out of stock)** |

Low-stock examples (stock ≤ 5): `AP-BAT-1061` (3), `AP-HLD-1072` (4), `AP-SLN-1094` (4), `AP-TYR-1067` (5), `AP-PST-1110` (4).

---

## 3. Manual test cases — customer side + chatbot

Open http://localhost:5173 and click the chat bubble (bottom-right). Each scenario is independent — use **Start new chat** (or type `reset`) between them.

### T1 — Search by product name
- Send: `Splendor ka clutch plate kitne ka hai?`
- Expect: bot shows **Hero Splendor Plus Clutch Plate Kit**, price **₹590**, stock **22**, part number `AP-CLP-1037`; product card with **Select** button.
- Select it → bot asks quantity. Type `cancel` to stop.

### T2 — Search by part number
- Send: `AP-BSH-1024 available hai?`
- Expect: only **Honda Activa 6G Brake Shoe (Rear)**, ₹195, stock 36.

### T3 — Search by vehicle model (vehicle-only)
- Send: `Honda Activa 6G ke parts dikhao`
- Expect: a list of Activa 6G compatible products with prices and stock (no invented items).

### T4 — Incomplete / misspelled product name
- Send: `Activa ka break shoe chahiye` (typo "break")
- Expect: Activa 6G Brake Shoe found.
- Also try: `Splendor clutch pla` (truncated) → Splendor clutch plate suggested.

### T5 — Unavailable / out-of-stock product
- Send: `Pulsar 150 ka silencer chahiye` (or `AP-SLN-1095`)
- Expect: bot says **out of stock (0)** and does **not** allow ordering it. The **Select** button is disabled / selection is refused.
- Send: `Splendor ka turbocharger chahiye` → bot says no match and logs an enquiry. Check **Admin → Enquiries**: a new **Open** enquiry appears with this query.

### T6 — Admin updates price
- Login to admin → **Products** → search `AP-CLP-1037` → **Price** button → set selling price to `610` → save.
- Expect: success toast; table shows ₹610.

### T7 — Customer immediately sees updated price
- In chat (new chat or same): `Splendor ka clutch plate kitne ka hai?`
- Expect: **₹610** (the new price) in both reply text and product card. No restart needed.

### T8 — Admin updates stock → chatbot + ledger
- Admin → **Products** → `AP-CLP-1037` → **Stock** → Stock in `+5` with reason `Supplier restock` → save.
- Expect: stock becomes **27**. Go to **Inventory** → movement ledger shows `+5`, type *Stock in*, reason *Supplier restock*, by *Store Admin*.
- In chat, ask the same query → stock now shows **27**.

### T9 — Order more than available stock
- Find a low-stock product, e.g. chat: `AP-BAT-1061 kitne stock mein hai?` (stock 3) → Select → enter `10`.
- Expect: bot rejects with the exact available count (e.g. *"only 3 pieces ... are in stock"*) and re-asks quantity. No order is created.

### T10 — Successful order via chat
- New chat → `Splendor ka brake shoe chahiye` → **Select** (or type `1`) → quantity `2` → name `Rahul Sharma` → mobile `9876543210` → `pickup` (or `delivery` then an address ≥ 10 chars) → confirm `haan`.
- Expect: order card with order number like `ORD-YYYYMMDD-XXXX`, total **₹350** (2 × ₹175), status **New**.
- Admin → **Orders**: order appears with status **New**; open it → items, customer, delivery, history.
- **Important:** stock is **not** deducted yet. Check `AP-BSH-1023` stock = **42** still.
- Customer → **Customers**: Rahul Sharma appears with 1 order, ₹350 spent.

### T11 — Admin status update with stock deduction
- Admin → **Orders** → open the order from T10 → click **Mark Confirmed** → optional note → **Confirm**.
- Expect: status **Confirmed**, history gets a new entry. Stock of `AP-BSH-1023` drops **42 → 40**; Inventory ledger gets two `-2` rows (type *Order*, reference = order number).
- Allowed next statuses now: **Processing / Cancelled**.
- Try invalid transition via API (optional): `PATCH /api/admin/orders/{id}/status {"status":"delivered"}` → **409**.
- Move it forward: Processing → Packed → Dispatched → Delivered. Each step appears in history and on the tracking page.
- Cancel test (use another order): cancel a `Confirmed` order → status **Cancelled** and stock is restored (+2, ledger type *Order cancel*).
- Cancel a `New` order → stock unchanged.

### T12 — Order tracking (page + chat)
- Open http://localhost:5173/track → enter the order number and mobile `9876543210` → **Track**.
- Expect: status timeline, items, customer/delivery info, status history.
- Wrong mobile → error "Order not found…".
- In chat: `Mera order kahan hai?` → bot asks Order ID → send the order number → asks mobile → send `9876543210` → same status shown.
- From admin order modal, **Copy tracking link** opens the same page with details pre-filled.

### Extra chatbot checks
- **Quantity hint:** `Splendor ke 2 brake shoe chahiye` → bot skips the quantity question and goes straight to name.
- **Validation:** at name enter `R` → bot re-asks; at mobile enter `12345` → re-asks; address `abc` → re-asks (needs ≥ 10 chars).
- **Cancel anywhere:** type `cancel` / `nahi` → flow resets with a fresh greeting.
- **Delivery flow:** choose `delivery` → give address → confirm; order shows **Home delivery** with address.
- **Greeting / help / thanks:** `namaste`, `help`, `thanks` → appropriate replies.
- **Same mobile = same customer:** place a second order with the same mobile number → Customers shows 1 customer with 2 orders and total spent = sum.
- **Gemini fallback:** send a messy message like `bhai splender ka cluch plate kitna ka h` → bot still finds Splendor Plus Clutch Plate. Check the Network tab (`POST /api/chat/message`) → `llm_used` may be `true` for very messy input; ordinary messages use rules (`llm_used: false`). Prices always come from DB.

---

## 4. Manual test cases — admin panel

Login at http://localhost:5173/admin/login (Auto-fill button available).

### Products
- **Create:** Add Product → fill name, part number (e.g. `AP-TST-9001`), category, prices, opening stock, compatibility row → save. New product appears; public site shows it; opening stock creates an *in* ledger movement (reference `product_create`).
- **Duplicate part number:** try creating with an existing part number → error (409).
- **Inline new category:** in the create modal choose *+ New category*, type a name → category is created and selected.
- **Edit:** change name/description/compatibility → public page reflects it.
- **Deactivate:** toggle status → product disappears from storefront/chat; public `GET /api/products/{id}` → 404.
- **Delete:** active product → soft deactivate; inactive product → permanent delete (blocked with 409 if it was ever ordered).
- **Search / filters:** search `brake`, filter category *Brake Shoe*, status *Low stock* / *Out of stock*.

### Bulk upload / export
- Products → **Download CSV template** (needs login) → opens/saves a CSV with sample rows.
- **Bulk upload** → choose `backend/sample_data/products_sample_upload.csv` → result shows created/updated/skipped counts and per-row errors. Re-upload the same file → rows update instead of duplicating.
- **Export CSV** → downloads current catalogue in the same format; re-uploading it is a safe round-trip.
- Try uploading a `.txt` file → rejected with a clear message.

### Inventory
- **Inventory** page: summary (out of stock / low stock), low-stock table (14 items initially), ledger with filters by type and by product.
- **Adjust stock** → pick a product → Stock in / Stock out / Set exact + reason → ledger gets a new row; product stock updates everywhere.
- Stock out more than available → rejected.

### Orders
- Status tabs (All / New / Confirmed / …), search by order number, customer name or mobile.
- Detail modal: items with snapshotted price, total, customer, delivery/pickup, history, allowed next statuses, **Copy tracking link**.

### Customers
- Search by name/mobile; **View** modal shows totals, address and full order history with statuses.

### Enquiries
- Tabs All / Open / Resolved; search; **Mark resolved** → status changes and `resolved_at` is set; **Reopen** works.

### Reports
- Switch 7 / 14 / 30 / 90 days → daily sales chart, revenue, orders, avg order value, top products, revenue by category, status breakdown, low stock, latest orders all update.
- Cancelled orders should not count in revenue.

### Dashboard
- KPI cards match data (products, inventory, low stock, sales, orders, customers, enquiries); recent orders and low stock lists clickable/accurate.

---

## 5. Security / privacy checks

- Without login, open http://localhost:5173/admin → redirected to `/admin/login`. API calls like `GET /api/admin/products` without a token → **401**.
- Public `GET /api/products` and `GET /api/products/{id}` responses must **not** contain `purchase_price`, `min_stock_alert`, `is_active`, or `low_stock`.
- Chat product cards must not contain those fields either.
- Wrong password → 401; after 10 failed logins/min → 429 with `Retry-After`.
- Logout → token cleared; `/admin` redirects to login.
- Old order still shows its old unit price after the product price is changed (price snapshot).

---

## 6. Reset after testing

Stop the backend, run `python -m app.seed --reset`, restart it — back to the clean demo state (0 orders, 0 customers, fresh stock, 14 low-stock items).
