#!/usr/bin/env python3
"""Render every Gerber of out/gerbers to PNG with pygerber for the fabrication-output review (out/gerber_review/)."""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(HERE, "out", "gerbers")
dst = os.path.join(HERE, "out", "gerber_review")
os.makedirs(dst, exist_ok=True)
n = 0
for g in sorted(glob.glob(os.path.join(src, "*.g*"))):
    base = os.path.basename(g)
    if base.lower().endswith(".gbrjob") or "drl_map" in base:
        continue
    out = os.path.join(dst, base + ".png")
    # pygerber 2.4 CLI ("render raster"); the skill text quotes the older "gerber convert png" form
    r = subprocess.run([sys.executable, "-m", "pygerber", "render", "raster", g, "-o", out, "-d", "60", "-t", "infer", "-p", "rgb"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("   pygerber failed for", base, (r.stderr or r.stdout).strip().splitlines()[-1:])
        if "No module named" in (r.stderr or ""):
            sys.exit(1)
        continue
    n += 1
print(f"   {n} Gerber layers rendered to out/gerber_review/")
