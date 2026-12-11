"""Функціональні тести стенду: позитивні й негативні сценарії.
Результат — results/tests.csv (вхідні дані, очікуваний і фактичний результат, статус).
Запускати після generate.py і bench.py (T2 і T9 читають CSV вимірювань).

    python src/tests.py
"""
import csv
import os
import sys
from collections import defaultdict
from datetime import timedelta

import psycopg

sys.path.insert(0, os.path.dirname(__file__))
from common import DATE_FROM, LAYOUTS, SIZES, connect, dbname  # noqa: E402
from configs import CONFIGS, INDEXES, QUERIES, WRITES, apply_config  # noqa: E402
from generate import generate  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
rows_out = []


def record(tid, scenario, inp, expected, actual, ok):
    rows_out.append([tid, scenario, inp, expected, actual, "PASS" if ok else "FAIL"])
    print(f"{'PASS' if ok else 'FAIL'} {tid} {scenario}: {actual}")


def uses_index(conn, sql, idx):
    plan = "\n".join(r[0] for r in conn.execute(f"EXPLAIN {sql}").fetchall())
    return idx in plan


def reference(n):
    """Еталон, обчислений незалежно від СУБД — з масивів генератора."""
    d = generate(n)
    dates = [DATE_FROM + timedelta(seconds=int(s)) for s in d["secs"]]
    ids42 = sorted(i + 1 for i in range(n) if d["cust"][i] == 42)
    lo, hi = DATE_FROM.replace(year=2026, month=11), DATE_FROM.replace(year=2026, month=12)
    pending = sorted(i + 1 for i in range(n) if d["status"][i] == "pending" and lo <= dates[i] < hi)
    cancelled = sorted(i + 1 for i in range(n) if d["status"][i] == "cancelled" and lo <= dates[i] < hi)
    return ids42, pending, cancelled, len(d["item_order"])


