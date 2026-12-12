#!/usr/bin/env python3
"""Step 2 - validate the small-signal model (measured 3-port + passive networks)
by reproducing the vendor's two VHF tunes (VNA plots on page 3 of each PDF).

The EVB trace lengths are those the vendor uses in the ADS model of this EVB
(3Port_ADS_Sim_Guide_5604.pdf): input 500/50/30/120 mil, VCC1 60/90 mil,
output 80/60/30/30/85/200/200 mil of 50-ohm line on 16-mil er=3.38.

Also tests alternative readings of the 146-166 input network photo; only the
reading used in the report reproduces the measured S11 (dip near 178 MHz).
"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import *
import device as dv

f, S3 = dv.load()
tl = lambda mil: evb_tl(f, mil)
se = lambda part: series(part.z(f))
sh = lambda part: shunt(part.z(f))
cap = lambda C, R=0.1: Cap(C, R, esl=0.5e-9)
lqg = lambda L, srf: Ind(L, 18, 150e6, srf, 0.3)       # Murata LQG15HS multilayer: Q ~18 @150 MHz
HP0402_56 = Ind(56e-9, 40, 150e6, 1.76e9, 0.3)         # Coilcraft 0402HP-56N

def z_vcc1(L=HP0402_56):
    return zin(cascade(tl(60), se(L), tl(90), sh(cap(100e-9, 0.05))), 1e6)

def in146(variant="photo"):
    r350, r500 = Res(350), Res(500)
    l150, l39 = lqg(150e-9, 0.9e9), lqg(39e-9, 2.2e9)
    if variant == "photo":      # [350R sh][150nH sh] - 12pF - [39nH sh] - 47pF - [500R sh] - pin
        return cascade(tl(500), sh(r350), sh(l150), se(cap(12e-12)), tl(50), sh(l39), tl(30), se(cap(47e-12)), sh(r500), tl(120))
    if variant == "swap_L":     # 39 nH at the input node, 150 nH in the middle
        return cascade(tl(500), sh(r350), sh(l39), se(cap(12e-12)), tl(50), sh(l150), tl(30), se(cap(47e-12)), sh(r500), tl(120))
    if variant == "no_R":       # photo reading without the two resistors
        return cascade(tl(500), sh(l150), se(cap(12e-12)), tl(50), sh(l39), tl(30), se(cap(47e-12)), tl(120))
    if variant == "39_series":  # 39 nH read as a series part
        return cascade(tl(500), sh(r350), sh(l150), se(cap(12e-12)), tl(50), se(l39), tl(30), se(cap(47e-12)), sh(r500), tl(120))

def in156():                    # [350R sh] - 56nH series - [180nH sh] - 68pF - [500R sh] - pin
    return cascade(tl(500), sh(Res(350)), se(lqg(56e-9, 1.9e9)), tl(50), sh(lqg(180e-9, 0.85e9)), tl(30), se(cap(68e-12)), sh(Res(500)), tl(120))

out = vendor_vhf_out(f)
MEAS = {"146-166": {146: (-8.77, 35.36, -71.5, -4.93), 150: (-9.77, 36.01, -68.7, -6.34), 166: (-15.10, 36.01, -70.9, -6.53)},
        "156-162": {156: (-17.87, 37.41, -68.0, -8.24), 159: (-18.73, 37.31, -66.7, -8.42), 162: (-19.65, 37.07, -68.7, -7.89)}}
res = {}
for name, net in (("146-166", in146()), ("156-162", in156())):
    S = dv.amp(S3, z_vcc1(), net, out); res[name] = S
    print(f"\n=== vendor {name} MHz tune: model vs measured markers (dB) ===")
    print("   f     S11 mod/meas     S21 mod/meas     S12 mod/meas     S22 mod/meas")
    err = []
    for fm, me in MEAS[name].items():
        i = np.argmin(abs(f - fm * 1e6))
        mo = (db(S[i, 0, 0]), db(S[i, 1, 0]), db(S[i, 0, 1]), db(S[i, 1, 1]))
        err.append([mo[0] - me[0], mo[1] - me[1], mo[3] - me[3]])
        print(f"  {fm}  " + "   ".join(f"{a:6.1f}/{b:6.1f}" for a, b in zip(mo, me)))
    err = np.array(err)
    j = (f > 100e6) & (f < 260e6); k = np.argmin(db(S[j, 0, 0]))
    print(f"  S11 minimum: model {db(S[j,0,0])[k]:.1f} dB at {f[j][k]/1e6:.0f} MHz (measured plot: about -25 dB @ ~178 MHz for 146-166, -32 dB @ ~180 MHz for 156-162)")
    print(f"  mean abs error: S11 {abs(err[:,0]).mean():.1f} dB, S21 {abs(err[:,1]).mean():.2f} dB, S22 {abs(err[:,2]).mean():.1f} dB")

print("\n=== alternative readings of the 146-166 input network (S11 @146/150/166, dip) ===")
for v in ("photo", "swap_L", "no_R", "39_series"):
    S = dv.amp(S3, z_vcc1(), in146(v), out)
    i = [np.argmin(abs(f - x * 1e6)) for x in (146, 150, 166)]
    j = (f > 100e6) & (f < 260e6); k = np.argmin(db(S[j, 0, 0]))
    print(f"  {v:10s} S11 = {db(S[i[0],0,0]):6.1f} {db(S[i[1],0,0]):6.1f} {db(S[i[2],0,0]):6.1f}  dip {db(S[j,0,0])[k]:6.1f} dB @ {f[j][k]/1e6:.0f} MHz ; S21@150 {db(S[i[1],1,0]):.1f}")
print("  measured:  S11 =   -8.8   -9.8  -15.1  dip ~-25 dB @ ~178 MHz ; S21@150 36.0")

# source impedance presented to pins 3/4 by the vendor input networks
print("\n=== source impedance at pins 3/4 (looking back into the vendor input network, 50-ohm source) ===")
for name, net in (("146-166", in146()), ("156-162", in156())):
    zs = zout(net)
    for fm in (146, 156, 166):
        i = np.argmin(abs(f - fm * 1e6)); print(f"  {name} {fm} MHz: Zs = {zs[i]:.1f} ohm")
z11 = Z0 * (1 + S3[:, 0, 0]) / (1 - S3[:, 0, 0])
for fm in (136, 150, 174):
    i = np.argmin(abs(f - fm * 1e6)); print(f"  device Zin (S11, other ports 50 ohm) {fm} MHz: {z11[i]:.1f} ohm")

fig, ax = plt.subplots(2, 2, figsize=(13, 8)); j = f <= 500e6
for name, c in (("146-166", "C0"), ("156-162", "C1")):
    S = res[name]
    for a, (r, cc, t) in zip(ax.flat, ((0, 0, "S11"), (1, 0, "S21"), (0, 1, "S12"), (1, 1, "S22"))):
        a.plot(f[j] / 1e6, db(S[j, r, cc]), color=c, label=f"model {name}")
        col = {"S11": 0, "S21": 1, "S12": 2, "S22": 3}[t]
        a.plot(list(MEAS[name]), [v[col] for v in MEAS[name].values()], "o", color=c, mfc="none", ms=9, label=f"vendor measured {name}")
        a.set_title(t + " [dB]"); a.grid(alpha=.3); a.set_xlabel("MHz")
ax[0, 0].legend(fontsize=8); ax[0, 0].set_ylim(-40, 5); ax[0, 1].set_ylim(-40, 45); ax[1, 1].set_ylim(-20, 5)
plt.suptitle("Model validation: measured 3-port + vendor VHF networks vs vendor VNA markers")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "02_validation_vendor_tunes.png"), dpi=110)
print("\nwrote out/02_validation_vendor_tunes.png")
