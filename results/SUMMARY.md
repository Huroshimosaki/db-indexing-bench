# Зведення результатів вимірювань

Значення — медіана 11 повторів `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)` (Execution Time, мс) після прогріву. Прискорення = час base / час конфігурації (>1 — швидше, <1 — повільніше). Сирі дані: `raw_*.csv`; зведення: `summary_*.csv`; плани: `plans/`.

## Читання: 100 000 рядків, дати впорядковані

| Запит | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 3.92 | 0.014 (279.6×) | 0.029 (135.0×) | 4.00 (1.0×) | 3.58 (1.1×) | 3.64 (1.1×) | 0.014 (279.6×) |
| Q2 | 4.31 | 0.014 (307.7×) | 0.032 (134.6×) | 4.45 (1.0×) | 3.59 (1.2×) | 4.25 (1.0×) | 0.010 (430.8×) |
| Q3 | 6.55 | 4.39 (1.5×) | 6.14 (1.1×) | 0.108 (60.7×) | 0.388 (16.9×) | 1.59 (4.1×) | 0.051 (128.5×) |
| Q4 | 4.28 | 4.33 (1.0×) | 4.25 (1.0×) | 4.55 (0.9×) | 0.676 (6.3×) | 1.02 (4.2×) | 0.417 (10.3×) |
| Q5 | 4.46 | 7.11 (0.6×) | 3.95 (1.1×) | 4.46 (1.0×) | 0.620 (7.2×) | 1.90 (2.3×) | 0.594 (7.5×) |
| Q6 | 7.13 | 3.81 (1.9×) | 5.79 (1.2×) | 3.85 (1.8×) | 0.148 (48.2×) | 0.163 (43.7×) | 0.147 (48.5×) |
| Q7 | 16.18 | 17.31 (0.9×) | 17.27 (0.9×) | 16.02 (1.0×) | 22.86 (0.7×) | 15.41 (1.0×) | 14.79 (1.1×) |
| Q8 | 30.61 | 29.74 (1.0×) | 30.26 (1.0×) | 43.47 (0.7×) | 24.70 (1.2×) | 24.34 (1.3×) | 24.71 (1.2×) |

Плани (вузли сканування, найчастіший варіант):

- **Q1**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q2**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q3**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Index Scan(orders_pending_idx)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q4**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q5**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q6**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q7**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q8**: base: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; single: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; composite: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; partial: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; btree_date: `Seq Scan(order_items) | Index Scan(orders_date_btree_idx) | Seq Scan(products)`; brin: `Seq Scan(order_items) | Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx) | Seq Scan(products)`

## Читання: 100 000 рядків, дати перемішані

| Запит | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 3.69 | 0.012 (307.5×) | 0.014 (263.6×) | 3.63 (1.0×) | 3.53 (1.0×) | 3.61 (1.0×) | 0.029 (127.2×) |
| Q2 | 5.09 | 0.014 (363.8×) | 0.020 (254.7×) | 5.31 (1.0×) | 4.89 (1.0×) | 6.94 (0.7×) | 0.019 (268.1×) |
| Q3 | 5.63 | 4.14 (1.4×) | 4.49 (1.3×) | 0.171 (32.9×) | 1.36 (4.2×) | 4.15 (1.4×) | 0.194 (29.0×) |
| Q4 | 6.29 | 4.12 (1.5×) | 4.60 (1.4×) | 4.49 (1.4×) | 1.31 (4.8×) | 4.18 (1.5×) | 4.09 (1.5×) |
| Q5 | 4.21 | 4.19 (1.0×) | 5.22 (0.8×) | 4.37 (1.0×) | 1.54 (2.7×) | 4.15 (1.0×) | 4.35 (1.0×) |
| Q6 | 3.69 | 3.63 (1.0×) | 4.21 (0.9×) | 3.71 (1.0×) | 0.581 (6.3×) | 4.04 (0.9×) | 3.80 (1.0×) |
| Q7 | 20.12 | 21.11 (1.0×) | 21.33 (0.9×) | 18.98 (1.1×) | 18.98 (1.1×) | 28.17 (0.7×) | 19.93 (1.0×) |
| Q8 | 27.11 | 32.95 (0.8×) | 28.86 (0.9×) | 28.03 (1.0×) | 24.34 (1.1×) | 31.23 (0.9×) | 28.99 (0.9×) |

Плани (вузли сканування, найчастіший варіант):

