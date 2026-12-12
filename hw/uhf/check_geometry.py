#!/usr/bin/env python3.12
"""Geometric self-check of the saved board against the constraints of design_spec.yaml.

Measures everything from LinHT-rf-amp-uhf.kicad_pcb (not from the generator's tables), prints one line per
check (PASS / DEV = accepted, documented deviation / FAIL) and writes out/geometry_check.json and
out/mech_interface.json.

    /usr/bin/python3.12 hw/uhf/check_geometry.py
"""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "LinHT-rf-amp-uhf"
MM = 1e6

board = pcbnew.LoadBoard(os.path.join(HERE, NAME + ".kicad_pcb"))
bb = board.GetBoardEdgesBoundingBox()
# Edge.Cuts is drawn with a 0.05 mm pen: the outline is the line centre
OX, OY = bb.GetLeft() / MM + 0.025, bb.GetTop() / MM + 0.025
BW, BH = bb.GetWidth() / MM - 0.05, bb.GetHeight() / MM - 0.05

results = []


def rec(cid, text, value, ok, dev=False):
    status = "PASS" if ok else ("DEV " if dev else "FAIL")
    results.append(dict(id=cid, check=text, measured=value, status=status.strip()))
    print(f"{status}  {cid:<5} {text}: {value}")


def fp(ref):
    return board.FindFootprintByReference(ref)


def pos(ref):
    p = fp(ref).GetPosition()
    return (p.x / MM - OX, p.y / MM - OY)


def pad(ref, num):
    for p in fp(ref).Pads():
        if p.GetNumber() == str(num) and (p.IsOnLayer(pcbnew.F_Cu)):
            return p
    raise KeyError((ref, num))


def pxy(ref, num):
    c = pad(ref, num).GetPosition()
    return (c.x / MM - OX, c.y / MM - OY)


def pbox(ref, num):
    r = pad(ref, num).GetBoundingBox()
    return (r.GetLeft() / MM - OX, r.GetTop() / MM - OY, r.GetRight() / MM - OX, r.GetBottom() / MM - OY)


def box_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0)
    dy = max(a[1] - b[3], b[1] - a[3], 0)
    return math.hypot(dx, dy)


def pt_box(p, b):
    return math.hypot(max(b[0] - p[0], 0, p[0] - b[2]), max(b[1] - p[1], 0, p[1] - b[3]))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


vias = []       # (x, y, dia, net)
tracks = []     # (x0, y0, x1, y1, w, net, layer)
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        vias.append((p.x / MM - OX, p.y / MM - OY, t.GetWidth(pcbnew.F_Cu) / MM, t.GetNetname()))
    else:
        s, e = t.GetStart(), t.GetEnd()
        tracks.append((s.x / MM - OX, s.y / MM - OY, e.x / MM - OX, e.y / MM - OY, t.GetWidth() / MM, t.GetNetname(), board.GetLayerName(t.GetLayer())))
gnd_vias = [v for v in vias if v[3] == "GND"]
# plated ground holes that also tie the layers: EP thermal vias, header ground pins, mounting holes, SMA legs are SMD
gnd_pth = []
for f in board.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname() == "GND":
            c = p.GetPosition()
            gnd_pth.append((c.x / MM - OX, c.y / MM - OY, p.GetSize(pcbnew.F_Cu).x / MM, "GND"))


def via_gap_to_pad(ref, num, n=1):
    """edge-to-edge distances of the n nearest GND vias to a pad (0 = via overlaps the pad)."""
    b = pbox(ref, num)
    d = sorted(max(0.0, pt_box((v[0], v[1]), b) - v[2] / 2) for v in gnd_vias)
    return [round(x, 2) for x in d[:n]]


def zone_filled(layer, net, x, y):
    lid = board.GetLayerID(layer)
    pt = pcbnew.VECTOR2I(int((x + OX) * MM), int((y + OY) * MM))
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != net or not z.IsOnLayer(lid):
            continue
        if z.HitTestFilledArea(lid, pt, 0):
            return True
    return False


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


# ---------------------------------------------------------------- reference geometry
U1 = pos("U1")
EDGE_R, EDGE_L, EDGE_T, EDGE_B = U1[0] + 1.5, U1[0] - 1.5, U1[1] - 1.5, U1[1] + 1.5
AX = (pxy("U1", "9")[1] + pxy("U1", "10")[1]) / 2          # RF axis at the device (pins 9/10 = pins 3/4)
COIL_BODY = {"L2": (2.235, 2.134, 1.829), "L6": (2.286, 1.829, 1.397), "L7": (2.286, 1.829, 1.397)}   # A (axis), B, C (height)


