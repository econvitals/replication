"""AI Monitor, Markets tab: rebuilds the Econvitals calculations behind the tab from public data.

    python replicate.py markets          # from this folder; needs BEA_API_KEY

A fresh implementation of the definitions on the page's About tab (Markets section), sharing no code with
Econvitals' builder. Five pieces, each compared with the page's data file (lab/ai-monitor/markets.json):

1. SEVEN AI COMPANIES AGAINST THE REST OF THE MARKET, every trading day since December 31, 2019.
   The seven: Nvidia, Microsoft, Alphabet, Amazon, Meta, Broadcom, Oracle.
     a company's market value ($ billions) = shares outstanding x the closing price of its main listed class
       shares   SEC EDGAR company facts. Nvidia, Microsoft, Amazon, Broadcom and Oracle: the cover-page count of
                all classes (dei:EntityCommonStockSharesOutstanding), dated the day it is "as of". Alphabet: the
                balance-sheet count (us-gaap:CommonStockSharesOutstanding), dated the balance sheet. Meta (which
                tags its counts by class only, and the company-facts API drops class detail): the quarter's
                weighted-average basic shares, dated at the middle of the quarter. Where one date is reported
                more than once, the latest filing wins. Counts from June 2018 on.
                Between two dates the count is filled in linearly by calendar day; before the first and after
                the last it is held flat.
                Prices are adjusted for stock splits, so a count from before a split is multiplied by the split
                ratio (Nvidia 4 for 1 on July 20, 2021 and 10 for 1 on June 10, 2024; Broadcom 10 for 1 on
                July 15, 2024; Amazon 20 for 1 on June 6, 2022; Alphabet 20 for 1 on July 18, 2022). "Before"
                is judged by the count's own date, except for Alphabet's balance-sheet counts, judged by the
                date they were FILED, because a later filing restates earlier balance sheets on the new basis.
       prices   Nasdaq's historical quotes (official closes, split-adjusted, not dividend-adjusted), from its
                public quote service. If that service refuses or hangs, Yahoo Finance's chart file (also split-
                adjusted, not dividend-adjusted) is used instead and the run says so.
     the market ($ billions) = Federal Reserve Financial Accounts (Z.1) table F.51.1, U.S. public companies'
       equity (LM883164115) less shares issued by closed-end funds (LM554090005) and exchange-traded funds
       (LM564090005), at each quarter end from 2018 Q4. Between two published quarter ends it moves with the
       closing price of the Vanguard Total Stock Market ETF (VTI), bent by a constant factor per trading day so
       that it lands exactly on the later quarter end:
           M(t) = M(q0) x VTI(t)/VTI(q0) x k^((t - q0)/(q1 - q0)),   k = [M(q1)/M(q0)] / [VTI(q1)/VTI(q0)]
       with t, q0, q1 counted in VTI trading days and each quarter end placed on the last VTI close on or
       before it. After the last published quarter end it moves with VTI alone.
     the rest = the market less the seven; the seven's share = 100 x the seven / the market.
   Days: every VTI trading day from December 31, 2019 on which all seven have a close.
   Two benchmarks, each a single day: "2019" = December 31, 2019 and "2022" = November 30, 2022. For each:
   both lines as 100 x value / value on the benchmark day; and, on the latest day L (see below),
       kept_pace  = seven(base) x rest(L) / rest(base)       (the seven, had they only kept pace)
       extra_gain = seven(L) - kept_pace                      (the page's "AI stock gain")
   with the shares, indexes and each company's value then and on L.
   L is the day the page's file was built through (its seven.as_of), so the nightly comparison sets like
   against like; when the script's prices do not reach that day, its own latest day is used.

2. THE VALUE OF U.S. STOCKS RELATIVE TO GDP, quarterly since 1990: Z.1 table F.51.1, nonfinancial corporations'
   equity (LM103164105) plus domestic financial sectors' (LM793164105), less closed-end funds' (LM554090005)
   and exchange-traded funds' (LM564090005) shares, over BEA nominal GDP (NIPA Table 1.1.5, line 1, A191RC),
   x 100. The same series as the Risk Monitor's "value of U.S. stocks, percent of GDP" (that folder rebuilds it
   from the same four codes); written again here so this module stands alone. The 2019 Q4 and 2022 Q4 levels
   and the series' high.

3. THE FIVE LARGEST SPENDERS' FINANCES by calendar quarter: Microsoft, Alphabet, Amazon, Meta, Oracle, from SEC
   EDGAR company facts.
     Flows (capital spending, cash from operations, dividends paid) are reported for the fiscal year to date.
     A single quarter is the three-month figure where one is reported, else the longer span ending that day
     less the span from the same start ending about a quarter earlier (six months less three, the year less
     nine months). Spans are taken tag by tag; where one span is filed more than once the latest filing wins.
       capital spending  PaymentsToAcquirePropertyPlantAndEquipment (Amazon: PaymentsToAcquireProductiveAssets,
                         then PaymentsForProceedsFromProductiveAssets for 2017, then the standard tag); the first
                         tag that gives a quarter wins it
       cash from ops     NetCashProvidedByUsedInOperatingActivities, then ...ContinuingOperations
       dividends paid    PaymentsOfDividends, PaymentsOfDividendsCommonStock and PaymentsOfOrdinaryDividends
                         pooled as one line (the first listed wins a span two of them report), then
                         differenced. Zero before a company's first dividend since 2018; after it, a quarter
                         with no figure is unknown.
     A fiscal quarter is counted in the calendar quarter that holds its last day (Oracle's quarters end in
     February, May, August and November). Quarters from 2018.
     Borrowings at each quarter end, the sum of each company's parts, each part the first alternative whose
     tags are all reported that day (sum of the tags):
       Microsoft  LongTermDebt | LongTermDebtCurrent+LongTermDebtNoncurrent;  CommercialPaper | ShortTermBorrowings*
       Alphabet   LongTermDebtNoncurrent | LongTermDebtAndCapitalLeaseObligations;  LongTermDebtCurrent*;
                  CommercialPaper*
       Amazon     LongTermDebt | LongTermDebtCurrent+LongTermDebtNoncurrent;  ShortTermBorrowings*
       Meta       LongTermDebtNoncurrent+LongTermDebtCurrent | LongTermDebt | LongTermDebtNoncurrent*
       Oracle     LongTermNotesAndLoans | LongTermNotesPayable;  NotesPayableCurrent | DebtCurrent
     A part not reported at a quarter end takes its last reported value for up to four quarters (a starred
     part only when that value is above zero); a starred part with nothing to carry is zero; any other part
     with nothing to carry leaves the company's borrowings unknown that quarter.
     Lease liabilities: operating (OperatingLeaseLiability | current+noncurrent) plus finance (FinanceLeaseLiability
     | current+noncurrent), each line carried from its last report for up to four quarters when untagged; a
     company with no finance-lease line counts its operating leases alone.
   From these:
     financing     the quarters in which all five report cash from operations (the unbroken run ending with
                   the latest): capital spending, cash from operations, the gap (cash less spending), spending as
                   a percent of cash, borrowings (in quarters all five have them); each company's latest quarter,
                   four-quarter totals and the same a year earlier
     cash_left     four-quarter totals, 100 x (cash from operations - dividends - capital spending) / capital
                   spending, over the unbroken run of quarters in which all five report cash and dividends; beside
                   it all U.S. nonfinancial corporations from Z.1 table S.11.1: 100 x (internal funds - capital
                   expenditures) / capital expenditures over four quarters, internal funds being gross saving less
                   net capital transfers paid (FA106000105) less foreign earnings retained abroad (FA106006065)
                   plus net capital transfers paid (FA105440005), capital expenditures FA105050005
     capex_share   100 x four quarters of the five's capital spending / four quarters of U.S. private
                   nonresidential fixed investment (BEA NIPA Table 5.3.5, A008RC, $ millions at an annual rate, so
                   divided by 4 and by 1,000), over the unbroken run of quarters all five have filed
     leases        operating plus finance lease liabilities over the unbroken run of quarters in which all five
                   report operating leases
   and one dated reading of leases signed but not yet started, read from each company's newest 10-Q or 10-K
   (its XBRL instance, <document>_htm.xml): a dollar fact at the balance-sheet date that is an element whose
   name says NotYetCommenced, or UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount with a single
   member that says NotYetCommenced, or that element on a lease-term axis with an operating- or finance-lease
   member (equal amounts under two members count once). Meta tags none.

Rounding is the page's: $ billions to one decimal (financing flows to two), indexes to one, shares of the
market and of investment to two, percents of spending to one.
"""
from __future__ import annotations

