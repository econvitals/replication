"""Every chart for the R2 of “AI boom trade deficit” (main versions for the docx, alternatives for the HTML).

Run: ~/.venvs/chartbook/bin/python code/charts.py   (from this folder, after build_data.py)
Writes out/charts/<name>.png (house canvas 1440x900), out/chart_text.json (title/units/note/source per PNG,
captured from what is drawn) and data/bote.json (the back-of-the-envelope saving-investment arithmetic).
"""
import csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "Code/blogwright/Lib"))
import blogcharts as bc
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "out" / "charts"
OUT.mkdir(parents=True, exist_ok=True)
F = json.load(open(DATA / "facts.json"))
C = bc.C
BLUE, ORANGE, RED, GRAY, GOLD = C["primary"], C["secondary"], C["highlight"], C["gray"], C["gold"]
TEAL = C.get("teal", "#0C4E54"); PURPLE = C.get("accent_purple", "#7E5BA6"); BURG = C.get("burgundy", "#7B2D43")
TEXTS = {}

def rows(name): return list(csv.DictReader(open(DATA / name)))
def f(x): return float(x) if x not in ("", None) else np.nan

import textwrap
def finish(fig, ax, name, title, units, note, source, tick_lines=1):
    """furnish + save, recording the text (the Chart and table text section is built from this)."""
    footer = (f"Note: {note} " if note else "") + f"Source: {source}"
    lines = textwrap.wrap(footer, width=118)
    bc.furnish(fig, ax, title, units, "\n".join(lines), datestamp=" ")
    fig.subplots_adjust(bottom=0.065 + 0.028 * len(lines) + 0.042 * tick_lines)
    bc.save(fig, OUT / f"{name}.png")
    TEXTS[f"{name}.png"] = {"title": title, "units": units, "note": note, "source": source}

def two_panel():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.5))
    fig.subplots_adjust(left=0.085, right=0.965, top=0.74, bottom=0.2, wspace=0.28)
    for ax in axes:
        ax.grid(axis="y", color=C.get("gridline", "#E3E1DB"), linewidth=0.8, zorder=0); ax.set_axisbelow(True)
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    return fig, axes

def pct_axis(ax, dec=0):
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:.{dec}f}".replace("-", "−")))

SRC_TRADE = "BEA international transactions; Census Bureau (2026 Q3 from the September trade report); Claude’s calculations."
DC_DEF = "Data-center goods are computers, computer accessories and parts, semiconductors and telecommunications equipment."

# ------------------------------------------------------------------ Figure 1: trade balance with data-center goods
ann = rows("trade_annual_pct_gdp.csv")
A = {r["period"]: r for r in ann}

def stacked_trade(name, periods, labels, title, note, key_total="tb", key_dc="dc", key_ex="ex_dc", annotate=True, wide_labels=False,
                  total_only=()):
    fig, ax = bc.new_fig()
    x = np.arange(len(periods))
    ex = np.array([f(A[p].get(key_ex)) if p not in total_only else np.nan for p in periods])
    dc = np.array([f(A[p].get(key_dc)) if p not in total_only else np.nan for p in periods])
    tot = np.array([f(A[p][key_total]) for p in periods])
    w = 0.72
    ax.bar(x, np.nan_to_num(ex), w, color=BLUE, label="Everything else", zorder=3)
    ax.bar(x, np.nan_to_num(dc), w, bottom=np.nan_to_num(ex), color=RED, label="Data-center goods", zorder=3)
    if total_only:
        idx = [i for i, p in enumerate(periods) if p in total_only]
        ax.bar(idx, tot[idx], w, color=GRAY, label="Total (detail starts in 1999)", zorder=3)
    if annotate:
        for i, t in enumerate(tot):
            ax.text(x[i], t - 0.12, f"{t:.1f}".replace("-", "−"), ha="center", va="top", fontsize=8.5 if len(x) < 12 else 7, color=C["ink"])
    ax.axhline(0, color=C["ink"], lw=0.8)
    if len(x) < 16:
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    else:
        keep = [i for i, p in enumerate(periods) if (p.endswith(("0", "5")) and p != "2025") or "YTD" in p]
        ax.set_xticks(keep); ax.set_xticklabels([labels[i] for i in keep], fontsize=9)
    lo = np.nanmin(tot); ax.set_ylim(np.floor(lo) - 0.8, 0.5)
    pct_axis(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13 if len(x) < 12 else -0.08), frameon=False, fontsize=9, ncol=3)
    finish(fig, ax, name, title, "Percent of GDP", note, SRC_TRADE, tick_lines=3 if len(x) < 12 else 2)

