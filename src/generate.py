"""Генератор відтворюваних тестових даних (фіксований seed) і завантаження в PostgreSQL.

Приклад:
    python src/generate.py --size 100k --layout ordered
    python src/generate.py --all          # чотири бази: 100k/1m x ordered/shuffled

Логічний вміст баз ordered і shuffled однаковий (ті самі id, дати, суми).
Відрізняється лише фізичний порядок рядків у таблиці orders:
  ordered  — рядки записано за зростанням created_at (як у реальному магазині),
  shuffled — ті самі рядки у випадковому порядку (кореляція дати з розміщенням ≈ 0).
"""
import argparse
import io
import os
import sys
import time
from datetime import timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from common import (BATCH_ROWS, DATE_FROM, DATE_TO, ITEMS_PER_ORDER, LAYOUTS, N_PRODUCTS,  # noqa: E402
                    ORDERS_PER_CUSTOMER, QTY, SEED, SIZES, STATUS_P, UPDATE_ROWS, connect, dbname)

SCHEMA = os.path.join(os.path.dirname(__file__), "..", "sql", "schema.sql")
CITIES = ["Львів", "Київ", "Харків", "Одеса", "Дніпро", "Вінниця", "Тернопіль", "Луцьк", "Рівне", "Ужгород"]
CATEGORIES = ["Електроніка", "Одяг", "Книги", "Дім", "Спорт", "Краса", "Іграшки", "Продукти"]


def ts_str(base, secs):
    return [(base + timedelta(seconds=int(s))).isoformat(sep=" ") for s in secs]


def generate(n_orders: int):
    """Повертає словник масивів для всіх таблиць. Детермінований для заданого n_orders."""
    rng = np.random.default_rng(SEED)
    n_cust = n_orders // ORDERS_PER_CUSTOMER
    span = int((DATE_TO - DATE_FROM).total_seconds())

    # products
    prices = np.round(rng.uniform(5, 2000, N_PRODUCTS), 2)
    prod_cat = rng.integers(0, len(CATEGORIES), N_PRODUCTS)

    # customers
    cust_city = rng.integers(0, len(CITIES), n_cust)
    cust_reg = rng.integers(0, span, n_cust)

    # orders: дати рівномірно у [DATE_FROM, DATE_TO); id призначаються за зростанням дати
    secs = np.sort(rng.integers(0, span, n_orders))
    cust = rng.integers(1, n_cust + 1, n_orders)          # рівномірний розподіл клієнтів
    statuses = np.array(list(STATUS_P))
    status = rng.choice(statuses, n_orders, p=list(STATUS_P.values()))

    # order_items
    n_items = rng.integers(ITEMS_PER_ORDER[0], ITEMS_PER_ORDER[1] + 1, n_orders)
    total_items = int(n_items.sum())
    item_order = np.repeat(np.arange(1, n_orders + 1), n_items)
    starts = np.cumsum(n_items) - n_items
    line_no = np.arange(total_items) - np.repeat(starts, n_items) + 1
    item_prod = rng.integers(1, N_PRODUCTS + 1, total_items)
    item_qty = rng.integers(QTY[0], QTY[1] + 1, total_items)
    cents = np.round(prices * 100).astype(np.int64)
    item_cents = cents[item_prod - 1]
    order_total_cents = np.bincount(item_order - 1, weights=item_cents * item_qty, minlength=n_orders).astype(np.int64)

    # фізичний порядок для варіанта shuffled (власний потік, щоб не впливати на дані)
    perm = np.random.default_rng(SEED + 1).permutation(n_orders)

    # W1: партія нових замовлень (після DATE_TO, протягом 7 днів)
    brng = np.random.default_rng(SEED + 2)
    b_secs = np.sort(brng.integers(0, 7 * 86400, BATCH_ROWS))
    b_cust = brng.integers(1, n_cust + 1, BATCH_ROWS)
    b_status = brng.choice(statuses, BATCH_ROWS, p=list(STATUS_P.values()))
    b_total = brng.integers(500, 500_000, BATCH_ROWS)
    # W2: замовлення pending, яким змінюватимемо статус
    pending_ids = np.flatnonzero(status == "pending") + 1
    upd_ids = np.sort(brng.choice(pending_ids, min(UPDATE_ROWS, len(pending_ids)), replace=False))

    return dict(n_cust=n_cust, prices=prices, prod_cat=prod_cat, cust_city=cust_city, cust_reg=cust_reg,
                secs=secs, cust=cust, status=status, total=order_total_cents, perm=perm,
                item_order=item_order, line_no=line_no, item_prod=item_prod, item_qty=item_qty,
                item_cents=item_cents, b_secs=b_secs, b_cust=b_cust, b_status=b_status, b_total=b_total,
                upd_ids=upd_ids)


