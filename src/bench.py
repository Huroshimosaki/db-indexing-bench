"""Інструмент вимірювань: для кожної бази й конфігурації індексів виконує запити Q1–Q8
та сценарії запису W1–W2 (11 повторів за замовчуванням), збирає час, плани EXPLAIN (ANALYZE, BUFFERS), розміри індексів
і перевіряє еквівалентність результатів. Сирі дані — у results/*.csv, плани — у results/plans/.

Приклад:
    python src/bench.py                      # усі 4 бази, усі конфігурації, 11 повторів
    python src/bench.py --size 100k --reps 5 --configs base,brin
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from common import LAYOUTS, SIZES, connect, dbname  # noqa: E402
from configs import CONFIGS, INDEXES, QUERIES, WRITES, apply_config  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RES = os.path.join(ROOT, "results")
WARMUP = 2


def scan_nodes(plan):
    """Повертає перелік вузлів сканування плану: 'Index Scan(orders_customer_idx)' тощо."""
    out = []

    def walk(n):
        t = n["Node Type"]
        if "Scan" in t:
            label = t
            if n.get("Index Name"):
                label += f"({n['Index Name']})"
            elif n.get("Relation Name"):
                label += f"({n['Relation Name']})"
            out.append(label)
        for ch in n.get("Plans", []):
            walk(ch)
    walk(plan)
    return out


def explain_json(conn, sql, wal=False):
    # TIMING OFF: загальний Execution Time і буфери без накладних витрат на хронометраж кожного вузла
    opts = "ANALYZE, BUFFERS, TIMING OFF, " + ("WAL, FORMAT JSON" if wal else "FORMAT JSON")
    return conn.execute(f"EXPLAIN ({opts}) {sql}").fetchone()[0][0]


def result_hash(conn, sql):
    rows = conn.execute(sql).fetchall()
    h = hashlib.md5()
    for r in rows:
        h.update(repr(tuple(str(x) for x in r)).encode())
    return len(rows), h.hexdigest()


def writer(name, header):
    path = os.path.join(RES, name)
    new = not os.path.exists(path)
    f = open(path, "a", newline="", encoding="utf-8")
    w = csv.writer(f)
    if new:
        w.writerow(header)
    return f, w


def env_info(conn):
    keys = ["server_version", "shared_buffers", "autovacuum", "work_mem", "effective_cache_size", "jit",
            "max_parallel_workers_per_gather", "random_page_cost"]
    info = {k: conn.execute(f"SHOW {k}").fetchone()[0] for k in keys}
    info["python"] = platform.python_version()
    info["os"] = platform.platform()
    info["cpu_count"] = os.cpu_count()
    try:
        with open("/proc/cpuinfo") as f:
            info["cpu"] = next(line.split(":", 1)[1].strip() for line in f if line.startswith("model name"))
        with open("/proc/meminfo") as f:
            info["ram_gb"] = round(int(f.readline().split()[1]) / 1024 / 1024, 1)
    except (OSError, StopIteration):
        pass
    return info


def run(sizes, layouts, configs, reps):
    os.makedirs(os.path.join(RES, "plans"), exist_ok=True)
    fr, wr = writer("raw_reads.csv", ["size", "layout", "config", "query", "rep", "exec_ms", "planning_ms",
                                      "wall_ms", "shared_hit", "shared_read", "rows", "scan_nodes"])
    fw, ww = writer("raw_writes.csv", ["size", "layout", "config", "scenario", "rep", "exec_ms", "wall_ms",
                                       "shared_hit", "shared_read", "shared_dirtied", "wal_bytes", "rows",
                                       "n_tup_upd", "n_tup_hot_upd"])
    fs, ws = writer("index_sizes.csv", ["size", "layout", "config", "index", "bytes", "build_ms",
                                        "table_bytes"])
    fe, we = writer("equivalence.csv", ["size", "layout", "config", "query", "rows", "md5"])
    with connect("postgres") as c:
        if c.execute("SHOW autovacuum").fetchone()[0] != "off":
            print("УВАГА: autovacuum увімкнено, фонове очищення може спотворити час запису", flush=True)
        json.dump(env_info(c), open(os.path.join(RES, "environment.json"), "w"), ensure_ascii=False, indent=2)

    for size in sizes:
        for layout in layouts:
            db = dbname(size, layout)
            with connect(db) as conn:
                conn.execute("SET jit = off")
                for cfg in configs:
                    t0 = time.perf_counter()
                    build = apply_config(conn, cfg)
                    tbl = conn.execute("SELECT pg_relation_size('orders')").fetchone()[0]
                    for idx in CONFIGS[cfg]:
                        b = conn.execute("SELECT pg_relation_size(%s)", (idx,)).fetchone()[0]
                        ws.writerow([size, layout, cfg, idx, b, round(build[idx], 1), tbl])
                    pk = conn.execute("SELECT pg_relation_size('orders_pkey')").fetchone()[0]
                    ws.writerow([size, layout, cfg, "orders_pkey", pk, "", tbl])
                    fs.flush()

                    pdir = os.path.join(RES, "plans", f"{size}_{layout}", cfg)
                    os.makedirs(pdir, exist_ok=True)
                    for q, (_, sql) in QUERIES.items():
                        n, md5 = result_hash(conn, sql)          # прогрів 1 + перевірка результату
                        we.writerow([size, layout, cfg, q, n, md5])
                        for _ in range(WARMUP - 1):
                            conn.execute(sql).fetchall()
                        txt = conn.execute(f"EXPLAIN (ANALYZE, BUFFERS) {sql}").fetchall()
                        with open(os.path.join(pdir, f"{q}.txt"), "w", encoding="utf-8") as f:
                            f.write(f"-- {db}, config={cfg}\n{sql};\n\n" + "\n".join(r[0] for r in txt) + "\n")
                        for rep in range(1, reps + 1):
                            t1 = time.perf_counter()
                            rows = conn.execute(sql).fetchall()
                            wall = (time.perf_counter() - t1) * 1000
                            p = explain_json(conn, sql)
                            plan = p["Plan"]
                            wr.writerow([size, layout, cfg, q, rep, round(p["Execution Time"], 3),
                                         round(p["Planning Time"], 3), round(wall, 3),
                                         plan.get("Shared Hit Blocks", 0), plan.get("Shared Read Blocks", 0),
                                         len(rows), " | ".join(scan_nodes(plan))])
                    fr.flush()
                    fe.flush()

                    print(f"{db} {cfg} (читання): {time.perf_counter() - t0:.1f}s", flush=True)

                # Запис: конфігурації чергуються по колу в кожному повторі (rep 0 — прогрів),
                # щоб повільний дрейф продуктивності ВМ не потрапляв в одну конфігурацію.
                st = "SELECT n_tup_upd, n_tup_hot_upd FROM pg_stat_xact_user_tables WHERE relname = 'orders'"
                t0 = time.perf_counter()
                for rep in range(0, reps + 1):
                    for cfg in configs:
                        apply_config(conn, cfg)
                        for w, (_, sql) in WRITES.items():
                            conn.execute("CHECKPOINT")           # однаковий стан: перша зміна сторінки -> повний образ у WAL
                            conn.execute("BEGIN")
                            upd0, hot0 = conn.execute(st).fetchone()
                            t1 = time.perf_counter()
                            p = explain_json(conn, sql, wal=True)
                            wall = (time.perf_counter() - t1) * 1000
                            # лічильники поточної транзакції: скільки оновлень пройшли як HOT
                            upd, hot = conn.execute(st).fetchone()
                            upd, hot = upd - upd0, hot - hot0
                            conn.execute("ROLLBACK")             # відновлення початкового стану
                            conn.execute("VACUUM orders")
                            if rep == 0:
                                continue
                            plan = p["Plan"]
                            ww.writerow([size, layout, cfg, w, rep, round(p["Execution Time"], 3), round(wall, 3),
                                         plan.get("Shared Hit Blocks", 0), plan.get("Shared Read Blocks", 0),
                                         plan.get("Shared Dirtied Blocks", 0), plan.get("WAL Bytes", 0),
                                         plan["Plans"][0].get("Actual Rows", 0), upd, hot])
                    fw.flush()
                print(f"{db} (запис): {time.perf_counter() - t0:.1f}s", flush=True)
                apply_config(conn, "base")
    for f in (fr, fw, fs, fe):
        f.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="all")
    ap.add_argument("--layout", default="all")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--reps", type=int, default=11)
    ap.add_argument("--fresh", action="store_true", help="видалити попередні CSV")
    a = ap.parse_args()
    if a.reps < 5:
        sys.exit("потрібно щонайменше 5 повторів")
    if a.fresh:
        for n in ("raw_reads.csv", "raw_writes.csv", "index_sizes.csv", "equivalence.csv"):
            p = os.path.join(RES, n)
            if os.path.exists(p):
                os.remove(p)
    sizes = list(SIZES) if a.size == "all" else a.size.split(",")
    layouts = list(LAYOUTS) if a.layout == "all" else a.layout.split(",")
    run(sizes, layouts, a.configs.split(","), a.reps)


if __name__ == "__main__":
    main()
