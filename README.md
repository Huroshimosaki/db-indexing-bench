# Стенд для дослідження стратегій індексування (PostgreSQL 16)

Експериментальна БД інтернет-магазину і програмний засіб вимірювань до курсового проєкту
«Дослідження та оптимізація продуктивності реляційних баз даних із використанням різних стратегій індексування».

## Склад

| Файл | Призначення |
|---|---|
| `sql/schema.sql` | Фізична схема: `customers`, `products`, `orders`, `order_items` з PK, FK, UNIQUE, CHECK (базова конфігурація) |
| `sql/indexes.sql` | DDL п'яти досліджуваних індексів на `orders` |
| `sql/queries.sql` | Фіксований набір запитів Q1–Q8 і сценаріїв запису W1–W2 |
| `src/common.py` | Параметри: seed, розподіли, обсяги, підключення |
| `src/generate.py` | Генератор відтворюваних даних (numpy, seed 20261211) і завантаження через `COPY` |
| `src/configs.py` | Конфігурації індексів, створення/видалення лише досліджуваних індексів |
| `src/bench.py` | Вимірювання: прогрів, 11 повторів, `EXPLAIN (ANALYZE, BUFFERS)`, розміри, запис, CSV, плани |
| `src/tests.py` | Функціональні тести (позитивні й негативні), `results/tests.csv` |
| `src/hot_experiment.py` | Додатковий експеримент: частка HOT-оновлень статусу за різних індексів (fillfactor 90) |
| `src/analyze.py` | Медіани, прискорення, графіки, `results/SUMMARY.md` |
| `results/` | Сирі й зведені CSV, плани (`plans/<обсяг>_<розміщення>/<конфігурація>/Qn.txt`), графіки (`charts/`) |

## Вимоги

- PostgreSQL 16 (використано 16.15), розширення `amcheck` (входить у постачання, лише для тестів).
- Python 3.10+ (використано 3.13), пакети: `pip install "psycopg[binary]" numpy matplotlib`.
- Близько 2 ГБ вільного місця (чотири бази).

## Запуск

```bash
# підключення (за замовчуванням localhost:5432, postgres/postgres)
export PGHOST=localhost PGUSER=postgres PGPASSWORD=postgres

python src/generate.py --all     # 4 бази: shop_100k_ordered, shop_100k_shuffled, shop_1m_ordered, shop_1m_shuffled (~2 хв)
python src/bench.py --fresh      # усі вимірювання, 11 повторів (~10 хв)
python src/tests.py              # тести коректності -> results/tests.csv
python src/hot_experiment.py     # HOT-оновлення -> results/hot_updates.csv
python src/analyze.py            # зведення й графіки -> results/summary_*.csv, SUMMARY.md, charts/
```

Окремий прогін: `python src/bench.py --size 100k --layout ordered --configs base,brin --reps 5`
(менше 5 повторів інструмент не дозволяє).

## Схема даних

```sql
customers  (id integer PK, full_name varchar(100), email varchar(120) UNIQUE, city varchar(60), created_at timestamp)
products   (id integer PK, sku varchar(20) UNIQUE, name varchar(120), category varchar(40),
            price numeric(10,2) CHECK (price >= 0))
orders     (id bigint PK, customer_id integer FK -> customers, created_at timestamp,
            status varchar(16) CHECK (status IN ('pending','paid','shipped','delivered','cancelled')),
            total numeric(12,2) CHECK (total >= 0))
order_items(order_id bigint FK -> orders ON DELETE CASCADE, line_no smallint CHECK (> 0),
            product_id integer FK -> products, quantity integer CHECK (> 0),
            unit_price numeric(10,2) CHECK (>= 0), PK (order_id, line_no))
```

Усі стовпці `NOT NULL`. Базова конфігурація має лише індекси, які PostgreSQL створює для PK і UNIQUE
(на `orders` — тільки `orders_pkey`). Зовнішні ключі в PostgreSQL індексів не створюють.

## Генератор даних