def cents(v):
    return f"{v // 100}.{v % 100:02d}"


def copy_rows(cur, sql, lines):
    buf = io.StringIO()
    buf.writelines(lines)
    with cur.copy(sql) as cp:
        cp.write(buf.getvalue())


def load(size: str, layout: str, d=None):
    n = SIZES[size]
    d = d or generate(n)
    db = dbname(size, layout)
    with connect("postgres") as c:
        c.execute(f"DROP DATABASE IF EXISTS {db}")
        c.execute(f"CREATE DATABASE {db}")
    t0 = time.perf_counter()
    with connect(db, autocommit=False) as c, c.cursor() as cur:
        cur.execute(open(SCHEMA, encoding="utf-8").read())
        copy_rows(cur, "COPY products (id, sku, name, category, price) FROM STDIN",
                  (f"{i+1}\tSKU-{i+1:06d}\tТовар {i+1}\t{CATEGORIES[d['prod_cat'][i]]}\t{d['prices'][i]:.2f}\n"
                   for i in range(N_PRODUCTS)))
        reg = ts_str(DATE_FROM, d["cust_reg"])
        copy_rows(cur, "COPY customers (id, full_name, email, city, created_at) FROM STDIN",
                  (f"{i+1}\tКлієнт {i+1}\tclient{i+1}@example.com\t{CITIES[d['cust_city'][i]]}\t{reg[i]}\n"
                   for i in range(d["n_cust"])))
        dates = ts_str(DATE_FROM, d["secs"])
        order_idx = range(n) if layout == "ordered" else d["perm"]
        copy_rows(cur, "COPY orders (id, customer_id, created_at, status, total) FROM STDIN",
                  (f"{i+1}\t{d['cust'][i]}\t{dates[i]}\t{d['status'][i]}\t{cents(int(d['total'][i]))}\n"
                   for i in order_idx))
        copy_rows(cur, "COPY order_items (order_id, line_no, product_id, quantity, unit_price) FROM STDIN",
                  (f"{o}\t{ln}\t{p}\t{q}\t{cents(int(pc))}\n" for o, ln, p, q, pc in
                   zip(d["item_order"], d["line_no"], d["item_prod"], d["item_qty"], d["item_cents"])))
        # службові таблиці для сценаріїв запису (без індексів)
        cur.execute("CREATE TABLE batch_orders (LIKE orders)")
        bdates = ts_str(DATE_TO, d["b_secs"])
        copy_rows(cur, "COPY batch_orders FROM STDIN",
                  (f"{n+i+1}\t{d['b_cust'][i]}\t{bdates[i]}\t{d['b_status'][i]}\t{cents(int(d['b_total'][i]))}\n"
                   for i in range(BATCH_ROWS)))
        cur.execute("CREATE TABLE upd_ids (id bigint PRIMARY KEY)")
        copy_rows(cur, "COPY upd_ids FROM STDIN", (f"{i}\n" for i in d["upd_ids"]))
        c.commit()
    with connect(db) as c:
        c.execute("VACUUM ANALYZE")
        corr = c.execute("SELECT correlation FROM pg_stats WHERE tablename='orders' AND attname='created_at'").fetchone()[0]
        cnt = c.execute("SELECT count(*) FROM orders").fetchone()[0]
    print(f"{db}: orders={cnt}, items={len(d['item_order'])}, customers={d['n_cust']}, "
          f"corr(created_at)={corr:.4f}, {time.perf_counter() - t0:.1f}s")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", choices=SIZES)
    ap.add_argument("--layout", choices=LAYOUTS)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    sizes = list(SIZES) if a.all or not a.size else [a.size]
    layouts = list(LAYOUTS) if a.all or not a.layout else [a.layout]
    for s in sizes:
        d = generate(SIZES[s])
        for lay in layouts:
            load(s, lay, d)


if __name__ == "__main__":
    main()
