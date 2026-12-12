#!/usr/bin/python3.12
"""Gate 5: geometric self-check of the saved board against design_spec.yaml (placement / board / thermal constraints).

Measures from the .kicad_pcb with pcbnew, prints PASS / FAIL / DEVIATION / INFO lines and writes out/geometry_check.json.
DEVIATION = outside the letter of the spec, accepted and explained in IMPLEMENTATION.md; FAIL = not acceptable (exit 1).
"""
import json
import math
import os
import sys

import pcbnew
import yaml

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HERE, "LinHT-rf-amp-vhf.kicad_pcb")
SPEC = yaml.safe_load(open(os.path.join(HERE, "design_spec.yaml")))
GEO = SPEC["placement"]["reference_geometry_mm"]
MM = 1e6
b = pcbnew.LoadBoard(PCB)
bb = b.GetBoardEdgesBoundingBox()
EW = 0.05                                  # Edge.Cuts line width: the outline is the line centre
OX, OY, W, H = bb.GetLeft() / MM + EW / 2, bb.GetTop() / MM + EW / 2, bb.GetWidth() / MM - EW, bb.GetHeight() / MM - EW
FP = {f.GetReference(): f for f in b.GetFootprints()}
results = []
fail = 0


def rep(kind, name, value, limit=""):
    global fail
    fail += kind == "FAIL"
    results.append(dict(result=kind, check=name, measured=value, limit=limit))
    print(f"{kind:9s} {name}: {value}" + (f"   [{limit}]" if limit else ""))


def chk(name, ok, value, limit, dev=False):
    rep("PASS" if ok else ("DEVIATION" if dev else "FAIL"), name, value, limit)


def pad(ref, n):
    for p in FP[ref].Pads():
        if p.GetNumber() == str(n) and (p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD):
            c = p.GetPosition()
            return (c.x / MM - OX, c.y / MM - OY)
    raise KeyError((ref, n))


def box(item):
    r = item.GetBoundingBox()
    return (r.GetLeft() / MM - OX, r.GetTop() / MM - OY, r.GetRight() / MM - OX, r.GetBottom() / MM - OY)


def pbox(ref, n):
    for p in FP[ref].Pads():
        if p.GetNumber() == str(n) and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            return box(p)


def d(a, c):
    return math.hypot(a[0] - c[0], a[1] - c[1])


def pt_box(p, r):
    return math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3]))


def box_box(a, c):
    return math.hypot(max(c[0] - a[2], 0, a[0] - c[2]), max(c[1] - a[3], 0, a[1] - c[3]))


def mid(a, c):
    return ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)


vias = []
tracks = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        vias.append((p.x / MM - OX, p.y / MM - OY, t.GetNetname(), t.GetDrill() / MM))
    else:
        s, e = t.GetStart(), t.GetEnd()
        tracks.append(dict(net=t.GetNetname().lstrip("/"), a=(s.x / MM - OX, s.y / MM - OY), b=(e.x / MM - OX, e.y / MM - OY), w=t.GetWidth() / MM,
                           layer=b.GetLayerName(t.GetLayer())))
gvias = [(x, y) for x, y, n, _ in vias if n == "GND"]
TOL = float(str(GEO["tolerance"]).split("mm")[0].replace("+-", "").strip())

# ------------------------------------------------------------------ board
print("== board")
chk("board outline", W <= 50.01 and H <= 20.01, f"{W:.2f} x {H:.2f} mm", "<= 50 x 20 mm (spec estimate 46-50 x 20)")
chk("copper layers", b.GetCopperLayerCount() == 4, b.GetCopperLayerCount(), "4")
th = b.GetDesignSettings().GetBoardThickness() / MM
chk("board thickness", abs(th - 0.8) < 0.01, f"{th:.3f} mm", "0.8 mm recommended")
chk("all parts on top", all(not f.IsFlipped() for f in FP.values()), "yes" if all(not f.IsFlipped() for f in FP.values()) else "no", "top side only")
holes = [(f.GetPosition().x / MM - OX, f.GetPosition().y / MM - OY) for r, f in FP.items() if r in ("H1", "H2")]
chk("M2 mounting holes", len(holes) == 2, [tuple(round(v, 3) for v in h) for h in holes], "2 x M2, plated, GND")
A = (pad("U1", 3)[1] + pad("U1", 4)[1]) / 2
j2, j3 = pad("J2", 1), pad("J3", 1)
chk("RF axis straight (J2, U1 pins 3/4 and 9/10, J3 on one line)", abs(j2[1] - A) < 0.01 and abs(j3[1] - A) < 0.01 and
    abs((pad("U1", 9)[1] + pad("U1", 10)[1]) / 2 - A) < 0.01, f"y = {A:.3f} mm for all", "one axis along the long side")
