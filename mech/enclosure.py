#!/usr/bin/env python3
"""Parametric heatsink-base + lid enclosure for the LinHT GRF5604 PA modules (CadQuery).

Frame (shared with the board VRML/STEP export): origin at the board centre,
x east (RF in at -x, RF out at +x), y north, z up, z = 0 at the board bottom.

Concept
  * Base (6061, CNC, black anodised): finned plate that is also the enclosure floor.
    A pedestal rises under the PA and touches the bare-copper thermal land on the
    board bottom through a thin gap-filler pad.  M2 bosses carry the board.
    Long side walls locate the board; the ends are notched for the edge-launch SMAs.
  * Lid (6061 or sheet/printed for lab use): closes the top, posts clamp the board
    onto the bosses with the same M2 screws; slot for the bias/control header.

    python3 mech/enclosure.py mech/uhf.json        -> mech/out/uhf/*.step, *.stl, summary.json
"""
import json
import os
import sys

import cadquery as cq

DEFAULTS = dict(
    name="module",
    board_w=36.0, board_h=20.0, board_t=1.0,
    holes=[[-15.5, 7.5], [15.5, -7.5]],         # M2 mounting holes (board frame)
    pa_xy=[-3.0, 0.0], pedestal=[9.0, 9.0],     # pedestal centre + size under the PA
    tim_t=0.25,                                  # gap-filler thickness
    gap=1.3,                                     # board bottom to base floor
    floor_t=2.2,                                 # base plate thickness
    wall=1.6, clearance=0.25,                    # side wall thickness, board-to-wall clearance
    fin_h=7.0, fin_t=1.2, n_fins=7,              # fins run along x on the underside
    top_clear=3.4,                               # tallest top-side part + margin (lid inner height)
    lid_t=1.2,
    sma=[[-1, 0.0], [1, 0.0]],                   # (end sign, y) of edge SMA connectors
    sma_notch_w=10.2, sma_notch_below=4.0,       # notch width, depth below the board bottom
    header=None,                                 # [x0, y0, x1, y1] header outline (board frame) or None
    header_pocket=3.2,                           # relief depth under through-hole header pins
    boss_d=4.6, screw_d=2.2, tap_d=1.6,
    extra_pockets=[],
    lid_posts=[],                                # [[x, y, d], ...] lid pillars pressing on bare board area (clamp near the PA)                            # [[x0,y0,x1,y1,depth], ...] reliefs in the floor
)


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def build(p):
    p = {**DEFAULTS, **p}
    bw, bh, bt = p["board_w"], p["board_h"], p["board_t"]
    wall, cl = p["wall"], p["clearance"]
    ox, oy = bw / 2 + cl + wall, bh / 2 + cl + wall          # outer half-size
    z_floor = -p["gap"]
    z_base_bot = z_floor - p["floor_t"]
    z_lid_in = bt + p["top_clear"]
    z_top = z_lid_in + p["lid_t"]

    # ---------------- base
    base = box(-ox, -oy, z_base_bot, ox, oy, z_floor)
    # long side walls up to the board top
    for sy in (-1, 1):
        y0, y1 = sorted((sy * (bh / 2 + cl), sy * oy))
        base = base.union(box(-ox, y0, z_floor, ox, y1, bt))
    # end walls up to the board bottom level, notched for SMA
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (bw / 2 + cl), sx * ox))
        base = base.union(box(x0, -oy, z_floor, x1, oy, bt))
    for sx, y in p["sma"]:
        x0, x1 = sorted((sx * (bw / 2 - 0.01), sx * (ox + 1)))
        base = base.cut(box(x0, y - p["sma_notch_w"] / 2, -p["sma_notch_below"], x1, y + p["sma_notch_w"] / 2, bt + 1))
        # relief in the floor for the connector's lower legs / solder
        xr0, xr1 = sorted((sx * (bw / 2 - 5.5), sx * (bw / 2 + cl)))
        base = base.cut(box(xr0, y - p["sma_notch_w"] / 2, -p["sma_notch_below"], xr1, y + p["sma_notch_w"] / 2, z_floor + 0.01))
    # bosses
    for (hx, hy) in p["holes"]:
        base = base.union(cq.Workplane("XY").circle(p["boss_d"] / 2).extrude(p["gap"]).translate((hx, hy, z_floor)))
    # pedestal
    px, py = p["pa_xy"]
    pw, ph = p["pedestal"]
    base = base.union(box(px - pw / 2, py - ph / 2, z_floor, px + pw / 2, py + ph / 2, -p["tim_t"]))
    # header relief
    if p["header"]:
        x0, y0, x1, y1 = p["header"]
        base = base.cut(box(x0 - 0.6, y0 - 0.6, -p["header_pocket"], x1 + 0.6, y1 + 0.6, z_floor + 0.01))
    for (x0, y0, x1, y1, d) in p["extra_pockets"]:
        base = base.cut(box(x0, y0, -d, x1, y1, z_floor + 0.01))
    # fins along x on the underside
    n = p["n_fins"]
    if n > 0 and p["fin_h"] > 0:
        pitch = (2 * oy - p["fin_t"]) / (n - 1)
        for i in range(n):
            y0 = -oy + i * pitch
            base = base.union(box(-ox, y0, z_base_bot - p["fin_h"], ox, y0 + p["fin_t"], z_base_bot))
    # tapped holes
    for (hx, hy) in p["holes"]:
        base = base.cut(cq.Workplane("XY").circle(p["tap_d"] / 2).extrude(p["gap"] + p["floor_t"] - 0.4).translate((hx, hy, z_base_bot + 0.4)))
    try:
        base = base.edges("|Z").edges(cq.selectors.BoxSelector((-ox - 0.1, -oy - 0.1, z_base_bot - 0.1), (ox + 0.1, oy + 0.1, bt + 0.1))).fillet(0.01)
    except Exception:
        pass

    # ---------------- lid
    lid = box(-ox, -oy, z_lid_in, ox, oy, z_top)
    for sy in (-1, 1):
        y0, y1 = sorted((sy * (bh / 2 + cl), sy * oy))
        lid = lid.union(box(-ox, y0, bt, ox, y1, z_lid_in))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (bw / 2 + cl), sx * ox))
        lid = lid.union(box(x0, -oy, bt, x1, oy, z_lid_in))
    for sx, y in p["sma"]:
        x0, x1 = sorted((sx * (bw / 2 - 0.01), sx * (ox + 1)))
        lid = lid.cut(box(x0, y - p["sma_notch_w"] / 2, bt - 1, x1, y + p["sma_notch_w"] / 2, bt + p["sma_notch_below"]))
    for (hx, hy) in p["holes"]:
        lid = lid.union(cq.Workplane("XY").circle(p["boss_d"] / 2).extrude(p["top_clear"]).translate((hx, hy, bt)))
        lid = lid.cut(cq.Workplane("XY").circle(p["screw_d"] / 2).extrude(p["top_clear"] + p["lid_t"] + 1).translate((hx, hy, bt - 0.5)))
        lid = lid.cut(cq.Workplane("XY").circle(2.0).extrude(0.7).translate((hx, hy, z_top - 0.6)))  # head recess
    for (x, y, dd) in p["lid_posts"]:
        lid = lid.union(cq.Workplane("XY").circle(dd / 2).extrude(p["top_clear"]).translate((x, y, bt)))
    if p["header"]:
        x0, y0, x1, y1 = p["header"]
        lid = lid.cut(box(x0 - 0.5, y0 - 0.5, bt, x1 + 0.5, y1 + 0.5, z_top + 1))

    # ---------------- small parts
    tim = box(px - pw / 2, py - ph / 2, -p["tim_t"], px + pw / 2, py + ph / 2, 0)
    screws = None
    for (hx, hy) in p["holes"]:
        s = cq.Workplane("XY").circle(0.98).extrude(z_top - 0.6 - (z_base_bot + 0.6)).translate((hx, hy, z_base_bot + 0.6))
        s = s.union(cq.Workplane("XY").circle(1.85).extrude(0.6).translate((hx, hy, z_top - 0.6)))
        screws = s if screws is None else screws.union(s)

    dims = dict(outer_x=2 * ox, outer_y=2 * oy, height=z_top - (z_base_bot - p["fin_h"]),
                z_base_bottom=z_base_bot - p["fin_h"], z_top=z_top, fin_pitch=(2 * oy - p["fin_t"]) / (n - 1) if n > 1 else None,
                fin_gap=((2 * oy - p["fin_t"]) / (n - 1) - p["fin_t"]) if n > 1 else None)
    return dict(base=base, lid=lid, tim=tim, screws=screws), dims, p


