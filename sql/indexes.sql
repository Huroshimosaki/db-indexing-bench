-- Досліджувані індекси на таблиці orders. Кожна конфігурація стенду
-- створює лише свій індекс (або набір для конфігурації all).

-- single: одиночний B-tree (історія клієнта)
CREATE INDEX orders_customer_idx ON orders (customer_id);

-- composite: складений B-tree (клієнт + період); порядок: рівність, потім діапазон
CREATE INDEX orders_customer_date_idx ON orders (customer_id, created_at);

-- partial: частковий B-tree лише для неоплачених замовлень
CREATE INDEX orders_pending_idx ON orders (created_at) WHERE status = 'pending';

-- btree_date: звичайний B-tree за датою (для порівняння з BRIN)
CREATE INDEX orders_date_btree_idx ON orders (created_at);

-- brin: BRIN за датою (pages_per_range = 128 за замовчуванням)
CREATE INDEX orders_date_brin_idx ON orders USING brin (created_at);
