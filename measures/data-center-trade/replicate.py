"""Trade Balance Excluding Data-Center Goods — rebuilds the charts on
econvitals.org/other/tradedetail/ (both views of its Percent of GDP | Dollars switch).

    python replicate.py     # needs FRED_API_KEY and BEA_API_KEY; CENSUS_API_KEY for the gold bar
                            # writes output/ytd.csv, output/imports_index.csv,
                            # output/change_since_2024.csv, output/imports_monthly.csv

Data-center goods are four Census end-use categories: computers, computer accessories and parts,
semiconductors, and telecommunications equipment. Each is one monthly, seasonally adjusted series:
Census's own monthly figures from the FT-900's exhibits 7 (exports) and 8 (imports), collected from
every archived report since January 2000 (each month from the latest report that prints it), with
each of BEA's quarters (international transactions, table 2.1, seasonally adjusted) scaling its
three months to BEA's total, and Census's figures as printed after BEA's latest quarter.
"Everything else" is the total goods-and-services balance less their net exports. Each year's bar
sums the same months, January through the latest month published.
"""
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.econdata import CACHE, USER_AGENT, fred, get, key, save  # noqa: E402

# Chart label, BEA ITA indicator (after "ExpGds"/"ImpGds"), FT-900 exhibit 7/8 row label.
CATS = [("Computers", "Comp", "Computers"),
        ("Computer parts and accessories", "CompAccPeriAndParts", "Computer accessories"),
        ("Semiconductors", "Semiconductors", "Semiconductors"),
        ("Telecommunications equipment", "TelecomEquip", "Telecommunications equipment")]
FT900 = "https://www.census.gov/foreign-trade/Press-Release/current_press_release/{}.xlsx"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
BASE_YEAR, BASE_QUARTER = 2024, pd.Period("2024Q4")     # the year and quarter before the tariffs


def bea_ita(indicator: str) -> pd.Series:
    """One BEA international-transactions line, quarterly, seasonally adjusted, $ millions."""
    params = {"UserID": key("BEA_API_KEY"), "method": "GetData", "datasetname": "ITA",
              "Indicator": indicator, "AreaOrCountry": "AllCountries", "Frequency": "QSA",
              "Year": "ALL", "ResultFormat": "JSON"}
    res = json.loads(get("https://apps.bea.gov/api/data", params))["BEAAPI"].get("Results", {})
    if not res.get("Data"):
        raise RuntimeError(f"BEA ITA {indicator}: {res.get('Error', 'no data')}")
    s = {pd.Period(r["TimePeriod"], "Q"): float(r["DataValue"].replace(",", ""))
         for r in res["Data"] if r.get("DataValue") not in (None, "", "(D)")}
    return pd.Series(s).sort_index()


def ft900_exhibit(name: str) -> dict:
    """The current FT-900's exhibit 7 (exports) or 8 (imports), seasonally adjusted part:
    {'month': Period, 'rows': {label: (this month, last month, year to date)}}, $ millions."""
    ws = openpyxl.load_workbook(io.BytesIO(get(FT900.format(name), binary=True)),
                                read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if r and str(r[0] or "").startswith("Item"))
    month = MONTHS.index(str(rows[head][1]).strip()) + 1
    year = int(str(rows[head + 1][1]).split()[0])
    out = {}
    for r in rows[head + 2:]:
        if r and isinstance(r[0], str) and isinstance(r[1], (int, float)):
            out.setdefault(r[0].strip(), (float(r[1]), float(r[2]), float(r[4])))  # Part A first
    return {"month": pd.Period(year=year, month=month, freq="M"), "rows": out}


