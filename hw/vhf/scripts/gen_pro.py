#!/usr/bin/env python3
"""Write LinHT-rf-amp-vhf.kicad_pro: root project settings as the base, net classes from design_spec.yaml."""
import json
import os
import re

import yaml

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NAME = "LinHT-rf-amp-vhf"

# class: (track width, clearance, schematic colour) - widths are what build_pcb.py routes
CLASSES = {
    "RF_50R": (0.36, 0.2, "rgb(132, 0, 132)"),
    "RF_LOWZ_HIGH_CURRENT": (1.0, 0.2, "rgb(200, 0, 0)"),
    "HIGH_CURRENT": (1.5, 0.2, "rgb(220, 110, 0)"),
    "POWER": (0.4, 0.2, "rgb(200, 150, 0)"),
    "CONTROL": (0.2, 0.2, "rgb(0, 110, 160)"),
    "GND": (0.25, 0.2, "rgba(0, 0, 0, 0.000)"),
}
POWER_NETS = {"GND", "V1", "V2"}      # driven by power symbols -> no sheet prefix


def main():
    spec = yaml.safe_load(open(os.path.join(HERE, "design_spec.yaml")))
    pro = json.load(open(os.path.join(ROOT, "LinHT-rf-amp.kicad_pro")))
    pro["meta"]["filename"] = NAME + ".kicad_pro"
    ns = pro["net_settings"]
    default = [c for c in ns["classes"] if c["name"] == "Default"][0]
    default.update(clearance=0.2, track_width=0.2, via_diameter=0.6, via_drill=0.3)
    classes = [default]
    for prio, (name, (w, cl, col)) in enumerate(CLASSES.items()):
        classes.append({"name": name, "clearance": cl, "track_width": w, "via_diameter": 0.6, "via_drill": 0.3,
                        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": col, "priority": prio,
                        "bus_width": 12, "wire_width": 6, "line_style": 0, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                        "diff_pair_width": 0.2, "microvia_diameter": 0.3, "microvia_drill": 0.1})
    ns["classes"] = classes
    ns["netclass_assignments"] = None
    ns["netclass_patterns"] = [{"netclass": n["cls"], "pattern": n["name"] if n["name"] in POWER_NETS else "/" + n["name"]}
                               for n in spec["nets"]]
    ds = pro["board"]["design_settings"]
    ds["rules"].update(min_clearance=0.15, min_track_width=0.15, min_copper_edge_clearance=0.3, min_hole_clearance=0.25,
                       min_hole_to_hole=0.25, min_via_diameter=0.5, min_via_annular_width=0.1, min_through_hole_diameter=0.3,
                       min_text_height=0.6, min_text_thickness=0.08, min_silk_clearance=0.0, solder_mask_to_copper_clearance=0.0)
    ds["track_widths"] = [0.0, 0.2, 0.36, 0.4, 1.0, 1.5]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    ds["drc_exclusions"] = []
    pro["board"]["design_settings"] = ds
    for k in ("erc_exclusions",):
        if k in pro.get("erc", {}):
            pro["erc"][k] = []
    pro.setdefault("text_variables", {})
    if "schematic" in pro and "page_layout_descr_file" in pro["schematic"]:
        pro["schematic"]["page_layout_descr_file"] = ""
    sch = os.path.join(HERE, NAME + ".kicad_sch")
    m = re.search(r'\(uuid "([^"]+)"\)', open(sch).read()) if os.path.exists(sch) else None
    pro["sheets"] = [[m.group(1), "Root"]] if m else []
    json.dump(pro, open(os.path.join(HERE, NAME + ".kicad_pro"), "w"), indent=2)
    print("project file written")


if __name__ == "__main__":
    main()