per_s = [str(y) for y in range(2019, 2026)] + ["2026 YTD"]
stacked_trade("fig1-trade-balance-dc-2019", per_s, [p.replace(" YTD", "\n(Jan–Sep)") for p in per_s],
              "Figure 1. U.S. Trade Balance, Data-Center Goods and Everything Else",
              f"Goods and services, balance-of-payments basis. {DC_DEF} Labels show the total balance.")
per_l = [str(y) for y in range(1995, 2026)] + ["2026 YTD"]
stacked_trade("fig1-trade-balance-dc-1995", per_l, [p if "YTD" not in p else "2026*" for p in per_l],
              "Figure 1. U.S. Trade Balance, Data-Center Goods and Everything Else, 1995–2026",
              f"Goods and services, balance-of-payments basis. {DC_DEF} BEA’s detail starts in 1999. *2026 is January–September.",
              annotate=False, total_only=("1995", "1996", "1997", "1998"))
stacked_trade("fig1-goods-balance-dc-2019", per_s, [p.replace(" YTD", "\n(Jan–Sep)") for p in per_s],
              "U.S. Goods Trade Balance, Data-Center Goods and Everything Else",
              f"Goods only, balance-of-payments basis. {DC_DEF} Labels show the total goods balance.",
              key_total="goods", key_ex="goods_ex_dc")

# quarterly version
qr = rows("trade_quarterly_pct_gdp.csv")
qq = [r for r in qr if r["quarter"] >= "2015Q1"]
fig, ax = bc.new_fig()
x = np.arange(len(qq))
ex = np.array([f(r["ex_dc"]) for r in qq]); dc = np.array([f(r["dc"]) for r in qq]); tot = ex + dc
ax.bar(x, ex, 0.8, color=BLUE, label="Everything else", zorder=3)
ax.bar(x, dc, 0.8, bottom=ex, color=RED, label="Data-center goods", zorder=3)
ax.plot(x, tot, color=C["ink"], lw=1.2, label="Total", zorder=4)
ax.axhline(0, color=C["ink"], lw=0.8)
ticks = [i for i, r in enumerate(qq) if r["quarter"].endswith("Q1")]
ax.set_xticks(ticks); ax.set_xticklabels([qq[i]["quarter"][:4] for i in ticks], fontsize=9)
ax.set_ylim(-6.5, 0.5); pct_axis(ax)
ax.legend(loc="lower left", frameon=False, fontsize=9, ncol=3)
finish(fig, ax, "fig1-trade-balance-dc-quarterly", "U.S. Trade Balance, Data-Center Goods and Everything Else, Quarterly",
       "Percent of GDP", f"Goods and services, balance-of-payments basis, seasonally adjusted. {DC_DEF} Latest: 2026 Q3.", SRC_TRADE)

# ------------------------------------------------------------------ Figure 2: 12-month growth of goods exports and imports
mr = [r for r in rows("goods_trade_monthly.csv") if r["month"] >= "2019-01"]
import datetime as dt
dates = [dt.date(int(r["month"][:4]), int(r["month"][5:7]), 1) for r in mr]
fig, (a1, a2) = two_panel()
for ax, (kx, km), ttl in [(a1, ("g_x", "g_m"), "All goods"), (a2, ("g_x_ex", "g_m_ex"), "Excluding data-center goods")]:
    ax.plot(dates, [f(r[kx]) for r in mr], color=BLUE, lw=1.6, label="Exports")
    ax.plot(dates, [f(r[km]) for r in mr], color=ORANGE, lw=1.6, label="Imports")
    ax.axhline(0, color=C["ink"], lw=0.8)
    ax.set_title(ttl, fontsize=10.5, fontweight="bold", pad=4)
    import matplotlib.dates as md
    ax.xaxis.set_major_locator(md.YearLocator(2)); ax.xaxis.set_major_formatter(md.DateFormatter("%Y"))
    ax.set_ylim(-40, 60); pct_axis(ax)
