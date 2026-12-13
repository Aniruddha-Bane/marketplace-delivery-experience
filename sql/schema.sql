-- =====================================================================
-- schema.sql: Olist tables in their original (normalised) form + views
-- Database: marketplace_delivery (PostgreSQL 17)
-- Loaded by: python -m src.data.load_to_postgres  (runs this file, then COPY)
--
--   customers ─┐                 ┌─ sellers
--              orders ── order_items ── products ── category_translation
--   order_reviews ─┘
-- =====================================================================

DROP VIEW IF EXISTS v_delivered_orders, v_order_sellers, v_latest_review CASCADE;
DROP TABLE IF EXISTS order_reviews, order_items, orders, customers, sellers, products, category_translation CASCADE;

CREATE TABLE customers (
    customer_id              TEXT PRIMARY KEY,      -- one per ORDER
    customer_unique_id       TEXT NOT NULL,         -- the real person
    customer_zip_code_prefix TEXT,
    customer_city            TEXT,
    customer_state           CHAR(2)
);

CREATE TABLE sellers (
    seller_id              TEXT PRIMARY KEY,
    seller_zip_code_prefix TEXT,
    seller_city            TEXT,
    seller_state           CHAR(2)
);

CREATE TABLE category_translation (
    product_category_name         TEXT PRIMARY KEY,
    product_category_name_english TEXT
);

CREATE TABLE products (
    product_id                 TEXT PRIMARY KEY,
    product_category_name      TEXT,
    product_name_lenght        INTEGER,   -- (sic) original column spelling
    product_description_lenght INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           INTEGER,
    product_length_cm          INTEGER,
    product_height_cm          INTEGER,
    product_width_cm           INTEGER
);

CREATE TABLE orders (
    order_id                      TEXT PRIMARY KEY,
    customer_id                   TEXT REFERENCES customers (customer_id),
    order_status                  TEXT NOT NULL,
    order_purchase_timestamp      TIMESTAMP NOT NULL,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP
);

CREATE TABLE order_items (
    order_id            TEXT REFERENCES orders (order_id),
    order_item_id       INTEGER,
    product_id          TEXT REFERENCES products (product_id),
    seller_id           TEXT REFERENCES sellers (seller_id),
    shipping_limit_date TIMESTAMP,      -- deadline for the seller to hand over to the carrier
    price               NUMERIC(10,2),
    freight_value       NUMERIC(10,2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE order_reviews (               -- no PK: review_id repeats across orders in the source
    review_id               TEXT,
    order_id                TEXT REFERENCES orders (order_id),
    review_score            SMALLINT CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP
);

CREATE INDEX idx_items_seller   ON order_items (seller_id);
CREATE INDEX idx_reviews_order  ON order_reviews (order_id);
CREATE INDEX idx_orders_purch   ON orders (order_purchase_timestamp);
