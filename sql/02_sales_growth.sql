-- =====================================================================
-- Phase 2A : Sales & Growth Analysis
-- =====================================================================
SET search_path TO olist_dw;

-- ---------------------------------------------------------------------
-- Q0. Headline KPIs (sanity check)
-- ---------------------------------------------------------------------
SELECT COUNT(*)                              AS orders,
       COUNT(DISTINCT customer_unique_id)    AS customers,
       ROUND(SUM(payment_value), 0)          AS revenue_brl,
       ROUND(AVG(payment_value), 2)          AS avg_order_value,
       ROUND(AVG(delivery_days)::numeric, 1) AS avg_delivery_days,
       ROUND(100.0 * AVG(is_late), 1)        AS late_pct,
       ROUND(AVG(review_score), 2)           AS avg_review
FROM fact_orders
WHERE is_delivered = 1 AND in_analysis_window = 1;


-- ---------------------------------------------------------------------
-- Q1. Monthly revenue trend: MoM growth % and 3-month moving average
--     Skills: CTE, LAG(), named WINDOW, moving-average frame
-- ---------------------------------------------------------------------
WITH monthly AS (
    SELECT d.year_month,
           COUNT(*)             AS orders,
           SUM(o.payment_value) AS revenue
    FROM fact_orders o
    JOIN dim_date d USING (date_key)
    WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
    GROUP BY d.year_month
)
SELECT year_month,
       orders,
       ROUND(revenue, 0)                                                  AS revenue,
       ROUND(revenue / orders, 2)                                         AS aov,
       ROUND(100.0 * (revenue - LAG(revenue) OVER w) / LAG(revenue) OVER w, 1) AS mom_growth_pct,
       ROUND(AVG(revenue) OVER (ORDER BY year_month
                                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS revenue_3m_avg
FROM monthly
WINDOW w AS (ORDER BY year_month)
ORDER BY year_month;


-- ---------------------------------------------------------------------
-- Q2. Year-over-year: Jan–Aug 2017 vs Jan–Aug 2018, with cumulative (YTD) revenue
--     Skills: conditional aggregation with FILTER, window over aggregates
-- ---------------------------------------------------------------------
WITH m AS (
    SELECT d.year, d.month, SUM(o.payment_value) AS revenue
    FROM fact_orders o
    JOIN dim_date d USING (date_key)
    WHERE o.is_delivered = 1 AND d.year IN (2017, 2018) AND d.month <= 8
    GROUP BY d.year, d.month
)
SELECT month,
       ROUND(SUM(revenue) FILTER (WHERE year = 2017), 0) AS rev_2017,
       ROUND(SUM(revenue) FILTER (WHERE year = 2018), 0) AS rev_2018,
       ROUND(100.0 * (SUM(revenue) FILTER (WHERE year = 2018)
                    / SUM(revenue) FILTER (WHERE year = 2017) - 1), 1)        AS yoy_growth_pct,
       ROUND(SUM(SUM(revenue) FILTER (WHERE year = 2017)) OVER (ORDER BY month), 0) AS ytd_2017,
       ROUND(SUM(SUM(revenue) FILTER (WHERE year = 2018)) OVER (ORDER BY month), 0) AS ytd_2018
FROM m
GROUP BY month
ORDER BY month;


-- ---------------------------------------------------------------------
-- Q3. Category Pareto (80/20) + ABC classification
--     Skills: RANK(), share of total with SUM() OVER (), running cumulative %
-- ---------------------------------------------------------------------
WITH cat AS (
    SELECT p.category,
           COUNT(*)     AS items_sold,
           SUM(i.price) AS revenue
    FROM fact_order_items i
    JOIN dim_product p USING (product_id)
    WHERE i.order_status = 'delivered' AND i.in_analysis_window = 1
    GROUP BY p.category
),
ranked AS (
    SELECT category, items_sold, revenue,
           RANK() OVER (ORDER BY revenue DESC)                           AS rnk,
           100.0 * revenue / SUM(revenue) OVER ()                        AS share_pct,
           100.0 * SUM(revenue) OVER (ORDER BY revenue DESC
                                      ROWS UNBOUNDED PRECEDING)
                 / SUM(revenue) OVER ()                                  AS cum_share_pct
    FROM cat
)
SELECT rnk, category, items_sold,
       ROUND(revenue, 0)       AS revenue,
       ROUND(share_pct, 2)     AS share_pct,
       ROUND(cum_share_pct, 2) AS cum_share_pct,
       CASE WHEN cum_share_pct - share_pct < 80 THEN 'A'   -- categories that build the first 80%
            WHEN cum_share_pct - share_pct < 95 THEN 'B'
            ELSE 'C' END       AS abc_class
FROM ranked
ORDER BY rnk;


-- ---------------------------------------------------------------------
-- Q4. Geography: revenue, AOV, freight burden and delivery time by state
--     Skills: multi-metric aggregation, share of total, NULLIF for safe division
-- ---------------------------------------------------------------------
SELECT c.customer_state,
       COUNT(*)                                                         AS orders,
       COUNT(DISTINCT o.customer_unique_id)                             AS customers,
       ROUND(SUM(o.payment_value), 0)                                   AS revenue,
       ROUND(100.0 * SUM(o.payment_value) / SUM(SUM(o.payment_value)) OVER (), 2) AS revenue_share_pct,
       ROUND(AVG(o.payment_value), 2)                                   AS aov,
       ROUND(100.0 * SUM(o.freight_value) / NULLIF(SUM(o.items_value), 0), 1)    AS freight_pct_of_items,
       ROUND(AVG(o.delivery_days)::numeric, 1)                          AS avg_delivery_days,
       ROUND(100.0 * AVG(o.is_late), 1)                                 AS late_pct
FROM fact_orders o
JOIN dim_customer c USING (customer_unique_id)
WHERE o.is_delivered = 1 AND o.in_analysis_window = 1
GROUP BY c.customer_state
ORDER BY revenue DESC;


-- ---------------------------------------------------------------------
-- Q5. When do customers buy? Day of week x time of day
--     Skills: EXTRACT, pivot with COUNT(*) FILTER
-- ---------------------------------------------------------------------
SELECT d.day_of_week,
       d.day_name,
       COUNT(*) FILTER (WHERE EXTRACT(HOUR FROM o.order_purchase_timestamp) BETWEEN 0  AND 5)  AS night_00_05,
       COUNT(*) FILTER (WHERE EXTRACT(HOUR FROM o.order_purchase_timestamp) BETWEEN 6  AND 11) AS morning_06_11,
       COUNT(*) FILTER (WHERE EXTRACT(HOUR FROM o.order_purchase_timestamp) BETWEEN 12 AND 17) AS afternoon_12_17,
       COUNT(*) FILTER (WHERE EXTRACT(HOUR FROM o.order_purchase_timestamp) BETWEEN 18 AND 23) AS evening_18_23,
       COUNT(*)                                                                                AS total_orders
FROM fact_orders o
JOIN dim_date d USING (date_key)
WHERE o.in_analysis_window = 1
GROUP BY d.day_of_week, d.day_name
ORDER BY d.day_of_week;


-- ---------------------------------------------------------------------
-- Q6. Demand spikes: top 10 days vs their trailing 28-day average
--     Skills: window frame that EXCLUDES the current row, spike ratio
--     (all order statuses: this measures demand, not fulfilled revenue)
-- ---------------------------------------------------------------------
WITH daily AS (
    SELECT d.date, d.day_name,
           COUNT(*)             AS orders,
           SUM(o.payment_value) AS revenue
    FROM fact_orders o
    JOIN dim_date d USING (date_key)
    WHERE o.in_analysis_window = 1
    GROUP BY d.date, d.day_name
),
scored AS (
    SELECT *,
           AVG(orders) OVER (ORDER BY date
                             ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING) AS avg_prev_28d
    FROM daily
)
SELECT date, day_name, orders,
       ROUND(revenue, 0)                          AS revenue,
       ROUND(avg_prev_28d, 1)                     AS avg_prev_28d,
       ROUND(orders / NULLIF(avg_prev_28d, 0), 2) AS spike_ratio
FROM scored
ORDER BY spike_ratio DESC NULLS LAST
LIMIT 10;