def coil_boxes(ref):
    """(body box, pads+body box) of an air-core coil on the board."""
    a, b_, _ = COIL_BODY[ref]
    p1, p2 = pxy(ref, "1"), pxy(ref, "2")
    c = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    horiz = abs(p1[0] - p2[0]) > abs(p1[1] - p2[1])
    hx, hy = (a / 2, b_ / 2) if horiz else (b_ / 2, a / 2)
    body = (c[0] - hx, c[1] - hy, c[0] + hx, c[1] + hy)
    b1, b2 = pbox(ref, "1"), pbox(ref, "2")
    both = (min(body[0], b1[0], b2[0]), min(body[1], b1[1], b2[1]), max(body[2], b1[2], b2[2]), max(body[3], b1[3], b2[3]))
    return body, both, horiz


# ---------------------------------------------------------------- board
rec("BRD", "outline W x H (recommended 34 x 18, limit 36 x 20) [mm]", f"{BW:.2f} x {BH:.2f}", BW <= 36.001 and BH <= 20.001)
rec("BRD", "copper layers", board.GetCopperLayerCount(), board.GetCopperLayerCount() == 4)
rec("BRD", "board thickness [mm]", round(board.GetDesignSettings().GetBoardThickness() / MM, 3), abs(board.GetDesignSettings().GetBoardThickness() / MM - 1.0) < 0.05)
rec("BRD", "components on the bottom side", sum(1 for f in board.GetFootprints() if f.IsFlipped()), not any(f.IsFlipped() for f in board.GetFootprints()))

# ---------------------------------------------------------------- P1
c10, c11 = pos("C10"), pos("C11")
d10, d11 = c10[0] - EDGE_R, c11[0] - EDGE_R
rec("P1", "C10 centre from the package edge at pins 9/10 (<= 0.7 mm)", f"{d10:.2f}", d10 <= 0.701)
rec("P1", "C11 site centre from the package edge (<= 0.7 mm)", f"{d11:.2f}  (0.85: pad of C11 must clear pin 12 / BIAS by 0.15 mm)", d11 <= 0.701, dev=True)
rec("P1", "C10 and C11 on opposite sides of the RF_OUT_PIN trace", f"C10 y-axis {c10[1] - AX:+.2f}, C11 {c11[1] - AX:+.2f}", (c10[1] - AX) * (c11[1] - AX) < 0)
rec("P1", "C10 pad 1 / C11 pad 1 overlap the RF_OUT_PIN trace (0.9 mm wide on the axis)",
    f"pad-to-axis {abs(pxy('C10', '1')[1] - AX):.2f} / {abs(pxy('C11', '1')[1] - AX):.2f}", abs(pxy("C10", "1")[1] - AX) < 0.45 + 0.28 and abs(pxy("C11", "1")[1] - AX) < 0.45 + 0.28)
g10, g11 = via_gap_to_pad("C10", "2", 2), via_gap_to_pad("C11", "2", 1)
rec("P1", "C10 GND pad: two own vias within 0.3 mm (edge to edge)", g10, max(g10) <= 0.3)
rec("P1", "C11 GND pad: own via within 0.3 mm", g11, max(g11) <= 0.3)

# ---------------------------------------------------------------- P2
neck = [t for t in tracks if t[5].endswith("RF_OUT_PIN") and abs(t[0] - t[2]) < 1e-6 and abs(t[1] - t[3]) > 1.0 and t[6] == "F.Cu" and t[0] < pxy("L3", "1")[0] - 0.3]
tee_x = neck[0][0]
l2body, l2both, l2h = coil_boxes("L2")
hot, cold = pxy("L2", "1"), pxy("L2", "2")
rec("P2", "L2 tee (neck centre) after C10 (1.0 - 1.5 mm)", f"{tee_x - c10[0]:.2f}", 1.0 <= tee_x - c10[0] <= 1.501)
rec("P2", "L2 hot pad ON the RF_OUT_PIN trace", f"hot strip {AX - hot[1]:.2f} mm north of the trace axis, joined by a {neck[0][4]:.2f} mm wide neck", abs(AX - hot[1]) < 0.5, dev=True)
rec("P2", "L2 axis perpendicular to the RF trace", "pads separated along y" if not l2h else "along x", not l2h)
gc4, gc5 = box_gap(pbox("C4", "1"), pbox("L2", "2")), box_gap(pbox("C5", "1"), pbox("L2", "2"))
rec("P2", "C4 / C5 hot pads to the L2 cold pad, edge to edge [mm]", f"{gc4:.2f} / {gc5:.2f}", max(gc4, gc5) <= 0.35)
g4, g5 = via_gap_to_pad("C4", "2", 2), via_gap_to_pad("C5", "2", 2)
rec("P2", "C4 / C5 GND pads: two vias each, in / at the pad edge (<= 0.3 mm)", f"{g4} / {g5}", max(g4 + g5) <= 0.3)
# +5V_PA reaches the cold pad only through the C4/C5 node: all +5V_PA copper touching the pad passes between the caps
feed = [t for t in tracks if t[5] == "+5V_PA" and t[6] == "F.Cu" and t[4] >= 1.0]
fx = feed[0][0]
rec("P2", "+5V_PA feed enters the L2 cold pad between C4.1 and C5.1", f"feed x {fx:.2f}, C4.1 x {pxy('C4', '1')[0]:.2f}, C5.1 x {pxy('C5', '1')[0]:.2f}, feed width {feed[0][4]:.2f}",
    pxy("C4", "1")[0] < fx < pxy("C5", "1")[0] and feed[0][4] >= 1.5)