a1.legend(loc="upper left", bbox_to_anchor=(0.0, -0.1), frameon=False, fontsize=9, ncol=2)
for ax in (a1, a2):
    last = mr[-1]
a2.set_ylim(-40, 60)
finish(fig, a1, "fig2-goods-trade-growth", "Figure 2. Growth of U.S. Goods Exports and Imports, With and Without Data-Center Goods",
       "Percent change from a year earlier, three-month totals",
       f"Balance-of-payments basis for total goods; data-center goods (computers, accessories and parts, semiconductors, telecommunications equipment) from Census end-use data. Latest: {dt.date(int(last['month'][:4]), int(last['month'][5:]), 1):%B %Y}.",
       "BEA and Census Bureau via FRED; Census Bureau end-use detail; Claude’s calculations.", tick_lines=3)

# ------------------------------------------------------------------ Figure 3: saving, investment and S − I
si = rows("saving_investment_annual_pct_gdp.csv")
SI = {r["period"]: r for r in si}
per = [str(y) for y in range(2019, 2026)] + ["2026 YTD"]
lab = [p.replace(" YTD", "\n(Jan–Sep)") for p in per]
for name, barkey, barlab, note in [
        ("fig3-saving-investment", "S_minus_I", "Saving minus investment",
         "Gross national saving and gross domestic investment (private and government). Saving minus investment equals the current account apart from the statistical discrepancy."),
        ("fig3-saving-investment-ca", "CA", "Current account (national accounts)",
         "Gross national saving and gross domestic investment (private and government). The current account equals saving minus investment plus the statistical discrepancy.")]:
    fig, ax = bc.new_fig()
    x = np.arange(len(per))
    ax.bar(x, [f(SI[p][barkey]) for p in per], 0.6, color="#B8BCC2", label=barlab, zorder=3)
    ax.plot(x, [f(SI[p]["I"]) for p in per], color=ORANGE, lw=2.2, marker="o", ms=4, label="Investment", zorder=4)
    ax.plot(x, [f(SI[p]["S"]) for p in per], color=BLUE, lw=2.2, marker="o", ms=4, label="Saving", zorder=4)
    for i, p in enumerate(per):
        v = f(SI[p][barkey]); ax.text(i, v - 0.4, f"{v:.1f}".replace("-", "−"), ha="center", va="top", fontsize=8.5)
    ax.axhline(0, color=C["ink"], lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=9); ax.set_ylim(-8, 25); pct_axis(ax)
    ax.legend(loc="center left", bbox_to_anchor=(0.0, 0.55), frameon=False, fontsize=9, ncol=3)
    finish(fig, ax, name, "Figure 4. U.S. Saving, Investment and the Gap Between Them" if name == "fig3-saving-investment" else
           "U.S. Saving, Investment and the Current Account", "Percent of GDP", note,
           "BEA national income and product accounts (Tables 1.1.5, 5.1); Claude’s calculations.", tick_lines=2)

# ------------------------------------------------------------------ Figure 4: investment by type, two groupings
def stacked_inv(name, comps, title, note):
    fig, ax = bc.new_fig()
    x = np.arange(len(per)); bot_pos = np.zeros(len(per)); bot_neg = np.zeros(len(per))
    for key, label, color in comps:
        vals = np.array([sum(f(SI[p][k]) for k in key) if isinstance(key, tuple) else f(SI[p][key]) for p in per])
        base = np.where(vals >= 0, bot_pos, bot_neg)
        ax.bar(x, vals, 0.66, bottom=base, color=color, label=label, zorder=3, edgecolor="white", linewidth=0.4)
        bot_pos = bot_pos + np.where(vals >= 0, vals, 0); bot_neg = bot_neg + np.where(vals < 0, vals, 0)
    for i, p in enumerate(per):
        ax.text(i, bot_pos[i] + 0.3, f"{f(SI[p]['I']):.1f}", ha="center", va="bottom", fontsize=8.5)
    ax.axhline(0, color=C["ink"], lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=9); ax.set_ylim(-1, 30); pct_axis(ax)
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[::-1], l[::-1], loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=8.5)
    fig.subplots_adjust(right=0.72)
    finish(fig, ax, name, title, "Percent of GDP", note, "BEA national income and product accounts (Tables 1.1.5, 5.3.5, 5.4.5U, 5.5.5U); Claude’s calculations.", tick_lines=2)

