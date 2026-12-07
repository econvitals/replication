# Replication package: “Growth Helps the Budget Twice”

This package reproduces every computed number, table and figure in “Growth Helps the Budget Twice,” an Occasional Post by Jason Furman on Econvitals (December 7, 2026). It starts from CBO’s published files and the Econvitals U.S. Fiscal Explorer’s engine, and ends by checking each rebuilt number against the post. The engine is the one of December 6, 2026, in which Social Security, Medicare, Medicaid and the other wage-linked programs follow compensation after 2036 (the change the post’s closing note describes).

**On econvitals.org:** [“Growth Helps the Budget Twice”](https://econvitals.org/posts/2026-12-07-growth-helps-the-budget-twice/), a follow-up to [“AI Will Help Budgets, Unlikely to Save Them”](https://econvitals.org/posts/2026-12-06-can-ai-fix-government-budgets/). Readers can change the assumptions on the [Productivity scenarios tab](https://econvitals.org/tools/fiscal-explorer/?p=productivity) of the U.S. Fiscal Explorer, which runs the same engine; its own replication is in [`measures/fiscal-explorer`](https://github.com/econvitals/replication/tree/main/measures/fiscal-explorer).

**How close.** Exact. `python run_all.py` rebuilds every number from the frozen inputs and ends `verify: 115 PASS, 0 FAIL`.

**Keys and network.** None. Nothing here uses the network.

## What the post computes

1. **Table 1, Table 2 and the CBO section** (`code/cbo_tool.py`, `code/post.py`). CBO’s rules-of-thumb tool, *How Changes in Economic Conditions Might Affect the Federal Budget: 2026 to 2036* (CBO publication 61914), raises growth of total factor productivity (TFP) by up to 0.5 percentage point a year. The package takes CBO’s own run at 0.5 point in every year from 2026 to 2036 (revenues, mandatory spending, net interest including the higher interest rates CBO’s rule builds in, and nominal GDP) and scales it linearly, which is how the tool itself behaves to within about 1 percent. It then finds the TFP increase that leaves debt as a share of GDP the same in 2035 and 2036: 0.83 point, which raises real GDP growth by 1.0 point a year on average over 2027–2036 and the 10-year Treasury rate by 1.0 point by 2036. GDP, the denominator, moves with the shock. Table 2 splits the change in the 2036 primary deficit: each program in CBO’s February 2026 baseline divided by the larger GDP, plus CBO’s added mandatory spending and added revenue.
2. **The algebra example.** One point of extra GDP growth with CBO’s interest-rate response and CBO’s long-term spending rules (the Explorer’s engine with CBO’s projection as the starting point and no debt feedback), against two points of extra nominal GDP growth with CBO’s own interest rates and primary deficits unchanged (the debt identity run by hand on CBO’s baseline).
3. **Figure 1 and Table 4** (`code/engine.py`, the Explorer’s `ai_case`): the Explorer’s default starting point (CBO’s February 2026 projection, with Treasury’s actual figures for fiscal 2026, plus half the cost of four current-policy changes, about 1 percent of GDP a year, and interest rates 2 basis points higher for each percentage point by which debt exceeds CBO’s path). Each cell of Table 4 is the extra real GDP growth a year from productivity, from 2027, that meets one of three conditions: debt/GDP the same in 2056 as in 2055; debt in 2056 back to its FY2026 level; debt/GDP the same in 2036 as in 2035. The rows vary the interest-rate response (0, 50 and 100 percent of CBO’s rule), discretionary spending (constant in real terms through 2056, or a constant share of GDP from 2031) and the bad case’s labor shock (unemployment rising to 15 percent by 2036, the labor share falling to 50 percent by 2056). Figure 1 is the realistic baseline and the base case at the growth that returns debt to its 2026 level. The three circled cells are the Explorer’s good, base and bad cases (`ai_panel`), and the package checks that they agree.
4. **The Boston temperature** (`data/boston_christmas_high.json`): the share of Christmas Days, 1872–2025, with a high of 55°F or more.

## What is in the package

```
run_all.py                 rebuilds everything, writes output/, then runs verify.py
verify.py                  checks every rebuilt number against expected.csv
expected.csv               every checked number, typed from the post, with the sentence or table cell it comes from
code/post.py               all of the post's calculations
code/appendix.py           the online appendix (a changing labor share, Appendix Figures 1-4)
code/cbo_tool.py           CBO's rules-of-thumb tool rebuilt from CBO's files (chartbook fiscal/reference/econ-conditions-61914/prototype_engine.py)
code/engine.py             the U.S. Fiscal Explorer's engine (chartbook fiscal/engine.py)
data/                      frozen inputs; data/SOURCES.md documents each
tables/                    Table 3 as CSV (the author's list, reused from the previous post)
output/                    written by run_all.py
```

Changes to the vendored code, all mechanical: both files read their inputs from `data/`; `cbo_tool.py` keeps only the productivity lever and drops its validation printout against CBO’s other exports.

## How to run it

Python 3.11 or later, standard library only (tested with 3.14 on macOS).

```
python3 run_all.py
```

It takes about a minute. `verify.py` prints PASS or FAIL for every row and writes `output/verify_report.csv`.

## What is not rebuilt here

- **Table 3** is the author’s list of factors (from “Can AI Fix Government Budgets?”).
- The provisions behind the realistic starting point (the 2025 reconciliation act’s tips, overtime, senior and car-loan deductions expiring after 2028, the tariffs, the scheduled low-income spending cuts and defense) are CBO’s and others’ published estimates, carried in the Explorer’s data; see `measures/fiscal-explorer`.

**The online appendix** (`code/appendix.py`, on the same engine): labor’s share of national income falls from 60.8 to 50 percent in a straight line by 2056 with GDP unchanged, modeled two ways: as the Explorer does it (revenue falls; Social Security follows compensation through its lag weights; Medicare, Medicaid and other programs follow CBO’s Budgetary Feedback Model) and “revenue only” (the same revenue, no program responds). Appendix Figures 1–4 start from CBO’s baseline (Figure 4: labor’s share falls to 50 percent at once in 2027); Appendix Figure 5 is the bad case at 0.5 point of extra GDP growth. Appendix Figure 2’s right panel has the labor share falling to 50 percent at once, in 2027, and staying there. Outputs: `output/appendix_figures_1_3.csv`, `output/appendix_figure_2_immediate.csv`, `output/appendix_figure_4.csv` (immediate fall), `output/appendix_figure_5.csv` (bad case).
