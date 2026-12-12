# One GRF5604 for both 136–174 MHz and 420–450 MHz: output-match study

Question: with a single device, what arrangement transfers the most power in both bands?
Scripts and logs: `sim/dualband/` (`01_architectures.py`, `01b_more.py`, `02_input_interstage.py`,
`03_recommended.py`, logs and JSON in `out/`). Plot: `sim/dualband/out/dualband_power.png`.

**Simulation only.** The device is represented by the two load-line models inferred from the
vendor's measured tunes in the single-band studies (VHF: 37.9 dBm maximum at the pads, optimum
2.0 Ω behind 1.1 nH; UHF: 39.0 dBm, 2.4 Ω), not by load-pull data. Passive parts include Q, ESR,
mounting inductance and short traces; switches are 0.5 Ω on, 0.3 pF off.

## Why this is hard

- The device wants about 2 Ω in both bands; 50 Ω down to 2 Ω over a 3.3 : 1 frequency span needs
  several sections, and every extra section adds loss at UHF.
- The second and third harmonics of VHF (272–522 MHz) fall on or next to the UHF band. Any network
  that passes UHF also passes VHF harmonics, so the two bands **cannot share one output path to
  the antenna**: a band switch and separate harmonic filters are needed whatever the match.

## Results at the 50 Ω output of the match (standard part values)

| Arrangement | VHF 136–174 MHz | UHF 420–450 MHz |
|---|---|---|
| Single-band reference (same models, 2 sections) | 37.3–37.5 dBm | 38.55 dBm |
| Fixed, 2 sections | 32.2–37.3 | 32.8–35.3 |
| Fixed, 3 sections | 35.6–37.4 | 36.7–37.3 |
| **Fixed, 4 sections (no switches)** | **36.1–37.5** | **37.2–37.5** |
| 2 sections, one switched capacitor (best position) | 35.0–37.0 | 36.0–37.7 |
| 2 sections, switched capacitor at the pads only | 33.2–34.6 | 34.3–36.6 |
| **3 sections, switched capacitors at positions 3 and 4** | **36.4–37.3** | **37.5–37.9** |
| 2 sections, three switched capacitors | 36.6–36.9 | 37.6–37.8 |

The dual-band penalty against a single-band match is about 0.1–1.2 dB at VHF (worst at the band
edges) and 0.7–1.3 dB at UHF.

## Recommended arrangement

`device → fixed 4-section low-pass match → SPDT band switch (50 Ω) → VHF or UHF harmonic filter → antenna`

Fixed match, device pads to 50 Ω (shunt capacitors to ground, series inductors, high-Q parts):

| Position | Value |
|---|---|
| C1 at the pads | 82 pF |
| Collector feed to VCC2 | 56 nH (larger is better, up to 120 nH) |
| L1 / C2 | 1.5 nH / 56 pF |
| L2 / C3 | 3.3 nH / 39 pF |
| L3 / C4 | 4.7 nH / 43 pF |
| L4 / C5 | 8.2 nH / 16 pF |
| DC block | 220 pF |

Predicted at the antenna, with 0.3 dB for the band switch and the harmonic-filter losses of the
single-band designs (0.25 dB VHF, 0.20 dB UHF):

| | VHF | UHF |
|---|---|---|
| Fixed 4-section match | 35.6–37.0 dBm (3.6–5.0 W; ≥ 4.4 W from 142 to 168 MHz) | 36.7–37.0 dBm (4.7–5.0 W) |
| 3 sections + two switched capacitors | 35.9–36.8 dBm (3.9–4.8 W) | 37.0–37.4 dBm (5.0–5.5 W) |

Why the fixed network is preferred: it gives up about 0.3–0.4 dB at UHF but has no switch in the
matching network. In the switched version the open switches see 22–24 V peak at 6 W and the closed
ones carry 0.5–0.7 A (0.1–0.2 W each), which needs high-voltage switches with their own bias
circuits. Switching a capacitor directly at the pads is the worst choice: over 1 A through the switch.

Switched alternative (if UHF power matters most): C1 91 pF, feed 47 nH, L1 1.0 nH, C2 56 pF,
L2 3.3 nH, C3 30 pF fixed + 62 pF switched, L3 15 nH, C4 7.5 pF fixed + 24 pF switched;
switches closed for VHF.

## Input and interstage (vendor 3-port S-parameters, both bands with one network)

3 dB input pad, 220 pF block, 6.8 nH series, 220 Ω (AC-coupled) shunt at the input pins, 33 nH on
VCC1 (pin 13). Result: gain 32.8–35.0 dB at VHF and 29.6–31.0 dB at UHF, input return loss better
than 10 dB in both bands, µ and µ′ ≥ 1 from 10 MHz to 2 GHz at all eight supply-voltage files.
This was evaluated with the switched output network; it has not been re-run with the fixed one.

## Limits of this study

- 5 W on both bands from one device is not predicted: the worst case is 3.6 W at the VHF band
  edges. Two separate single-band amplifiers remain the higher-power option.
- The two device models come from different vendor tunes and disagree on the series inductance;
  a second VHF model gives a minimum about 0.2–0.5 dB lower for most arrangements.
- Tolerances, harmonic terminations, layout parasitics and the band switch itself are not
  simulated; the harmonic filters are taken from the single-band designs.
- No board has been designed for this arrangement.

## Pictures of the arrangements

A *section* is one series inductor followed by one shunt capacitor; each section raises the
impedance one step on the way from about 2 Ω at the device to 50 Ω. *Fixed* means the same parts
serve both bands.

![Fixed networks with 2, 3 and 4 sections](dualband/1-sections.png)

A *switched capacitor* is an extra capacitor that a switch grounds in VHF mode and leaves open in
UHF mode, so that position has a larger value at VHF.

![Switched-capacitor variants](dualband/2-switched.png)

## One amplifier against one amplifier per band

![System options](dualband/3-system-options.png)

| | A. Two amplifiers, two antennas | B. Two amplifiers, one antenna | C. One amplifier, one antenna |
|---|---|---|---|
| VHF at the antenna | 5.1–5.4 W | 4.8–5.1 W | 3.4–4.7 W |
| UHF at the antenna | 4.8–6.2 W | 4.5–5.8 W | 4.5–4.7 W |
| GRF5604 devices | 2 | 2 | 1 |
| Parts in the output path | match + filter per band | plus a passive diplexer | match, band switch, two filters, diplexer |
| Output switching | none | none | band switch carrying full power |
| Drive input | one per band | one per band (or an input switch) | one for both bands |
| Both bands at once | yes | yes | no |

Options B and C assume 0.25 dB for the diplexer and C assumes 0.3 dB for the band switch; neither
part is simulated. In C the diplexer can be replaced by a second switch (about the same loss), or
omitted if two antenna connectors are acceptable (VHF 3.6–5.0 W, UHF 4.7–5.0 W).

Heat is the same in every option: only one device transmits at a time and it dissipates about the
same power, so the duty-cycle limits of the single-band modules still apply.