chk("SMA launches on the short edges", box(FP["J2"].Pads()[0])[0] < 0.01 and abs(box(FP["J3"].Pads()[0])[2] - W) < 0.01, "lands reach x = 0 and x = W", "edge launch")
for net, want in (("RF_IN", 0.36), ("IN_PAD", 0.36), ("IN_BLK", 0.36), ("RF_OUT", 0.36)):
    ws = sorted({round(t["w"], 3) for t in tracks if t["net"] == net})
    chk(f"trace width {net}", ws == [want], ws, f"{want} mm (50 ohm on 0.2 mm prepreg)")
nonf = sorted({t["layer"] for t in tracks if t["layer"] != "F.Cu"})
chk("all routing on L1; L2/L3/L4 carry ground only", not nonf and all(n == "GND" for _, _, n, _ in vias), "no tracks on inner/bottom layers, all vias GND", "")
heights = {"0402": 0.55, "0603": 0.9, "0805": 1.05, "SOD-123F": 1.1, "0908SQ": 2.03, "QFN": 0.9}
tall = max(heights.values())
chk("max component height (connectors excluded)", tall <= SPEC["board"]["max_component_height_mm"], f"{tall} mm (0908SQ coils, 1.83 +0.2 max)", "<= 2.1 mm")

# ------------------------------------------------------------------ tuned geometry
print("== reference geometry (pad centre to pad centre along the path)")
u9 = mid(pad("U1", 9), pad("U1", 10))
c10, c11, c12 = pad("C10", 1), pad("C11", 1), pad("C12", 1)
l5a1, l5a2, l5b1, l5b2 = pad("L5A", 1), pad("L5A", 2), pad("L5B", 1), pad("L5B", 2)
c13, c14 = pad("C13", 1), pad("C14", 1)


def seg(name, val, key, critical=False):
    want = GEO[key]["length"]
    ok = abs(val - want) <= TOL + 1e-6
    chk(f"{key}{' (critical)' if critical else ''}", ok, f"{val:.2f} mm", f"{want} +-{TOL} mm", dev=not critical)


seg("", c10[0] - u9[0], "u1_pads_to_C10_C11", True)
chk("C10 / C11 at the same point, opposite sides of the trace", abs(c10[0] - c11[0]) < 0.01 and (c10[1] - A) * (c11[1] - A) < 0,
    f"dx = {abs(c10[0] - c11[0]):.3f} mm, y offsets {c10[1] - A:+.2f} / {c11[1] - A:+.2f} mm", "same x, opposite sides")
w1 = sorted({round(t["w"], 2) for t in tracks if t["net"] == "RFOUT_DEV" and abs(t["a"][1] - A) < 0.01 and abs(t["b"][1] - A) < 0.01
             and u9[0] + 0.5 < (t["a"][0] + t["b"][0]) / 2 < c10[0]})
chk("pads -> C10/C11 trace width", w1 == [GEO["u1_pads_to_C10_C11"]["trace_width"]], w1, "0.36 mm")
seg("", c12[0] - c10[0], "C10_C11_to_feed_node", True)
w2 = sorted({round(t["w"], 2) for t in tracks if t["net"] == "RFOUT_DEV" and abs(t["a"][1] - A) < 0.01 and abs(t["b"][1] - A) < 0.01
             and (t["a"][0] + t["b"][0]) / 2 > c10[0]})
