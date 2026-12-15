"""Rebuild every number in the post from the frozen inputs, then check them against the post.
    python run_all.py
Standard library only (Python 3.10+). No network, no keys."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
for step in ("code/ranges.py", "code/compute.py", "verify.py"):
    print(f"== {step}", flush=True)
    r = subprocess.run([sys.executable, str(ROOT / step)], cwd=ROOT)
    if r.returncode:
        sys.exit(r.returncode)
