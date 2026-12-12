#!/usr/bin/env python3
"""Summarise the ERC / DRC reports written by build.sh and fail on anything that is not individually justified."""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
N = "LinHT-rf-amp-uhf"

# DRC warnings that are accepted, with the reason (everything else fails the build)
JUSTIFIED = {
    "copper_edge_clearance": "edge-launch SMA lands of J2 / J3 (stock footprint) reach the board edge by design: "
                             "5 pads per connector (centre pin + 2 ground legs on top and bottom)",
}

erc = json.load(open(os.path.join(HERE, "out", N + "-erc.json")))
ev = [v for s in erc.get("sheets", []) for v in s.get("violations", [])]
ne = sum(v["severity"] == "error" for v in ev)
nw = sum(v["severity"] == "warning" for v in ev)
print(f"ERC: {ne} errors, {nw} warnings")
for v in ev:
    print("   ", v["severity"], v["type"], v["description"])

drc = json.load(open(os.path.join(HERE, "out", N + "-drc.json")))
viol = drc.get("violations", [])
errs = [v for v in viol if v["severity"] == "error"]
warn = [v for v in viol if v["severity"] == "warning"]
unc = drc.get("unconnected_items", [])
par = drc.get("schematic_parity", [])
print(f"DRC: {len(errs)} errors, {len(warn)} warnings, {len(unc)} unconnected items, {len(par)} schematic parity issues")
bad = 0
for t, n in collections.Counter(v["type"] for v in warn).items():
    if t in JUSTIFIED:
        items = sorted({i["description"] for v in warn if v["type"] == t for i in v["items"] if "Pad" in i["description"]})
        print(f"    {n} x {t}: justified - {JUSTIFIED[t]}")
        for i in items:
            print("        ", i)
        if not all(any(("J2" in i["description"] or "J3" in i["description"]) for i in v["items"]) for v in warn if v["type"] == t):
            print("        NOT all on J2 / J3!")
            bad += 1
    else:
        print(f"    {n} x {t}: NOT justified")
        bad += n
for v in errs:
    print("    ERROR", v["type"], v["description"], [i["description"] for i in v["items"]])
ok = ne == 0 and nw == 0 and not errs and not unc and not par and bad == 0
print("reports:", "OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
