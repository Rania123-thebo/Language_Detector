-- cleanup
UPDATE products SET price = price * 1.1 WHERE category = 'books';
DELETE FROM carts WHERE created_at < '2020-01-01';
