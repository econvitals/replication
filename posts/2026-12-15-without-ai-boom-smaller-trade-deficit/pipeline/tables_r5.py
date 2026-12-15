"""House-style table images for the AI boom trade deficit post (R5, 2026-12-12: Jason, "do tables in my style not text").
Table 1 (East Asia and Mexico by product, 2019-25), Table 2 (FRB/US runs), Table 3 (the tariff runs, values read from the
round's docx (frozen to raw/table3_tariffs.json), which holds the tariff thread's numbers). The renderer is the one from the AI-bubble Part 2 post
(Desk/Research/Wealth-Effect-MPC/AI-Bubble-Aftermath/code/part2_post_images.py, table_png).
Run: ~/.venvs/paperwright/bin/python code/extract_table3.py <R5.docx>; ~/.venvs/chartbook/bin/python code/tables_r5.py
"""
import csv, json, sys, textwrap
from pathlib import Path
sys.path.insert(0, str(Path.home() / "Code/blogwright/Lib"))
import blogcharts as B
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "out" / "charts"
C = B.C; INK, MUTED = C["ink"], C["muted"]
TEXTS = json.load(open(ROOT / "out" / "chart_text.json"))
R = json.load(open(ROOT / "data" / "ranges.json"))
fmt = lambda v: ("0.0" if abs(v) < 0.05 else f"{v:.1f}".replace("-", "−"))

W = 7.6            # inches, the data-center post's table width
CPI = 12.6         # characters per inch at 11pt Literata (approximate, for wrapping)
def wrap(s, inches, size=11):
    return textwrap.wrap(s, width=max(6, int(inches * CPI * 11 / size))) or [""]

