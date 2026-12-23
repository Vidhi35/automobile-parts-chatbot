-- Additive: pg_trgm extension and search indexes for chatbot product search.
-- Mirrors supabase/04_search_indexes.sql; safe to re-run.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS ix_products_name_trgm
    ON products USING gin (lower(name) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_brand_trgm
    ON products USING gin (lower(brand) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_categories_name_trgm
    ON categories USING gin (lower(name) gin_trgm_ops);

CREATE INDEX IF NOT EXISTS ix_products_part_number_trgm
    ON products USING gin (lower(part_number) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_part_number_compact_trgm
    ON products USING gin (lower(regexp_replace(lower(part_number), '[^a-z0-9]', '', 'g')) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_part_number_compact
    ON products (lower(regexp_replace(lower(part_number), '[^a-z0-9]', '', 'g')));

CREATE INDEX IF NOT EXISTS ix_vehicle_compat_lower_lookup
    ON vehicle_compatibility (lower(vehicle_company), lower(vehicle_model));

CREATE INDEX IF NOT EXISTS ix_products_active_category_name
    ON products (category_id, name) WHERE is_active;