| Параметр | Значення |
|---|---|
| Seed | 20261211 (numpy `default_rng`); перемішування — seed+1, партія запису — seed+2 |
| `orders` | 100 000 або 1 000 000 рядків |
| `customers` | замовлення / 10 (10 000 або 100 000), `customer_id` рівномірно, в середньому 10 замовлень на клієнта |
| `products` | 5 000, ціна рівномірно 5–2000 |
| `order_items` | 1–4 позиції на замовлення (рівномірно), кількість 1–3; 249 995 і 2 499 825 рядків |
| `created_at` | рівномірно в [2024-12-01; 2026-12-01), 24 місяці, з точністю до секунди |
| `status` | pending 5 %, paid 10 %, shipped 10 %, delivered 72 %, cancelled 3 % (незалежно від дати) |
| `total` | точна сума `quantity * unit_price` позицій (перевіряється тестом T1a) |

**Розміщення для BRIN.** Для кожного обсягу створено дві бази з однаковим логічним вмістом:
`ordered` — рядки `orders` записано за зростанням `created_at` (`pg_stats.correlation` = 1,0000);
`shuffled` — ті самі рядки у випадковому фізичному порядку (correlation ≈ 0,01 / −0,003).

## Конфігурації індексів

| Конфігурація | Індекс |
|---|---|
| `base` | без додаткових індексів (лише `orders_pkey`) |
| `single` | `orders_customer_idx ON orders (customer_id)` |
| `composite` | `orders_customer_date_idx ON orders (customer_id, created_at)` |
| `partial` | `orders_pending_idx ON orders (created_at) WHERE status = 'pending'` |
| `btree_date` | `orders_date_btree_idx ON orders (created_at)` — B-tree за датою для порівняння з BRIN |
| `brin` | `orders_date_brin_idx ON orders USING brin (created_at)` (pages_per_range = 128) |
| `all` | усі п'ять індексів разом — верхня межа витрат на запис |

Перед кожною конфігурацією стенд видаляє всі досліджувані індекси, виконує `VACUUM` і `REINDEX TABLE orders`
(відновлення `orders_pkey` після сценаріїв запису), створює індекси конфігурації і виконує `VACUUM ANALYZE orders`.

## Сценарії