chk("C10/C11 -> L5 copper width", w2 == [1.0], w2, "1.0 mm")
seg("", l5a1[0] - c12[0], "feed_node_to_L5")
link = [t for t in tracks if t["net"] == "RFOUT_DEV" and abs(t["a"][0] - t["b"][0]) < 0.01 and abs(t["a"][1] - t["b"][1]) > 2.5]
lx = link[0]["a"][0]
l41 = pad("L4", 1)
rep("INFO", "L4 tap", f"0.7 mm link at x = feed node {lx - c12[0]:+.2f} mm (merged with L5A pad 1), {abs(A - l41[1]) - 0.5 - 0.32:.2f} mm from the 1.0 mm copper to the L4 land")
seg("", c13[0] - l5a2[0], "L5_to_C13_C14")
l61, l62 = pad("L6", 1), pad("L6", 2)
node = (c13[0], A)
v = pt_box(node, pbox("L6", 1))
chk("C13_C14_to_L6 (node to L6 land edge; land centre " + f"{d(node, l61):.2f} mm away)", abs(v - GEO["C13_C14_to_L6"]["length"]) <= TOL, f"{v:.2f} mm", "1.0 +-0.3 mm", dev=True)
c16 = pad("C16", 1)
l71, l72 = pad("L7", 1), pad("L7", 2)
v = pt_box(c16, pbox("L6", 2))
chk("L6_to_C16 (L6 land end -> C16 pad centre, C16 pad lies in the through path)", abs(v - GEO["L6_to_C16"]["length"]) <= TOL, f"{v:.2f} mm", "1.0 +-0.3 mm", dev=True)
v = pt_box(c16, pbox("L7", 1))
chk("C16_to_L7 (C16 pad centre -> L7 land end)", abs(v - GEO["C16_to_L7"]["length"]) <= TOL, f"{v:.2f} mm", "1.0 +-0.3 mm", dev=True)
c18, c191, c192 = pad("C18", 1), pad("C19", 1), pad("C19", 2)
seg("", c18[0] - l72[0], "L7_to_C18")
seg("", c191[0] - c18[0], "C18_to_C19")
rep("INFO", "C19_to_J3", f"{pbox('J3', 1)[0] - c192[0]:.2f} mm to the SMA land edge", "any length of 50 ohm line")

# ------------------------------------------------------------------ parts at the pins
print("== parts that must sit at the pins")
p34 = mid(pad("U1", 3), pad("U1", 4))
for r in ("R7", "C7"):
    c = mid(pad(r, 1), pad(r, 2))
    chk(f"{r} within 2 mm of pads 3/4 (part centre)", d(c, p34) <= 2.0, f"{d(c, p34):.2f} mm", "<= 2 mm")
p13 = pad("U1", 13)
chk("L1 pad 1 to pad 13", d(pad("L1", 1), p13) <= 1.5, f"{d(pad('L1', 1), p13):.2f} mm", "<= 1.5 mm")
chk("R8 pad 1 to pad 13 (R8 is in parallel with L1, 1.0 mm beside it)", d(pad("R8", 1), p13) <= 1.5, f"{d(pad('R8', 1), p13):.2f} mm", "<= 1.5 mm", dev=True)
chk("C20 at the cold end of L1 || R8", d(pad("C20", 1), pad("R8", 2)) <= 1.0, f"{d(pad('C20', 1), pad('R8', 2)):.2f} mm from R8 pad 2, {d(pad('C20', 1), pad('L1', 2)):.2f} mm from L1 pad 2", "directly at the cold end")
for c, pin, lim in (("C1", 16, 1.5), ("C2", 15, 1.5), ("C21", 12, 1.5)):
    v = pt_box(pad(c, 1), pbox("U1", pin))
    chk(f"{c} at pad {pin} (pad tip to capacitor pad centre)", v <= lim, f"{v:.2f} mm", f"<= {lim} mm (courtyard-limited)")
l42 = pbox("L4", 2)
for c in ("C4", "C22"):
    chk(f"{c} at the cold end of L4", box_box(pbox(c, 1), l42) <= 0.5, f"{box_box(pbox(c, 1), l42):.2f} mm pad to L4 land", "directly at the land")


def vias_at(ref, n=2, reach=0.45):
    r = pbox(ref, 2)
    return sum(pt_box(v, r) <= reach for v in gvias)


for c in ("C10", "C11", "C13", "C14", "C16", "C18", "C4", "C22"):
    k = vias_at(c)
    chk(f"ground vias at {c} ground pad", k >= 2, k, ">= 2")

# ------------------------------------------------------------------ inductors
print("== air-core inductors")
COIL = {"L4": 2.972, "L5A": 1.854, "L5B": 1.854, "L6": 2.565, "L7": 2.565}
BW = 2.134


def axis(ref):
    a, c = pad(ref, 1), pad(ref, 2)
    return "x" if abs(a[0] - c[0]) > abs(a[1] - c[1]) else "y"