import bisect
import csv
import datetime as dt
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from common import econdata  # noqa: E402

PUBLISHED = "lab/ai-monitor/markets.json"
BASE19, BASE22 = "2019-12-31", "2022-11-30"
PRICES_FROM = "2019-12-01"      # a month ahead of December 31, 2019: no earlier close is used
FIN_START = "2018-01-01"
BROWSER = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/126 Safari/537.36")
SEC_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
Z1_ZIP = "https://www.federalreserve.gov/releases/z1/current/z1_csv_files.zip"
NOTES: list[str] = []           # what the run had to do differently (a fallback source), printed at the end


# ------------------------------------------------------------------------------ downloads
def fetch(url: str, headers: dict | None = None, timeout: int = 60) -> bytes:
    """econdata.get's cache, with headers of our own (Nasdaq answers only a browser)."""
    if not headers:
        return econdata.get(url, binary=True, timeout=timeout)
    path = econdata._cache_path(url, None)
    if path.exists() and time.time() - path.stat().st_mtime < econdata.CACHE_HOURS * 3600:
        return path.read_bytes()
    r = None
    if "api.nasdaq.com" in url:
        # Since 2026-12-17 Nasdaq's service stalls a plain `requests` call until it times out while
        # answering a Chrome-like handshake (curl_cffi) in under a second, as the page's builder found;
        # without curl_cffi installed the plain call is still tried.
        try:
            from curl_cffi import requests as cffi_requests
            r = cffi_requests.get(url, timeout=timeout, impersonate="chrome", headers={
                "Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com",
                "Referer": "https://www.nasdaq.com/"})
        except ImportError:
            pass
    if r is None:
        r = requests.get(url, headers=headers, timeout=timeout)
    if r.status_code != 200 or not r.content:
        raise RuntimeError(f"HTTP {r.status_code} from {url}")
    econdata.CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return r.content


