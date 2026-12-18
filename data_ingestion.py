from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")
REPORT_PATH = Path("reports/day1_data_quality_summary.txt")

def load_all_csvs(raw_dir: Path) -> dict[str, pd.DataFrame]:
    csv_files = sorted(raw_dir.glob("*.csv"))
    print(f"Found {len(csv_files)} CSV file(s) in {raw_dir}\n")
    datasets = {}

    for path in csv_files:
        try:
            df = pd.read_csv(path)
        except Exception as exc:
            print(f"[ERROR] Failed to read {path.name}: {exc}")
            continue

        datasets[path.stem] = df
        print("=" * 70)
        print(f"DATASET: {path.name}")
        print(f"Shape: {df.shape}")
        print("\nColumns & Dtypes:")
        print(df.dtypes)
        print("\nMissing values:")
        missing = df.isna().sum()
        print(missing[missing > 0] if missing.any() else "None")
        print(f"\nDuplicate rows: {df.duplicated().sum()}")
        print("\nHead:")
        print(df.head(3))
        print()

    return datasets

def find_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    lower_map = {col.lower(): col for col in df.columns}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None

def explore_and_validate(datasets: dict[str, pd.DataFrame]) -> None:
    lines = ["DAY 1 - DATA QUALITY & AMFI VALIDATION SUMMARY", "=" * 50]

    fm_key = next((k for k in datasets if "01_fund" in k.lower() or "fund_master" in k.lower()), None)
    nh_key = next((k for k in datasets if "02_nav" in k.lower() or "nav_history" in k.lower()), None)

    if not fm_key:
        print("[WARN] Could not find fund_master CSV.")
        return

    fm = datasets[fm_key]
    print("=" * 70)
    print(f"FUND MASTER EXPLORATION ({fm_key})")

    for label, candidates in [
        ("Fund Houses / AMC", ["amc_name", "fund_house", "amc"]),
        ("Categories", ["category", "scheme_category"]),
        ("Sub-categories", ["sub_category", "scheme_sub_category"]),
        ("Risk Grades", ["risk_grade", "risk_level", "riskometer"]),
    ]:
        col = find_column(fm, candidates)
        if col:
            uniques = fm[col].dropna().unique().tolist()
            print(f"{label} ({len(uniques)}): {uniques}")
            lines.append(f"{label} ({col}): {len(uniques)} unique values")

    code_fm = find_column(fm, ["amfi_code", "scheme_code", "code"])
    if nh_key and code_fm:
        nh = datasets[nh_key]
        code_nh = find_column(nh, ["amfi_code", "scheme_code", "code"])
        if code_nh:
            fm_codes = set(fm[code_fm].dropna().astype(str).str.strip())
            nh_codes = set(nh[code_nh].dropna().astype(str).str.strip())
            missing_in_nav = sorted(fm_codes - nh_codes)
            extra_in_nav = sorted(nh_codes - fm_codes)

            msg = (
                f"\nAMFI Code Validation:\n"
                f"  - Codes in fund_master: {len(fm_codes)}\n"
                f"  - Codes in nav_history: {len(nh_codes)}\n"
                f"  - Missing in nav_history: {len(missing_in_nav)}\n"
                f"  - Extra in nav_history: {len(extra_in_nav)}"
            )
            if missing_in_nav:
                msg += f"\n  - Sample missing: {missing_in_nav[:10]}"
            print(msg)
            lines.append(msg)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved summary report to {REPORT_PATH}")

if __name__ == "__main__":
    all_data = load_all_csvs(RAW_DIR)
    explore_and_validate(all_data)
