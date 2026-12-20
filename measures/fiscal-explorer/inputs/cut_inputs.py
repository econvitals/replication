"""Cut the CSVs in this folder out of the original CBO, OMB and Census files.

You do not need to run this: the CSVs it writes are already here. It is kept so anyone can see
exactly which cells each number came from, and redo the cut if CBO publishes a new vintage.

    python cut_inputs.py <folder holding the original files>

The folder must hold, under these names (download them by hand; CBO refuses scripted downloads):
    51118-2026-02-Budget-Projections.xlsx      CBO, cbo.gov/publication/61882 (February 2026)
    55022-2026-02-Historical-Economic-Data-Annual-FY.csv
                                               CBO, cbo.gov/data/budget-economic-data (February 2026)
    51134-2026-02-Historical-Budget-Data.xlsx  CBO, cbo.gov/publication/61882 (February 2026)
    51119-2026-02-25-LTBO-Budget.xlsx          CBO, cbo.gov/publication/62044 (February 2026)
    57054-2026-02-LTBO-econ.xlsx               CBO, cbo.gov/publication/62044 (February 2026)
    hist01z1.xlsx, hist01z2.xlsx, hist03z1.xlsx, hist07z1.xlsx
                                               OMB Historical Tables, FY2027 Budget
The Census figures (Series F 1) are typed from the printed table; see the README.

The explorer_*.csv files are not cut from a government file: they are tables the U.S. Fiscal
Explorer carries inside its public page (the responses of the budget to faster productivity
growth, higher unemployment and a lower labor share, and four current-policy alternatives), read
straight from that page. `python cut_inputs.py --explorer-tables [--page FILE]` rewrites just those (FILE: a built page on disk).

cbo_budget_options_2026-12.csv is written by the same command. Its numbers are CBO's, from the
workbook of *Options for Reducing the Deficit: 2027 to 2036* (cbo.gov/publication/62259, file
62259-budget-options-data.xlsx: one table per option, a row or block per version); the Explorer
carries them unchanged, and they are read from its page so that this folder holds exactly the
table the Budget options tab runs on. One convention is the Explorer's and not CBO's: for 24 tax
options (41 versions) CBO prints a single row, "Decrease (-) in the deficit", and no revenue row;
the Explorer books the whole of it, sign reversed, as revenue (column cbo_scores says which).

cbo_earlier_forecasts.csv (section 7) is CBO's earlier extended baselines, percent of GDP as CBO
published them, cut by `python cut_inputs.py --earlier-forecasts TABLE` from a transcription of
CBO's files that names the file and cells of every value (see earlier_forecasts below).
explorer_compare_record_2026-02.json is what the Explorer's own engine gives with one of them to
compare with: `python cut_inputs.py --compare-record ENGINE_DIR` (see compare_record below).
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

import openpyxl
import pandas as pd

PAGE = "https://econvitals.org/tools/fiscal-explorer/"   # or a built page on disk: --page FILE

HERE = Path(__file__).resolve().parent


def rows(path, sheet=None):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=sheet is not None)
    ws = wb[sheet] if sheet else wb.active
    return [list(r) for r in ws.iter_rows(values_only=True)]


def num(v):
    return float(v) if isinstance(v, (int, float)) else None


def main(src: Path):
    # 1. CBO's ten-year baseline, Table 1-1 (billions of dollars). Column B is 2025 (actual),
    #    C..M are 2026-2036. CBO prints deficits as negative numbers; they are kept as printed.
    t11 = rows(src / "51118-2026-02-Budget-Projections.xlsx", "Table 1-1")
    years = list(range(2025, 2037))
    want = {"revenues": (17, "Total"), "outlays": (24, "Total"), "net_interest": (23, "Net interest"),
            "deficit_neg": (27, "Total deficit"), "primary_deficit_neg": (30, "Primary deficit"),
            "debt_held_public": (31, "Debt held by the public"), "gdp": (33, "GDP"),
            "discretionary": (22, "Discretionary")}
    out = {}
    for name, (r, label) in want.items():
        row = t11[r - 1]
        assert str(row[0]).strip().startswith(label), (name, row[0])
        out[name] = [num(row[1 + i]) for i in range(len(years))]
    pd.DataFrame(out, index=pd.Index(years, name="fiscal_year")).to_csv(
        HERE / "cbo_budget_projections_2026-02.csv")

    # 2. CBO's historical budget data since 1962 (billions of dollars): sheet 1 for revenues,
    #    outlays, the total deficit and debt held by the public; sheet 3 for net interest.
    s1 = {int(r[0]): r for r in rows(src / "51134-2026-02-Historical-Budget-Data.xlsx",
                                     "1. Rev, Outlays, Surplus, Debt") if isinstance(r[0], (int, float))}
    s3 = {int(r[0]): r for r in rows(src / "51134-2026-02-Historical-Budget-Data.xlsx",
                                     "3. Outlays") if isinstance(r[0], (int, float))}
    hist = pd.DataFrame({"revenues": {y: num(r[1]) for y, r in s1.items()},
                         "outlays": {y: num(r[2]) for y, r in s1.items()},
                         "surplus": {y: num(r[6]) for y, r in s1.items()},
                         "debt_held_public": {y: num(r[7]) for y, r in s1.items()},
                         "net_interest": {y: num(r[4]) for y, r in s3.items()}})
    hist.index.name = "fiscal_year"
    hist.loc[1962:2024].to_csv(HERE / "cbo_historical_budget_data_2026-02.csv")

    # 3. CBO's extended baseline to 2056 (percent of GDP, and GDP in trillions of dollars),
    #    Long-Term Budget Outlook, sheet "1. Summary Ext Baseline".
    cols = {6: "revenues_pct", 13: "noninterest_outlays_pct", 14: "net_interest_pct",
            15: "outlays_pct", 16: "primary_deficit_neg_pct", 17: "deficit_neg_pct",
            18: "debt_pct", 21: "gdp_trillions", 12: "discretionary_pct"}
    lt = [r for r in rows(src / "51119-2026-02-25-LTBO-Budget.xlsx", "1. Summary Ext Baseline")
          if isinstance(r[0], int) and 2026 <= r[0] <= 2056]
    pd.DataFrame({name: {r[0]: num(r[j]) for r in lt} for j, name in cols.items()}).rename_axis(
        "fiscal_year").to_csv(HERE / "cbo_ltbo_extended_baseline_2026-02.csv")

    # 4. The two rates the long-run debt arithmetic needs, from the LTBO economic data:
    #    the average interest rate on debt held by the public (net interest in a fiscal year
    #    divided by debt at the end of the previous one) and nominal GDP growth, in percent.
    ec = rows(src / "57054-2026-02-LTBO-econ.xlsx", "1. Econ Vars_Annual Rates")
    hdr = next(r for r in ec if sum(isinstance(c, int) and 1990 < c < 2100 for c in r) > 20)
    g_row = next(r for r in ec if isinstance(r[0], str) and r[0].strip().lower().startswith("nominal gdp"))
    r_row = next(r for r in ec if isinstance(r[0], str)
                 and "all federal debt held by the public" in r[0].lower())
    #    Also the growth of the GDP price index (calendar years), which the productivity
    #    scenarios' good case grows discretionary spending by.
    p_row = next(r for r in ec if isinstance(r[0], str)
                 and r[0].strip().lower().startswith("growth of the gdp price index"))
    rates = {y: (num(r_row[j]), num(g_row[j]), num(p_row[j])) for j, y in enumerate(hdr)
             if isinstance(y, int) and 2025 <= y <= 2056}
    pd.DataFrame(rates, index=["interest_rate_pct", "nominal_gdp_growth_pct",
                               "gdp_price_growth_pct"]).T.rename_axis(
        "year").to_csv(HERE / "cbo_ltbo_interest_and_growth_2026-02.csv")

    # 4b. CBO's projected unemployment rate, fiscal years 2026-2036 (percent), from the data file
    #     of its economic projections (column `unemployment_rate`, unrounded): the path the bad
    #     case's rise to 15 percent starts from.
    econ = pd.read_csv(src / "55022-2026-02-Historical-Economic-Data-Annual-FY.csv", index_col="date")
    econ.loc[2026:2036, "unemployment_rate"].rename("unemployment_rate_pct").rename_axis(
        "fiscal_year").to_csv(HERE / "cbo_unemployment_rate_2026-02.csv")

    # 5. OMB Historical Tables, 1901-1990: receipts, outlays and the surplus (Table 1.1,
    #    millions), fiscal-year GDP (Table 1.2, billions, from 1930), net interest (Table 3.1,
    #    millions, from 1940) and debt held by the public as a percent of GDP (Table 7.1, from
    #    1940). A balance OMB prints as "-*" (less than half a million dollars) is left blank.
    def by_year(tbl):
        out = {}
        for r in tbl:
            s = str(r[0]).strip()
            if s.isdigit() and 1901 <= int(s) <= 1990:
                out[int(s)] = r
        return out
    t1 = by_year(rows(src / "hist01z1.xlsx"))
    t2 = by_year(rows(src / "hist01z2.xlsx"))
    t7 = by_year(rows(src / "hist07z1.xlsx"))
    t3 = rows(src / "hist03z1.xlsx")
    head = t3[1]
    ni_row = next(r for r in t3 if r[0] and str(r[0]).strip().lower() == "net interest")
    ni = {int(str(h)[:4]): num(v) for h, v in zip(head[1:], ni_row[1:])
          if h is not None and str(h)[:4].isdigit() and int(str(h)[:4]) <= 1990}
    omb = pd.DataFrame({"receipts": {y: num(r[1]) for y, r in t1.items()},
                        "outlays": {y: num(r[2]) for y, r in t1.items()},
                        "surplus": {y: num(r[3]) for y, r in t1.items()},
                        "gdp": {y: num(r[1]) for y, r in t2.items()},
                        "net_interest": ni,
                        "debt_pct_gdp": {y: num(r[8]) for y, r in t7.items()}}).sort_index()
    omb.index.name = "fiscal_year"
    omb.to_csv(HERE / "omb_historical_tables_fy2027.csv")
    print("wrote the CSVs in", HERE)


def explorer_tables():
    """6. Two tables the Explorer carries in its page (const FISCAL_DATA = {...}), in billions
    of dollars by fiscal year, 2026-2056.

    explorer_rules_of_thumb_2026-02.csv — how the budget responds to the economy:
      productivity_*   per 1 percentage point of faster total factor productivity growth, every
                       year: revenues, mandatory outlays, nominal GDP, and net interest from the
                       higher interest rates and from inflation that CBO's rule of thumb attaches.
                       CBO's interactive workbook (cbo.gov/publication/61914) for 2026-2036,
                       extended to 2056 by Econvitals.
      unemployment_mandatory          per 1 point of unemployment in one year (outlays by year since)
      labor_share_revenues, _mandatory  per 1 percent of GDP more in wages and salaries (and less in
                       profits) in one year; a falling labor share is a negative amount of it
                       Both from CBO's Budgetary Feedback Model
                       (github.com/US-CBO/budgetary-feedback-model), through Econvitals' mapping.
    explorer_policy_alternatives_2026-02.csv — four current-policy alternatives, each as its
      change in revenues and in outlays: extending the expiring tax cuts, undoing the low-income
      cuts and extending the enhanced health insurance credits, letting the new tariffs expire,
      and holding defense at a constant share of GDP.
    """
    if Path(PAGE).exists():
        html = Path(PAGE).read_text()
    else:
        req = urllib.request.Request(PAGE, headers={"User-Agent": "econvitals-replication"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
    page, _ = json.JSONDecoder().raw_decode(html[re.search(r"const FISCAL_DATA\s*=\s*", html).end():])
    years = page["econ"]["meta"]["years"]
    lev = page["econ"]["levers"]
    prod, unemp, share = (lev["productivity"]["shapes"]["annual_full"], lev["unemployment"]["shapes"]["one_time"],
                          lev["laborshare"]["shapes"]["one_time"])
    pd.DataFrame({"productivity_revenues": prod["d_revenues"],
                  "productivity_mandatory": prod["d_mandatory"],
                  "productivity_gdp": prod["d_nominal_gdp_fy"],
                  "productivity_interest_from_rates": prod["d_ni_from_rates"],
                  "productivity_interest_from_inflation": prod["d_ni_from_inflation"],
                  "unemployment_mandatory": unemp["d_mandatory"],
                  "labor_share_revenues": share["d_revenues"],
                  "labor_share_mandatory": share["d_mandatory"]},
                 index=pd.Index(years, name="fiscal_year")).to_csv(HERE / "explorer_rules_of_thumb_2026-02.csv")
    # explorer_compensation_2026-02.csv / _weights_: how Social Security, Medicare, Medicaid and the
    # other mandatory programs follow compensation (the page's econ.comp block, 2026-12-06): each
    # program's baseline dollars, the productivity and labor-share rows for it before the weights
    # apply, and the lag weights by program, fiscal year and lag.
    comp = page["econ"]["comp"]
    cols = {}
    for g in comp["groups"]:
        cols[f"baseline_{g['key']}"] = [page["series"][g["base"]][str(y)] for y in years]
        cols[f"productivity_{g['key']}"] = [sum(prod["bd_" + r][i] for r in g["rows"]) for i in range(len(years))]
    cols["labor_share_social_security"] = share["bd_social_security"]
    pd.DataFrame(cols, index=pd.Index(years, name="fiscal_year")).to_csv(HERE / "explorer_compensation_2026-02.csv")
    wrows = [{"program": k, "fiscal_year": int(y), **{f"lag_{a}": v for a, v in enumerate(w)}}
             for k, by_year in comp["weights"].items() for y, w in by_year.items()]
    pd.DataFrame(wrows).to_csv(HERE / "explorer_compensation_weights_2026-02.csv", index=False)
    alts = {}
    for name in page["ai"]["dials"]:
        for kind, col in (("revenue", "revenues"), ("outlay", "outlays")):
            total = {y: 0.0 for y in years}
            for by_year in page["scenarios"][name].get(kind, {}).values():
                for y, v in by_year.items():
                    if int(y) in total:
                        total[int(y)] += v
            alts[f"{name}_{col}"] = total
    pd.DataFrame(alts).rename_axis("fiscal_year").to_csv(HERE / "explorer_policy_alternatives_2026-02.csv")
    print("wrote the explorer_*.csv files from", PAGE, "(built", page["meta"].get("built"), ")")
    budget_options(page)


def budget_options(page):
    """7. CBO's budget options as the Explorer's Budget options tab carries them (the page's
    `options` block): one row per version of each option, in billions of dollars by fiscal year,
    signed as CBO prints them (a spending cut is a negative change in outlays, a tax increase a
    positive change in revenues).

      option, title, version     CBO's option number and title, and its label for the version
      cbo_scores                 "revenues and outlays": the columns below are CBO's own rows, signed
                                 as CBO prints them. "deficit only": CBO prints one row for the
                                 version, "Decrease (-) in the deficit", and the Explorer books all
                                 of it, sign reversed, as revenue. Zero outlays for such a version
                                 does not mean CBO found no effect on spending (the added Social
                                 Security benefits in option 49's second version, and refundable
                                 tax credits, are inside the one figure).
      revenues_<year>            change in revenues (for "deficit only": minus the change in the deficit)
      mandatory_<year>           change in mandatory outlays
      discretionary_<year>       change in discretionary outlays
      cbo_ten_year_*             the 2027-2036 totals CBO prints beside those rows (CBO rounds each
                                 year, so its years can add up to $0.1-1 billion more or less)
    """
    opt = page.get("options")
    if not opt:
        print("no budget options on", PAGE, "- cbo_budget_options_2026-12.csv left as it is")
        return
    years = range(opt["meta"]["from"], opt["meta"]["to"] + 1)
    discretionary = ("defense", "nondefense")
    out = []
    for entry in opt["list"]:
        for version in entry["alts"]:
            a = opt["alts"][version["key"]]
            row = {"key": version["key"], "option": entry["n"], "title": entry["title"],
                   "version": version["label"],
                   "cbo_scores": "deficit only" if version.get("net") else "revenues and outlays",
                   "cbo_ten_year_revenues": a["tot10"]["rev"], "cbo_ten_year_mandatory": a["tot10"]["mand"],
                   "cbo_ten_year_discretionary": a["tot10"]["disc"]}
            for name, cats in (("revenues", (a.get("revenue") or {}).values()),
                               ("mandatory", [v for k, v in (a.get("outlay") or {}).items() if k not in discretionary]),
                               ("discretionary", [v for k, v in (a.get("outlay") or {}).items() if k in discretionary])):
                for y in years:
                    row[f"{name}_{y}"] = round(sum(by_year.get(str(y)) or 0.0 for by_year in cats), 3)
            out.append(row)
    pd.DataFrame(out).set_index("key").to_csv(HERE / "cbo_budget_options_2026-12.csv")
    print("wrote cbo_budget_options_2026-12.csv:", len(out), "versions of", len(opt["list"]), "options")


# CBO's earlier long-term forecasts (section 7). The Explorer variable each of CBO's measures is
# drawn as; the first seven are the headline totals every forecast must carry.
FORECAST_MEASURES = {
    "debt_held_by_public": "debt_held_public", "deficit_total": "deficit",
    "deficit_primary": "primary_deficit", "revenues": "revenues_total",
    "outlays_total": "outlays_total", "outlays_noninterest": "primary_outlays",
    "net_interest": "net_interest",
    "outlays_social_security": "social_security", "outlays_medicare": "medicare_net"}
HEADLINE = list(FORECAST_MEASURES.values())[:7]
FIRST_FORECAST, BASELINE_FORECAST, LAST_YEAR = "2013-09", "2026-02", 2056


def earlier_forecasts(table: Path):
    """8. cbo_earlier_forecasts.csv — CBO's earlier extended baselines, percent of GDP as CBO
    published them, fiscal years: the forecasts the Explorer's "Compare with an earlier CBO
    forecast" menu offers.

    `table` is a transcription of CBO's files with one row per (publication, measure, year):
    columns source_org, publication, pub_date, scenario, measure, year, period_basis, basis,
    value, source_ref (the sheet and column in CBO's file) and doc_url (the file on cbo.gov).
    Econvitals keeps one (its archive of long-term fiscal projections, data/forecasts.csv); every
    row it supplies here names the CBO file and cell range it was read from, and the script
    checks the values against the Explorer's own copy.

    The rule, which is the Explorer's: from CBO's Budget and Economic Outlooks and Long-Term
    Budget Outlooks (not its volumes of alternative scenarios), the extended baseline on a
    fiscal-year basis, one forecast per calendar year, the year's FIRST publication that carries
    all seven headline totals, from CBO's September 2013 long-term outlook (BEA's July 2013
    revision raised measured GDP about 3 percent, so earlier shares are not comparable) to the
    one before February 2026, the Explorer's own baseline. That baseline's own extended
    baseline is kept too (key cbo_2026_02), only to check that CBO's published shares and the
    Explorer's baseline agree.
    """
    raw = pd.read_csv(table, dtype=str)
    raw = raw[(raw["source_org"] == "CBO") & (raw["scenario"] == "extended baseline")
              & (raw["period_basis"] == "fiscal") & (raw["basis"] == "pct_gdp")
              & raw["publication"].str.contains("Budget and Economic Outlook|Long-Term Budget Outlook")
              & ~raw["publication"].str.contains("Alternative Scenarios")
              & raw["measure"].isin(FORECAST_MEASURES)].copy()
    raw["variable"] = raw["measure"].map(FORECAST_MEASURES)
    raw["ym"] = raw["pub_date"].str[:7]
    complete = [p for p, g in raw.groupby("pub_date") if set(HEADLINE) <= set(g["variable"])]
    chosen = {}
    for pub in sorted(complete):                       # earliest first: the year's first one wins
        ym = pub[:7]
        if FIRST_FORECAST <= ym < BASELINE_FORECAST:
            chosen.setdefault(pub[:4], pub)
    own = next(p for p in sorted(complete) if p[:7] == BASELINE_FORECAST)
    keep = raw[raw["pub_date"].isin(list(chosen.values()) + [own])
               & (raw["year"].astype(int) <= LAST_YEAR)].copy()
    keep["forecast"] = "cbo_" + keep["ym"].str.replace("-", "_")
    keep["fiscal_year"] = keep["year"].astype(int)
    keep = keep.rename(columns={"value": "pct_gdp"})
    keep = keep.sort_values(["pub_date", "variable", "fiscal_year"], ascending=[False, True, True])
    keep[["forecast", "pub_date", "publication", "variable", "fiscal_year", "pct_gdp", "source_ref", "doc_url"]] \
        .to_csv(HERE / "cbo_earlier_forecasts.csv", index=False)
    print("wrote cbo_earlier_forecasts.csv:", len(keep), "values;", len(chosen), "earlier forecasts",
          f"({min(chosen.values())} to {max(chosen.values())}) and the baseline's own ({own})")


# What the Explorer's engine gives with a forecast to compare with (section 7): two lines (CBO's
# baseline, and extending the expiring tax cuts) on all nine variables, as levels and as the delta
# from the forecast.
RECORD_SPECS = {
    f"{key}-{kind}": {"variables": ["debt_held_public", "deficit", "primary_deficit", "revenues_total",
                                    "outlays_total", "primary_outlays", "net_interest",
                                    "social_security", "medicare_net"],
                      "start": 2024, "end": 2056, "proj_start": 2026, "transform": "pct_gdp",
                      "delta": kind == "delta", "baseline": None, "show_diff": False,
                      "fiscal_gap": {"draw": False}, "timing_shift": False, "compare": key,
                      "scenarios": [{"fiscal": {"type": "policy", "alts": ["extend_expiring_tax_cuts"]},
                                     "econ": [], "endog_rate_bp": 0}]}
    for key, kind in (("cbo_2025_01", "level"), ("cbo_2025_01", "delta"), ("cbo_2013_09", "delta"))}


def compare_record(engine_dir: Path):
    """9. explorer_compare_record_2026-02.json — the numbers the Explorer's reference engine
    (engine.py, which the page's engine.js reproduces exactly; `engine_dir` holds it and its data
    bundle, fiscal_data_lr.json) gives for RECORD_SPECS, with the sha256 of the engine block and
    of the bundle as the page's fingerprint.json records them. The script compares its own
    section 7 with these numbers, and holds them to the live page only when the page's
    fingerprint carries the same two hashes."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("engine", engine_dir / "engine.py")
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    fp = json.loads((engine_dir / "fingerprint" / "fingerprint.json").read_text())
    results = {}
    for name, s in RECORD_SPECS.items():
        results[name] = [{"label": L["label"], "varKey": L["varKey"], "base": bool(L.get("base")),
                          "cmp": bool(L.get("cmp")), "scen": bool(L.get("scen")),
                          "pts": {str(y): v for (y, v, _p) in L["pts"]}} for L in engine.build_lines(s)]
    rec = {"_about": "What the U.S. Fiscal Explorer's own engine gives with an earlier CBO forecast to "
                     "compare with: written by inputs/cut_inputs.py --compare-record. Do not edit by hand.",
           "vintage": engine.bundle()["meta"].get("vintage"),
           "bundle_built": engine.bundle()["meta"].get("built"),
           "engine_sha256": fp["engine_sha256"], "bundle_sha256": fp["bundle_sha256"],
           "specs": RECORD_SPECS, "results": results}
    (HERE / "explorer_compare_record_2026-02.json").write_text(
        json.dumps(rec, indent=1, allow_nan=False, ensure_ascii=False) + "\n")
    print("wrote explorer_compare_record_2026-02.json:", len(results), "specs; engine",
          fp["engine_sha256"][:12], "bundle", fp["bundle_sha256"][:12])


if __name__ == "__main__":
    if "--page" in sys.argv:
        PAGE = sys.argv.pop(sys.argv.index("--page") + 1); sys.argv.remove("--page")
    if sys.argv[1] == "--earlier-forecasts":
        earlier_forecasts(Path(sys.argv[2]))
    elif sys.argv[1] == "--compare-record":
        compare_record(Path(sys.argv[2]))
    else:
        if sys.argv[1] != "--explorer-tables":
            main(Path(sys.argv[1]))
        explorer_tables()
