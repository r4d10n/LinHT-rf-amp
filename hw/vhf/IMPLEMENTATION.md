# LinHT-rf-amp-vhf — implementation notes (rev A)

KiCad 9 project of the 136–174 MHz GRF5604 PA module. Electrical design: `design_spec.yaml`
(authoritative) and `docs/vhf/design-report.md`. Everything in this directory except
`design_spec.yaml` and this file is generated:

```
./build.sh          # libraries -> schematic -> project -> board -> all gates -> out/   (~15 min, thermal model included)
./build.sh --fast   # same without 3D exports and thermal model
```

| file | role |
|---|---|
| `scripts/gen_libs.py` | `Parts.kicad_sym`, `Parts.pretty`, `Parts.3dshapes` (CadQuery), lib tables |
| `build_sch.py` | schematic from `design_spec.yaml` (python3, `tools/kigen/sch.py`) |
| `scripts/gen_pro.py` | `.kicad_pro`: net classes from the spec, design rules |
| `build_pcb.py` | placement, routing, pours, vias, silkscreen (python3.12, `tools/kigen/pcb.py`) |
| `LinHT-rf-amp-vhf.kicad_dru` | one custom rule (edge-launch SMA lands may reach the board edge) |
| `scripts/check_sch.py`, `check_drc.py`, `check_geometry.py` | gates 1–3 and 5 |
| `scripts/export.py`, `mech_interface.py`, `thermal.py` | outputs in `out/` |
| `template/stackup_4L_0v8.kicad_pcb` | generated stackup template (root board setup, core thinned) |

No file is edited by hand; the KiStack rule "never generate KiCad files with a script" cannot be met here
(no `kicad_edit` / IPC in this environment) and is replaced by the gates below. The other KiStack
practices (power symbols up/down, small passive symbols wired directly, boxed functional blocks, image
review loops, placement by tolerance of each connection, Gerber image review) were followed.

## 1. What was built

* **Schematic**: one A3 sheet, RF left to right, eight labelled blocks (RF input / PA + bias / VCC1 inner
  block / output match + collector feed / harmonic filter / host connector / supply / temperature sense /
  mounting / notes). 50 components, refs, values, footprints, MPN / Manufacturer / LCSC / Description
  fields straight from the spec. C12 is DNP. H1, H2, TP1, JP1 are excluded from the BOM (board features).
* **Board**: **42.5 × 20.0 mm**, corner radius 1.5 mm, 4 layers, **0.80 mm**, all parts on top.
  Stackup (root JLC stackup with the core thinned, L1–L2 prepreg unchanged):
  mask 0.01 / L1 0.035 / prepreg 0.196 (εr 4.74) / L2 0.035 / core 0.248 / L3 0.035 / prepreg 0.196 /
  L4 0.035 / mask 0.01. 0.36 mm trace = 46.7 Ω (Hammerstad–Jensen), the spec's "50 Ω" width.
  L2, L3, L4 are unbroken ground planes (only the four non-ground header pins have antipads); all routing
  is on L1; all 199 vias (0.3 / 0.6 mm) plus the 9 EP vias are ground.
* Board frame used below: origin top-left corner, x east, y south, mm. RF axis y = 13.5;
  U1 at (16.0, 13.0); J2 / J3 lands on the short edges; header pin 1 at (11.175, 2.6), pitch 2.54 towards +x;
  M2 holes at (3.025, 3.025) and (39.475, 3.025); bottom heat-sink land (10.0…22.0, 7.0…18.5).

## 2. Verification gates (final build)

| gate | result |
|---|---|
| 1 netlist vs `design_spec.yaml` (`verify.compare_netlist`) | 21 nets, 116 pins, **0 differences** |
| 2 ERC | **0 errors, 0 warnings** |
| 3 DRC with schematic parity | **0 errors, 0 unconnected, 0 parity issues, 2 warnings** (below) |
| 4 visual review | schematic crops, layer plots, 3D renders, Gerber images — see §5 |
| 5 geometric self-check (`out/check_geometry.txt`) | **80 pass, 2 deviations, 0 fail** |

