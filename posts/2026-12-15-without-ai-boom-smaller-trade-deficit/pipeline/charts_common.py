"""Shared chart helpers for charts_late.py (same look and footer handling as charts.py)."""
import sys, textwrap
from pathlib import Path
sys.path.insert(0, str(Path.home() / "Code/blogwright/Lib"))
import blogcharts as bc
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "charts"
C = bc.C
BLUE, ORANGE, RED, GRAY, GOLD = C["primary"], C["secondary"], C["highlight"], C["gray"], C["gold"]
TEAL = C.get("teal", "#0C4E54"); PURPLE = C.get("accent_purple", "#7E5BA6")

def finish(fig, ax, name, title, units, note, source, tick_lines=1):
    footer = (f"Note: {note} " if note else "") + f"Source: {source}"
    lines = textwrap.wrap(footer, width=118)
    bc.furnish(fig, ax, title, units, "\n".join(lines), datestamp=" ")
    fig.subplots_adjust(bottom=0.065 + 0.028 * len(lines) + 0.042 * tick_lines)
    bc.save(fig, OUT / f"{name}.png")
    return {"title": title, "units": units, "note": note, "source": source}

def two_panel():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.5))
    fig.subplots_adjust(left=0.085, right=0.965, top=0.74, bottom=0.2, wspace=0.28)
    for ax in axes:
        ax.grid(axis="y", color=C.get("gridline", "#E3E1DB"), linewidth=0.8, zorder=0); ax.set_axisbelow(True)
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    return fig, axes

def pct_axis(ax, dec=0):
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:.{dec}f}".replace("-", "−")))
