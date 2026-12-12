#!/usr/bin/env python3
"""Generate the project-local libraries of LinHT-rf-amp-uhf (deterministic).

  Parts.kicad_sym   GRF5604 symbol (redrawn: one visible pin per package pin)
  Parts.pretty/     QFN-16 with the 16-via thermal EP, Coilcraft 0908SQ / 0806SQ air-core coils
  Parts.3dshapes/   STEP models of the two coils (0908SQ copied from the root project, 0806SQ made here)
  sym-lib-table, fp-lib-table

Land patterns: Coilcraft document 617 (0806SQ / 0908SQ "Recommended Land Pattern"):
  0806SQ-16N: A 2.286 +-0.152 (length along the coil axis), B 1.829 +-0.254, C 1.397 +-0.102 (height),
              D 1.96 (pad centre spacing), E 2.6 (pad length), F 0.51 (pad width)
  0908SQ-23N: A 2.235 +-0.152, B 2.134 +-0.152, C 1.829 +-0.203, D 1.90, E 2.8, F 0.64
"""
import os
import shutil
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
from tools.kigen.sexpr import Sym, parse, dump, find, find_all  # noqa: E402

NS = uuid.UUID("5e0f5604-1111-4000-8000-000000000000")


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))


# ------------------------------------------------------------------ symbol
def pin(etype, x, y, ang, name, num, length=2.54):
    return f'''			(pin {etype} line
				(at {x} {y} {ang})
				(length {length})
				(name "{name}"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
				(number "{num}"
					(effects
						(font
							(size 1.27 1.27)
						)
					)
				)
			)'''


def prop(name, val, x, y, hide=False):
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return f'''		(property "{name}" "{val}"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(justify left){h}
			)
		)'''


def make_symbol():
    # Pin numbers / names identical to the root-project symbol (and the datasheet):
    # 1 V_{SHTDN}, 3/4 RFIN, 9/10 RFOUT, 12 BIAS, 13 VCC_{1}, 15 V_{EN2}, 16 V_{EN1}, 2/5/6/7/8/11/14/17 GND.
    # Electrical types changed against the root symbol: RFOUT 9/10 passive (two tied collector pins, fed
    # through L2 - "output" would raise an output-output conflict) and VCC1 passive (fed through L1/R4).
    pins = [
        pin("input", -20.32, 10.16, 0, "V_{SHTDN}", 1),
        pin("input", -20.32, 0, 0, "RFIN", 3),
        pin("input", -20.32, -2.54, 0, "RFIN", 4),
        pin("passive", 20.32, 0, 180, "RFOUT", 10),
        pin("passive", 20.32, -2.54, 180, "RFOUT", 9),
        pin("input", -15.24, 20.32, 270, "V_{EN1}", 16),
        pin("input", -5.08, 20.32, 270, "V_{EN2}", 15),
        pin("passive", 5.08, 20.32, 270, "VCC_{1}", 13),
        pin("input", 15.24, 20.32, 270, "BIAS", 12),
    ]
    for i, n in enumerate((2, 5, 6, 7, 8, 11, 14, 17)):
        pins.append(pin("power_in", -8.89 + 2.54 * i, -12.7, 90, "GND", n))
    body = f'''	(symbol "GRF5604"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
{prop("Reference", "U", -17.78, -11.9)}
{prop("Value", "GRF5604", -17.78, -13.9)}
{prop("Footprint", "Parts:QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias", 0, -17.78, True)}
{prop("Datasheet", "https://www.guerrilla-rf.com/prodFiles/GRF5604/GRF5604DS.pdf", 0, -20.32, True)}
{prop("Description", "High Efficiency 6 Watt Power Amplifier, 100 to 600 MHz, QFN-16 3x3 mm, EP = pin 17", 0, -22.86, True)}
{prop("ki_keywords", "RF power amplifier InGaP HBT", 0, 0, True)}
		(symbol "GRF5604_0_1"
			(rectangle
				(start -17.78 17.78)
				(end 17.78 -10.16)
				(stroke
					(width 0.254)
					(type solid)
				)
				(fill
					(type background)
				)
			)
			(polyline
				(pts
					(xy -5.08 4.445) (xy -5.08 -6.985) (xy 5.08 -1.27) (xy -5.08 4.445)
				)
				(stroke
					(width 0.254)
					(type default)
				)
				(fill
					(type none)
				)
			)
		)
		(symbol "GRF5604_1_1"
{chr(10).join(pins)}
		)
		(embedded_fonts no)
	)'''
    txt = f'''(kicad_symbol_lib
	(version 20241209)
	(generator "kicad_symbol_editor")
	(generator_version "9.0")
{body}
)
'''
    open(os.path.join(HERE, "Parts.kicad_sym"), "w").write(txt)