The two DRC warnings are `lib_footprint_mismatch` for J2 and J3: the stock
`SMA_Amphenol_132289_EdgeMount` footprint prints a centre-pin arrow that would lie on the pads of R4 / C19,
so `build_pcb.py` moves the footprint's silkscreen graphics to F.Fab. KiCad reports any difference between
a board footprint and its library copy; pads, courtyard and 3D model are untouched. All silkscreen-on-pad /
overlap / edge warnings of earlier iterations were fixed, not waived (the DRC rule file only states that the
SMA lands may touch the board edge, which is what an edge-launch land pattern is).

## 3. Spec constraints — how each was met (measured on the saved board)

### Tuned geometry (`placement.reference_geometry_mm`, tolerance ±0.3 mm)

| segment | spec | built | note |
|---|---|---|---|
| pads 9/10 → C10/C11 (critical) | 1.8 mm, 0.36 mm | **1.80 mm**, 0.36 mm | C10 / C11 at the same x, ±0.46 mm either side of the trace |
| C10/C11 → feed node (critical) | 1.2 mm, 1.0 mm | **1.20 mm**, 1.0 mm | C12 footprint at the node |
| feed node → L5 | 1.0 mm, 1.0 mm | 1.00 mm, 1.0 mm | |
| L5 → C13/C14 | 1.0 mm | 1.15 mm | courtyard of the 0603 against the L5 lands |
| C13/C14 → L6 | 1.0 mm | 1.14 mm to the L6 land edge | L6 lies across the axis; its land centre is 2.5 mm away |
| L6 → C16 | 1.0 mm | **1.66 mm (deviation)** | L6 land end → C16 pad centre; C16's pad lies in the through path (no stub) |
| C16 → L7 | 1.0 mm | 0.85 mm | C16 pad → L7 land end |
| L7 → C18 | 1.0 mm | 1.15 mm | |
| C18 → C19 | 1.5 mm | 1.50 mm | |
| C19 → J3 | 3.0 mm (any) | 1.33 mm | |

L4 tap: 0.7 mm wide link from the 1.0 mm copper, 0.49 mm past the feed node (it merges with the L5A land),
2.9 mm long up to the L4 land. Estimated ≈0.5 nH in series with L4 (≈2 % of 27.3 nH, inside its 5 %).

### Parts at the pins

| requirement | built |
|---|---|
| C10, C11 1.8 mm from pads 9/10, 2 vias per ground pad | 1.80 mm; 2 vias touching each ground pad (also C13, C14, C16, C18, C4, C22: 2 each) |
| R7 + C7 within 2 mm of pads 3/4 | part centres 1.10 mm and 1.97 mm |
| L1 ∥ R8 within 1.5 mm of pad 13, C20 at the cold end | L1 pad 1.46 mm; **R8 pad 1.90 mm (deviation**, it sits 1.0 mm beside L1); C20 0.88 mm from R8's cold pad |
| C1 at pad 16, C2 at pad 15, C21 at pad 12 | pad tip → capacitor pad centre 0.70 / 0.88 / 1.43 mm (courtyard-limited; C21 cannot be closer without overlapping U1 or C10) |
| C4 + C22 at the cold end of L4, 2 vias each | both 0.30 mm from the L4 land, 4 vias in a 0.59 mm-pitch row on their ground pads |

### Air-core inductors

* L5A / L5B side by side along the axis, body gap **1.27 mm** (1.0–1.5).
* L4 ⟂ L5 (centres 3.3 mm apart), L6 ⟂ L5, L7 ⟂ L6 — the alternating orientation, not the "≥ 3 mm" escape.
  Parallel pairs: L4/L6 6.5 mm, L5/L7 8.8 mm, L4/L7 9.9 mm.
* L6 / L7 are 10.1 / 14.3 mm from the U1 input pins, L1 and L2; input parts west, output parts east of U1.
* Rule areas (body + 0.3 mm) under all five coils: no pour, no vias, no foreign traces on L1 (sampled);
  L2 is solid under every coil. No L2 cut-outs — the spec says the plane stays solid.
  The only copper inside those rectangles is the coils' own lands and the same-net links at the land ends.
* C15 across L6 and C17 across L7, beside the coil at the land ends, 0.37 / 0.38 mm pad-to-land.

### Ground vias, keep-outs, supply

* Via fences: input line 1.95 mm (north) / 1.96 mm (south) largest pitch; output chain ≤ 2.5 mm on both
  sides (largest 1.75 / 1.71 mm; the north fence runs around L4 and is closed over it by the via row of C4/C22); board edge 1.97 mm
  on the long edges, the short edges are closed by the grounded SMA lands.
