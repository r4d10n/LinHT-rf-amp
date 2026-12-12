#!/usr/bin/env python3
"""Generate the project-local libraries of LinHT-rf-amp-vhf.

  Parts.kicad_sym   GRF5604 (redrawn for a reference-style sheet, pin table = design_spec.yaml), D_TVS_Uni
  Parts.pretty      QFN-16 thermal-via footprint (copied from the UHF/root project, the vendor-proven land),
                    Coilcraft 0908SQ land patterns for the three values used (Coilcraft Doc 617-2)
  Parts.3dshapes    simple CadQuery STEP models of the 0908SQ coils
  sym-lib-table / fp-lib-table (KIPRJMOD relative)

Run with python3 (cadquery).  Idempotent.
"""
import os
import shutil
import sys
import uuid

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NS = uuid.UUID("5e0f5604-1111-4000-8000-000000000000")


def uid(s):
    return str(uuid.uuid5(NS, s))


# ---------------------------------------------------------------- Coilcraft 0908SQ (Doc 617-2, mm)
# name: (A body length, D pad centre-to-centre, turns for the 3D model, nominal nH)
COILS = {
    "12N": (1.854, 1.45, 5, "12.1 nH"),
    "22N": (2.565, 2.18, 7, "21.5 nH"),
    "27N": (2.972, 2.57, 8, "27.3 nH"),
}
B, C, E_PAD, F_PAD = 2.134, 1.829, 2.8, 0.64
CRT = 0.10


def fp_line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line\n\t\t(start {x1:.4f} {y1:.4f})\n\t\t(end {x2:.4f} {y2:.4f})\n\t\t(stroke\n\t\t\t(width {w})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(layer "{layer}")\n\t\t(uuid "{uid(f"{layer}{x1}{y1}{x2}{y2}{w}")}")\n\t)')


def fp_rect(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_rect\n\t\t(start {x1:.4f} {y1:.4f})\n\t\t(end {x2:.4f} {y2:.4f})\n\t\t(stroke\n\t\t\t(width {w})\n\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n'
            f'\t\t(layer "{layer}")\n\t\t(uuid "{uid(f"r{layer}{x1}{y1}{x2}{y2}{w}")}")\n\t)')


def coil_footprint(key):
    A, D, turns, nh = COILS[key]
    name = f"L_Coilcraft_0908SQ-{key}"
    px = D / 2
    cx = max(px + F_PAD / 2, A / 2) + CRT        # courtyard: IPC-7351 density level C ("least"), 0.1 mm excess
    cy = E_PAD / 2 + CRT

    def prop(n, v, x, y, layer, hide=False, size=0.8):
        h = "\n\t\t(hide yes)" if hide else ""
        return (f'\t(property "{n}" "{v}"\n\t\t(at {x} {y} 0)\n\t\t(layer "{layer}"){h}\n\t\t(uuid "{uid(name + n)}")\n'
                f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size})\n\t\t\t\t(thickness {size * 0.15:.3f})\n\t\t\t)\n\t\t)\n\t)')

    o = [f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "pcbnew")\n\t(generator_version "9.0")\n\t(layer "F.Cu")',
         f'\t(descr "Coilcraft 0908SQ square air core inductor {nh}, body {A}x{B}x{C} mm, land pattern Coilcraft Doc 617-2 (pads {F_PAD}x{E_PAD} mm, pitch {D} mm)")',
         '\t(tags "inductor air core coilcraft 0908SQ")',
         prop("Reference", "REF**", 0, round(-cy - 0.7, 2), "F.SilkS"),
         prop("Value", name, 0, round(cy + 0.8, 2), "F.Fab"),
         prop("Datasheet", "https://www.coilcraft.com/getmedia/b4a6ff85-4c1f-448e-aea7-541369538706/sq_spring.pdf", 0, 0, "F.Fab", True),
         prop("Description", f"Square air core inductor {nh}, Irms 4.4 A", 0, 0, "F.Fab", True),
         "\t(attr smd)"]
    # silk: two short ticks at the body ends between the pads' tips are impossible (pads are wider than the body),
    # so mark the coil axis with lines outside the pads' ends
    sy = E_PAD / 2 + 0.16
    o.append(fp_line(-px + F_PAD / 2 + 0.25, -sy, px - F_PAD / 2 - 0.25, -sy, "F.SilkS", 0.12)) if D - F_PAD > 0.9 else None
    o.append(fp_line(-px + F_PAD / 2 + 0.25, sy, px - F_PAD / 2 - 0.25, sy, "F.SilkS", 0.12)) if D - F_PAD > 0.9 else None
    o.append(fp_rect(-A / 2, -B / 2, A / 2, B / 2, "F.Fab", 0.1))
    for i in range(turns):                       # winding sketch on the fab layer
        x = -A / 2 + (i + 0.5) * A / turns
        o.append(fp_line(x - 0.08, -B / 2, x + 0.08, B / 2, "F.Fab", 0.06))
    o.append(fp_rect(-cx, -cy, cx, cy, "F.CrtYd", 0.05))
    o.append(f'\t(fp_text user "${{REFERENCE}}"\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(uuid "{uid(name + "ref2")}")\n'
             '\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 0.5 0.5)\n\t\t\t\t(thickness 0.075)\n\t\t\t)\n\t\t)\n\t)')
    for n, x in (("1", -px), ("2", px)):
        o.append(f'\t(pad "{n}" smd roundrect\n\t\t(at {x:.4f} 0)\n\t\t(size {F_PAD} {E_PAD})\n\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n'
                 f'\t\t(roundrect_rratio 0.15)\n\t\t(uuid "{uid(name + "pad" + n)}")\n\t)')
    o.append('\t(embedded_fonts no)')
    o.append(f'\t(model "${{KIPRJMOD}}/Parts.3dshapes/Coilcraft_0908SQ-{key}.step"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
             '\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n)')
    return name, "\n".join(x for x in o if x) + "\n"


