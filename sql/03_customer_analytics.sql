-- =====================================================================
-- Phase 2B : Customer Analytics
-- Population: delivered orders, analysis window 2017-01 to 2018-08
-- =====================================================================

-- ---------------------------------------------------------------------
-- B1. How many orders does a customer place? (repeat-purchase distribution)
--     Skills: CTE, CASE bucketing, share of total with SUM() OVER ()
-- ---------------------------------------------------------------------
WITH cust AS (
    SELECT customer_unique_id,
           COUNT(*)           AS n_orders,
           SUM(payment_value) AS revenue
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
    GROUP BY customer_unique_id
)
SELECT CASE WHEN n_orders >= 4 THEN '4+' ELSE n_orders::text END   AS orders_per_customer,
       COUNT(*)                                                     AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)           AS pct_customers,
       ROUND(SUM(revenue), 0)                                       AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2)   AS pct_revenue,
       ROUND(AVG(revenue), 2)                                       AS avg_revenue_per_customer
FROM cust
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- B2. Monthly cohort retention (% of each cohort buying again in month N)
--     Skills: DATE_TRUNC, AGE(), cohort pivot, COUNT(DISTINCT) FILTER,
--             NULL for months not yet observable (right-censoring)
-- ---------------------------------------------------------------------
WITH o AS (
    SELECT customer_unique_id,
           DATE_TRUNC('month', order_purchase_timestamp)::date AS order_month
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
),
firsts AS (
    SELECT customer_unique_id, MIN(order_month) AS cohort_month
    FROM o
    GROUP BY customer_unique_id
),
sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_size
    FROM firsts
    GROUP BY cohort_month
),
activity AS (
    SELECT f.cohort_month,
           o.customer_unique_id,
           (EXTRACT(YEAR  FROM AGE(o.order_month, f.cohort_month)) * 12 +
            EXTRACT(MONTH FROM AGE(o.order_month, f.cohort_month)))::int AS month_n
    FROM o
    JOIN firsts f USING (customer_unique_id)
)
SELECT TO_CHAR(s.cohort_month, 'YYYY-MM') AS cohort,
       s.cohort_size,
       CASE WHEN s.cohort_month <= DATE '2018-07-01' THEN
            ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n = 1)  / s.cohort_size, 2) END AS m1_pct,
       CASE WHEN s.cohort_month <= DATE '2018-06-01' THEN
            ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n = 2)  / s.cohort_size, 2) END AS m2_pct,
       CASE WHEN s.cohort_month <= DATE '2018-05-01' THEN
            ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n = 3)  / s.cohort_size, 2) END AS m3_pct,
       CASE WHEN s.cohort_month <= DATE '2018-02-01' THEN
            ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n = 6)  / s.cohort_size, 2) END AS m6_pct,
       CASE WHEN s.cohort_month <= DATE '2017-08-01' THEN
            ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n = 12) / s.cohort_size, 2) END AS m12_pct,
       ROUND(100.0 * COUNT(DISTINCT a.customer_unique_id) FILTER (WHERE a.month_n >= 1) / s.cohort_size, 2)          AS ever_returned_pct
FROM sizes s
LEFT JOIN activity a USING (cohort_month)
GROUP BY s.cohort_month, s.cohort_size
ORDER BY s.cohort_month;


-- ---------------------------------------------------------------------
-- B3. How long until the 2nd purchase?
--     Skills: ROW_NUMBER(), LEAD() partitioned by customer, interval math
-- ---------------------------------------------------------------------
WITH o AS (
    SELECT customer_unique_id,
           order_purchase_timestamp AS ts,
           ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp) AS rn,
           LEAD(order_purchase_timestamp) OVER (PARTITION BY customer_unique_id
                                                ORDER BY order_purchase_timestamp)             AS next_ts
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
),
gaps AS (
    SELECT EXTRACT(EPOCH FROM (next_ts - ts)) / 86400 AS days_to_2nd
    FROM o
    WHERE rn = 1 AND next_ts IS NOT NULL
)
SELECT CASE WHEN days_to_2nd < 1    THEN '1) same day'
            WHEN days_to_2nd <= 30  THEN '2) 1-30 days'
            WHEN days_to_2nd <= 90  THEN '3) 31-90 days'
            WHEN days_to_2nd <= 180 THEN '4) 91-180 days'
            WHEN days_to_2nd <= 365 THEN '5) 181-365 days'
            ELSE                         '6) 365+ days' END              AS gap_bucket,
       COUNT(*)                                                         AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)               AS pct,
       ROUND(100.0 * SUM(COUNT(*)) OVER (ORDER BY 1) / SUM(COUNT(*)) OVER (), 1) AS cum_pct