def ft900_history() -> pd.DataFrame:
    """Census's FT-900 exhibit 1 history, monthly from 1992: balance, exports and imports, each
    total / goods / services, by position (checked against the header row)."""
    url = "https://www.census.gov/foreign-trade/statistics/historical/exhibit_history.xlsx"
    wb = openpyxl.load_workbook(io.BytesIO(get(url, binary=True)), read_only=True, data_only=True)
    rows = list(wb["exhibit_history"].iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if str(r[0] or "").strip() == "Period")
    cols = [f"{band}_{str(c).replace('(1)', '').strip().lower()}"
            for band in ("bal", "exp", "imp") for c in rows[head][1:4]]
    assert cols[:3] == ["bal_total", "bal_goods", "bal_services"], rows[head]
    data, year = {}, None
    for r in rows[head + 1:]:
        label = str(r[0] or "").strip()
        if label.isdigit() and len(label) == 4:          # a year heading; its months follow
            year = int(label)
        elif label in MONTHS and year and isinstance(r[1], (int, float)):
            data[pd.Period(year=year, month=MONTHS.index(label) + 1, freq="M")] = r[1:10]
    return pd.DataFrame.from_dict(data, orient="index", columns=cols).astype(float)


# ---------------------------------------------------------------- the FT-900 archive
# Census publishes no monthly seasonally adjusted history for five-digit end-use lines, only each
# month's report, whose exhibits 7 and 8 print that month and the one before. Collected across every
# archived report since 2000 they are a monthly history. Three archive formats:
#     ft900xlsx_YYMM.zip   exh7.xlsx / exh8.xlsx   (December 2020 on)
#     ft900xls_YYMM.zip    exh7.xls  / exh8.xls    (2005 to November 2020)
#     ft900_YYMM.zip       EXH7.TXT  / EXH8.TXT    (2000-2004, fixed-width text)
# An archived report never changes, so its two exhibits are kept for good under the cache
# (the first run downloads about 1 GB of zips, one at a time, in ten minutes or so; every later
# run one or none; the zips themselves are not kept). If Census pauses the downloads, the script
# stops and says so; run it again later and it carries on where it left off.
ARCHIVE = "https://www.census.gov/foreign-trade/Press-Release/ft900/"
ARCHIVE_CACHE = CACHE / "ft900_archive"
FIRST_REPORT = pd.Period("2000-01", "M")


def _archive_zip(url: str) -> bytes | None:
    """The zip's bytes, or None when Census answers 404. Anything else that still fails after
    four tries raises: a timeout is not a missing report."""
    last = None
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=180, headers={"User-Agent": USER_AGENT})
            if r.status_code == 404:
                return None
            if r.status_code == 200 and r.content.startswith(b"PK"):
                return r.content
            last = f"HTTP {r.status_code}"
            if r.status_code == 429:                             # Census rations its archive
                wait = int(r.headers.get("Retry-After") or 0) or 30 * (attempt + 1)
                if wait > 120:
                    raise RuntimeError(
                        f"Census has paused downloads from this computer for {wait // 60} minutes "
                        f"(HTTP 429 on {url}). The reports already downloaded are kept under "
                        f"{ARCHIVE_CACHE}; run the script again after the pause.")
                time.sleep(wait)
                continue
        except requests.RequestException as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def _archive_files(report: pd.Period) -> dict | None:
    """{'x': (name, bytes), 'm': (name, bytes)} for one archived report; None if Census has none
    (it has no reports for May 2001 to December 2002, or March 2003)."""
    yymm = f"{report.year % 100:02d}{report.month:02d}"
    folder = ARCHIVE_CACHE / yymm
    if (folder / "none").exists():
        return None
    if folder.exists():
        got = {("x" if "7" in p.stem else "m"): (p.name, p.read_bytes())
               for p in folder.iterdir() if p.name != "none"}
        if len(got) == 2:
            return got
    first = ("ft900xlsx" if report >= pd.Period("2020-12", "M") else
             "ft900xls" if report >= pd.Period("2005-01", "M") else "ft900")
    for kind in (first, *(k for k in ("ft900xlsx", "ft900xls", "ft900") if k != first)):
        body = _archive_zip(f"{ARCHIVE}{kind}_{yymm}.zip")
        if body is None:                                         # no archive in this format
            continue
        z = zipfile.ZipFile(io.BytesIO(body))
        got = {}
        for n in z.namelist():
            stem = Path(n).name.lower()
            if stem in ("exh7.xlsx", "exh7.xls", "exh7.txt"):
                got["x"] = (Path(n).name, z.read(n))
            elif stem in ("exh8.xlsx", "exh8.xls", "exh8.txt"):
                got["m"] = (Path(n).name, z.read(n))
        if len(got) == 2:
            folder.mkdir(parents=True, exist_ok=True)
            for name, data in got.values():
                (folder / name).write_bytes(data)
            time.sleep(1)
            return got
    if report < pd.Timestamp.today().to_period("M") - 12:       # long gone, not merely late
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "none").touch()
    return None


