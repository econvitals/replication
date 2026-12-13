"""California unemployment claims by exposure to AI — the AI Monitor's Jobs tab, “Other” sub-tab (added 2026-12-13).

Rebuilds the four charts the page draws from the California Policy Lab's California AI-Unemployment Tracker
(capolicylab.org/california-ai-unemployment-tracker/; Hyman, von Wachter and others, 2026): monthly counts of
initial unemployment-insurance claims in California since January 2017, by how exposed the claimant's last
occupation is to AI (bottom 25%, 25th-75th percentile, top 25%), under two measures (`Eloundou`: what a
language model could do; `Anthropic`: observed use of Claude). A fresh implementation in pandas, sharing no
code with Econvitals' builder.

For each measure, four charts:
    all      every claim, by exposure group
    college  claimants with a bachelor's degree or more (Bachelors + Masters or PhD), by exposure group; from
             2018, because education is missing for 38% of claims in January 2017 and 3% by January 2018
    bay      the top 25%: the Bay-Peninsula, East Bay and North Bay regions against the rest of California
             (the state's top-25% total less those three)
    tech     the top 25%: Information plus Professional Services against every other industry (the state's
             top-25% total less the two); claims with no industry recorded are shared out in proportion to the
             claims with one, month by month: tech x total / (total - no industry)

Each series:
  1. seasonal factors: for each calendar month, the average over 2017, 2018 and 2019 (2018 and 2019 for the
     college series) of that month's claims divided by the average month of its year; the twelve factors are
     then scaled to average 1;
  2. claims divided by the month's factor; March 2020 through January 2022 (the pandemic surge) left blank,
     as the tracker does, and the college series blank before 2018;
  3. a three-month moving average (blank unless all three months have a value);
  4. an index, 100 at December 2019 (the page's default benchmark, `2019`) or November 2022 (`2022`),
     rounded to one decimal.

Writes output/claims_<measure>_<base>_<chart>.csv (date and one column per line on the chart), compared nightly
with lab/ai-monitor/claims.json in the public data repository (check-claims.json)."""
import io
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import econdata  # noqa: E402

URL = "https://capolicylab.org/data/cait-monthly-claims.xlsx"
MEASURES = {"eloundou": "Eloundou", "anthropic": "Anthropic"}
GROUPS = {"top": "Top 25%", "mid": "25th–75th percentile", "bottom": "Bottom 25%"}
BAY = ["Bay-Peninsula Region", "East Bay Region", "North Bay Region"]
TECH = ["Information", "Professional Services"]
COLLEGE = ["Bachelors", "Masters or PhD"]
BASES = {"2019": "2019-12-01", "2022": "2022-11-01"}


def sheet(book, name, key=None):
    df = book[name].copy()
    df["date"] = pd.to_datetime(df["month"]).dt.to_period("M").dt.to_timestamp()
    df["claims"] = pd.to_numeric(df["claims"], errors="coerce")
    return df


def monthly(df, measure, grp, key=None, keep=None):
    """Claims by month for one exposure group, summed over `keep` values of `key`; NaN if any piece is missing."""
    d = df[(df["measure"] == measure) & (df["q_grp"] == grp)]
    if key:
        d = d[d[key].isin(keep)]
        g = d.groupby("date")["claims"]
        s = g.sum(min_count=1).where(g.count() == len(keep))
    else:
        s = d.groupby("date")["claims"].sum(min_count=1)
    return s


def adjusted(s, years=(2017, 2018, 2019)):
    s = s.astype(float)
    pre = s[s.index.year.isin(years)]
    ratio = pre / pre.groupby(pre.index.year).transform("mean")
    f = ratio.groupby(ratio.index.month).mean()
    f = f / f.mean()
    sa = s / s.index.month.map(f).values
    sa[(sa.index >= "2020-03-01") & (sa.index <= "2022-01-01")] = float("nan")
    sa[sa.index < f"{years[0]}-01-01"] = float("nan")
    return sa.rolling(3, min_periods=3).mean()


def build(out: Path):
    book = pd.read_excel(io.BytesIO(econdata.get(URL, binary=True)), sheet_name=None, engine="openpyxl")
    tot = sheet(book, "monthly_claims")
    edu = sheet(book, "monthly_claims_education")
    reg = sheet(book, "monthly_claims_region")
    ind = sheet(book, "monthly_claims_industry")
    months = pd.date_range("2017-01-01", tot["date"].max(), freq="MS")
    for mid, m in MEASURES.items():
        lines = {}
        for g, name in GROUPS.items():
            lines[("all", g)] = adjusted(monthly(tot, m, name).reindex(months))
            lines[("college", g)] = adjusted(monthly(edu, m, name, "edu", COLLEGE).reindex(months), (2018, 2019))
        top = monthly(tot, m, "Top 25%").reindex(months)
        bay = monthly(reg, m, "Top 25%", "region", BAY).reindex(months)
        tech = monthly(ind, m, "Top 25%", "industry", TECH).reindex(months)
        none = ind[(ind["measure"] == m) & (ind["q_grp"] == "Top 25%") & (ind["industry"] == "Missing")] \
            .groupby("date")["claims"].sum().reindex(months).fillna(0)
        tech = tech * top / (top - none)
        lines["bay"], lines["restbay"] = adjusted(bay), adjusted(top - bay)
        lines["tech"], lines["resttech"] = adjusted(tech), adjusted(top - tech)
        charts = {
            "all": {"top": lines[("all", "top")], "mid": lines[("all", "mid")], "bottom": lines[("all", "bottom")]},
            "college": {"top": lines[("college", "top")], "mid": lines[("college", "mid")], "bottom": lines[("college", "bottom")]},
            "bay": {"bay": lines["bay"], "rest": lines["restbay"]},
            "tech": {"tech": lines["tech"], "rest": lines["resttech"]},
        }
        for base, day in BASES.items():
            for chart, cols in charts.items():
                df = pd.DataFrame({c: (100 * s / s[day]).round(1) for c, s in cols.items()})
                df.index = df.index.strftime("%Y-%m-%d")
                df.index.name = "date"
                df.dropna(how="all").to_csv(out / f"claims_{mid}_{base}_{chart}.csv")
    print(f"claims: through {months[-1]:%B %Y}")


if __name__ == "__main__":
    o = Path(__file__).resolve().parent / "output"
    o.mkdir(exist_ok=True)
    build(o)
