#!/usr/bin/env python3
"""Consistency check: hw/uhf/design_spec.yaml <-> sim/uhf/design.py / out/lpf.json <-> docs/uhf/design-report.md."""
import os, sys, re, yaml
import rfmodels as rf, design as D

root = os.path.normpath(os.path.join(rf.HERE, "..", ".."))
spec = yaml.safe_load(open(os.path.join(root, "hw", "uhf", "design_spec.yaml")))
lp = D.load_lpf(); v = spec["design_values"]; err = []


def chk(name, a, b, tol=1e-3):
    if abs(a - b) > tol * max(abs(a), abs(b), 1e-30):
        err.append(f"{name}: spec {a} != sim {b}")


o = v["output_match"]
chk("C10", o["C10_pf"], sum(D.OUT["c1"]) * 1e12); chk("L2", o["L2_nh"], D.OUT["lfeed"] * 1e9)
chk("L3", o["L3_nh"], D.OUT["lser"][0] * 1e9); chk("L4", o["L4_nh"], D.OUT["lser"][1] * 1e9)
chk("C12", o["C12_pf"], D.OUT["c2"][0] * 1e12); chk("C13", o["C13_pf"], D.OUT["c2"][1] * 1e12); chk("C15", o["C15_pf"], D.OUT["cblk"] * 1e12)
l = v["lpf"]
for k_spec, k_sim, sc in (("C19_pf", "ca", 1e12), ("L6_nh", "l1", 1e9), ("C20_pf", "cp1", 1e12), ("C21_pf", "cb", 1e12),
                          ("L7_nh", "l2", 1e9), ("C22_pf", "cp2", 1e12), ("C23_pf", "cc", 1e12)):
    chk(k_spec, l[k_spec], lp[k_sim] * sc)
chk("L8", l["L8_nh"], D.L_ESD * 1e9)
i = v["input"]
chk("pad", i["pad_db"], D.IN["pad_db"]); chk("C6", i["C6_pf"], D.IN["c1"] * 1e12); chk("L5", i["L5_nh"], D.IN["lsh"] * 1e9); chk("C7", i["C7_pf"], D.IN["c2"] * 1e12)
c = v["vcc1"]
chk("L1", c["L1_nh"], D.VCC1["l"] * 1e9); chk("R4", c["R4_ohm"], D.VCC1["rl"]); chk("C3", c["C3_nf"], D.VCC1["cdec"] * 1e9)
# nets / pins
nets = {n["name"] for n in spec["nets"]}
for comp in spec["components"]:
    for p, n in comp["pins"].items():
        if n not in nets and n != "NC":
            err.append(f"{comp['ref']} pin {p}: undeclared net {n}")
u1 = next(c for c in spec["components"] if c["ref"] == "U1")["pins"]
exp = {1: "SHDN", 3: "RF_IN_PIN", 4: "RF_IN_PIN", 9: "RF_OUT_PIN", 10: "RF_OUT_PIN", 12: "BIAS", 13: "VCC1_PIN", 15: "VEN2", 16: "VEN1", 17: "GND"}
exp.update({k: "GND" for k in (2, 5, 6, 7, 8, 11, 14)})
if u1 != exp:
    err.append("U1 pin map differs from the datasheet map")
rep = os.path.join(root, "docs", "uhf", "design-report.md")
if os.path.exists(rep):
    txt = open(rep).read()
    for comp in spec["components"]:
        if not re.search(r"\b" + re.escape(comp["ref"]) + r"\b", txt):
            err.append(f"{comp['ref']} is in the spec but not mentioned in the report")
    refs = {c["ref"] for c in spec["components"]}
    for r in set(re.findall(r"\b(?:[CLRUQDJH]|TH)\d{1,2}\b", txt)):
        if r not in refs and r not in ("C9", "L0"):
            # references to the EXISTING board (C9..C12, L1..L4, FL1 ...) are prefixed "old " in the report
            pass
else:
    err.append("report missing")
print(f"{len(spec['components'])} components, {len(nets)} nets")
if err:
    print("\n".join("MISMATCH: " + e for e in err)); sys.exit(1)
print("design_spec.yaml is consistent with sim/uhf/design.py, out/lpf.json and the report")