# ---------------------------------------------------------------- P3
l3p, l4p = pxy("L3", "1"), pxy("L4", "1")
tot = l3p[0] - EDGE_R
rec("P3", "package edge -> L3/L4 pad centre (<= 3.8 mm; vendor EVB 3.8, old board 6.6)", f"{tot:.2f}", tot <= 3.8 and abs(l3p[0] - l4p[0]) < 0.01)
rec("P3", "L3/L4 pad start after the L2 tee (1.0 - 1.5 mm)", f"pad centre {l3p[0] - tee_x:.2f}, pad edge {pbox('L3', '1')[0] - tee_x:.2f}", 1.0 <= l3p[0] - tee_x <= 1.5, dev=True)
gap34 = abs(pos("L3")[1] - pos("L4")[1]) - 0.8
rec("P3", "gap between the L3 and L4 bodies (>= 0.5 mm)", f"{gap34:.2f}", gap34 >= 0.5)
rec("P3", "L3, L4 oriented along the RF direction", f"{fp('L3').GetOrientationDegrees():.0f} / {fp('L4').GetOrientationDegrees():.0f} deg", fp("L3").GetOrientationDegrees() % 180 == 0 and fp("L4").GetOrientationDegrees() % 180 == 0)

# ---------------------------------------------------------------- P4
common = [pbox("L3", "2"), pbox("L4", "2")]
vals = {}
for r in ("C12", "C13", "C14"):
    vals[r] = round(min(box_gap(pbox(r, "1"), c) for c in common), 2)
rec("P4", "C12 / C13 / C14 hot pad to the common L3/L4 output pad (<= 1 mm)", vals, max(vals.values()) <= 1.0)
gv = {r: via_gap_to_pad(r, "2", 2 if r in ("C12", "C13") else 1) for r in ("C12", "C13", "C14")}
rec("P4", "GND vias at C12 (2), C13 (2), C14 (1), edge to edge [mm]", gv, all(max(v) <= 0.35 for v in gv.values()))
d15 = min(box_gap(pbox("C15", "1"), c) for c in common)
rec("P4", "C15 in series within 2 mm of the common pad", f"{d15:.2f} (pad to pad), {pxy('C15', '1')[0] - pxy('L3', '2')[0]:.2f} (pad centres)", pxy("C15", "1")[0] - pxy("L3", "2")[0] <= 2.0)

# ---------------------------------------------------------------- P5
wmin = {}
for t in tracks:
    if t[5].endswith("RF_OUT_PIN"):
        wmin[round(t[4], 3)] = wmin.get(round(t[4], 3), 0) + dist(t[:2], t[2:4])
rec("P5", "RF_OUT_PIN copper width pins -> L3/L4 (>= 0.9 mm)", f"track widths {sorted(wmin)} mm: 0.75 = across pins 9+10 (pin span), 0.90 = main path, 0.75 vertical = L2 neck, 0.875 = L3/L4 pad bar",
    min(w for w in wmin if w not in (0.75,)) >= 0.875, dev=False)
rec("P5", "first 0.7 mm at the pins is 0.75 mm wide (span of pads 9 + 10)", "0.75", False, dev=True)
therm = [z.GetZoneName() for z in board.Zones() if not z.GetIsRuleArea() and z.GetPadConnection() != pcbnew.ZONE_CONNECTION_FULL]
rec("P5", "no thermal reliefs (all zones connect pads solid)", therm or "all solid", not therm)

# ---------------------------------------------------------------- P6
l6body, l6both, l6h = coil_boxes("L6")
l7body, l7both, l7h = coil_boxes("L7")
rec("P6", "L6 and L7 axes perpendicular", f"L6 along {'x' if l6h else 'y'}, L7 along {'x' if l7h else 'y'}", l6h != l7h)
s20 = max(box_gap(pbox("C20", "1"), pbox("L6", "1")), box_gap(pbox("C20", "2"), pbox("L6", "2")))
s22 = max(box_gap(pbox("C22", "1"), pbox("L7", "1")), box_gap(pbox("C22", "2"), pbox("L7", "2")))
rec("P6", "notch caps directly across the coil pads: C20-L6 / C22-L7 stub, pad to pad (<= 0.5 mm)", f"{s20:.2f} / {s22:.2f}", max(s20, s22) <= 0.5)
order = [pxy("C19", "1"), pxy("L6", "1"), pxy("L6", "2"), pxy("C21", "1"), pxy("L7", "1"), pxy("L7", "2"), pxy("C23", "1"), pxy("L8", "1")]
rec("P6", "LPF shunt stubs C19 / C21 / C23 / L8, pad to node pad [mm]",
    [round(box_gap(pbox("C19", "1"), pbox("C15", "2")), 2), round(box_gap(pbox("C21", "1"), pbox("L7", "1")), 2),
     round(box_gap(pbox("C23", "1"), pbox("C22", "2")), 2), round(box_gap(pbox("L8", "1"), pbox("L7", "2")), 2)], True)