# ------------------------------------------------------------------ footprints
def fp_header(name, descr, tags, ref_at, val_at):
    return f'''(footprint "{name}"
	(version 20241229)
	(generator "pcbnew")
	(generator_version "9.0")
	(layer "F.Cu")
	(descr "{descr}")
	(tags "{tags}")
	(property "Reference" "REF**"
		(at {ref_at[0]} {ref_at[1]} 0)
		(layer "F.SilkS")
		(uuid "{uid(name, 'ref')}")
		(effects
			(font
				(size 0.8 0.8)
				(thickness 0.12)
			)
		)
	)
	(property "Value" "{name}"
		(at {val_at[0]} {val_at[1]} 0)
		(layer "F.Fab")
		(uuid "{uid(name, 'val')}")
		(effects
			(font
				(size 0.8 0.8)
				(thickness 0.12)
			)
		)
	)
	(attr smd)
'''


def line(name, i, layer, a, b, w):
    return f'''	(fp_line
		(start {a[0]} {a[1]})
		(end {b[0]} {b[1]})
		(stroke
			(width {w})
			(type solid)
		)
		(layer "{layer}")
		(uuid "{uid(name, layer, i)}")
	)
'''


def rect(name, tag, layer, x, y, w):
    pts = [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)]
    return "".join(line(name, f"{tag}{i}", layer, a, b, w) for i, (a, b) in enumerate(zip(pts, pts[1:])))


def coil_footprint(name, descr, D, E, F, A, B, tolA, tolB, model, model_xform=""):
    """Square air-core coil. Coil axis along x; pads are strips of F x E at x = +-D/2."""
    s = fp_header(name, descr, "inductor air core Coilcraft square", (0, -(E / 2 + 0.75)), (0, E / 2 + 0.85))
    # silk: two short ticks outside the strip ends, between the pads (do not touch pad copper)
    sx = round(D / 2 - F / 2 - 0.25, 3)
    sy = round(B / 2 + tolB / 2 + 0.11, 3)
    del sx, sy    # no silk outline: other parts land directly on the strip ends
    # courtyard: maximum body + 0.15 mm.  The strip pads are longer than the body is wide (E > B) and stick
    # out of the courtyard by (E - B) / 2 on purpose: other parts are meant to land on the strip ends.
    cx = round(A / 2 + tolA / 2 + 0.15, 2)
    cy = round(B / 2 + tolB / 2 + 0.15, 2)
    s += rect(name, "c", "F.CrtYd", cx, cy, 0.05)
    s += rect(name, "f", "F.Fab", round(A / 2, 3), round(B / 2, 3), 0.1)
    s += f'''	(fp_text user "${{REFERENCE}}"
		(at 0 0 0)
		(layer "F.Fab")
		(uuid "{uid(name, 'fabref')}")
		(effects
			(font
				(size 0.5 0.5)
				(thickness 0.08)
			)
		)
	)
'''
    for n, x in (("1", -D / 2), ("2", D / 2)):
        s += f'''	(pad "{n}" smd roundrect
		(at {round(x, 3)} 0)
		(size {F} {E})
		(layers "F.Cu" "F.Mask" "F.Paste")
		(roundrect_rratio 0.15)
		(uuid "{uid(name, 'pad', n)}")
	)
'''
    s += f'''	(embedded_fonts no)
	(model "{model}"
		(offset
			(xyz 0 0 0)
		)
		(scale
			(xyz 1 1 1)
		)
		(rotate
			(xyz 0 0 0)
		)
	)
)
'''
    if model_xform:
        s = s.replace("(offset\n\t\t\t(xyz 0 0 0)", "(offset\n\t\t\t(xyz %s)" % model_xform[0]).replace(
            "(rotate\n\t\t\t(xyz 0 0 0)", "(rotate\n\t\t\t(xyz %s)" % model_xform[1])
    open(os.path.join(HERE, "Parts.pretty", name + ".kicad_mod"), "w").write(s)


