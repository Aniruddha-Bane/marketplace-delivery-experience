-- =====================================================================
-- business_analysis.sql: each query answers a question from
-- docs/business_problem.md. Reads the views in views.sql.
-- Late = delivered (date) after the promised (estimated) date.
-- =====================================================================


-- ─────────────────────────────────────────────────────────────────────
-- Q1 · How has the late-delivery rate changed month by month?
-- Skills: GROUP BY on a date bucket, AVG of a boolean cast, ORDER BY
-- ─────────────────────────────────────────────────────────────────────
SELECT
    month,
    COUNT(*)                                  AS delivered_orders,
    ROUND(100.0 * AVG(is_late::int), 1)       AS late_rate_pct,
    ROUND(AVG(review_score), 2)               AS avg_review,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_days) AS median_delivery_days,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promised_days) AS median_promised_days
FROM v_delivered_orders
GROUP BY month
ORDER BY month;


-- ─────────────────────────────────────────────────────────────────────
-- Q2a · How much does lateness lower the review score? (dose–response)
-- Skills: CASE bucketing, aggregate FILTER, ordering buckets by a CASE key
-- ─────────────────────────────────────────────────────────────────────
WITH bucketed AS (
    SELECT
        review_score,
        CASE
            WHEN days_vs_estimate <= 0 THEN '1. On time / early'
            WHEN days_vs_estimate <= 3 THEN '2. 1–3 days late'
            WHEN days_vs_estimate <= 7 THEN '3. 4–7 days late'
            ELSE '4. 8+ days late'
        END AS delay_bucket
    FROM v_delivered_orders
    WHERE review_score IS NOT NULL
)
SELECT
    delay_bucket,
    COUNT(*)                                                        AS orders,
    ROUND(AVG(review_score), 2)                                     AS avg_review,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score <= 2) / COUNT(*), 1) AS pct_negative,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score = 5) / COUNT(*), 1)  AS pct_five_star
FROM bucketed
GROUP BY delay_bucket
ORDER BY delay_bucket;


-- ─────────────────────────────────────────────────────────────────────
-- Q2b · Is the gap the same inside every state? (rules out a regional effect)
-- Skills: conditional aggregation, HAVING with FILTER
-- ─────────────────────────────────────────────────────────────────────
SELECT
    customer_state,
    ROUND(AVG(review_score) FILTER (WHERE NOT is_late), 2) AS on_time_avg,
    ROUND(AVG(review_score) FILTER (WHERE is_late), 2)     AS late_avg,
    ROUND(AVG(review_score) FILTER (WHERE NOT is_late)
          - AVG(review_score) FILTER (WHERE is_late), 2)   AS gap,
    COUNT(*) FILTER (WHERE is_late)                        AS late_orders
FROM v_delivered_orders
WHERE review_score IS NOT NULL
GROUP BY customer_state
HAVING COUNT(*) >= 500 AND COUNT(*) FILTER (WHERE is_late) >= 30
ORDER BY gap;


-- ─────────────────────────────────────────────────────────────────────
-- Q3a · Where does the time go: seller handover vs carrier transit?
-- Skills: PERCENTILE_CONT, grouping by a boolean
-- ─────────────────────────────────────────────────────────────────────
SELECT
    CASE WHEN is_late THEN 'Late' ELSE 'On time' END                    AS delivery,
    COUNT(*)                                                            AS orders,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY handover_days)::numeric, 1) AS median_handover_days,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY transit_days)::numeric, 1)  AS median_transit_days,
    ROUND(100.0 * AVG(missed_handover_deadline::int), 1)                AS pct_seller_missed_deadline
FROM v_delivered_orders
WHERE handover_days IS NOT NULL
GROUP BY is_late;


-- ─────────────────────────────────────────────────────────────────────
-- Q3b · How much more likely is a late delivery when the seller misses
--       the carrier-handover deadline?
-- Skills: CTE, ratio of two rates
-- ─────────────────────────────────────────────────────────────────────
WITH rates AS (
    SELECT
        AVG(is_late::int) FILTER (WHERE missed_handover_deadline)     AS late_if_missed,
        AVG(is_late::int) FILTER (WHERE NOT missed_handover_deadline) AS late_if_on_time
    FROM v_delivered_orders
)
SELECT
    ROUND(100 * late_if_missed, 1)          AS late_rate_pct_when_missed,
    ROUND(100 * late_if_on_time, 1)         AS late_rate_pct_when_on_time,
    ROUND(late_if_missed / late_if_on_time, 1) AS times_more_likely
FROM rates;


-- ─────────────────────────────────────────────────────────────────────
-- Q4 · Which seller-state → customer-state routes create the most extra
--      late orders (volume × excess rate)?
-- Skills: CTE, CROSS JOIN to a one-row CTE, HAVING, derived metric
-- ─────────────────────────────────────────────────────────────────────
WITH overall AS (
    SELECT AVG(is_late::int) AS late_rate FROM v_delivered_orders WHERE route IS NOT NULL
),
by_route AS (
    SELECT route, COUNT(*) AS orders, AVG(is_late::int) AS late_rate,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY transit_days) AS median_transit_days
    FROM v_delivered_orders
    WHERE route IS NOT NULL
    GROUP BY route
    HAVING COUNT(*) >= 300
)
SELECT
    r.route, r.orders,
    ROUND(100 * r.late_rate, 1)                       AS late_rate_pct,
    ROUND(r.median_transit_days::numeric, 1)          AS median_transit_days,
    ROUND((r.late_rate - o.late_rate) * r.orders, 0)  AS excess_late_orders