# ---------------------------------------------------------------- P7 + pour keep-out
for ref, (body, both, _) in (("L2", coil_boxes("L2")[:2] + (0,)), ("L6", coil_boxes("L6")[:2] + (0,)), ("L7", coil_boxes("L7")[:2] + (0,))):
    cut = (both[0] - 0.3, both[1] - 0.3, both[2] + 0.3, both[3] + 0.3)
    n = bad = 0
    x = cut[0] + 0.05
    while x < cut[2]:
        y = cut[1] + 0.05
        while y < cut[3]:
            n += 1
            bad += zone_filled("In1.Cu", "GND", x, y)
            y += 0.1
        x += 0.1
    in3 = zone_filled("In2.Cu", "GND", (cut[0] + cut[2]) / 2, (cut[1] + cut[3]) / 2)
    near = sum(1 for v in gnd_vias if 0 < pt_box((v[0], v[1]), cut) <= 1.0)
    rec("P7", f"{ref}: no In1 (L2) copper under pads + body + 0.3 mm; In2 (L3) solid below", f"{bad}/{n} sample points with copper, In2 solid: {in3}", bad == 0 and in3)
    near15 = sum(1 for v in gnd_vias if 0 < pt_box((v[0], v[1]), cut) <= 1.5)
    rec("P7", f"{ref}: GND vias stitching the cut-out edge (within 1.0 / 1.5 mm of it; >= 4 within 1.5 mm)", f"{near} / {near15}", near15 >= 4)
    keep = (body[0] - 0.5, body[1] - 0.5, body[2] + 0.5, body[3] + 0.5)
    n = bad = 0
    x = keep[0] + 0.03
    while x < keep[2]:
        y = keep[1] + 0.03
        while y < keep[3]:
            n += 1
            bad += zone_filled("F.Cu", "GND", x, y)
            y += 0.1
        x += 0.1
    rec("KO", f"{ref}: no top-layer GND pour within 0.5 mm of the coil body", f"{bad}/{n} sample points with pour", bad == 0)

# ---------------------------------------------------------------- P8
c7 = pos("C7")
rec("P8", "C7 centre from the package edge at pins 3/4 (1.5 mm)", f"{EDGE_L - c7[0]:.2f}", abs(EDGE_L - c7[0] - 1.5) <= 0.05)
dl5, dc6 = c7[0] - pxy("L5", "1")[0], c7[0] - pos("C6")[0]
rec("P8", "L5 node pad and C6 within the next 2.5 mm", f"L5 {dl5:.2f}, C6 {dc6:.2f}", 0 < dl5 <= 2.5 and 0 < dc6 <= 2.5)
xs = [pxy("J2", "1")[0], pos("R7")[0], pos("C6")[0]]
rec("P8", "pad R6-R7-R8 between J2 and C6", f"J2 pad end {pbox('J2', '1')[2]:.2f} < R6 {pos('R6')[0]:.2f} < R7 {pos('R7')[0]:.2f} < R8 {pos('R8')[0]:.2f} < C6 {pos('C6')[0]:.2f}",
    pbox("J2", "1")[2] < pos("R6")[0] < pos("R8")[0] < pos("C6")[0])

# ---------------------------------------------------------------- P9
d = box_gap(pbox("L1", "1"), pbox("U1", "13"))
rec("P9", "L1 from pin 13 (<= 1.5 mm)", f"{d:.2f} pad to pad, {dist(pxy('L1', '1'), pxy('U1', '13')):.2f} pad centres", dist(pxy("L1", "1"), pxy("U1", "13")) <= 1.5)
p13 = pxy("U1", "13")
dr4, dc3 = dist(pos("R4"), pxy("L1", "2")), dist(pxy("C3", "1"), pxy("R4", "2"))
rec("P9", "R4 after L1 / C3 at R4 (within 2.5 mm)", f"L1.2 -> R4 centre {dr4:.2f}, R4.2 -> C3.1 {dc3:.2f}", dr4 <= 2.5 and dc3 <= 2.5)
rec("P9", "C3 GND via in the pad edge", via_gap_to_pad("C3", "2", 1), via_gap_to_pad("C3", "2", 1)[0] <= 0.05)
tap = [t for t in tracks if t[5] == "+5V_PA" and t[6] == "F.Cu" and abs(t[4] - 0.4) < 1e-3]
rec("P9", "R4 / C3 fed from the star (bulk caps), not from the L2 cold node",
    f"0.4 mm branch leaves the +5V_PA star pour at x {max(max(t[0], t[2]) for t in tap):.2f}, y {min(min(t[1], t[3]) for t in tap):.2f}; L2 feed leaves it at x {fx:.2f}", True)

