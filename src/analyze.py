"""Обробка сирих CSV: медіани, прискорення, накладні витрати на запис, графіки (світла тема).

    python src/analyze.py
Вихід: results/summary_*.csv, results/SUMMARY.md, results/charts/*.png
"""
import csv
import os
import statistics
import sys
from collections import Counter, defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from configs import CONFIGS, QUERIES, WRITES  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
CH = os.path.join(RES, "charts")
CFG = list(CONFIGS)
COLORS = {"base": "#7f7f7f", "single": "#1f77b4", "composite": "#2ca02c", "partial": "#9467bd",
          "btree_date": "#ff7f0e", "brin": "#d62728", "all": "#8c564b"}
SIZE_LABEL = {"100k": "100 000", "1m": "1 000 000"}
LAYOUT_LABEL = {"ordered": "дати впорядковані", "shuffled": "дати перемішані"}

plt.rcParams.update({"font.family": "DejaVu Sans", "figure.facecolor": "white", "axes.facecolor": "white", "font.size": 10,
                     "axes.grid": True, "axes.axisbelow": True, "grid.color": "#e5e5e5", "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.dpi": 160, "savefig.bbox": "tight"})


def read(name):
    with open(os.path.join(RES, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def med(xs):
    return statistics.median(xs)


def summarize():
    g = defaultdict(list)
    for r in read("raw_reads.csv"):
        g[(r["size"], r["layout"], r["config"], r["query"])].append(r)
    reads = {}
    for k, rs in g.items():
        ex = [float(r["exec_ms"]) for r in rs]
        reads[k] = dict(n=len(ex), exec_med=med(ex), exec_min=min(ex), exec_max=max(ex),
                        exec_sd=statistics.stdev(ex), wall_med=med([float(r["wall_ms"]) for r in rs]),
                        plan_med=med([float(r["planning_ms"]) for r in rs]),
                        buffers=med([int(r["shared_hit"]) + int(r["shared_read"]) for r in rs]),
                        rows=rs[0]["rows"], plan=Counter(r["scan_nodes"] for r in rs).most_common(1)[0][0])
    for (s, l, c, q), v in reads.items():
        v["speedup"] = reads[(s, l, "base", q)]["exec_med"] / v["exec_med"]

    g = defaultdict(list)
    for r in read("raw_writes.csv"):
        g[(r["size"], r["layout"], r["config"], r["scenario"])].append(r)
    writes = {}
    for k, rs in g.items():
        ex = [float(r["exec_ms"]) for r in rs]
        writes[k] = dict(n=len(ex), exec_med=med(ex), exec_min=min(ex), exec_max=max(ex),
                         wal_med=med([int(r["wal_bytes"]) for r in rs]),
                         dirtied=med([int(r["shared_dirtied"]) for r in rs]),
                         hit=med([int(r["shared_hit"]) + int(r["shared_read"]) for r in rs]))
    for (s, l, c, w), v in writes.items():
        b = writes[(s, l, "base", w)]
        v["overhead_pct"] = (v["exec_med"] / b["exec_med"] - 1) * 100
        v["wal_ratio"] = v["wal_med"] / b["wal_med"]

    sizes = {}
    for r in read("index_sizes.csv"):
        sizes[(r["size"], r["layout"], r["config"], r["index"])] = (int(r["bytes"]), r["build_ms"], int(r["table_bytes"]))
    return reads, writes, sizes


def write_csvs(reads, writes, sizes):
    with open(os.path.join(RES, "summary_reads.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["size", "layout", "config", "query", "n", "exec_median_ms", "exec_min_ms", "exec_max_ms",
                    "exec_stdev_ms", "wall_median_ms", "planning_median_ms", "buffers_median", "rows",
                    "speedup_vs_base", "plan_scan_nodes"])
        for k in sorted(reads, key=lambda k: (k[0], k[1], k[3], CFG.index(k[2]))):
            v = reads[k]
            w.writerow([*k, v["n"], f"{v['exec_med']:.3f}", f"{v['exec_min']:.3f}", f"{v['exec_max']:.3f}",
                        f"{v['exec_sd']:.3f}", f"{v['wall_med']:.3f}", f"{v['plan_med']:.3f}", int(v["buffers"]),
                        v["rows"], f"{v['speedup']:.2f}", v["plan"]])
    with open(os.path.join(RES, "summary_writes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["size", "layout", "config", "scenario", "n", "exec_median_ms", "exec_min_ms", "exec_max_ms",
                    "overhead_vs_base_pct", "wal_bytes_median", "wal_ratio_vs_base", "buffers_dirtied_median"])
        for k in sorted(writes, key=lambda k: (k[0], k[1], k[3], CFG.index(k[2]))):
            v = writes[k]
            w.writerow([*k, v["n"], f"{v['exec_med']:.2f}", f"{v['exec_min']:.2f}", f"{v['exec_max']:.2f}",
                        f"{v['overhead_pct']:.1f}", int(v["wal_med"]), f"{v['wal_ratio']:.2f}", int(v["dirtied"])])
    with open(os.path.join(RES, "summary_index_sizes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["size", "layout", "index", "bytes", "mb", "pct_of_table", "build_ms"])
        seen = set()
        for (s, l, c, i), (b, ms, t) in sorted(sizes.items()):
            if c == "all" or (i == "orders_pkey" and c != "base") or (s, l, i) in seen:
                continue
            seen.add((s, l, i))
            w.writerow([s, l, i, b, f"{b / 2**20:.3f}", f"{b / t * 100:.2f}", ms])


def fmt_ms(x):
    return f"{x:.3f}" if x < 1 else f"{x:.2f}" if x < 100 else f"{x:.0f}"


def chart_reads(reads, size, layout):
    qs = list(QUERIES)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    wbar = 0.8 / len(CFG)
    for i, c in enumerate(CFG):
        vals = [reads[(size, layout, c, q)]["exec_med"] for q in qs]
        ax.bar(np.arange(len(qs)) + (i - len(CFG) / 2 + 0.5) * wbar, vals, wbar, label=c, color=COLORS[c])
    ax.set_yscale("log")
    ax.set_xticks(range(len(qs)), qs)
    ax.set_ylabel("Медіана часу виконання, мс (лог. шкала)")
    ax.set_title(f"Час виконання запитів Q1–Q8: {SIZE_LABEL[size]} рядків orders, {LAYOUT_LABEL[layout]}")
    ax.legend(ncol=7, loc="upper center", bbox_to_anchor=(0.5, -0.08), frameon=False)
    fig.savefig(os.path.join(CH, f"reads_{size}_{layout}.png"))
    plt.close(fig)


def chart_heatmap(reads, size, layout):
    qs = list(QUERIES)
    cfgs = CFG[1:]
    m = np.array([[reads[(size, layout, c, q)]["speedup"] for q in qs] for c in cfgs])
    fig, ax = plt.subplots(figsize=(9, 4))
    im = ax.imshow(np.log10(m), cmap="RdYlGn", vmin=-1.5, vmax=1.5, aspect="auto")
    ax.grid(False)
    ax.set_xticks(range(len(qs)), qs)
    ax.set_yticks(range(len(cfgs)), cfgs)
    for i in range(len(cfgs)):
        for j in range(len(qs)):
            v = m[i, j]
            ax.text(j, i, f"{v:.1f}×" if v < 100 else f"{v:.0f}×", ha="center", va="center", fontsize=9,
                    color="white" if abs(np.log10(v)) > 1.0 else "black")
    ax.set_title(f"Прискорення відносно base (час base / час конфігурації): {SIZE_LABEL[size]}, {LAYOUT_LABEL[layout]}")
    cb = fig.colorbar(im, ax=ax, ticks=[-1, 0, 1])
    cb.ax.set_yticklabels(["0,1× (гірше)", "1×", "10× (краще)"])
    fig.savefig(os.path.join(CH, f"speedup_{size}_{layout}.png"))
    plt.close(fig)


def chart_sizes(sizes):
    idx = ["orders_pkey", "orders_customer_idx", "orders_customer_date_idx", "orders_pending_idx",
           "orders_date_btree_idx", "orders_date_brin_idx"]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for k, (s, col) in enumerate([("100k", "#9ecae1"), ("1m", "#3182bd")]):
        vals = []
        for i in idx:
            cfg = next(c for c in CFG if i in CONFIGS[c]) if i != "orders_pkey" else "base"
            vals.append(sizes[(s, "ordered", cfg, i)][0] / 1024)
        bars = ax.bar(np.arange(len(idx)) + (k - 0.5) * 0.4, vals, 0.4, label=f"{SIZE_LABEL[s]} рядків", color=col)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v * 1.1, f"{v:,.0f}".replace(",", " "), ha="center", fontsize=8)
    ax.set_yscale("log")
    ax.set_xticks(range(len(idx)), [i.replace("orders_", "") for i in idx], rotation=15)
    ax.set_ylabel("Розмір, КБ (лог. шкала)")
    ax.set_title("Розмір індексів таблиці orders (pg_relation_size)")
    ax.legend(frameon=False)
    fig.savefig(os.path.join(CH, "index_sizes.png"))
    plt.close(fig)


def chart_writes(writes, size, layout):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, w in zip(axes, WRITES):
        vals = [writes[(size, layout, c, w)]["exec_med"] for c in CFG]
        bars = ax.bar(CFG, vals, color=[COLORS[c] for c in CFG])
        for b, c in zip(bars, CFG):
            o = writes[(size, layout, c, w)]["overhead_pct"]
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{o:+.0f}%" if c != "base" else "",
                    ha="center", va="bottom", fontsize=8)
        ax.set_title(f"{w}: {WRITES[w][0]}", fontsize=10)
        ax.set_ylabel("Медіана часу, мс")
        ax.tick_params(axis="x", rotation=30)
    fig.suptitle(f"Витрати на запис: {SIZE_LABEL[size]} рядків, {LAYOUT_LABEL[layout]} (підпис — приріст до base)")
    fig.savefig(os.path.join(CH, f"writes_{size}_{layout}.png"))
    plt.close(fig)


def chart_wal(writes, size, layout):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, w in zip(axes, WRITES):
        vals = [writes[(size, layout, c, w)]["wal_med"] / 2**20 for c in CFG]
        bars = ax.bar(CFG, vals, color=[COLORS[c] for c in CFG])
        for b, c in zip(bars, CFG):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{writes[(size, layout, c, w)]['wal_ratio']:.1f}×",
                    ha="center", va="bottom", fontsize=8)
        ax.set_title(f"{w}: {WRITES[w][0]}", fontsize=10)
        ax.set_ylabel("Обсяг WAL, МБ")
        ax.tick_params(axis="x", rotation=30)
    fig.suptitle(f"Обсяг журналу WAL при записі: {SIZE_LABEL[size]} рядків, {LAYOUT_LABEL[layout]} (підпис — у разах до base)")
    fig.savefig(os.path.join(CH, f"wal_{size}_{layout}.png"))
    plt.close(fig)


def chart_brin_layout(reads, size):
    qs = ["Q5", "Q6", "Q7", "Q8"]
    cfgs = ["base", "btree_date", "brin"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, lay in zip(axes, ["ordered", "shuffled"]):
        for i, c in enumerate(cfgs):
            vals = [reads[(size, lay, c, q)]["exec_med"] for q in qs]
            ax.bar(np.arange(len(qs)) + (i - 1) * 0.27, vals, 0.27, label=c, color=COLORS[c])
        ax.set_xticks(range(len(qs)), qs)
        ax.set_title(LAYOUT_LABEL[lay].capitalize())
        ax.set_yscale("log")
    axes[0].set_ylabel("Медіана часу, мс (лог. шкала)")
    axes[0].legend(frameon=False)
    fig.suptitle(f"Вплив фізичного порядку рядків на BRIN і B-tree за датою ({SIZE_LABEL[size]} рядків)")
    fig.savefig(os.path.join(CH, f"brin_layout_{size}.png"))
    plt.close(fig)


def chart_scaling(reads, layout):
    qs = list(QUERIES)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for k, (s, c, col, ls) in enumerate([("100k", "base", "#7f7f7f", "--"), ("1m", "base", "#7f7f7f", "-"),
                                         ("100k", "best", "#2ca02c", "--"), ("1m", "best", "#2ca02c", "-")]):
        vals = []
        for q in qs:
            if c == "base":
                vals.append(reads[(s, layout, "base", q)]["exec_med"])
            else:
                vals.append(min(reads[(s, layout, x, q)]["exec_med"] for x in CFG if x != "all"))
        ax.plot(qs, vals, ls, marker="o", color=col, label=f"{'base' if c == 'base' else 'найкраща конфігурація'}, {SIZE_LABEL[s]}")
    ax.set_yscale("log")
    ax.set_ylabel("Медіана часу, мс (лог. шкала)")
    ax.set_title(f"Масштабування 100 000 → 1 000 000 рядків ({LAYOUT_LABEL[layout]})")
    ax.legend(frameon=False)
    fig.savefig(os.path.join(CH, f"scaling_{layout}.png"))
    plt.close(fig)


def summary_md(reads, writes, sizes):
    L = ["# Зведення результатів вимірювань", "",
         f"Значення — медіана {next(iter(reads.values()))['n']} повторів `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)` "
         "(Execution Time, мс) після прогріву. "
         "Прискорення = час base / час конфігурації (>1 — швидше, <1 — повільніше). "
         "Сирі дані: `raw_*.csv`; зведення: `summary_*.csv`; плани: `plans/`.", ""]
    for s in ("100k", "1m"):
        for l in ("ordered", "shuffled"):
            L += [f"## Читання: {SIZE_LABEL[s]} рядків, {LAYOUT_LABEL[l]}", "",
                  "| Запит | " + " | ".join(CFG) + " |", "|---|" + "---:|" * len(CFG)]
            for q in QUERIES:
                cells = []
                for c in CFG:
                    v = reads[(s, l, c, q)]
                    cells.append(fmt_ms(v["exec_med"]) + ("" if c == "base" else f" ({v['speedup']:.1f}×)"))
                L.append(f"| {q} | " + " | ".join(cells) + " |")
            L += ["", "Плани (вузли сканування, найчастіший варіант):", ""]
            for q in QUERIES:
                L.append(f"- **{q}**: " + "; ".join(f"{c}: `{reads[(s, l, c, q)]['plan']}`" for c in CFG if c != "all"))
            L.append("")
    L += ["## Запис (медіана, мс; у дужках — приріст до base; WAL — у разах до base)", ""]
    for s in ("100k", "1m"):
        for l in ("ordered", "shuffled"):
            L += [f"### {SIZE_LABEL[s]}, {LAYOUT_LABEL[l]}", "", "| Сценарій | " + " | ".join(CFG) + " |",
                  "|---|" + "---:|" * len(CFG)]
            for w in WRITES:
                cells = [f"{writes[(s, l, c, w)]['exec_med']:.1f}" + ("" if c == "base" else
                         f" ({writes[(s, l, c, w)]['overhead_pct']:+.0f}%, WAL {writes[(s, l, c, w)]['wal_ratio']:.1f}×)")
                         for c in CFG]
                L.append(f"| {w} | " + " | ".join(cells) + " |")
            L.append("")
    L += ["## Розміри індексів (дати впорядковані)", "", "| Індекс | 100 000 | 1 000 000 | % від таблиці (1M) | Побудова 1M, мс |",
          "|---|---:|---:|---:|---:|"]
    for i in ["orders_pkey", "orders_customer_idx", "orders_customer_date_idx", "orders_pending_idx",
              "orders_date_btree_idx", "orders_date_brin_idx"]:
        cfg = "base" if i == "orders_pkey" else next(c for c in CFG if i in CONFIGS[c] and c != "all")
        a, b = sizes[("100k", "ordered", cfg, i)], sizes[("1m", "ordered", cfg, i)]
        L.append(f"| {i} | {a[0] / 1024:,.0f} КБ | {b[0] / 1024:,.0f} КБ | {b[0] / b[2] * 100:.2f} | {b[1] or '—'} |".replace(",", " "))
    t = sizes[("1m", "ordered", "base", "orders_pkey")][2]
    L += ["", f"Розмір таблиці orders (heap): 100 000 — {sizes[('100k', 'ordered', 'base', 'orders_pkey')][2] / 2**20:.1f} МБ, "
          f"1 000 000 — {t / 2**20:.1f} МБ.", ""]
    hp = os.path.join(RES, "hot_updates.csv")
    if os.path.exists(hp):
        g = defaultdict(list)
        for r in read("hot_updates.csv"):
            g[(r["size"], r["config"])].append(r)
        L += ["## HOT-оновлення статусу (W2, fillfactor = 90, копія бази ordered)", "",
              "| Обсяг | Конфігурація | Оновлено рядків | З них HOT | Частка HOT | Медіана часу, мс |", "|---|---|---:|---:|---:|---:|"]
        for (sz, c), rs in g.items():
            L.append(f"| {SIZE_LABEL[sz]} | {c} | {rs[0]['n_tup_upd']} | {rs[0]['n_tup_hot_upd']} | {rs[0]['hot_pct']} % | "
                     f"{med([float(r['exec_ms']) for r in rs]):.2f} |")
        L.append("")
    with open(os.path.join(RES, "SUMMARY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    os.makedirs(CH, exist_ok=True)
    reads, writes, sizes = summarize()
    write_csvs(reads, writes, sizes)
    for s in ("100k", "1m"):
        for l in ("ordered", "shuffled"):
            chart_reads(reads, s, l)
            chart_heatmap(reads, s, l)
            chart_writes(writes, s, l)
            chart_wal(writes, s, l)
        chart_brin_layout(reads, s)
    for l in ("ordered", "shuffled"):
        chart_scaling(reads, l)
    chart_sizes(sizes)
    summary_md(reads, writes, sizes)
    print("OK:", sorted(os.listdir(CH)))


if __name__ == "__main__":
    main()
