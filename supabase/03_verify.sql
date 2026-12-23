-- ============================================================================
-- AutoParts Hub -- Supabase dataset verification
-- Expected: 20 tables, 2000 total rows.
-- New business tables each have exactly 15 columns.
-- ============================================================================
SELECT table_name, COUNT(*) AS columns
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN (
    'users','categories','products','vehicle_compatibility','inventory','customers',
    'conversations','chat_messages','orders','order_items','order_status_history','enquiries',
    'suppliers','purchase_orders','purchase_order_items','invoices','payments',
    'product_reviews','notifications','audit_logs'
  )
GROUP BY table_name
ORDER BY table_name;

SELECT 'users' AS table_name, COUNT(*) AS rows FROM users
UNION ALL SELECT 'categories', COUNT(*) FROM categories
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'vehicle_compatibility', COUNT(*) FROM vehicle_compatibility
UNION ALL SELECT 'inventory', COUNT(*) FROM inventory
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'conversations', COUNT(*) FROM conversations
UNION ALL SELECT 'chat_messages', COUNT(*) FROM chat_messages
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'order_status_history', COUNT(*) FROM order_status_history
UNION ALL SELECT 'enquiries', COUNT(*) FROM enquiries
UNION ALL SELECT 'suppliers', COUNT(*) FROM suppliers
UNION ALL SELECT 'purchase_orders', COUNT(*) FROM purchase_orders
UNION ALL SELECT 'purchase_order_items', COUNT(*) FROM purchase_order_items
UNION ALL SELECT 'invoices', COUNT(*) FROM invoices
UNION ALL SELECT 'payments', COUNT(*) FROM payments
UNION ALL SELECT 'product_reviews', COUNT(*) FROM product_reviews
UNION ALL SELECT 'notifications', COUNT(*) FROM notifications
UNION ALL SELECT 'audit_logs', COUNT(*) FROM audit_logs
ORDER BY table_name;

-- Grand total (expected 2000)
SELECT SUM(rows) AS total_rows FROM (
  SELECT COUNT(*) AS rows FROM users
  UNION ALL SELECT COUNT(*) FROM categories
  UNION ALL SELECT COUNT(*) FROM products
  UNION ALL SELECT COUNT(*) FROM vehicle_compatibility
  UNION ALL SELECT COUNT(*) FROM inventory
  UNION ALL SELECT COUNT(*) FROM customers
  UNION ALL SELECT COUNT(*) FROM conversations
  UNION ALL SELECT COUNT(*) FROM chat_messages
  UNION ALL SELECT COUNT(*) FROM orders
  UNION ALL SELECT COUNT(*) FROM order_items
  UNION ALL SELECT COUNT(*) FROM order_status_history
  UNION ALL SELECT COUNT(*) FROM enquiries
  UNION ALL SELECT COUNT(*) FROM suppliers
  UNION ALL SELECT COUNT(*) FROM purchase_orders
  UNION ALL SELECT COUNT(*) FROM purchase_order_items
  UNION ALL SELECT COUNT(*) FROM invoices
  UNION ALL SELECT COUNT(*) FROM payments
  UNION ALL SELECT COUNT(*) FROM product_reviews
  UNION ALL SELECT COUNT(*) FROM notifications
  UNION ALL SELECT COUNT(*) FROM audit_logs
) AS counts;

-- Data integrity checks (all should return 0 rows)
SELECT p.id, p.part_number, p.stock, SUM(i.change) AS ledger_balance
FROM products p
JOIN inventory i ON i.product_id = p.id
GROUP BY p.id, p.part_number, p.stock
HAVING p.stock <> SUM(i.change);

SELECT o.id, o.order_number, o.total_amount, SUM(oi.line_total) AS items_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
GROUP BY o.id, o.order_number, o.total_amount
HAVING o.total_amount <> SUM(oi.line_total);

SELECT po.id, po.po_number, po.total_amount, SUM(poi.line_total) AS items_total
FROM purchase_orders po
JOIN purchase_order_items poi ON poi.purchase_order_id = po.id
GROUP BY po.id, po.po_number, po.total_amount
HAVING po.total_amount < SUM(poi.line_total);
