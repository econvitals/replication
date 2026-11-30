# Replication package: “What Pushes Back If AI Busts”

This package rebuilds the numbers and figures in “What Pushes Back If AI Busts,” an Occasional Post by Jason Furman on Econvitals (November 30, 2026), the fifth and last part of the series “The AI Boom and Its Risks,” and checks each one against the post.

**On econvitals.org:** [“What Pushes Back If AI Busts”](https://econvitals.org/posts/2026-11-30-what-pushes-back/). The earlier parts have their own packages beside this one: [Part 1](../2026-11-09-ai-boom-two-engines/), [Part 2](../2026-11-15-how-far-could-stocks-fall/), [Part 3](../2026-11-17-consumers-stock-crash/) and [Part 4](../2026-11-28-nervous-lenders-safe-lenders/).

**Complete.** Everything comes from public data in `data/`; nothing here is licensed. `python run_all.py` rebuilds every data-based number in the post and ends `verify: 56 PASS, 0 FAIL, 10 CITED`. The ten cited rows are numbers the post takes from elsewhere (Parts 1 and 3, two studies, market prices, two laws); they are listed in `expected.csv` with their source and not checked by code.

**Keys.** None for the main run, which never touches the network. `refresh/fetch_public.py` re-pulls the inputs and needs a free FRED key.

## What the post computes

1. **Figure 1, investment in three booms.** The rise in investment as a share of GDP over each boom, split into what was made in the United States and what was imported: computers, communication equipment and communication structures from 1991Q4 to 2000Q4; residential investment from 2000Q4 to 2005Q4; computers, communication equipment and data centers from 2023Q4 to 2026Q3. The imported share is the change in net imports of computers, peripherals and parts over the change in investment for 1991–2000 (telecom equipment and semiconductors were roughly balanced in 2000), Part 1's import shares by type for AI (90 percent for computers, 80 for communication equipment, 10 for structures) and 10 percent for housing.
2. **Figure 2, jobs in each boom's industries,** as a percent of all payroll jobs at the boom's start: telecommunications, computer and electronic products manufacturing, computer systems design, data processing and hosting, and web search and other information services, plus construction (heavy and civil engineering for 1991–2000; residential building and specialty trades for 2001–05; nonresidential building and specialty trades, heavy and civil engineering and electrical equipment manufacturing for AI, an upper bound since it includes factories and other buildings).
3. **Figure 3,** private construction spending by type, September 2024 to September 2026, deflated by the producer price index for final demand construction.
4. **Housing starts** (12-month average against the average since 1959) and **real house prices** (the FHFA purchase-only index divided by the CPI, against the 2006 peak), in the text.
5. **Figure 4,** residential investment as a share of GDP since 1990, and the comparison in the text: closing the gap to the 1990–2026 average with 90 percent domestic content is about twice the domestic content of the AI investment boom.
6. **Figure 5 and the interest rates:** the change in the 10-year yield since the end of 2025 and its two parts, month by month, from the Econvitals Interest Rate Decomposer; the Fed's 2026 increase and its cuts after 2001 and in 2007–08; the rise in debt held by the public since 2019 times 2.5 basis points per point of GDP; where the real broad dollar stands in its history.

## Files

```
run_all.py        rebuild.py, then figures.py, then verify.py
rebuild.py        every calculation; writes output/numbers.json and output/series/*.csv (what each figure plots)
figures.py        Figures 1-5 in plain matplotlib (not the post's house style)
verify.py         checks output/numbers.json against expected.csv; writes output/verify_report.csv
expected.csv      every number in the post's text and figures, typed from the post, with its sentence
data/             the frozen inputs and SOURCES.md
refresh/          fetch_public.py, which rebuilds data/ from the publishers
```

Python 3.10 or later; `pip install -r requirements.txt` (matplotlib for the figures; the numbers need only the standard library).

License: CC0 (see LICENSE).
