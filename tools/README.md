# Design tooling

Scripts used to generate and check the `hw/uhf` and `hw/vhf` designs. Everything
is checked with KiCad's own engines (ERC, DRC with schematic parity, netlist
export) — the generators are never trusted on their own.

Requirements: KiCad 9 (`kicad-cli`, `pcbnew` Python module), Python 3 with
numpy/scipy/matplotlib/Pillow, `rsvg-convert`, `pdftoppm`; Blender 4 for the
product renders; CadQuery for the mechanical parts.

> `pcbnew` is built against the distribution Python. On Ubuntu 24.04 with the
> KiCad 9 PPA run board scripts with **`/usr/bin/python3.12`**. Load only one
> board per process and never call `BOARD.Remove()` (both corrupt SWIG state).

## `kigen/sch.py` — scripted schematic

```python
from tools.kigen.sch import Schematic, LIBS
LIBS.register("Parts", "hw/uhf/Parts.kicad_sym")          # project library nickname -> file
s = Schematic("LinHT-rf-amp-uhf", title="...", rev="B", paper="A3")
c = s.add("Device:C_Small", "C1", "33pF", at=(100, 80), rot=0,
          footprint="Capacitor_SMD:C_0402_1005Metric", fields={"MPN": "GJM1555C1H330FB01D", "LCSC": "C464434"})
g = s.gnd((100, 86))                 # power symbol, pin at that point
s.wire(c.pin(2), g.pin(1))           # orthogonal polyline; junctions are added automatically
s.stub(c.pin(1), "RF_IN", dy=-2.54)  # short wire + net label
s.power("+5V", (120, 60)); s.flag((120, 62)); s.nc(u.pin(7))
s.rect((90, 70), (130, 95)); s.text("INPUT MATCH", (91, 72), size=1.8, bold=True)
s.save("hw/uhf/LinHT-rf-amp-uhf.kicad_sch")
```

* Coordinates are sheet mm (y down) snapped to the 1.27 mm grid; `rot` is 0/90/180/270,
  `mirror` is `"x"`/`"y"`. `part.pin("1")` or `part.pin("RFIN")` gives the pin end point.
* Pin geometry was calibrated against `kicad-cli sch export netlist` for all rotations/mirrors.
* `ref_at=(dx, dy[, justify])` / `val_at=` move the reference/value text of a part.
* Avoid mirroring two-pin passives (text placement); rotate instead.
* Wires are split automatically at pins and at other wires' end points (KiCad only connects at wire ends),
  so a part may sit in the middle of a long wire.
* `ref_at` / `val_at` take an optional 4th element, the field angle (use 90 to keep the text of a
  multi-pin symbol horizontal when the symbol is rotated by 90/270). On a 180-degree two-pin part the
  justification is mirrored: pass `"right"` to make the text run to the right of the anchor.

## `kigen/verify.py` — checks

```python
from tools.kigen import verify
verify.compare_netlist(sch, {"RF_IN": [("J1", "1"), ("C1", "1")], ...})  # [] when identical
errors, warnings, items = verify.erc(sch)
report = verify.drc(pcb)            # JSON from `kicad-cli pcb drc --schematic-parity --severity-all`
verify.sch_png(sch, "out.png", dpi=150, crop=(x0, y0, x1, y1))           # for visual review
```

## `kigen/pcb.py` — scripted board (python3.12)

The schematic is the source of truth: footprints, fields and pad nets come from
its exported netlist.

```python
from tools.kigen.pcb import Board, microstrip_width
b = Board("LinHT-rf-amp.kicad_pcb",            # template: stackup + board setup only
          "hw/uhf/LinHT-rf-amp-uhf.kicad_pcb", "hw/uhf/LinHT-rf-amp-uhf.kicad_sch",
          origin=(100, 100), fp_libs={"Parts": "hw/uhf/Parts.pretty"})
b.outline(34, 20, r=1.0)                      # board mm, origin top-left, y down
b.place("U1", 14, 10, rot=0); b.place("C1", 11.0, 10.2, rot=90)
b.track("RF_IN", [("J1", "1"), (5, 10), ("C1", "1")], width=0.32)   # pads or points
b.via("GND", 12, 8); b.zone("GND", ["In1.Cu", "B.Cu"], [(0, 0), (34, 0), (34, 20), (0, 20)])
b.zone("RF_OUT", "F.Cu", [...], priority=2)   # copper shape for a wide RF/power net
b.fence("GND", [(5, 10), (11, 10)], offset=0.9); b.stitch("GND", (0.6, 0.6, 33.4, 19.4), pitch=1.5)
b.keepout("In1.Cu", [...]); b.text("RF IN", 3, 14); b.add_mech("MountingHole:MountingHole_2.2mm_M2_DIN965_Pad", "H1", 2.5, 2.5, net="GND")
assert not b.unplaced(); b.save()             # fills zones and writes the file
```

Zone filling from a script has no DRC engine behind it: only the zone's own `clearance` is applied, not the
net-class clearances of the project. Give a pour the largest class clearance it has to respect (e.g. 0.3 mm
for the top ground pour next to 50-ohm nets); `verify.drc` then confirms it against the project rules.

## `thermal/board_fd.py` — board conduction model (python3.12)

2.5-D finite-difference solve on the real copper artwork (rasterised per layer)
with every via/PTH barrel as an inter-layer conductance; heat in at the PA
exposed pad, out through a TIM patch into an isothermal sink.

```
python3.12 tools/thermal/board_fd.py hw/uhf/LinHT-rf-amp-uhf.kicad_pcb --ref U1 --pad 17 \
    --power 3.3 --sink 8,3,22,17 --tim-k 3 --tim-t 0.25 --out hw/uhf/out/thermal
```

## `render/scene.py` — Blender product render

```
kicad-cli pcb export vrml --units mm -o board.wrl board.kicad_pcb
blender -b -P tools/render/scene.py -- --out hero.png --add board.wrl \
    --add base.stl:alu_black --add lid.stl:alu_clear@0.3+0,0,12 --az 35 --el 30 --res 1800x1350 --samples 200
```

VRML is used because it keeps component colours. Parts are placed in a common
frame: origin at the board centre, x east, y north, z up, millimetres.