FROM by_route r
CROSS JOIN overall o
ORDER BY excess_late_orders DESC
LIMIT 10;


-- ─────────────────────────────────────────────────────────────────────
-- Q5 · Seller priority list: which sellers should operations coach first?
--      (≥30 single-seller orders; ranked by excess late orders)
-- Skills: CTEs, JOIN, scalar subquery, RANK() and NTILE() windows
-- ─────────────────────────────────────────────────────────────────────
WITH seller_stats AS (
    SELECT
        seller_id, seller_state,
        COUNT(*)                                          AS orders,
        SUM(is_late::int)                                 AS late_orders,
        AVG(is_late::int)                                 AS late_rate,
        AVG(missed_handover_deadline::int)                AS missed_handover_rate,
        AVG(review_score)                                 AS avg_review,
        SUM(order_value)                                  AS revenue
    FROM v_delivered_orders
    WHERE seller_id IS NOT NULL
    GROUP BY seller_id, seller_state
    HAVING COUNT(*) >= 30
),
scored AS (
    SELECT *,
        late_orders - orders * (SELECT AVG(is_late::int) FROM v_delivered_orders WHERE seller_id IS NOT NULL)
            AS excess_late_orders
    FROM seller_stats
)
SELECT
    RANK() OVER (ORDER BY excess_late_orders DESC)          AS priority_rank,
    seller_id, seller_state, orders,
    ROUND(100 * late_rate, 1)                               AS late_rate_pct,
    ROUND(100 * missed_handover_rate, 1)                    AS missed_handover_pct,
    ROUND(avg_review, 2)                                    AS avg_review,
    ROUND(excess_late_orders, 1)                            AS excess_late_orders,
    NTILE(4) OVER (ORDER BY revenue DESC)                   AS revenue_quartile   -- 1 = top 25% by revenue
FROM scored
ORDER BY priority_rank
LIMIT 20;


-- ─────────────────────────────────────────────────────────────────────
-- Q6a · Are promises realistic? Safety buffer by customer state
-- Skills: GROUP BY + HAVING, PERCENTILE_CONT, negative of a median
-- ─────────────────────────────────────────────────────────────────────
SELECT
    customer_state,
    COUNT(*)                                                                   AS orders,
    ROUND(100.0 * AVG(is_late::int), 1)                                        AS late_rate_pct,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promised_days)                 AS median_promised_days,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_days)::numeric, 1) AS median_delivery_days,
    -PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_vs_estimate)             AS median_buffer_days
FROM v_delivered_orders
GROUP BY customer_state
HAVING COUNT(*) >= 300
ORDER BY late_rate_pct DESC;


-- ─────────────────────────────────────────────────────────────────────
-- Q6b · Did promises shrink faster than delivery times? (quarterly)
-- Skills: DATE_TRUNC by quarter, LAG() to compare with the previous quarter
-- ─────────────────────────────────────────────────────────────────────
WITH q AS (
    SELECT
        DATE_TRUNC('quarter', purchase_ts)::date                                AS quarter,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY promised_days)              AS promised,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_days)              AS delivered,
        AVG(is_late::int)                                                       AS late_rate
    FROM v_delivered_orders
    GROUP BY 1
)
SELECT
    quarter,
    promised                                         AS median_promised_days,
    ROUND(delivered::numeric, 1)                     AS median_delivery_days,
    ROUND((promised - delivered)::numeric, 1)        AS buffer_days,
    ROUND((promised - delivered - LAG(promised - delivered) OVER (ORDER BY quarter))::numeric, 1) AS buffer_change_vs_prev_q,
    ROUND(100 * late_rate, 1)                        AS late_rate_pct
FROM q
ORDER BY quarter;


-- ─────────────────────────────────────────────────────────────────────
-- Q7 · Which categories have the highest freight burden and lowest ratings?
-- Skills: 4-table JOIN, COALESCE for missing translations, HAVING
-- ─────────────────────────────────────────────────────────────────────
SELECT
    COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
    COUNT(*)                                                              AS items,
    ROUND(AVG(i.price), 2)                                                AS avg_price,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY i.freight_value / i.price)::numeric, 3) AS median_freight_ratio,
    ROUND(100.0 * AVG(d.is_late::int), 1)                                 AS late_rate_pct,
    ROUND(AVG(d.review_score), 2)                                         AS avg_review
FROM order_items i
JOIN v_delivered_orders d ON d.order_id = i.order_id
JOIN products p           ON p.product_id = i.product_id
LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
GROUP BY 1
HAVING COUNT(*) >= 500
ORDER BY avg_review
LIMIT 10;
