#!/usr/bin/python3.12
"""Board conduction model of the final layout (tools/thermal/board_fd.py) -> out/thermal/.

Heat: die_design power from design_spec.yaml into the U1 exposed pad.  Sink: the bare bottom land through a 3 W/mK,
0.25 mm interface layer into an isothermal heat sink.  Cases:
  open_vias                       as fabricated, 20 um barrel plating, no fill
  solder_fill_k55_all_vias        the tool's --via-fill 55 (fills EVERY via - optimistic)
  solder_fill_EP_vias_only        only the 9 EP vias wick solder (what reflow can actually do)
  open_vias_inner_0.5oz           sensitivity: 17.5 um inner copper instead of the 35 um of the stackup
  solder_fill_EP_only_TIM_0.1mm   sensitivity: 0.1 mm interface layer (grease / thin pad on a flat boss)
  refined_copper_plated_shut_EP_vias   the 9 EP vias copper-filled and plated over (via-in-pad process)
  refined_*                       same cases with every barrel spread over the grid cells its annulus really covers.
                                  board_fd.py lumps a barrel into ONE 0.1 mm cell, which adds an artificial constriction
                                  resistance in the 35 um copper around each via (pessimistic); the total barrel
                                  conductance is unchanged.  Done here by feeding the tool sub-barrels, the tool itself
                                  is not modified.
"""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "thermal"))
import board_fd
import yaml

NAME = "LinHT-rf-amp-vhf"
meta = json.load(open(os.path.join(HERE, "out", "build_meta.json")))
spec = yaml.safe_load(open(os.path.join(HERE, "design_spec.yaml")))
P = spec["thermal"]["dissipation_w"]["die_design"]
land = tuple(meta["land"])
out = os.path.join(HERE, "out", "thermal")
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()                       # snapshot, so that a rebuild during the run cannot mix board versions
for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru"):
    shutil.copy(os.path.join(HERE, NAME + ext), tmp)
pcb = os.path.join(tmp, NAME + ".kicad_pcb")

_info = board_fd.board_info
EP = [(meta["U1"][0] + dx, meta["U1"][1] + dy) for dx in (-0.55, 0, 0.55) for dy in (-0.55, 0, 0.55)]


def spread(vias, dx=0.1, plating=0.020):
    """split every barrel into equal sub-barrels at the centres of the cells inside its outer radius"""
    out_ = []
    for (x, y, d) in vias:
        r = d / 2 + plating
        i0, j0 = int(x / dx), int(y / dx)
        cells = [(i, j) for i in range(i0 - 6, i0 + 7) for j in range(j0 - 6, j0 + 7)
                 if ((i + 0.5) * dx - x) ** 2 + ((j + 0.5) * dx - y) ** 2 <= r * r] or [(i0, j0)]
        area = (d / 2 + plating) ** 2 - (d / 2) ** 2                 # / pi
        dsub = (area / len(cells) - plating ** 2) / plating           # pseudo-drill with 1/n of the barrel cross-section
        if dsub <= 0:                                                 # cannot be represented: keep the lumped barrel
            out_.append((x, y, d))
            continue
        out_ += [((i + 0.5) * dx, (j + 0.5) * dx, dsub) for i, j in cells]
    return out_


def make_info(k_fill=None, refined=False, plating=0.020, dx=0.1):
    """board_info wrapper: optional fill of the 9 EP vias only (extra pseudo-barrels with the fill's k*A) and optional
    spreading of every barrel over its annulus (refined)."""
    def f(path):
        i = _info(path)
        vias = spread(list(i["vias"])) if refined else list(i["vias"])
        if k_fill:
            for (x, y) in EP:
                if refined:      # fill = the cells inside the 0.3 mm hole
                    i0, j0 = int(x / dx), int(y / dx)
                    cells = [(a_, b_) for a_ in range(i0 - 3, i0 + 4) for b_ in range(j0 - 3, j0 + 4)
                             if ((a_ + 0.5) * dx - x) ** 2 + ((b_ + 0.5) * dx - y) ** 2 <= 0.15 ** 2]
                else:
                    cells = [None]
                # (d/2 + p)^2 - (d/2)^2 = k_fill * 0.15^2 / (385 n)  ->  pseudo-drill d of one sub-barrel
                d = ((k_fill * 0.15 ** 2 / board_fd.K_CU / len(cells)) - plating ** 2) / plating
                vias += [(x, y, d)] if cells == [None] else [((a_ + 0.5) * dx, (b_ + 0.5) * dx, d) for a_, b_ in cells]
        i["vias"] = vias
        return i
    return f


cases = {
    "open_vias": dict(),
    "solder_fill_k55_all_vias": dict(via_fill=55.0),
    "solder_fill_EP_vias_only": dict(_ep=55.0),
    "open_vias_inner_0.5oz": dict(cu_t=(0.035, 0.0175, 0.0175, 0.035)),
    "solder_fill_EP_only_TIM_0.1mm": dict(_ep=55.0, tim_t=0.1),
    "refined_open_vias": dict(_spread=True),
    "refined_solder_fill_EP_vias_only": dict(_ep=55.0, _spread=True),
    "refined_solder_fill_EP_only_TIM_0.1mm": dict(_ep=55.0, _spread=True, tim_t=0.1),
    "refined_copper_plated_shut_EP_vias": dict(_ep=385.0, _spread=True),
}
only = sys.argv[1:]
summary = {}
if only and os.path.exists(os.path.join(out, "summary.json")):
    summary = json.load(open(os.path.join(out, "summary.json")))["cases"]
for name, kw in cases.items():
    if only and name not in only:
        continue
    kw = dict(kw)
    ep = kw.pop("_ep", None)
    tim_t = kw.pop("tim_t", 0.25)
    sp = kw.pop("_spread", False)
    board_fd.board_info = make_info(ep, sp) if (ep or sp) else _info
    r = board_fd.solve(pcb, "U1", "17", P, land, 3.0, tim_t, out=os.path.join(out, name), **kw)
    r.pop("T")
    summary[name] = dict(theta_pad_to_sink_K_per_W=round(r["theta_pad_to_sink"], 2), pad_rise_K=round(r["t_pad_mean"], 1),
                         q_sink_fraction=round(r["q_sink_fraction"], 3), dielectric_mm=r["dielectric"], n_barrels=r["n_vias"], power_W=P,
                         sink_patch_board_mm=land, tim=f"3 W/mK, {tim_t} mm", options={k: v for k, v in kw.items()}, ep_fill_k=ep, barrels_spread_over_annulus=sp)
    print(name, summary[name], flush=True)
target = 6.0
json.dump(dict(target_K_per_W=target, spec_requirement=spec["thermal"]["requirements"][0], cases=summary), open(os.path.join(out, "summary.json"), "w"), indent=1)
shutil.rmtree(tmp, ignore_errors=True)
