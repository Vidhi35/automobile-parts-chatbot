-- ============================================================================
-- AutoParts Hub -- search indexes for scalable chatbot product search
-- Additive and safe to re-run. Does NOT drop, truncate or modify any table.
--
-- Run in Supabase Dashboard -> SQL Editor -> New query -> Run.
-- The backend automatically falls back to a non-trigram scan until this has
-- been applied, so deploying the code before running this SQL is safe.
-- ============================================================================

-- Typo-tolerant trigram matching (used by app/chatbot/search.py).
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Product text search: name, brand, category name.
CREATE INDEX IF NOT EXISTS ix_products_name_trgm
    ON products USING gin (lower(name) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_brand_trgm
    ON products USING gin (lower(brand) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_categories_name_trgm
    ON categories USING gin (lower(name) gin_trgm_ops);

-- Part number search: normal trigram index plus punctuation-insensitive
-- compact form ("AP-CLP-1037" -> "apclp1037") for exact/fuzzy matching.
CREATE INDEX IF NOT EXISTS ix_products_part_number_trgm
    ON products USING gin (lower(part_number) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_part_number_compact_trgm
    ON products USING gin (lower(regexp_replace(lower(part_number), '[^a-z0-9]', '', 'g')) gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_products_part_number_compact
    ON products (lower(regexp_replace(lower(part_number), '[^a-z0-9]', '', 'g')));

-- Case-insensitive verified vehicle compatibility lookups.
CREATE INDEX IF NOT EXISTS ix_vehicle_compat_lower_lookup
    ON vehicle_compatibility (lower(vehicle_company), lower(vehicle_model));

-- Active-category listing used by category-filtered candidate retrieval.
CREATE INDEX IF NOT EXISTS ix_products_active_category_name
    ON products (category_id, name) WHERE is_active;