def make_qfn():
    """Root-project QFN-16 footprint with the EP via pattern changed from 3x3 (0.3 mm drill)
    to 4x4 vias on a 0.45 mm pitch, 0.25 mm drill, 0.45 mm pad (spec: thermal_mechanical.ep_via_array)."""
    name = "QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias"
    tree = parse(open(os.path.join(ROOT, "Parts.pretty", name + ".kicad_mod"), encoding="utf-8").read())
    out = []
    for c in tree:
        if isinstance(c, list) and c and c[0] == "pad" and len(c) > 2 and str(c[2]) == "thru_hole":
            continue
        # drop the IPC courtyard (pads + 0.25 mm = +-2.15 mm): the vendor layout puts the first output shunt
        # capacitor 0.7 mm from the package edge (spec P1), which needs a body-based courtyard (below)
        if isinstance(c, list) and c and c[0] == "fp_line" and find(c, "layer")[1] == "F.CrtYd":
            continue
        out.append(c)
    for c in out:
        if isinstance(c, list) and c and c[0] == "descr":
            c[1] = ("QFN-16 3x3 mm, P0.5 mm, EP 1.7x1.7 mm with 16 thermal vias (4x4, 0.45 mm pitch, 0.25 mm drill), "
                    "GRF5604; derived from the KiCad QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias footprint")
    vias = []
    k = 0
    for iy in range(4):
        for ix in range(4):
            x, y = round(-0.675 + 0.45 * ix, 3), round(-0.675 + 0.45 * iy, 3)
            vias.append([Sym("pad"), "17", Sym("thru_hole"), Sym("circle"),
                         [Sym("at"), Sym(str(x)), Sym(str(y))],
                         [Sym("size"), Sym("0.45"), Sym("0.45")],
                         [Sym("drill"), Sym("0.25")],
                         [Sym("property"), Sym("pad_prop_heatsink")],
                         [Sym("layers"), "*.Cu"],
                         [Sym("remove_unused_layers"), Sym("no")],
                         [Sym("zone_connect"), Sym("2")],
                         [Sym("uuid"), uid(name, "via", k)]])
            k += 1
    out = strip_silk(out)       # stock corner marks would land on the pads of C1 / C7 / C10 / C11
    crt = parse("(x " + rect(name, "c", "F.CrtYd", 1.6, 1.6, 0.05) + ")")[1:]
    crt += silk_marks(name, [("dot", -1.95, -1.50, 0.2)])          # pin 1
    idx = next(i for i, c in enumerate(out) if isinstance(c, list) and c and c[0] == "embedded_fonts")
    out = out[:idx] + crt + vias + out[idx:]
    open(os.path.join(HERE, "Parts.pretty", name + ".kicad_mod"), "w").write(dump(out) + "\n")


# ------------------------------------------------------------------ 3D model
def make_0806_step(path):
    import cadquery as cq
    A, B, C = 2.286, 1.829, 1.397      # length (axis, x), width (y), height (z)
    wire = 0.30
    turns = 6
    pitch = (A - wire) / (turns - 1)
    coil = None
    for i in range(turns):
        x = -A / 2 + wire / 2 + i * pitch
        ring = (cq.Workplane("YZ").workplane(offset=x - wire / 2)
                .rect(B, C - 0.05).extrude(wire)
                .cut(cq.Workplane("YZ").workplane(offset=x - wire / 2 - 0.01).rect(B - 2 * wire, C - 0.05 - 2 * wire).extrude(wire + 0.02))
                .translate((0, 0, (C - 0.05) / 2 + 0.05)))
        coil = ring if coil is None else coil.union(ring)
    # slanted links between turns are omitted; add the two flat terminations (strip length 2.5, width 0.4)
    for sx in (-0.98, 0.98):
        foot = cq.Workplane("XY").box(0.4, 2.5, 0.08).translate((sx, 0, 0.04))
        coil = coil.union(foot)
    cq.exporters.export(coil, path)


# ------------------------------------------------------------------ dense-layout variants of stock footprints
SYSTEM_FP = "/usr/share/kicad/footprints"
# stock footprint -> silk marks to add (in footprint coordinates): ("line", x0, y0, x1, y1, w) / ("dot", x, y, d)
DENSE = {
    "Resistor_SMD:R_0402_1005Metric": [],
    "Capacitor_SMD:C_0402_1005Metric": [],
    "Inductor_SMD:L_0402_1005Metric": [],
    "Inductor_SMD:L_0603_1608Metric": [],
    "Capacitor_SMD:C_0603_1608Metric": [],
    "Capacitor_SMD:C_0805_2012Metric": [],
    "Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B": [("line", -2.90, 0, -2.40, 0, 0.12), ("line", -2.65, -0.25, -2.65, 0.25, 0.12)],
    "Diode_SMD:D_SOD-123F": [("line", -2.22, -0.60, -2.22, 0.60, 0.15)],
    "Diode_SMD:D_SOD-523": [("line", -1.23, -0.40, -1.23, 0.40, 0.15)],
    "Package_TO_SOT_SMD:SOT-23": [],
    "Package_TO_SOT_SMD:SOT-353_SC-70-5": [("dot", -1.85, -0.65, 0.2)],
    # connectors: the stock outline / arrow would print on R7 and under the pin-function legends
    "Connector_Coaxial:SMA_Amphenol_132289_EdgeMount": [],
    "Connector_PinHeader_2.54mm:PinHeader_2x04_P2.54mm_Vertical": [("dot", 0, -1.55, 0.3)],
}


