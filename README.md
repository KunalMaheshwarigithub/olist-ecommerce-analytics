# Olist E-Commerce Analytics: customers, demand and reviews

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://olist-ecommerce-analytics-kunal.streamlit.app)

**Live demo:** [olist-ecommerce-analytics-kunal.streamlit.app](https://olist-ecommerce-analytics-kunal.streamlit.app)

An end-to-end analytics project on the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): about 99k orders from 96k customers on a Brazilian marketplace, Jan 2017 to Aug 2018. It covers a warehouse, SQL, statistics, machine learning and NLP, and ends in a Power BI dashboard and a Streamlit app.

It answers three business questions:

1. **Customer intelligence.** Who are the customers, what are they worth, and who will buy again? This uses RFM, K-Means personas, BG/NBD + Gamma-Gamma CLV and a repeat-purchase model.
2. **Demand forecasting.** How many orders should operations plan for on Black Friday 2018, and how should stock be managed? This uses Prophet, SARIMA and LightGBM, plus an ABC-XYZ inventory classification.
3. **Review NLP.** Why do customers leave bad reviews, and which sellers cause them? This uses multilingual transformer sentiment, a complaint-theme taxonomy and a seller scorecard.

![Streamlit app: executive overview](reports/images/dashboard/streamlit_overview.jpg)

## Headline findings

| | Finding | So what |
|---|---|---|
| Retention | **97% of customers buy only once**, and the returning share stays flat at about 3%. Revenue plateaued near R$ 1M a month in 2018. | Growth has come from acquisition alone. Retention is the lever. |
| Personas | **Premium Installment Shoppers** are 20% of customers but **43% of revenue**. **Loyal Repeaters** (2%) are worth about 3x the average 12-month CLV. | Protect the premium segment and win back the "Delivery-Burned" 15%. |
| Delivery → reviews | On-time orders average **4.2-4.4 stars**. Orders **4+ days late** fall to **about 2.6 stars or lower**, and most of those reviews are 1-2 stars. | Bad reviews are a logistics problem more than a product problem. |
| Why 1-2★ | "Not received" makes up **31%** of complaint themes. Missing-item complaints rise from **2.1%** on single-item orders to **39.7%** on orders split across 2+ sellers. | The review survey arrives before the parcel. Split shipments look like missing items. |
| Sellers | Of 628 sellers with 30+ reviews, **37 are flagged for product issues** and **35 for logistics**. | Send each flagged seller to a different team (catalogue vs carriers). |
| Forecast | Prophet (holdout WAPE **17.6%** vs 23.4% for seasonal naive) forecasts about **1,473 orders on Black Friday 2018**, roughly 6x a normal day. SARIMA forecasts about 790. | Plan capacity for the 80% interval (1,388-1,540), and treat it as a scenario. |
| Inventory | **15 AX categories = 75.5%** of 2018 revenue. **99.8% of products** sell too erratically (Z) to forecast one by one. | Forecast and set stock at category level, not SKU level. |

## Architecture

```mermaid
flowchart LR
    A[Kaggle: raw Olist CSVs] --> B[Kaggle notebooks<br/>audit · ETL · EDA · ML · NLP]
    B -->|parquet| C[(PostgreSQL<br/>olist_dw star schema)]
    B -->|model outputs parquet| D[(olist_mart<br/>8 model tables)]
    C --> E[(olist_bi<br/>9 reporting views)]
    D --> E
    E --> F[Power BI dashboard<br/>PBIP + TMDL + PBIR]
    E -->|src/export_app_data.py| G[app/data/*.parquet]
    G --> H[Streamlit app]
```

The laptop has 8 GB of RAM, so the notebooks (ETL, clustering, CLV, forecasting, transformer NLP) ran on **Kaggle**. PostgreSQL, Power BI and Streamlit run locally. The Streamlit app reads small parquet snapshots (about 2.4 MB), so it runs **without a database** and can be deployed as is.

## Project phases

