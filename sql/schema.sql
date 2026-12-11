-- Схема експериментальної БД інтернет-магазину (PostgreSQL 16).
-- Базова конфігурація: лише PK, UNIQUE, FK та CHECK. Досліджувані індекси
-- створюються окремо (див. sql/indexes.sql і src/configs.py).

DROP TABLE IF EXISTS order_items, orders, products, customers CASCADE;

CREATE TABLE customers (
    id          integer      PRIMARY KEY,
    full_name   varchar(100) NOT NULL,
    email       varchar(120) NOT NULL UNIQUE,
    city        varchar(60)  NOT NULL,
    created_at  timestamp    NOT NULL
);

CREATE TABLE products (
    id          integer       PRIMARY KEY,
    sku         varchar(20)   NOT NULL UNIQUE,
    name        varchar(120)  NOT NULL,
    category    varchar(40)   NOT NULL,
    price       numeric(10,2) NOT NULL CHECK (price >= 0)
);

CREATE TABLE orders (
    id          bigint        PRIMARY KEY,
    customer_id integer       NOT NULL REFERENCES customers (id),
    created_at  timestamp     NOT NULL,
    status      varchar(16)   NOT NULL
                CHECK (status IN ('pending','paid','shipped','delivered','cancelled')),
    total       numeric(12,2) NOT NULL CHECK (total >= 0)
);

CREATE TABLE order_items (
    order_id    bigint        NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    line_no     smallint      NOT NULL CHECK (line_no > 0),
    product_id  integer       NOT NULL REFERENCES products (id),
    quantity    integer       NOT NULL CHECK (quantity > 0),
    unit_price  numeric(10,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
