-- =====================================================================
-- Phase 2C : Operations, Delivery & Satisfaction
-- =====================================================================

-- ---------------------------------------------------------------------
-- C1. Does late delivery destroy review scores?
--     Skills: bucketing a continuous metric, boolean-to-int averages
-- ---------------------------------------------------------------------
SELECT CASE WHEN delay_days <= -7 THEN '1) 7+ days early'
            WHEN delay_days <= 0  THEN '2) 0-7 days early'
            WHEN delay_days <= 3  THEN '3) 1-3 days late'
            WHEN delay_days <= 7  THEN '4) 4-7 days late'
            ELSE                       '5) 8+ days late' END            AS delivery_vs_promise,
       COUNT(*)                                                          AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                AS pct_orders,
       ROUND(AVG(review_score), 2)                                       AS avg_review,
       ROUND(100.0 * AVG((review_score = 1)::int), 1)                    AS pct_1_star,
       ROUND(100.0 * AVG((review_score = 5)::int), 1)                    AS pct_5_star
FROM olist_dw.fact_orders
WHERE is_delivered = 1 AND in_analysis_window = 1 AND review_score IS NOT NULL
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- C2. Where does the delay happen? Seller handover vs carrier transit
--     Skills: interval decomposition, excluding known data-quality rows
-- ---------------------------------------------------------------------
SELECT CASE WHEN is_late = 1 THEN 'Late' ELSE 'On time' END                      AS delivery_status,
       COUNT(*)                                                                    AS orders,
       ROUND(AVG(approval_hours)::numeric, 1)                                      AS approval_hours,
       ROUND(AVG(EXTRACT(EPOCH FROM (order_delivered_carrier_date - order_approved_at)) / 86400)::numeric, 1)
                                                                                   AS seller_handover_days,
       ROUND(AVG(EXTRACT(EPOCH FROM (order_delivered_customer_date - order_delivered_carrier_date)) / 86400)::numeric, 1)
                                                                                   AS carrier_transit_days,
       ROUND(AVG(delivery_days)::numeric, 1)                                       AS total_days,
       ROUND(AVG(estimated_days)::numeric, 1)                                      AS promised_days
FROM olist_dw.fact_orders
WHERE is_delivered = 1
  AND in_analysis_window = 1
  AND order_delivered_carrier_date >= order_approved_at     -- drop the 1,359 carrier-before-approval rows
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- C3. Seller scorecard: top 25 sellers by revenue (30+ orders)
--     Skills: two-level aggregation (seller-order, then seller),
--             HAVING, DENSE_RANK(), NTILE(), rule-based flag
-- ---------------------------------------------------------------------
WITH seller_orders AS (                 -- one row per seller per order (avoids double-counting reviews)
    SELECT seller_id, order_id, SUM(price) AS revenue
    FROM olist_dw.fact_order_items
    GROUP BY seller_id, order_id
),
s AS (
    SELECT so.seller_id,
           COUNT(*)                                                                         AS orders,
           SUM(so.revenue)                                                                  AS revenue,
           AVG(o.review_score)                                                              AS avg_review,
           AVG(o.is_late)                                                                   AS late_rate,
           AVG(EXTRACT(EPOCH FROM (o.order_delivered_carrier_date - o.order_approved_at)) / 86400) AS handover_days
    FROM seller_orders so
    JOIN olist_dw.fact_orders o USING (order_id)
    WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
    GROUP BY so.seller_id
    HAVING COUNT(*) >= 30
)
SELECT DENSE_RANK() OVER (ORDER BY s.revenue DESC)         AS revenue_rank,
       s.seller_id,
       ds.seller_state,
       s.orders,
       ROUND(s.revenue, 0)                                  AS revenue,
       ROUND(s.avg_review, 2)                               AS avg_review,
       ROUND(100.0 * s.late_rate, 1)                        AS late_pct,
       ROUND(s.handover_days::numeric, 1)                   AS handover_days,
       NTILE(4) OVER (ORDER BY s.avg_review)                AS review_quartile,   -- 1 = worst 25%
       CASE WHEN s.avg_review < 3.8 OR s.late_rate > 0.15
            THEN 'At risk' ELSE 'Healthy' END               AS seller_flag