| Phase | What | Where |
|---|---|---|
| 0 | Setup and data audit (nulls, keys, date ranges, duplicates) | [notebook 01](notebooks/ecom-olist-01-data-audit.ipynb) |
| 1 | ETL to a star schema (4 dimensions, 4 facts) and load into PostgreSQL | [notebook 02](notebooks/ecom-olist-02-cleaning-etl.ipynb), `sql/01_create_schema.sql`, `src/load_to_postgres.py` |
| 2 | SQL analytics: growth, cohorts, Pareto/ABC, geography, seller scorecard | `sql/02-04_*.sql`, results in `sql/results/` |
| 3 | EDA and statistics: delivery vs review, seasonality, Black Friday effect | [notebook 03](notebooks/ecom-olist-03-eda-statistics.ipynb) |
| 4 | Customer analytics: RFM, K-Means personas, repeat-purchase model, CLV | [notebook 04](notebooks/ecom-olist-04-rfm-segmentation.ipynb), [notebook 05](notebooks/ecom-olist-05-clv-churn-model.ipynb) |
| 5 | Demand forecasting and ABC-XYZ inventory classes | [notebook 06](notebooks/ecom-olist-06-demand-forecasting.ipynb) |
| 6 | Review NLP: sentiment, complaint themes, seller NLP scorecard | [notebook 07](notebooks/ecom-olist-07-review-nlp-sentiment.ipynb) |
| 7 | BI layer (`olist_mart`, `olist_bi`) and Power BI dashboard | `src/load_outputs_to_postgres.py`, `sql/05_bi_views.sql`, `dashboards/` |
| 8 | Streamlit app and this README | `app/`, `src/export_app_data.py` |

### Methods and model results

**Customer analytics (Phase 4)**
- Same-day orders are merged into one "visit", because 30.5% of apparent repeat orders were split checkouts.
- RFM segments feed into K-Means (k chosen by elbow and silhouette). The result is 4 personas: Satisfied Low-Ticket Buyers, Premium Installment Shoppers, Delivery-Burned and Loyal Repeaters.
- The repeat model predicts a **second purchase within 180 days of the first** (83% of true repeats fall inside that window). It uses a time-based split, and because only about 2% are positive, it is judged on lift.
  - Logistic regression beat XGBoost: AUC **0.58** [0.555-0.613], **1.7x lift** in the top decile.
  - A `purchase_month` feature leaked the Black Friday effect, so it was replaced with `bf_within_180`.
  - The model ranks customers for a campaign. It does not predict who will return.
- BG/NBD + Gamma-Gamma CLV gives a raw 12-month value of R$ 438K. On the holdout it over-predicted repeat buyers, so it was calibrated per frequency group to **R$ 384K**.

**Forecasting (Phase 5)**
- Daily orders, with an 8-week holdout. Prophet v2 models events: the May 2018 truckers' strike, the World Cup, Mother's and Father's Day weeks, and per-day Black Friday dummies.
  - Result: **WAPE 17.6%, bias +0.9%**.
  - Prophet v1 under-forecast by about 15%, because the strike bent its trend.
  - LightGBM was the weakest model.
- ABC uses cumulative 2018 revenue (A to 80%, B to 95%). XYZ uses the coefficient of variation of weekly units (X < 0.5, Y 0.5-1, Z > 1).

**Review NLP (Phase 6)**
- Sentiment comes from `cardiffnlp/twitter-xlm-roberta-base-sentiment` on 42k Portuguese review texts. It agrees with the star rating 73% of the time, with Spearman ρ = 0.72.
- Complaint themes come from a Portuguese keyword taxonomy: not received, missing/partial, refund, quality, service, late, damaged and wrong item.
- Adding a mention of missing items cuts the odds ratio of a negative review for multi-item orders from 3.45 to 2.29. This shows the split-shipment effect.

The figures from the notebooks are in [`reports/images/`](reports/images). For example: [cohort retention](reports/images/05_cohort_retention.png), [gains chart](reports/images/06_gains_chart.png), [forecast holdout](reports/images/11b_forecast_holdout_v2.png), [ABC-XYZ matrix](reports/images/13_abc_xyz_matrix.png), [split shipments](reports/images/16_split_shipment.png) and [seller scorecard](reports/images/18_seller_nlp_scorecard.png).

