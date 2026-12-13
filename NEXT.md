# NEXT

## Next
- ~~**Stop the CPI tracker’s back-cast drift in November–December 2025.**~~ Done 2026-12-13: a look-ahead in `regress` for the two months after the October 2025 hole, fixed in both engines (pce-nowcast 9e06995, replication 9a0dfd7) and the cells refreshed; MATCHES.

## Blocked
- **[Jason’s call, asked 2026-12-13] `release-day-estimate`: trimmed-mean CPI for 2025-01 is 0.305 against the 0.3 tolerance.** Cause established: the weights are today’s Cleveland Fed table rolled back (`replicate.py` and production `chartbook/render/compute_median_cpi.py` alike), and each month’s new table moves the oldest months (2025-01 went 0.25 → 0.305 over the month; regional-rent seasonal adjustment tested, not the cause; prior-month weights tested, worse). Options put to him: (1, default) compare the four CPI series over the latest 12 months, tolerances unchanged (worst then 0.20); (2) rebuild history from the weights the Cleveland Fed used each year (BLS annual relative importance incl. the four regional rent splits — not in the bulk aspect file). On his answer: change `check.json` / the script and the README’s How close paragraph; done = `tools/check_all.py --only release-day-estimate` MATCHES.
