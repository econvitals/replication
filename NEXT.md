# NEXT

## Next
- ~~**Bring `measures/data-center-trade/` up to the method chartbook switched to on 2026-12-08** (chartbook 82e9a361f, Jason: "stitch the data together and use the same monthly for everything"). The site now builds every data-center chart from one seasonally adjusted monthly series: Census FT-900 Exhibits 7/8 collected from every archived report since 2000 (`chartbook/render/ft900_enduse_archive.py`: three archive formats, each month from the latest report printing it), each BEA quarter's three months scaled to BEA's total (equal thirds only where a report is missing), Census as printed after BEA's last quarter (`chartbook/render/trade_data_centers.py`); `data-center-imports-monthly` is now SA with no 12-month `ma` column. Rewrite `replicate.py` to that method from public downloads (cache the archive zips so the nightly stays under `check.json`'s 600 s), drop the `ma` compare from `check.json`, update the README's method paragraph. Never widen a tolerance. Done = `tools/check_all.py --only data-center-trade` (or the nightly) shows MATCHES on all 13 series. The nightly `com.jason.econvitals-replication` fails every night until then.~~

## Blocked
