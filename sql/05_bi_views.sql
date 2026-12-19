-- =====================================================================
-- 05_bi_views.sql : presentation layer for Power BI (re-run safe)
-- olist_dw (star schema) + olist_mart (model outputs)  ->  olist_bi (views)
-- =====================================================================
DROP SCHEMA IF EXISTS olist_bi CASCADE;
CREATE SCHEMA olist_bi;

-- 1) Calendar
CREATE VIEW olist_bi.dim_date AS
SELECT * FROM olist_dw.dim_date;

-- 2) One row per customer: profile + persona/RFM + CLV + repeat score
CREATE VIEW olist_bi.customer_360 AS
SELECT c.*,
       s.first_purchase, s.last_purchase, s.recency_days, s.visits,
       s.monetary            AS lifetime_spend,
       s.avg_order_value, s.avg_review, s.late_share, s.avg_installments,
       s.rfm_segment,
       COALESCE(s.persona, 'Not segmented') AS persona,
       v.customer_type, v.prob_alive, v.exp_purchases_12m,
       v.clv_12m, v.clv_12m_calibrated, v.clv_decile,
       v.repeat_score, v.score_decile AS repeat_decile, v.target_flag AS retention_target
FROM olist_dw.dim_customer c
LEFT JOIN olist_mart.customer_segments s USING (customer_unique_id)
LEFT JOIN olist_mart.customer_clv      v USING (customer_unique_id);

-- 3) One row per seller: location + NLP scorecard
CREATE VIEW olist_bi.seller_360 AS
SELECT d.*,
       n.reviews AS reviewed_orders, n.avg_stars, n.pct_negative, n.pct_late,
       n.avg_sentiment, n.pct_product, n.pct_logistics, n.primary_issue,
       COALESCE(n.action, 'Not scored (<30 reviews)') AS action
FROM olist_dw.dim_seller d
LEFT JOIN olist_mart.seller_nlp_scorecard n USING (seller_id);

-- 4) One row per product: attributes + product-level ABC-XYZ
CREATE VIEW olist_bi.product AS
SELECT p.*,
       COALESCE(p.category, 'unknown')            AS category_key,
       x."ABC"                                    AS product_abc,
       x."XYZ"                                    AS product_xyz,
       COALESCE(x."class", 'not sold in 2018')    AS product_abc_xyz
FROM olist_dw.dim_product p
LEFT JOIN olist_mart.product_abc_xyz x USING (product_id);

-- 5) One row per category: category-level ABC-XYZ
CREATE VIEW olist_bi.category AS
SELECT k.category_key,
       a.revenue   AS revenue_2018,
       a.units     AS units_2018,
       a.cv_weekly,
       COALESCE(a."ABC",   'n/a') AS abc,
       COALESCE(a."XYZ",   'n/a') AS xyz,
       COALESCE(a."class", 'n/a') AS abc_xyz
FROM (SELECT DISTINCT COALESCE(category, 'unknown') AS category_key FROM olist_dw.dim_product) k
LEFT JOIN olist_mart.category_abc_xyz a ON a.category = k.category_key;

-- 6) Facts, restricted to the analysis window (2017-01 .. 2018-08)
CREATE VIEW olist_bi.orders AS
SELECT * FROM olist_dw.fact_orders WHERE in_analysis_window = 1;

CREATE VIEW olist_bi.order_items AS
SELECT i.* FROM olist_dw.fact_order_items i
WHERE i.order_id IN (SELECT order_id FROM olist_dw.fact_orders WHERE in_analysis_window = 1);

CREATE VIEW olist_bi.reviews AS
SELECT * FROM olist_mart.review_sentiment;

-- 7) Forecast (history + 99-day forecast). Standalone table with its own date
CREATE VIEW olist_bi.daily_forecast AS
SELECT ds::date AS forecast_date,
       y          AS actual_orders,
       yhat       AS forecast_orders,
       yhat_lower, yhat_upper, model
FROM olist_mart.daily_order_forecast;

-- ---------- sanity check: run this part separately (highlight + F5) ----------
SELECT 'dim_date' AS view_name, COUNT(*) AS n_rows FROM olist_bi.dim_date
UNION ALL SELECT 'customer_360',   COUNT(*) FROM olist_bi.customer_360
UNION ALL SELECT 'seller_360',     COUNT(*) FROM olist_bi.seller_360
UNION ALL SELECT 'product',        COUNT(*) FROM olist_bi.product
UNION ALL SELECT 'category',       COUNT(*) FROM olist_bi.category
UNION ALL SELECT 'orders',         COUNT(*) FROM olist_bi.orders
UNION ALL SELECT 'order_items',    COUNT(*) FROM olist_bi.order_items
UNION ALL SELECT 'reviews',        COUNT(*) FROM olist_bi.reviews
UNION ALL SELECT 'daily_forecast', COUNT(*) FROM olist_bi.daily_forecast;