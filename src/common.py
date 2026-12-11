"""Спільні параметри стенду: підключення, набори даних, розподіли генератора."""
import os
from datetime import datetime

import psycopg

SEED = 20261211                      # фіксований seed генератора
N_PRODUCTS = 5_000
ORDERS_PER_CUSTOMER = 10             # клієнтів = замовлень / 10
DATE_FROM = datetime(2024, 12, 1)    # включно
DATE_TO = datetime(2026, 12, 1)      # не включно (24 місяці)
STATUS_P = {                         # частки статусів замовлень
    "pending": 0.05,
    "paid": 0.10,
    "shipped": 0.10,
    "delivered": 0.72,
    "cancelled": 0.03,
}
ITEMS_PER_ORDER = (1, 4)             # рівномірно, включно
QTY = (1, 3)
BATCH_ROWS = 10_000                  # W1: партія вставлення
UPDATE_ROWS = 2_000                  # W2: зміна статусу

SIZES = {"100k": 100_000, "1m": 1_000_000}
LAYOUTS = ("ordered", "shuffled")    # фізичний порядок рядків orders


def dbname(size: str, layout: str) -> str:
    return f"shop_{size}_{layout}"


def conninfo(db: str = "postgres") -> str:
    host = os.environ.get("PGHOST", "localhost")
    user = os.environ.get("PGUSER", "postgres")
    pwd = os.environ.get("PGPASSWORD", "postgres")
    port = os.environ.get("PGPORT", "5432")
    return f"host={host} port={port} user={user} password={pwd} dbname={db}"


def connect(db: str, autocommit: bool = True) -> psycopg.Connection:
    return psycopg.connect(conninfo(db), autocommit=autocommit)
