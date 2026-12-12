#!/usr/bin/env python3
"""Write LinHT-rf-amp-uhf.kicad_pro: board rules and net classes that match what build_pcb.py routes.

Derived from the root project's .kicad_pro (same ERC / DRC severities - nothing is waived), with
  * net classes for the nets of design_spec.yaml,
  * minimum hole-to-hole 0.20 mm (the 16-via EP array has 0.45 mm pitch, 0.25 mm drill -> 0.20 mm web),
  * minimum track 0.15 mm, minimum via 0.45 / 0.25 mm (EP array) - JLCPCB 4-layer capabilities.
"""
import json
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
NAME = "LinHT-rf-amp-uhf"

# class -> (clearance, track width, via dia, via drill, nets, schematic colour)
CLASSES = {
    "RF50": (0.30, 0.35, 0.6, 0.3, ["RF_IN_CONN", "RF_IN_PAD", "RF_IN_M", "RF_M", "RF_F1", "RF_F2", "RF_ANT"], "rgb(132, 0, 132)"),
    "RF": (0.15, 0.25, 0.6, 0.3, ["RF_IN_PIN", "VCC1_PIN", "DET_A"], "rgb(180, 0, 100)"),
    "RF_PWR": (0.15, 0.90, 0.6, 0.3, ["RF_OUT_PIN"], "rgb(200, 0, 0)"),
    "Power": (0.20, 0.50, 0.6, 0.3, ["VIN", "+5V_PA"], "rgb(200, 80, 0)"),
}


def main():
    p = json.load(open(os.path.join(ROOT, "LinHT-rf-amp.kicad_pro")))
    from tools.kigen.sch import _NS
    p["meta"]["filename"] = NAME + ".kicad_pro"
    p["sheets"] = [[str(uuid.uuid5(_NS, NAME)), "Root"]]
    default = dict(p["net_settings"]["classes"][0])
    default.update(clearance=0.15, track_width=0.2, via_diameter=0.6, via_drill=0.3)
    classes = [default]
    assign = {}
    for prio, (name, (cl, tw, vd, vdr, nets, col)) in enumerate(CLASSES.items()):
        classes.append({"clearance": cl, "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": prio,
                        "schematic_color": col, "track_width": tw, "via_diameter": vd, "via_drill": vdr})
        for n in nets:
            # nets named by a local label on the root sheet carry a leading "/", power-symbol nets do not
            assign[n if n in ("+5V_PA", "GND") else "/" + n] = [name]
    p["net_settings"]["classes"] = classes
    p["net_settings"]["netclass_assignments"] = assign
    p["net_settings"]["netclass_patterns"] = []
    r = p["board"]["design_settings"]["rules"]
    r.update(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.45, min_through_hole_diameter=0.25,
             min_via_annular_width=0.1, min_hole_to_hole=0.2, min_hole_clearance=0.2, min_copper_edge_clearance=0.3,
             min_text_height=0.6, min_text_thickness=0.08, min_silk_clearance=0.0)
    p["board"]["design_settings"]["track_widths"] = [0.0, 0.2, 0.25, 0.35, 0.5, 0.9]
    p["board"]["design_settings"]["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    p["board"]["design_settings"]["drc_exclusions"] = []
    p["erc"]["erc_exclusions"] = []
    p["schematic"]["plot_directory"] = "out/"
    with open(os.path.join(HERE, NAME + ".kicad_pro"), "w") as f:
        json.dump(p, f, indent=2, sort_keys=True)
        f.write("\n")
    print("project file written")


if __name__ == "__main__":
    main()
