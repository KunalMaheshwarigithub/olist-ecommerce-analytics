"""
Load processed Olist parquet files into PostgreSQL (schema: olist_dw).
Run from the project root:  python src/load_to_postgres.py
Safe to re-run: it truncates the tables first.
"""
import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
SCHEMA = "olist_dw"

# Dimensions first, then facts (foreign keys require this order)
LOAD_ORDER = [
    "dim_date", "dim_customer", "dim_product", "dim_seller",
    "fact_orders", "fact_order_items", "fact_payments", "fact_reviews",
]

load_dotenv(ROOT / ".env")
engine = create_engine(URL.create(
    "postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", 5432)),
    database=os.getenv("DB_NAME"),
))


def prepare(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """Fix dtypes so they match the SQL schema."""
    # float columns that only hold whole numbers (e.g. is_late, n_sellers) -> nullable int
    for col in df.select_dtypes("float").columns:
        s = df[col].dropna()
        if len(s) and (s % 1 == 0).all():
            df[col] = df[col].astype("Int64")
    if name == "dim_date":
        df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def main() -> None:
    # 1. sanity: all files present
    missing = [t for t in LOAD_ORDER if not (DATA_DIR / f"{t}.parquet").exists()]
    if missing:
        raise FileNotFoundError(f"Missing parquet files in {DATA_DIR}: {missing}")

    # 2. empty the tables (re-run safe)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(f"{SCHEMA}.{t}" for t in LOAD_ORDER) + " CASCADE"))
    print("🧹 Tables truncated\n")

    # 3. load each table
    file_counts = {}
    for t in LOAD_ORDER:
        start = time.time()
        df = prepare(t, pd.read_parquet(DATA_DIR / f"{t}.parquet"))
        file_counts[t] = len(df)
        df.to_sql(t, engine, schema=SCHEMA, if_exists="append",
                  index=False, method="multi", chunksize=2000)
        print(f"✅ {t:18s} {len(df):>8,} rows   {time.time() - start:5.1f}s")
        del df

    # 4. validate: row counts in DB = row counts in files
    print("\n🔎 Validation")
    with engine.connect() as conn:
        for t in LOAD_ORDER:
            db_n = conn.execute(text(f"SELECT COUNT(*) FROM {SCHEMA}.{t}")).scalar()
            flag = "✅" if db_n == file_counts[t] else "❌"
            print(f"{flag} {t:18s} file={file_counts[t]:>8,}  db={db_n:>8,}")


if __name__ == "__main__":
    main()