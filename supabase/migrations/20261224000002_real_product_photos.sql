-- Update product image URLs to realistic dummy product photos (bundled with the
-- backend at /static/products/photos/<category-slug>.jpg). Safe data update.
UPDATE products p
SET image_url = '/static/products/photos/' || c.slug || '.jpg'
FROM categories c
WHERE p.category_id = c.id;
