"""Figure 1 (nonfarm business labor productivity growth by business cycle, peak to peak) and the 1995-2005 speedup,
from the BLS output-per-hour index (series PRS85006093, quarterly, 2017 = 100), frozen in data/."""
import json
from datetime import date
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "output"
PEAKS = ["1948Q4", "1953Q3", "1957Q3", "1960Q2", "1970Q1", "1973Q4", "1980Q1", "1990Q3", "2001Q1", "2007Q4", "2019Q4"]  # NBER


def qd(q):
    return date(int(q[:4]), (int(q[-1]) - 1) * 3 + 1, 1)


def main():
    raw = json.loads((HERE.parent / "data" / "bls_prs85006093_nonfarm_output_per_hour.json").read_text())
    L = {date.fromisoformat(k): v for k, v in raw.items()}
    first, latest = min(L), max(L)
    def ann(a, b):
        n = (b.year - a.year) * 4 + (b.month - a.month) // 3
        return ((L[b] / L[a]) ** (4 / n) - 1) * 100
    nums, rows = {}, []
    spans = [(PEAKS[i], PEAKS[i + 1]) for i in range(len(PEAKS) - 1)] + [(PEAKS[-1], None)]
    for a, b in spans:
        bd = qd(b) if b else latest
        v = ann(qd(a), bd)
        key = f"prod_cycle_{a[:4]}_{bd.year}"
        nums[key] = round(v, 4); rows.append((a, b or f"{bd.year}Q{(bd.month - 1) // 3 + 1}", v))
    nums["prod_longrun_avg"] = round(ann(first, latest), 4)
    nums["prod_1995q4_2005q4"] = round(ann(qd("1995Q4"), qd("2005Q4")), 4)
    nums["prod_1960q2_1973q4"] = round(ann(qd("1960Q2"), qd("1973Q4")), 4)
    with open(OUT / "figure1_productivity_by_cycle.csv", "w") as f:
        f.write("peak,next_peak_or_latest,annual_growth_pct\n")
        for a, b, v in rows:
            f.write(f"{a},{b},{v:.3f}\n")
    return nums


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
