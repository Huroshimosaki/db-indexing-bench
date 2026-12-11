"""Конфігурації індексів і фіксовані сценарії стенду."""
import os
import re

# Імена й DDL досліджуваних індексів (ті самі, що в sql/indexes.sql)
INDEXES = {
    "orders_customer_idx": "CREATE INDEX orders_customer_idx ON orders (customer_id)",
    "orders_customer_date_idx": "CREATE INDEX orders_customer_date_idx ON orders (customer_id, created_at)",
    "orders_pending_idx": "CREATE INDEX orders_pending_idx ON orders (created_at) WHERE status = 'pending'",
    "orders_date_btree_idx": "CREATE INDEX orders_date_btree_idx ON orders (created_at)",
    "orders_date_brin_idx": "CREATE INDEX orders_date_brin_idx ON orders USING brin (created_at)",
}

# Конфігурація -> перелік індексів. base — лише PK/UNIQUE/FK/CHECK зі schema.sql.
CONFIGS = {
    "base": [],
    "single": ["orders_customer_idx"],
    "composite": ["orders_customer_date_idx"],
    "partial": ["orders_pending_idx"],
    "btree_date": ["orders_date_btree_idx"],
    "brin": ["orders_date_brin_idx"],
    "all": list(INDEXES),
}

QUERIES_SQL = os.path.join(os.path.dirname(__file__), "..", "sql", "queries.sql")


def load_queries():
    """Читає Q1..Q8 з sql/queries.sql: {'Q1': (назва, sql)}."""
    text = open(QUERIES_SQL, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"^-- (Q\d+)\. (.+?)\n(.*?;)", text, re.S | re.M):
        out[m.group(1)] = (m.group(2).strip(), m.group(3).strip().rstrip(";"))
    return out


QUERIES = load_queries()

# Сценарії запису: виконуються в транзакції, після вимірювання — ROLLBACK і VACUUM
WRITES = {
    "W1": ("Вставлення партії 10 000 замовлень", "INSERT INTO orders SELECT * FROM batch_orders"),
    "W2": ("Зміна статусу 2 000 замовлень pending -> paid",
           "UPDATE orders SET status = 'paid' WHERE id IN (SELECT id FROM upd_ids)"),
}


def apply_config(conn, name):
    """Видаляє всі досліджувані індекси й створює індекси конфігурації. Повертає час побудови (мс)."""
    import time
    for idx in INDEXES:
        conn.execute(f"DROP INDEX IF EXISTS {idx}")
    conn.execute("VACUUM orders")
    conn.execute("REINDEX TABLE orders")   # прибирає роздування PK після попередніх сценаріїв запису
    build = {}
    for idx in CONFIGS[name]:
        t0 = time.perf_counter()
        conn.execute(INDEXES[idx])
        build[idx] = (time.perf_counter() - t0) * 1000
    conn.execute("VACUUM ANALYZE orders")
    return build
