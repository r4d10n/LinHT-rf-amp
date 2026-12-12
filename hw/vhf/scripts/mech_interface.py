#!/usr/bin/env python3
"""out/mech_interface.json for the mechanical phase (python3 + cadquery).

Frame: origin at the board centre, x east (towards RF OUT), y north (= -KiCad y), z up; z = 0 is the BOTTOM face of the
board, the top face is at z = thickness.  Positions come from the board build (out/build_meta.json), heights from the
bounding boxes of the solids in the exported STEP assembly (same frame)."""
import json
import os

import cadquery as cq

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
m = json.load(open(os.path.join(OUT, "build_meta.json")))
W, H, T = m["W"], m["H"], m["thickness"]


def xy(p):
    """board coordinates (origin top-left, y down) -> mechanical frame"""
    return [round(p[0] - W / 2, 3), round(H / 2 - p[1], 3)]


solids = cq.importers.importStep(os.path.join(OUT, "LinHT-rf-amp-vhf.step")).solids().vals()
boxes = []
for so in solids:
    bb = so.BoundingBox()
    boxes.append((bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))


def solid_at(ref, tol=0.6):
    """bounding box of the solid(s) whose xy centre is at the footprint centre"""
    cx, cy = xy(m["centers"][ref])
    hits = [b for b in boxes if abs((b[0] + b[1]) / 2 - cx) < tol and abs((b[2] + b[3]) / 2 - cy) < tol and b[5] > T + 0.2]
    assert hits, ref
    return [min(b[0] for b in hits), max(b[1] for b in hits), min(b[2] for b in hits), max(b[3] for b in hits), min(b[4] for b in hits), max(b[5] for b in hits)]


def r3(v):
    return [round(x, 3) for x in v]


hdr = [b for b in boxes if b[5] > 8.0][0]
sma = sorted([b for b in boxes if b[1] - b[0] > 15 and b[5] > 4], key=lambda b: b[0])
coils = {}
for ref in ("L4", "L5A", "L5B", "L6", "L7"):
    b = solid_at(ref)
    coils[ref] = dict(center_xy=xy(m["centers"][ref]), bbox_x=r3(b[0:2]), bbox_y=r3(b[2:4]), top_z=round(b[5], 3), height_above_board=round(b[5] - T, 3),
                      note="Coilcraft 0908SQ air core, 1.83 mm nominal / 2.03 mm max body height; keep metal >= 2 mm away from the coils")
smd = {}
for ref in m["centers"]:
    if ref[0] in "JHT" or ref in coils:
        continue
    try:
        smd[ref] = solid_at(ref, tol=0.9)[5] - T
    except AssertionError:
        pass
tallest_smd = max(coils, key=lambda r: coils[r]["top_z"])
land = m["land"]
iface = {
    "units": "mm",
    "frame": "origin at the board centre; x east towards RF OUT (J3); y north (= -KiCad y; the header is on the north edge); z up, z = 0 at the board BOTTOM face, top face at z = thickness",
    "board": {"w": W, "h": H, "thickness": T, "corner_radius": m["corner_radius"], "top_z": T, "bottom_z": 0.0,
              "stackup": "4 layers, 1 oz; L1 / 0.196 prepreg / L2 / 0.248 core / L3 / 0.196 prepreg / L4 (0.80 mm finished)"},
    "mounting_holes_M2": [{"ref": r, "center_xy": xy(m["centers"][r]), "drill": 2.2, "pad_diameter": 3.8, "plated": True, "net": "GND"} for r in ("H1", "H2")],
    "U1": {"center_xy": xy(m["U1"]), "body": "QFN-16 3 x 3 mm", "top_z": round(T + smd.get("U1", 0.78), 3)},
    "heatsink_land_bottom": {"rect_xy_min": xy((land[0], land[3])), "rect_xy_max": xy((land[2], land[1])), "size": [round(land[2] - land[0], 3), round(land[3] - land[1], 3)],
                             "z": 0.0, "surface": "bare copper (solder mask opening), net GND, open via holes (9 x 0.3 mm under U1 + stitching)",
                             "interface": "thermal pad <= 0.5 mm, >= 3 W/mK (model: 0.25 mm, 3 W/mK) onto a flat metal boss / enclosure wall; see out/thermal/summary.json"},
    "sma": {ref: {"center_land_xy": xy(m["sma"][ref]), "board_edge_x": (-W / 2 if ref == "J2" else W / 2), "axis_y": xy(m["sma"][ref])[1],
                  "axis_z": round((sma[i][4] + sma[i][5]) / 2, 3), "bbox_x": r3(sma[i][0:2]), "bbox_y": r3(sma[i][2:4]), "bbox_z": r3(sma[i][4:6]),
                  "part": "Amphenol 132289 edge launch (designed for 1.57 mm boards: on this 0.8 mm board the ground legs need a solder fillet / shim on one side)",
                  "function": "RF IN" if ref == "J2" else "RF OUT"} for i, ref in enumerate(("J2", "J3"))},
    "header_J1": {"type": "1x6 2.54 mm pin header, vertical, top side", "pin1_xy": xy(m["j1_pins"][0]), "pin6_xy": xy(m["j1_pins"][5]),
                  "pin_functions": ["SHUTDOWN", "ENABLE", "V1", "GND", "V2", "GND"],
                  "outline_rect_xy_min": r3([hdr[0], hdr[2]]), "outline_rect_xy_max": r3([hdr[1], hdr[3]]), "top_z": round(hdr[5], 3),
                  "height_above_board": round(hdr[5] - T, 3), "pins_protrude_below": True, "pin_tip_z": round(hdr[4], 3),
                  "protrusion_below_bottom_face": round(-hdr[4], 3),
                  "note": "through-hole: solder joints and pin tails stand proud of the bottom face - the heat sink / base needs a relief here"},
    "tallest_top_side_part": {"ref": "J1", "height_above_board": round(hdr[5] - T, 3), "center_xy": [round((hdr[0] + hdr[1]) / 2, 3), round((hdr[2] + hdr[3]) / 2, 3)],
                              "excluding_connectors": {"ref": tallest_smd, "height_above_board": coils[tallest_smd]["height_above_board"],
                                                       "max_with_tolerance": 2.03, "center_xy": coils[tallest_smd]["center_xy"]},
                              "sma_top_above_board": round(max(b[5] for b in sma) - T, 3), "sma_bottom_below_board": round(-min(b[4] for b in sma), 3)},
    "air_core_coils": coils,
    "other_part_heights_above_board": {k: round(v, 2) for k, v in sorted(smd.items()) if v > 0.9},
    "keep_out_notes": ["no metal within 2 mm above / beside the air-core coils (L4, L5A, L5B, L6, L7): their inductance is part of the tuned network",
                       "bottom side: only the heat-sink land is unmasked; SMA ground legs are soldered on both faces at the four corner lands"],
}
json.dump(iface, open(os.path.join(OUT, "mech_interface.json"), "w"), indent=1)
print(json.dumps(iface, indent=1)[:1800])
