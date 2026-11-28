SELECT name, COUNT(*) AS total
FROM users
WHERE active = 1
GROUP BY name
ORDER BY total DESC;
