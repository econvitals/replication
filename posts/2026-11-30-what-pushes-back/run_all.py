#!/usr/bin/env python3
"""run_all.py: rebuild every number and figure from the frozen data, then check them against the post."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
for s in ("rebuild.py", "figures.py", "verify.py"):
    r = subprocess.run([sys.executable, str(ROOT / s)], capture_output=s == "rebuild.py", text=True)
    if r.returncode: sys.exit(r.returncode)
