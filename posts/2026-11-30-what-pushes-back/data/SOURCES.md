# Data sources

Every input, frozen as pulled on November 28, 2026 by `refresh/fetch_public.py` (which rebuilds this folder).

| File | What | Publisher | Address |
|:---:|:---:|:---:|:---:|
| `bea_nipa_q.csv` | Quarterly, millions of dollars at annual rates: GDP (`A191RC`), private fixed investment in computers and peripheral equipment (`B935RC`), communication equipment (`C275RC`), communication structures (`C314RC`), data centers (`LA001282`, from 2020) and residential investment (`A011RC`) | Bureau of Economic Analysis, National Income and Product Accounts (third-quarter 2026 second estimate) | https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt |
| `bea_nipa_a.csv` | Annual, millions of dollars: GDP; exports (`B850RC`) and imports (`B852RC`) of computers, peripherals and parts; exports (`LA001105`, `LA001106`) and imports (`LA001145`, `LA001146`) of semiconductors and telecommunications equipment (from 1999) | BEA, NIPA table 4.2.5 | https://apps.bea.gov/national/Release/TXT/NipaDataA.txt |
| `census_c30_private_sa_m.csv` | Private construction spending by type, seasonally adjusted annual rate, millions of dollars, monthly (latest September 2026) | Census Bureau, Construction Spending (C30) | https://www.census.gov/construction/c30/xlsx/privsatime.xlsx |
| `fred_series.csv` | BLS payroll employment by industry (total nonfarm and eleven industries, thousands, SA); housing starts (Census); population (BEA/Census); FHFA purchase-only house price index; CPI-U; PPI for final demand construction; debt held by the public as a percent of GDP; the federal funds target and target range; the Fed's real broad dollar index | FRED (Federal Reserve Bank of St. Louis), copies of the publishers' series | https://fred.stlouisfed.org (series ids in the file) |
| `econvitals_decomposer_us10y.csv` | U.S. 10-year zero-coupon yield and its split into the expected path of short rates and the term premium, daily since 2019 | Econvitals Interest Rate Decomposer | https://econvitals.org/tools/interest-rate-decomposer/data/us.json |

Not included (cited in the post, checked by hand): CME FedWatch probabilities (licensed), the FOMC's Summary of Economic Projections, the 0.3 and 0.6 point estimates from Parts 1 and 3 (their own packages), Jaimovich and Siu (NBER w18334), the Stanford (SIEPR) estimate of supplier jobs, and the dates of the 2008 and 2020 stimulus laws.
