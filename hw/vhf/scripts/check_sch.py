#!/usr/bin/env python3
"""Gate 1 + 2: netlist against design_spec.yaml and ERC.  usage: check_sch.py [erc_report.json]"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from tools.kigen import verify
import build_sch
probs = verify.compare_netlist(build_sch.SCH, build_sch.expected_nets())
nets = build_sch.expected_nets()
print(f"netlist vs design_spec.yaml: {len(nets)} nets, {sum(len(v) for v in nets.values())} pins, {len(probs)} differences")
for p in probs:
    print("  ", p)
rep = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "erc.json")
os.makedirs(os.path.dirname(rep), exist_ok=True)
e, w, v = verify.erc(build_sch.SCH, rep)
print(f"ERC: {e} errors, {w} warnings")
for x in v:
    print("  ", x["severity"], x["type"], x["description"], [i["description"] for i in x["items"]])
sys.exit(1 if (probs or e or w) else 0)