* U1: 9 × 0.3 mm EP vias (existing footprint), **50 ground vias within 3 mm of the package**, GND/NC pins
  2, 11, 14 tied to the EP with pad-wide tracks and pins 5–8 with one 1.7 mm strap that runs on into a via
  farm south of the package.
* L3 / L4 under RFOUT_DEV / OUT_MID: ground only (see liberties for the reading of this keep-out).
* V2 / VCC2_RF copper ≥ 6.5 mm from the RF input traces; ENABLE / SHUTDOWN / NTC ≥ 6.2 mm from the output
  inductors (routed on L1, west of U1). V2 is a pour from header pin 5 to FB1 and the bulk capacitors,
  1.7 mm strip, 1.43 mm at its narrowest (via notches); R10 / BIAS is a 0.2–0.25 mm feed from the V2 pad of JP1.
* Bottom land: mask opening **12.0 × 11.5 mm** under U1, solid ground copper, 55 stitching vias + 9 EP vias,
  no other net inside. Outlined and labelled on the bottom silkscreen.
* Component height: coils 1.83 mm (2.03 max) ≤ 2.1 mm. Connectors: header 8.54 mm above the board, its pins
  2.2 mm below; SMA 4.3 mm above / 2.8 mm below (`out/mech_interface.json`).

### Thermal (`out/thermal/summary.json`; 4.1 W in the EP, sink = the land, 3 W/mK × 0.25 mm)

| case | θ(pad → sink) |
|---|---|
| `board_fd.py` as is, open vias | **11.6 K/W** |
| `board_fd.py --via-fill 55` (fills every via) | **10.4 K/W** |
| only the 9 EP vias solder-filled | 10.4 K/W |
| open vias, 0.5 oz inner copper (sensitivity) | 13.2 K/W |
| EP vias filled, 0.1 mm interface layer | 9.6 K/W |
| refined (barrels spread over their annulus), open | 9.5 K/W |
| refined, EP vias solder-filled | 8.2 K/W |
| refined, EP vias solder-filled, 0.1 mm interface | 7.3 K/W |
| refined, EP vias copper-filled / plated shut | 6.4 K/W |

**The spec target of ≤ 6 K/W is not met.** With solder-filled EP vias the model gives 10.4 K/W (tool as is)
or 8.2 K/W (refined). The tool lumps each barrel into one 0.1 mm cell, which adds a constriction resistance
that a real via with its annular ring does not have; the "refined" rows remove only that artefact and are
the better estimate, but they are a model, not a measurement. What limits the path is not the via barrels
alone: 1 oz copper spreads the heat only 1–2 mm before it has to cross the interface layer, so most of the
12 × 11.5 mm land carries little. Levers, in order of effect: copper-filled / plated-shut EP vias (−1.8 K/W),
a thin interface on a flat metal boss instead of a 0.25 mm pad (−0.9 K/W), 2 oz outer copper (not modelled).
With ≈8 K/W the spec's own table gives a sink of 2.4 K/W (40 °C, CW) or 4.8 K/W (50 % duty); RT1 beside U1
is there for fold-back. The layout itself implements every thermal item of the spec (0.8 mm, 9 vias, ring,
bare land ≥ 10 × 10 mm).

## 4. Liberties taken

1. **Board length 42.5 mm**, below the spec's 46–50 mm estimate ("layout phase decides"). Length is set by
   the RF chain at courtyard-limited pitch; height stays 20 mm.
2. **Courtyards**: the project QFN footprint keeps the root land pattern but its courtyard is 0.075 mm
   beyond the pad tips (KiCad default 0.25 mm); the three 0908SQ footprints use 0.1 mm (IPC level C).
   Without this the parts that must sit at the pins do not fit. Stock footprints are unchanged.
3. Symbols: GRF5604 redrawn (pin table = spec, checked by gate 1), a function-oriented 1×6 header symbol,
   a unidirectional TVS symbol (pin 1 = K).
4. **L4** sits north of L5A (not on the feed node) to keep it 5 mm from L1 and to leave room for BIAS; see the
   tap note in §3.
5. **C16** was moved off the spec's stub position into the through path, which costs 0.66 mm of 50 Ω line
   and removes a 1.6 mm stub in series with a 1 % capacitor.