def _number(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").replace(",", "").strip()
    if s in ("(-)", "-", ""):
        return 0.0 if s else None
    try:
        return float(s)
    except ValueError:
        return None


def _archive_parse(name: str, data: bytes, report: pd.Period) -> dict:
    """{row label: (this month, last month)} from the seasonally adjusted part (Part A) of one
    archived exhibit: the first occurrence of each label. Checks the header names the report's
    month, so a mis-filed workbook cannot slip in."""
    want = MONTHS[report.month - 1].lower()
    labels = [row for _, _, row in CATS]
    out = {}
    if name.lower().endswith(".txt"):
        text = data.decode("latin-1")
        assert "SEASONALLY ADJUSTED" in text.upper()[:600], name
        head = next(line for line in text.splitlines() if "Item" in line)
        assert want in head.lower(), (name, head)
        for line in text.splitlines():
            for lab in labels:
                hit = re.match(rf"^{re.escape(lab)}\s{{2,}}([-\d,()]+)\s+([-\d,()]+)", line)
                if hit and lab not in out:
                    out[lab] = (_number(hit.group(1)), _number(hit.group(2)))
    else:
        rows = pd.read_excel(io.BytesIO(data), header=None, sheet_name=0).values.tolist()
        assert any("seasonally adjusted" in str(r[0]).lower() for r in rows[:4]), name
        hi = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Item"))
        near = " ".join(str(rows[i][1]) for i in range(max(0, hi - 1), min(len(rows), hi + 2)))
        assert want in near.lower(), (name, rows[hi][:3])
        for r in rows[hi:]:
            lab = str(r[0]).strip()
            if lab in labels and lab not in out:
                cur, prev = _number(r[1]), _number(r[2])
                if cur is not None and prev is not None:
                    out[lab] = (cur, prev)
    missing = set(labels) - set(out)
    if missing:
        raise RuntimeError(f"FT-900 {report} {name}: no row for {sorted(missing)}")
    return out


def census_monthly(latest: pd.Period) -> dict:
    """{'x' | 'm': {row label: pd.Series}} — Census's monthly figures, $ millions, each month
    from the latest archived report through `latest` that prints it."""
    reports = list(pd.period_range(FIRST_REPORT, latest))
    files = {report: _archive_files(report) for report in reports}   # one at a time: Census
                                                                    # pauses a computer that hurries
    out = {"x": {}, "m": {}}
    for report in reports:                                      # later reports overwrite earlier
        if files[report] is None:
            continue
        for side in ("x", "m"):
            for lab, (cur, prev) in _archive_parse(*files[report][side], report).items():
                out[side].setdefault(lab, {})[report] = cur
                out[side][lab][report - 1] = prev
    return {side: {lab: pd.Series(d).sort_index() for lab, d in by.items()}
            for side, by in out.items()}


def monthly(quarterly: pd.Series, census: pd.Series, exhibit_row: tuple,
            latest: pd.Period) -> pd.Series:
    """One end-use line, monthly, $ millions: within each BEA quarter, Census's three months scaled
    to BEA's total (equal thirds where a month is missing or the scale factor falls outside
    0.5-2); after BEA's latest quarter, Census's months as printed. The current report's two
    months come from the current exhibit. A month after BEA's latest quarter that no report
    supplies gets an equal share of what the exhibit's year to date leaves."""
    cur, prev, ytd = exhibit_row
    census = census.copy()
    census[latest], census[latest - 1] = cur, prev
    census = census[census.index <= latest]
    out = {}
    for q, v in quarterly.items():
        months = list(pd.period_range(q.asfreq("M", "s"), q.asfreq("M", "e")))
        total = sum(census.get(m, 0.0) for m in months)
        if all(m in census.index for m in months) and total > 0 and 0.5 <= v / total <= 2.0:
            for m in months:
                out[m] = census[m] * v / total
        else:
            for m in months:
                out[m] = v / 3
    after = quarterly.index.max().asfreq("M", "e") + 1
    for m, v in census.items():
        if m >= after:
            out[m] = v
    gap = [m for m in pd.period_range(f"{latest.year}-01", latest, freq="M")
           if m >= after and m not in out]
    if gap:
        have = sum(v for m, v in out.items() if m.year == latest.year and m <= latest)
        for m in gap:
            out[m] = (ytd - have) / len(gap)
    return pd.Series(out).sort_index()


def monthly_gdp(q: pd.Series) -> pd.Series:
    """Quarterly GDP (SAAR) to months: each quarter sits on its middle month, months between are
    interpolated log-linearly, and the year after the last quarter extends its latest growth."""
    t = np.array([p.year * 12 + p.quarter * 3 - 2 for p in q.index])  # middle month, counted
    lv = np.log(q.values)
    months = np.arange(t[0], t[-1] + 13)
    val = np.interp(months, t, lv)
    after = months > t[-1]
    val[after] = lv[-1] + (months[after] - t[-1]) * (lv[-1] - lv[-2]) / 3
    idx = [pd.Period(year=m // 12, month=m % 12 + 1, freq="M") for m in months]
    return pd.Series(np.exp(val), index=idx)


def year_to_date(s: pd.Series, through: int) -> pd.Series:
    """Sum of January..`through` for every year with all those months present."""
    s = s[[p.month <= through for p in s.index]]
    by_year = s.groupby([p.year for p in s.index])
    return by_year.sum()[by_year.count() == through]


# ---------------------------------------------------------------- the data-center lines
exports, imports = ft900_exhibit("exh7"), ft900_exhibit("exh8")
latest = exports["month"]
assert imports["month"] == latest, "the FT-900 exhibits disagree on the month"
census = census_monthly(latest)
net, dc_imports = {}, 0
for label, ita, row in CATS:
    x = monthly(bea_ita("ExpGds" + ita), census["x"][row], exports["rows"][row], latest)
    m = monthly(bea_ita("ImpGds" + ita), census["m"][row], imports["rows"][row], latest)
    net[label] = (x - m).dropna()
    dc_imports = dc_imports + m
dc_net = sum(net.values()).dropna()                               # $ millions, monthly

# The published balances: the FT-900's exhibit 1 history (balance-of-payments basis, seasonally
# adjusted, $ millions). FRED carries the same series (BOPGSTB, BOPGTB, BOPSTB, BOPGIMP), but its
# copies of 1999-2011 and 2016 have not taken some of Census's revisions (up to $1.2 billion a
# month in 1999-2000), so the history comes from Census's own workbook.
history = ft900_history()
total, goods, services = history["bal_total"], history["bal_goods"], history["bal_services"]
goods_imports = history["imp_goods"]
gdp_q = fred("GDP", "1990-01-01")                                 # nominal GDP, $ billions, SAAR
gdp_q.index = gdp_q.index.to_period("Q")
gdp = monthly_gdp(gdp_q)

# ---------------------------------------------------------------- 1. the year-to-date bars
through = latest.month
gdp_ytd = year_to_date(gdp / 12, through)                         # $ billions
panels = {"total": total, "dc": dc_net, "ex_dc": (total - dc_net).dropna(),
          "goods_ex_dc": (goods - dc_net).dropna()}
ytd = pd.DataFrame({k: year_to_date(v[v.index >= pd.Period("1999-01")], through) / 1000
                    for k, v in panels.items()}).dropna()
for k in panels:
    ytd[k + "_pct_gdp"] = 100 * ytd[k] / gdp_ytd.reindex(ytd.index)
ytd.index = pd.to_datetime([f"{y}-01-01" for y in ytd.index])
ytd.index.name = "date"
save(ytd, HERE, "ytd")

# ---------------------------------------------------------------- 2. imports, indexed to 2024 Q4
def quarterly_sum(s: pd.Series) -> pd.Series:
    q = s.groupby(s.index.asfreq("Q"))
    return q.sum()[q.count() == 3]


dcq, gq = quarterly_sum(dc_imports.dropna()), quarterly_sum(goods_imports)
both = dcq.index.intersection(gq.index)
both = both[both.year >= 2019]
index = pd.DataFrame({"dc": 100 * dcq[both] / dcq[BASE_QUARTER],
                      "other": 100 * (gq - dcq)[both] / (gq - dcq)[BASE_QUARTER]})
index.index = both.to_timestamp()
index.index.name = "date"
save(index, HERE, "imports_index")

# ---------------------------------------------------------------- 3. the change since 2024
def census_gold(flow: str) -> pd.Series:
    """Nonmonetary gold, HS 7108 + 7115, Census basis (not seasonally adjusted), $ millions."""
    prefix, value = ("E", "ALL_VAL_MO") if flow == "exports" else ("I", "GEN_VAL_MO")
    out = pd.Series(dtype=float)
    for hs in ("7108", "7115"):
        rows = json.loads(get(f"https://api.census.gov/data/timeseries/intltrade/{flow}/hs",
                              {"get": value, "COMM_LVL": "HS4", f"{prefix}_COMMODITY": hs,
                               "time": "from 2013-01", "key": key("CENSUS_API_KEY")}, timeout=120))
        out = out.add(pd.Series({pd.Period(r[-1], "M"): float(r[0]) / 1e6 for r in rows[1:]}),
                      fill_value=0)
    return out


try:
    gold = (census_gold("exports") - census_gold("imports")).dropna()
    for m, i in ((latest, 0), (latest - 1, 1)):     # a month the product data has not reached
        if m not in gold.index:
            gold[m] = exports["rows"]["Nonmonetary gold"][i] - imports["rows"]["Nonmonetary gold"][i]
    gold = gold.sort_index()
except SystemExit as e:                              # no CENSUS_API_KEY: skip the change chart
    gold = None
    print(f"(change chart skipped: {e})")

if gold is not None:
    parts = [("Total trade balance", "Total", total), ("Services", "Everything else", services),
             ("Gold", "Everything else", gold)]
    parts += [(label, "Data-center goods", net[label]) for label, _, _ in CATS]
    parts += [("All other goods", "Everything else", (goods - gold - dc_net).dropna())]
    gdp_mn = year_to_date(gdp * 1000 / 12, through)               # $ millions, same months
    rows = []
    for label, group, s in parts:
        sums = year_to_date(s, through)
        rows.append({"label": label, "group": group,
                     "value": (sums[latest.year] - sums[BASE_YEAR]) / 1000,
                     "value_pct_gdp": 100 * (sums[latest.year] / gdp_mn[latest.year]
                                             - sums[BASE_YEAR] / gdp_mn[BASE_YEAR])})
    change = pd.DataFrame(rows).set_index("label")
    save(change, HERE, "change_since_2024")
    print(f"Change, January–{MONTHS[through - 1]} {latest.year} vs. {BASE_YEAR}:")
    print(change.round(2).to_string(), "\n")

print(f"FT-900 through {MONTHS[through - 1]} {latest.year}. Year to date ($ billions, % of GDP):")
print(ytd.tail(3).round(2).to_string())
print("\nGoods imports, 2024 Q4 = 100:")
print(index.tail(3).round(2).to_string())

# ---------------------------------------------------------------- 4. imports, monthly
# The page's first chart: imports of the same four categories, monthly, seasonally adjusted, the
# same series every other chart here uses, from 2019, in $ billions.
im = dc_imports.dropna()
monthly_imports = pd.DataFrame({"value": im[im.index >= pd.Period("2019-01")] / 1000})
monthly_imports.index = monthly_imports.index.to_timestamp()
monthly_imports.index.name = "date"
save(monthly_imports, HERE, "imports_monthly")
print("\nImports of data-center goods, monthly, $ billions, seasonally adjusted:")
print(monthly_imports.tail(3).round(1).to_string())