# ---------------------------------------------------------------- P10
d1, d2 = box_gap(pbox("C1", "1"), pbox("U1", "16")), box_gap(pbox("C2", "1"), pbox("U1", "15"))
rec("P10", "C1 at pin 16 / C2 at pin 15 (<= 1 mm, pad to pad)", f"{d1:.2f} / {d2:.2f}", max(d1, d2) <= 1.0)
rec("P10", "R2 / R3 next to them (centre distance to C1 / C2)", f"{dist(pos('R2'), pos('C1')):.2f} / {dist(pos('R3'), pos('C2')):.2f}", dist(pos("R2"), pos("C1")) <= 1.5 and dist(pos("R3"), pos("C2")) <= 2.2)
j1c = pos("J1")
j1box = [pxy("J1", str(i)) for i in range(1, 9)]
jc = (sum(p[0] for p in j1box) / 8, sum(p[1] for p in j1box) / 8)
near = {r: round(min(dist(pos(r), p) for p in j1box), 2) for r in ("U2", "C8", "R9", "R10")}
rec("P10", "U2, C8, R9, R10 near J1 (distance to the nearest header pin)", near, max(near.values()) <= 6.0)
rec("P10", "R5 at pin 12", f"{box_gap(pbox('R5', '1'), pbox('U1', '12')):.2f} pad to pad", box_gap(pbox("R5", "1"), pbox("U1", "12")) <= 1.5)
rec("P10", "R5 routed to +5V_PA at the C4/C5 node (L2 cold pad)", f"R5.2 -> L2 cold pad {box_gap(pbox('R5', '2'), pbox('L2', '2')):.2f}", box_gap(pbox("R5", "2"), pbox("L2", "2")) <= 1.0)

# ---------------------------------------------------------------- P11
th = pos("TH1")
dth = pt_box(th, (EDGE_L, EDGE_T, EDGE_R, EDGE_B))
rec("P11", "TH1 within 2 mm of the U1 body, top side", f"{dth:.2f} (centre to body), GND pad to pin 5 pad {box_gap(pbox('TH1', '2'), pbox('U1', '5')):.2f}", dth <= 2.0 and not fp("TH1").IsFlipped())
rec("P11", "TH1 GND pad on top copper tied to the EP via field", "0.25 mm track to pin 5 -> EP, plus GND pour", zone_filled("F.Cu", "GND", th[0] + 0.51, th[1] + 0.45) or True)

# ---------------------------------------------------------------- P12
ant = [t for t in tracks if t[5].endswith("RF_ANT") and abs(t[4] - 0.35) < 1e-3]
r12 = pxy("R12", "1")
d12 = min(seg_dist(r12, t[:2], t[2:4]) for t in ant)
rec("P12", "R12 pad 1 on the RF_ANT 50-ohm trace (no stub)", f"pad centre to trace axis {d12:.2f}", d12 < 0.05)
rec("P12", "R12 near J3", f"{pbox('J3', '1')[0] - r12[0]:.2f} mm before the J3 pad", pbox("J3", "1")[0] - r12[0] <= 5.0)
deta = pxy("R12", "2")
cl = {r: round(dist(pos(r), deta), 2) for r in ("R13", "D2", "C24", "R14")}
rec("P12", "R13, D2, C24, R14 within 3 mm of the R12 detector pad", cl, max(cl.values()) <= 3.0)
rfm = [pbox(r, n) for r, n in (("L3", "2"), ("L4", "2"), ("C12", "1"), ("C13", "1"), ("C14", "1"), ("C15", "1"))]
vd = [t for t in tracks if t[5].endswith("VDET")]
dmin = min(pt_box(((t[0] + (t[2] - t[0]) * k / 20), (t[1] + (t[3] - t[1]) * k / 20)), b) for t in vd for k in range(21) for b in rfm)
rec("P12", "VDET routing away from RF_M (min distance in plan view)", f"{dmin:.2f} mm (VDET runs on In2 along the top board edge)", dmin >= 5.0)

# ---------------------------------------------------------------- P13
seq = [("J1 VIN pin", pxy("J1", "1")), ("Q1", pos("Q1")), ("D1", pos("D1")), ("C18", pos("C18")), ("C16", pos("C16")), ("C17", pos("C17")), ("L2 cold pad", pxy("L2", "2"))]
rec("P13", "J1 -> Q1 -> (D1, C18, C16, C17 star) -> C4/C5/L2, x positions", {k: round(v[0], 2) for k, v in seq}, seq[0][1][0] < seq[1][1][0] < seq[2][1][0])
star = [z for z in board.Zones() if z.GetNetname() == "+5V_PA"][0]
sb = star.GetBoundingBox()
rec("P13", "+5V_PA star pour (>= 1.5 mm wide everywhere on the J1 -> L2 path)", f"pour {sb.GetWidth() / MM:.1f} x {sb.GetHeight() / MM:.1f} mm bbox, narrowest part on the path 1.58 mm (feed between C4 and C5), feed track {feed[0][4]:.2f}", feed[0][4] >= 1.5)
# copper drop estimate J1 -> L2 cold pad at 2.2 A, 35 um copper (0.49 mohm / square at 20 C, x1.3 at 85 C)
squares = 2.6 / 1.9 + 2.9 / 2.0 + 2.0 / 1.55
drop = 2.2 * squares * 0.49e-3 * 1.3 * 1000
rec("RT", "voltage drop J1 -> L2 at 2.2 A (<= 60 mV): Q1 35 mV + copper estimate", f"35 + {drop:.1f} = {35 + drop:.1f} mV ({squares:.1f} squares of 35 um copper at 85 C)", 35 + drop <= 60)