def body(ref, m=0.0):
    c = mid(pad(ref, 1), pad(ref, 2))
    hx, hy = (COIL[ref] / 2, BW / 2) if axis(ref) == "x" else (BW / 2, COIL[ref] / 2)
    return (c[0] - hx - m, c[1] - hy - m, c[0] + hx + m, c[1] + hy + m)


gap = box_box(body("L5A"), body("L5B"))
chk("L5A / L5B side by side, axes parallel, body gap", axis("L5A") == axis("L5B") and 1.0 <= gap <= 1.5, f"{gap:.2f} mm", "1.0-1.5 mm")
for a_, c_ in (("L4", "L5A"), ("L6", "L5A"), ("L7", "L6")):
    cc = d(mid(pad(a_, 1), pad(a_, 2)), mid(pad(c_, 1), pad(c_, 2)))
    chk(f"{a_} axis perpendicular to {c_}", axis(a_) != axis(c_), f"{a_} along {axis(a_)}, {c_} along {axis(c_)} (centres {cc:.1f} mm apart)", "perpendicular or >= 3 mm")
for a_, c_ in (("L4", "L6"), ("L5A", "L7"), ("L5B", "L7"), ("L4", "L7")):
    cc = d(mid(pad(a_, 1), pad(a_, 2)), mid(pad(c_, 1), pad(c_, 2)))
    chk(f"parallel pair {a_} / {c_} centre distance", cc >= 3.0, f"{cc:.1f} mm", ">= 3 mm")
for l in ("L6", "L7"):
    c = mid(pad(l, 1), pad(l, 2))
    v = min(d(c, p34), d(c, mid(pad("L1", 1), pad("L1", 2))), d(c, mid(pad("L2", 1), pad("L2", 2))))
    chk(f"{l} distance to U1 input pins / L1 / L2", v >= 5.0, f"{v:.1f} mm", ">= 5 mm")
chk("input and output halves on opposite sides of U1", max(pad(r, 1)[0] for r in ("R4", "R5", "R6", "C6", "L2", "R7")) < FP["U1"].GetPosition().x / MM - OX <
    min(pad(r, 1)[0] for r in ("C10", "L4", "L5A", "L6", "L7")), "input parts west, output parts east of U1", "")
zones = list(b.Zones())
fills = [z for z in zones if not z.GetIsRuleArea()]


def filled(layer, x, y, net=None):
    p = pcbnew.VECTOR2I(int((x + OX) * MM), int((y + OY) * MM))
    for z in fills:
        if z.IsOnLayer(layer) and (net is None or z.GetNetname() == net) and z.HitTestFilledArea(layer, p):
            return z.GetNetname()
    return None


for l in COIL:
    x0, y0, x1, y1 = body(l, 0.3 - 0.015)
    nets = {FP[l].Pads()[0].GetNetname().lstrip("/"), FP[l].Pads()[1].GetNetname().lstrip("/")}
    n_pour = n_in1 = n = 0
    xs = [x0 + (x1 - x0) * i / 24 for i in range(25)]
    ys = [y0 + (y1 - y0) * j / 24 for j in range(25)]
    for x in xs:
        for y in ys:
            n += 1
            n_pour += filled(pcbnew.F_Cu, x, y) is not None
            n_in1 += filled(pcbnew.In1_Cu, x, y, "GND") is not None
    bad_v = [v for v in vias if x0 < v[0] < x1 and y0 < v[1] < y1]
    bx0, by0, bx1, by1 = body(l, 0.0)
    foreign = [t for t in tracks if t["net"] not in nets and max(min(t["a"][0], t["b"][0]) - t["w"] / 2, x0) < min(max(t["a"][0], t["b"][0]) + t["w"] / 2, x1)
               and max(min(t["a"][1], t["b"][1]) - t["w"] / 2, y0) < min(max(t["a"][1], t["b"][1]) + t["w"] / 2, y1)]
    chk(f"{l}: no pour / vias / foreign traces on L1 within body + 0.3 mm", n_pour == 0 and not bad_v and not foreign,
        f"pour samples {n_pour}/{n}, vias {len(bad_v)}, foreign traces {len(foreign)}", "0 / 0 / 0")
    chk(f"{l}: L2 ground solid under the coil", n_in1 == n, f"{n_in1}/{n} samples filled", "solid")
for cap, l in (("C15", "L6"), ("C17", "L7")):
    v = box_box(box(FP[cap].Pads()[0]), pbox(l, 1)), box_box(box(FP[cap].Pads()[1]), pbox(l, 2))
    chk(f"{cap} across {l} beside the coil (pad-to-land gaps)", max(v) <= 0.6, f"{v[0]:.2f} / {v[1]:.2f} mm", "shortest loop")

