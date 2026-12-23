-- Additive data repair: ensure every product has a dummy image URL.
-- Uses the existing per-category SVG illustrations served by the backend at
-- /static/products/<category-slug>.svg. Does not delete or overwrite valid URLs.
UPDATE products p
SET image_url = '/static/products/' || c.slug || '.svg'
FROM categories c
WHERE p.category_id = c.id
  AND (p.image_url IS NULL OR btrim(p.image_url) = '');
