# GRF5604 PA redesign: UHF 420–450 MHz and VHF 136–174 MHz

Two single-device 5 V power-amplifier modules built around the Guerrilla RF GRF5604, each with a
complete KiCad project, simulation set, heatsink enclosure and renders.

**Nothing here has been built or measured.** Power figures are predictions from vendor data and
models; see the two design reports for what is simulated, what is inferred and what needs the bench.

| | Existing board | UHF redesign | VHF design |
|---|---|---|---|
| Band | 420–450 MHz | 420–450 MHz (430–440 primary) | 136–174 MHz |
| Predicted saturated output at the connector | 2.4–2.7 W at 430–440 MHz (model) | 5.4–6.2 W at 430–450 MHz, 4.8 W at 420 MHz | 5.1–5.4 W across the band |
| Output loss, device pins to connector | 1.53 dB | 0.71 dB | see report |
| Harmonic filter | LFCN-490+ module | discrete 5-pole elliptic, ≥ 48 dB at 2f0–5f0 | integrated in the match, 2nd harmonic ≤ −66 dBc (assumed source level) |
| Stability | negative input resistance 78–107 MHz | all pins passive, 2.5–5.5 V, all antenna loads | µ, µ′ ≥ 1 from 10 MHz to 2 GHz at all supply files |
| Board | 40 × 20 mm, 0.98 mm | 36 × 18 mm, 0.98 mm, 56 parts | 42.5 × 20 mm, 0.80 mm, 50 parts |
| Enclosure (finned base + lid) | none | 39.7 × 21.7 × 18.3 mm, 15 g | 46.2 × 23.7 × 18.1 mm, 20 g |
| Interface | 1×6 header | 2×4 header: 5 V, enable, shutdown, RF detector, NTC | 1×6 header (same pinout as existing) |

Why the existing board is low on power: its output match presents about 3.5 + j2.0 Ω to the device
(close to a small-signal conjugate match) where the vendor's power tunes sit near 2.2–2.6 − j0.5 Ω,
and the LFCN-490+ filter costs 0.74 dB.

## Where things are

| Path | Content |
|---|---|
| `docs/uhf/design-report.md`, `docs/vhf/design-report.md` | electrical design, simulation results, tuning procedure, risks |
| `sim/uhf/`, `sim/vhf/` | simulation scripts (`run_all.sh`) and outputs |
| `hw/uhf/`, `hw/vhf/` | KiCad 9 projects, generators (`build.sh`), `IMPLEMENTATION.md`, `out/` (schematic PDF, gerbers, BOM, placement, STEP, ERC/DRC reports) |
| `mech/` | `enclosure.py` (CadQuery), `uhf.json` / `vhf.json`, `thermal_chain.py`, `out/<board>/` (STEP, STL, thermal tables and plots) |
| `docs/renders/` | Blender renders (`mech/render_all.sh`) |
| `tools/` | schematic/PCB generator library, board thermal solver, heatsink model, render script |

The vendor 3-port S-parameter files are expected in `sim/device/` and are not committed (the vendor
package is marked confidential); the simulations need them.

## Verification status

| Check | UHF | VHF |
|---|---|---|
| Netlist against `design_spec.yaml` | 0 differences | 0 differences |
| ERC | 0 errors, 0 warnings | 0 errors, 0 warnings |
| DRC with schematic parity | 0 errors, 0 unconnected, 10 warnings (SMA lands at the board edge) | 0 errors, 0 unconnected, 2 warnings (SMA footprint silk moved) |
| Layout geometry against the spec | 68 pass, 5 deviations | 80 pass, 2 deviations |

Layout deviations (listed in each `IMPLEMENTATION.md`) have not been fed back into the RF
simulation. The UHF board is 36 mm long rather than the 34 mm target.

## Thermal: the limiting factor

Chain: junction → 20 K/W (datasheet) → exposed pad → vias and interface pad → pedestal → finned
enclosure → still air. Dissipation used: 3.6 W (UHF) and 4.1 W (VHF) at full output.

Pad-to-heatsink resistance from the finite-difference model of the real copper
(3 W/mK, 0.25 mm interface pad unless noted; target was 6 K/W):

| Via treatment | UHF (16 vias) | VHF (9 vias) |
|---|---|---|
| open plated vias | 10.3 K/W | 9.5 K/W |
| solder-filled | 9.2 K/W | 8.2 K/W |
| copper-filled | 7.5 K/W | 6.4 K/W |
| copper-filled, 5 W/mK 0.10 mm interface | 5.7 K/W | not run |

Resulting temperatures in 40 °C still air (junction absolute maximum 190 °C):

| | UHF case | UHF junction, open / Cu-filled vias | VHF case | VHF junction, open / Cu-filled vias |
|---|---|---|---|---|
| continuous carrier | 92 °C | 201 / 190 °C | 90 °C | 211 / 198 °C |
| 50 % duty, 60 s bursts | 73 °C | 182 / 172 °C | 72 °C | 193 / 180 °C |
| 33 % duty | 66 °C | 175 / 165 °C | 65 °C | 186 / 173 °C |
| 20 % duty | 60 °C | 168 / 158 °C | 59 °C | 180 / 167 °C |

Consequences:

- Neither stand-alone module can run a continuous carrier at full power. They are push-to-talk
  duty modules; order the boards with **copper-filled via-in-pad** under the device.
- The device's own 20 K/W accounts for 72–82 K of the rise and cannot be designed away. Lower
  junction temperature needs less dissipation (reduced supply or drive) or a bigger heatsink,
  such as bolting the base to the radio chassis.
- The VHF board has 9 vias under the pad and both mounting screws on the north edge, away from the
  device; the lid has two pillars pressing the board onto the pedestal. A next revision should
  use the 16-via footprint of the UHF board and add a screw next to the device.
- The convection model is first-order (about ±20 %).

## Other open risks

- Large-signal behaviour is inferred from vendor tunes, not load-pull data; bench tuning of the
  marked tune parts is expected on both boards.
- VHF: 5 W at every frequency is not guaranteed with one device (predicted minimum 5.1 W, 5.0 W
  pessimistic at the band edges).
- VHF: the exciter must be levelled to about +7.5 dBm at the input connector and must never
  exceed +10 dBm (the limit under antenna mismatch); keep the 3 dB input pad.
- UHF: 420 MHz is predicted at 4.8 W; the margin against the low-frequency stability limit is thin.
- VHF: the edge-launch SMA is made for 1.57 mm boards; on 0.8 mm the ground legs need a shim or fillet.
- UHF: minimum hole-to-hole spacing of 0.20 mm in the via array needs confirming with the fab.
- Stability is verified to 2 GHz only (limit of the vendor data).

## Tooling note

The KiCad files are script-generated (`tools/kigen`) and then checked with KiCad's own ERC/DRC.
The workflow follows the public kistack skill documents (schematic → PCB → layout → gerbers →
export → render); its `kicad_edit` tool was not available, so the generator library stands in for it.