FROM s
JOIN olist_dw.dim_seller ds USING (seller_id)
ORDER BY s.revenue DESC
LIMIT 25;


-- ---------------------------------------------------------------------
-- C4. How much revenue sits with "at risk" sellers?
-- ---------------------------------------------------------------------
WITH seller_orders AS (
    SELECT seller_id, order_id, SUM(price) AS revenue
    FROM olist_dw.fact_order_items
    GROUP BY seller_id, order_id
),
s AS (
    SELECT so.seller_id,
           COUNT(*)            AS orders,
           SUM(so.revenue)     AS revenue,
           AVG(o.review_score) AS avg_review,
           AVG(o.is_late)      AS late_rate
    FROM seller_orders so
    JOIN olist_dw.fact_orders o USING (order_id)
    WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
    GROUP BY so.seller_id
    HAVING COUNT(*) >= 30
),
flagged AS (
    SELECT *, CASE WHEN avg_review < 3.8 OR late_rate > 0.15
                   THEN 'At risk' ELSE 'Healthy' END AS seller_flag
    FROM s
)
SELECT seller_flag,
       COUNT(*)                                                     AS sellers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)           AS pct_sellers,
       ROUND(SUM(revenue), 0)                                       AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1)   AS pct_revenue,
       ROUND(AVG(avg_review), 2)                                    AS avg_review,
       ROUND(100.0 * AVG(late_rate), 1)                             AS avg_late_pct
FROM flagged
GROUP BY seller_flag
ORDER BY seller_flag;


-- ---------------------------------------------------------------------
-- C5. Which categories make customers unhappy? (500+ orders)
--     Skills: DISTINCT order-category bridge, RANK() on an aggregate
-- ---------------------------------------------------------------------
WITH order_cat AS (
    SELECT DISTINCT i.order_id, p.category
    FROM olist_dw.fact_order_items i
    JOIN olist_dw.dim_product p USING (product_id)
)
SELECT oc.category,
       COUNT(*)                                             AS orders,
       ROUND(AVG(o.review_score), 2)                        AS avg_review,
       ROUND(100.0 * AVG((o.review_score <= 2)::int), 1)    AS pct_negative,
       ROUND(100.0 * AVG(o.is_late), 1)                     AS late_pct,
       ROUND(AVG(o.delivery_days)::numeric, 1)              AS avg_delivery_days,
       RANK() OVER (ORDER BY AVG(o.review_score))           AS worst_rank
FROM order_cat oc
JOIN olist_dw.fact_orders o USING (order_id)
WHERE o.is_delivered = 1 AND o.in_analysis_window = 1 AND o.review_score IS NOT NULL
GROUP BY oc.category
HAVING COUNT(*) >= 500
ORDER BY avg_review;


-- ---------------------------------------------------------------------
-- C6. Same-state vs cross-state shipping
--     Skills: multi-dimension joins, comparing two "lanes"
--     (single-seller orders only, so each order has exactly one lane)
-- ---------------------------------------------------------------------
WITH lanes AS (
    SELECT o.delivery_days, o.is_late, o.review_score, o.freight_value, o.items_value,
           CASE WHEN ds.seller_state = dc.customer_state
                THEN 'Same state' ELSE 'Cross state' END AS lane
    FROM olist_dw.fact_orders o
    JOIN (SELECT DISTINCT order_id, seller_id FROM olist_dw.fact_order_items) so USING (order_id)
    JOIN olist_dw.dim_seller   ds USING (seller_id)
    JOIN olist_dw.dim_customer dc USING (customer_unique_id)
    WHERE o.is_delivered = 1 AND o.in_analysis_window = 1 AND o.n_sellers = 1
)
SELECT lane,
       COUNT(*)                                                     AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)           AS pct_orders,
       ROUND(AVG(delivery_days)::numeric, 1)                        AS avg_delivery_days,
       ROUND(100.0 * AVG(is_late), 1)                               AS late_pct,
       ROUND(100.0 * SUM(freight_value) / SUM(items_value), 1)      AS freight_pct_of_items,
       ROUND(AVG(review_score), 2)                                  AS avg_review
FROM lanes
GROUP BY lane
ORDER BY lane DESC;