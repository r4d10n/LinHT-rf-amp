#!/usr/bin/env python3
"""Junction-to-ambient thermal chain for a PA module in its enclosure.

    python3 mech/thermal_chain.py mech/uhf.json --power 3.6 --theta-board 10.27,7.45 \
            --labels "open vias,Cu-filled vias" --out mech/out/uhf

chain: junction --thetaJC(20 K/W, datasheet stage 2)--> exposed pad
       --theta_board (tools/thermal/board_fd.py on the real copper, incl. TIM)--> pedestal
       --finned base + lid to still air (tools/thermal/heatsink.py)--> ambient
Reports steady state and TX/RX duty-cycle transients.  First-order: +/-20 % on the
convection part; the board term comes from the FD solver.
"""
import argparse, json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "thermal"))
from heatsink import FinnedSink

THETA_JC = 20.0     # K/W, GRF5604 datasheet (stage 2)
TJ_MAX = 190.0      # degC absolute maximum
TJ_REL = 150.0      # degC, target for long-term reliability
T_TOUCH = 60.0      # degC, comfortable case temperature for a handheld accessory

ap = argparse.ArgumentParser()
ap.add_argument("cfg"); ap.add_argument("--power", type=float, required=True)
ap.add_argument("--theta-board", required=True); ap.add_argument("--labels", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tx", type=float, default=60); ap.add_argument("--amb", default="25,40,50")
a = ap.parse_args()
summ = json.load(open(os.path.join(os.path.dirname(os.path.abspath(a.cfg)), "out", json.load(open(a.cfg))["name"], "summary.json")))
p, d, m = summ["params"], summ["dims"], summ["mass_g"]
L, W = d["outer_x"], d["outer_y"]
wall_h = d["z_top"] + p["gap"] + p["floor_t"]
extra = L * W + 2 * (L + W) * wall_h                         # lid top + side walls
# heat capacity of everything that is not the finned plate: walls/pedestal/lid Al + board + connectors
fin_plate_g = (L * W * p["floor_t"] + p["n_fins"] * p["fin_h"] * p["fin_t"] * L) * 2.7e-3
c_extra = max(m["base"] - fin_plate_g, 0) * 0.896 + m["lid"] * 0.896 + 1.5 * 1.1 + 2 * 2.5 * 0.38   # J/K
hs = FinnedSink(length=L, width=W, base_t=p["floor_t"], fin_h=p["fin_h"], fin_t=p["fin_t"], n_fins=p["n_fins"],
                extra_area_mm2=extra, extra_heat_capacity=c_extra)
P = a.power
tb = [float(x) for x in a.theta_board.split(",")]; labels = a.labels.split(",")
ambs = [float(x) for x in a.amb.split(",")]
out = [f"# Thermal chain: {p['name']} module, {P:.1f} W dissipated in the PA\n",
       f"Enclosure {L:.1f} x {W:.1f} x {d['height']:.1f} mm, base {m['base']:.1f} g + lid {m['lid']:.1f} g (6061), "
       f"{p['n_fins']} fins {p['fin_h']} mm, gap {d['fin_gap']:.1f} mm; heat capacity {hs.heat_capacity():.1f} J/K.\n",
       f"Junction-to-case {THETA_JC:.0f} K/W (datasheet). Still air, fins vertical, black anodised.\n",
       "\n## Continuous carrier (steady state)\n",
       "| ambient | case rise | case temp | " + " | ".join(f"Tj, {l}" for l in labels) + " |", "|---|---|---|" + "---|" * len(labels)]
res = dict(power=P, heat_capacity=hs.heat_capacity(), steady=[], duty=[])
for Ta in ambs:
    dT = hs.rise(P, Ta + 273.15)
    tj = [Ta + dT + P * (t + THETA_JC) for t in tb]
    out.append(f"| {Ta:.0f} C | {dT:.0f} K ({dT / P:.1f} K/W) | {Ta + dT:.0f} C | " + " | ".join(f"{x:.0f} C" for x in tj) + " |")
    res["steady"].append(dict(amb=Ta, case_rise=dT, tj=tj))
out += [f"\n## TX/RX cycling ({a.tx:.0f} s transmit bursts), ambient 40 C, periodic steady state\n",
        "| duty | peak case temp | " + " | ".join(f"peak Tj, {l}" for l in labels) + " |", "|---|---|" + "---|" * len(labels)]
fig, ax = plt.subplots(figsize=(8, 4.2))
for duty in (1.0, 0.5, 0.33, 0.2):
    if duty < 1:
        t_rx = a.tx * (1 - duty) / duty
        t, T = hs.transient(P, a.tx, t_rx, n_cycles=max(8, int(3600 / (a.tx + t_rx))), T_amb=313.15, dt=1.0)
        pk = T[-int((a.tx + t_rx) / 1.0) - 1:].max()
    else:
        t, T = hs.transient(P, 3600, 0, n_cycles=1, T_amb=313.15, dt=1.0)
        pk = T[-1]
    ax.plot(t / 60, 40 + T, label=f"{duty * 100:.0f} % duty")
    tj = [40 + pk + P * (x + THETA_JC) for x in tb]
    out.append(f"| {duty * 100:.0f} % | {40 + pk:.0f} C | " + " | ".join(f"{x:.0f} C" for x in tj) + " |")
    res["duty"].append(dict(duty=duty, case_peak=40 + pk, tj=tj))
ax.axhline(T_TOUCH, color="gray", ls=":", lw=1); ax.text(0.5, T_TOUCH + 1, "60 C touch guide", fontsize=8, color="gray")
ax.set_xlabel("time [min]"); ax.set_ylabel("case temperature [C]"); ax.set_xlim(0, 60); ax.grid(alpha=.3); ax.legend()
ax.set_title(f"{p['name']} module case temperature, {P:.1f} W, 40 C still air, {a.tx:.0f} s TX bursts")
# time to limits from cold, continuous TX
t, T = hs.transient(P, 3600, 0, n_cycles=1, T_amb=313.15, dt=1.0)
def t_to(lim):
    i = np.argmax(40 + T >= lim); return None if (40 + T).max() < lim else float(t[i])
res["time_to_60C_case_s"] = t_to(T_TOUCH)
worst = max(tb)
tj_cap_case = TJ_REL - P * (worst + THETA_JC)
res["case_limit_for_tj150"] = tj_cap_case; res["time_to_tj150_s"] = t_to(tj_cap_case)
out += ["", f"From a 40 C cold start with continuous TX: case reaches {T_TOUCH:.0f} C after "
        f"{res['time_to_60C_case_s'] and round(res['time_to_60C_case_s'])} s; Tj reaches {TJ_REL:.0f} C ({labels[tb.index(worst)]}) "
        f"when the case is at {tj_cap_case:.0f} C, after {res['time_to_tj150_s'] and round(res['time_to_tj150_s'])} s.",
        f"Absolute maximum Tj is {TJ_MAX:.0f} C.", ""]
os.makedirs(a.out, exist_ok=True)
fig.tight_layout(); fig.savefig(os.path.join(a.out, "thermal_duty.png"), dpi=130)
open(os.path.join(a.out, "thermal_chain.md"), "w").write("\n".join(out))
json.dump(res, open(os.path.join(a.out, "thermal_chain.json"), "w"), indent=1)
print("\n".join(out))
