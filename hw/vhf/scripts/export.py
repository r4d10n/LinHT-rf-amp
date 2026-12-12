#!/usr/bin/env python3
"""Fabrication / documentation outputs of LinHT-rf-amp-vhf into out/ (python3, kicad-cli)."""
import csv
import io
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "LinHT-rf-amp-vhf"
SCH, PCB = os.path.join(HERE, NAME + ".kicad_sch"), os.path.join(HERE, NAME + ".kicad_pcb")
OUT = os.path.join(HERE, "out")
ORIGIN, W, H = (100.0, 100.0), 42.5, 20.0


def run(*cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"FAILED: {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def schematic():
    pdf = os.path.join(OUT, NAME + "-schematic.pdf")
    run("kicad-cli", "sch", "export", "pdf", "-o", pdf, SCH)
    run("pdftoppm", "-r", "200", "-png", "-singlefile", pdf, os.path.join(OUT, NAME + "-schematic"))
    run("kicad-cli", "sch", "erc", "--severity-all", "--format", "report", "-o", os.path.join(OUT, "erc.rpt"), SCH, check=False)
    run("kicad-cli", "sch", "erc", "--severity-all", "--format", "json", "-o", os.path.join(OUT, "erc.json"), SCH, check=False)


def bom():
    raw = run("kicad-cli", "sch", "export", "bom", "--fields", "Reference,Value,MPN,Manufacturer,LCSC,Footprint,${DNP},Description",
              "--labels", "Ref,Value,MPN,Manufacturer,LCSC,Footprint,DNP,Description", "-o", os.path.join(OUT, "bom_tmp.csv"), SCH)
    rows = list(csv.DictReader(open(os.path.join(OUT, "bom_tmp.csv"), newline="")))
    os.remove(os.path.join(OUT, "bom_tmp.csv"))

    def key(r):
        ref = r["Ref"]
        i = next(k for k, ch in enumerate(ref) if ch.isdigit())
        num = "".join(ch for ch in ref[i:] if ch.isdigit())
        return (ref[:i], int(num), ref)
    rows.sort(key=key)
    for r in rows:
        r["DNP"] = "DNP" if r["DNP"] else ""
    with open(os.path.join(OUT, NAME + "-bom.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Ref", "Value", "MPN", "Manufacturer", "LCSC", "Footprint", "DNP", "Description"])
        w.writeheader()
        w.writerows(rows)
    # grouped variant for ordering
    groups = {}
    for r in rows:
        groups.setdefault((r["Value"], r["MPN"], r["Manufacturer"], r["LCSC"], r["Footprint"], r["DNP"]), []).append(r["Ref"])
    with open(os.path.join(OUT, NAME + "-bom-grouped.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Refs", "Qty", "Value", "MPN", "Manufacturer", "LCSC", "Footprint", "DNP"])
        for (val, mpn, man, lcsc, fp, dnp), refs in groups.items():
            w.writerow([" ".join(refs), len(refs), val, mpn, man, lcsc, fp, dnp])
    return len(rows)


def fab():
    g = os.path.join(OUT, "gerbers")
    shutil.rmtree(g, ignore_errors=True)
    os.makedirs(g)
    run("kicad-cli", "pcb", "export", "gerbers", "-o", g + "/", "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask", "--no-protel-ext", PCB)
    run("kicad-cli", "pcb", "export", "drill", "-o", g + "/", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th",
        "--generate-map", "--map-format", "gerberx2", PCB)
    z = os.path.join(OUT, NAME + "-gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(g)):
            zf.write(os.path.join(g, fn), fn)
    run("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "-o", os.path.join(OUT, NAME + "-pos.csv"), PCB)
    run("kicad-cli", "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "report", "-o", os.path.join(OUT, "drc.rpt"), PCB, check=False)
    run("kicad-cli", "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", os.path.join(OUT, "drc.json"), PCB, check=False)
    return sorted(os.listdir(g))


def models():
    org = f"{ORIGIN[0] + W / 2}x{ORIGIN[1] + H / 2}mm"      # board centre -> mechanical frame (x east, y north, z up from the bottom face)
    run("kicad-cli", "pcb", "export", "step", "--force", "--subst-models", "--user-origin", org, "-o", os.path.join(OUT, NAME + ".step"), PCB, check=False)
    run("kicad-cli", "pcb", "export", "vrml", "--force", "--units", "mm", "--user-origin", org, "-o", os.path.join(OUT, NAME + ".wrl"), PCB, check=False)
    for f in (NAME + ".step", NAME + ".wrl"):
        assert os.path.getsize(os.path.join(OUT, f)) > 10000, f


def renders():
    r = os.path.join(OUT, "render")
    os.makedirs(r, exist_ok=True)
    common = ["--quality", "high", "--background", "opaque", "-w", "2400", "-h", "1500"]
    run("kicad-cli", "pcb", "render", *common, "--side", "top", "--zoom", "0.9", "-o", os.path.join(r, "top.png"), PCB)
    run("kicad-cli", "pcb", "render", *common, "--side", "bottom", "--zoom", "0.9", "-o", os.path.join(r, "bottom.png"), PCB)
    run("kicad-cli", "pcb", "render", *common, "--side", "top", "--rotate", "-50,0,-25", "--perspective", "--zoom", "0.85", "-o", os.path.join(r, "angled.png"), PCB)
    run("kicad-cli", "pcb", "render", *common, "--side", "top", "--rotate", "-55,0,155", "--perspective", "--zoom", "0.85", "-o", os.path.join(r, "angled_rear.png"), PCB)


def plots():
    p = os.path.join(OUT, "plots")
    os.makedirs(p, exist_ok=True)
    layers = {"L1_F.Cu": "F.Cu", "L2_In1.Cu": "In1.Cu", "L3_In2.Cu": "In2.Cu", "L4_B.Cu": "B.Cu", "F.SilkS": "F.SilkS", "B.SilkS": "B.SilkS",
              "F.Mask": "F.Mask", "B.Mask": "B.Mask", "F.Paste": "F.Paste", "assembly_top_F.Fab": "F.Fab,F.CrtYd",
              "top_composite": "F.Cu,F.Mask,F.SilkS", "bottom_composite": "B.Cu,B.Mask,B.SilkS"}
    for name, ls in layers.items():
        svg = os.path.join(p, name + ".svg")
        run("kicad-cli", "pcb", "export", "svg", "--layers", ls + ",Edge.Cuts", "--page-size-mode", "2", "--exclude-drawing-sheet",
            "--drill-shape-opt", "2", "-o", svg, PCB)
        run("rsvg-convert", "-z", "14", "-b", "white", "-o", os.path.join(p, name + ".png"), svg)
    run("kicad-cli", "pcb", "export", "pdf", "--layers", "F.Fab,F.CrtYd,Edge.Cuts", "--include-border-title", "-o", os.path.join(OUT, NAME + "-assembly-top.pdf"), PCB, check=False)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1:] or ["schematic", "bom", "fab", "models", "renders", "plots"]
    for wname in what:
        res = globals()[wname]()
        print("export", wname, "ok", res if res is not None else "")
