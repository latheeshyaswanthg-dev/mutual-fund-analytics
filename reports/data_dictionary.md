# Data Dictionary — Bluestock Fintech Mutual Fund Analytics

Database: `bluestock_mf.db` (SQLite Star Schema)  
Cleaned CSVs: `data/processed/`

## 1. `dim_fund` (Source: `01_fund_master.csv`, 40 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PK | Unique AMFI scheme code identifier |
| `fund_house` | TEXT | | Asset Management Company (AMC) name |
| `scheme_name` | TEXT | | Full mutual fund scheme name |
| `category` | TEXT | | Broad asset class (`Equity`, `Debt`) |
| `sub_category` | TEXT | | SEBI sub-category (`Index/ETF` standardized to `Index`) |
| `plan` | TEXT | | Plan type (`Direct` / `Regular`) |
| `launch_date` | TEXT | | Scheme launch date (`YYYY-MM-DD`) |
| `benchmark` | TEXT | | Benchmark index tracked by the scheme |
| `expense_ratio_pct` | REAL | | Annual expense ratio (%) |
| `exit_load_pct` | REAL | | Exit load penalty (%) |
| `min_sip_amount` | REAL | | Minimum SIP investment (INR) |
| `min_lumpsum_amount` | REAL | | Minimum lumpsum investment (INR) |
| `fund_manager` | TEXT | | Primary fund manager name |
| `risk_category` | TEXT | | Riskometer level |
| `sebi_category_code` | TEXT | | SEBI classification code |

## 2. `dim_date` (Generated from fact date columns, 1,297 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `date` | TEXT | PK | Calendar date (`YYYY-MM-DD`) |
| `year` | INTEGER | | Calendar year |
| `quarter` | INTEGER | | Calendar quarter (1–4) |
| `month` | INTEGER | | Month number (1–12) |
| `month_name` | TEXT | | Full month name |
| `day` | INTEGER | | Day of month (1–31) |
| `day_of_week` | TEXT | | Weekday name |

## 3. `fact_nav` (Source: `02_nav_history.csv`, 46,000 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PK, FK | Links to `dim_fund.amfi_code` |
| `date` | TEXT | PK, FK | NAV date (`YYYY-MM-DD`), links to `dim_date.date` |
| `nav` | REAL | | Daily Net Asset Value (INR, validated > 0, forward-filled for holidays) |

## 4. `fact_transactions` (Source: `08_investor_transactions.csv`, 32,778 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `tx_id` | INTEGER | PK | Auto-incremented surrogate transaction key |
| `investor_id` | TEXT | | Unique investor identifier |
| `transaction_date` | TEXT | FK | Transaction date (`YYYY-MM-DD`), links to `dim_date.date` |
| `amfi_code` | INTEGER | FK | Links to `dim_fund.amfi_code` |
| `transaction_type` | TEXT | | Standardized type (`SIP`, `Lumpsum`, `Redemption`) |
| `amount_inr` | REAL | | Transaction value in INR (validated > 0) |
| `state` | TEXT | | Investor state |
| `city` | TEXT | | Investor city |
| `city_tier` | TEXT | | Tier classification (`T1`/`T2`/`T3`) |
| `age_group` | TEXT | | Investor age bracket |
| `gender` | TEXT | | Investor gender |
| `annual_income_lakh` | REAL | | Annual income in INR lakh |
| `payment_mode` | TEXT | | Mode of payment (e.g., UPI, Net Banking) |
| `kyc_status` | TEXT | | KYC verification status (`Verified`, `Pending`) |

## 5. `fact_performance` (Source: `07_scheme_performance.csv`, 40 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PK, FK | Links to `dim_fund.amfi_code` |
| `scheme_name` | TEXT | | Mutual fund scheme name |
| `fund_house` | TEXT | | AMC name |
| `category` | TEXT | | Broad asset class |
| `plan` | TEXT | | Plan type |
| `return_1yr_pct` | REAL | | 1-year trailing return (%) |
| `return_3yr_pct` | REAL | | 3-year annualized return (%) |
| `return_5yr_pct` | REAL | | 5-year annualized return (%) |
| `benchmark_3yr_pct` | REAL | | Benchmark 3-year annualized return (%) |
| `alpha` | REAL | | Excess return over benchmark |
| `beta` | REAL | | Sensitivity to benchmark volatility |
| `sharpe_ratio` | REAL | | Risk-adjusted return per unit of total volatility |
| `sortino_ratio` | REAL | | Risk-adjusted return per unit of downside deviation |
| `std_dev_ann_pct` | REAL | | Annualized standard deviation (%) |
| `max_drawdown_pct` | REAL | | Maximum peak-to-trough decline (%) |
| `aum_crore` | REAL | | Assets Under Management (INR crore) |
| `expense_ratio_pct` | REAL | | Annual expense ratio (%) |
| `morningstar_rating` | REAL | | Star rating (1–5) |
| `risk_grade` | TEXT | | Risk grade label |
| `expense_ratio_valid` | INTEGER | | Validation flag: `1` if expense ratio in `[0.1%, 2.5%]` |
| `anomaly_flag` | INTEGER | | Validation flag: `1` if any return anomaly or invalid expense ratio |

## 6. `fact_aum` (Source: `03_aum_by_fund_house.csv`, 90 rows)
| Column | Data Type | Key | Business Definition |
|---|---|---|---|
| `date` | TEXT | PK, FK | Reporting date (`YYYY-MM-DD`), links to `dim_date.date` |
| `fund_house` | TEXT | PK | AMC name |
| `aum_lakh_crore` | REAL | | Total AUM (INR lakh crore) |
| `aum_crore` | REAL | | Total AUM (INR crore) |
| `num_schemes` | INTEGER | | Active scheme count |

## 7. Supporting Tables
- **`monthly_sip_inflows`** (Source: `04_monthly_sip_inflows.csv`, 48 rows): `month` (PK), `sip_inflow_crore`, `active_sip_accounts_crore`, `new_sip_accounts_lakh`, `sip_aum_lakh_crore`, `yoy_growth_pct`.
- **`category_inflows`** (Source: `05_category_inflows.csv`, 144 rows): `month` (PK), `category` (PK), `net_inflow_crore`.
- **`industry_folio_count`** (Source: `06_industry_folio_count.csv`, 21 rows): `month` (PK), `total_folios_crore`, `equity_folios_crore`, `debt_folios_crore`, `hybrid_folios_crore`, `others_folios_crore`.
- **`portfolio_holdings`** (Source: `09_portfolio_holdings.csv`, 322 rows): `amfi_code` (FK), `stock_symbol`, `stock_name`, `sector`, `weight_pct`, `market_value_cr`, `current_price_inr`, `portfolio_date`.
- **`benchmark_indices`** (Source: `10_benchmark_indices.csv`, 8,050 rows): `date` (PK), `index_name` (PK), `close_value`.