6. Keep-out "no copper on any layer other than L2 ground under RFOUT_DEV / OUT_MID" is read as "nothing but
   ground": L3 / L4 are solid ground there (the heat-sink land needs them, and L2 shields them anyway).
7. Header row is 0.6 mm further from the board edge than on the existing board (pin 1 at y = 2.6, was 2.0)
   to make room for the pin labels; x positions and the left hole are unchanged.
8. Inner copper is 35 µm as in the root stackup template; order it as such (0.5 oz inner costs ≈1.6 K/W).
9. Top ground pour keeps 0.35 mm from other nets (0.3 mm class clearance is 0.2 mm), so the 0.36 mm traces
   stay essentially microstrip. BIAS is routed 0.2 mm (class nominal 0.4 mm) through the 0.56 mm gap
   between R8 and C21.
10. Values are the spec strings ("100k", not "100kR").
11. **Silkscreen**: 0.6 mm text. 13 references have no room beside their part in the bias / match cluster and
    are on F.Fab only: C2, C3, C10, C12 (marked T1), C20, C21, L1, L5A, R2, R3, R8, R10, JP1 (its outline is
    printed). `out/LinHT-rf-amp-vhf-assembly-top.pdf` and `out/plots/assembly_top_F.Fab.png` show every
    reference. Tune parts are marked T1 (C12), T2 (C14), T3 (C17) with a legend. Texts lie over tented vias in
    places, never over pads.

## 5. Visual and Gerber review

* Schematic: eight crops at 150–170 dpi per iteration (`scripts/sch_crops.py`); fixed overlapping notes,
  field text on rotated parts, block borders, title block overflow.
* Board: F.Cu / F.Fab / courtyard plots at 40 px/mm during placement, per-layer plots in `out/plots/`,
  `kicad-cli pcb render` top / bottom / two perspectives in `out/render/`. L2 and L3 are unbroken;
  no isolated copper (island removal on; DRC clean).
* Gerbers: rendered with pygerber 2.4.3. It does not draw KiCad's rounded-rectangle aperture macros, so
  the review used a second export of the same board with `--disable-aperture-macros`; the shipped zip is
  the normal export. Checked: pads present on copper / mask / paste, all vias tented on top, bottom mask
  open only at the land, the SMA lands and the through-hole pads, EP paste split in four, silkscreen clear
  of pads, drill file 0.3 / 1.0 / 2.2 mm plated only.

## 6. Known limitations

* **Thermal target missed** (§3). The mechanical phase should plan for ≈8 K/W, or specify plated-shut
  vias and a thin interface.
* **SMA 132289 is made for 1.57 mm boards.** On 0.8 mm the centre pin sits on the top land and the ground
  legs leave a ≈0.8 mm gap on one face that must be bridged with solder or a shim. The spec asked for both
  this connector and 0.8 mm.
* The layout was not EM-simulated; coil-to-coil coupling relies on the spec's orientation rules.
* The C12 (DNP) pads carry paste; tell the assembler not to place it.
* Header ground pins and all ground pads connect solidly to the planes (no thermal reliefs): good for RF
  and heat, slower to hand-solder.
* 0.6 mm silkscreen text with 0.12 mm stroke is at the low end of what board houses print cleanly.
* `out/mech_interface.json` heights come from the 3D models' bounding boxes (KiCad library models for the
  connectors, simple CadQuery coils), not from measured parts.

## 7. Tool changes (`tools/`)

1. `tools/kigen/pcb.py`, `Board.keepout()`: `ZONE.SetDoNotAllowZoneFills` does not exist in KiCad 9.0.9;
   now `(getattr(z, "SetDoNotAllowZoneFills", None) or z.SetDoNotAllowCopperPour)(pours)`.
2. `tools/thermal/board_fd.py`, `board_info()`: the stackup descriptor is not reachable through SWIG, so the
   tool silently used its default 0.196 / 0.43 / 0.196 mm dielectrics for every board. When `stack` comes
   back empty it is now read from the `.kicad_pcb` text. Boards with the 1.0 mm root stackup get the same
   numbers as before.

Not changed, but worth knowing: `board_fd.py` lumps a via barrel into one grid cell (pessimistic by ≈2 K/W
here) and `--via-fill` fills every via, not only those under the pad.
