"""Export compact, aggregated snapshots of the olist_bi views to app/data/*.parquet for the Streamlit app.

The app reads only these files, so it runs without PostgreSQL (e.g. on Streamlit Community Cloud).
Re-run after reloading the warehouse or the model outputs:  python src/export_app_data.py
"""
import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "data"
OUT.mkdir(parents=True, exist_ok=True)

load_dotenv(ROOT / ".env")
engine = create_engine(URL.create(
    "postgresql+psycopg2",
    username=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 5432)), database=os.getenv("DB_NAME"),
))

THEMES = ["t_not_received", "t_late", "t_missing_partial", "t_wrong_item",
          "t_damaged_defect", "t_quality", "t_service", "t_refund_return"]

QUERIES = {
    # orders/revenue/delivery/review per customer state and month (the app filters and re-aggregates)
    "state_month": """
        WITH items AS (SELECT order_id, SUM(item_total) AS revenue, COUNT(*) AS items
                       FROM olist_bi.order_items GROUP BY order_id)
        SELECT d.year_month, c.customer_state,
               COUNT(*)                                   AS orders,
               COUNT(DISTINCT o.customer_unique_id)       AS customers,
               COALESCE(SUM(i.revenue), 0)                AS revenue,
               COALESCE(SUM(i.items), 0)                  AS items,
               SUM(o.is_delivered)                        AS delivered,
               SUM(o.is_late)                             AS late,
               SUM(CASE WHEN o.is_delivered = 1 THEN o.delivery_days END) AS delivery_days_sum,
               COUNT(o.review_score)                      AS reviews,
               SUM(o.review_score)                        AS review_sum
        FROM olist_bi.orders o
        JOIN olist_bi.dim_date d ON d.date_key = o.date_key
        LEFT JOIN olist_bi.customer_360 c ON c.customer_unique_id = o.customer_unique_id
        LEFT JOIN items i ON i.order_id = o.order_id
        GROUP BY 1, 2""",
    "category_month": """
        SELECT d.year_month, p.category_key AS category,
               SUM(i.item_total) AS revenue, COUNT(*) AS items, COUNT(DISTINCT i.order_id) AS orders
        FROM olist_bi.order_items i
        JOIN olist_bi.orders o  ON o.order_id = i.order_id
        JOIN olist_bi.dim_date d ON d.date_key = o.date_key
        JOIN olist_bi.product p ON p.product_id = i.product_id
        GROUP BY 1, 2""",
    # review score by days early(-)/late(+) against the promised date, delivered orders only
    "delay_reviews": """
        SELECT GREATEST(LEAST(ROUND(delay_days)::int, 20), -20) AS delay_days,
               COUNT(*) AS orders, AVG(review_score) AS avg_review,
               AVG(CASE WHEN review_score <= 2 THEN 1.0 ELSE 0 END) AS share_1_2_star
        FROM olist_bi.orders
        WHERE is_delivered = 1 AND delay_days IS NOT NULL AND review_score IS NOT NULL
        GROUP BY 1""",
    "theme_by_star": f"""
        SELECT review_score, COUNT(*) AS reviews_with_text,
               {", ".join(f"AVG({t}::float) AS {t}" for t in THEMES)},
               AVG(CASE WHEN sentiment = 'negative' THEN 1.0 ELSE 0 END) AS share_negative
        FROM olist_bi.reviews WHERE has_text = 1
        GROUP BY 1""",
    "customers": """
        SELECT customer_unique_id, customer_state, persona, rfm_segment, is_repeat,
               lifetime_spend, visits, avg_review, late_share, clv_12m_calibrated,
               repeat_score, repeat_decile, retention_target
        FROM olist_bi.customer_360 WHERE persona <> 'Not segmented'""",
    "sellers": """
        WITH s AS (SELECT seller_id, SUM(item_total) AS revenue, COUNT(DISTINCT order_id) AS orders
                   FROM olist_bi.order_items GROUP BY seller_id)
        SELECT v.seller_id, v.seller_city, v.seller_state, v.reviewed_orders, v.avg_stars,
               v.pct_negative, v.pct_late, v.avg_sentiment, v.pct_product, v.pct_logistics,
               v.primary_issue, v.action, s.revenue, s.orders
        FROM olist_bi.seller_360 v LEFT JOIN s USING (seller_id)
        WHERE v.reviewed_orders IS NOT NULL""",
    "forecast": "SELECT * FROM olist_bi.daily_forecast ORDER BY forecast_date",
    "categories_abc": "SELECT * FROM olist_bi.category WHERE abc_xyz <> 'n/a'",
}

for name, sql in QUERIES.items():
    t0 = time.time()
    df = pd.read_sql(sql, engine)
    for c in df.select_dtypes("float").columns:
        df[c] = df[c].astype("float32")
    path = OUT / f"{name}.parquet"
    df.to_parquet(path, index=False, compression="zstd")
    print(f"{name:16s} {len(df):>7,} rows  {path.stat().st_size / 1e6:5.2f} MB  ({time.time() - t0:.0f}s)")