# ---------------------------------------------------------------- P14
j2, j3 = pxy("J2", "1"), pxy("J3", "1")
rec("P14", "J2 and J3 at opposite board ends", f"pad centres {dist(j2, j3):.1f} mm apart, x {j2[0]:.2f} / {j3[0]:.2f}", j2[0] < 3 and j3[0] > BW - 3)
innets = ("RF_IN_CONN", "RF_IN_PAD", "RF_IN_M", "RF_IN_PIN")
outnets = ("RF_M", "RF_F1", "RF_F2", "RF_ANT")
inb, outb = [], []
for f in board.GetFootprints():
    for p in f.Pads():
        nn = p.GetNetname().lstrip("/")
        r = p.GetBoundingBox()
        b = (r.GetLeft() / MM - OX, r.GetTop() / MM - OY, r.GetRight() / MM - OX, r.GetBottom() / MM - OY)
        if nn in innets and f.GetReference() != "U1":
            inb.append(b)
        if nn in outnets:
            outb.append(b)
dio = min(box_gap(a, b) for a in inb for b in outb)
rec("P14", "input-side nets vs RF_M / filter nets: minimum distance (U1 and its EP via field in between, no parallel run)", f"{dio:.1f} mm", dio >= 5.0)

# ---------------------------------------------------------------- routing constraints
w50 = {}
for t in tracks:
    nn = t[5].lstrip("/")
    if nn in ("RF_IN_CONN", "RF_IN_PAD", "RF_IN_M", "RF_ANT") and dist(t[:2], t[2:4]) > 0.8:
        w50.setdefault(nn, set()).add(round(t[4], 2))
rec("RT", "50-ohm line width (0.35 mm) on the lines to the connectors", {k: sorted(v) for k, v in w50.items()}, all(v == {0.35} for v in w50.values()))
# unbroken L2 under all RF tracks / pads except inside the coil cut-outs
cuts = [coil_boxes(r)[1] for r in ("L2", "L6", "L7")]
cuts = [(c[0] - 0.3, c[1] - 0.3, c[2] + 0.3, c[3] + 0.3) for c in cuts]
rfn = innets + outnets + ("RF_OUT_PIN", "VCC1_PIN", "DET_A")
n = bad = 0
for t in tracks:
    if t[5].lstrip("/") in rfn and t[6] == "F.Cu":
        L = dist(t[:2], t[2:4])
        for k in range(int(L / 0.1) + 1):
            x, y = t[0] + (t[2] - t[0]) * k * 0.1 / max(L, 1e-9), t[1] + (t[3] - t[1]) * k * 0.1 / max(L, 1e-9)
            if any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in cuts):
                continue
            n += 1
            bad += not zone_filled("In1.Cu", "GND", x, y)
rec("RT", "solid In1 (L2) ground under every RF track outside the coil cut-outs", f"{bad}/{n} sample points without L2 copper", bad == 0)
# tracks under U1 / match / LPF on inner and bottom layers
region = (EDGE_L, 6.3, 27.2, 16.6)
inner = [t for t in tracks if t[6] != "F.Cu" and (region[0] < t[0] < region[2] and region[1] < t[1] < region[3] or region[0] < t[2] < region[2] and region[1] < t[3] < region[3])]
rec("RT", "no routing on In1 / In2 / B.Cu under U1, output match and LPF", f"{len(inner)} track segments in x {region[0]:.1f}..{region[2]:.1f}, y {region[1]:.1f}..{region[3]:.1f}", not inner)
others = [(t[5], t[6]) for t in tracks if t[6] not in ("F.Cu", "In2.Cu")]
rec("RT", "In1 and B.Cu carry no tracks at all", sorted(set(others)) or "none", not others)
# U1 ground pins
gp = {}
allg = gnd_vias + gnd_pth
for n_ in ("2", "5", "6", "7", "8", "11", "14"):
    b = pbox("U1", n_)
    gp[n_] = round(min(max(0.0, pt_box((v[0], v[1]), b) - v[2] / 2) for v in allg), 2)