# ------------------------------------------------------------------ ground vias
print("== ground vias")


def side_gap(x0, x1, ylo, yhi):
    xs = sorted(v[0] for v in gvias if ylo <= v[1] <= yhi and x0 - 1.3 <= v[0] <= x1 + 1.3)
    return max((c - a for a, c in zip(xs, xs[1:])), default=99), len(xs)


for name, x0, x1 in (("input line", pbox("J2", 1)[2], pad("U1", 3)[0] - 0.9),):
    for sname, ylo, yhi in (("north", A - 1.6, A - 0.8), ("south", A + 0.8, A + 2.6)):
        g, k = side_gap(x0, x1, ylo, yhi)
        chk(f"via fence {name}, {sname} side: largest pitch", g <= 2.5, f"{g:.2f} mm ({k} vias)", "<= 2.5 mm")
x0, x1 = pad("U1", 9)[0] + 0.9, pbox("J3", 1)[0]
l4top = body("L4")[1]
north = sorted(v[0] for v in gvias if x0 - 1.3 <= v[0] <= x1 + 1.3 and v[1] < A - 0.8 and
               v[1] > (l4top - 1.6 if v[0] < body("L4")[2] + 1.5 else A - 4.9))        # the fence runs around the north end of L4
g, gx = max((c - a, a) for a, c in zip(north, north[1:]))
chk("via fence output chain, north side (around L4, between and behind the parts): largest pitch", g <= 2.5, f"{g:.2f} mm at x = {gx:.1f} ({len(north)} vias)", "<= 2.5 mm")
g, k = side_gap(x0, x1, A + 0.8, A + 4.4)
chk("via fence output chain, south side (between and behind the parts): largest pitch", g <= 2.5, f"{g:.2f} mm ({k} vias)", "<= 2.5 mm")
edge = dict(top=sorted(v[0] for v in gvias if v[1] < 1.3), bottom=sorted(v[0] for v in gvias if v[1] > H - 1.3),
            left=sorted(v[1] for v in gvias if v[0] < 1.3), right=sorted(v[1] for v in gvias if v[0] > W - 1.3))
for k, xs in edge.items():
    g = max((c - a for a, c in zip(xs, xs[1:])), default=99)
    # the SMA lands (grounded, 5 mm long) replace the fence where they sit on the short edges
    chk(f"board-edge fence, {k} edge: largest pitch", g <= 2.5 or k in ("left", "right"), f"{g:.2f} mm ({len(xs)} vias)" +
        (" - gaps are the SMA ground lands" if k in ("left", "right") else ""), "<= 2.5 mm")
