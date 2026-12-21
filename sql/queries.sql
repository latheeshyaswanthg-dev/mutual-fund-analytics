-- ============================================================
-- Bluestock Fintech - Mutual Fund Analytics (Day 2)
-- 10 Analytical SQL Queries for bluestock_mf.db
-- ============================================================

-- Q1: Top 5 Funds by AUM
SELECT
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    ROUND(p.aum_crore, 2) AS aum_crore
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2: Average NAV per Month (across all schemes)
SELECT
    d.year,
    d.month,
    d.month_name,
    ROUND(AVG(n.nav), 2) AS avg_nav,
    COUNT(*) AS nav_records
FROM fact_nav n
JOIN dim_date d ON n.date = d.date
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- Q3: Monthly SIP YoY Growth
SELECT
    month,
    ROUND(sip_inflow_crore, 2) AS sip_inflow_crore,
    ROUND(active_sip_accounts_crore, 2) AS active_sip_accounts_crore,
    ROUND(yoy_growth_pct, 2) AS yoy_growth_pct
FROM monthly_sip_inflows
ORDER BY month;

-- Q4: Transactions Summary by State
SELECT
    state,
    COUNT(*) AS total_transactions,
    ROUND(SUM(amount_inr), 2) AS total_amount_inr,
    ROUND(AVG(amount_inr), 2) AS avg_amount_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_inr DESC;

-- Q5: Funds with Expense Ratio < 1%
SELECT
    scheme_name,
    fund_house,
    category,
    plan,
    ROUND(expense_ratio_pct, 2) AS expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct ASC;

-- Q6: Top 10 Funds by 3-Year Return vs Benchmark (Alpha)
SELECT
    scheme_name,
    fund_house,
    category,
    ROUND(return_3yr_pct, 2) AS return_3yr_pct,
    ROUND(benchmark_3yr_pct, 2) AS benchmark_3yr_pct,
    ROUND(alpha, 2) AS alpha,
    ROUND(sharpe_ratio, 2) AS sharpe_ratio
FROM fact_performance
ORDER BY return_3yr_pct DESC
LIMIT 10;

-- Q7: Transaction Mix by Type (SIP / Lumpsum / Redemption)
SELECT
    transaction_type,
    COUNT(*) AS tx_count,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_amount_crore,
    ROUND(AVG(amount_inr), 2) AS avg_ticket_inr
FROM fact_transactions
GROUP BY transaction_type
ORDER BY tx_count DESC;

-- Q8: KYC Status Breakdown by City Tier
SELECT
    city_tier,
    kyc_status,
    COUNT(*) AS tx_count,
    ROUND(SUM(amount_inr), 2) AS total_amount_inr
FROM fact_transactions
GROUP BY city_tier, kyc_status
ORDER BY city_tier, kyc_status;

-- Q9: Latest AUM Market Share by Fund House
WITH latest_date AS (
    SELECT MAX(date) AS max_date FROM fact_aum
)
SELECT
    a.fund_house,
    ROUND(a.aum_crore, 2) AS aum_crore,
    a.num_schemes,
    ROUND(100.0 * a.aum_crore / SUM(a.aum_crore) OVER (), 2) AS market_share_pct
FROM fact_aum a
JOIN latest_date ld ON a.date = ld.max_date
ORDER BY a.aum_crore DESC;

-- Q10: Top 10 Equity Sectors by Total Market Value in Portfolio Holdings
SELECT
    sector,
    COUNT(DISTINCT stock_symbol) AS unique_stocks,
    ROUND(SUM(market_value_cr), 2) AS total_market_value_cr,
    ROUND(AVG(weight_pct), 2) AS avg_weight_pct
FROM portfolio_holdings
GROUP BY sector
ORDER BY total_market_value_cr DESC
LIMIT 10;