- **Q1**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q2**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q3**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_pending_idx)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q4**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q5**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q6**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q7**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q8**: base: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; single: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; composite: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; partial: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; btree_date: `Seq Scan(order_items) | Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx) | Seq Scan(products)`; brin: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`

## Читання: 1 000 000 рядків, дати впорядковані

| Запит | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 23.82 | 0.012 (1984.8×) | 0.017 (1401.1×) | 19.95 (1.2×) | 21.46 (1.1×) | 24.60 (1.0×) | 0.013 (1832.2×) |
| Q2 | 25.05 | 0.013 (1926.6×) | 0.012 (2087.2×) | 26.31 (1.0×) | 24.34 (1.0×) | 20.14 (1.2×) | 0.010 (2504.6×) |
| Q3 | 23.17 | 23.02 (1.0×) | 24.20 (1.0×) | 0.654 (35.4×) | 4.19 (5.5×) | 3.90 (5.9×) | 0.615 (37.7×) |
| Q4 | 25.55 | 26.47 (1.0×) | 24.55 (1.0×) | 26.85 (1.0×) | 6.83 (3.7×) | 3.89 (6.6×) | 4.17 (6.1×) |
| Q5 | 29.40 | 26.28 (1.1×) | 24.64 (1.2×) | 22.66 (1.3×) | 10.08 (2.9×) | 5.56 (5.3×) | 5.91 (5.0×) |
| Q6 | 26.71 | 24.09 (1.1×) | 22.03 (1.2×) | 26.88 (1.0×) | 2.20 (12.2×) | 1.69 (15.8×) | 1.36 (19.6×) |
| Q7 | 243 | 220 (1.1×) | 220 (1.1×) | 199 (1.2×) | 189 (1.3×) | 182 (1.3×) | 196 (1.2×) |
| Q8 | 176 | 154 (1.1×) | 147 (1.2×) | 171 (1.0×) | 139 (1.3×) | 134 (1.3×) | 125 (1.4×) |

Плани (вузли сканування, найчастіший варіант):

- **Q1**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q2**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q3**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Index Scan(orders_pending_idx)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q4**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q5**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q6**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q7**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Index Scan(orders_date_btree_idx)`; brin: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx)`
- **Q8**: base: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; single: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; composite: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; partial: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; btree_date: `Seq Scan(order_items) | Index Scan(orders_date_btree_idx) | Seq Scan(products)`; brin: `Seq Scan(order_items) | Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_brin_idx) | Seq Scan(products)`

## Читання: 1 000 000 рядків, дати перемішані

| Запит | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 28.41 | 0.015 (1893.8×) | 0.030 (946.9×) | 25.52 (1.1×) | 21.81 (1.3×) | 20.84 (1.4×) | 0.023 (1235.1×) |
| Q2 | 33.79 | 0.014 (2413.9×) | 0.026 (1299.8×) | 27.45 (1.2×) | 24.63 (1.4×) | 25.86 (1.3×) | 0.021 (1609.2×) |
| Q3 | 32.45 | 27.18 (1.2×) | 24.78 (1.3×) | 1.99 (16.3×) | 18.42 (1.8×) | 26.04 (1.2×) | 2.24 (14.5×) |
| Q4 | 26.24 | 31.09 (0.8×) | 24.41 (1.1×) | 25.46 (1.0×) | 18.51 (1.4×) | 26.41 (1.0×) | 30.21 (0.9×) |
| Q5 | 27.38 | 31.42 (0.9×) | 22.65 (1.2×) | 23.22 (1.2×) | 19.40 (1.4×) | 23.80 (1.2×) | 28.95 (0.9×) |
| Q6 | 24.51 | 27.14 (0.9×) | 23.48 (1.0×) | 25.41 (1.0×) | 5.85 (4.2×) | 24.07 (1.0×) | 25.13 (1.0×) |
| Q7 | 295 | 254 (1.2×) | 253 (1.2×) | 233 (1.3×) | 234 (1.3×) | 255 (1.2×) | 228 (1.3×) |
| Q8 | 183 | 160 (1.1×) | 153 (1.2×) | 166 (1.1×) | 142 (1.3×) | 156 (1.2×) | 155 (1.2×) |

Плани (вузли сканування, найчастіший варіант):

- **Q1**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q2**: base: `Seq Scan(orders)`; single: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_idx)`; composite: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_customer_date_idx)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q3**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_pending_idx)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q4**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q5**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q6**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx)`; brin: `Seq Scan(orders)`
- **Q7**: base: `Seq Scan(orders)`; single: `Seq Scan(orders)`; composite: `Seq Scan(orders)`; partial: `Seq Scan(orders)`; btree_date: `Seq Scan(orders)`; brin: `Seq Scan(orders)`
- **Q8**: base: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; single: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; composite: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; partial: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`; btree_date: `Seq Scan(order_items) | Bitmap Heap Scan(orders) | Bitmap Index Scan(orders_date_btree_idx) | Seq Scan(products)`; brin: `Seq Scan(order_items) | Seq Scan(orders) | Seq Scan(products)`

## Запис (медіана, мс; у дужках — приріст до base; WAL — у разах до base)

### 100 000, дати впорядковані