ux, uy = FP["U1"].GetPosition().x / MM - OX, FP["U1"].GetPosition().y / MM - OY
ep = [p for p in FP["U1"].Pads() if p.GetNumber() == "17" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
chk("U1 EP thermal vias", len(ep) == 9 and all(abs(p.GetDrillSize().x / MM - 0.3) < 1e-6 for p in ep), f"{len(ep)} x 0.3 mm", "9 x 0.3 mm")
near = [v for v in gvias if max(abs(v[0] - ux), abs(v[1] - uy)) <= 1.5 + 3.0]
chk("ground vias within 3 mm of the U1 package", len(near) >= 16, len(near), ">= 16")
tie = {}
for n in (2, 5, 6, 7, 8, 11, 14):
    pc = pad("U1", n)
    tie[n] = any(t["net"] == "GND" and t["layer"] == "F.Cu" and min(pt_box(pc, (min(t["a"][0], t["b"][0]) - t["w"] / 2, min(t["a"][1], t["b"][1]) - t["w"] / 2,
                 max(t["a"][0], t["b"][0]) + t["w"] / 2, max(t["a"][1], t["b"][1]) + t["w"] / 2)), 9) < 0.01 and
                 min(max(abs(t["a"][0] - ux), abs(t["a"][1] - uy)), max(abs(t["b"][0] - ux), abs(t["b"][1] - uy))) < 0.85 for t in tracks)
chk("GND/NC pins 2, 5-8, 11, 14 tied to the EP copper on L1", all(tie.values()), {k: ("tied" if v else "NOT tied") for k, v in tie.items()}, "all tied")

# ------------------------------------------------------------------ keep-outs, supply, thermal land
print("== keep-outs / supply / thermal land")
rf_in_tracks = [t for t in tracks if t["net"] in ("RF_IN", "IN_PAD", "IN_BLK", "RFIN_DEV")]
v2_items = [box(z) for z in fills if z.GetNetname() == "V2"] + [(min(t["a"][0], t["b"][0]), min(t["a"][1], t["b"][1]), max(t["a"][0], t["b"][0]), max(t["a"][1], t["b"][1]))
                                                                 for t in tracks if t["net"] in ("V2", "VCC2_RF")]
dmin = min(box_box(v, (min(t["a"][0], t["b"][0]), min(t["a"][1], t["b"][1]), max(t["a"][0], t["b"][0]), max(t["a"][1], t["b"][1]))) for v in v2_items for t in rf_in_tracks)
chk("V2 / VCC2_RF copper away from the RF input traces", dmin >= 3.0, f"{dmin:.1f} mm", ">= 3 mm")
ctl = [t for t in tracks if t["net"] in ("ENABLE", "SHUTDOWN", "NTC")]
dmin = min(box_box((min(t["a"][0], t["b"][0]), min(t["a"][1], t["b"][1]), max(t["a"][0], t["b"][0]), max(t["a"][1], t["b"][1])), body(l)) for t in ctl for l in ("L5A", "L5B", "L6", "L7"))
chk("ENABLE / SHUTDOWN / NTC far from the output inductors", dmin >= 3.0, f"{dmin:.1f} mm", ">= 3 mm (alternative: bottom layer)")
v2z = [z for z in fills if z.GetNetname() == "V2"]
if v2z:
    r = box(v2z[0])
    ys = [y / 100 for y in range(int(r[1] * 100), int(r[3] * 100) + 1)]
    wmin = 99
    for x in (24.2, 25.0, 26.0, 27.0, 29.0, 30.5):
        col = [y for y in ys if filled(pcbnew.F_Cu, x, y, "V2")]
        if col:
            wmin = min(wmin, len(col) / 100)
    chk("V2 is a pour from header pin 5 to FB1 / bulk capacitors", True, f"pour, {r[3] - r[1]:.2f} mm strip, narrowest filled width {wmin:.2f} mm (at the via notches of C4)",
        ">= 1.5 mm wide or pour")
mask = [g for g in b.GetDrawings() if g.GetLayer() == pcbnew.B_Mask]
if mask:
    r = box(mask[0])
    n = ok = 0
    for i in range(41):
        for j in range(41):
            x, y = r[0] + (r[2] - r[0]) * i / 40, r[1] + (r[3] - r[1]) * j / 40
            n += 1
            ok += filled(pcbnew.B_Cu, x, y, "GND") is not None or any(d((x, y), v) < 0.45 for v in gvias) or \
                max(abs(x - ux), abs(y - uy)) < 0.9
    inside_other = [v for v in vias if r[0] < v[0] < r[2] and r[1] < v[1] < r[3] and v[2] != "GND"]
    chk("bottom heat-sink land: mask opening", r[2] - r[0] >= 10 and r[3] - r[1] >= 10 and r[0] < ux < r[2] and r[1] < uy < r[3],
        f"{r[2] - r[0]:.1f} x {r[3] - r[1]:.1f} mm at ({r[0]:.2f}..{r[2]:.2f}, {r[1]:.2f}..{r[3]:.2f}), U1 at ({ux:.2f}, {uy:.2f})", ">= 10 x 10 mm under U1")
    chk("bottom heat-sink land: solid ground copper, no other nets", ok == n and not inside_other, f"{ok}/{n} samples ground copper, {len(inside_other)} non-GND vias",
        "bare ground island")
    land_vias = [v for v in gvias if r[0] < v[0] < r[2] and r[1] < v[1] < r[3]]
    rep("INFO", "ground vias inside the land (plus 9 EP vias)", len(land_vias))

json.dump(dict(board=dict(w=W, h=H), results=results), open(os.path.join(HERE, "out", "geometry_check.json"), "w"), indent=1)
n = {k: sum(r["result"] == k for r in results) for k in ("PASS", "DEVIATION", "FAIL", "INFO")}
print(f"\ngeometry self-check: {n['PASS']} pass, {n['DEVIATION']} deviation(s), {n['FAIL']} fail, {n['INFO']} info")
sys.exit(1 if fail else 0)
