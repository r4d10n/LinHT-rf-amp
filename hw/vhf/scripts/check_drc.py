#!/usr/bin/env python3
"""Gate 3: DRC with schematic parity. usage: check_drc.py [report.json] [-v]"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from tools.kigen import verify
pcb = os.path.join(HERE, "LinHT-rf-amp-vhf.kicad_pcb")
args = [a for a in sys.argv[1:] if not a.startswith("-")]
rep = args[0] if args else os.path.join(HERE, "out", "drc.json")
d = verify.drc(pcb, rep)
ox, oy = 100.0, 100.0
def show(v):
    its = "; ".join(f"{i['description']} @({i['pos']['x'] - ox:.2f},{i['pos']['y'] - oy:.2f})" for i in v.get("items", []))
    return f"  [{v['severity']}] {v['type']}: {v['description']} | {its}"
viol, unc, par = d.get("violations", []), d.get("unconnected_items", []), d.get("schematic_parity", [])
err = [v for v in viol if v["severity"] == "error"]
warn = [v for v in viol if v["severity"] == "warning"]
print(f"DRC: {len(err)} errors, {len(warn)} warnings, {len(unc)} unconnected, {len(par)} parity issues")
cnt = collections.Counter((v["severity"], v["type"]) for v in viol)
for k, n in sorted(cnt.items()):
    print("  ", k, n)
if "-v" in sys.argv:
    for v in viol + unc + par:
        print(show(v))
sys.exit(1 if (err or unc or par) else 0)