def main():
    # T1 / T3 / T5 / T6 для кожного обсягу і розміщення
    for size, n in SIZES.items():
        ids42, pending, cancelled, n_items = reference(n)
        for layout in LAYOUTS:
            db = dbname(size, layout)
            with connect(db) as c:
                cnt = c.execute("SELECT count(*) FROM orders").fetchone()[0]
                items = c.execute("SELECT count(*) FROM order_items").fetchone()[0]
                record("T1", "Генерація даних: кількість рядків", f"{db}",
                       f"orders={n}, order_items={n_items}", f"orders={cnt}, order_items={items}",
                       cnt == n and items == n_items)
                bad = c.execute("""SELECT count(*) FROM orders o JOIN (
                       SELECT order_id, sum(quantity*unit_price) s FROM order_items GROUP BY 1) x
                       ON x.order_id = o.id WHERE x.s <> o.total""").fetchone()[0]
                record("T1a", "Узгодженість orders.total із позиціями", db, "0 розбіжностей",
                       f"{bad} розбіжностей", bad == 0)
                for cfg in ("base", "single", "composite"):
                    apply_config(c, cfg)
                    got = [r[0] for r in c.execute(QUERIES["Q1"][1]).fetchall()]
                    record("T3", "Рівність за customer_id = 42 (Q1)", f"{db}, {cfg}",
                           f"{len(ids42)} рядків, id={ids42}", f"{len(got)} рядків, id={sorted(got)}",
                           sorted(got) == ids42)
                for cfg in ("base", "partial"):
                    apply_config(c, cfg)
                    got = [r[0] for r in c.execute(QUERIES["Q3"][1]).fetchall()]
                    used = uses_index(c, QUERIES["Q3"][1], "orders_pending_idx")
                    record("T5", "Частковий індекс: pending за листопад 2026 (Q3)", f"{db}, {cfg}",
                           f"{len(pending)} рядків як в еталоні" + ("; план використовує orders_pending_idx" if cfg == "partial" else ""),
                           f"{len(got)} рядків; orders_pending_idx у плані: {used}",
                           sorted(got) == pending and (used or cfg == "base"))
                    got = [r[0] for r in c.execute(QUERIES["Q4"][1]).fetchall()]
                    used = uses_index(c, QUERIES["Q4"][1], "orders_pending_idx")
                    record("T6", "Інший статус (cancelled) без часткового індексу (Q4)", f"{db}, {cfg}",
                           f"{len(cancelled)} рядків; orders_pending_idx не використовується",
                           f"{len(got)} рядків; orders_pending_idx у плані: {used}",
                           sorted(got) == cancelled and not used)
                apply_config(c, "base")

    # T2: еквівалентність результатів у всіх конфігураціях і розміщеннях
    eq = defaultdict(set)
    with open(os.path.join(RES, "equivalence.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            eq[(r["size"], r["query"])].add((r["rows"], r["md5"]))
    for (size, q), s in sorted(eq.items()):
        record("T2", f"Однаковий запит у всіх конфігураціях ({q})",
               f"{size}: {len(CONFIGS)} конфігурацій x {len(LAYOUTS)} розміщення",
               "1 унікальний хеш результату", f"{len(s)} унікальних хешів; рядків={next(iter(s))[0]}", len(s) == 1)

    # T4, T7, T8 змінюють дані, тому виконуються на тимчасовій копії бази
    db = "shop_100k_test"
    with connect("postgres") as c:
        c.execute(f"DROP DATABASE IF EXISTS {db}")
        c.execute(f"CREATE DATABASE {db} TEMPLATE {dbname('100k', 'ordered')}")
    with connect(db) as c:
        # T4: межі діапазону дат — початок включено, кінець — ні
        for cfg in ("base", "btree_date", "brin"):
            apply_config(c, cfg)
            c.execute("BEGIN")
            base_cnt = c.execute(QUERIES["Q5"][1]).fetchone()[0]
            c.execute("""INSERT INTO orders VALUES (900000001, 1, '2026-11-01 00:00:00', 'paid', 10),
                                                   (900000002, 1, '2026-12-01 00:00:00', 'paid', 10),
                                                   (900000003, 1, '2026-10-31 23:59:59', 'paid', 10)""")
            new_cnt = c.execute(QUERIES["Q5"][1]).fetchone()[0]
            c.execute("ROLLBACK")
            record("T4", "Діапазон дат [2026-11-01; 2026-12-01) (Q5)",
                   f"{db}, {cfg}; +3 рядки: 01.11 00:00:00, 01.12 00:00:00, 31.10 23:59:59",
                   f"count = {base_cnt} + 1", f"count = {new_cnt}", new_cnt == base_cnt + 1)

        # T7: вставлення/оновлення — дані та індекси узгоджені (конфігурація all)
        apply_config(c, "all")
        c.execute("CREATE EXTENSION IF NOT EXISTS amcheck")
        c.execute("BEGIN")
        c.execute(WRITES["W1"][1])
        c.execute(WRITES["W2"][1])
        checks = []
        for q in ("Q1", "Q2", "Q3", "Q5"):
            idx_res = c.execute(QUERIES[q][1]).fetchall()
            c.execute("SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off; SET LOCAL enable_indexonlyscan = off")
            seq_res = c.execute(QUERIES[q][1]).fetchall()
            c.execute("SET LOCAL enable_indexscan = on; SET LOCAL enable_bitmapscan = on; SET LOCAL enable_indexonlyscan = on")
            checks.append(idx_res == seq_res)
        c.execute("COMMIT")
        amc = []
        for idx in [i for i in INDEXES if i != "orders_date_brin_idx"] + ["orders_pkey"]:
            c.execute("SELECT bt_index_check(%s::regclass, true)", (idx,))
            amc.append(idx)
        pend = c.execute("SELECT count(*) FROM orders WHERE status='pending' AND id IN (SELECT id FROM upd_ids)").fetchone()[0]
        record("T7", "Вставлення 10 000 + оновлення 2 000 рядків: узгодженість індексів",
               f"{db}, all; W1+W2 з фіксацією; Q1,Q2,Q3,Q5 через індекс і через Seq Scan; amcheck",
               "результати однакові; bt_index_check без помилок; оновлені рядки зникли з pending",
               f"збіг={all(checks)}; amcheck OK для {len(amc)} індексів; pending серед оновлених={pend}",
               all(checks) and pend == 0)
        # повернення до вихідного стану
        c.execute("DELETE FROM orders WHERE id IN (SELECT id FROM batch_orders)")
        c.execute("UPDATE orders SET status='pending' WHERE id IN (SELECT id FROM upd_ids)")
        apply_config(c, "base")

        # T8: негативні сценарії — обмеження відхиляють некоректні дані
        neg = [
            ("T8a", "Від'ємна сума замовлення", "INSERT INTO orders VALUES (900000010, 1, now(), 'paid', -1)", "CheckViolation"),
            ("T8b", "Недопустимий статус", "INSERT INTO orders VALUES (900000011, 1, now(), 'lost', 1)", "CheckViolation"),
            ("T8c", "Неіснуючий клієнт", "INSERT INTO orders VALUES (900000012, 99999999, now(), 'paid', 1)", "ForeignKeyViolation"),
            ("T8d", "Нульова кількість у позиції", "INSERT INTO order_items VALUES (1, 99, 1, 0, 10)", "CheckViolation"),
            ("T8e", "Від'ємна ціна товару", "UPDATE products SET price = -5 WHERE id = 1", "CheckViolation"),
            ("T8f", "Дублікат первинного ключа", "INSERT INTO orders VALUES (1, 1, now(), 'paid', 1)", "UniqueViolation"),
        ]
        for tid, name, sql, exp in neg:
            try:
                c.execute(sql)
                got = "прийнято"
            except psycopg.Error as e:
                got = type(e).__name__
            record(tid, f"Негативний: {name}", sql, f"помилка {exp}", got, got == exp)

    with connect("postgres") as c:
        c.execute(f"DROP DATABASE {db}")

    # T9: не менше 5 повторів кожного сценарію
    reps = defaultdict(int)
    for name in ("raw_reads.csv", "raw_writes.csv"):
        with open(os.path.join(RES, name), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                reps[(r["size"], r["layout"], r["config"], r.get("query") or r.get("scenario"))] += 1
    mn = min(reps.values())
    record("T9", "Повторення сценаріїв", f"{len(reps)} комбінацій обсяг x розміщення x конфігурація x сценарій",
           "не менше 5 вимірів у кожній", f"мінімум {mn}, максимум {max(reps.values())}", mn >= 5)

    with open(os.path.join(RES, "tests.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "scenario", "input", "expected", "actual", "status"])
        w.writerows(rows_out)
    fails = sum(r[-1] == "FAIL" for r in rows_out)
    print(f"\n{len(rows_out)} тестів, FAIL: {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
