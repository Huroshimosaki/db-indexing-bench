"""Додатковий експеримент: чи лишається UPDATE статусу HOT-оновленням за різних індексів.

HOT (heap-only tuple) потребує вільного місця на тій самій сторінці. Після COPY сторінки
таблиці заповнені на 100 %, тож в основних базах HOT неможливий незалежно від індексів.
Тому експеримент виконується на копії бази з fillfactor = 90 (основні бази не змінюються).

    python src/hot_experiment.py            # копії shop_100k_ordered і shop_1m_ordered
Вихід: results/hot_updates.csv
"""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from common import connect, dbname  # noqa: E402
from configs import WRITES, apply_config  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
CONFIGS = ["base", "single", "partial", "btree_date", "brin"]
REPS = 11
ST = "SELECT n_tup_upd, n_tup_hot_upd FROM pg_stat_xact_user_tables WHERE relname = 'orders'"


def main():
    out = [["size", "fillfactor", "config", "rep", "exec_ms", "n_tup_upd", "n_tup_hot_upd", "hot_pct"]]
    for size in ("100k", "1m"):
        src, db = dbname(size, "ordered"), f"shop_{size}_ff90"
        with connect("postgres") as c:
            c.execute(f"DROP DATABASE IF EXISTS {db}")
            c.execute(f"CREATE DATABASE {db} TEMPLATE {src}")
        with connect(db) as c:
            c.execute("ALTER TABLE orders SET (fillfactor = 90)")
            c.execute("VACUUM FULL orders")
            for cfg in CONFIGS:
                apply_config(c, cfg)
                for rep in range(0, REPS + 1):
                    c.execute("BEGIN")
                    u0, h0 = c.execute(ST).fetchone()
                    p = c.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {WRITES['W2'][1]}").fetchone()[0][0]
                    u1, h1 = c.execute(ST).fetchone()
                    c.execute("ROLLBACK")
                    c.execute("VACUUM orders")
                    if rep:
                        upd, hot = u1 - u0, h1 - h0
                        out.append([size, 90, cfg, rep, round(p["Execution Time"], 3), upd, hot,
                                    round(hot / upd * 100, 1) if upd else 0])
                print(size, cfg, out[-1], flush=True)
        with connect("postgres") as c:
            c.execute(f"DROP DATABASE {db}")
    with open(os.path.join(RES, "hot_updates.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(out)


if __name__ == "__main__":
    t = time.perf_counter()
    main()
    print(f"{time.perf_counter() - t:.0f}s")