| Сценарій | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| W1 | 58.5 | 76.5 (+31%, WAL 1.8×) | 82.6 (+41%, WAL 3.1×) | 61.3 (+5%, WAL 1.0×) | 69.3 (+18%, WAL 1.4×) | 79.0 (+35%, WAL 1.4×) | 131.7 (+125%, WAL 4.6×) |
| W2 | 19.7 | 24.2 (+23%, WAL 1.1×) | 25.6 (+30%, WAL 1.3×) | 20.4 (+4%, WAL 1.0×) | 26.3 (+34%, WAL 1.2×) | 22.7 (+15%, WAL 1.0×) | 35.4 (+80%, WAL 1.7×) |

### 100 000, дати перемішані

| Сценарій | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| W1 | 75.2 | 68.2 (-9%, WAL 1.8×) | 93.1 (+24%, WAL 3.1×) | 70.2 (-7%, WAL 1.0×) | 60.5 (-19%, WAL 1.4×) | 68.8 (-9%, WAL 1.4×) | 111.3 (+48%, WAL 4.7×) |
| W2 | 21.4 | 29.4 (+37%, WAL 1.1×) | 35.8 (+67%, WAL 1.3×) | 25.4 (+19%, WAL 1.0×) | 28.4 (+33%, WAL 1.2×) | 23.1 (+8%, WAL 1.0×) | 51.1 (+139%, WAL 1.7×) |

### 1 000 000, дати впорядковані

| Сценарій | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| W1 | 85.3 | 105.3 (+23%, WAL 5.9×) | 135.7 (+59%, WAL 15.5×) | 69.5 (-18%, WAL 1.0×) | 80.8 (-5%, WAL 1.4×) | 83.9 (-2%, WAL 1.4×) | 197.5 (+131%, WAL 21.1×) |
| W2 | 31.9 | 45.3 (+42%, WAL 1.2×) | 49.3 (+55%, WAL 1.4×) | 33.8 (+6%, WAL 1.0×) | 47.0 (+47%, WAL 1.4×) | 34.4 (+8%, WAL 1.0×) | 80.5 (+153%, WAL 2.0×) |

### 1 000 000, дати перемішані

| Сценарій | base | single | composite | partial | btree_date | brin | all |
|---|---:|---:|---:|---:|---:|---:|---:|
| W1 | 66.9 | 106.7 (+60%, WAL 6.0×) | 163.6 (+145%, WAL 16.0×) | 97.9 (+46%, WAL 1.0×) | 73.4 (+10%, WAL 1.4×) | 95.1 (+42%, WAL 1.4×) | 184.4 (+176%, WAL 21.8×) |
| W2 | 30.0 | 49.2 (+64%, WAL 1.2×) | 54.5 (+82%, WAL 1.4×) | 37.6 (+26%, WAL 1.0×) | 50.4 (+68%, WAL 1.4×) | 37.4 (+25%, WAL 1.0×) | 88.1 (+194%, WAL 2.0×) |

## Розміри індексів (дати впорядковані)

| Індекс | 100 000 | 1 000 000 | % від таблиці (1M) | Побудова 1M, мс |
|---|---:|---:|---:|---:|
| orders_pkey | 2 208 КБ | 21 960 КБ | 30.15 | — |
| orders_customer_idx | 920 КБ | 9 088 КБ | 12.48 | 309.3 |
| orders_customer_date_idx | 3 104 КБ | 30 824 КБ | 42.33 | 463.7 |
| orders_pending_idx | 128 КБ | 1 112 КБ | 1.53 | 63.0 |
| orders_date_btree_idx | 2 208 КБ | 21 936 КБ | 30.12 | 292.1 |
| orders_date_brin_idx | 24 КБ | 24 КБ | 0.03 | 105.0 |

Розмір таблиці orders (heap): 100 000 — 7.1 МБ, 1 000 000 — 71.1 МБ.

## HOT-оновлення статусу (W2, fillfactor = 90, копія бази ordered)

| Обсяг | Конфігурація | Оновлено рядків | З них HOT | Частка HOT | Медіана часу, мс |
|---|---|---:|---:|---:|---:|
| 100 000 | base | 2000 | 2000 | 100.0 % | 28.68 |
| 100 000 | single | 2000 | 2000 | 100.0 % | 28.08 |
| 100 000 | partial | 2000 | 0 | 0.0 % | 37.57 |
| 100 000 | btree_date | 2000 | 2000 | 100.0 % | 28.54 |
| 100 000 | brin | 2000 | 2000 | 100.0 % | 27.72 |
| 1 000 000 | base | 2000 | 2000 | 100.0 % | 14.27 |
| 1 000 000 | single | 2000 | 2000 | 100.0 % | 10.38 |
| 1 000 000 | partial | 2000 | 0 | 0.0 % | 19.19 |
| 1 000 000 | btree_date | 2000 | 2000 | 100.0 % | 13.63 |
| 1 000 000 | brin | 2000 | 2000 | 100.0 % | 11.63 |
