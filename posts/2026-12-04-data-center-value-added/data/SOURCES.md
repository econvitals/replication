# Data sources

All four files were downloaded on December 3, 2026. Values are current U.S. dollars.

## census_us_imports.csv

U.S. general imports by country of origin, not seasonally adjusted, from the Census Bureau’s international trade API, `api.census.gov/data/timeseries/intltrade/imports/enduse` (variables `CTY_CODE`, `CTY_NAME`, `GEN_VAL_YR`; a free key is needed to download it again). End-use categories: `21300` computers, `21301` computer accessories, peripherals and parts, `21320` semiconductors, `21400` telecommunications equipment. Countries only (no regional groups).

Columns: `window`, `end_use`, `country`, `dollars`. Windows: calendar `2022` and `2024`; `12m_YYYY-MM` = the 12 months ending in that month (the year-to-date total for that month, plus the full prior year, less the prior year’s year-to-date total for the same month).

## comtrade.csv

Each country’s own customs data as reported to UN Comtrade (`comtradeapi.un.org/data/v1/get/C/{A|M}/HS`; a free key is needed to download it again), all modes of transport, no second partner. HS lines: `8471`, `847330`, `8541`, `8542`, `8517` and the telephone sets subtracted from `8517` (`851711`, `851712`, `851713`, `851714`, `851718`; `851712` is smartphones under the 2017 edition, used for some 2022 months).

Columns: `reporter` and `partner` (UN M49 codes; partner 0 = World, 490 = “Other Asia, n.e.s.”, which is Taiwan), `flow` (M imports, X exports), `freq` (A annual, M monthly), `period`, `hs`, `dollars`.

Queries:
- Mexico (484): imports, monthly, 2022; imports and exports, annual 2024 and monthly September 2025–August 2026.
- Thailand (764): imports and exports, annual 2024 and monthly June 2025–May 2026.
- Malaysia (458): imports and exports, annual 2024 and monthly October 2025–September 2026.
- Vietnam (704): imports and exports, annual 2023 (its latest product detail).
- Exports to Vietnam: Japan (392) and Malaysia (458), annual 2024 and monthly August 2025–July 2026; South Korea (410), annual 2024 and 2025.

## imf_imts_vietnam.csv

Vietnam’s total merchandise trade by partner, monthly, from the IMF’s International Trade in Goods statistics (`api.imf.org/external/sdmx/2.1/data/IMF.STA,IMTS,1.0.0/VNM.{indicator}.{partner}.M`, keyless). `MG_CIF_USD` = imports from the partner (China, Taiwan, South Korea, Japan, United States, Malaysia, Ireland, Israel, Philippines, Singapore, Hong Kong and the world, `G001`); `XG_FOB_USD` = exports to the United States and the world. The IMF revised several 2025–26 months and added August 2026 on December 3, 2026; the estimate uses the 12 months through July 2026.

Columns: `indicator`, `partner`, `month`, `dollars`.

## adb_mrio_2024_c14_origin_shares.csv

Derived from the Asian Development Bank Multiregional Input-Output Table for 2024, 62 economies plus the rest of the world, 35 sectors, current prices (`kidb.adb.org/globalization/current`, file `mrio-file/469`). Row = exporting economy; columns = the share of a dollar of its output of sector c14 (electrical and optical equipment) that is value added in each economy. `refresh/adb_origin_shares.py` rebuilds this file from the bank’s own file and the formula in its docstring.