stacked_inv("fig4-investment-nipa", [("I_gov", "Government", GRAY), ("inventories", "Inventories", GOLD), ("resid", "Residential", TEAL),
                                     ("nr_ipp", "Intellectual property", PURPLE), ("nr_equip", "Equipment", BLUE), ("nr_struct", "Nonresidential structures", ORANGE)],
            "Figure 5. U.S. Investment by Type", "Gross domestic investment, standard national-accounts categories. Labels show the total.")
for p in per:
    SI[p]["other_private"] = str(f(SI[p]["nr_struct"]) + f(SI[p]["nr_equip"]) + f(SI[p]["nr_ipp"]) - f(SI[p]["dc_narrow"]))
    SI[p]["resid_inv"] = str(f(SI[p]["resid"]) + f(SI[p]["inventories"]))
stacked_inv("fig4-investment-dc", [("I_gov", "Government", GRAY), ("resid_inv", "Residential and inventories", TEAL),
                                   ("other_private", "Other business investment", BLUE), ("dc_narrow", "Data centers", RED)],
            "Figure 5. U.S. Investment: Data Centers, Housing and Everything Else",
            "Data centers are computers and peripherals, communication equipment and data-center buildings. Labels show the total.")

# ------------------------------------------------------------------ the back-of-the-envelope saving-investment arithmetic
# R3 (Jason, 2026-12-11): data-center investment back to its 2015–19 share; base case a 1 cent wealth effect, 15 percent of
# the investment replaced by other investment, 75 percent imported; 3 cents as the alternative. (The R2 version held saving
# fixed; that case is kept as "saving unchanged" for the scenario table.)
S0, I0 = f(SI["2026 YTD"]["S"]), f(SI["2026 YTD"]["I"]); CA0 = f(SI["2026 YTD"]["CA"]); TB0 = F["trade"]["ytd_tb"]
_dcq = list(csv.DictReader(open(ROOT / "raw/si_charts/dc_investment_share.csv")))
_b = [float(r["total"]) for r in _dcq if "2015" <= r["date"][:4] <= "2019"]; _n = [float(r["total"]) for r in _dcq if r["date"][:4] == "2026"]
dI_dc = -(sum(_n) / len(_n) - sum(_b) / len(_b))
H = 19.886  # household-held excess gain of the seven AI stocks, % of GDP, 2026 Q1–Q3 average (FRB/US study, stock_gain.csv)
def bote(w, c=0.15, m=0.75, off=0.0):
    # off: lower business saving absent the boom, in cents per dollar of the AI gain (R4: base case 1, equal to the
    # household wealth effect, so saving is unchanged; Jason, 2026-12-12)
    offset = -c * dI_dc
    dY = -(1 - m) * (-dI_dc) + (1 - 0.20) * offset
    Y1 = 100 + dY
    I1 = 100 * (I0 + dI_dc + offset) / Y1
    dIy = I1 - I0; dSy = (w - off) / 100 * H
    return {"dS": dSy, "dI": dIy, "dSI": dSy - dIy, "S": S0 + dSy, "I": I1, "CA": CA0 + dSy - dIy, "TB": TB0 + dSy - dIy,
            "dI_dc": dI_dc, "offset": offset, "dY": dY, "wealth": w / 100 * H, "business": -off / 100 * H, "denominator": (TB0 - dI_dc - offset) - (TB0 - dIy)}
cases = {"base (saving unchanged)": bote(1, off=1), "3 cents, business offset": bote(3, off=1),
         "base (1 cent)": bote(1), "3 cents": bote(3), "saving unchanged": bote(0),
         "plus a 1 cent wealth effect": bote(1), "plus a 3 cent wealth effect": bote(3)}
fr = F["trade"]
cases["FRB/US central"] = {"dS": 0.04114, "dI": -1.0297, "dSI": 1.07082, "S": S0 + 0.04114, "I": I0 - 1.0297,
                           "CA": CA0 - fr["frbus_dca"]["central"], "TB": fr["frbus"]["central"]}
bote_out = {"actual": {"S": S0, "I": I0, "S_minus_I": S0 - I0, "CA": CA0, "TB": TB0}, "H": H, "cases": cases,
            "import_shares": {"data centers": 0.75, "other investment": 0.20}, "crowd_in": 0.15}
