# Data sources

Every input `run_all.py` reads, frozen as it was when the post was written (December 2026). All are public data or the author’s model results.

## `data/` (analysis-ready extracts, built by `pipeline/build_data.py` and `pipeline/fx_bote.py`)

- `trade_annual_pct_gdp.csv`: U.S. trade balance in goods and services and its parts (data-center goods, everything else, goods excluding data-center goods), percent of GDP, 1960–2025 and January–September 2026. Balance-of-payments basis: BEA International Transactions (indicators `BalGdsServ`, `BalGds`, exports and imports of computers, computer accessories, peripherals and parts, semiconductors and telecommunications equipment), with 2026 Q3 from the Census Bureau’s September 2026 FT-900 report; nominal GDP from BEA NIPA table 1.1.5.
- `saving_investment_annual_pct_gdp.csv`: gross national saving, gross domestic investment and their components, percent of GDP (BEA NIPA tables 1.1.5 and 5.1).
- `east_asia_goods_balances_pct_usgdp.csv`: goods trade balances of 11 East Asian economies and Mexico with the world, percent of U.S. GDP (IMF International Trade in Goods; Singapore from its own UN Comtrade filing for 2019–25; U.S. GDP from BEA). Not seasonally adjusted; 2026 is January–August.
- `dollar_real_broad_monthly.csv`: the Federal Reserve Board’s real broad dollar index (2006 = 100), monthly, from 1990 (FRED `RTWEXBGS`).
- `facts.json`: trade aggregates used by the methods (for example imports other than data-center goods as a share of GDP), built by `pipeline/build_data.py`.
- `fx_bote.json`: the effect of a 1 percent change in the dollar on the trade balance under three sets of elasticities (`pipeline/fx_bote.py`).

## `raw/`

- `census_dc_monthly.json`: Census Bureau monthly imports and exports of the data-center product lines (end-use codes), used to scale the narrower definitions in the static method.
- `si_charts/dc_investment_share.csv`: data-center investment (computers and peripherals, communication equipment and data-center structures), percent of GDP, quarterly (BEA NIPA tables 5.3.5, 5.4.5U, 5.5.5U; Census construction spending).
- `imf/composition_change.csv`: change in each economy’s goods balance by product, 2019–25, percent of U.S. GDP: data-center goods (chips, processors and servers), energy (oil, gas and coal) and the total (UN Comtrade, with Taiwan from its partners’ reports).
- `imf/imf_sta_*_KOR|TWN_20261209.csv`, `imf/imf_NGDPD_*`: Korea’s and Taiwan’s monthly goods exports and imports (IMF International Trade in Goods) and nominal GDP (IMF World Economic Outlook), for their surpluses as a share of their own GDP.
- `fred/DFII10.csv`: 10-year Treasury inflation-indexed yield, daily (Federal Reserve Board H.15, via FRED).
- `tariff/combo_var.json`, `tariff/combo_mcap.json`: FRB/US results, January–September 2026, for the AI boom (case 2) under five Fed assumptions, backward- (`var`) and forward-looking (`mcap`) expectations, the exchange rate modeled or fixed. The files also hold the tariff runs, which this post does not use.
- `frbus_wealth/wealth_x3_rules.json`, `wealth_x3_rules_fixed.json`: the same runs with three times the AI stock gain taken out of household wealth.
- `frbus_post_runs.json`: the FRB/US runs behind “The AI Boom’s Two Engines” (used for the crowding-in of other investment).
- `whatif_rg10.json`: the effect of the boom on the 10-year Treasury yield in the same model, from the data-center case on jasonfurman.org’s What If? page (snapshot of November 9, 2026).
- `business_saving_profits.json`: business gross saving, undistributed corporate profits and the profits of the computer and electronic products and information industries, percent of GDP (BEA NIPA tables 1.10, 5.1 and 6.16D), from the author’s background study.
- `gold_net_exports_chartbook.csv`: net exports of nonmonetary gold, percent of GDP, annual from 1967 (BEA NIPA reconciliation tables 4.3A–C, line “Less: Gold, ITAs”).
- `quarterly_components_bop.csv`: quarterly balance-of-payments trade by component, including nonmonetary gold, with 2026 Q3 from the Census Bureau’s September 2026 report.
- `census_gold_exports_by_country_2026.json`: U.S. gold exports by destination, January–September 2026 (Census Bureau international trade API, HS 7108 and 7115; `pipeline/census_gold_destinations.py`).
- `eia_energy_trade_value.json`: U.S. energy exports, imports and net exports in dollars, annual from 1974 and monthly (Energy Information Administration, Monthly Energy Review table 1.5).
- `petroleum_nipa.json`: nominal GDP, annual and 2026 Q1–Q3 (BEA NIPA table 1.1.5), used as the denominator for energy.