| Код | Тип | Опис | Кандидат на індекс |
|---|---|---|---|
| Q1 | транзакційний | історія клієнта 42 | single / composite |
| Q2 | транзакційний | замовлення клієнта 42 за 01.01–01.12.2026 | composite |
| Q3 | транзакційний | pending за листопад 2026 | partial |
| Q4 | контрольний | cancelled за листопад 2026 (частковий індекс непридатний) | btree_date / brin |
| Q5 | аналітичний | кількість і виручка за листопад 2026 (~4 % рядків) | btree_date / brin |
| Q6 | аналітичний | виручка за тиждень 23–30.11.2026 (~1 %) | btree_date / brin |
| Q7 | аналітичний | помісячна виручка за рік (~50 %) | очікувано жоден |
| Q8 | аналітичний | топ-10 товарів за місяць (з'єднання 3 таблиць) | btree_date / brin |
| W1 | запис | `INSERT` партії 10 000 нових замовлень (дати 01–08.12.2026) | — |
| W2 | запис | `UPDATE` статусу 2 000 замовлень pending → paid | — |

Діапазони дат — напіввідкриті: `created_at >= початок AND created_at < кінець`.

## Методика вимірювань

1. Для кожного обсягу × розміщення × конфігурації — однакові дані, запити, параметри, налаштування.
2. Кожен запит: 2 прогріви (перший — для перевірки результату, MD5 усіх рядків у `equivalence.csv`),
   збереження повного текстового плану `EXPLAIN (ANALYZE, BUFFERS)`, потім 11 повторів. У кожному повторі —
   звичайне виконання з вимірюванням часу на клієнті (`wall_ms`) і `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)`
   (`exec_ms` = Execution Time, буфери, вузли сканування). `TIMING OFF` прибирає накладні витрати хронометражу
   окремих вузлів, які на з'єднаннях (Q8) додавали до 30–40 % часу.
3. Запис (W1, W2): окремий цикл, у якому конфігурації чергуються по колу в кожному повторі (щоб повільний дрейф
   продуктивності віртуальної машини не потрапляв в одну конфігурацію); перед кожним повтором — відновлення
   конфігурації, перед кожним сценарієм — `CHECKPOINT`; прогін 0 — прогрів, далі 11 повторів `EXPLAIN (ANALYZE, BUFFERS, WAL)` у транзакції, після кожного —
   `ROLLBACK` і `VACUUM orders` (відновлення початкового стану). Додатково фіксуються `n_tup_upd` і `n_tup_hot_upd`
   (різниця `pg_stat_xact_user_tables` у межах транзакції).
   Оскільки кожен повтор іде одразу після `CHECKPOINT`, обсяг WAL містить повні образи сторінок (full-page writes)
   для першої зміни кожної сторінки таблиці й індексів. Тому WAL відображає, скільки різних сторінок зачіпає запис:
   вставлення з монотонними ключами (дата, id) змінює кілька правих сторінок B-tree, а з випадковими (`customer_id`) —
   тисячі. Обсяг WAL у повторах детермінований (min = max), на відміну від часу, який на ВМ коливається на ±20–30 %.
4. Основна метрика — медіана `exec_ms`; прискорення = медіана base / медіана конфігурації.
5. HOT-експеримент (`src/hot_experiment.py`): після `COPY` сторінки заповнені на 100 %, тому в основних базах
   жодне оновлення не може бути HOT. Експеримент виконується на тимчасовій копії `shop_<обсяг>_ordered` з
   `fillfactor = 90` + `VACUUM FULL`, сценарій W2 у конфігураціях base, single, partial, btree_date, brin.
6. Вимірювання на «теплому» кеші (shared_buffers = 1 ГБ вміщує всі таблиці).

## Середовище вимірювань

Див. `results/environment.json`: PostgreSQL 16.15 (Ubuntu 24.04), 4 vCPU Intel Xeon 2,10 ГГц, 15 ГБ RAM,
віртуальна машина в хмарі. Змінені налаштування: `shared_buffers = 1GB`, `jit = off` (щоб компіляція JIT не
спотворювала час аналітичних запитів), `autovacuum = off` (фонове очищення після ROLLBACK спотворювало час запису;
стенд сам виконує `VACUUM`); решта — за замовчуванням (`work_mem` 4MB,
`max_parallel_workers_per_gather` 2, `random_page_cost` 4).

## Результати

- `results/raw_reads.csv` — size, layout, config, query, rep, exec_ms, planning_ms, wall_ms, shared_hit, shared_read, rows, scan_nodes
- `results/raw_writes.csv` — size, layout, config, scenario, rep, exec_ms, wall_ms, shared_hit, shared_read, shared_dirtied, wal_bytes, rows, n_tup_upd, n_tup_hot_upd
- `results/hot_updates.csv` — HOT-експеримент: size, fillfactor, config, rep, exec_ms, n_tup_upd, n_tup_hot_upd, hot_pct
- `results/index_sizes.csv` — розмір кожного індексу (`pg_relation_size`), час побудови, розмір таблиці
- `results/equivalence.csv` — кількість рядків і MD5 результату кожного запиту в кожній конфігурації
- `results/summary_reads.csv`, `summary_writes.csv`, `summary_index_sizes.csv` — медіани, min/max, stdev, прискорення, приріст часу запису, WAL
- `results/tests.csv` — функціональні тести
- `results/SUMMARY.md` — таблиці для пояснювальної записки
- `results/FINDINGS.md` — ключові результати й рекомендації
- `results/charts/` — графіки (світла тема): `reads_*`, `speedup_*`, `writes_*`, `wal_*`, `brin_layout_*`, `scaling_*`, `index_sizes.png`
