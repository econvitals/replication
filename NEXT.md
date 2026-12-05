# NEXT

## Next
- ~~term-premium, Canada: stop the monthly red. The site fits on a sample ending on a day it FILLED from Valet benchmark yields (2026-10-30 this month); once the Bank of Canada's zero-coupon file covers that day (~3 weeks later), `measures/term-premium/replicate.py` refits on the official number instead and Canada's path/premium drift up to 0.012 pp (2026-11-20 onward; 0.005 allowed). Widening the tolerance was already done once (55800ff) — don't do it again. Fix: have the site record the fit-end day's filled curve in its published index (`tools/interest-rate-decomposer` meta, beside `model_sample`) and have replicate.py fit on that row; done = `tools/check_all.py` shows term-premium MATCHES in the weeks after the BoC file passes the fit-end day.~~ Done 2026-12-05 (27e2ee5, with chartbook a2a996592): fixed at the cause instead — the site now fits only on complete months of official curve data, so the fit never ends on a filled day (Canada fits through 2026-10-30 against an official file through 2026-11-18); `tools/check_all.py --only term-premium` MATCHES at 0.001 on 2026-12-05.

## Blocked