## Power BI dashboard

There are 4 report pages: Executive overview, Customers & retention, Delivery & reviews, and Forecast & inventory. Each has a "Key insight" line. There are also two hidden pages:
- **Seller detail**, a drill-through from any seller.
- **State tooltip**, a report-page tooltip on the state charts that shows a state snapshot card.

The model has 64 DAX measures. The full report is in [`reports/olist_dashboard.pdf`](reports/olist_dashboard.pdf).

| | |
|---|---|
| ![Executive overview](reports/images/dashboard/01_executive_overview.png) | ![Customers & retention](reports/images/dashboard/02_customers_retention.png) |
| ![Delivery & reviews](reports/images/dashboard/03_delivery_reviews.png) | ![Forecast & inventory](reports/images/dashboard/04_forecast_inventory.png) |

The dashboard is saved as a **PBIP project**: a TMDL semantic model and a PBIR report, so it can be read and diffed in git. The pages and measures are generated by scripts in [`dashboards/build_scripts/`](dashboards/build_scripts):
- `rebuild_model.py`: the semantic model and measures.
- `build_report.py`: the pages and visuals.
- `check_refs.py`: checks that every field a visual uses exists in the model.

**To explore the dashboard:** download [`dashboards/olist_dashboard.pbix`](dashboards/olist_dashboard.pbix) (48 MB) and open it in [Power BI Desktop](https://www.microsoft.com/power-bi/desktop) (free, Windows). The data is already imported, so it works without a database. To edit the model or rebuild it from PostgreSQL, open `dashboards/olist_dashboard.pbip` instead and click **Refresh**.

## Streamlit app

There are five pages, each with filters:

- **Overview:** KPIs by year and state, monthly revenue, late-delivery rate, and a state table.
- **Customers & retention:** personas, RFM segments, and a **retention target list** you can tune (top-% slider, state and persona filters) and download as CSV.
- **Demand forecast:** the forecast with its 80% band, a date range, and a **capacity input** that flags days likely to exceed it.
- **Delivery, reviews & sellers:** review score by days late, complaint themes by star rating, and a filterable seller scorecard with CSV export.
- **Inventory (ABC-XYZ):** a revenue-share heatmap, a stocking policy per class, and a category drill-down.

## Run it locally

Requires Python 3.12. Commands are for Windows PowerShell.

```powershell
git clone <this-repo-url>
cd ecommerce-analytics
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Streamlit app only (no database needed).** You can also use the [hosted version](https://olist-ecommerce-analytics-kunal.streamlit.app).

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

**Full pipeline (needs PostgreSQL):**

1. Run the Kaggle notebooks, and put the `processed` parquets in `data/processed/` and the model outputs in `data/outputs/`.
2. Copy `.env.example` to `.env` and fill in your PostgreSQL connection details.
3. Create the database `olist_analytics` and run `sql/01_create_schema.sql`.
4. Load the warehouse with `python src/load_to_postgres.py`.
5. Load the model outputs with `python src/load_outputs_to_postgres.py`.
6. Run `sql/05_bi_views.sql` to create the reporting views.
7. Refresh the app snapshots with `python src/export_app_data.py`.
8. Open the Power BI project and click **Refresh**. It connects to `localhost:5432/olist_analytics`.

## Repository layout

```
app/                    Streamlit app (streamlit_app.py, views/, common.py, data/ snapshots)
dashboards/             Power BI PBIP project + build_scripts/
reports/                olist_dashboard.pdf, images/ (notebook figures + dashboard pages)
sql/                    01 schema, 02-04 analysis queries, 05 BI views, results/ (query outputs)
src/                    load_to_postgres.py, load_outputs_to_postgres.py, export_app_data.py
notebooks/              Kaggle notebooks 01-07 (audit, ETL, EDA, RFM, CLV/repeat model, forecasting, NLP)
data/                   raw / processed / outputs (git-ignored)
```

## Data and licence

The data is the Olist public dataset, released on Kaggle under CC BY-NC-SA 4.0. Customer and seller IDs in it are already anonymised hashes. This project is for portfolio and educational use.
