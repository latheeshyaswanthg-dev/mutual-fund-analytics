from pathlib import Path
import sqlite3
import pandas as pd
from sqlalchemy import create_engine, text

PROCESSED_DIR = Path("data/processed")
DB_PATH = Path("bluestock_mf.db")
SCHEMA_PATH = Path("sql/schema.sql")

def build_dim_date(date_series_list: list[pd.Series]) -> pd.DataFrame:
    all_dates = pd.concat(date_series_list, ignore_index=True).dropna().unique()
    dt = pd.to_datetime(all_dates, errors="coerce").dropna().sort_values()
    return pd.DataFrame({
        "date": dt.strftime("%Y-%m-%d"),
        "year": dt.year,
        "quarter": dt.quarter,
        "month": dt.month,
        "month_name": dt.strftime("%B"),
        "day": dt.day,
        "day_of_week": dt.strftime("%A"),
    }).drop_duplicates(subset=["date"]).reset_index(drop=True)

def main():
    if DB_PATH.exists():
        DB_PATH.unlink()

    # 1. Create star schema tables with PKs and FKs
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(schema_sql)

    # 2. Load cleaned CSVs
    fm = pd.read_csv(PROCESSED_DIR / "fund_master.csv")
    nh = pd.read_csv(PROCESSED_DIR / "nav_history.csv")
    tx = pd.read_csv(PROCESSED_DIR / "investor_transactions.csv")
    sp = pd.read_csv(PROCESSED_DIR / "scheme_performance.csv")
    aum = pd.read_csv(PROCESSED_DIR / "aum_by_fund_house.csv")
    sip = pd.read_csv(PROCESSED_DIR / "monthly_sip_inflows.csv")
    cat = pd.read_csv(PROCESSED_DIR / "category_inflows.csv")
    fol = pd.read_csv(PROCESSED_DIR / "industry_folio_count.csv")
    ph = pd.read_csv(PROCESSED_DIR / "portfolio_holdings.csv")
    bm = pd.read_csv(PROCESSED_DIR / "benchmark_indices.csv")

    # Convert booleans to ints for SQLite
    sp["expense_ratio_valid"] = sp["expense_ratio_valid"].astype(int)
    sp["anomaly_flag"] = sp["anomaly_flag"].astype(int)

    dim_date = build_dim_date([nh["date"], tx["transaction_date"], aum["date"], bm["date"], ph["portfolio_date"]])

    # 3. Load via SQLAlchemy create_engine + df.to_sql()
    engine = create_engine(f"sqlite:///{DB_PATH}")
    table_map = [
        ("dim_fund", fm),
        ("dim_date", dim_date),
        ("fact_nav", nh),
        ("fact_transactions", tx),
        ("fact_performance", sp),
        ("fact_aum", aum),
        ("monthly_sip_inflows", sip),
        ("category_inflows", cat),
        ("industry_folio_count", fol),
        ("portfolio_holdings", ph),
        ("benchmark_indices", bm),
    ]

    print("=" * 65)
    print(f"LOADING INTO {DB_PATH} & VERIFYING ROW COUNTS")
    print("=" * 65)
    all_match = True
    with engine.begin() as conn:
        conn.execute(text("PRAGMA foreign_keys = OFF;"))
        for table_name, df in table_map:
            df.to_sql(table_name, con=conn, if_exists="append", index=False)
            db_count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            status = "OK" if db_count == len(df) else "MISMATCH"
            if status != "OK":
                all_match = False
            print(f"{table_name:<24} CSV: {len(df):>7,} | SQLite: {db_count:>7,} | {status}")
        conn.execute(text("PRAGMA foreign_keys = ON;"))

    print("\n" + ("ALL ROW COUNTS MATCH!" if all_match else "CHECK MISMATCHES ABOVE!"))

if __name__ == "__main__":
    main()
