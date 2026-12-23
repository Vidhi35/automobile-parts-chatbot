-- ============================================================================
-- AutoParts Hub -- Supabase / PostgreSQL schema (20 tables)
-- Run this first in Supabase Dashboard -> SQL Editor -> New query -> Run.
-- WARNING: this drops and recreates all 20 tables (public schema).
-- ============================================================================
SET client_encoding = 'UTF8';

-- Clean slate (safe to re-run)
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS notifications CASCADE;
DROP TABLE IF EXISTS product_reviews CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS invoices CASCADE;
DROP TABLE IF EXISTS purchase_order_items CASCADE;
DROP TABLE IF EXISTS purchase_orders CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;
DROP TABLE IF EXISTS enquiries CASCADE;
DROP TABLE IF EXISTS order_status_history CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS chat_messages CASCADE;
DROP TABLE IF EXISTS conversations CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS inventory CASCADE;
DROP TABLE IF EXISTS vehicle_compatibility CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS users CASCADE;

-- ----------------------------------------------------------------------------
-- 1. users (admin accounts)
-- ----------------------------------------------------------------------------
CREATE TABLE users (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(120) NOT NULL,
  email           VARCHAR(255) NOT NULL,
  hashed_password VARCHAR(255) NOT NULL,
  role            VARCHAR(30)  NOT NULL DEFAULT 'admin',
  is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_users_email ON users (email);

-- ----------------------------------------------------------------------------
-- 2. categories
-- ----------------------------------------------------------------------------
CREATE TABLE categories (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  slug        VARCHAR(120) NOT NULL,
  description TEXT         NOT NULL DEFAULT '',
  icon        VARCHAR(40)  NOT NULL DEFAULT 'wrench',
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_categories_name ON categories (name);
CREATE UNIQUE INDEX ix_categories_slug ON categories (slug);

-- ----------------------------------------------------------------------------
-- 3. products
-- ----------------------------------------------------------------------------
CREATE TABLE products (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(200)  NOT NULL,
  part_number     VARCHAR(60)   NOT NULL,
  brand           VARCHAR(100)  NOT NULL DEFAULT '',
  category_id     INTEGER       NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
  purchase_price  NUMERIC(10,2) NOT NULL DEFAULT 0,
  selling_price   NUMERIC(10,2) NOT NULL DEFAULT 0,
  stock           INTEGER       NOT NULL DEFAULT 0,
  min_stock_alert INTEGER       NOT NULL DEFAULT 5,
  description     TEXT          NOT NULL DEFAULT '',
  image_url       VARCHAR(500)  NOT NULL DEFAULT '',
  is_active       BOOLEAN       NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_products_part_number ON products (part_number);
CREATE INDEX ix_products_name ON products (name);
CREATE INDEX ix_products_category_id ON products (category_id);
CREATE INDEX ix_products_is_active ON products (is_active);
CREATE INDEX ix_products_category_active ON products (category_id, is_active);
CREATE INDEX ix_products_brand ON products (brand);

-- ----------------------------------------------------------------------------
-- 4. vehicle_compatibility
-- ----------------------------------------------------------------------------
CREATE TABLE vehicle_compatibility (
  id              SERIAL PRIMARY KEY,
  product_id      INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  vehicle_company VARCHAR(80)  NOT NULL,
  vehicle_model   VARCHAR(120) NOT NULL,
  year_from       INTEGER,
  year_to         INTEGER,
  notes           VARCHAR(255) NOT NULL DEFAULT '',
  CONSTRAINT uq_product_vehicle UNIQUE (product_id, vehicle_company, vehicle_model)
);
CREATE INDEX ix_vehicle_compatibility_product_id ON vehicle_compatibility (product_id);
CREATE INDEX ix_vehicle_compat_lookup ON vehicle_compatibility (vehicle_company, vehicle_model);

-- ----------------------------------------------------------------------------
-- 5. inventory (stock movement ledger)
-- ----------------------------------------------------------------------------
CREATE TABLE inventory (
  id            SERIAL PRIMARY KEY,
  product_id    INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  change        INTEGER      NOT NULL,
  movement_type VARCHAR(30)  NOT NULL,
  reason        VARCHAR(255) NOT NULL DEFAULT '',
  reference     VARCHAR(80)  NOT NULL DEFAULT '',
  created_by    INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_inventory_product_id ON inventory (product_id);
CREATE INDEX ix_inventory_product_created ON inventory (product_id, created_at);

-- ----------------------------------------------------------------------------
-- 6. customers
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
  id         SERIAL PRIMARY KEY,
  name       VARCHAR(120) NOT NULL,
  mobile     VARCHAR(15)  NOT NULL,
  address    TEXT         NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_customers_mobile ON customers (mobile);

-- ----------------------------------------------------------------------------
-- 7. conversations
-- ----------------------------------------------------------------------------
CREATE TABLE conversations (
  id          SERIAL PRIMARY KEY,
  session_id  VARCHAR(64) NOT NULL,
  customer_id INTEGER     REFERENCES customers (id) ON DELETE SET NULL,
  state       JSON        NOT NULL DEFAULT '{}'::json,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_conversations_session_id ON conversations (session_id);
CREATE INDEX ix_conversations_customer_id ON conversations (customer_id);

-- ----------------------------------------------------------------------------
-- 8. chat_messages
-- ----------------------------------------------------------------------------
CREATE TABLE chat_messages (
  id              SERIAL PRIMARY KEY,
  conversation_id INTEGER     NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
  sender          VARCHAR(16) NOT NULL,
  message         TEXT        NOT NULL DEFAULT '',
  intent          VARCHAR(40),
  meta            JSON        NOT NULL DEFAULT '{}'::json,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_chat_messages_conversation_id ON chat_messages (conversation_id);
CREATE INDEX ix_chat_messages_conv_created ON chat_messages (conversation_id, created_at);

-- ----------------------------------------------------------------------------
-- 9. orders
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
  id               SERIAL PRIMARY KEY,
  order_number     VARCHAR(40)   NOT NULL,
  customer_id      INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  conversation_id  INTEGER       REFERENCES conversations (id) ON DELETE SET NULL,
  status           VARCHAR(20)   NOT NULL DEFAULT 'new',
  total_amount     NUMERIC(12,2) NOT NULL DEFAULT 0,
  delivery_type    VARCHAR(20)   NOT NULL DEFAULT 'delivery',
  delivery_address TEXT          NOT NULL DEFAULT '',
  notes            TEXT          NOT NULL DEFAULT '',
  created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_orders_order_number ON orders (order_number);
CREATE INDEX ix_orders_customer_id ON orders (customer_id);
CREATE INDEX ix_orders_status ON orders (status);
CREATE INDEX ix_orders_status_created ON orders (status, created_at);

-- ----------------------------------------------------------------------------
-- 10. order_items
-- ----------------------------------------------------------------------------
CREATE TABLE order_items (
  id           SERIAL PRIMARY KEY,
  order_id     INTEGER       NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
  product_id   INTEGER       NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
  product_name VARCHAR(200)  NOT NULL,
  part_number  VARCHAR(60)   NOT NULL,
  quantity     INTEGER       NOT NULL,
  unit_price   NUMERIC(10,2) NOT NULL,
  line_total   NUMERIC(12,2) NOT NULL
);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);
CREATE INDEX ix_order_items_product_id ON order_items (product_id);

-- ----------------------------------------------------------------------------
-- 11. order_status_history
-- ----------------------------------------------------------------------------
CREATE TABLE order_status_history (
  id         SERIAL PRIMARY KEY,
  order_id   INTEGER      NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
  status     VARCHAR(20)  NOT NULL,
  note       VARCHAR(255) NOT NULL DEFAULT '',
  changed_by INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_order_status_history_order_id ON order_status_history (order_id);
CREATE INDEX ix_order_history_order_created ON order_status_history (order_id, created_at);

-- ----------------------------------------------------------------------------
-- 12. enquiries
-- ----------------------------------------------------------------------------
CREATE TABLE enquiries (
  id                 SERIAL PRIMARY KEY,
  conversation_id    INTEGER     REFERENCES conversations (id) ON DELETE SET NULL,
  session_id         VARCHAR(64) NOT NULL DEFAULT '',
  query              TEXT        NOT NULL,
  intent             VARCHAR(40) NOT NULL DEFAULT 'search',
  matched_product_id INTEGER     REFERENCES products (id) ON DELETE SET NULL,
  status             VARCHAR(20) NOT NULL DEFAULT 'open',
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at        TIMESTAMPTZ
);
CREATE INDEX ix_enquiries_session_id ON enquiries (session_id);
CREATE INDEX ix_enquiries_status ON enquiries (status);
CREATE INDEX ix_enquiries_status_created ON enquiries (status, created_at);
CREATE INDEX ix_enquiries_conversation_id ON enquiries (conversation_id);
CREATE INDEX ix_enquiries_matched_product_id ON enquiries (matched_product_id);

-- ============================================================================
-- New business tables (8 tables x 15 columns each)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 13. suppliers (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE suppliers (
  id              SERIAL PRIMARY KEY,
  name            VARCHAR(160) NOT NULL,
  contact_person  VARCHAR(120) NOT NULL,
  email           VARCHAR(160) NOT NULL,
  phone           VARCHAR(20)  NOT NULL,
  address         TEXT         NOT NULL,
  city            VARCHAR(80)  NOT NULL,
  state           VARCHAR(80)  NOT NULL,
  pincode         VARCHAR(10)  NOT NULL,
  gstin           VARCHAR(20)  NOT NULL,
  payment_terms   VARCHAR(60)  NOT NULL,
  lead_time_days  INTEGER      NOT NULL DEFAULT 0,
  rating          NUMERIC(2,1) NOT NULL DEFAULT 0,
  is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_suppliers_name ON suppliers (name);
CREATE UNIQUE INDEX ix_suppliers_email ON suppliers (email);
CREATE UNIQUE INDEX ix_suppliers_gstin ON suppliers (gstin);
CREATE INDEX ix_suppliers_city ON suppliers (city);
CREATE INDEX ix_suppliers_is_active ON suppliers (is_active);

-- ----------------------------------------------------------------------------
-- 14. purchase_orders (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE purchase_orders (
  id            SERIAL PRIMARY KEY,
  po_number     VARCHAR(40)   NOT NULL,
  supplier_id   INTEGER       NOT NULL REFERENCES suppliers (id) ON DELETE RESTRICT,
  status        VARCHAR(20)   NOT NULL DEFAULT 'draft',
  order_date    DATE          NOT NULL,
  expected_date DATE          NOT NULL,
  received_date DATE,
  subtotal      NUMERIC(12,2) NOT NULL DEFAULT 0,
  tax_amount    NUMERIC(12,2) NOT NULL DEFAULT 0,
  shipping_cost NUMERIC(12,2) NOT NULL DEFAULT 0,
  total_amount  NUMERIC(12,2) NOT NULL DEFAULT 0,
  currency      VARCHAR(3)    NOT NULL DEFAULT 'INR',
  notes         TEXT          NOT NULL DEFAULT '',
  created_by    INTEGER       REFERENCES users (id) ON DELETE SET NULL,
  created_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_purchase_orders_po_number ON purchase_orders (po_number);
CREATE INDEX ix_purchase_orders_supplier_id ON purchase_orders (supplier_id);
CREATE INDEX ix_purchase_orders_status ON purchase_orders (status);
CREATE INDEX ix_purchase_orders_order_date ON purchase_orders (order_date);

-- ----------------------------------------------------------------------------
-- 15. purchase_order_items (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE purchase_order_items (
  id                 SERIAL PRIMARY KEY,
  purchase_order_id  INTEGER       NOT NULL REFERENCES purchase_orders (id) ON DELETE CASCADE,
  product_id         INTEGER       NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
  part_number        VARCHAR(60)   NOT NULL,
  product_name       VARCHAR(200)  NOT NULL,
  quantity           INTEGER       NOT NULL,
  received_quantity  INTEGER       NOT NULL DEFAULT 0,
  unit_cost          NUMERIC(10,2) NOT NULL,
  tax_rate           NUMERIC(5,2)  NOT NULL DEFAULT 18,
  line_total         NUMERIC(12,2) NOT NULL,
  warehouse_location VARCHAR(60)   NOT NULL DEFAULT '',
  batch_number       VARCHAR(40)   NOT NULL DEFAULT '',
  condition          VARCHAR(20)   NOT NULL DEFAULT 'new',
  notes              VARCHAR(255)  NOT NULL DEFAULT '',
  created_at         TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE INDEX ix_po_items_po_id ON purchase_order_items (purchase_order_id);
CREATE INDEX ix_po_items_product_id ON purchase_order_items (product_id);

-- ----------------------------------------------------------------------------
-- 16. invoices (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE invoices (
  id              SERIAL PRIMARY KEY,
  invoice_number  VARCHAR(40)   NOT NULL,
  order_id        INTEGER       REFERENCES orders (id) ON DELETE SET NULL,
  customer_id     INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  invoice_date    DATE          NOT NULL,
  due_date        DATE          NOT NULL,
  status          VARCHAR(20)   NOT NULL DEFAULT 'unpaid',
  subtotal        NUMERIC(12,2) NOT NULL DEFAULT 0,
  discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
  tax_amount      NUMERIC(12,2) NOT NULL DEFAULT 0,
  shipping_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
  total_amount    NUMERIC(12,2) NOT NULL DEFAULT 0,
  amount_paid     NUMERIC(12,2) NOT NULL DEFAULT 0,
  payment_method  VARCHAR(20)   NOT NULL DEFAULT 'upi',
  created_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_invoices_invoice_number ON invoices (invoice_number);
CREATE INDEX ix_invoices_order_id ON invoices (order_id);
CREATE INDEX ix_invoices_customer_id ON invoices (customer_id);
CREATE INDEX ix_invoices_status ON invoices (status);
CREATE INDEX ix_invoices_invoice_date ON invoices (invoice_date);

-- ----------------------------------------------------------------------------
-- 17. payments (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE payments (
  id                SERIAL PRIMARY KEY,
  payment_reference VARCHAR(50)   NOT NULL,
  invoice_id        INTEGER       NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
  order_id          INTEGER       REFERENCES orders (id) ON DELETE SET NULL,
  customer_id       INTEGER       NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
  amount            NUMERIC(12,2) NOT NULL,
  currency          VARCHAR(3)    NOT NULL DEFAULT 'INR',
  method            VARCHAR(20)   NOT NULL,
  status            VARCHAR(20)   NOT NULL DEFAULT 'pending',
  gateway           VARCHAR(30)   NOT NULL DEFAULT 'razorpay',
  transaction_id    VARCHAR(60)   NOT NULL,
  paid_at           TIMESTAMPTZ,
  refunded_amount   NUMERIC(12,2) NOT NULL DEFAULT 0,
  notes             TEXT          NOT NULL DEFAULT '',
  created_at        TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_payments_payment_reference ON payments (payment_reference);
CREATE INDEX ix_payments_invoice_id ON payments (invoice_id);
CREATE INDEX ix_payments_order_id ON payments (order_id);
CREATE INDEX ix_payments_customer_id ON payments (customer_id);
CREATE INDEX ix_payments_status ON payments (status);

-- ----------------------------------------------------------------------------
-- 18. product_reviews (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE product_reviews (
  id                   SERIAL PRIMARY KEY,
  product_id           INTEGER      NOT NULL REFERENCES products (id) ON DELETE CASCADE,
  customer_id          INTEGER      REFERENCES customers (id) ON DELETE SET NULL,
  order_id             INTEGER      REFERENCES orders (id) ON DELETE SET NULL,
  rating               INTEGER      NOT NULL CHECK (rating BETWEEN 1 AND 5),
  title                VARCHAR(160) NOT NULL DEFAULT '',
  comment              TEXT         NOT NULL DEFAULT '',
  is_verified_purchase BOOLEAN      NOT NULL DEFAULT FALSE,
  is_published         BOOLEAN      NOT NULL DEFAULT TRUE,
  helpful_count        INTEGER      NOT NULL DEFAULT 0,
  fitment_match        BOOLEAN,
  vehicle_model        VARCHAR(160) NOT NULL DEFAULT '',
  reviewer_name        VARCHAR(120) NOT NULL DEFAULT '',
  created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_product_reviews_product_id ON product_reviews (product_id);
CREATE INDEX ix_product_reviews_customer_id ON product_reviews (customer_id);
CREATE INDEX ix_product_reviews_order_id ON product_reviews (order_id);
CREATE INDEX ix_product_reviews_rating ON product_reviews (rating);
CREATE INDEX ix_product_reviews_published ON product_reviews (is_published);

-- ----------------------------------------------------------------------------
-- 19. notifications (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE notifications (
  id             SERIAL PRIMARY KEY,
  customer_id    INTEGER      REFERENCES customers (id) ON DELETE CASCADE,
  user_id        INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  channel        VARCHAR(20)  NOT NULL,
  type           VARCHAR(30)  NOT NULL,
  title          VARCHAR(200) NOT NULL,
  body           TEXT         NOT NULL,
  status         VARCHAR(20)  NOT NULL DEFAULT 'queued',
  priority       VARCHAR(20)  NOT NULL DEFAULT 'normal',
  reference_type VARCHAR(30)  NOT NULL DEFAULT '',
  reference_id   INTEGER,
  sent_at        TIMESTAMPTZ,
  read_at        TIMESTAMPTZ,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_notifications_customer_id ON notifications (customer_id);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);
CREATE INDEX ix_notifications_status ON notifications (status);
CREATE INDEX ix_notifications_type ON notifications (type);
CREATE INDEX ix_notifications_created_at ON notifications (created_at);

-- ----------------------------------------------------------------------------
-- 20. audit_logs (15 columns)
-- ----------------------------------------------------------------------------
CREATE TABLE audit_logs (
  id             SERIAL PRIMARY KEY,
  user_id        INTEGER      REFERENCES users (id) ON DELETE SET NULL,
  action         VARCHAR(40)  NOT NULL,
  entity_type    VARCHAR(40)  NOT NULL,
  entity_id      INTEGER,
  old_values     JSONB,
  new_values     JSONB,
  ip_address     VARCHAR(45)  NOT NULL DEFAULT '',
  user_agent     VARCHAR(255) NOT NULL DEFAULT '',
  request_method VARCHAR(10)  NOT NULL DEFAULT '',
  request_path   VARCHAR(255) NOT NULL DEFAULT '',
  status_code    INTEGER      NOT NULL DEFAULT 200,
  duration_ms    INTEGER      NOT NULL DEFAULT 0,
  created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  metadata       JSONB        NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);
CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

-- ----------------------------------------------------------------------------
-- Row Level Security: enabled with no policies, so Supabase's anon /
-- authenticated Data API keys cannot read or write these tables.
-- The FastAPI backend connects directly with the Postgres connection string
-- (postgres role, table owner) and is unaffected by RLS.
-- If you WANT Supabase Data API access, add policies or disable RLS per table.
-- ----------------------------------------------------------------------------
ALTER TABLE users                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories            ENABLE ROW LEVEL SECURITY;
ALTER TABLE products              ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicle_compatibility ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory             ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers             ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations         ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages         ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders                ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items           ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_status_history  ENABLE ROW LEVEL SECURITY;
ALTER TABLE enquiries             ENABLE ROW LEVEL SECURITY;
ALTER TABLE suppliers             ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_orders       ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_order_items  ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices              ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments              ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_reviews       ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications         ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs            ENABLE ROW LEVEL SECURITY;