json.dump(bote_out, open(DATA / "bote.json", "w"), indent=1)
su, w3 = cases["base (1 cent)"], cases["3 cents"]; offset = su["offset"]

# Figure 5 (R4, Jason 2026-12-12): waterfall on the trade DEFICIT; base case saving unchanged (household and business
# saving offsetting), then a dashed line and the 3 cent alternative
su, w3 = cases["base (saving unchanged)"], cases["3 cents, business offset"]
D0 = -TB0
fig, ax = bc.new_fig()
steps = [("Trade\ndeficit,\nactual", D0, "total", BLUE),
         ("Data-center\ninvestment\nto 2015–19\nshare", dI_dc, "step", RED),
         ("Other\ninvestment\nreplaces\n15 percent", offset, "step", GRAY),
         ("Smaller\nGDP", su["denominator"], "step", GRAY),
         ("Household\nsaving,\n1 cent", -su["wealth"], "step", GOLD),
         ("Business\nsaving", -su["business"], "step", PURPLE),
         ("No boom,\nbase case", -su["TB"], "total", TEAL),
         ("Household\nsaving,\n3 cents", -(w3["wealth"] - su["wealth"]), "step", GOLD),
         ("No boom,\n3 cents", -w3["TB"], "total", "#7FB3B8")]