def coil_step(key, path):
    import cadquery as cq
    A, D, turns, _ = COILS[key]
    wire = min(0.36, A / turns * 0.92)
    pitch = (A - wire) / (turns - 1)
    asm = cq.Assembly(name=f"0908SQ_{key}")
    body = None
    for i in range(turns):
        x = -A / 2 + wire / 2 + i * pitch
        ring = (cq.Workplane("YZ").workplane(offset=x - wire / 2).center(0, C / 2).rect(B, C).extrude(wire)
                .edges("|X").fillet(0.3))
        hole = (cq.Workplane("YZ").workplane(offset=x - wire / 2 - 0.01).center(0, C / 2).rect(B - 2 * wire, C - 2 * wire).extrude(wire + 0.02)
                .edges("|X").fillet(0.12))
        ring = ring.cut(hole)
        body = ring if body is None else body.union(ring)
        if i < turns - 1:   # cross-over link at the top so the model is one solid
            link = cq.Workplane("XY").workplane(offset=C - wire).center(x + pitch / 2, 0).rect(pitch, wire).extrude(wire)
            body = body.union(link)
    asm.add(body, name="winding", color=cq.Color(0.80, 0.50, 0.25))
    # tinned terminal strips under the two end turns
    for sx in (-1, 1):
        t = cq.Workplane("XY").center(sx * D / 2, 0).rect(min(F_PAD, 0.5), B).extrude(0.06)
        asm.add(t, name=f"term{sx}", color=cq.Color(0.85, 0.85, 0.85))
    asm.save(path)


# ---------------------------------------------------------------- symbols
def pin(kind, num, name, x, y, ang, length=2.54, hide=False, nsize=1.27):
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return (f'\t\t\t(pin {kind} line\n\t\t\t\t(at {x} {y} {ang})\n\t\t\t\t(length {length}){h}\n'
            f'\t\t\t\t(name "{name}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size {nsize} {nsize})\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n'
            f'\t\t\t\t(number "{num}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.0 1.0)\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)')


