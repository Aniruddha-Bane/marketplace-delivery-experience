"""
Load the 7 original Olist CSVs into PostgreSQL, then create the analysis views.

    python -m src.data.load_to_postgres

Needs a local .env (copy .env.example). The password is never printed.
Order matters because of foreign keys: parents (customers, sellers, products) first.
"""
import os

import psycopg
from dotenv import load_dotenv

from src.config import settings as cfg

LOAD_ORDER = [
    ("customers", "olist_customers_dataset.csv"),
    ("sellers", "olist_sellers_dataset.csv"),
    ("category_translation", "product_category_name_translation.csv"),
    ("products", "olist_products_dataset.csv"),
    ("orders", "olist_orders_dataset.csv"),
    ("order_items", "olist_order_items_dataset.csv"),
    ("order_reviews", "olist_order_reviews_dataset.csv"),
]


def conn_args(dbname):
    return dict(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                user=os.getenv("PGUSER", "postgres"), password=os.getenv("PGPASSWORD"), dbname=dbname)


def main():
    load_dotenv(cfg.ROOT / ".env")
    db = os.getenv("PGDATABASE", "marketplace_delivery")
    if not os.getenv("PGPASSWORD"):
        raise SystemExit("PGPASSWORD missing: create .env from .env.example first.")

    with psycopg.connect(**conn_args("postgres"), autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db,)).fetchone():
            conn.execute(f'CREATE DATABASE "{db}"')
            print(f"Created database {db}")

    with psycopg.connect(**conn_args(db)) as conn:
        conn.execute((cfg.ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
        for table, fname in LOAD_ORDER:
            with conn.cursor() as cur, open(cfg.DATA_RAW / fname, "rb") as f:
                with cur.copy(f"COPY {table} FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
                    while chunk := f.read(1 << 20):
                        copy.write(chunk)
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table:22s} {n:>9,} rows")
        conn.execute((cfg.ROOT / "sql" / "views.sql").read_text(encoding="utf-8"))
        conn.execute("ANALYZE")
        n = conn.execute("SELECT COUNT(*) FROM v_delivered_orders").fetchone()[0]
    print(f"v_delivered_orders     {n:>9,} rows (Python orders_clean: 96,203)")


if __name__ == "__main__":
    main()
