-- Фіксований набір запитів стенду (тексти Q1–Q8 читає src/configs.py, виконує src/bench.py).
-- Параметри: клієнт 42; «поточний місяць» — листопад 2026 (дані до 01.12.2026).

-- Q1. Історія клієнта (транзакційний, рівність за customer_id)
SELECT id, created_at, status, total FROM orders
WHERE customer_id = 42 ORDER BY created_at DESC, id;

-- Q2. Замовлення клієнта за період (рівність + діапазон)
SELECT id, created_at, status, total FROM orders
WHERE customer_id = 42 AND created_at >= DATE '2026-01-01' AND created_at < DATE '2026-12-01'
ORDER BY created_at, id;

-- Q3. Неоплачені замовлення за місяць (предикат часткового індексу)
SELECT id, customer_id, created_at, total FROM orders
WHERE status = 'pending' AND created_at >= DATE '2026-11-01' AND created_at < DATE '2026-12-01'
ORDER BY created_at, id;

-- Q4. Скасовані замовлення за місяць (інший статус: частковий індекс непридатний)
SELECT id, customer_id, created_at, total FROM orders
WHERE status = 'cancelled' AND created_at >= DATE '2026-11-01' AND created_at < DATE '2026-12-01'
ORDER BY created_at, id;

-- Q5. Продажі за місяць (аналітичний, діапазон дат ~4 % рядків)
SELECT count(*) AS orders_cnt, sum(total) AS revenue FROM orders
WHERE created_at >= DATE '2026-11-01' AND created_at < DATE '2026-12-01';

-- Q6. Продажі за тиждень (вузький діапазон ~1 % рядків)
SELECT count(*) AS orders_cnt, sum(total) AS revenue FROM orders
WHERE created_at >= DATE '2026-11-23' AND created_at < DATE '2026-11-30';

-- Q7. Помісячна виручка за рік (широкий діапазон ~50 % рядків)
SELECT date_trunc('month', created_at) AS month, count(*) AS orders_cnt, sum(total) AS revenue
FROM orders
WHERE created_at >= DATE '2025-12-01' AND created_at < DATE '2026-12-01'
GROUP BY 1 ORDER BY 1;

-- Q8. Топ-10 товарів за виручкою за місяць (з'єднання orders–order_items–products)
SELECT p.id, p.name, sum(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
WHERE o.created_at >= DATE '2026-11-01' AND o.created_at < DATE '2026-12-01'
GROUP BY p.id, p.name
ORDER BY revenue DESC, p.id
LIMIT 10;

-- W1. Вставлення партії 10 000 нових замовлень (з підготовленої таблиці batch_orders)
-- INSERT INTO orders SELECT * FROM batch_orders;   -- у транзакції, потім ROLLBACK

-- W2. Зміна статусу 2 000 замовлень pending -> paid
-- UPDATE orders SET status = 'paid' WHERE id IN (SELECT id FROM upd_ids);  -- потім ROLLBACK
