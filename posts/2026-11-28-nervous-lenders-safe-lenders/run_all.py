#!/usr/bin/env python3
"""Rebuild every number, table and figure this package can rebuild, then check them against the post.

    python run_all.py        # build.py, then verify.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def step(args):
    print(f"\n$ python {' '.join(args)}", flush=True)
    return subprocess.call([sys.executable, *args], cwd=ROOT)

if __name__ == "__main__":
    if step(["build.py"]):
        sys.exit("run_all: build.py failed")
    sys.exit(step(["verify.py"]))
