"""AI Monitor (econvitals.org/tools/ai-monitor/): rebuilds the Econvitals calculations on the page from public data.

The page shows mostly publishers' own series; what Econvitals computes itself is rebuilt here, one section per
module in this folder, each sharing no code with Econvitals' builders:

    markets.py       seven AI companies against the rest of the market; the value of U.S. stocks relative to GDP;
                     the five largest spenders' cash left after capital spending and their share of business investment
    productivity.py  output per hour since 2019 Q4 against 2007 Q4-2019 Q4; total factor productivity rates; the
                     scatter of productivity growth by industry against AI exposure; technology investment as a
                     share of GDP (Investment and trade)
    industries.py    the three industry figures from Jason Furman's post on AI and jobs, as the Jobs tab draws them
    claims.py        California unemployment claims by exposure to AI (the California Policy Lab's tracker), as the
                     Jobs tab's Other sub-tab draws them
    survey.py        unemployment by AI-exposure fifth and recent graduates' unemployment and employment rates
                     (household survey microdata from IPUMS: run by hand, see README)

    python replicate.py                  every section that can run unattended
    python replicate.py markets          only these sections (survey: python survey.py --pull | --microdata <folder>)

Each module has build(out: Path) and writes its CSVs into output/. check.json is assembled from the sections'
check-<name>.json by merge_checks.py. See README.md."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECTIONS = ["markets", "productivity", "industries", "claims", "survey"]
BY_HAND = {"survey"}          # needs IPUMS microdata each user requests with their own key


def run(names):
    out = HERE / "output"
    out.mkdir(exist_ok=True)
    sys.path.insert(0, str(HERE.parent.parent))      # the repository root, for common/
    sys.path.insert(0, str(HERE))
    failed = []
    for name in names:
        f = HERE / f"{name}.py"
        if not f.exists():
            print(f"[{name}] not present, skipped")
            continue
        spec = importlib.util.spec_from_file_location(f"aim_{name}", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        try:
            mod.build(out)
            print(f"[{name}] done")
        except Exception as e:                        # one section failing never stops the others
            print(f"[{name}] FAILED: {e}")
            failed.append(name)
    return failed


if __name__ == "__main__":
    ask = sys.argv[1:] or [s for s in SECTIONS if s not in BY_HAND]
    sys.exit(1 if run(ask) else 0)