level = 0.0
for i, (lbl, v, kind, col) in enumerate(steps):
    if kind == "total":
        ax.bar(i, v, 0.6, color=col, zorder=3); level = v
        ax.text(i, v + 0.06, f"{v:.1f}", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    else:
        ax.bar(i, v if abs(v) > 0.015 else 0.015, 0.6, bottom=level, color=col, zorder=3)
        lab = "0.0" if abs(v) < 0.005 else (f"+{v:.2f}" if v > 0 else f"{v:.2f}".replace("-", "−"))
        ax.text(i, max(level, level + v) + 0.06, lab, ha="center", va="bottom", fontsize=8.5)
        level += v
    if i < len(steps) - 1 and i != 6:
        ax.plot([i - 0.3, i + 1.3], [level] * 2, color=C["muted"], lw=0.7, ls=":", zorder=2)
ax.plot([6, 7.3], [-su["TB"]] * 2, color=C["muted"], lw=0.7, ls=":", zorder=2)
ax.axvline(6.5, color=C["ink"], lw=0.9, ls="--", zorder=2)
ax.axhline(0, color=C["ink"], lw=0.8)
ax.set_xticks(range(len(steps))); ax.set_xticklabels([s_[0] for s_ in steps], fontsize=7.6)
ax.set_ylim(0, 3.3); pct_axis(ax, 1)
TEXTS_BOTE = {"title": "Figure 5. Back-of-the-Envelope Saving and Investment Analysis, 2026",
              "note": "January–September 2026. Data-center investment falls back to its 2015–19 share of GDP, other investment replaces 15 percent of it, and GDP falls by the domestic part (75 percent of data-center investment is imported). Household saving is higher by 1 cent (or 3 cents) per dollar of households’ AI stock gain; business saving is lower by the same amount as a 1 cent wealth effect. Income from abroad unchanged."}
finish(fig, ax, "fig5-bote-waterfall", TEXTS_BOTE["title"], "Percent of GDP", TEXTS_BOTE["note"], "BEA; Claude’s calculations.", tick_lines=4)

# Figure 5, version 2: levels now and without the boom, plus the differences
fig, (a1, a2) = two_panel()
fig.subplots_adjust(wspace=0.35)
xx = np.arange(2); w = 0.36
a1.bar(xx - w / 2, [S0, I0 + dI_dc], w, color=[BLUE, ORANGE], zorder=3)
a1.bar([1 - w / 2], [-dI_dc], w, bottom=[I0 + dI_dc], color=RED, zorder=3)
a1.bar(xx + w / 2, [S0, I0 + dI_dc], w, color=[BLUE, ORANGE], alpha=0.45, zorder=3)
a1.bar([w / 2], [su["dS"]], w, bottom=[S0], color=TEAL, zorder=3)
a1.bar([1 + w / 2], [offset], w, bottom=[I0 + dI_dc], color=GOLD, zorder=3)
for xpos, v in [(-w / 2, S0), (w / 2, su["S"]), (1 - w / 2, I0), (1 + w / 2, su["I"])]:
    a1.text(xpos, v + 0.3, f"{v:.1f}", ha="center", va="bottom", fontsize=8.5)
a1.set_xticks([-w / 2, w / 2, 1 - w / 2, 1 + w / 2]); a1.set_xticklabels(["Now", "No\nboom", "Now", "No\nboom"], fontsize=8.5)
for i, c_ in enumerate(["Saving", "Investment"]): a1.text(i, -8.0, c_, ha="center", va="top", fontsize=9.5, fontweight="bold")
a1.set_ylim(0, 36); pct_axis(a1)
a1.set_title("Levels", fontsize=10.5, fontweight="bold", pad=4)
from matplotlib.patches import Patch
a1.legend(handles=[Patch(color=RED, label="Data-center boom"), Patch(color=GOLD, label="Other investment in its place"), Patch(color=TEAL, label="Saving from less consumption")],
          loc="upper left", frameon=False, fontsize=7.5)
dvals = [su["dS"], su["dI"], su["dSI"]]
a2.bar(range(3), dvals, 0.55, color=[TEAL, ORANGE, BLUE], zorder=3)
for i, v in enumerate(dvals):
    lab = "0.00" if abs(v) < 0.005 else (f"+{v:.2f}" if v >= 0 else f"{v:.2f}".replace("-", "−"))
    a2.text(i, v + (0.04 if v >= 0 else -0.04), lab, ha="center", va="bottom" if v >= 0 else "top", fontsize=9)
a2.axhline(0, color=C["ink"], lw=0.8)
a2.set_xticks(range(3)); a2.set_xticklabels(["Saving", "Investment", "Saving minus\ninvestment"], fontsize=8.5)
a2.set_ylim(-1.2, 1.4); pct_axis(a2, 1)
a2.set_title("Without the boom minus now", fontsize=10.5, fontweight="bold", pad=4)
finish(fig, a1, "fig5-bote-levels", "Figure 6. Back-of-the-Envelope Saving and Investment Analysis, 2026",
       "Percent of GDP",
       "January–September 2026. Base case: data-center investment back to its 2015–19 share, 15 percent of it replaced by other investment, consumption lower by 1 cent per dollar of households’ AI stock gain; shares of the slightly smaller GDP.",
       "BEA; Claude’s calculations.", tick_lines=3)

# ------------------------------------------------------------------ Figure 6: East Asian and Mexican goods balances
ea = {r["period"]: r for r in rows("east_asia_goods_balances_pct_usgdp.csv")}
per6 = [str(y) for y in range(2019, 2026)] + ["2026 YTD"]
lab6 = [p.replace(" YTD", "\n(Jan–Aug)") for p in per6]
groups = [("Mexico", "Mexico", "#9AA0A6"), ("Japan", "Japan", GOLD), ("Southeast Asia (6)", "Southeast Asia (6)", TEAL),
          ("Korea", "Korea", PURPLE), ("Taiwan", "Taiwan", RED), ("China and Hong Kong", "China and Hong Kong", BLUE)]
def ea_stack(name, per, lab, groups, title, note, total_key="EA11 + Mexico", exkey="ex China and Hong Kong"):
    fig, ax = bc.new_fig()
    x = np.arange(len(per)); bp = np.zeros(len(per)); bn = np.zeros(len(per))
    for key, label, color in groups:
        v = np.array([f(ea[p][key]) for p in per]); base = np.where(v >= 0, bp, bn)
        ax.bar(x, v, 0.66, bottom=base, color=color, label=label, zorder=3, edgecolor="white", linewidth=0.4)
        bp += np.where(v >= 0, v, 0); bn += np.where(v < 0, v, 0)
    tot = [f(ea[p][total_key]) for p in per]
    ax.scatter(x, tot, marker="D", s=22, color=C["ink"], zorder=5, label="Total")
    if exkey:
        exv = [f(ea[p][exkey]) for p in per]
        ax.scatter(x, exv, marker="_", s=260, linewidths=2.2, color=C["ink"], zorder=5, label="Total excluding\nChina and Hong Kong")
    for i, t in enumerate(tot): ax.text(i, bp[i] + 0.12, f"{t:.1f}", ha="center", va="bottom", fontsize=8.5)
    ax.axhline(0, color=C["ink"], lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=9); ax.set_ylim(-1.5, 6.5); pct_axis(ax)
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[::-1], l[::-1], loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=8)
    fig.subplots_adjust(right=0.7)
    finish(fig, ax, name, title, "Percent of U.S. GDP", note,
           "IMF International Trade in Goods (customs basis), Singapore’s own filing in UN Comtrade for 2019–2025; BEA (U.S. GDP); Claude’s calculations.", tick_lines=3)