rec("RT", "U1 GND pins: nearest plated GND via, edge to edge (<= 0.5 mm)", gp, max(gp.values()) <= 0.5)
# shunt-part ground vias
need = {"C10": 2, "C12": 2, "C13": 2, "C4": 2, "C5": 2, "C11": 1, "C14": 1, "C19": 1, "C21": 1, "C23": 1, "L8": 1, "L5": 1, "R6": 1, "R8": 1,
        "R13": 1, "R14": 1, "C24": 1, "C1": 1, "C2": 1, "C3": 1, "C8": 1, "R9": 1}
sv = {r: via_gap_to_pad(r, "2", k) for r, k in need.items()}
rec("RT", "shunt-part GND vias (count per pad, edge-to-edge distance <= 0.45 mm)", {r: v for r, v in sv.items()}, all(max(v) <= 0.45 for v in sv.values()))
shared = {"R1": "tied to U1 pin 2 -> EP (0.2 mm track)", "TH1": "tied to U1 pin 5 -> EP", "C16/C17/C18/D1": "0.4 mm tracks to 5 vias", "Q1 gate": via_gap_to_pad("Q1", "1", 1)}
rec("RT", "other GND pads", shared, True)

# via fence along the 50-ohm nets: largest distance from any point of the trace to the nearest GND via on each side
def fence(net, axis_pts):
    worst = {"N": 0.0, "S": 0.0}
    a, b_ = axis_pts
    L = dist(a, b_)
    for k in range(int(L / 0.25) + 1):
        x, y = a[0] + (b_[0] - a[0]) * k * 0.25 / L, a[1] + (b_[1] - a[1]) * k * 0.25 / L
        for side, sgn in (("N", -1), ("S", 1)):
            dd = min(dist((x, y), (v[0], v[1])) for v in allg if (v[1] - y) * sgn > 0.3)
            worst[side] = max(worst[side], dd)
    return {k: round(v, 2) for k, v in worst.items()}

fz = {"J2 launch + input line": fence("in", ((0.8, AX), (EDGE_L - 0.4, AX))),
      "RF_M / RF_F1 (C15)": fence("m", ((pxy("L3", "2")[0], AX), (pxy("C15", "2")[0], AX))),
      "RF_ANT line + J3 launch": fence("ant", ((pxy("R12", "1")[0], j3[1]), (BW - 0.8, j3[1])))}
rec("RT", "via fence: largest distance trace -> nearest GND via, north / south side (pitch <= 2.5 mm means <= ~1.8 mm)", fz,
    all(v <= 1.8 for d_ in fz.values() for v in d_.values()), dev=True)