def sprop(n, v, x, y, hide=False):
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return f'\t\t(property "{n}" "{v}"\n\t\t\t(at {x} {y} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){h}\n\t\t\t)\n\t\t)'


def poly(pts, width=0.254, fill="none"):
    p = " ".join(f"(xy {x} {y})" for x, y in pts)
    return f'\t\t\t(polyline\n\t\t\t\t(pts\n\t\t\t\t\t{p}\n\t\t\t\t)\n\t\t\t\t(stroke\n\t\t\t\t\t(width {width})\n\t\t\t\t\t(type default)\n\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type {fill})\n\t\t\t\t)\n\t\t\t)'


def rect(x1, y1, x2, y2):
    return (f'\t\t\t(rectangle\n\t\t\t\t(start {x1} {y1})\n\t\t\t\t(end {x2} {y2})\n\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)\n'
            '\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)')


def symbols():
    # GRF5604: body 55.88 x 25.4; RF left->right on y = 0; supply/bias pins on top, grounds at the bottom
    g = ['\t(symbol "GRF5604"\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)',
         sprop("Reference", "U", 20.32, -14.605), sprop("Value", "GRF5604", 20.32, -17.145),
         sprop("Footprint", "Parts:QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias", 0, -22.86, True),
         sprop("Datasheet", "https://www.guerrilla-rf.com/prodFiles/GRF5604/GRF5604DS.pdf", 0, -25.4, True),
         sprop("Description", "High efficiency 6 W InGaP HBT power amplifier, 100-600 MHz, QFN-16 3x3 mm", 0, -27.94, True),
         sprop("ki_keywords", "RF power amplifier", 0, 0, True),
         '\t\t(symbol "GRF5604_0_1"',
         rect(-27.94, 12.7, 27.94, -12.7),
         poly([(-10.16, 3.81), (-10.16, -3.81), (-3.81, 0), (-10.16, 3.81)]),
         poly([(0, 3.81), (0, -3.81), (6.35, 0), (0, 3.81)]),
         poly([(-3.81, 0), (0, 0)], 0.1524),
         poly([(-13.97, 0), (-10.16, 0)], 0.1524),
         poly([(6.35, 0), (8.89, 0)], 0.1524),
         '\t\t)', '\t\t(symbol "GRF5604_1_1"']
    P = []
    P.append(pin("input", "3", "RF_IN", -30.48, 0, 0))
    P.append(pin("input", "4", "RF_IN", -30.48, 0, 0, hide=True))
    P.append(pin("input", "1", "VSHDN", -30.48, 5.08, 0))
    P.append(pin("passive", "13", "VCC1", -22.86, 15.24, 270))
    P.append(pin("input", "16", "VEN1", -10.16, 15.24, 270))
    P.append(pin("input", "15", "VEN2", 0, 15.24, 270))
    P.append(pin("passive", "12", "BIAS", 10.16, 15.24, 270))
    P.append(pin("passive", "9", "RF_OUT/VCC2", 30.48, 0, 180))
    P.append(pin("passive", "10", "RF_OUT/VCC2", 30.48, 0, 180, hide=True))
    P.append(pin("passive", "2", "GND/NC", -7.62, -15.24, 90))
    for n in ("5", "6", "7", "8", "11", "14"):
        P.append(pin("passive", n, "GND/NC", -7.62, -15.24, 90, hide=True))
    P.append(pin("passive", "17", "EP", 7.62, -15.24, 90))
    g += P + ['\t\t)', '\t\t(embedded_fonts no)', '\t)']

    d = ['\t(symbol "D_TVS_Uni"\n\t\t(pin_numbers\n\t\t\t(hide yes)\n\t\t)\n\t\t(pin_names\n\t\t\t(offset 0.254)\n\t\t\t(hide yes)\n\t\t)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)',
         sprop("Reference", "D", 1.9, 1.1), sprop("Value", "D_TVS_Uni", 1.9, -1.3),
         sprop("Footprint", "Diode_SMD:D_SOD-123F", 0, 0, True), sprop("Datasheet", "~", 0, 0, True),
         sprop("Description", "Unidirectional TVS diode, pin 1 = cathode", 0, 0, True),
         '\t\t(symbol "D_TVS_Uni_0_1"',
         poly([(-1.27, -1.016), (0, 1.016), (1.27, -1.016), (-1.27, -1.016)]),            # anode at the bottom
         poly([(-1.778, 0.508), (-1.27, 1.016), (1.27, 1.016), (1.778, 1.524)]),          # TVS bar at the cathode
         '\t\t)', '\t\t(symbol "D_TVS_Uni_1_1"',
         pin("passive", "1", "K", 0, 2.54, 270, 1.524), pin("passive", "2", "A", 0, -2.54, 90, 1.524),
         '\t\t)', '\t\t(embedded_fonts no)', '\t)']

    # 1x6 header drawn by function: supplies on top, grounds at the bottom, control to the right
    c = ['\t(symbol "Header_1x06_LinHT"\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)',
         sprop("Reference", "J", -12.7, 8.89), sprop("Value", "Header_1x06_LinHT", -12.7, 6.35),
         sprop("Footprint", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 0, -15.24, True), sprop("Datasheet", "~", 0, 0, True),
         sprop("Description", "1x6 2.54 mm pin header, LinHT PA module pinout (identical to the UHF board)", 0, 0, True),
         '\t\t(symbol "Header_1x06_LinHT_0_1"', rect(-10.16, 10.16, 10.16, -10.16), '\t\t)',
         '\t\t(symbol "Header_1x06_LinHT_1_1"',
         pin("passive", "3", "V1", -2.54, 12.7, 270), pin("passive", "5", "V2", 2.54, 12.7, 270),
         pin("passive", "4", "GND", -2.54, -12.7, 90), pin("passive", "6", "GND", 2.54, -12.7, 90),
         pin("passive", "2", "ENABLE", 12.7, 2.54, 180), pin("passive", "1", "SHUTDOWN", 12.7, -2.54, 180),
         '\t\t)', '\t\t(embedded_fonts no)', '\t)']
    return ('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "9.0")\n'
            + "\n".join(g) + "\n" + "\n".join(d) + "\n" + "\n".join(c) + "\n)\n")