_SEC: dict = {}


def sec_facts(cik: int) -> dict:
    """A company's XBRL facts from SEC EDGAR (the SEC asks for a contact User-Agent, which econdata sends)."""
    if cik not in _SEC:
        _SEC[cik] = json.loads(econdata.get(SEC_FACTS.format(cik), timeout=120))
        time.sleep(0.2)
    return _SEC[cik]


def z1_table(name: str) -> pd.DataFrame:
    """One CSV table of the Federal Reserve's current Z.1 release, indexed by 'YYYY:Qn', values in $ millions."""
    z = zipfile.ZipFile(io.BytesIO(econdata.get(Z1_ZIP, binary=True, timeout=240)))
    df = pd.read_csv(z.open(f"csv/{name}.csv"), dtype=str).set_index("date")
    return df.apply(pd.to_numeric, errors="coerce")


def q_start(label: str) -> str:
    """'2026:Q2' -> '2026-04-01'."""
    y, q = label.split(":Q")
    return f"{y}-{3 * int(q) - 2:02d}-01"


def q_end(label: str) -> str:
    """'2026:Q2' -> '2026-06-30'."""
    y, q = int(label[:4]), int(label[-1])
    return (dt.date(y + (q == 4), (3 * q) % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()


# ------------------------------------------------------------------------------ 1. the seven
SEVEN = {   # ticker: (name, CIK, where the share count is)
    "NVDA": ("Nvidia", 1045810, "dei", "EntityCommonStockSharesOutstanding"),
    "MSFT": ("Microsoft", 789019, "dei", "EntityCommonStockSharesOutstanding"),
    "GOOGL": ("Alphabet", 1652044, "us-gaap", "CommonStockSharesOutstanding"),
    "AMZN": ("Amazon", 1018724, "dei", "EntityCommonStockSharesOutstanding"),
    "META": ("Meta", 1326801, "wavg", "WeightedAverageNumberOfSharesOutstandingBasic"),
    "AVGO": ("Broadcom", 1730168, "dei", "EntityCommonStockSharesOutstanding"),
    "ORCL": ("Oracle", 1341439, "dei", "EntityCommonStockSharesOutstanding"),
}
SPLITS = {"NVDA": [("2021-07-20", 4.0), ("2024-06-10", 10.0)], "AVGO": [("2024-07-15", 10.0)],
          "AMZN": [("2022-06-06", 20.0)], "GOOGL": [("2022-07-18", 20.0)]}


def nasdaq(sym: str, cls: str) -> dict:
    url = (f"https://api.nasdaq.com/api/quote/{sym}/historical?assetclass={cls}&fromdate={PRICES_FROM}"
           f"&todate={dt.date.today().isoformat()}&limit=9999")
    j = json.loads(fetch(url, {"User-Agent": BROWSER, "Accept": "application/json"}))
    out = {}
    for r in ((j.get("data") or {}).get("tradesTable") or {}).get("rows") or []:
        m, d, y = r["date"].split("/")
        try:
            out[f"{y}-{m}-{d}"] = float(r["close"].replace("$", "").replace(",", ""))
        except ValueError:
            pass
    if not out:     # an error body ("Error while calling vendor") is not kept: the next run asks again
        econdata._cache_path(url, None).unlink(missing_ok=True)
    return out


def yahoo(sym: str) -> dict:
    p1 = int(dt.datetime.fromisoformat(PRICES_FROM).replace(tzinfo=dt.timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}"
           f"&period2={int(time.time()) // 86400 * 86400 + 86400}&interval=1d")
    r = json.loads(econdata.get(url))["chart"]["result"][0]
    out = {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): float(c)
           for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None}
    end = ((r.get("meta") or {}).get("currentTradingPeriod") or {}).get("regular", {}).get("end")
    if end and time.time() < end:          # the market is open: today's row is not a close yet
        out.pop(dt.datetime.fromtimestamp(end, dt.timezone.utc).date().isoformat(), None)
    return out


_NASDAQ_DOWN: list = []


def closes(sym: str, cls: str = "stocks") -> dict:
    """{day: close}. Nasdaq first; after one failure Yahoo for the rest of the run."""
    def full(x):
        return x and min(x) <= BASE19 and len(x) >= 1650
    if not _NASDAQ_DOWN:
        try:
            got = nasdaq(sym, cls)
            if full(got):
                return got
            raise RuntimeError(f"{len(got)} days")
        except Exception as e:                       # noqa: BLE001
            _NASDAQ_DOWN.append(f"Nasdaq's quote service failed for {sym} ({e})")
            NOTES.append(_NASDAQ_DOWN[0] + "; Yahoo Finance's closes were used for the rest")
    got = yahoo(sym)
    if not full(got):
        raise RuntimeError(f"no full price history for {sym}")
    return got


def share_counts(tk: str) -> list:
    """[(day, shares on today's split basis)], ascending."""
    _, cik, kind, tag = SEVEN[tk]
    ns = "dei" if kind == "dei" else "us-gaap"
    rows = sec_facts(cik)["facts"][ns].get(tag, {}).get("units", {}).get("shares", [])
    pts = {}
    for r in sorted(rows, key=lambda r: (r.get("filed", ""), r.get("accn", ""))):
        if kind == "wavg":
            if not r.get("start"):
                continue
            a, b = dt.date.fromisoformat(r["start"]), dt.date.fromisoformat(r["end"])
            if not 80 <= (b - a).days <= 100:
                continue
            day = (a + (b - a) / 2).isoformat()
        else:
            if r.get("start"):
                continue
            day = r["end"]
        if day >= "2018-06-01" and r["val"]:
            basis = (r.get("filed") or day) if kind == "us-gaap" else day
            pts[day] = (float(r["val"]), basis)
    out = []
    for day in sorted(pts):
        v, basis = pts[day]
        for when, ratio in SPLITS.get(tk, []):
            if basis < when:
                v *= ratio
        out.append((day, v))
    for (d0, v0), (d1, v1) in zip(out, out[1:]):
        if not 0.7 < v1 / v0 < 1.4:
            raise RuntimeError(f"{tk}: share count jumps between {d0} and {d1}; a split not listed in SPLITS?")
    return out


def fill(pts: list, day: str) -> float:
    if day <= pts[0][0]:
        return pts[0][1]
    if day >= pts[-1][0]:
        return pts[-1][1]
    i = bisect.bisect_right([p[0] for p in pts], day)
    (d0, v0), (d1, v1) = pts[i - 1], pts[i]
    a, b, x = (dt.date.fromisoformat(s) for s in (d0, d1, day))
    return v0 + (v1 - v0) * (x - a).days / max((b - a).days, 1)


def market_total(vti: dict, days: list) -> dict:
    f = z1_table("F51_1_s")
    q = f[["LM883164115.Q", "LM554090005.Q", "LM564090005.Q"]].dropna()
    z1 = [(q_end(lab), (r.iloc[0] - r.iloc[1] - r.iloc[2]) / 1e3) for lab, r in q.iterrows()]
    z1 = [(d, v) for d, v in z1 if d >= "2018-12-31"]
    vdays = sorted(vti)
    pos = {d: i for i, d in enumerate(vdays)}
    anchors = [(vdays[bisect.bisect_right(vdays, d) - 1], v) for d, v in z1 if d >= vdays[0]]
    adays = [a for a, _ in anchors]
    out = {}
    for day in days:
        i = bisect.bisect_right(adays, day)
        d0, m0 = anchors[i - 1]
        v = m0 * vti[day] / vti[d0]
        if i < len(anchors):
            d1, m1 = anchors[i]
            k = (m1 / m0) / (vti[d1] / vti[d0])
            v *= k ** ((pos[day] - pos[d0]) / max(pos[d1] - pos[d0], 1))
        out[day] = v
    return out, z1[-1][0]


def build_seven(out: Path) -> None:
    px = {tk: closes(tk) for tk in SEVEN}
    vti = closes("VTI", "etf")
    shares = {tk: share_counts(tk) for tk in SEVEN}
    days = sorted(d for d in vti if d >= BASE19 and all(d in px[tk] for tk in SEVEN))
    if days[0] != BASE19 or BASE22 not in days:
        raise RuntimeError("the daily series does not start on December 31, 2019 or lacks November 30, 2022")
    mkt, z1_last = market_total(vti, days)
    mv = {tk: {d: fill(shares[tk], d) * px[tk][d] / 1e9 for d in days} for tk in SEVEN}
    s7 = {d: sum(mv[tk][d] for tk in SEVEN) for d in days}
    rest = {d: mkt[d] - s7[d] for d in days}

    pd.DataFrame({"key": range(len(days)), "date": days,
                  "seven": [round(s7[d], 1) for d in days], "rest": [round(rest[d], 1) for d in days],
                  "market": [round(mkt[d], 1) for d in days],
                  "share": [round(100 * s7[d] / mkt[d], 2) for d in days]}).to_csv(out / "markets_seven_daily.csv", index=False)

    try:
        site_day = econdata.published(PUBLISHED)["seven"]["as_of"]
    except Exception:                                # noqa: BLE001
        site_day = None
    last = site_day if site_day in s7 else days[-1]

    idx, tot, cos = [], [], []
    for key, b in (("2019", BASE19), ("2022", BASE22)):
        for i, d in enumerate(days):
            idx.append({"key": f"{key}|seven|{i}", "date": d, "value": round(100 * s7[d] / s7[b], 1)})
            idx.append({"key": f"{key}|rest|{i}", "date": d, "value": round(100 * rest[d] / rest[b], 1)})
        kept = s7[b] * rest[last] / rest[b]
        for name, v in [("seven_base", round(s7[b], 1)), ("seven", round(s7[last], 1)),
                        ("market_base", round(mkt[b], 1)), ("market", round(mkt[last], 1)),
                        ("rest_base", round(rest[b], 1)), ("rest", round(rest[last], 1)),
                        ("share_base", round(100 * s7[b] / mkt[b], 2)), ("share", round(100 * s7[last] / mkt[last], 2)),
                        ("index_seven", round(100 * s7[last] / s7[b], 1)), ("index_rest", round(100 * rest[last] / rest[b], 1)),
                        ("kept_pace", round(kept, 1)), ("extra_gain", round(s7[last] - kept, 1))]:
            tot.append({"key": f"{key}|{name}", "as_of": last, "value": v})
        for i, tk in enumerate(SEVEN):
            for name, v in [("mv_base", round(mv[tk][b], 1)), ("mv", round(mv[tk][last], 1)),
                            ("index", round(100 * mv[tk][last] / mv[tk][b], 1))]:
                cos.append({"key": f"{key}|{i}|{name}", "ticker": tk, "as_of": last, "value": v})
    pd.DataFrame(idx).to_csv(out / "markets_seven_index.csv", index=False)
    pd.DataFrame(tot).to_csv(out / "markets_seven_totals.csv", index=False)
    pd.DataFrame(cos).to_csv(out / "markets_seven_companies.csv", index=False)
    print(f"  seven: {len(days)} days to {days[-1]}; totals as of {last}; Z.1 through {z1_last}")


# ------------------------------------------------------------------------------ 2. stocks relative to GDP
def bea_q(table: str, code: str) -> dict:
    df = econdata.bea_nipa(table, "Q", _pace=12)
    s = df[df["code"] == code].sort_values("line").drop_duplicates("date").set_index("date")["value"]
    return {d.strftime("%Y-%m-%d"): float(v) for d, v in s.items()}


def build_stock_value(out: Path) -> None:
    f = z1_table("F51_1_s")
    cols = ["LM103164105.Q", "LM793164105.Q", "LM554090005.Q", "LM564090005.Q"]
    f = f[cols].dropna()
    val = {q_start(lab): r.iloc[0] + r.iloc[1] - r.iloc[2] - r.iloc[3] for lab, r in f.iterrows()}
    gdp = bea_q("T10105", "A191RC")
    pts = {q: 100 * val[q] / gdp[q] for q in sorted(val) if q in gdp and q >= "1990-01-01"}
    pd.DataFrame({"date": list(pts), "value": [round(v, 2) for v in pts.values()]}).to_csv(
        out / "markets_stock_value.csv", index=False)
    hi = max(pts, key=pts.get)
    rows = [{"key": "2019|level", "value": round(pts["2019-10-01"], 4)},
            {"key": "2022|level", "value": round(pts["2022-10-01"], 4)},
            {"key": "value", "value": round(pts[hi], 2), "date": hi}]
    pd.DataFrame(rows).to_csv(out / "markets_stock_value_points.csv", index=False)
    print(f"  stock value: {len(pts)} quarters to {list(pts)[-1]}")


# ------------------------------------------------------------------------------ 3. the five's finances
FIVE = {
    "MSFT": ("Microsoft", 789019, ["PaymentsToAcquirePropertyPlantAndEquipment"],
             [([["LongTermDebt"], ["LongTermDebtCurrent", "LongTermDebtNoncurrent"]], False),
              ([["CommercialPaper"], ["ShortTermBorrowings"]], True)]),
    "GOOGL": ("Alphabet", 1652044, ["PaymentsToAcquirePropertyPlantAndEquipment"],
              [([["LongTermDebtNoncurrent"], ["LongTermDebtAndCapitalLeaseObligations"]], False),
               ([["LongTermDebtCurrent"]], True), ([["CommercialPaper"]], True)]),
    "AMZN": ("Amazon", 1018724, ["PaymentsToAcquireProductiveAssets",
                                 ("PaymentsForProceedsFromProductiveAssets", "2017-01-01", "2017-12-31"),
                                 "PaymentsToAcquirePropertyPlantAndEquipment"],
             [([["LongTermDebt"], ["LongTermDebtCurrent", "LongTermDebtNoncurrent"]], False),
              ([["ShortTermBorrowings"]], True)]),
    "META": ("Meta", 1326801, ["PaymentsToAcquirePropertyPlantAndEquipment"],
             [([["LongTermDebtNoncurrent", "LongTermDebtCurrent"], ["LongTermDebt"], ["LongTermDebtNoncurrent"]], True)]),
    "ORCL": ("Oracle", 1341439, ["PaymentsToAcquirePropertyPlantAndEquipment"],
             [([["LongTermNotesAndLoans"], ["LongTermNotesPayable"]], False),
              ([["NotesPayableCurrent"], ["DebtCurrent"]], False)]),
}
OCF = ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
DIVIDENDS = ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock", "PaymentsOfOrdinaryDividends"]
OPLEASE = [["OperatingLeaseLiability"], ["OperatingLeaseLiabilityCurrent", "OperatingLeaseLiabilityNoncurrent"]]
FINLEASE = [["FinanceLeaseLiability"], ["FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent"]]


def usd(facts: dict, tag: str) -> list:
    return facts["facts"]["us-gaap"].get(tag, {}).get("units", {}).get("USD", [])


def newest(rows: list, key) -> dict:
    """The latest-filed row for each key."""
    best = {}
    for r in rows:
        k = key(r)
        if k not in best or (r.get("filed", ""), r.get("accn", "")) > (best[k].get("filed", ""), best[k].get("accn", "")):
            best[k] = r
    return best


def days_between(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def spans(facts: dict, tag: str) -> dict:
    rows = [r for r in usd(facts, tag) if r.get("start") and r.get("end")]
    return {k: float(r["val"]) for k, r in newest(rows, lambda r: (r["start"], r["end"])).items()}


def quarters(sp: dict) -> dict:
    """{quarter end: one quarter's flow} from year-to-date spans."""
    out = {}
    for e in sorted({e for _, e in sp}):
        three = [v for (s, ee), v in sp.items() if ee == e and 80 <= days_between(s, e) <= 100]
        if three:
            out[e] = three[0]
            continue
        longer = sorted(((s, v) for (s, ee), v in sp.items() if ee == e and 170 <= days_between(s, e) <= 380),
                        key=lambda sv: days_between(sv[0], e))
        for s, v in longer:
            before = [v2 for (s2, e2), v2 in sp.items() if s2 == s and 80 <= days_between(e2, e) <= 100]
            if before:
                out[e] = v - before[0]
                break
    return out


def flow(facts: dict, tags: list) -> dict:
    out = {}
    for t in tags:
        tag, lo, hi = (t, None, None) if isinstance(t, str) else t
        for e, v in quarters(spans(facts, tag)).items():
            if (lo and e < lo) or (hi and e > hi) or e in out:
                continue
            out[e] = v
    return out


def stock(facts: dict, alts: list) -> dict:
    """{day: balance} from the first alternative whose tags are all reported that day."""
    vals = {}
    for alt in alts:
        for tag in alt:
            rows = [r for r in usd(facts, tag) if not r.get("start") and r.get("end")]
            vals.setdefault(tag, {k: float(r["val"]) for k, r in newest(rows, lambda r: r["end"]).items()})
    out = {}
    for d in sorted({d for v in vals.values() for d in v}):
        for alt in alts:
            if all(d in vals[t] for t in alt):
                out[d] = sum(vals[t][d] for t in alt)
                break
    return out


def cal_q(day: str) -> str:
    d = dt.date.fromisoformat(day)
    return f"{d.year}-{3 * ((d.month - 1) // 3) + 1:02d}-01"


def prev_q(q: str, n: int = 1) -> str:
    d = dt.date.fromisoformat(q)
    m = d.year * 12 + d.month - 1 - 3 * n
    return f"{m // 12}-{m % 12 + 1:02d}-01"


def unbroken(qs) -> list:
    qs = sorted(qs)
    run = qs[-1:]
    for q in reversed(qs[:-1]):
        if q != prev_q(run[0]):
            break
        run.insert(0, q)
    return run


def company(tk: str) -> dict:
    """{calendar quarter: {period_end, capex, ocf, div, debt, debt_carried, oplease, finlease}} in $ billions."""
    _, cik, capex_tags, debt_parts = FIVE[tk]
    facts = sec_facts(cik)
    capex, ocf = flow(facts, capex_tags), flow(facts, OCF)
    pooled = {}
    for tag in DIVIDENDS:
        for k, v in spans(facts, tag).items():
            pooled.setdefault(k, v)
    div = quarters(pooled)
    paid = [e for e, v in div.items() if v and e >= FIN_START]
    first_div = min(paid) if paid else None
    parts = [(stock(facts, alts), zero_ok) for alts, zero_ok in debt_parts]
    leases = {"oplease": stock(facts, OPLEASE), "finlease": stock(facts, FINLEASE)}
    held_debt, held_lease, rows = {}, {}, {}
    for e in sorted(e for e in capex if e >= FIN_START):
        total, known, carried = 0.0, True, False
        for i, (vals, zero_ok) in enumerate(parts):
            last, n = held_debt.get(i, (None, 0))
            if e in vals:
                v, n = vals[e], 0
            elif last is not None and n < 4 and (last > 0 or not zero_ok):
                v, n, carried = last, n + 1, True
            elif zero_ok:
                v, n = 0.0, 0
            else:
                v, known = None, False
            held_debt[i] = (v, n)
            total += v or 0.0
        row = {"period_end": e, "capex": capex[e] / 1e9, "ocf": ocf[e] / 1e9 if e in ocf else None,
               "div": div[e] / 1e9 if e in div else (0.0 if first_div is None or e < first_div else None),
               "debt": total / 1e9 if known else None, "debt_carried": carried, "lease_carried": False}
        for name, vals in leases.items():
            last, n = held_lease.get(name, (None, 0))
            if e in vals:
                row[name] = vals[e] / 1e9
                held_lease[name] = (row[name], 0)
            elif last is not None and n < 4:
                row[name], row["lease_carried"] = last, True
                held_lease[name] = (last, n + 1)
            else:
                row[name] = None
        rows[cal_q(e)] = row
    return rows


def nonfinancial() -> dict:
    """{quarter: (internal funds, capital expenditures)}, $ millions at an annual rate, Z.1 table S.11.1."""
    t = z1_table("S11_1_t")[["FA106000105.Q", "FA106006065.Q", "FA105440005.Q", "FA105050005.Q"]].dropna()
    return {q_start(lab): (r.iloc[0] - r.iloc[1] + r.iloc[2], r.iloc[3]) for lab, r in t.iterrows()}


def build_five(out: Path) -> None:
    rows = {tk: company(tk) for tk in FIVE}

    def tot(q, k):
        return sum(rows[tk][q][k] for tk in FIVE)

    # financing
    qs = unbroken(set.intersection(*[{q for q, r in c.items() if r["ocf"] is not None} for c in rows.values()]))
    fin = []
    for q in qs:
        cap, ocf = tot(q, "capex"), tot(q, "ocf")
        r = {"date": q, "capex": round(cap, 2), "ocf": round(ocf, 2), "gap": round(ocf - cap, 2),
             "capex_share": round(100 * cap / ocf, 1)}
        debts = [rows[tk][q]["debt"] for tk in FIVE]
        if all(d is not None for d in debts):
            r["debt"] = round(sum(debts), 1)
            r.update({tk.lower(): round(rows[tk][q]["debt"], 1) for tk in FIVE})
        fin.append(r)
    pd.DataFrame(fin).to_csv(out / "markets_financing.csv", index=False)
    last4, prev4, L, Y = qs[-4:], qs[-8:-4], qs[-1], qs[-5]
    byco, totals = [], {}
    for i, tk in enumerate(FIVE):
        r = rows[tk]
        vals = {"capex_q": round(r[L]["capex"], 2), "ocf_q": round(r[L]["ocf"], 2),
                "capex_4q": round(sum(r[q]["capex"] for q in last4), 2),
                "ocf_4q": round(sum(r[q]["ocf"] for q in last4), 2),
                "capex_4q_year_ago": round(sum(r[q]["capex"] for q in prev4), 2),
                "debt": None if r[L]["debt"] is None else round(r[L]["debt"], 1),
                "debt_year_ago": None if r[Y]["debt"] is None else round(r[Y]["debt"], 1)}
        for k in ("capex_4q", "ocf_4q", "capex_4q_year_ago"):
            totals[k] = totals.get(k, 0.0) + vals[k]
        byco += [{"key": f"{i}|{k}", "ticker": tk, "period_end": r[L]["period_end"], "value": v}
                 for k, v in vals.items() if v is not None]
    pd.DataFrame(byco).to_csv(out / "markets_financing_companies.csv", index=False)
    with_debt = [r for r in fin if "debt" in r]
    trows = [{"key": k, "value": round(v, 1)} for k, v in totals.items()]
    if with_debt and with_debt[-1]["date"] == L:
        trows.append({"key": "debt", "value": with_debt[-1]["debt"]})
        if len(with_debt) > 4:
            trows.append({"key": "debt_year_ago", "value": with_debt[-5]["debt"]})
    pd.DataFrame(trows).to_csv(out / "markets_financing_totals.csv", index=False)

    # cash left after capital spending, as a percent of it
    qc = unbroken(set.intersection(*[{q for q, r in c.items() if r["ocf"] is not None and r["div"] is not None}
                                     for c in rows.values()]))
    five = {}
    for i in range(3, len(qc)):
        w = qc[i - 3:i + 1]
        cap = sum(tot(q, "capex") for q in w)
        five[qc[i]] = 100 * (sum(tot(q, "ocf") - tot(q, "div") for q in w) - cap) / cap
    z = nonfinancial()
    corp = {}
    for q in z:
        w = [prev_q(q, k) for k in range(4)]
        if all(x in z for x in w):
            cap = sum(z[x][1] for x in w)
            corp[q] = 100 * (sum(z[x][0] for x in w) - cap) / cap
    pd.DataFrame({"date": list(five), "five": [round(v, 1) for v in five.values()],
                  "corp": [round(corp[q], 1) if q in corp else None for q in five]}).to_csv(
        out / "markets_cash_left.csv", index=False)
    w = qc[-4:]
    pd.DataFrame([{"key": "ocf", "value": round(sum(tot(q, "ocf") for q in w), 1)},
                  {"key": "dividends", "value": round(sum(tot(q, "div") for q in w), 1)},
                  {"key": "capex", "value": round(sum(tot(q, "capex") for q in w), 1)}]).to_csv(
        out / "markets_cash_left_totals.csv", index=False)

    # capital spending against U.S. business fixed investment
    qa = unbroken(set.intersection(*[set(c) for c in rows.values()]))
    inv = bea_q("T50305", "A008RC")
    share = []
    for i in range(3, len(qa)):
        w = qa[i - 3:i + 1]
        if all(q in inv for q in w):
            cap = sum(tot(q, "capex") for q in w)
            den = sum(inv[q] for q in w) / 4 / 1e3
            share.append({"date": qa[i], "share": round(100 * cap / den, 2), "capex_4q": round(cap, 1),
                          "investment_4q": round(den, 1)})
    pd.DataFrame(share).to_csv(out / "markets_capex_share.csv", index=False)

    # leases on the balance sheet
    ql = unbroken(set.intersection(*[{q for q, r in c.items() if r["oplease"] is not None} for c in rows.values()]))

    def lease(tk, q):
        r = rows[tk][q]
        return r["oplease"] + (r["finlease"] or 0.0)
    pd.DataFrame({"date": ql, "leases": [round(sum(lease(tk, q) for tk in FIVE), 1) for q in ql]}).to_csv(
        out / "markets_leases.csv", index=False)
    lrows = []
    for i, tk in enumerate(FIVE):
        lrows += [{"key": f"{i}|leases", "ticker": tk, "value": round(lease(tk, ql[-1]), 1)},
                  {"key": f"{i}|leases_year_ago", "ticker": tk, "value": round(lease(tk, ql[-5]), 1)}]
    pd.DataFrame(lrows).to_csv(out / "markets_leases_companies.csv", index=False)
    print(f"  five: financing {qs[0]}..{qs[-1]}; cash left to {list(five)[-1]}; capex share to "
          f"{share[-1]['date']}; leases {ql[0]}..{ql[-1]}")


# ------------------------------------------------------------------------------ leases not yet started
UPO = "UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount"


def not_yet_started(tk: str) -> dict | None:
    """Leases signed but not started, from the company's newest 10-Q or 10-K, or None if it tags no amount."""
    cik = FIVE[tk][1]
    sub = json.loads(econdata.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))["filings"]["recent"]
    i = next(i for i, f in enumerate(sub["form"]) if f in ("10-Q", "10-K"))
    period, acc, doc = sub["reportDate"][i], sub["accessionNumber"][i].replace("-", ""), sub["primaryDocument"][i]
    text = econdata.get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc.rsplit('.', 1)[0]}_htm.xml",
                        timeout=180)
    contexts = {}
    for m in re.finditer(r'<(?:xbrli:)?context id="([^"]+)"[^>]*>(.*?)</(?:xbrli:)?context>', text, flags=re.S):
        inst = re.findall(r"<(?:xbrli:)?instant>([^<]+)<", m.group(2))
        dims = re.findall(r'dimension="([^"]+)"[^>]*>\s*([^<\s]+)\s*<', m.group(2))
        contexts[m.group(1)] = (inst[0].strip() if inst else None, dims)
    found = {}
    for m in re.finditer(r"<([A-Za-z0-9\-]+):([A-Za-z0-9]+)\b([^>]*)>(-?\d+(?:\.\d+)?)</", text):
        _, name, attrs, val = m.groups()
        c, u = re.search(r'contextRef="([^"]+)"', attrs), re.search(r'unitRef="([^"]+)"', attrs)
        if not c or not u or "usd" not in u.group(1).lower():
            continue
        inst, dims = contexts.get(c.group(1), (None, []))
        if inst != period:
            continue
        if "NotYetCommenced" in name and "TermOfContract" not in name and not dims:
            found["element " + name] = float(val)
        elif name == UPO and len(dims) == 1 and "NotYetCommenced" in dims[0][1]:
            found["member " + dims[0][1]] = float(val)
        elif (name == UPO and len(dims) == 1 and dims[0][0].endswith("LeaseContractualTermAxis")
              and re.search(r"(Operating|Finance)Lease", dims[0][1])):
            found["lease-term " + dims[0][1]] = float(val)
    if not found:
        return None
    return {"value": round(sum(set(found.values())) / 1e9, 1), "date": period}


def build_not_started(out: Path) -> None:
    rows, got = [], []
    for tk in FIVE:
        r = not_yet_started(tk)
        if r and 0 < r["value"] < 2000:
            got.append((tk, r))
    parts = []
    for i, (tk, r) in enumerate(got):
        parts.append({"key": f"{i}|value", "ticker": tk, "date": r["date"], "value": r["value"]})
    rows = parts + [{"key": "value", "ticker": "total", "date": max(r["date"] for _, r in got),
                     "value": round(sum(r["value"] for _, r in got), 1)}]
    pd.DataFrame(rows).to_csv(out / "markets_leases_not_started.csv", index=False)
    print(f"  leases not yet started: {', '.join(tk for tk, _ in got)}")


# ------------------------------------------------------------------------------ entry point
def build(out: Path) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    build_seven(out)
    build_stock_value(out)
    build_five(out)
    build_not_started(out)
    for n in NOTES:
        print("  note:", n)


if __name__ == "__main__":
    build(HERE / "output")
