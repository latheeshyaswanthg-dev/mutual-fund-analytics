from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROCESSED_DIR = Path("data/processed")
REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RF_ANNUAL = 0.065  # 6.5% RBI repo rate proxy
RF_DAILY = RF_ANNUAL / 252.0
TRADING_DAYS = 252

def compute_cagr(series: pd.Series, years: float) -> float:
    if len(series) < 2 or series.iloc[0] <= 0 or years <= 0:
        return np.nan
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0

def main():
    fm = pd.read_csv(PROCESSED_DIR / "fund_master.csv")
    nh = pd.read_csv(PROCESSED_DIR / "nav_history.csv")
    bm = pd.read_csv(PROCESSED_DIR / "benchmark_indices.csv")

    nh["date"] = pd.to_datetime(nh["date"])
    bm["date"] = pd.to_datetime(bm["date"])
    nh = nh.sort_values(["amfi_code", "date"]).reset_index(drop=True)

    # 1. Daily returns for all 40 schemes
    nh["daily_return"] = nh.groupby("amfi_code")["nav"].pct_change()
    dr_valid = nh["daily_return"].dropna()
    print("=" * 70)
    print("DAILY RETURN DISTRIBUTION (ALL 40 SCHEMES)")
    print("=" * 70)
    print(f"Count: {len(dr_valid):,} | Mean: {dr_valid.mean()*100:.4f}% | Std: {dr_valid.std()*100:.4f}%")
    print(f"Min: {dr_valid.min()*100:.2f}% | Median: {dr_valid.median()*100:.4f}% | Max: {dr_valid.max()*100:.2f}%")

    # Prepare benchmark returns
    bm_pivot = bm.pivot(index="date", columns="index_name", values="close_value").sort_index()
    nifty100_ret = bm_pivot["NIFTY100"].pct_change().dropna()
    nifty50_ret = bm_pivot["NIFTY50"].pct_change().dropna()

    # 2-6. Per-scheme metrics
    perf_rows = []
    ab_rows = []
    meta_map = fm.set_index("amfi_code")

    for code, grp in nh.groupby("amfi_code"):
        g = grp.sort_values("date").set_index("date")
        nav = g["nav"]
        ret = g["daily_return"].dropna()
        end_dt = g.index.max()
        start_dt = g.index.min()
        total_years = (end_dt - start_dt).days / 365.25

        # CAGR 1yr, 3yr, 5yr (uses full ~4.4yr available window for 5yr column if <5yr history)
        nav_1yr = nav[nav.index >= end_dt - pd.DateOffset(years=1)]
        nav_3yr = nav[nav.index >= end_dt - pd.DateOffset(years=3)]
        cagr_1yr = compute_cagr(nav_1yr, 1.0) * 100
        cagr_3yr = compute_cagr(nav_3yr, 3.0) * 100
        cagr_5yr_max = compute_cagr(nav, total_years) * 100

        # Sharpe Ratio: (mean(Rp) - Rf) / Std(Rp) * sqrt(252)
        std_d = ret.std()
        sharpe = ((ret.mean() - RF_DAILY) / std_d) * np.sqrt(TRADING_DAYS) if std_d > 0 else np.nan

        # Sortino Ratio: downside std using negative return days only
        neg_ret = ret[ret < 0]
        down_std = neg_ret.std()
        sortino = ((ret.mean() - RF_DAILY) / down_std) * np.sqrt(TRADING_DAYS) if len(neg_ret) > 1 and down_std > 0 else np.nan

        # Maximum Drawdown & worst drawdown peak-to-trough date range
        running_max = nav.cummax()
        drawdown = nav / running_max - 1.0
        max_dd = drawdown.min()
        trough_date = drawdown.idxmin()
        peak_date = nav.loc[:trough_date].idxmax()

        # OLS regression vs NIFTY100
        aligned = pd.concat([ret.rename("fund"), nifty100_ret.rename("bench")], axis=1).dropna()
        if len(aligned) > 10:
            reg = stats.linregress(aligned["bench"], aligned["fund"])
            alpha_ann = reg.intercept * TRADING_DAYS
            beta = reg.slope
            r_sq = reg.rvalue ** 2
            p_val = reg.pvalue
            tracking_err = (aligned["fund"] - aligned["bench"]).std() * np.sqrt(TRADING_DAYS)
        else:
            alpha_ann = beta = r_sq = p_val = tracking_err = np.nan

        meta = meta_map.loc[code] if code in meta_map.index else {}
        scheme_name = meta["scheme_name"] if "scheme_name" in meta else str(code)
        fund_house = meta["fund_house"] if "fund_house" in meta else ""
        category = meta["category"] if "category" in meta else ""
        exp_ratio = meta["expense_ratio_pct"] if "expense_ratio_pct" in meta else np.nan

        perf_rows.append({
            "amfi_code": code,
            "scheme_name": scheme_name,
            "fund_house": fund_house,
            "category": category,
            "expense_ratio_pct": round(float(exp_ratio), 4) if pd.notna(exp_ratio) else np.nan,
            "cagr_1yr_pct": round(cagr_1yr, 2),
            "cagr_3yr_pct": round(cagr_3yr, 2),
            "cagr_max_window_pct": round(cagr_5yr_max, 2),
            "window_years": round(total_years, 2),
            "ann_volatility_pct": round(std_d * np.sqrt(TRADING_DAYS) * 100, 2),
            "sharpe_ratio": round(sharpe, 3),
            "sortino_ratio": round(sortino, 3),
            "alpha_ann_pct": round(alpha_ann * 100, 2),
            "beta": round(beta, 3),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "dd_peak_date": peak_date.strftime("%Y-%m-%d"),
            "dd_trough_date": trough_date.strftime("%Y-%m-%d"),
        })

        ab_rows.append({
            "amfi_code": code,
            "scheme_name": scheme_name,
            "fund_house": fund_house,
            "category": category,
            "alpha_daily": round(float(reg.intercept), 6) if pd.notna(alpha_ann) else np.nan,
            "alpha_annualized_pct": round(alpha_ann * 100, 2) if pd.notna(alpha_ann) else np.nan,
            "beta": round(beta, 3) if pd.notna(beta) else np.nan,
            "r_squared": round(r_sq, 4) if pd.notna(r_sq) else np.nan,
            "p_value": float(f"{p_val:.4e}") if pd.notna(p_val) else np.nan,
            "tracking_error_pct": round(tracking_err * 100, 2) if pd.notna(tracking_err) else np.nan,
            "n_obs": len(aligned),
        })

    scorecard = pd.DataFrame(perf_rows)
    ab_df = pd.DataFrame(ab_rows).sort_values("alpha_annualized_pct", ascending=False).reset_index(drop=True)

    # 7. Fund Scorecard (0-100)
    # 30% 3yr return rank + 25% Sharpe rank + 20% Alpha rank + 15% expense ratio rank (inv) + 10% max DD rank (inv)
    r_3yr = scorecard["cagr_3yr_pct"].rank(pct=True) * 100
    r_sharpe = scorecard["sharpe_ratio"].rank(pct=True) * 100
    r_alpha = scorecard["alpha_ann_pct"].rank(pct=True) * 100
    r_exp_inv = scorecard["expense_ratio_pct"].rank(pct=True, ascending=False) * 100
    # max_drawdown_pct is negative (e.g. -25% is worse than -5%), so larger value = smaller drawdown = better
    r_dd_inv = scorecard["max_drawdown_pct"].rank(pct=True, ascending=True) * 100

    scorecard["score_0_100"] = (
        0.30 * r_3yr
        + 0.25 * r_sharpe
        + 0.20 * r_alpha
        + 0.15 * r_exp_inv
        + 0.10 * r_dd_inv
    ).round(2)

    scorecard["sharpe_rank"] = scorecard["sharpe_ratio"].rank(ascending=False, method="min").astype(int)
    scorecard = scorecard.sort_values("score_0_100", ascending=False).reset_index(drop=True)
    scorecard.insert(0, "overall_rank", np.arange(1, len(scorecard) + 1))

    scorecard_path = PROCESSED_DIR / "fund_scorecard.csv"
    ab_path = PROCESSED_DIR / "alpha_beta.csv"
    scorecard.to_csv(scorecard_path, index=False)
    ab_df.to_csv(ab_path, index=False)

    print(f"\nSaved {scorecard_path} ({len(scorecard)} funds)")
    print(f"Saved {ab_path} ({len(ab_df)} funds)")

    print("\nTOP 10 FUNDS BY COMPOSITE SCORECARD (0-100):")
    print(scorecard[["overall_rank", "scheme_name", "cagr_3yr_pct", "sharpe_ratio", "sortino_ratio", "alpha_ann_pct", "max_drawdown_pct", "score_0_100"]].head(10).to_string(index=False))

    # 8. Benchmark comparison chart (Top 5 funds vs NIFTY50 & NIFTY100 over 3 years)
    top5 = scorecard.head(5)
    end_dt = nh["date"].max()
    start_3yr = end_dt - pd.DateOffset(years=3)

    plt.figure(figsize=(13, 7))
    for _, row in top5.iterrows():
        code = row["amfi_code"]
        s = nh[(nh["amfi_code"] == code) & (nh["date"] >= start_3yr)].sort_values("date").set_index("date")["nav"]
        if len(s) > 0:
            norm = (s / s.iloc[0]) * 100.0
            label = f"{row['scheme_name'][:32]} (3Y CAGR {row['cagr_3yr_pct']:.1f}%)"
            plt.plot(norm.index, norm.values, linewidth=2.0, label=label)

    for idx_name, style, color in [("NIFTY50", "--", "#111827"), ("NIFTY100", ":", "#dc2626")]:
        b = bm_pivot[idx_name][bm_pivot.index >= start_3yr].dropna()
        norm_b = (b / b.iloc[0]) * 100.0
        plt.plot(norm_b.index, norm_b.values, linestyle=style, color=color, linewidth=2.2, label=f"{idx_name} (Benchmark)")

    plt.title("Top 5 Mutual Funds vs NIFTY 50 & NIFTY 100 — 3-Year Growth of ₹100", fontsize=14, fontweight="bold", pad=12)
    plt.xlabel("Date", fontsize=11)
    plt.ylabel("Normalized Value (Base = 100)", fontsize=11)
    plt.grid(True, alpha=0.3)
    plt.legend(loc="upper left", fontsize=9, frameon=True)
    plt.tight_layout()
    chart_path = REPORTS_DIR / "benchmark_comparison_3yr.png"
    plt.savefig(chart_path, dpi=150)
    plt.close()
    print(f"\nSaved {chart_path}")

    # Tracking error summary for Top 5
    print("\nTOP 5 TRACKING ERROR vs NIFTY100:")
    top5_ab = ab_df[ab_df["amfi_code"].isin(top5["amfi_code"])][["scheme_name", "alpha_annualized_pct", "beta", "tracking_error_pct"]]
    print(top5_ab.to_string(index=False))

if __name__ == "__main__":
    main()