FROM gaps
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- B4. RFM segmentation in pure SQL
--     Skills: NTILE() scoring, CASE-based segment rules
--     NOTE: NTILE does NOT work for Frequency here (about 97% of customers
--     have exactly 1 order), so F is scored with business rules instead.
-- ---------------------------------------------------------------------
WITH cust AS (
    SELECT customer_unique_id,
           DATE '2018-09-01' - MAX(order_purchase_timestamp)::date AS recency_days,
           COUNT(*)                                                AS frequency,
           SUM(payment_value)                                      AS monetary
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
    GROUP BY customer_unique_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,   -- 5 = most recent
           CASE WHEN frequency = 1 THEN 1
                WHEN frequency = 2 THEN 3
                ELSE 5 END                            AS f_score,
           NTILE(5) OVER (ORDER BY monetary)          AS m_score    -- 5 = highest spend
    FROM cust
),
segmented AS (
    SELECT *,
           CASE
               WHEN f_score >= 3 AND r_score >= 4 THEN '1. Champions (repeat + recent)'
               WHEN f_score >= 3                  THEN '2. Repeat buyers at risk'
               WHEN r_score >= 4 AND m_score >= 4 THEN '3. New high-value'
               WHEN r_score >= 4                  THEN '4. New low/mid-value'
               WHEN r_score = 3                   THEN '5. Need attention'
               WHEN m_score >= 4                  THEN '6. Lapsed big spenders'
               ELSE                                    '7. Lost / hibernating'
           END AS segment
    FROM scored
)
SELECT segment,
       COUNT(*)                                                   AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)         AS pct_customers,
       ROUND(AVG(recency_days), 0)                                AS avg_recency_days,
       ROUND(AVG(frequency), 2)                                   AS avg_frequency,
       ROUND(AVG(monetary), 2)                                    AS avg_monetary,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue
FROM segmented
GROUP BY segment
ORDER BY segment;


-- ---------------------------------------------------------------------
-- B5. New vs returning customers per month
--     Skills: ROW_NUMBER() to flag first order, conditional aggregation
-- ---------------------------------------------------------------------
WITH o AS (
    SELECT customer_unique_id, order_purchase_timestamp, payment_value,
           ROW_NUMBER() OVER (PARTITION BY customer_unique_id
                              ORDER BY order_purchase_timestamp) AS rn
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
)
SELECT TO_CHAR(DATE_TRUNC('month', order_purchase_timestamp), 'YYYY-MM')     AS year_month,
       COUNT(*) FILTER (WHERE rn = 1)                                         AS new_customer_orders,
       COUNT(*) FILTER (WHERE rn > 1)                                         AS returning_orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE rn > 1) / COUNT(*), 2)            AS returning_orders_pct,
       ROUND(SUM(payment_value) FILTER (WHERE rn > 1), 0)                     AS returning_revenue,
       ROUND(100.0 * SUM(payment_value) FILTER (WHERE rn > 1)
                   / SUM(payment_value), 2)                                   AS returning_revenue_pct
FROM o
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- B6. Revenue concentration: how much do the top 10% of customers bring?
--     Skills: NTILE(10) deciles, cumulative share
-- ---------------------------------------------------------------------
WITH cust AS (
    SELECT customer_unique_id, SUM(payment_value) AS revenue
    FROM olist_dw.fact_orders
    WHERE is_delivered = 1 AND in_analysis_window = 1
    GROUP BY customer_unique_id
),
d AS (
    SELECT revenue, NTILE(10) OVER (ORDER BY revenue DESC) AS decile   -- 1 = top 10%
    FROM cust
)
SELECT decile,
       COUNT(*)                                                                      AS customers,
       ROUND(MIN(revenue), 2)                                                        AS min_spend,
       ROUND(MAX(revenue), 2)                                                        AS max_spend,
       ROUND(SUM(revenue), 0)                                                        AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2)                    AS pct_revenue,
       ROUND(100.0 * SUM(SUM(revenue)) OVER (ORDER BY decile)
                   / SUM(SUM(revenue)) OVER (), 2)                                   AS cum_pct_revenue
FROM d
GROUP BY decile
ORDER BY decile;