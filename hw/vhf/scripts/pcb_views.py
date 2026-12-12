#!/usr/bin/env python3
"""Review plots of the board: usage pcb_views.py outdir [zoom] [x0 y0 x1 y1 (board mm)]"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HERE, "LinHT-rf-amp-vhf.kicad_pcb")
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
zoom = float(sys.argv[2]) if len(sys.argv) > 2 else 20
crop = [float(v) for v in sys.argv[3:7]] if len(sys.argv) > 6 else None
sets = {"top": "F.Cu,F.Mask,F.SilkS,Edge.Cuts", "topfab": "F.Cu,F.Fab,F.CrtYd,Edge.Cuts", "silk": "F.SilkS,F.Mask,Edge.Cuts", "in1": "In1.Cu,Edge.Cuts", "in2": "In2.Cu,Edge.Cuts", "bot": "B.Cu,B.Mask,B.SilkS,Edge.Cuts"}
want = os.environ.get("VIEWS", "top,topfab").split(",")
for k in want:
    svg = os.path.join(out, k + ".svg")
    subprocess.run(["kicad-cli", "pcb", "export", "svg", "--layers", sets[k], "--page-size-mode", "2", "--exclude-drawing-sheet", "--drill-shape-opt", "2",
                    "-o", svg, PCB], capture_output=True)
    png = os.path.join(out, k + ".png")
    subprocess.run(["rsvg-convert", "-z", str(zoom), "-b", "white", "-o", png, svg], check=True)
    if crop:
        # page-size-mode 2 = board bounding box; SMA footprints overhang the outline, so locate via the known overhang
        import PIL.Image as I
        im = I.open(png); w, h = im.size
        # board is 42 x 20; find scale from image size is unreliable -> use zoom * 96/25.4 px per mm
        k_ = zoom * 96 / 25.4
        offx = float(os.environ.get("OFFX", "0")); offy = float(os.environ.get("OFFY", "0"))
        im.crop((int((crop[0] + offx) * k_), int((crop[1] + offy) * k_), int((crop[2] + offx) * k_), int((crop[3] + offy) * k_))).save(png)