def silk_marks(name, marks):
    out = []
    for k, mk in enumerate(marks):
        if mk[0] == "line":
            out += parse("(x " + line(name, f"mk{k}", "F.SilkS", (mk[1], mk[2]), (mk[3], mk[4]), mk[5]) + ")")[1:]
        else:
            _, x, y, d = mk
            out += parse(f"""(x (fp_circle (center {x} {y}) (end {x + d / 4} {y}) (stroke (width {d / 2}) (type solid))
                (fill yes) (layer "F.SilkS") (uuid "{uid(name, 'mk', k)}")))""")[1:]
    return out


def strip_silk(tree):
    """Remove every graphic on F.SilkS (the Reference property stays)."""
    out = []
    for c in tree:
        if isinstance(c, list) and c and str(c[0]) in ("fp_line", "fp_poly", "fp_circle", "fp_arc", "fp_rect"):
            lay = find(c, "layer")
            if lay is not None and lay[1] == "F.SilkS":
                continue
        out.append(c)
    return out


def make_dense_variants():
    """Copies of the stock KiCad footprints with identical pads, courtyard, fab outline and 3D model but
    without the library silkscreen outline: on this board the parts sit pad-to-pad and the stock outlines
    would print on neighbouring pads.  Polarity / pin-1 marks are re-added as small marks clear of all pads."""
    for fpid, marks in DENSE.items():
        lib, name = fpid.split(":")
        tree = parse(open(os.path.join(SYSTEM_FP, lib + ".pretty", name + ".kicad_mod"), encoding="utf-8").read())
        tree = strip_silk(tree)
        for c in tree:
            if isinstance(c, list) and c and c[0] == "descr":
                c[1] = c[1] + " -- LinHT dense-layout variant: stock silkscreen outline removed"
        idx = next(i for i, c in enumerate(tree) if isinstance(c, list) and c and c[0] == "pad")
        tree = tree[:idx] + silk_marks(name, marks) + tree[idx:]
        open(os.path.join(HERE, "Parts.pretty", name + ".kicad_mod"), "w").write(dump(tree) + "\n")


def main():
    os.makedirs(os.path.join(HERE, "Parts.pretty"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "Parts.3dshapes"), exist_ok=True)
    make_symbol()
    make_qfn()
    make_dense_variants()
    shutil.copyfile(os.path.join(ROOT, "Parts.3dshapes", "Coilcraft-0908SQ-23N.step"),
                    os.path.join(HERE, "Parts.3dshapes", "Coilcraft-0908SQ-23N.step"))
    coil_footprint("0908SQ-23N", "Coilcraft 0908SQ-23N square air-core inductor, land pattern per Coilcraft doc 617 (D 1.90, E 2.8, F 0.64 mm), body 2.24 x 2.13 x 1.83 mm",
                   D=1.90, E=2.8, F=0.64, A=2.235, B=2.134, tolA=0.152, tolB=0.152,
                   model="${KIPRJMOD}/Parts.3dshapes/Coilcraft-0908SQ-23N.step", model_xform=("-1 -0.9 0.15", "-90 0 0"))
    coil_footprint("L_Coilcraft_0806SQ", "Coilcraft 0806SQ-16N square air-core inductor, land pattern per Coilcraft doc 617 (D 1.96, E 2.6, F 0.51 mm), body 2.29 x 1.83 x 1.40 mm",
                   D=1.96, E=2.6, F=0.51, A=2.286, B=1.829, tolA=0.152, tolB=0.254,
                   model="${KIPRJMOD}/Parts.3dshapes/Coilcraft-0806SQ-16N.step")
    step = os.path.join(HERE, "Parts.3dshapes", "Coilcraft-0806SQ-16N.step")
    if not os.path.exists(step) or "--force-3d" in sys.argv:
        make_0806_step(step)
    open(os.path.join(HERE, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "Parts")(type "KiCad")(uri "${KIPRJMOD}/Parts.kicad_sym")(options "")(descr "LinHT-rf-amp-uhf project symbols"))\n)\n')
    open(os.path.join(HERE, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "Parts")(type "KiCad")(uri "${KIPRJMOD}/Parts.pretty")(options "")(descr "LinHT-rf-amp-uhf project footprints"))\n)\n')
    print("libraries written")


if __name__ == "__main__":
    main()