ea_stack("fig6-east-asia-balances", per6, lab6, groups, "Figure 6. Goods Trade Balances of East Asia and Mexico",
         "Each economy’s goods balance with the whole world, divided by U.S. GDP. Southeast Asia is Vietnam, Malaysia, Thailand, Singapore, Indonesia and the Philippines. Not seasonally adjusted; 2026 is January–August.")
# ------------------------------------------------------------------ Figure 7: the 2026 trade deficit under each counterfactual
fr = F["trade"]
att = F["attribution"]
pt = {"central_2024": 0.63, "central_2025": 0.80}
dDC = fr["ytd_dc"] - fr["dc_2022_share"]  # negative, change since 2022
# version 2: quarterly paths
qq = [r for r in qr if r["quarter"] >= "2021Q1"]
fig, ax = bc.new_fig()
x = np.arange(len(qq))
ax.plot(x, [f(r["tb"]) for r in qq], color=BLUE, lw=2.2, label="Actual")
ax.plot(x, [f(r.get("frbus_central")) for r in qq], color=ORANGE, lw=2.0, ls="--", label="Without the AI boom (FRB/US)")
ax.plot(x, [f(r["static"]) for r in qq], color=RED, lw=1.8, ls=":", label="Data-center goods at 2022 share (static)")
ax.axhline(0, color=C["ink"], lw=0.8)
ticks = [i for i, r in enumerate(qq) if r["quarter"].endswith("Q1")]
ax.set_xticks(ticks); ax.set_xticklabels([qq[i]["quarter"][:4] for i in ticks], fontsize=9)
ax.set_ylim(-5, 0); pct_axis(ax)
ax.legend(loc="upper left", frameon=False, fontsize=9)
finish(fig, ax, "fig7-counterfactual-quarterly", "U.S. Trade Balance, Actual and Without the AI Boom, Quarterly",
       "Percent of GDP", "Goods and services, balance-of-payments basis. FRB/US central run from the first post in this series. Latest: 2026 Q3.",
       "BEA; Census Bureau; FRB/US simulations and calculations by Claude.")

# ------------------------------------------------------------------ the dollar, for the exchange-rate section (HTML)
dr = rows("dollar_real_broad_monthly.csv")
dd = [dt.date(int(r["month"][:4]), int(r["month"][5:7]), 1) for r in dr]
dv = [f(r["real_broad_2006eq100"]) for r in dr]
fig, ax = bc.new_fig()
ax.plot(dd, dv, color=BLUE, lw=1.6)
lat = dv[-1]
for mult, lab_, col in [(1.10, "10 percent stronger", GOLD), (1.20, "20 percent stronger", RED)]:
    ax.axhline(lat * mult, color=col, lw=1.2, ls="--")
    ax.text(dd[0], lat * mult + 0.8, f"Today’s dollar {lab_}", fontsize=8.5, color=col, va="bottom")
ax.set_ylim(80, 150)
finish(fig, ax, "fig-dollar-history", "Real Broad Dollar Index Since 1990",
       "Index, January 2006 = 100", f"Monthly. Latest: {dt.date(int(dr[-1]['month'][:4]), int(dr[-1]['month'][5:]), 1):%B %Y}. Before 2006 the Fed’s older real broad index, spliced.",
       "Federal Reserve Board via FRED; Claude’s calculations.")

json.dump(TEXTS, open(ROOT / "out" / "chart_text.json", "w"), indent=1, ensure_ascii=False)
pngs = sorted(OUT.glob("*.png"))
bc.contact_sheet([str(p) for p in pngs], ROOT / "out" / "contact_sheet.png", cols=3, width=600)
print("charts:", len(pngs)); print(json.dumps({k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in cases.items()}, indent=1))