def table_png(path, title, cols, rows, widths, note=None, source=None, spans=None, bold_rows=(), rule_before=(), size=11):
    """cols: header labels; rows: list of lists; widths: column widths in inches (sum ≈ W − 0.3);
    spans: optional [(label, first_col, last_col)] header row above `cols`."""
    lh = size / 72 * 1.38                       # line height, inches
    x0 = (W - sum(widths)) / 2
    xs = [x0]; [xs.append(xs[-1] + w) for w in widths]
    blocks = []                                 # (kind, payload, height)
    tl = textwrap.wrap(title, 52) if len(title) > 52 else [title]
    if len(tl) > 2: tl = textwrap.wrap(title, (len(title) + 1) // 2 + 4)
    th = 0.16 + len(tl) * 15 / 72 * 1.3 + 0.12
    header = [wrap(c, w - 0.12, size) for c, w in zip(cols, widths)]
    hh = max(len(h) for h in header) * lh + 0.16
    sh = (lh + 0.14) if spans else 0
    body = [[wrap(str(v), w - 0.12, size) for v, w in zip(r, widths)] for r in rows]
    rh = [max(len(c) for c in r) * lh + 0.13 for r in body]
    nl = wrap(note, W - 0.3, 9.2) if note else []
    sl = wrap(source, W - 1.6, 9.2) if source else [""]
    foot = 0.12 + (len(nl) + len(sl)) * 9.2 / 72 * 1.38 + 0.1
    H = th + sh + hh + sum(rh) + foot
    fig = plt.figure(figsize=(W, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    y = 0.16
    for i, line in enumerate(tl):
        ax.text(W / 2, y + i * 15 / 72 * 1.3, line, ha="center", va="top", fontsize=15, fontweight="bold", color=INK)
    y = th
    ax.plot([0.15, W - 0.15], [y - 0.04, y - 0.04], color=INK, lw=1.6)
    if spans:
        for lab, a, b in spans:
            ax.text((xs[a] + xs[b + 1]) / 2, y + 0.07, lab, ha="center", va="top", fontsize=size, fontweight="bold", color=INK)
            ax.plot([xs[a] + 0.08, xs[b + 1] - 0.08], [y + sh - 0.03, y + sh - 0.03], color=MUTED, lw=0.7)
        y += sh
    for j, h in enumerate(header):
        for k, line in enumerate(h):
            ax.text((xs[j] + xs[j + 1]) / 2, y + 0.08 + k * lh, line, ha="center", va="top", fontsize=size, fontweight="bold", color=INK)
    y += hh
    ax.plot([0.15, W - 0.15], [y - 0.02, y - 0.02], color=INK, lw=0.8)
    for i, (r, h) in enumerate(zip(body, rh)):
        if i in rule_before:
            ax.plot([0.15, W - 0.15], [y, y], color=MUTED, lw=0.6)
        for j, cell in enumerate(r):
            n = len(cell); top = y + (h - n * lh) / 2
            for k, line in enumerate(cell):
                ax.text((xs[j] + xs[j + 1]) / 2, top + k * lh + 0.01, line, ha="center", va="top", fontsize=size,
                        fontweight="bold" if i in bold_rows else "normal", color=INK)
        y += h
    ax.plot([0.15, W - 0.15], [y + 0.02, y + 0.02], color=INK, lw=1.6)
    y += 0.12
    for k, line in enumerate(nl):
        ax.text(0.15, y + k * 9.2 / 72 * 1.38, line, ha="left", va="top", fontsize=9.2, style="italic", color=MUTED)
    y += len(nl) * 9.2 / 72 * 1.38
    for k, line in enumerate(sl):
        ax.text(0.15, y + k * 9.2 / 72 * 1.38, line, ha="left", va="top", fontsize=9.2, style="italic", color=MUTED)
    ax.text(W - 0.15, y + (len(sl) - 1) * 9.2 / 72 * 1.38, B.check_stamp(B.BRAND), ha="right", va="top", fontsize=9.2, color=MUTED)
    fig.savefig(path, dpi=200, facecolor="white"); plt.close(fig)


def split(note):
    i = note.rfind("Source")
    return note[:i].strip(), note[i:].strip()

def register(name, title, units, note, source):
    TEXTS[name] = {"title": title, "units": units, "note": note.replace("Note: ", "", 1), "source": source.split(": ", 1)[1]}

# ---------------------------------------------------------------- Table 1
Cm = {r["key"]: r for r in csv.DictReader(open(ROOT / "raw/imf/composition_change.csv"))}
E = {r["period"]: r for r in csv.DictReader(open(ROOT / "data/east_asia_goods_balances_pct_usgdp.csv"))}
def grp(keys, col):
    g = lambda c: sum(float(Cm[k][c]) for k in keys)
    tot = float(E["2025"][col]) - float(E["2019"][col]); ai, en = g("d_ai_narrow"), g("d_energy")
    return {"ai": ai, "en": en, "else": tot - ai - en, "tot": tot, "n26": float(E["2026 YTD"][col]) - float(E["2025"][col])}
ALL = grp(["EAST_ASIA_11_2019_2025", "MEX_2019_2025"], "EA11 + Mexico"); CH = grp(["CHN_HKG_2019_2025"], "China and Hong Kong")
OT = {k: ALL[k] - CH[k] for k in ALL}
rows = [[lab, fmt(CH[k]), fmt(OT[k]), fmt(ALL[k])] for lab, k in
        [("Data-center goods", "ai"), ("Energy", "en"), ("Everything else", "else"), ("Total", "tot")]]
t1 = "Table 1. Change in Goods Trade Balances of East Asia and Mexico, 2019–25, by Product"
n1 = ("Note: Percentage points of U.S. GDP. Each economy’s goods balance with the whole world, divided by U.S. GDP. Everyone else is "
      "Taiwan, Korea, Japan, Vietnam, Malaysia, Thailand, Singapore, Indonesia, the Philippines and Mexico. Data-center goods are chips, "
      "processors and servers; energy is oil, gas and coal; everything else is the total change minus the two (Taiwan’s product detail "
      f"is from its partners’ reports). The total rose by a further {fmt(ALL['n26'])} percentage point from 2025 to January–August 2026 "
      f"({fmt(CH['n26'])} for China and Hong Kong, +{fmt(OT['n26'])} for everyone else), which cannot yet be split by product. "
      "Components may not sum to totals because of rounding.")
s1 = "Sources: IMF International Trade in Goods; UN Comtrade; BEA; Claude’s calculations."
table_png(OUT / "table1-east-asia.png", t1, ["Percentage points of U.S. GDP", "China and Hong Kong", "Everyone else", "Total"],
          rows, [2.5, 1.6, 1.6, 1.6], note=n1, source=s1, bold_rows=(3,), rule_before=(3,))
register("table1-east-asia.png", t1, "Percentage points of U.S. GDP", n1, s1)

# ---------------------------------------------------------------- Table 2
FR = R["methods"]["frbus"]
FEDS = [("actual", "Actual path"), ("inertial", "Inertial rule"), ("balanced", "Balanced-approach rule"), ("taylor93", "Taylor (1993) rule"), ("firstdiff", "First-difference rule")]
COLS = [("Base", "backward-looking"), ("Base", "forward-looking"), ("Larger wealth effect", "backward-looking"), ("Larger wealth effect", "forward-looking")]
rows = []
for k, lab in FEDS:
    for dl in ("free", "fixed"):
        row = [lab if dl == "free" else "", "Modeled" if dl == "free" else "Fixed"]   # Jason, R6: “Exchange rate modeled/fixed”
        for sn, ex in COLS:
            m = [c for c in FR["combos"] if c["source"] == sn and c["fed"] == k and c["expectations"] == ex and c["dollar"] == dl]
            row.append(fmt(-m[0]["effect"]) if m else "—")
        rows.append(row)
t2 = "Table 2. Effect of the AI Boom on the U.S. Trade Balance in 2026 in FRB/US, by Fed Response, Exchange Rate and Expectations"
n2, s2 = split("Note: January–September 2026, percentage points of GDP. The trade balance with the AI boom (the data-center buildout and the AI stock gain) minus the trade balance without it, so a negative number is a larger deficit. Base: the model’s own wealth effect (about 1 cent per dollar). Larger wealth effect: three times the AI stock gain taken out of household wealth (about 3 cents). Actual path: the Fed does what it did. A rule: the Fed follows that rule, compared with the same rule without the boom. Exchange rate modeled: the model’s exchange rate equation determines the dollar. Exchange rate fixed: the real exchange rate held at its actual path. 75 percent of the data-center investment imported. Source: FRB/US simulations by Claude.")
table_png(OUT / "table2-frbus.png", t2, ["Fed", "Exchange rate", "Backward-looking", "Forward-looking", "Backward-looking", "Forward-looking"],
          rows, [2.0, 0.9, 1.1, 1.1, 1.1, 1.1], note=n2, source=s2, spans=[("Base", 2, 3), ("Larger wealth effect", 4, 5)],
          rule_before=(2, 4, 6, 8))
register("table2-frbus.png", t2, "Percentage points of GDP", n2, s2)

# ---------------------------------------------------------------- Table 3 (values from the docx: the tariff thread's numbers)
T3 = json.load(open(ROOT / "raw" / "table3_tariffs.json"))     # frozen from Jason's R5 by extract_table3.py
assert T3["header"] == ["Fed", "Dollar free, backward-looking", "Dollar free, forward-looking", "Dollar fixed, backward-looking", "Dollar fixed, forward-looking"]
rows = T3["rows"]; note3 = T3["note"].replace("Dollar fixed: the real exchange rate held at its actual path.", "Exchange rate modeled: the model’s exchange rate equation determines the dollar. Exchange rate fixed: the real exchange rate held at its actual path.")
assert "Exchange rate fixed" in note3
n3, s3 = split(note3)
t3 = "Table 3. Effect of the 2025–26 Tariffs on the U.S. Trade Balance in 2026, by Fed Response and Exchange Rate"
table_png(OUT / "table3-tariffs.png", t3, ["Fed", "Backward-looking", "Forward-looking", "Backward-looking", "Forward-looking"],
          rows, [2.3, 1.25, 1.25, 1.25, 1.25], note=n3, source=s3, spans=[("Exchange rate modeled", 1, 2), ("Exchange rate fixed", 3, 4)])
register("table3-tariffs.png", t3, "Percentage points of GDP", n3, s3)

json.dump(TEXTS, open(ROOT / "out" / "chart_text.json", "w"), indent=1, ensure_ascii=False)
print("tables ok", {k: round(v, 2) for k, v in ALL.items()})
