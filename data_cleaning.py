from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def get_raw_file(tag: str) -> Path:
    matches = [p for p in RAW_DIR.glob("*.csv") if tag in p.name and not p.name.startswith("live_nav")]
    if not matches:
        raise FileNotFoundError(f"Could not find CSV matching '{tag}' in {RAW_DIR}")
    return matches[0]

def standardize_tx_type(val) -> str:
    if pd.isna(val):
        return "Unknown"
    s = str(val).strip().lower()
    if "sip" in s or "systematic" in s:
        return "SIP"
    if "lump" in s or "one" in s or "purchase" in s:
        return "Lumpsum"
    if "redeem" in s or "redemp" in s or "sell" in s or "withdraw" in s:
        return "Redemption"
    return str(val).strip().title()

def clean_all():
    print("=" * 65)
    print("DAY 2 DATA CLEANING PIPELINE")
    print("=" * 65)

    # 1. fund_master.csv
    fm = pd.read_csv(get_raw_file("01_fund_master"))
    fm["amfi_code"] = pd.to_numeric(fm["amfi_code"], errors="coerce").astype("Int64")
    fm["launch_date"] = pd.to_datetime(fm["launch_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["fund_house", "scheme_name", "category", "sub_category", "plan", "risk_category"]:
        if col in fm.columns:
            fm[col] = fm[col].astype(str).str.strip()
    fm["sub_category"] = fm["sub_category"].replace({"Index/ETF": "Index"})
    fm = fm.drop_duplicates(subset=["amfi_code"]).reset_index(drop=True)
    fm.to_csv(OUT_DIR / "fund_master.csv", index=False)
    print(f"[1/10] fund_master.csv          -> {len(fm):,} rows")

    # 2. nav_history.csv
    nh = pd.read_csv(get_raw_file("02_nav_history"))
    raw_nh_len = len(nh)
    nh["amfi_code"] = pd.to_numeric(nh["amfi_code"], errors="coerce").astype("Int64")
    nh["date"] = pd.to_datetime(nh["date"], errors="coerce")
    nh["nav"] = pd.to_numeric(nh["nav"], errors="coerce")
    nh = nh.dropna(subset=["amfi_code", "date"])
    nh = nh.sort_values(["amfi_code", "date"])
    nh = nh.drop_duplicates(subset=["amfi_code", "date"], keep="last")
    # Forward-fill missing NAVs per scheme for holidays/weekends
    nh["nav"] = nh.groupby("amfi_code")["nav"].ffill()
    invalid_nav = (nh["nav"].isna() | (nh["nav"] <= 0)).sum()
    nh = nh[nh["nav"] > 0].copy()
    nh["date"] = nh["date"].dt.strftime("%Y-%m-%d")
    nh.to_csv(OUT_DIR / "nav_history.csv", index=False)
    print(f"[2/10] nav_history.csv          -> {len(nh):,} rows (raw {raw_nh_len:,}, invalid NAV removed: {invalid_nav})")

    # 3. aum_by_fund_house.csv
    aum = pd.read_csv(get_raw_file("03_aum_by_fund_house"))
    aum["date"] = pd.to_datetime(aum["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    aum["fund_house"] = aum["fund_house"].astype(str).str.strip()
    for col in ["aum_lakh_crore", "aum_crore", "num_schemes"]:
        aum[col] = pd.to_numeric(aum[col], errors="coerce")
    aum = aum.drop_duplicates(subset=["date", "fund_house"]).reset_index(drop=True)
    aum.to_csv(OUT_DIR / "aum_by_fund_house.csv", index=False)
    print(f"[3/10] aum_by_fund_house.csv    -> {len(aum):,} rows")

    # 4. monthly_sip_inflows.csv
    sip = pd.read_csv(get_raw_file("04_monthly_sip_inflows"))
    sip["month"] = pd.to_datetime(sip["month"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"]:
        sip[col] = pd.to_numeric(sip[col], errors="coerce")
    sip = sip.sort_values("month").drop_duplicates(subset=["month"]).reset_index(drop=True)
    sip.to_csv(OUT_DIR / "monthly_sip_inflows.csv", index=False)
    print(f"[4/10] monthly_sip_inflows.csv  -> {len(sip):,} rows")

    # 5. category_inflows.csv
    cat = pd.read_csv(get_raw_file("05_category_inflows"))
    cat["month"] = pd.to_datetime(cat["month"], errors="coerce").dt.strftime("%Y-%m-%d")
    cat["category"] = cat["category"].astype(str).str.strip()
    cat["net_inflow_crore"] = pd.to_numeric(cat["net_inflow_crore"], errors="coerce")
    cat = cat.drop_duplicates(subset=["month", "category"]).reset_index(drop=True)
    cat.to_csv(OUT_DIR / "category_inflows.csv", index=False)
    print(f"[5/10] category_inflows.csv     -> {len(cat):,} rows")

    # 6. industry_folio_count.csv
    fol = pd.read_csv(get_raw_file("06_industry_folio_count"))
    fol["month"] = pd.to_datetime(fol["month"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["total_folios_crore", "equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]:
        fol[col] = pd.to_numeric(fol[col], errors="coerce")
    fol = fol.sort_values("month").drop_duplicates(subset=["month"]).reset_index(drop=True)
    fol.to_csv(OUT_DIR / "industry_folio_count.csv", index=False)
    print(f"[6/10] industry_folio_count.csv -> {len(fol):,} rows")

    # 7. scheme_performance.csv
    sp = pd.read_csv(get_raw_file("07_scheme_performance"))
    sp["amfi_code"] = pd.to_numeric(sp["amfi_code"], errors="coerce").astype("Int64")
    num_cols = [
        "return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct",
        "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
        "max_drawdown_pct", "aum_crore", "expense_ratio_pct", "morningstar_rating"
    ]
    for col in num_cols:
        sp[col] = pd.to_numeric(sp[col], errors="coerce")
    sp["expense_ratio_valid"] = sp["expense_ratio_pct"].between(0.1, 2.5)
    sp["anomaly_flag"] = (
        ~sp["expense_ratio_valid"]
        | sp["return_1yr_pct"].abs().gt(100)
        | sp["return_3yr_pct"].abs().gt(100)
        | sp["return_5yr_pct"].abs().gt(100)
    )
    sp = sp.drop_duplicates(subset=["amfi_code"]).reset_index(drop=True)
    sp.to_csv(OUT_DIR / "scheme_performance.csv", index=False)
    er_out = (~sp["expense_ratio_valid"]).sum()
    anomalies = sp["anomaly_flag"].sum()
    print(f"[7/10] scheme_performance.csv   -> {len(sp):,} rows (expense_ratio outside 0.1-2.5%: {er_out}, anomalies flagged: {anomalies})")

    # 8. investor_transactions.csv
    tx = pd.read_csv(get_raw_file("08_investor_transactions"))
    raw_tx_len = len(tx)
    tx["amfi_code"] = pd.to_numeric(tx["amfi_code"], errors="coerce").astype("Int64")
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"], errors="coerce")
    tx["amount_inr"] = pd.to_numeric(tx["amount_inr"], errors="coerce")
    tx["transaction_type"] = tx["transaction_type"].apply(standardize_tx_type)
    tx["kyc_status"] = tx["kyc_status"].astype(str).str.strip().str.title()
    tx["state"] = tx["state"].astype(str).str.strip()
    tx["city"] = tx["city"].astype(str).str.strip()
    invalid_amt = (tx["amount_inr"].isna() | (tx["amount_inr"] <= 0)).sum()
    tx = tx.dropna(subset=["transaction_date", "amfi_code"])
    tx = tx[tx["amount_inr"] > 0].drop_duplicates().reset_index(drop=True)
    tx["transaction_date"] = tx["transaction_date"].dt.strftime("%Y-%m-%d")
    tx.to_csv(OUT_DIR / "investor_transactions.csv", index=False)
    print(f"[8/10] investor_transactions.csv-> {len(tx):,} rows (raw {raw_tx_len:,}, invalid amt removed: {invalid_amt})")
    print(f"       transaction_type values: {tx['transaction_type'].value_counts().to_dict()}")
    print(f"       kyc_status values:       {tx['kyc_status'].value_counts().to_dict()}")

    # 9. portfolio_holdings.csv
    ph = pd.read_csv(get_raw_file("09_portfolio_holdings"))
    ph["amfi_code"] = pd.to_numeric(ph["amfi_code"], errors="coerce").astype("Int64")
    ph["portfolio_date"] = pd.to_datetime(ph["portfolio_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["weight_pct", "market_value_cr", "current_price_inr"]:
        ph[col] = pd.to_numeric(ph[col], errors="coerce")
    ph = ph.drop_duplicates().reset_index(drop=True)
    ph.to_csv(OUT_DIR / "portfolio_holdings.csv", index=False)
    print(f"[9/10] portfolio_holdings.csv   -> {len(ph):,} rows")

    # 10. benchmark_indices.csv
    bm = pd.read_csv(get_raw_file("10_benchmark_indices"))
    bm["date"] = pd.to_datetime(bm["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    bm["index_name"] = bm["index_name"].astype(str).str.strip()
    bm["close_value"] = pd.to_numeric(bm["close_value"], errors="coerce")
    bm = bm.dropna(subset=["date", "close_value"]).drop_duplicates(subset=["date", "index_name"]).reset_index(drop=True)
    bm.to_csv(OUT_DIR / "benchmark_indices.csv", index=False)
    print(f"[10/10] benchmark_indices.csv   -> {len(bm):,} rows")

    print("\nAll 10 cleaned CSVs saved to data/processed/!")

if __name__ == "__main__":
    clean_all()
