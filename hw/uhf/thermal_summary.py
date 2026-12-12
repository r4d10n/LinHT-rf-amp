#!/usr/bin/env python3
"""Collect the board_fd.py runs of build.sh into out/thermal/summary.{json,md}."""
import json
import os

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
spec = yaml.safe_load(open(os.path.join(HERE, "design_spec.yaml")))
target = spec["thermal_mechanical"]["base_to_heatsink_target_k_per_w"]
cases = [("open_vias", "EP vias open (plated barrels only), TIM 3 W/mK 0.25 mm"),
         ("solder_filled", "all vias solder-filled (55 W/mK), TIM 3 W/mK 0.25 mm"),
         ("copper_filled", "all vias copper-filled (385 W/mK), TIM 3 W/mK 0.25 mm"),
         ("solder_filled_thin_tim", "vias solder-filled, TIM 5 W/mK 0.10 mm"),
         ("copper_filled_thin_tim", "vias copper-filled, TIM 5 W/mK 0.10 mm")]
rows = []
for key, text in cases:
    r = json.load(open(os.path.join(HERE, "out", "thermal", key + ".json")))
    rows.append(dict(case=key, description=text, power_w=r["power"], theta_pad_to_sink_k_per_w=round(r["theta_pad_to_sink"], 2),
                     pad_rise_mean_k=round(r["t_pad_mean"], 1), pad_rise_max_k=round(r["t_pad_max"], 1),
                     bottom_hot_spot_rise_k=round(r["t_bottom_max"], 1), heat_into_sink_fraction=round(r["q_sink_fraction"], 3),
                     n_plated_holes=r["n_vias"], meets_target=r["theta_pad_to_sink"] <= target))
json.dump(dict(target_k_per_w=target, sink="bare bottom land 10 x 10 mm under U1 through the TIM, isothermal", results=rows),
          open(os.path.join(HERE, "out", "thermal", "summary.json"), "w"), indent=1)
with open(os.path.join(HERE, "out", "thermal", "summary.md"), "w") as f:
    f.write("# Board thermal model: U1 exposed pad -> heatsink face\n\n")
    f.write(f"tools/thermal/board_fd.py on the final board, 3.6 W (device worst case) into the EP; spec target {target} K/W.\n\n")
    f.write("| case | theta pad->sink [K/W] | pad rise mean / max [K] | bottom hot spot [K] | target met |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['description']} | {r['theta_pad_to_sink_k_per_w']} | {r['pad_rise_mean_k']} / {r['pad_rise_max_k']} | {r['bottom_hot_spot_rise_k']} | {'yes' if r['meets_target'] else 'NO'} |\n")
for r in rows:
    print(f"   {r['description']:<62} theta = {r['theta_pad_to_sink_k_per_w']:5.2f} K/W   (target {target}: {'met' if r['meets_target'] else 'NOT met'})")
