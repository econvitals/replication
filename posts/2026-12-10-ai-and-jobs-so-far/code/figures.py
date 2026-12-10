"""Redraw Figures 1-6 and Table 1 from the rebuilt numbers (plain matplotlib; the numbers, not the house look, are the point)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

import trend as T

RECESSIONS = [("1973-11", "1975-03"), ("1980-01", "1980-07"), ("1981-07", "1982-11"), ("1990-07", "1991-03"),
              ("2001-03", "2001-11"), ("2007-12", "2009-06"), ("2020-02", "2020-04")]
SRC = "Source: Bureau of Labor Statistics (Current Employment Statistics); author’s calculations."


def _foot(fig, text):
    fig.text(0.02, 0.01, text, fontsize=7, color="#555555", wrap=True, va="bottom")


def _bar_label(v):
    s = f"{v:+.0f}" if round(v) != 0 else "0"
    return s.replace("-", "−")


def draw(out, d):
    # Figure 1
    fig, ax = plt.subplots(figsize=(9, 5.4))
    styles = ["-", "-", "-", "-", "--", "--"]
    for (lab, s), ls in zip(d["fig1"].items(), styles):
        ax.plot(s.index, s.values, ls=ls, lw=2 if "55" in lab else 1.4, label=lab)
    ax.axhline(0, color="black", lw=0.8)
    ax.axvline(pd.Timestamp("2022-11-01"), color="gray", ls="--", lw=0.9)
    ax.text(pd.Timestamp("2022-10-01"), 14, "ChatGPT", ha="right", color="gray", fontsize=9)
    ax.set_ylim(-15, 15)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="lower left")
    ax.set_title("Figure 1. Employment Relative to Trend Under Different Definitions of AI Exposure\nPercent above or below trend", fontsize=11, loc="left")
    _foot(fig, "Employment-weighted average, taken in logarithms, of each industry’s gap from a trend fit to March 2015–February 2020, relative to the "
               "same gap for total private jobs; 3-month average. " + SRC)
    fig.subplots_adjust(bottom=0.14)
    fig.savefig(out / "figure1.png", dpi=150); plt.close(fig)

    # Figure 2
    rows = d["fig2"]
    order = rows[:2] + sorted(rows[2:], key=lambda x: x["percent_vs_trend"])
    fig, ax = plt.subplots(figsize=(9, 5))
    y = list(range(len(order)))[::-1]
    ax.barh(y, [r["percent_vs_trend"] for r in order], color=["#222222", "#888888"] + ["#c00000"] * (len(order) - 2))
    for yi, r in zip(y, order):
        v = r["percent_vs_trend"]
        ax.text(v + (0.4 if v >= 0 else -0.4), yi, _bar_label(v), va="center", ha="left" if v >= 0 else "right", fontsize=9)
    ax.set_yticks(y, [r["bar"] for r in order], fontsize=9)
    ax.axvline(0, color="black", lw=0.8); ax.set_xticks([]); ax.set_xlim(-21, 13)
    for sp in ("top", "right", "bottom"):
        ax.spines[sp].set_visible(False)
    ax.set_title("Figure 2. Employment Relative to Trend in Heavily AI Exposed Industries, by Sector\nPercent above or below trend, August–October 2026",
                 fontsize=11, loc="left")
    fig.subplots_adjust(left=0.4, bottom=0.1)
    _foot(fig, SRC)
    fig.savefig(out / "figure2.png", dpi=150); plt.close(fig)

    # Figure 3
    u = d["unrate"].loc["2019-01-01":]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(u.index, u.values, lw=2)
    ax.axhline(4.5, color="gray", ls=":", lw=0.9)
    ax.text(pd.Timestamp("2019-02-01"), 4.65, "4.5 percent", fontsize=8, color="gray")
    last = u.dropna()
    ax.plot(last.index[-1], last.iloc[-1], "o")
    ax.annotate(f"{last.iloc[-1]:.1f}", (last.index[-1], last.iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontweight="bold")
    ax.set_ylim(0, 16)
    ax.set_title("Figure 3. Unemployment Rate\nPercent, seasonally adjusted", fontsize=11, loc="left")
    _foot(fig, "Monthly. No figure for October 2025, when the government shutdown canceled the household survey. "
               "Source: Bureau of Labor Statistics (Current Population Survey).")
    fig.subplots_adjust(bottom=0.12)
    fig.savefig(out / "figure3.png", dpi=150); plt.close(fig)

    # Figure 4
    nai, sic = d["nai"], d["sic"]
    fig, ax = plt.subplots(figsize=(9, 5))
    for a, b in RECESSIONS:
        ax.axvspan(pd.Timestamp(a + "-01"), pd.Timestamp(b + "-01"), color="#eeeeee", zorder=0)
    ax.plot(sic.index, sic.clip(upper=12), color="gray", lw=1.4, label="Older (SIC) industries")
    ax.plot(nai.index, nai.clip(upper=12), lw=1.8, label="Current (NAICS) industries")
    ax.axhline(nai.iloc[-1], color="black", ls="--", lw=1)
    ax.text(pd.Timestamp("1974-06-01"), nai.iloc[-1] - 0.35, f"{nai.index[-1]:%b %Y}: {nai.iloc[-1]:.1f}", va="top")
    ax.text(pd.Timestamp("1983-11-01"), 11.8, f"↑ {sic.max():.0f} ({sic.idxmax():%b %Y})", fontsize=9, color="gray", va="top")
    ax.text(nai.idxmax() - pd.Timedelta(days=90), 11.5, f"↑ {nai.max():.0f} ({nai.idxmax():%b %Y})", fontsize=9, color="gray", ha="right", va="top")
    ax.set_ylim(0, 12); ax.set_xlim(pd.Timestamp("1973-01-01"), pd.Timestamp("2026-12-01"))
    ax.legend(frameon=False, loc="upper center")
    ax.set_title("Figure 4. Dispersion of Employment Growth Across Detailed Industries\n"
                 "Standard deviation of 12-month employment growth, percentage points", fontsize=11, loc="left")
    _foot(fig, "Employment-weighted across 542 detailed private industries from 1991; before that, 277 industries from the older classification, "
               "scaled to match over 1991–2002. Shading denotes recessions. " + SRC)
    fig.subplots_adjust(bottom=0.13)
    fig.savefig(out / "figure4.png", dpi=150); plt.close(fig)

    # Figure 5
    sh, ex = d["short"], set(T.GPT55)
    lab = lambda c: sh.get(c, T.IND.industry_name[c]) + (" *" if c in ex else "")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 5))
    for ax, ser, col, ttl in ((a1, d["busts"], "#c00000", "Ten largest busts"), (a2, d["booms"], "#4472c4", "Ten largest booms")):
        y = list(range(len(ser)))[::-1]
        ax.barh(y, ser.values, color=col)
        ax.set_yticks(y, [lab(c) for c in ser.index], fontsize=8)
        for yi, v in zip(y, ser.values):
            ax.text(v + (2 if v > 0 else -2), yi, _bar_label(v), va="center", ha="left" if v > 0 else "right", fontsize=8)
        ax.set_xticks([]); ax.set_title(ttl, fontsize=10)
        for sp in ("top", "right", "bottom"):
            ax.spines[sp].set_visible(False)
    a1.set_xlim(-60, 0); a2.set_xlim(0, 115)
    fig.suptitle("Figure 5. The Ten Largest Industry Booms and Busts\nPercent above or below trend, August–October 2026", fontsize=11, x=0.02, ha="left")
    _foot(fig, "Trend fit to March 2015–February 2020, relative to the same gap for total private jobs. * = heavily AI exposed (top 10 percent on the GPT measure). " + SRC)
    fig.subplots_adjust(left=0.2, right=0.97, wspace=1.05, top=0.82, bottom=0.1)
    fig.savefig(out / "figure5.png", dpi=150); plt.close(fig)

    # Figure 6
    A, sicA = d["A"], d["sicA"]
    booms, busts = (A >= 25).sum(1), (A <= -25).sum(1)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.axvspan(pd.Timestamp("2020-02-01"), booms.index[-1], color="#f2f2f2", zorder=0)
    ax.plot(booms.index, booms, color="#4472c4", lw=1.8, label="Booms (at least 25% above trend)")
    ax.plot(busts.index, busts, color="#c00000", lw=1.8, label="Busts (at least 25% below trend)")
    ax.plot(sicA.index, sicA["above"], color="#4472c4", lw=1.2, ls="--")
    ax.plot(sicA.index, sicA["below"], color="#c00000", lw=1.2, ls="--")
    for s, col, dy in ((booms, "#4472c4", 6), (busts, "#c00000", -6)):
        ax.plot(s.index[-1], s.iloc[-1], "o", color=col)
        ax.annotate(str(int(s.iloc[-1])), (s.index[-1], s.iloc[-1]), xytext=(5, dy), textcoords="offset points", va="center", color=col, fontweight="bold")
    ax.set_ylim(0, 230); ax.set_xlim(pd.Timestamp("1983-01-01"), pd.Timestamp("2027-06-01"))
    ax.legend(frameon=False, loc="upper right")
    ax.set_title("Figure 6. Number of Industry Booms and Busts, Rolling Trend\nNumber of industries, out of 542", fontsize=11, loc="left")
    _foot(fig, "Each date uses a trend fit to the five years ending 81 months earlier, relative to the same gap for total private jobs. Dashed, 1983–2003: "
               "277 industries from the older classification, scaled to the 542. Shading: projections crossing the pandemic. " + SRC)
    fig.subplots_adjust(bottom=0.13)
    fig.savefig(out / "figure6.png", dpi=150); plt.close(fig)

    # Table 1
    peaks = {"1981-07": "July 1981", "1990-07": "July 1990", "2001-03": "March 2001", "2007-12": "December 2007", "2020-02": "February 2020"}
    cells = [[r["date"], peaks[r["peak"]], str(r["booms"]), str(r["busts"]), str(r["booms_exposed"]), str(r["busts_exposed"])] for r in d["t1"]]
    fig, ax = plt.subplots(figsize=(10, 3.4)); ax.axis("off")
    tb = ax.table(cellText=cells, colLabels=["Date", "Business-cycle peak", "Booms", "Busts", "Booms, heavily\nAI exposed", "Busts, heavily\nAI exposed"],
                  cellLoc="center", loc="center", colWidths=[0.11, 0.2, 0.1, 0.1, 0.16, 0.16])
    tb.auto_set_font_size(False); tb.set_fontsize(10); tb.scale(1, 2.0)
    ax.set_title("Table 1. Industry Booms and Busts at the Same Point in Five Business Cycles", fontsize=11, loc="left")
    _foot(fig, "Each date is 80 months after the business-cycle peak shown. * Estimated from 277 industries in the older classification, scaled to the 542 "
               "using the two classifications’ overlap in 2001–03; approximate. N.A. = not available. " + SRC)
    fig.savefig(out / "table1.png", dpi=150); plt.close(fig)
