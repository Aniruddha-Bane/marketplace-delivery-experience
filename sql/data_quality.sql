-- =====================================================================
-- data_quality.sql: run after load. Expected values are in comments.
-- =====================================================================

-- DQ1: Row counts per table.  expected: customers 99,441 · orders 99,441 · order_items 112,650
--      order_reviews 99,224 · products 32,951 · sellers 3,095 · category_translation 71
SELECT 'customers' AS table_name, COUNT(*) FROM customers
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'order_reviews', COUNT(*) FROM order_reviews
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'sellers', COUNT(*) FROM sellers
UNION ALL SELECT 'category_translation', COUNT(*) FROM category_translation;

-- DQ2: Order status mix (why only 'delivered' is used for delivery KPIs)
SELECT order_status, COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM orders
GROUP BY order_status
ORDER BY orders DESC;

-- DQ3: Timestamp sanity on delivered orders.  expected: 8 · 2 · 165 · 23
SELECT
    COUNT(*) FILTER (WHERE order_delivered_customer_date IS NULL)                         AS no_delivery_date,
    COUNT(*) FILTER (WHERE order_delivered_carrier_date IS NULL)                          AS no_carrier_date,
    COUNT(*) FILTER (WHERE order_delivered_carrier_date < order_purchase_timestamp)       AS carrier_before_purchase,
    COUNT(*) FILTER (WHERE order_delivered_customer_date < order_delivered_carrier_date)  AS delivered_before_carrier
FROM orders
WHERE order_status = 'delivered';

-- DQ4: Orders with more than one review.  expected: 547
SELECT COUNT(*) AS orders_with_multiple_reviews
FROM (SELECT order_id FROM order_reviews GROUP BY order_id HAVING COUNT(*) > 1) x;

-- DQ5: Orphans: items whose order/product/seller doesn't exist.  expected: 0 · 0 · 0
SELECT
    COUNT(*) FILTER (WHERE o.order_id   IS NULL) AS items_without_order,
    COUNT(*) FILTER (WHERE p.product_id IS NULL) AS items_without_product,
    COUNT(*) FILTER (WHERE s.seller_id  IS NULL) AS items_without_seller
FROM order_items i
LEFT JOIN orders   o ON o.order_id   = i.order_id
LEFT JOIN products p ON p.product_id = i.product_id
LEFT JOIN sellers  s ON s.seller_id  = i.seller_id;

-- DQ6: Categories missing an English translation.  expected: 2 categories (+ NULL category)
SELECT DISTINCT p.product_category_name
FROM products p
LEFT JOIN category_translation t USING (product_category_name)
WHERE t.product_category_name IS NULL;

-- DQ7: The analysis view matches Python's cleaned table.
--      expected: 96,203 orders · late rate ≈ 6.79% · avg review ≈ 4.156
SELECT
    COUNT(*)                                        AS delivered_orders,
    ROUND(100.0 * AVG(is_late::int), 2)             AS late_rate_pct,
    ROUND(AVG(review_score), 3)                     AS avg_review,
    COUNT(*) FILTER (WHERE n_sellers > 1)           AS multi_seller_orders,   -- expected ≈ 1,272
    COUNT(*) FILTER (WHERE handover_days IS NULL)   AS invalid_stage_rows     -- expected ≈ 185
FROM v_delivered_orders;
