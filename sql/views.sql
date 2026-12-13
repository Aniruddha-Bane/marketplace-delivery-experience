-- =====================================================================
-- views.sql: the cleaning rules from src/cleaning/clean.py, written in SQL.
-- Run after loading. Business queries read from these views.
-- =====================================================================

-- One review per order: the most recently answered one (547 orders have 2+)
-- Skills: ROW_NUMBER() window function for de-duplication
CREATE OR REPLACE VIEW v_latest_review AS
SELECT order_id, review_score, review_comment_message
FROM (
    SELECT r.*,
           ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY review_answer_timestamp DESC) AS rn
    FROM order_reviews r
) x
WHERE rn = 1;

-- Order-level seller info: single seller (or NULL if several), value, handover deadline
CREATE OR REPLACE VIEW v_order_sellers AS
SELECT
    order_id,
    COUNT(*)                                                  AS n_items,
    COUNT(DISTINCT seller_id)                                 AS n_sellers,
    CASE WHEN COUNT(DISTINCT seller_id) = 1 THEN MIN(seller_id) END AS seller_id,
    SUM(price)                                                AS order_value,
    SUM(freight_value)                                        AS freight_value,
    MAX(shipping_limit_date)                                  AS shipping_limit
FROM order_items
GROUP BY order_id;

-- Analysis base: delivered orders, Jan 2017 – Aug 2018, with delivery metrics
-- Skills: multi-table JOIN, date arithmetic, CASE, EXTRACT(EPOCH)
CREATE OR REPLACE VIEW v_delivered_orders AS
SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_state,
    os.seller_id,
    s.seller_state,
    s.seller_state || ' → ' || c.customer_state                            AS route,
    o.order_purchase_timestamp                                             AS purchase_ts,
    DATE_TRUNC('month', o.order_purchase_timestamp)::date                  AS month,
    o.order_delivered_carrier_date                                         AS carrier_ts,
    o.order_delivered_customer_date                                        AS delivered_ts,
    o.order_estimated_delivery_date::date                                  AS estimated_date,
    o.order_delivered_customer_date::date - o.order_estimated_delivery_date::date AS days_vs_estimate,
    (o.order_delivered_customer_date::date > o.order_estimated_delivery_date::date) AS is_late,
    o.order_estimated_delivery_date::date - o.order_purchase_timestamp::date AS promised_days,
    EXTRACT(EPOCH FROM o.order_delivered_customer_date - o.order_purchase_timestamp) / 86400 AS delivery_days,
    -- stage durations only when timestamps are in a possible order
    CASE WHEN o.order_delivered_carrier_date >= o.order_purchase_timestamp
          AND o.order_delivered_customer_date >= o.order_delivered_carrier_date
         THEN EXTRACT(EPOCH FROM o.order_delivered_carrier_date - o.order_purchase_timestamp) / 86400 END AS handover_days,
    CASE WHEN o.order_delivered_carrier_date >= o.order_purchase_timestamp
          AND o.order_delivered_customer_date >= o.order_delivered_carrier_date
         THEN EXTRACT(EPOCH FROM o.order_delivered_customer_date - o.order_delivered_carrier_date) / 86400 END AS transit_days,
    CASE WHEN o.order_delivered_carrier_date >= o.order_purchase_timestamp
          AND o.order_delivered_customer_date >= o.order_delivered_carrier_date
         THEN o.order_delivered_carrier_date > os.shipping_limit END              AS missed_handover_deadline,
    os.n_sellers,
    os.order_value,
    os.freight_value,
    r.review_score
FROM orders o
JOIN customers       c  ON c.customer_id = o.customer_id
JOIN v_order_sellers os ON os.order_id   = o.order_id
LEFT JOIN sellers    s  ON s.seller_id   = os.seller_id
LEFT JOIN v_latest_review r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01';
