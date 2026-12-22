from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")
DATA_DIR = Path("data/processed")
REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
TRADING_DAYS = 252

def main():
    fm = pd.read_csv(DATA_DIR / "fund_master.csv")
    nh = pd.read_csv(DATA_DIR / "nav_history.csv")
    tx = pd.read_csv(DATA_DIR / "investor_transactions.csv")
    ph = pd.read_csv(DATA_DIR / "portfolio_holdings.csv")
    sc = pd.read_csv(DATA_DIR / "fund_scorecard.csv")

    nh["date"] = pd.to_datetime(nh["date"])
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])
    nh = nh.sort_values(["amfi_code", "date"])
    nh["daily_return"] = nh.groupby("amfi_code")["nav"].pct_change()

    meta = fm.set_index("amfi_code")

    # 1. Historical VaR (95%) & CVaR (95%) for all 40 schemes
    var_rows = []
    for code, g in nh.groupby("amfi_code"):
        ret = g["daily_return"].dropna()
        var_95 = np.percentile(ret, 5)
        cvar_95 = ret[ret <= var_95].mean()
        m = meta.loc[code] if code in meta.index else {}
        var_rows.append({
            "amfi_code": code,
            "scheme_name": m["scheme_name"] if "scheme_name" in m else str(code),
            "fund_house": m["fund_house"] if "fund_house" in m else "",
            "category": m["category"] if "category" in m else "",
            "var_95_daily_pct": round(var_95 * 100, 3),
            "cvar_95_daily_pct": round(cvar_95 * 100, 3),
            "worst_day_pct": round(ret.min() * 100, 3),
            "daily_std_pct": round(ret.std() * 100, 3),
            "n_obs": len(ret),
        })
    var_df = pd.DataFrame(var_rows).sort_values("var_95_daily_pct", ascending=True).reset_index(drop=True)
    var_df.to_csv(DATA_DIR / "var_cvar_report.csv", index=False)

    # 2. Rolling 90-day Sharpe for top 5 funds
    top5 = sc.head(5)
    fig, ax = plt.subplots(figsize=(13, 6.2))
    for _, row in top5.iterrows():
        code = row["amfi_code"]
        g = nh[nh["amfi_code"] == code].sort_values("date").set_index("date")["daily_return"].dropna()
        roll_sharpe = (g.rolling(90).mean() / g.rolling(90).std()) * np.sqrt(TRADING_DAYS)
        ax.plot(roll_sharpe.index, roll_sharpe.values, linewidth=1.6, label=row["scheme_name"].split(" - ")[0][:28])
    ax.axhline(0, color="#111827", linestyle="--", linewidth=1.0, alpha=0.7)
    ax.set_title("Rolling 90-Day Sharpe Ratio — Top 5 Mutual Funds", fontsize=13, fontweight="bold")
    ax.set_xlabel("Date"); ax.set_ylabel("Annualized 90-Day Sharpe Ratio")
    ax.legend(loc="upper left", fontsize=9, frameon=True)
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "rolling_sharpe_chart.png", dpi=150)
    plt.close(fig)

    # 3. Investor Cohort Analysis (group by first transaction year)
    tx_m = tx.merge(fm[["amfi_code", "scheme_name"]], on="amfi_code", how="left")
    first_yr = tx_m.groupby("investor_id")["transaction_date"].min().dt.year.rename("cohort_year")
    tx_m = tx_m.merge(first_yr, on="investor_id", how="left")

    cohort_rows = []
    for yr, grp in tx_m.groupby("cohort_year"):
        sip_grp = grp[grp["transaction_type"] == "SIP"]
        top_fund = grp["scheme_name"].mode().iloc[0] if not grp["scheme_name"].isna().all() else "N/A"
        cohort_rows.append({
            "cohort_year": int(yr),
            "unique_investors": int(grp["investor_id"].nunique()),
            "total_transactions": int(len(grp)),
            "avg_sip_amount_inr": round(float(sip_grp["amount_inr"].mean()), 2) if len(sip_grp) else 0.0,
            "total_invested_crore": round(float(grp["amount_inr"].sum()) / 1e7, 2),
            "top_fund_preference": top_fund,
        })
    cohort_df = pd.DataFrame(cohort_rows).sort_values("cohort_year").reset_index(drop=True)
    cohort_df.to_csv(DATA_DIR / "cohort_analysis.csv", index=False)

    # 4. SIP Continuity Analysis (investors with 6+ SIP transactions; gap > 35 days = at-risk)
    sip_only = tx[tx["transaction_type"] == "SIP"].sort_values(["investor_id", "transaction_date"]).copy()
    sip_counts = sip_only.groupby("investor_id").size()
    eligible_ids = sip_counts[sip_counts >= 6].index
    sip_el = sip_only[sip_only["investor_id"].isin(eligible_ids)].copy()
    sip_el["gap_days"] = sip_el.groupby("investor_id")["transaction_date"].diff().dt.days
    cont_df = sip_el.groupby("investor_id").agg(
        sip_tx_count=("transaction_date", "count"),
        avg_gap_days=("gap_days", "mean"),
        max_gap_days=("gap_days", "max"),
    ).reset_index()
    cont_df["avg_gap_days"] = cont_df["avg_gap_days"].round(2)
    cont_df["status"] = np.where(cont_df["avg_gap_days"] > 35, "at-risk", "healthy")
    cont_df.to_csv(DATA_DIR / "sip_continuity.csv", index=False)

    # 5. Sector HHI Concentration (across all equity funds)
    eq_codes = set(fm[fm["category"] == "Equity"]["amfi_code"])
    ph_eq = ph[ph["amfi_code"].isin(eq_codes)].copy()
    sec_w = ph_eq.groupby(["amfi_code", "sector"])["weight_pct"].sum().reset_index()
    hhi_rows = []
    for code, g in sec_w.groupby("amfi_code"):
        hhi = float((g["weight_pct"] ** 2).sum())
        top_sec = g.sort_values("weight_pct", ascending=False).iloc[0]
        m = meta.loc[code] if code in meta.index else {}
        label = "Highly Concentrated" if hhi >= 2500 else ("Moderately Concentrated" if hhi >= 1500 else "Well Diversified")
        hhi_rows.append({
            "amfi_code": code,
            "scheme_name": m["scheme_name"] if "scheme_name" in m else str(code),
            "fund_house": m["fund_house"] if "fund_house" in m else "",
            "sector_hhi": round(hhi, 1),
            "num_sectors": int(len(g)),
            "top_sector": top_sec["sector"],
            "top_sector_weight_pct": round(float(top_sec["weight_pct"]), 2),
            "concentration": label,
        })
    hhi_df = pd.DataFrame(hhi_rows).sort_values("sector_hhi", ascending=False).reset_index(drop=True)
    hhi_df.to_csv(DATA_DIR / "sector_hhi.csv", index=False)

    # Bonus chart: Sector HHI comparison
    fig, ax = plt.subplots(figsize=(12, 6.8))
    hhi_plot = hhi_df.sort_values("sector_hhi", ascending=True).tail(15)
    ax.barh(hhi_plot["scheme_name"].str.split(" - ").str[0].str[:32], hhi_plot["sector_hhi"], color="#0284c7")
    ax.axvline(1500, color="#f59e0b", linestyle="--", linewidth=1.2, label="Moderate (1500)")
    ax.axvline(2500, color="#dc2626", linestyle="--", linewidth=1.2, label="High (2500)")
    ax.set_title("Top 15 Most Concentrated Equity Funds — Sector HHI", fontsize=13, fontweight="bold")
    ax.set_xlabel("Herfindahl-Hirschman Index (Σ weight_i²)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "sector_hhi_chart.png", dpi=140)
    plt.close(fig)

    # Summary printouts
    print("=" * 70)
    print("DAY 5 ADVANCED ANALYTICS — VERIFIED RESULTS")
    print("=" * 70)
    print("HIGHEST RISK (Worst 95% Daily VaR):")
    print(var_df[["scheme_name", "var_95_daily_pct", "cvar_95_daily_pct", "worst_day_pct"]].head(5).to_string(index=False))

    print("\nINVESTOR COHORT ANALYSIS:")
    print(cohort_df.to_string(index=False))

    if len(cont_df):
        at_risk = (cont_df["status"] == "at-risk").sum()
        healthy = (cont_df["status"] == "healthy").sum()
        print(f"\nSIP CONTINUITY (6+ SIPs): {len(cont_df):,} investors | Healthy: {healthy:,} ({healthy/len(cont_df)*100:.1f}%) | At-Risk (>35d gap): {at_risk:,} ({at_risk/len(cont_df)*100:.1f}%)")
    else:
        print("\nSIP CONTINUITY (6+ SIPs): 0 eligible investors")

    print("\nSECTOR HHI (Top 5 Most Concentrated Equity Funds):")
    print(hhi_df[["scheme_name", "sector_hhi", "top_sector", "top_sector_weight_pct", "concentration"]].head(5).to_string(index=False))
    print(f"\nLowest HHI (Most Diversified): {hhi_df.iloc[-1]['scheme_name']} (HHI = {hhi_df.iloc[-1]['sector_hhi']})")

if __name__ == "__main__":
    main()
