"""Load model outputs (data/outputs/*.parquet) into PostgreSQL schema olist_mart for Power BI.
Re-run safe: each table is replaced."""
import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "outputs"
SCHEMA = "olist_mart"

load_dotenv(ROOT / ".env")
engine = create_engine(URL.create(
    "postgresql+psycopg2",
    username=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", 5432)), database=os.getenv("DB_NAME"),
))

with engine.begin() as con:
    con.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

files = sorted(OUT_DIR.glob("*.parquet"))
print(f"Found {len(files)} files in {OUT_DIR}")
for f in files:
    t0 = time.time()
    df = pd.read_parquet(f)
    for c in df.select_dtypes("bool").columns:          # keep booleans as 0/1 for easy DAX sums
        df[c] = df[c].astype("int8")
    df.to_sql(f.stem, engine, schema=SCHEMA, if_exists="replace", index=False,
              method="multi", chunksize=2000)
    with engine.connect() as con:
        n = con.execute(text(f'SELECT COUNT(*) FROM {SCHEMA}."{f.stem}"')).scalar()
    status = "✅" if n == len(df) else "❌"
    print(f"{status} {SCHEMA}.{f.stem:28s} {n:>8,} rows  ({time.time() - t0:.0f}s)")