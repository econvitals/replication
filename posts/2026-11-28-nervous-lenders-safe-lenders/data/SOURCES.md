# Sources of the frozen inputs

All files were frozen on November 26–28, 2026.

## `series.csv` and `series_meta.json`
Seventeen public series as published by their agencies, taken from the data file of the Econvitals Risk Monitor (econvitals.org/tools/risk-monitor/) as built on November 26, 2026. Each series’ publisher, definition and unit are in `series_meta.json`. The series and their publishers:

| Series | What it is | Publisher |
|:-:|:-:|:-:|
| `hh_debt_gdp` | Household and nonprofit debt, percent of GDP | Federal Reserve Board (Financial Accounts, Z.1); BEA |
| `hh_dsr` | Household debt service payments, percent of disposable income | Federal Reserve Board |
| `hh_delinq` | Share of household debt 90 or more days delinquent | Federal Reserve Bank of New York, Household Debt and Credit Report |
| `nyfed_cet1_big` | Common equity capital ratio of the largest bank holding companies (discontinued 2025) | Federal Reserve Bank of New York, Quarterly Trends for Consolidated U.S. Banking Organizations |
| `bank_capital_leverage` | Bank equity capital, percent of assets | FDIC, Quarterly Banking Profile |
| `problem_banks_pct` | Banks on the FDIC’s problem list, percent of all banks | FDIC, Quarterly Banking Profile |
| `uninsured_deposits_share` | Uninsured deposits, percent of domestic deposits | FDIC, Quarterly Banking Profile |
| `bank_unrealized_pct_tier1` | Unrealized gains (+) or losses (−) on securities, percent of tier 1 capital | FDIC, Quarterly Banking Profile |
| `bd_leverage` | Securities brokers and dealers: total financial assets over equity capital | Federal Reserve Board, Z.1 |
| `bdc_leverage_assets`, `bdc_leverage` | Business development companies: assets, and debt, per dollar of equity | Federal Reserve Board, Z.1 |
| `biz_debt_gdp` | Nonfinancial business debt, percent of GDP | Federal Reserve Board, Z.1; BEA |
| `nfc_interest_coverage` | Nonfinancial corporations’ profits before tax plus net interest, over net interest | BEA, national accounts |
| `gz_spread` | Gilchrist–Zakrajšek corporate bond spread, monthly | Federal Reserve Board |
| `mktcap_gdp` | Value of all U.S. corporate equities, percent of GDP | Federal Reserve Board, Z.1; BEA |
| `margin_debt_gdp` | Margin debt, percent of GDP | FINRA; BEA |
| `h8_nonbank_dom` | Loans by domestically chartered commercial banks to nondepository financial institutions, $ billions | Federal Reserve Board, H.8 |

## `z1_credit.csv`
Federal Reserve Board, Financial Accounts of the United States (Z.1), release of September 11, 2026, data through 2026 Q2, $ millions, end of quarter: FL893167205 (all sectors; private credit loans), FL103167205 and FL113167205 (nonfinancial corporate and noncorporate business; private credit loans), FL144104005 (nonfinancial business; debt securities and loans), FL143168005 (nonfinancial business; depository institution loans not elsewhere classified), FL103163003 (nonfinancial corporate business; corporate bonds), FL103169100 (commercial paper), FL104104005 (nonfinancial corporate business; debt securities and loans), FL103168005 (nonfinancial corporate; depository institution loans n.e.c.). https://www.federalreserve.gov/releases/z1/

## `ai_capex_ocf.json`
Capital spending and cash from operations of Microsoft, Alphabet, Amazon, Meta and Oracle, by calendar year 2022–2025 and over the four quarters to 2026 Q3, $ billions, from the companies’ filings with the SEC as compiled by the Econvitals Risk Monitor.

## `filings.csv`
Figures typed from filings: Lehman Brothers’ Form 10-K for fiscal 2007; Nvidia’s fiscal third-quarter 2027 earnings release, CFO commentary and supplemental financial information (Form 8-K, November 17, 2026), Form 10-Q for its fiscal second quarter and Form 8-K of August 17, 2026; the Federal Reserve’s 2026 stress test results. Each row gives its source and link. Nvidia’s free cash flow in the fourth quarter of fiscal 2026 is its fiscal-2026 total from the Form 10-K less the first three quarters (Econvitals arithmetic).

## Cited, not computed
The rest of the post’s numbers are quotations or reported market prices, sourced in the post and its table notes: the default-insurance prices for CoreWeave, Oracle and Nvidia and CoreWeave’s bond yields (news reports of licensed data); the Hyperion and Meta spreads (Bank for International Settlements, Bulletin 140); FactSet’s debt shares; the Federal Reserve, FSB, OFR, FDIC, IMF and Bank of England quotations; Blue Owl’s withdrawal requests; and the 2008 high-yield peak.
