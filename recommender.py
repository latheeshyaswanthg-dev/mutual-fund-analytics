import sys
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data" / "processed"

def recommend_funds(risk_appetite: str, top_n: int = 3) -> pd.DataFrame:
    """Return top_n funds by Sharpe ratio matching risk appetite (Low / Moderate / High)."""
    appetite = risk_appetite.strip().lower()
    if appetite not in {"low", "moderate", "high"}:
        raise ValueError("risk_appetite must be one of: Low, Moderate, High")

    sc = pd.read_csv(DATA_DIR / "fund_scorecard.csv")
    sp = pd.read_csv(DATA_DIR / "scheme_performance.csv")[["amfi_code", "risk_grade"]]
    df = sc.merge(sp, on="amfi_code", how="left")
    df["rg_norm"] = df["risk_grade"].astype(str).str.lower()

    if appetite == "low":
        mask = df["rg_norm"].str.contains("low|conservative|debt") | (df["category"].str.lower() == "debt")
    elif appetite == "moderate":
        mask = df["rg_norm"].str.contains("mod|medium|balanced") & ~df["rg_norm"].str.contains("very high")
    else:
        mask = df["rg_norm"].str.contains("high|very high|aggressive")

    filtered = df[mask].sort_values("sharpe_ratio", ascending=False)
    if len(filtered) < top_n:
        # Fallback: bucket by annualized volatility tertiles if risk_grade labels differ
        q1, q2 = df["ann_volatility_pct"].quantile([0.33, 0.67])
        if appetite == "low":
            filtered = df[df["ann_volatility_pct"] <= q1]
        elif appetite == "moderate":
            filtered = df[(df["ann_volatility_pct"] > q1) & (df["ann_volatility_pct"] <= q2)]
        else:
            filtered = df[df["ann_volatility_pct"] > q2]
        filtered = filtered.sort_values("sharpe_ratio", ascending=False)

    cols = ["scheme_name", "fund_house", "category", "risk_grade", "cagr_3yr_pct", "sharpe_ratio", "expense_ratio_pct", "score_0_100"]
    return filtered[cols].head(top_n).reset_index(drop=True)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        levels = [sys.argv[1]]
    else:
        levels = ["Low", "Moderate", "High"]

    for lvl in levels:
        print("=" * 75)
        print(f"TOP 3 RECOMMENDED FUNDS — RISK APPETITE: {lvl.upper()}")
        print("=" * 75)
        print(recommend_funds(lvl).to_string(index=False))
        print()

