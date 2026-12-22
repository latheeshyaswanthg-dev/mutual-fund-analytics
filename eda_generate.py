from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")
DATA_DIR = Path("data/processed")
CHARTS_DIR = Path("reports/eda_charts")
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

def main():
    fm = pd.read_csv(DATA_DIR / "fund_master.csv")
    nh = pd.read_csv(DATA_DIR / "nav_history.csv")
    aum = pd.read_csv(DATA_DIR / "aum_by_fund_house.csv")
    sip = pd.read_csv(DATA_DIR / "monthly_sip_inflows.csv")
    cat = pd.read_csv(DATA_DIR / "category_inflows.csv")
    tx = pd.read_csv(DATA_DIR / "investor_transactions.csv")
    fol = pd.read_csv(DATA_DIR / "industry_folio_count.csv")
    ph = pd.read_csv(DATA_DIR / "portfolio_holdings.csv")

    nh["date"] = pd.to_datetime(nh["date"])
    aum["date"] = pd.to_datetime(aum["date"])
    sip["month"] = pd.to_datetime(sip["month"])
    cat["month"] = pd.to_datetime(cat["month"])
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])
    fol["month"] = pd.to_datetime(fol["month"])

    nh = nh.sort_values(["amfi_code", "date"])
    nh["daily_return"] = nh.groupby("amfi_code")["nav"].pct_change()
    sip_tx = tx[tx["transaction_type"] == "SIP"].copy()

    # 1. NAV Trend (all 40 schemes) with 2023 bull run & 2024 correction highlights
    fig, ax = plt.subplots(figsize=(13, 6))
    for code, g in nh.groupby("amfi_code"):
        ax.plot(g["date"], g["nav"], linewidth=0.7, alpha=0.65)
    ax.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31"), color="#bbf7d0", alpha=0.35, label="2023 Bull Run")
    ax.axvspan(pd.Timestamp("2024-09-01"), pd.Timestamp("2024-12-31"), color="#fecaca", alpha=0.35, label="Late-2024 Market Correction")
    ax.set_title("Chart 01: Daily NAV Trend — All 40 Schemes (2022–2026)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Date"); ax.set_ylabel("NAV (INR)")
    ax.legend(loc="upper left")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "01_nav_trend_all_schemes.png", dpi=140); plt.close(fig)

    # 2. Average Normalized NAV Growth by Category (Equity vs Debt)
    nh_cat = nh.merge(fm[["amfi_code", "category"]], on="amfi_code", how="left")
    nh_cat["norm_nav"] = nh_cat.groupby("amfi_code")["nav"].transform(lambda s: (s / s.iloc[0]) * 100)
    cat_avg = nh_cat.groupby(["date", "category"])["norm_nav"].mean().unstack()
    fig, ax = plt.subplots(figsize=(12, 5.5))
    cat_avg.plot(ax=ax, linewidth=2.2)
    ax.set_title("Chart 02: Average Normalized NAV Growth by Category (Base = 100)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Date"); ax.set_ylabel("Index (Base = 100)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "02_nav_growth_by_category.png", dpi=140); plt.close(fig)

    # 3. AUM Growth Grouped Bar Chart (Fund House x Year 2022-2025)
    aum["year"] = aum["date"].dt.year
    aum_yr = aum[aum["year"].between(2022, 2025)].groupby(["fund_house", "year"])["aum_lakh_crore"].max().reset_index()
    top_order = aum_yr.groupby("fund_house")["aum_lakh_crore"].max().sort_values(ascending=False).index
    fig, ax = plt.subplots(figsize=(13, 6.5))
    sns.barplot(data=aum_yr, x="fund_house", y="aum_lakh_crore", hue="year", order=top_order, palette="viridis", ax=ax)
    ax.set_title("Chart 03: AUM Growth by Fund House (2022–2025) — Highlighting SBI Dominance", fontsize=13, fontweight="bold")
    ax.set_xlabel("Fund House"); ax.set_ylabel("AUM (₹ Lakh Crore)")
    plt.xticks(rotation=30, ha="right")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "03_aum_growth_by_fund_house.png", dpi=140); plt.close(fig)

    # 4. Latest AUM Market Share Horizontal Bar
    latest_aum = aum[aum["date"] == aum["date"].max()].sort_values("aum_crore", ascending=True)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    colors = ["#2563eb" if "SBI" in fh else "#64748b" for fh in latest_aum["fund_house"]]
    ax.barh(latest_aum["fund_house"], latest_aum["aum_lakh_crore"], color=colors)
    for idx, val in enumerate(latest_aum["aum_lakh_crore"]):
        ax.text(val + 0.1, idx, f"₹{val:.2f}L Cr", va="center", fontsize=9)
    ax.set_title(f"Chart 04: Latest AUM by Fund House ({aum['date'].max().strftime('%b %Y')})", fontsize=13, fontweight="bold")
    ax.set_xlabel("AUM (₹ Lakh Crore)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "04_latest_aum_by_fund_house.png", dpi=140); plt.close(fig)

    # 5. Monthly SIP Inflow Time-Series with Peak Annotation
    sip = sip.sort_values("month")
    peak_row = sip.loc[sip["sip_inflow_crore"].idxmax()]
    fig, ax = plt.subplots(figsize=(13, 5.8))
    ax.plot(sip["month"], sip["sip_inflow_crore"], color="#1d4ed8", linewidth=2.4, marker="o", markersize=3.5)
    ax.fill_between(sip["month"], sip["sip_inflow_crore"], color="#bfdbfe", alpha=0.35)
    ax.annotate(
        f"All-Time High: ₹{peak_row['sip_inflow_crore']:,.0f} Cr\n({peak_row['month'].strftime('%b %Y')})",
        xy=(peak_row["month"], peak_row["sip_inflow_crore"]),
        xytext=(peak_row["month"] - pd.DateOffset(months=12), peak_row["sip_inflow_crore"] * 0.92),
        arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.5),
        fontsize=9.5, fontweight="bold", color="#b91c1c",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#fef2f2", edgecolor="#ef4444")
    )
    ax.set_title("Chart 05: Monthly SIP Inflow Trend (Jan 2022 – Dec 2025)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Month"); ax.set_ylabel("SIP Inflow (₹ Crore)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "05_monthly_sip_inflow_trend.png", dpi=140); plt.close(fig)

    # 6. Active SIP Accounts & YoY Growth Dual Axis
    fig, ax1 = plt.subplots(figsize=(12, 5.5))
    ax1.bar(sip["month"], sip["active_sip_accounts_crore"], width=20, color="#93c5fd", label="Active SIP Accounts (Cr)")
    ax1.set_ylabel("Active SIP Accounts (Crore)", color="#1d4ed8")
    ax2 = ax1.twinx()
    ax2.plot(sip["month"], sip["yoy_growth_pct"], color="#dc2626", linewidth=2.0, label="YoY Growth (%)")
    ax2.set_ylabel("YoY Growth (%)", color="#dc2626")
    ax1.set_title("Chart 06: Active SIP Accounts vs YoY Growth Rate", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "06_sip_accounts_vs_yoy.png", dpi=140); plt.close(fig)

    # 7. Category Inflow Heatmap
    cat_piv = cat.pivot_table(index="category", columns=cat["month"].dt.strftime("%Y-%m"), values="net_inflow_crore", aggfunc="sum")
    fig, ax = plt.subplots(figsize=(15, 5.2))
    sns.heatmap(cat_piv, cmap="RdYlGn", center=0, linewidths=0.2, ax=ax, cbar_kws={"label": "Net Inflow (₹ Crore)"})
    ax.set_title("Chart 07: Monthly Category Net Inflow Heatmap (₹ Crore)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Month"); ax.set_ylabel("Category")
    plt.xticks(rotation=45, ha="right", fontsize=7)
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "07_category_inflow_heatmap.png", dpi=140); plt.close(fig)

    # 8. Cumulative Net Inflow by Category
    cat_tot = cat.groupby("category")["net_inflow_crore"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(10, 5))
    sns.barplot(x=cat_tot.index, y=cat_tot.values, hue=cat_tot.index, palette="Set2", legend=False, ax=ax)
    ax.set_title("Chart 08: Total Cumulative Net Inflow by Category (₹ Crore)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Category"); ax.set_ylabel("Net Inflow (₹ Crore)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "08_total_inflow_by_category.png", dpi=140); plt.close(fig)

    # 9. Investor Age Group Distribution Pie Chart
    age_counts = tx["age_group"].value_counts()
    fig, ax = plt.subplots(figsize=(7.5, 6))
    ax.pie(age_counts.values, labels=age_counts.index, autopct="%1.1f%%", startangle=140, colors=sns.color_palette("pastel"))
    ax.set_title("Chart 09: Investor Distribution by Age Group", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "09_age_group_distribution.png", dpi=140); plt.close(fig)

    # 10. SIP Amount Box Plot by Age Group
    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.boxplot(data=sip_tx, x="age_group", y="amount_inr", order=sorted(sip_tx["age_group"].dropna().unique()), palette="Blues", ax=ax, showfliers=False)
    ax.set_title("Chart 10: SIP Amount Distribution by Age Group (Outliers Hidden)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Age Group"); ax.set_ylabel("SIP Amount (INR)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "10_sip_amount_by_age_boxplot.png", dpi=140); plt.close(fig)

    # 11. Investor Gender Split
    gender_counts = tx["gender"].value_counts()
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.pie(gender_counts.values, labels=gender_counts.index, autopct="%1.1f%%", startangle=90, colors=["#60a5fa", "#f472b6", "#a78bfa"][:len(gender_counts)])
    ax.set_title("Chart 11: Investor Gender Split", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "11_investor_gender_split.png", dpi=140); plt.close(fig)

    # 12. Payment Mode Distribution
    pm_counts = tx["payment_mode"].value_counts()
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.barplot(x=pm_counts.index, y=pm_counts.values, hue=pm_counts.index, palette="muted", legend=False, ax=ax)
    ax.set_title("Chart 12: Transactions by Payment Mode", fontsize=13, fontweight="bold")
    ax.set_xlabel("Payment Mode"); ax.set_ylabel("Transaction Count")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "12_payment_mode_distribution.png", dpi=140); plt.close(fig)

    # 13. Horizontal Bar Chart of SIP Amount by State
    state_sip = sip_tx.groupby("state")["amount_inr"].sum().sort_values(ascending=True) / 1e7
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.barh(state_sip.index, state_sip.values, color="#0f766e")
    for idx, val in enumerate(state_sip.values):
        ax.text(val + state_sip.max() * 0.01, idx, f"₹{val:.2f} Cr", va="center", fontsize=8.5)
    ax.set_title("Chart 13: Total SIP Amount by State (₹ Crore)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Total SIP Amount (₹ Crore)")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "13_sip_amount_by_state.png", dpi=140); plt.close(fig)

    # 14. T30 vs B30 City Tier Pie Chart
    tier_counts = tx["city_tier"].value_counts()
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.pie(tier_counts.values, labels=tier_counts.index, autopct="%1.1f%%", startangle=140, colors=["#34d399", "#fbbf24"])
    ax.set_title("Chart 14: T30 vs B30 City Tier Transaction Share", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "14_t30_vs_b30_city_tier.png", dpi=140); plt.close(fig)

    # 15. Folio Count Growth Line Chart with Milestones
    fol = fol.sort_values("month")
    fig, ax = plt.subplots(figsize=(12, 5.8))
    ax.plot(fol["month"], fol["total_folios_crore"], color="#4f46e5", linewidth=2.6, marker="o", markersize=5, label="Total Folios")
    ax.plot(fol["month"], fol["equity_folios_crore"], color="#059669", linewidth=1.8, linestyle="--", label="Equity Folios")
    f_start, f_end = fol.iloc[0], fol.iloc[-1]
    ax.annotate(f"{f_start['total_folios_crore']:.2f} Cr\n({f_start['month'].strftime('%b %Y')})",
                xy=(f_start["month"], f_start["total_folios_crore"]),
                xytext=(f_start["month"] + pd.DateOffset(months=2), f_start["total_folios_crore"] - 1.5),
                arrowprops=dict(arrowstyle="->", color="#1e293b"), fontsize=9, fontweight="bold")
    ax.annotate(f"{f_end['total_folios_crore']:.2f} Cr\n({f_end['month'].strftime('%b %Y')})",
                xy=(f_end["month"], f_end["total_folios_crore"]),
                xytext=(f_end["month"] - pd.DateOffset(months=8), f_end["total_folios_crore"] - 1.5),
                arrowprops=dict(arrowstyle="->", color="#1e293b"), fontsize=9, fontweight="bold")
    ax.set_title("Chart 15: Industry Folio Count Growth (Crore)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Month"); ax.set_ylabel("Folios (Crore)"); ax.legend(loc="upper left")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "15_folio_count_growth.png", dpi=140); plt.close(fig)

    # 16. NAV Daily Return Correlation Matrix (10 selected funds)
    sc = pd.read_csv(DATA_DIR / "fund_scorecard.csv")
    top10_codes = sc.head(10)["amfi_code"].tolist()
    short_names = {r["amfi_code"]: r["scheme_name"].split(" - ")[0][:24] for _, r in sc.head(10).iterrows()}
    piv_ret = nh[nh["amfi_code"].isin(top10_codes)].pivot(index="date", columns="amfi_code", values="daily_return")
    piv_ret.columns = [short_names[c] for c in piv_ret.columns]
    corr = piv_ret.corr()
    fig, ax = plt.subplots(figsize=(11, 8.5))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1, square=True, ax=ax, annot_kws={"size": 8})
    ax.set_title("Chart 16: Pairwise Daily Return Correlation Matrix (Top 10 Funds)", fontsize=13, fontweight="bold")
    plt.xticks(rotation=35, ha="right", fontsize=8); plt.yticks(rotation=0, fontsize=8)
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "16_nav_return_correlation_matrix.png", dpi=140); plt.close(fig)

    # 17. Sector Allocation Donut Chart (Equity funds from portfolio_holdings.csv)
    eq_codes = set(fm[fm["category"] == "Equity"]["amfi_code"])
    ph_eq = ph[ph["amfi_code"].isin(eq_codes)]
    sec = ph_eq.groupby("sector")["weight_pct"].sum().sort_values(ascending=False)
    if len(sec) > 8:
        top8 = sec.head(8)
        top8["Others"] = sec.iloc[8:].sum()
        sec = top8
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    wedges, texts, autotexts = ax.pie(
        sec.values, labels=sec.index, autopct="%1.1f%%", startangle=140,
        pctdistance=0.78, colors=sns.color_palette("tab10", len(sec)),
        wedgeprops=dict(width=0.45, edgecolor="white")
    )
    ax.set_title("Chart 17: Aggregate Sector Allocation — Equity Funds (Donut)", fontsize=13, fontweight="bold")
    fig.tight_layout(); fig.savefig(CHARTS_DIR / "17_sector_allocation_donut.png", dpi=140); plt.close(fig)

    # Print key stats for verified insights
    print("=" * 65)
    print(f"GENERATED 17 PNG CHARTS IN {CHARTS_DIR}")
    print("=" * 65)
    print(f"1. Top AUM House: {latest_aum.iloc[-1]['fund_house']} at ₹{latest_aum.iloc[-1]['aum_lakh_crore']:.2f}L Cr")
    print(f"2. SIP Peak: ₹{peak_row['sip_inflow_crore']:,.0f} Cr in {peak_row['month'].strftime('%b %Y')}")
    print(f"3. Folio Growth: {f_start['total_folios_crore']:.2f} Cr ({f_start['month'].strftime('%b %Y')}) -> {f_end['total_folios_crore']:.2f} Cr ({f_end['month'].strftime('%b %Y')})")
    print(f"4. Top Age Group: {age_counts.index[0]} ({age_counts.iloc[0]/len(tx)*100:.1f}%)")
    print(f"5. Gender Split: {dict((k, round(v/len(tx)*100,1)) for k, v in gender_counts.items())}")
    print(f"6. Top State (SIP): {state_sip.index[-1]} (₹{state_sip.iloc[-1]:.2f} Cr)")
    print(f"7. City Tier Share: {dict((k, round(v/len(tx)*100,1)) for k, v in tier_counts.items())}")
    print(f"8. Top Payment Mode: {pm_counts.index[0]} ({pm_counts.iloc[0]/len(tx)*100:.1f}%)")
    print(f"9. Top Equity Sector: {sec.index[0]} ({sec.iloc[0]/sec.sum()*100:.1f}%)")
    print(f"10. Top Net Inflow Category: {cat_tot.index[0]} (₹{cat_tot.iloc[0]:,.0f} Cr)")

if __name__ == "__main__":
    main()