def main():
    os.makedirs(os.path.join(HERE, "Parts.pretty"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "Parts.3dshapes"), exist_ok=True)
    qfn = "QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias.kicad_mod"
    # vendor-proven land pattern of the UHF/root project (9 thermal vias in the EP); only the courtyard is tightened from
    # 0.25 mm to 0.075 mm beyond the pad tips so that the decoupling / matching parts can sit at the pins as the design requires
    txt = open(os.path.join(ROOT, "Parts.pretty", qfn)).read()
    assert txt.count("2.13") == 16, txt.count("2.13")
    txt = txt.replace("2.13", "1.95")
    open(os.path.join(HERE, "Parts.pretty", qfn), "w").write(txt)
    for key in COILS:
        name, txt = coil_footprint(key)
        open(os.path.join(HERE, "Parts.pretty", name + ".kicad_mod"), "w").write(txt)
        step = os.path.join(HERE, "Parts.3dshapes", f"Coilcraft_0908SQ-{key}.step")
        if "--no-step" not in sys.argv and not (os.path.exists(step) and "--keep-step" in sys.argv):
            coil_step(key, step)
    open(os.path.join(HERE, "Parts.kicad_sym"), "w").write(symbols())
    open(os.path.join(HERE, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "Parts")(type "KiCad")(uri "${KIPRJMOD}/Parts.kicad_sym")(options "")(descr "LinHT-rf-amp-vhf project symbols"))\n)\n')
    open(os.path.join(HERE, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "Parts")(type "KiCad")(uri "${KIPRJMOD}/Parts.pretty")(options "")(descr "LinHT-rf-amp-vhf project footprints"))\n)\n')
    print("libraries written")


if __name__ == "__main__":
    main()