def volume_mm3(wp):
    return wp.val().Volume()


def main(cfg_path):
    cfg = json.load(open(cfg_path))
    parts, dims, p = build(cfg)
    out = os.path.join(os.path.dirname(os.path.abspath(cfg_path)), "out", p["name"])
    os.makedirs(out, exist_ok=True)
    asm = cq.Assembly(name=p["name"])
    colors = dict(base=cq.Color(0.08, 0.08, 0.09), lid=cq.Color(0.75, 0.76, 0.78), tim=cq.Color(0.3, 0.5, 0.7), screws=cq.Color(0.6, 0.6, 0.62))
    for k, wp in parts.items():
        cq.exporters.export(wp, os.path.join(out, f"{k}.step"))
        cq.exporters.export(wp, os.path.join(out, f"{k}.stl"), tolerance=0.02, angularTolerance=0.15)
        asm.add(wp, name=k, color=colors[k])
    asm.save(os.path.join(out, "enclosure_assembly.step"))
    summary = dict(dims=dims, mass_g=dict(base=volume_mm3(parts["base"]) * 2.70e-3, lid=volume_mm3(parts["lid"]) * 2.70e-3),
                   params=p)
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in dims.items()}), {k: round(v, 1) for k, v in summary["mass_g"].items()})


if __name__ == "__main__":
    main(sys.argv[1])
