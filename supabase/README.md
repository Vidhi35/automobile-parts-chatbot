# AutoParts Hub — Supabase / PostgreSQL dataset

Deterministic demo dataset for the **AutoParts Hub** project, ready to paste into the
Supabase **SQL Editor**.

| File | Purpose |
| --- | --- |
| `01_schema.sql` | Drops and recreates all **20 tables** (12 application tables + 8 new business tables), indexes, foreign keys and RLS. |
| `02_seed.sql` | Inserts exactly **2,000 rows** across the 20 tables (transactional, explicit IDs) and resets all serial sequences. |
| `03_verify.sql` | Row-count / column-count / integrity checks to run after seeding. |
| `04_search_indexes.sql` | Additive `pg_trgm` extension + trigram/vehicle-search indexes for the chatbot's scalable product search (safe to re-run; no table drops). |
| `dataset_manifest.json` | Machine-readable row + column counts per table. |
| `generate_supabase_dataset.py` | Deterministic generator (seed `20261223`) that rebuilds the three SQL files from the local SQLite seed. |

## 1. Run in Supabase (2 minutes)

1. Open your Supabase project → **SQL Editor** → **New query**.
2. Paste the full contents of **`01_schema.sql`** and click **Run**.
   - This is destructive: it drops/recreates the 20 tables listed below.
3. Paste the full contents of **`02_seed.sql`** and click **Run**
   - Inserts 2,000 rows in one transaction (~330 KB of SQL).
4. Paste **`03_verify.sql`** and run it to confirm the counts.
5. Paste **`04_search_indexes.sql`** and run it once to enable `pg_trgm` and the search indexes.
   This is additive and safe to re-run.

Expected verification result:

- 20 tables
- 2,000 total rows
- New business tables have exactly 15 columns each
- Integrity checks return 0 rows

## 2. Dataset layout

### Existing application tables (schema unchanged)

| # | Table | Rows | Columns |
| --- | --- | ---: | ---: |
| 1 | `users` | 1 | 7 |
| 2 | `categories` | 23 | 6 |
| 3 | `products` | 115 | 14 |
| 4 | `vehicle_compatibility` | 341 | 7 |
| 5 | `inventory` | 190 | 8 |
| 6 | `customers` | 30 | 6 |
| 7 | `conversations` | 20 | 6 |
| 8 | `chat_messages` | 60 | 7 |
| 9 | `orders` | 50 | 11 |
| 10 | `order_items` | 80 | 8 |
| 11 | `order_status_history` | 236 | 6 |
| 12 | `enquiries` | 20 | 9 |

### New business tables (15 columns each)

| # | Table | Rows | Columns | What it holds |
| --- | --- | ---: | ---: | --- |
| 13 | `suppliers` | 40 | 15 | Vendor master with GSTIN, city, payment terms, rating |
| 14 | `purchase_orders` | 100 | 15 | Purchase orders to suppliers, totals + status |
| 15 | `purchase_order_items` | 250 | 15 | Line items with cost, tax, batch, warehouse, condition |
| 16 | `invoices` | 45 | 15 | Sales invoices for confirmed/dispatched/delivered orders |
| 17 | `payments` | 70 | 15 | Payment / retry / pending records against invoices |
| 18 | `product_reviews` | 100 | 15 | Ratings, comments, verified purchase flag, fitment flag |
| 19 | `notifications` | 100 | 15 | SMS/email/WhatsApp/push/in-app notifications |
| 20 | `audit_logs` | 129 | 15 | Admin action trail with old/new values and request metadata |

**Total: 20 tables, 2,000 rows.**

## 3. Data consistency

The generated data satisfies these invariants (also checked by `03_verify.sql`):

- `SUM(inventory.change)` per product = `products.stock` (opening stock + `order` / `order_cancel` movements).
- `orders.total_amount` = sum of `order_items.line_total`.
- `order_items` store product-name, part-number and price snapshots at order time.
- `purchase_orders.total_amount` = subtotal + tax + shipping (≥ sum of item line totals).
- Every foreign key points to an existing row; `order_number` matches `ORD-YYYYMMDD-XXXX`.
- Order statuses follow the app flow: `new → confirmed → processing → packed → dispatched → delivered` and `cancelled` cases (with stock restored for confirmed-then-cancelled orders).
- Reviews flagged `is_verified_purchase` always reference a delivered order containing that product.
- All user-visible text is English (the chatbot still also understands Hinglish input).

## 4. Point the backend at Supabase

1. In Supabase: **Connect** → **Connection string** → **Session pooler** (works over IPv4).
   Use the `postgres` user password or your database password. URL-encode special
   characters in the password (`@` → `%40`, `#` → `%23`, etc.).
2. Edit `backend/.env`:

   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   ```

   `psycopg2-binary` is already in `backend/requirements.txt`.
3. Start the backend:

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

   The app uses the existing tables directly; `init_db()` / `create_all()` won't recreate
   them (they already exist). Leave `AUTO_SEED=true` — it is idempotent and detects the
   seeded admin/products, so nothing is duplicated.

Admin login stays: `admin@autopartshub.local` / `Admin@123`.

## 5. RLS / security notes

- `01_schema.sql` enables **Row Level Security** on every table with **no policies**.
  This blocks Supabase's `anon` / `authenticated` Data API keys from reading or writing
  the dataset (important because `users.hashed_password` lives here).
- The FastAPI backend connects as the table owner (`postgres` role) over the Postgres
  connection string, so RLS does not block it.
- If you later want Supabase client/Data API access, add explicit policies (or
  `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` for tables you intentionally expose).
- This SQL is intended for a fresh/demo Supabase project — it drops existing versions
  of these 20 tables.

## 6. Regenerate

From the project root (uses `backend/.venv` and the seeded `backend/automobile_parts.db`):

```powershell
backend\.venv\Scripts\python.exe supabase\generate_supabase_dataset.py
```

Change `SEED` in the generator for a different deterministic variation, or edit the
counts near the top / section headers to adjust row sizes. `audit_logs` automatically
absorbs the difference so the total stays exactly 2,000 rows.
