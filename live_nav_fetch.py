from pathlib import Path
import requests
import pandas as pd

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

SCHEMES = {
    "125497": "HDFC Top 100 Direct",
    "119551": "SBI Bluechip",
    "120503": "ICICI Bluechip",
    "118632": "Nippon Large Cap",
    "119092": "Axis Bluechip",
    "120841": "Kotak Bluechip",
}

def fetch_scheme_nav(scheme_code: str, label: str) -> pd.DataFrame | None:
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    try:
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        print(f"[ERROR] {label} ({scheme_code}): {exc}")
        return None

    meta = payload.get("meta", {})
    data = payload.get("data", [])
    if not data:
        print(f"[WARN] No NAV data returned for {label} ({scheme_code})")
        return None

    df = pd.DataFrame(data)
    df["scheme_code"] = meta.get("scheme_code", scheme_code)
    df["scheme_name"] = meta.get("scheme_name", label)
    df["fund_house"] = meta.get("fund_house", "")
    df["scheme_category"] = meta.get("scheme_category", "")
    df["scheme_type"] = meta.get("scheme_type", "")
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    return df

if __name__ == "__main__":
    all_frames = []
    for code, name in SCHEMES.items():
        print(f"Fetching {name} ({code})...")
        df = fetch_scheme_nav(code, name)
        if df is not None:
            safe_name = name.lower().replace(" ", "_")
            out_file = RAW_DIR / f"live_nav_{code}_{safe_name}.csv"
            df.to_csv(out_file, index=False)
            print(f"  -> Saved {len(df)} rows to {out_file}")
            all_frames.append(df)

    if all_frames:
        combined = pd.concat(all_frames, ignore_index=True)
        combined_path = RAW_DIR / "live_nav_all_key_schemes.csv"
        combined.to_csv(combined_path, index=False)
        print(f"\nSaved combined dataset ({len(combined)} rows) to {combined_path}")
