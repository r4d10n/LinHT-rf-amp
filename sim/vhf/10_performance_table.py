#!/usr/bin/env python3
"""Step 10 - PREDICTED performance table, 136-174 MHz (nothing here is measured).

Reasoning chain: vendor measured Psat/PAE (146-166 MHz tune) -> de-embedded to the
device pads with the vendor network model -> load-line models H1/H1-hard/H2 anchored
on the 146 MHz point -> our network's pad-plane load and loss -> connector power.
Small-signal gain from the measured 3-port.  Harmonics from the worst-case harmonic
source model.  Writes out/performance_table.md and out/performance.json.
"""
import json
import numpy as np
from network import *
import device as dv

ENS = load_fit()["ensemble"]
FT = np.array([136, 140, 144, 146, 148, 155, 162, 168, 174]) * 1e6
m = out_abcd(FT); eff = efficiency(m)
P = np.array([p_pred(m, FT, d) for d in ENS.values()])
p_lo, p_typ, p_hi = P.min(0), np.median(P, 0), P.max(0)
H = harmonics(FT)
f, S3 = dv.load(); S = dv.amp(S3, z_vcc1(f), in_abcd(f), out_abcd(f))
gss = np.array([db(S[np.argmin(abs(f - x)), 1, 0]) for x in FT])
ETA = 0.65                                  # device-plane efficiency at the max-power load (vendor: 64.8 % at 146 MHz)
pw = 10 ** (p_typ / 10) / 1e3; ppad = pw / eff
icc = ppad / ETA / 5.0; pae = 100 * (pw - 10 ** ((p_typ - gss + 3.5) / 10) / 1e3) / (icc * 5.0)
pin = p_typ - 0.15 - (gss - 3.0)            # drive for ~3 dB compression (Pout ~ Psat - 0.15 dB), from the vendor gain-vs-Pout curves
T85 = -0.6                                  # vendor: OP1dB 146 MHz 37.2 (25 C) -> 36.6 (85 C)
hdr = "| f [MHz] | Psat @SMA typ [dBm] | model range [dBm] | Psat [W] | @85 C base [dBm] | PAE [%] | Icc [A] | Gain ss [dB] | Pin @J2 [dBm] | H2 [dBc] | H3 [dBc] | ZL at pads [ohm] | net loss [dB] |"
sep = "|" + "---|" * 13
lines = [hdr, sep]; z = zin(m)
for i, f0 in enumerate(FT):
    lines.append(f"| {f0/1e6:.0f} | {p_typ[i]:.1f} | {p_lo[i]:.1f} .. {p_hi[i]:.1f} | {pw[i]:.1f} | {p_typ[i]+T85:.1f} | {pae[i]:.0f} | {icc[i]:.2f} | {gss[i]:.1f} | {pin[i]:+.1f} | "
                 f"<= {H[2][i]:.0f} | <= {max(H[3][i], H[4][i], H[5][i]):.0f} | {z[i].real:.2f}{z[i].imag:+.2f}j | {-10*np.log10(eff[i]):.2f} |")
txt = "\n".join(lines)
print("PREDICTED performance (25 C, Vcc = 5.0 V at the pads' feed, Iccq 248 mA, 3 dB input pad) - not measured\n")
print(txt)
print("\nnotes: Psat typ = median of the three load models; range = min..max of the models (model uncertainty only).")
print("       Add +-0.3 dB untuned component tolerance (step 7), -0.6 dB at 85 C base, unit-to-unit spread unknown.")
print("       H3 column = worst of H3/H4/H5.  Harmonic numbers assume worst-case device harmonic currents (see report).")
print(f"       band summary: Psat typ {p_typ.min():.1f}..{p_typ.max():.1f} dBm ({pw.min():.1f}..{pw.max():.1f} W), pessimistic model {p_lo.min():.1f} dBm; 144-148 MHz typ {p_typ[2:5].min():.1f}..{p_typ[2:5].max():.1f} dBm")
open(os.path.join(OUT, "performance_table.md"), "w").write(txt + "\n")
json.dump(dict(f_mhz=(FT / 1e6).tolist(), psat_typ_dbm=p_typ.tolist(), psat_lo_dbm=p_lo.tolist(), psat_hi_dbm=p_hi.tolist(), pae_pct=pae.tolist(),
               icc_a=icc.tolist(), gain_ss_db=gss.tolist(), pin_dbm=pin.tolist(), h2_dbc=H[2].tolist(), h3_dbc=H[3].tolist(), loss_db=(-10 * np.log10(eff)).tolist()),
          open(os.path.join(OUT, "performance.json"), "w"), indent=1)
print("wrote out/performance_table.md, out/performance.json")
