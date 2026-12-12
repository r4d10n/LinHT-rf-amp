#!/usr/bin/env python3.12
"""Generate LinHT-rf-amp-uhf.kicad_pcb from the schematic (deterministic, no hand edits).

Run with the python that has pcbnew:   /usr/bin/python3.12 hw/uhf/build_pcb.py [--stage place]
Board frame used below: mm, origin = top-left board corner, x east (towards RF OUT), y south.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
from tools.kigen.pcb import Board  # noqa: E402

NAME = "LinHT-rf-amp-uhf"
PCB = os.path.join(HERE, NAME + ".kicad_pcb")
SCH = os.path.join(HERE, NAME + ".kicad_sch")
ORIGIN = (100.0, 100.0)

W, H = 36.0, 18.0          # board outline
A = 12.0                   # y of the RF input axis (J2, U1 pins 3/4 and 9/10, L3/L4, C15, L6)
XU = 13.35                 # U1 centre x  (C7 centre is 1.50 mm from the package edge)
J3Y = 8.14                 # y of the RF output axis (L7 antenna-side strip, J3)

# ref: (x, y, rotation)
PLACE = {
    "U1": (XU, A - 0.5, 0),
    "J2": (2.54, A, 180), "J3": (W - 2.54, J3Y, 0), "J1": (9.65, 2.10, 270),
    # input pad + match (shunt parts hang south of the line)
    "R7": (6.60, A, 0), "R6": (6.09, 13.40, 270), "R8": (7.11, 13.40, 270),
    "C6": (8.48, A, 0), "L5": (8.96, 13.40, 270), "C7": (10.35, A, 0),
    "TH1": (10.80, 13.05, 0),
    # output match
    "C10": (15.55, 12.91, 270), "C11": (15.70, 11.09, 90),
    "L2": (17.15, 8.80, 90), "C4": (16.23, 6.95, 180), "C5": (18.07, 6.95, 0),
    "L3": (18.64, A - 0.75, 0), "L4": (18.64, A + 0.75, 0),
    "C13": (19.43, 9.04, 90), "C14": (20.90, 9.04, 90), "C12": (19.43, 14.96, 270),
    "C15": (21.62, A, 0),
    # low-pass
    "C19": (22.28, 14.25, 270), "L6": (24.50, A, 0), "C20": (24.50, 13.93, 0),
    "L7": (25.40, 9.12, 90), "C22": (23.475, 9.12, 90), "C21": (26.72, 12.20, 270),
    "C23": (23.475, 6.16, 90), "L8": (25.00, 6.27, 90),
    # detector
    "R12": (27.40, 8.65, 270), "D2": (29.15, 9.16, 180), "R13": (27.93, 10.91, 270),
    "R14": (28.90, 10.82, 270), "C24": (29.90, 10.78, 270),
    # VCC1 / bias
    "L1": (14.12, 8.715, 90), "R4": (14.12, 6.85, 90), "C3": (15.50, 6.00, 0), "R5": (15.08, 8.97, 90),
    # enable
    "C2": (13.17, 8.72, 90), "C1": (11.63, 9.17, 180), "R2": (11.60, 8.22, 0), "R3": (12.39, 6.80, 0),
    "R11": (8.30, 11.04, 0), "R1": (10.26, 11.04, 0),
    "U2": (7.70, 9.30, 0), "R10": (6.60, 7.10, 0), "R9": (8.46, 7.10, 0), "C8": (10.10, 7.65, 270),
    # supply
    "Q1": (13.75, 3.20, 90), "D1": (16.65, 3.20, 90), "C18": (19.50, 3.20, 90),
    "C16": (22.20, 2.95, 90), "C17": (24.20, 2.95, 90),
    "H1": (11.90, 15.80, 0), "H2": (28.00, 3.20, 0),
}

# expected pad positions (guards against a wrong rotation): (ref, pad): (x, y)
EXPECT = {
    ("J1", "1"): (9.65, 2.10), ("J1", "2"): (9.65, 4.64), ("J1", "7"): (2.03, 2.10), ("J1", "8"): (2.03, 4.64),
    ("J2", "1"): (2.54, A), ("J3", "1"): (W - 2.54, J3Y),
    ("U1", "3"): (XU - 1.4625, A - 0.25), ("U1", "9"): (XU + 1.4625, A + 0.25), ("U1", "13"): (XU + 0.75, A - 1.9625),
    ("R6", "1"): (6.09, 12.89), ("L5", "1"): (8.96, 12.915), ("C10", "1"): (15.55, 12.43), ("C11", "1"): (15.70, 11.57),
    ("L2", "1"): (17.15, 9.75), ("L2", "2"): (17.15, 7.85), ("C4", "1"): (16.71, 6.95), ("C5", "1"): (17.59, 6.95),
    ("L3", "1"): (17.8525, A - 0.75), ("C13", "1"): (19.43, 9.815), ("C12", "1"): (19.43, 14.185),
    ("L6", "1"): (23.52, A), ("L7", "1"): (25.40, 10.10), ("L7", "2"): (25.40, 8.14), ("C22", "1"): (23.475, 9.895),
    ("C21", "1"): (26.72, 11.425), ("C23", "1"): (23.475, 6.935), ("L8", "1"): (25.00, 7.0575),
    ("R12", "1"): (27.40, 8.14), ("D2", "1"): (29.85, 9.16), ("R13", "1"): (27.93, 10.40),
    ("L1", "1"): (14.12, 9.20), ("R4", "2"): (14.12, 6.34), ("C3", "1"): (15.02, 6.00), ("R5", "1"): (15.08, 9.48),
    ("C2", "1"): (13.17, 9.20), ("C1", "1"): (12.11, 9.17), ("R2", "2"): (12.11, 8.22), ("R3", "2"): (12.90, 6.80),
    ("R1", "1"): (9.75, 11.04), ("R11", "2"): (8.81, 11.04), ("U2", "2"): (6.8125, 9.30), ("U2", "4"): (8.5875, 9.95),
    ("R10", "1"): (6.09, 7.10), ("R9", "2"): (8.97, 7.10), ("C8", "1"): (10.10, 7.17), ("Q1", "3"): (13.75, 2.2625), ("Q1", "2"): (14.70, 4.1375), ("Q1", "1"): (12.80, 4.1375),
    ("D1", "1"): (16.65, 4.60), ("C18", "1"): (19.50, 4.74), ("C16", "1"): (22.20, 3.90), ("TH1", "2"): (11.31, 13.05),
}


def new_board():
    b = Board(os.path.join(ROOT, "LinHT-rf-amp.kicad_pcb"), PCB, SCH, origin=ORIGIN,
              fp_libs={"Parts": os.path.join(HERE, "Parts.pretty")})
    b.outline(W, H, r=1.0)
    for ref, (x, y, rot) in PLACE.items():
        b.place(ref, x, y, rot)
    assert not b.unplaced(), b.unplaced()
    bad = []
    for (ref, pad), (ex, ey) in EXPECT.items():
        x, y = b.pad(ref, pad)
        if abs(x - ex) > 0.006 or abs(y - ey) > 0.006:
            bad.append((ref, pad, round(x, 3), round(y, 3), ex, ey))
    assert not bad, bad
    return b



# ---------------------------------------------------------------------------------------------- geometry
EP = (XU, A - 0.5)                       # U1 centre
LAND = (XU - 5.0, A - 0.5 - 5.0, XU + 5.0, A - 0.5 + 5.0)     # bare-copper heatsink land on the bottom (10 x 10 mm)

# air-core coils: centre, half body size along x / y (nominal), half pad extent along x / y
COILS = {
    "L2": dict(c=(17.15, 8.80), body=(1.067, 1.118), pads=(1.40, 1.27)),
    "L6": dict(c=(24.50, A), body=(1.143, 0.915), pads=(1.235, 1.30)),
    "L7": dict(c=(25.40, 9.12), body=(0.915, 1.143), pads=(1.30, 1.235)),
}


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def coil_box(name, grow, use="body"):
    c = COILS[name]
    if use == "both":
        hx, hy = max(c["body"][0], c["pads"][0]), max(c["body"][1], c["pads"][1])
    else:
        hx, hy = c[use]
    return (c["c"][0] - hx - grow, c["c"][1] - hy - grow, c["c"][0] + hx + grow, c["c"][1] + hy + grow)



def route(b):
    T = b.track
    gnd_vias = []

    def gv(x, y, pad=None, w=0.3):
        """GND via; optional short track from a pad centre to the via."""
        b.via("GND", x, y)
        gnd_vias.append((x, y))
        if pad is not None:
            T("GND", [pad, (x, y)], w)

    # ================================================================ RF input (50 ohm, 0.35 mm)
    T("RF_IN_CONN", [(4.6, A), ("R7", "1")], 0.35)
    T("RF_IN_CONN", [("R7", "1"), ("R6", "1")], 0.35)
    T("RF_IN_PAD", [("R7", "2"), ("C6", "1")], 0.35)
    T("RF_IN_PAD", [("R7", "2"), ("R8", "1")], 0.35)
    T("RF_IN_M", [("C6", "2"), ("C7", "1")], 0.35)
    T("RF_IN_M", [("C6", "2"), ("L5", "1")], 0.35)
    T("RF_IN_PIN", [("C7", "2"), (11.30, A)], 0.35)
    T("RF_IN_PIN", [(11.30, A), (XU - 1.40, A)], 0.70)          # ties pins 3 + 4
    gv(6.09, 14.65, ("R6", "2")); gv(7.11, 14.65, ("R8", "2")); gv(8.96, 14.65, ("L5", "2"))

    # ================================================================ U1 ground pins -> exposed pad
    for pin, (dx, dy) in {"2": (0.75, 0), "11": (-0.75, 0), "14": (0, 0.75), "5": (0, -0.75), "6": (0, -0.75),
                          "7": (0, -0.75), "8": (0, -0.75)}.items():
        x, y = b.pad("U1", pin)
        T("GND", [(x, y), (x + dx, y + dy)], 0.15 if pin in ("5", "8") else 0.25)   # corner pins sit next to the RF pins
    for x in (XU - 0.50, XU + 0.20, XU + 0.90):                   # vias just outside pins 5..8
        gv(x, A + 1.93)
    T("GND", [("TH1", "2"), (XU - 0.75, 13.05)], 0.25)            # NTC ground pad -> pin 5 -> EP

    # ================================================================ RF output: pins -> match (2 ohm, wide copper)
    T("RF_OUT_PIN", [(XU + 1.4625, A), (15.55, A)], 0.75)        # across pins 9 + 10
    T("RF_OUT_PIN", [(15.55, A), (17.8525, A)], 0.90)
    T("RF_OUT_PIN", [(17.05, A), (17.05, 9.75)], 0.75)           # tee: neck to the L2 hot strip, 1.5 mm after C10
    T("RF_OUT_PIN", [("L3", "1"), ("L4", "1")], 0.875)
    gv(15.25, 14.20, ("C10", "2")); gv(15.85, 14.20, ("C10", "2"))
    gv(16.22, 10.62, ("C11", "2"))

    # collector feed: +5V_PA star -> C4/C5 -> L2 cold strip
    b.zone("+5V_PA", "F.Cu", [(14.35, 3.45), (21.0, 3.45), (21.0, 3.35), (25.0, 3.35), (25.0, 4.65), (21.0, 4.65),
                              (21.0, 5.45), (18.05, 5.45), (18.05, 7.10), (16.47, 7.10), (16.47, 5.45), (14.35, 5.45)],
           clearance=0.2, priority=2, name="+5V_PA star")
    T("+5V_PA", [(17.26, 6.60), (17.26, 7.50)], 1.50)
    T("+5V_PA", [("C4", "1"), ("C5", "1")], 0.56)
    gv(15.20, 7.00, ("C4", "2")); gv(15.84, 6.47, ("C4", "2")); T("GND", [("C3", "2"), (15.84, 6.47)], 0.3)
    gv(18.57, 6.25, ("C5", "2")); gv(19.20, 7.00, ("C5", "2"))

    # ================================================================ match -> DC block
    T("RF_M", [("L3", "2"), ("L4", "2")], 0.875)
    T("RF_M", [(19.4275, A), ("C15", "1")], 0.60)
    T("RF_M", [("L3", "2"), ("C13", "1")], 0.60)
    T("RF_M", [("C13", "1"), ("C14", "1")], 0.40)
    T("RF_M", [("L4", "2"), ("C12", "1")], 0.60)
    gv(19.43, 7.50, ("C13", "2")); gv(20.165, 8.20, ("C13", "2")); T("GND", [("C14", "2"), (20.165, 8.20)], 0.3)
    gv(20.90, 7.50, ("C14", "2"))
    gv(19.08, 16.55, ("C12", "2")); gv(19.78, 16.55, ("C12", "2"))

    # ================================================================ low-pass
    T("RF_F1", [("C15", "2"), ("L6", "1")], 0.50)
    T("RF_F1", [(22.28, A + 0.2), ("C19", "1")], 0.50)
    T("RF_F1", [(23.60, 13.10), (23.60, 13.70)], 0.40)           # L6 strip -> C20
    T("RF_F2", [(25.40, 13.10), (25.40, 13.70)], 0.40)
    T("RF_F2", [(25.48, 10.90), (25.48, 10.15)], 0.50)           # L6 strip -> L7 strip
    T("RF_F2", [(23.60, 10.10), (24.25, 10.10)], 0.40)           # C22
    T("RF_F2", [(26.50, 10.15), (26.50, 11.20)], 0.40)           # C21
    T("RF_ANT", [(23.60, J3Y), (24.25, J3Y)], 0.40)              # C22
    T("RF_ANT", [(23.475, 8.00), (23.475, 7.25)], 0.40)          # C23
    T("RF_ANT", [(25.00, 8.00), (25.00, 7.35)], 0.40)            # L8
    T("RF_ANT", [(26.55, J3Y), (W - 4.6, J3Y)], 0.35)            # 50 ohm line to J3 (R12 pad 1 sits on it)
    gv(22.28, 15.82, ("C19", "2"))
    gv(26.72, 13.77, ("C21", "2"))
    gv(22.75, 5.10, ("C23", "2"))
    gv(25.77, 5.48, ("L8", "2"))

    # ================================================================ detector
    T("DET_A", [("R12", "2"), ("D2", "2")], 0.25)
    T("DET_A", [("R12", "2"), (27.93, 9.72), ("R13", "1")], 0.25)
    T("VDET", [("D2", "1"), ("C24", "1")], 0.25)
    T("VDET", [("C24", "1"), ("R14", "1")], 0.25)
    gv(27.93, 12.15, ("R13", "2")); gv(28.90, 12.05, ("R14", "2")); gv(29.90, 12.00, ("C24", "2"))
    b.via("VDET", 29.87, 9.83)
    T("VDET", [(29.87, 9.83), (30.35, 9.35), (30.35, 0.70), (2.03, 0.70), ("J1", "7")], 0.2, layer="In2.Cu")

    # ================================================================ VCC1 feed, bias link
    T("VCC1_PIN", [("U1", "13"), ("L1", "1")], 0.25)
    T("VCC1_D", [("L1", "2"), ("R4", "1")], 0.30)
    T("+5V_PA", [("R4", "2"), (14.60, 6.00), ("C3", "1")], 0.40)
    T("+5V_PA", [("C3", "1"), (15.02, 5.30)], 0.40)
    T("BIAS", [(15.08, 10.75), ("R5", "1")], 0.20)
    T("+5V_PA", [("R5", "2"), (15.45, 8.10), (15.95, 7.85)], 0.30)

    # ================================================================ enable network
    T("VEN1", [("U1", "16"), (12.60, 9.62), ("C1", "1")], 0.15)
    T("VEN1", [("C1", "1"), ("R2", "2")], 0.20)
    T("VEN2", [("U1", "15"), (13.10, 9.50), ("C2", "1")], 0.20)
    T("VEN2", [(12.95, 9.20), (12.625, 9.20), (12.625, 7.20), ("R3", "2")], 0.15)
    gv(13.17, 7.60, ("C2", "2"), 0.25)
    gv(11.15, 9.85, ("C1", "2"), 0.25)
    T("VEN_DRV", [("R2", "1"), (11.09, 7.50), (11.55, 7.00), ("R3", "1")], 0.20)
    T("VEN_DRV", [("R2", "1"), (10.60, 8.75), (10.60, 9.40), (10.40, 9.60), (9.35, 9.60), ("U2", "4")], 0.20)
    T("+5V_PA", [(13.85, 6.10), (10.45, 6.10), (10.10, 6.45), ("C8", "1")], 0.30)
    T("+5V_PA", [("C8", "1"), (9.79, 7.40), (9.42, 7.72), (9.42, 8.65), ("U2", "5")], 0.20)
    gv(10.02, 8.85, ("C8", "2"))
    T("PA_EN", [("J1", "5"), (5.84, 3.37), (5.84, 6.25), (6.09, 6.50), ("R10", "1")], 0.20)
    T("PA_EN_B", [("R10", "2"), ("R9", "1")], 0.20)
    T("PA_EN_B", [(7.50, 7.10), (7.50, 7.75), (7.30, 7.95), (5.95, 7.95), (5.80, 8.10), (5.80, 9.15), (5.95, 9.30), ("U2", "2")], 0.20)
    gv(8.75, 7.85, ("R9", "2"))
    gv(6.40, 10.55, ("U2", "3"))
    b.via("SHDN_HDR", 7.30, 10.62)
    T("SHDN_HDR", [(7.30, 10.62), ("R11", "1")], 0.2)
    T("SHDN_HDR", [(7.30, 10.62), (7.30, 6.00), (4.57, 6.00), ("J1", "6")], 0.2, layer="In2.Cu")
    T("SHDN", [("R11", "2"), ("R1", "1")], 0.2)
    T("SHDN", [("R1", "1"), (9.75, 10.45), (11.30, 10.45), (11.60, 10.75), ("U1", "1")], 0.2)
    T("GND", [("R1", "2"), (11.10, 11.25), ("U1", "2")], 0.2)

    # ================================================================ temperature sensor
    # the NTC via must sit outside the bare heatsink land on the bottom
    T("NTC", [("TH1", "1"), (9.55, 13.75), (9.55, 15.05), (9.30, 15.30), (8.10, 15.30), (7.85, 15.40)], 0.2)
    b.via("NTC", 7.85, 15.40)
    T("NTC", [(7.85, 15.40), (5.45, 15.40), (5.45, 6.50), (2.03, 6.50), ("J1", "8")], 0.2, layer="In2.Cu")

    # ================================================================ supply: J1 -> Q1 -> star
    b.zone("VIN", "F.Cu", [(8.80, 1.30), (14.15, 1.30), (14.15, 3.05), (10.65, 3.05), (10.65, 5.70), (8.80, 5.70)],
           clearance=0.2, priority=2, name="VIN")
    gv(12.20, 4.65, ("Q1", "1"))
    for x, y, pad in ((15.35, 1.80, ("D1", "2")), (17.75, 1.70, ("D1", "2")), (17.75, 1.70, ("C18", "2")),
                      (21.08, 1.75, ("C18", "2")), (21.08, 1.75, ("C16", "2")), (23.20, 2.00, ("C16", "2")),
                      (23.20, 2.00, ("C17", "2")), (25.30, 2.00, ("C17", "2"))):
        if (x, y) not in gnd_vias:
            gv(x, y)
        T("GND", [pad, (x, y)], 0.4)
    return gnd_vias


def pours(b):
    full = rect(0, 0, W, H)
    # 0.3 mm: the scripted zone filler has no DRC engine and applies only the zone's own clearance, so the
    # top pour is pulled back by the largest net-class clearance (RF50, 0.3 mm) everywhere
    b.zone("GND", "F.Cu", full, clearance=0.3, min_width=0.2, name="GND top")
    b.zone("GND", "In1.Cu", full, clearance=0.2, min_width=0.2, name="GND L2 (RF reference)")
    b.zone("GND", "In2.Cu", full, clearance=0.2, min_width=0.2, name="GND L3")
    b.zone("GND", "B.Cu", full, clearance=0.2, min_width=0.2, name="GND bottom")
    for name in COILS:
        # P7: no L2 (In1) copper under pads and body of the air-core coils (+0.3 mm)
        b.keepout("In1.Cu", rect(*coil_box(name, 0.3, "both")), name=f"{name} L2 cut-out")
        # no top-layer pour closer than 0.5 mm to the coil body
        b.keepout("F.Cu", rect(*coil_box(name, 0.5, "body")), name=f"{name} top pour keep-out")
    # bare-copper heatsink land (solder-mask opening) on the bottom under U1
    b.poly(rect(*LAND), layer="B.Mask")


def stitching(b):
    """Via fences along the RF path, stitching of the L2 cut-out edges and a general ground-via grid.
    Every candidate is checked against all other-net copper (0.35 mm, i.e. more than the RF50 class clearance)."""
    n = {}
    CL = 0.35
    # ---- launches: both sides of the SMA centre pads
    n["J2 launch"] = b.fence("GND", [(1.0, A), (5.0, A)], offset=1.50, pitch=1.3, clearance=CL)
    n["J3 launch"] = b.fence("GND", [(W - 4.4, J3Y), (W - 1.0, J3Y)], offset=1.50, pitch=1.15, clearance=CL)
    # ---- 50 ohm lines
    n["RF_M / RF_F1"] = b.fence("GND", [(20.3, A), (22.9, A)], offset=1.10, pitch=1.2, clearance=CL, sides=(-1,))
    n["RF_ANT line"] = b.fence("GND", [(28.75, J3Y), (30.25, J3Y)], offset=0.95, pitch=1.5, clearance=CL, sides=(-1,))
    n["RF_ANT line"] += b.fence("GND", [(28.8, J3Y), (30.5, J3Y)], offset=0.95, pitch=1.1, clearance=CL, sides=(1,))
    # ---- hand-placed ground vias where the automatic fences find no room (0.5 / 0.25 mm vias between RF pads)
    extra = [(8.035, 13.30, 0.5, 0.25),      # input line, south side, between R8 and L5
             (20.60, 14.20, 0.6, 0.3),       # RF_M, south side
             (22.40, 10.80, 0.5, 0.25),      # L6 / L7 cut-out, west edge
             (22.30, 8.00, 0.6, 0.3),        # L7 cut-out, west edge (left of C22)
             (26.20, 7.15, 0.6, 0.3)]        # L7 cut-out, north edge
    n["hand-placed"] = 0
    for (x, y, dia, drill) in extra:
        if b.via_ok("GND", x, y, dia, 0.30, drill=drill):
            b.via("GND", x, y, drill, dia)
            n["hand-placed"] += 1
        else:
            print(f"  WARNING: hand-placed GND via at ({x}, {y}) rejected")
    # ---- edges of the L2 (In1) cut-outs under the air-core coils
    for name in COILS:
        x0, y0, x1, y1 = coil_box(name, 0.3, "both")
        g = 0.50
        loop = [(x0 - g, y0 - g), (x1 + g, y0 - g), (x1 + g, y1 + g), (x0 - g, y1 + g), (x0 - g, y0 - g)]
        n[f"{name} cut-out edge"] = b.fence("GND", loop, offset=0.0, pitch=1.25, clearance=CL, sides=(1,))
    return n


def grid_stitching(b, text_boxes):
    """General ground-via grid; no vias inside other-net pours, inside the cut-outs, under large parts or under silk text."""
    n = {}
    CL = 0.35
    avoid = [(14.0, 3.0, 25.4, 5.8), (16.1, 5.4, 18.4, 7.5),            # +5V_PA star and feed
             (8.4, 0.9, 14.5, 3.4), (8.4, 3.0, 11.0, 6.0),               # VIN
             (15.4, 0.9, 17.9, 2.9), (18.0, 0.6, 21.0, 2.9),              # under D1 / C18 bodies
             (12.0, 1.2, 15.5, 5.2),                                      # Q1
             (0.0, 0.0, 11.6, 6.75)]                                      # header J1 (hand-solder area)
    avoid += [coil_box(name, 0.3, "both") for name in COILS]
    avoid += [(t[0] - 0.35, t[1] - 0.35, t[2] + 0.35, t[3] + 0.35) for t in text_boxes]
    # denser field inside the heatsink land: every via there ties L1/L2/L3 copper to the bare bottom land
    n["heatsink land 0.85 mm"] = b.stitch("GND", LAND, pitch=0.85, clearance=0.25, edge=0.3, pad_gap=0.15, avoid=avoid)
    n["grid 1.3 mm"] = b.stitch("GND", (0.0, 0.0, W, H), pitch=1.3, clearance=CL, edge=0.7, pad_gap=0.2, avoid=avoid)
    return n


# ---------------------------------------------------------------------------------------------- silkscreen
MMI = 1e6


def _bb(item):
    r = item.GetBoundingBox()
    return (r.GetLeft() / MMI - ORIGIN[0], r.GetTop() / MMI - ORIGIN[1], r.GetRight() / MMI - ORIGIN[0], r.GetBottom() / MMI - ORIGIN[1])


def _hit(a, b, m=0.0):
    return a[0] < b[2] + m and b[0] < a[2] + m and a[1] < b[3] + m and b[1] < a[3] + m


TUNE_PARTS = ("C13", "L4", "C11")
# Hand-placed reference designators: ref -> (x, y, rotation).  0.6 mm text.  Parts that are not listed have
# no clean room on the silkscreen of this pad-to-pad layout; their designator is on F.Fab only (assembly drawing).
REF_POS = {
    "J2": (1.35, A + 2.40, 0), "J3": (W - 1.35, J3Y - 2.30, 0), "J1": (11.20, 3.70, 90),
    "Q1": (13.00, 0.75, 0), "D1": (16.65, 0.72, 0), "C16": (22.20, 0.85, 0), "C17": (24.20, 0.85, 0), "C18": (20.70, 5.95, 0),
    "R3": (12.39, 6.00, 0), "R4": (14.00, 5.50, 0), "L2": (17.26, 6.05, 0),
    "R10": (6.25, 7.85, 0), "R9": (7.85, 7.85, 0), "U2": (10.00, 9.95, 0),
    "R7": (6.30, 11.25, 0), "R6": (6.09, 15.60, 90), "R8": (7.11, 15.60, 90), "L5": (8.96, 15.60, 90),
    "TH1": (9.72, 14.30, 90), "U1": (14.40, 15.10, 0), "C10": (16.15, 15.20, 0), "C12": (18.00, 15.00, 0),
    "L4": (18.20, 13.75, 0), "C13": (20.40, 6.75, 0), "C15": (20.80, 13.10, 0), "C19": (21.30, 14.42, 90),
    "C20": (24.50, 15.05, 0), "C21": (26.70, 14.55, 0), "C22": (22.45, 9.12, 90), "C23": (22.00, 6.20, 90), "L8": (25.60, 4.55, 0),
    "R12": (27.45, 6.45, 0), "D2": (30.90, 9.60, 90), "R13": (27.93, 13.45, 90), "R14": (28.90, 13.45, 90), "C24": (29.90, 13.45, 90),
}
STARS = {}      # (no room for individual tune markers: the legend "TUNE: C11 C13 L4" names the bench-tune parts)


def silkscreen(b):
    import pcbnew
    F_SILK, F_FAB = pcbnew.F_SilkS, pcbnew.F_Fab
    board = b.b
    pads = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.IsOnLayer(pcbnew.F_Cu) or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                pads.append((fp.GetReference(), _bb(p)))
    # library silk graphics that are on the board (connectors, polarity / pin-1 marks of the project footprints)
    kept = []
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == F_SILK:
                kept.append(_bb(g))
    marks = []

    # ---- fixed texts: board id, ports, header functions
    texts = []

    def tbox(sx, x, y, size, rot=0):
        w, h = len(sx) * size * 0.87 + 0.1, size * 1.15
        if rot in (90, 270):
            w, h = h, w
        return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)

    def text(sx, x, y, size=0.7, rot=0, layer="F.SilkS", thick=None):
        b.text(sx, x, y, size=size, layer=layer, rot=rot, thickness=thick or max(0.1, size * 0.15))
        if layer == "F.SilkS":
            texts.append((sx, tbox(sx, x, y, size, rot)))

    text("RF IN", 2.6, A - 2.55, 0.8)
    text("RF OUT", W - 2.7, J3Y + 2.62, 0.8)
    for k, (top, bot) in enumerate((("+5V", "+5V"), ("GND", "GND"), ("EN", "SHDN"), ("VDET", "NTC"))):
        x = b.pad("J1", str(2 * k + 1))[0]
        text(top, x, 0.62, 0.6)           # clear of the header body (2.54 mm plastic around each pin row)
        text(bot, x, 6.28, 0.6)
    text("LinHT-rf-amp-uhf rev B", 22.3, 17.25, 0.7)
    text("TUNE:", 32.6, 14.75, 0.6)
    text("C11 C13 L4", 32.6, 15.65, 0.6)
    text("430-440MHz", 32.6, 16.95, 0.6)
    for ref, (x, y) in STARS.items():
        text("*", x, y, 0.7)
    text("LinHT-rf-amp-uhf rev B", 27.5, 15.6, 0.8, layer="B.SilkS")
    text("HEATSINK LAND 10x10", 27.5, 14.2, 0.7, layer="B.SilkS")

    # ---- reference designators
    bodies = {}
    for fp in board.GetFootprints():
        c = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        bodies[fp.GetReference()] = (c.GetLeft() / MMI - ORIGIN[0] + 0.25, c.GetTop() / MMI - ORIGIN[1] + 0.25,
                                     c.GetRight() / MMI - ORIGIN[0] - 0.25, c.GetBottom() / MMI - ORIGIN[1] - 0.25)
    vias = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            vias.append((q.x / MMI - ORIGIN[0] - 0.3, q.y / MMI - ORIGIN[1] - 0.3, q.x / MMI - ORIGIN[0] + 0.3, q.y / MMI - ORIGIN[1] + 0.3))
    problems = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        rt = fp.Reference()
        if ref not in REF_POS:
            rt.SetVisible(False)
            rt.SetLayer(F_FAB)
            continue
        x, y, rot = REF_POS[ref]
        rt.SetLayer(F_SILK)
        rt.SetVisible(True)
        rt.SetTextSize(pcbnew.VECTOR2I(int(0.6 * MMI), int(0.6 * MMI)))
        rt.SetTextThickness(int(0.1 * MMI))
        rt.SetKeepUpright(True)
        rt.SetTextAngleDegrees(rot)
        rt.SetPosition(b.P(x, y))
        texts.append((ref, tbox(ref, x, y, 0.6, rot)))
    # self-check of every silk text: not on a pad, not under a part, not on another text / mark / via, inside the board
    for k, (name, bb) in enumerate(texts):
        if bb[0] < 0.3 or bb[1] < 0.25 or bb[2] > W - 0.3 or bb[3] > H - 0.25:
            problems.append(f"{name}: too close to the board edge")
        for pref, pb in pads:
            if pref in ("H1", "H2"):                                  # round pad: circle test
                hx, hy = PLACE[pref][:2]
                nx, ny = min(max(hx, bb[0]), bb[2]), min(max(hy, bb[1]), bb[3])
                if (nx - hx) ** 2 + (ny - hy) ** 2 < 1.95 ** 2:
                    problems.append(f"{name}: on the pad of {pref}")
            elif _hit(bb, pb, 0.05):
                problems.append(f"{name}: on / next to a pad of {pref}")
                break
        for r2, c in bodies.items():
            if r2[0] not in "JH" and _hit(bb, c, 0.0):               # connector legends sit inside the connector courtyards
                problems.append(f"{name}: under {r2}")
        for n2, o in texts[k + 1:]:
            if _hit(bb, o, 0.05):
                problems.append(f"{name}: overlaps text {n2}")
        if any(_hit(bb, o, 0.05) for o in kept):
            problems.append(f"{name}: overlaps footprint silk")
        if any(_hit(bb, v, -0.02) for v in vias):
            problems.append(f"{name}: over a via")
    fab_only = sorted((r for r in PLACE if r not in REF_POS and r not in ("H1", "H2")), key=lambda r: (r[0], int("".join(ch for ch in r if ch.isdigit()))))
    return fab_only, problems, [bb for _, bb in texts]


def main():
    b = new_board()
    stage = sys.argv[sys.argv.index("--stage") + 1] if "--stage" in sys.argv else "all"
    if stage != "place":
        route(b)
        pours(b)
        for k, v in stitching(b).items():
            print(f"  stitching {k}: {v} vias")
        fab_only, problems, boxes = silkscreen(b)
        print(f"  designators on F.Fab only ({len(fab_only)}):", " ".join(fab_only))
        for q in problems:
            print("  SILK PROBLEM:", q)
        for k, v in grid_stitching(b, boxes).items():
            print(f"  stitching {k}: {v} vias")
    b.save(fill=stage != "place")
    print("saved", PCB)


if __name__ == "__main__":
    main()
