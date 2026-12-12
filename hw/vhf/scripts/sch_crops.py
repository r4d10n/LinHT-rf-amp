#!/usr/bin/env python3
"""Render review crops of the schematic (visual gate)."""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from tools.kigen import verify
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
sch = os.path.join(HERE, "LinHT-rf-amp-vhf.kicad_sch")
crops = {"a_input": (8, 76, 108, 166), "b_pa": (98, 76, 200, 166), "c_match": (190, 76, 284, 166), "d_filter": (274, 76, 382, 166),
         "e_conn_supply": (8, 164, 200, 222), "f_temp_notes": (190, 164, 412, 222), "g_title": (8, 50, 300, 78), "h_tb": (300, 255, 415, 292)}
for k, c in crops.items():
    if len(sys.argv) > 2 and k not in sys.argv[2:]:
        continue
    verify.sch_png(sch, os.path.join(out, k + ".png"), dpi=int(os.environ.get("DPI", 170)), crop=c)
