# Replication package: “AI Will Help Budgets, Unlikely to Save Them”

This package reproduces the numbers, the country table and both figures in “AI Will Help Budgets, Unlikely to Save Them”, an Occasional Post by Jason Furman on Econvitals (December 6, 2026). It reproduces the post as **revised on the evening of December 6, 2026** “to incorporate refined projection methodology”: in the U.S. Fiscal Explorer’s engine, Social Security, Medicare, Medicaid and the other wage-linked programs now follow compensation after 2036 (a retiree’s benefit is set by the average wage at 60 and then rises with prices), and in the bad case each country’s pensions fall with the lower wages under its own rules. The package as first published is in the repository’s history. It starts from frozen public data and two fiscal engines, and ends by checking each rebuilt number against the post.

**On econvitals.org:** [“AI Will Help Budgets, Unlikely to Save Them”](https://econvitals.org/posts/2026-12-06-can-ai-fix-government-budgets/). Readers can change the assumptions on the [U.S. Fiscal Explorer](https://econvitals.org/tools/fiscal-explorer/) and the [Global Fiscal Explorer](https://econvitals.org/tools/global-fiscal-explorer/), which use the same two engines.

**How close.** Exact. `python run_all.py` rebuilds every number from the frozen inputs and ends `verify: 100 PASS, 0 FAIL`.

**Keys and network.** None. Nothing here uses the network.

## What the post computes

1. **Figure 1:** U.S. nonfarm business labor productivity growth from one business-cycle peak to the next (the current cycle from its 2019 peak to the latest quarter, 2026Q3), and the 1995–2005 and 1960–1973 rates (BLS output per hour, `code/productivity.py`).
2. **Figure 2 and the U.S. row of Table 4:** U.S. debt held by the public through 2056 with no AI and with productivity growth fast enough to add 0.5 percentage point a year to real GDP growth from 2027 in three cases, on CBO’s February 2026 baseline plus about 1 percent of GDP a year of realistic additional policies (half of the Fiscal Explorer’s four policy dials), with CBO’s rules for how productivity reaches the budget (`code/us.py`, `code/ai_scenarios.py`, `code/engine.py`):
   - *No AI:* that and nothing else. Every line includes the engine’s debt feedback (interest rates 2 basis points higher per point that debt exceeds CBO’s path).
   - *Good case:* CBO’s link from productivity to interest rates switched off; discretionary spending constant in real terms after CBO’s window.
   - *Base case:* rates rise with growth as in CBO’s rules; discretionary spending at its 2031 share of GDP from 2031.
   - *Bad case:* the base case plus unemployment rising in a straight line to 15 percent in 2036 and held there (the outlay side of CBO’s unemployment lever: unemployment insurance, Medicaid, tax credits) and the labor share of national income falling in a straight line from 60.8 percent (2025) to 50 percent in 2056 (wages and salaries 7.4 percent of GDP lower by 2056, profits higher by the same amount; revenues and wage-indexed programs respond). GDP is the base case’s.
   **The size of the shock.** CBO’s productivity lever is total factor productivity (TFP); 1 point of it raises GDP growth by a little more than 1 point here, because more productive workers also attract more capital. The post states every shock, in every country, as extra real GDP growth, so `ai_scenarios.tfp_for_gdp(0.5)` finds the TFP shock (0.40 point) that adds an average of 0.5 point a year to real GDP growth over fiscal 2026–2056. Under CBO’s rule that shock raises the 10-year Treasury rate by about 0.5 point by 2036. The post’s “about 0.7 percentage point faster labor productivity growth in the nonfarm business sector” is approximate: the extra GDP growth divided by that sector’s share of GDP (about 0.76), with hours unchanged. The U.S. “extra productivity growth needed” in Table 4 is likewise the TFP shock that does the job, converted into extra real GDP growth with `gdp_gain`.
   The fiscal gap is the permanent revenue increase from FY2027 that brings FY2056 debt back to its FY2026 level on the No AI line; “extra productivity growth needed” is the productivity boost that does the same in each case.
3. **The other ten economies in Table 4** (`code/countries.mjs`, Node.js): the Global Fiscal Explorer’s cross-country engine on each country’s official long-term projection (the IMF for Germany), with the U.S. cases translated: interest rates rise one for one with productivity in the base and bad cases and not at all in the good case; spending fixed in cash or real terms stays fixed through 2031 (base, bad) or 2056 (good); price-indexed pensions and bracket creep as in each country’s rules (rule “indexation + bracket creep”); 2 basis points of debt feedback. **The bad case** adds to every country’s base case the U.S. bad case’s budget cost relative to the U.S. base case, year by year, as a share of GDP, less its Social Security part (`output/us_bad_case_cost.json`; rising to about 1.1 percent of GDP in 2056), and lowers each country’s own pensions with the lower wages under its indexation rules (the engine’s `pensionShock`). That is a deliberate simplification: countries that tax labor more heavily, or pay more generous unemployment benefits, would face a larger cost.

## What is in the package

```
run_all.py                      rebuilds everything, writes output/, then runs verify.py
verify.py                       checks every rebuilt number against expected.csv
expected.csv                    every checked number, typed from the post, with the sentence, cell or label it comes from
code/productivity.py            Figure 1 and the 1995–2005 growth rate
code/us.py                      Figure 2, the U.S. row of Table 4, the bad-case cost passed to the other countries
code/ai_scenarios.py            the post’s U.S. recipe (from the Econvitals chartbook, fiscal/ai_scenarios.py)
code/engine.py                  the U.S. Fiscal Explorer’s engine (chartbook fiscal/engine.py)
code/scenario_charts.py         the realistic-policy recipe and the productivity lever without CBO’s rate link
code/countries.mjs              the other ten economies
code/fiscal_paths_engine.mjs    the Global Fiscal Explorer’s engine
data/                           frozen inputs; data/SOURCES.md documents each
tables/                         Tables 1–3 as CSV (compiled from documents, not computed; see data/SOURCES.md)
output/                         written by run_all.py
```

Changes to the vendored code, all mechanical: `engine.py` reads its bundle from `data/`; `ai_scenarios.py` is the chartbook’s, unchanged (CBO’s unemployment path comes from the bundle); `fiscal_paths_engine.mjs` is the Global Fiscal Explorer’s `engine.js` as of December 6, 2026, unchanged.

## How to run it

Python 3.11 or later (tested with 3.14 on macOS; standard library only) and Node.js 18 or later.

```
python3 run_all.py
```

It takes under a minute. `verify.py` prints PASS or FAIL for every row and writes `output/verify_report.csv`.

## What is not rebuilt here

- **Tables 1 and 2** are compilations of what official forecasters and researchers have published; `tables/` has them as CSV and `data/SOURCES.md` names each document.
- **Table 3** is the author’s list of factors.
- **Market figures quoted in the text** — the Kalshi market’s implied productivity growth for 2026–2031 (about 2.3 percent) and the statement that the base case’s 0.5 point is somewhat less than the amount by which market rates exceed CBO’s projections — come from live prices (Kalshi; Treasury bill and 10-year note yields against CBO’s projections in September 2026) and are not checked here.
- CBO’s 1.8 percent productivity forecast, the Survey of Professional Forecasters and the Blue Chip consensus are quoted from their publications.