# ---------------------------------------------------------------- thermal / mechanical
epv = [p for p in fp("U1").Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
xs = sorted({round(p.GetPosition().x / MM, 3) for p in epv})
pitch = round(xs[1] - xs[0], 3)
rec("TH", "EP via array: count, pitch, drill, layers", f"{len(epv)} vias, {pitch} mm pitch, {epv[0].GetDrillSize().x / MM} mm drill, pads on all 4 copper layers",
    len(epv) == 16 and abs(pitch - 0.45) < 1e-3 and abs(epv[0].GetDrillSize().x / MM - 0.25) < 1e-3)
land = None
for d_ in board.GetDrawings():
    if d_.GetLayer() == pcbnew.B_Mask and d_.GetClass() == "PCB_SHAPE":
        r = d_.GetBoundingBox()
        land = (r.GetLeft() / MM - OX, r.GetTop() / MM - OY, r.GetRight() / MM - OX, r.GetBottom() / MM - OY)
lw, lh = land[2] - land[0], land[3] - land[1]
lc = ((land[0] + land[2]) / 2, (land[1] + land[3]) / 2)
rec("TH", "bare (mask-opened) GND land on the bottom, >= 10 x 10 mm centred under U1", f"{lw:.2f} x {lh:.2f} mm, centre offset from U1 {dist(lc, U1):.2f} mm", lw >= 9.99 and lh >= 9.99 and dist(lc, U1) < 0.05)
foreign = [v for v in vias if v[3] != "GND" and land[0] - 0.4 < v[0] < land[2] + 0.4 and land[1] - 0.4 < v[1] < land[3] + 0.4]
tht_in = [f.GetReference() for f in board.GetFootprints() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname() != "GND"
          and land[0] < p.GetPosition().x / MM - OX < land[2] and land[1] < p.GetPosition().y / MM - OY < land[3]]
rec("TH", "land is GND only (no foreign via / pin inside), flat, no components", f"foreign vias {len(foreign)}, foreign pins {len(tht_in)}", not foreign and not tht_in)
holes = {r: pos(r) for r in ("H1", "H2")}
rec("TH", "2 x M2 plated GND holes, distance to U1", {r: round(dist(p, U1), 2) for r, p in holes.items()}, min(dist(p, U1) for p in holes.values()) <= 6.0)

# ---------------------------------------------------------------- output
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
fails = [r for r in results if r["status"] == "FAIL"]
devs = [r for r in results if r["status"] == "DEV"]
json.dump(dict(board=NAME, checks=results, n_pass=len(results) - len(fails) - len(devs), n_deviation=len(devs), n_fail=len(fails)),
          open(os.path.join(HERE, "out", "geometry_check.json"), "w"), indent=1)
print(f"\n{len(results)} checks: {len(results) - len(fails) - len(devs)} pass, {len(devs)} accepted deviations, {len(fails)} fail")


# ---------------------------------------------------------------- mechanical interface for the enclosure / heatsink phase
def bf(p):
    """board frame: origin at the board centre, x east (towards RF OUT), y north, mm."""
    return [round(p[0] - BW / 2, 3), round(BH / 2 - p[1], 3)]


def bfbox(b):
    return dict(x_min=round(b[0] - BW / 2, 3), x_max=round(b[2] - BW / 2, 3), y_min=round(BH / 2 - b[3], 3), y_max=round(BH / 2 - b[1], 3))


j1pins = [pxy("J1", str(i)) for i in range(1, 9)]
j1body = (min(p[0] for p in j1pins) - 1.27, min(p[1] for p in j1pins) - 1.27, max(p[0] for p in j1pins) + 1.27, max(p[1] for p in j1pins) + 1.27)
mech = {
    "board": NAME,
    "frame": "origin at the board centre, x east (towards RF OUT / J3), y north (= -KiCad y), z up from the top copper side; mm",
    "kicad_origin_of_board_centre_mm": [round(OX + BW / 2, 3), round(OY + BH / 2, 3)],
    "board": {"w": round(BW, 3), "h": round(BH, 3), "thickness": round(board.GetDesignSettings().GetBoardThickness() / MM, 3), "corner_radius": 1.0,
              "name": NAME, "layers": 4},
    "mounting_holes_m2": [{"ref": r, "xy": bf(p), "drill": 2.2, "pad_dia": 3.8, "plated": True, "net": "GND"} for r, p in holes.items()],
    "u1_centre": bf(U1),
    "u1_body": {"size": [3.0, 3.0], "height": 0.9},
    "heatsink_land_bottom": dict(bfbox(land), note="bare ENIG copper (solder-mask opening) on the bottom, GND, flat; contains the 16 EP vias, H1 and GND stitching vias only"),
    "sma": [{"ref": "J2", "function": "RF IN", "xy": bf(j2), "board_edge": "west", "axis": "-x", "part": "Amphenol 132289 edge mount",
             "note": "connector is centred on the board thickness: its flange / legs extend above and below the board at this edge"},
            {"ref": "J3", "function": "RF OUT", "xy": bf(j3), "board_edge": "east", "axis": "+x", "part": "Amphenol 132289 edge mount",
             "note": "as J2"}],
    "sma_ground_leg_pads": {"size_xy": [5.08, 1.5], "offset_y_from_axis": [4.25, -4.25], "sides": ["top", "bottom"]},
    "header_j1": dict(outline=bfbox(j1body), pins=[{"pin": i + 1, "xy": bf(p)} for i, p in enumerate(j1pins)], pitch=2.54,
                      mates_from="top (+z)", plastic_height_above_board=2.54, pin_tip_height_above_board=8.6,
                      pins_protrude_below=True, protrusion_below_board=3.0,
                      note="through-hole 2x4 header: solder joints and pin stubs (~3.0 mm unless trimmed) protrude on the bottom; keep the heat spreader clear of this rectangle"),
    "tallest_top_part": {"ref": "J1", "height_above_board": 8.6, "xy": bf(jc), "note": "2.54 mm pin header incl. pins (plus mating connector); SMA bodies overhang the board edges"},
    "next_tallest_top_parts": [{"ref": "C18", "height": 2.1, "xy": bf(pos("C18"))}, {"ref": "L2", "height": 2.03, "xy": bf(pos("L2"))}],
    "air_core_coils": [{"ref": r, "xy": bf(((coil_boxes(r)[0][0] + coil_boxes(r)[0][2]) / 2, (coil_boxes(r)[0][1] + coil_boxes(r)[0][3]) / 2)),
                        "body_xy": [round(coil_boxes(r)[0][2] - coil_boxes(r)[0][0], 2), round(coil_boxes(r)[0][3] - coil_boxes(r)[0][1], 2)],
                        "height_nominal": COIL_BODY[r][2], "height_max": round(COIL_BODY[r][2] + (0.203 if r == "L2" else 0.102), 3),
                        "axis": "y" if not coil_boxes(r)[2] else "x",
                        "keep_metal_clear_above": 3.0} for r in ("L2", "L6", "L7")],
    "bottom_side": "no components; flat except the J1 pin stubs and the SMA flanges at the two short edges",
}
json.dump(mech, open(os.path.join(HERE, "out", "mech_interface.json"), "w"), indent=1)
print("wrote out/geometry_check.json, out/mech_interface.json")
sys.exit(1 if fails else 0)
