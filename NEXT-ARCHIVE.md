# Archive — econvitals-replication

Finished items that have rolled off `NEXT.md`. **Nothing here is queued work.** The /admin
next-steps panel reads `NEXT.md` and only `NEXT.md`, so this file is invisible to it by
design — which is why finished investigations belong here and never under `## Findings`.

Written by `jobhost-ops/next_archive.py`, daily. Newest sweep first.

## Swept 2026-12-14

### Next
- ~~**Stop the CPI tracker’s back-cast drift in November–December 2025.**~~ Done 2026-12-13: a look-ahead in `regress` for the two months after the October 2025 hole, fixed in both engines (pce-nowcast 9e06995, replication 9a0dfd7) and the cells refreshed; MATCHES. Trimmed-mean drift: Jason chose a 12-month window for the CPI comparisons (2026-12-13); MATCHES.

## Swept 2026-12-11

### Next
- ~~**Bring `measures/data-center-trade/` up to the method chartbook switched to on 2026-12-08** (chartbook 82e9a361f, Jason: "stitch the data together and use the same monthly for everything"). The site now builds every data-center chart from one seasonally adjusted monthly series: Census FT-900 Exhibits 7/8 collected from every archived report since 2000 (`chartbook/render/ft900_enduse_archive.py`: three archive formats, each month from the latest report printing it), each BEA quarter's three months scaled to BEA's total (equal thirds only where a report is missing), Census as printed after BEA's last quarter (`chartbook/render/trade_data_centers.py`); `data-center-imports-monthly` is now SA with no 12-month `ma` column. Rewrite `replicate.py` to that method from public downloads (cache the archive zips so the nightly stays under `check.json`'s 600 s), drop the `ma` compare from `check.json`, update the README's method paragraph. Never widen a tolerance. Done = `tools/check_all.py --only data-center-trade` (or the nightly) shows MATCHES on all 13 series. The nightly `com.jason.econvitals-replication` fails every night until then.~~

## Swept 2026-12-06

### Next
- ~~term-premium, Canada: stop the monthly red. The site fits on a sample ending on a day it FILLED from Valet benchmark yields (2026-10-30 this month); once the Bank of Canada's zero-coupon file covers that day (~3 weeks later), `measures/term-premium/replicate.py` refits on the official number instead and Canada's path/premium drift up to 0.012 pp (2026-11-20 onward; 0.005 allowed). Widening the tolerance was already done once (55800ff) — don't do it again. Fix: have the site record the fit-end day's filled curve in its published index (`tools/interest-rate-decomposer` meta, beside `model_sample`) and have replicate.py fit on that row; done = `tools/check_all.py` shows term-premium MATCHES in the weeks after the BoC file passes the fit-end day.~~ Done 2026-12-05 (27e2ee5, with chartbook a2a996592): fixed at the cause instead — the site now fits only on complete months of official curve data, so the fit never ends on a filled day (Canada fits through 2026-10-30 against an official file through 2026-11-18); `tools/check_all.py --only term-premium` MATCHES at 0.001 on 2026-12-05.

## Swept 2026-11-29

### Blocked
- ~~[blocked] AI Bubble Part 4 (“Nervous Lenders Are Safe Lenders”): on the day the post goes out, copy its finished replication package from Dropbox `/Desk/Research/Wealth-Effect-MPC/AI-Bubble-Aftermath/part4/replication/` into `posts/<the post's slug>/` (leave `licensed/*.csv` out; its `.gitignore` already does), put the post's link in its README where it says “[link added at publication]”, rerun `python run_all.py` in a fresh venv (expect 88 PASS, 27 SKIPPED), add its row to the repo README, commit and push. Blocked on: the post's publication date (it is still in rounds). Done = the folder is live on GitHub and the post's closing note links to it.~~

## Swept 2026-11-18

### Next
- ~~**Recession Explorer replication folder** — it went to Tools and onto the Methods page on 2026-11-17 (`econvitals-site/methods/methods.json`, id `recession-explorer`) with no folder here, and the 2026-11-08 ruling (macro-decisions: every Econvitals original on the Methods page gets one) covers it. Build `measures/recession-explorer/` on the `measures/inequality-explorer/` model (`replicate.py`, `inputs/`, `check.json`, README) that recomputes from agency data the definitions in `econvitals-site/tools/recession-explorer/calc.py` (its docstring is the spec): each recession's gap from trend under the four baselines, the six GDP contributions summing to real GDP's shortfall, and the low point rule; check against the live page's `data.json`. The S&P 500 closes come from Financial Modeling Prep (licensed) — leave them out and say so, as `posts/2026-11-15-how-far-could-stocks-fall/` does. Add the README row under Analytic tools and the folder to `tools/check_all.py`. Done = `python tools/check_all.py` passes with it included and the row is live on GitHub.~~ Done 2026-11-17: `measures/recession-explorer/`, exact on all nine comparisons.
- ~~Publish the Part 3 package (“Consumers Can Handle a Stock Crash”) when the post goes out: it is built and verified (`posts/part3-consumers-stock-crash/`, `python run_all.py` → 414 PASS, 0 FAIL) but deliberately NOT committed, so the post’s numbers do not appear on the public repo before it is sent; `.no-autosave` holds the repo (it lapses 24 hours after it is touched — re-touch it if publication slips). At publication: `git mv` the folder to `posts/<slug>/` (the post’s docx links were built with the provisional slug `2026-11-17-consumers-stock-crash`; use the slug the post actually publishes under and make sure its replication link matches), replace “part3-consumers-stock-crash” in the repo README row and the package README’s “[Links added at publication]” line with the post and appendix URLs, rerun `python run_all.py` in a fresh venv, then commit and push, and `rm .no-autosave`. A backup of the package is in Dropbox `/Desk/Research/Wealth-Effect-MPC/AI-Bubble-Aftermath/replication-package/`. Done = the folder is on GitHub under the slug and the post’s replication line resolves.~~ Done 2026-11-17: published as `posts/2026-11-17-consumers-stock-crash/`.
