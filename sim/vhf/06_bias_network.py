#!/usr/bin/env python3
"""Step 6 - bias / decoupling network impedance, 100 kHz - 6 GHz (ngspice AC,
cross-checked against the Python models), to show there are no high-Q
resonances in the feed networks and that the collector feed does not disturb
the in-band match.

Probes (1 A AC current source, |V| = |Z|):
  Z_cold : cold end of the collector feed inductor L4 (node VCC2_RF)
  Z_pads : RF_OUT pads looking into feed + PDN only (RF network removed)
  Z_vcc1 : what pin 13 sees (L1 || R8 + decoupling + supply)
  Z_ven1 : what pin 16 sees
with and without the ferrite bead FB1, and for a stiff / inductive host supply.
"""
import subprocess, tempfile, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *

def netlist(bead=True, lsup=20e-9, rsup=0.05, probe="cold"):
    n = ["* GRF5604 VHF PA bias network",
         # host supply: ideal source behind lead inductance + resistance (header pin + wire)
         "Vs vs 0 dc 5 ac 0", f"Lsup vs v2a {lsup}", f"Rsup v2a v2 {rsup}",
         # bulk decoupling on V2 (10uF 0603 X5R derated to 6uF at 5 V, ESR 5 mohm, ESL 0.6 nH)
         "C5 v2 c5a 6u", "R5 c5a c5b 0.005", "L5 c5b 0 0.6n",
         "C23 v2 c23a 6u", "R23 c23a c23b 0.005", "L23 c23b 0 0.6n",
         "C24 v2 c24a 100n", "R24 c24a c24b 0.03", "L24 c24b 0 0.5n",
         # TVS junction capacitance
         "Ctvs v2 0 400p"]
    if bead:   # BLM21PG220SN1: 22 ohm @100 MHz, DCR 10 mohm  ->  (R || L) + DCR, small shunt C
        n += ["Rfb v2 fb1 0.01", "Lfb fb1 vrf 80n", "Rfbp fb1 vrf 28", "Cfb fb1 vrf 0.4p"]
    else:
        n += ["Rfb v2 vrf 0.001"]
    n += [  # RF bypass at the cold end of L4
        "C4 vrf c4a 1n", "R4 c4a c4b 0.1", "L4c c4b 0 0.65n",
        "C22 vrf c22a 100p", "R22 c22a c22b 0.08", "L22 c22b 0 0.65n",
        # L4 0908SQ-27N: 27.3 nH, SRF 3.2 GHz, Q 75 @150 MHz -> Rs 0.34 ohm at 150 MHz (fixed)
        "L4 vrf l4a 27.3n", "R4s l4a pads 0.34", "C4p vrf pads 0.09p",
        # C10+C11+C12 at the pads (310 pF) so the low-frequency feed resonance is visible
        "C10 pads c10a 310p", "R10 c10a c10b 0.04", "L10 c10b 0 0.3n",
        # BIAS pin 12 fed from V2 (bulk side) through R10 = 0R, C21 1 nF at the pin
        "Rb v2 bias 0.05", "C21 bias c21a 1n", "R21 c21a c21b 0.1", "L21 c21b 0 0.65n",
        # VCC1: V1 = V2 through JP1, C3 100n + C20 100p, L1 56 nH (LQG15HS, Rs 0.5) || R8 120
        "Rjp v2 v1 0.02", "C3 v1 c3a 100n", "R3 c3a c3b 0.03", "L3 c3b 0 0.7n",
        "C20 v1 c20a 100p", "R20 c20a c20b 0.08", "L20 c20b 0 0.65n",
        "L1 v1 l1a 56n", "R1s l1a vcc1 0.5", "C1p v1 vcc1 0.125p", "R8 v1 vcc1 120",
        # VEN1: ENABLE (host GPIO, 50 ohm) - R2 1.96k - pin 16 with C1 1 nF
        "Ren en 0 50", "R2 en ven1 1960", "C1 ven1 c1a 1n", "R1c c1a c1b 0.1", "L1c c1b 0 0.65n"]
    node = dict(cold="vrf", pads="pads", vcc1="vcc1", ven1="ven1")[probe]
    n += [f"Iac 0 {node} dc 0 ac 1", ".control", "set wr_singlescale", "ac dec 200 100k 6g",
          f"wrdata OUTFILE vr({node}) vi({node})", ".endc", ".end"]
    return "\n".join(n)

def run(**kw):
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "o.txt"); cir = os.path.join(td, "c.cir")
        open(cir, "w").write(netlist(**kw).replace("OUTFILE", out))
        r = subprocess.run(["ngspice", "-b", cir], capture_output=True, text=True)
        if not os.path.exists(out):
            raise SystemExit("ngspice failed:\n" + r.stdout[-2000:] + r.stderr[-2000:])
        d = np.loadtxt(out)
    return d[:, 0], d[:, 1] + 1j * d[:, 2]

def peaks(f, z, lo=1e5, hi=6e9):
    """local maxima of |Z| with their Q estimated from the -3 dB width."""
    a = np.abs(z); res = []
    for i in range(1, len(a) - 1):
        if a[i] > a[i - 1] and a[i] >= a[i + 1] and lo < f[i] < hi:
            j = i
            while j > 0 and a[j] > a[i] / np.sqrt(2): j -= 1
            k = i
            while k < len(a) - 1 and a[k] > a[i] / np.sqrt(2): k += 1
            res.append((f[i], a[i], f[i] / max(f[k] - f[j], 1.0)))
    return res

fig, ax = plt.subplots(2, 2, figsize=(14, 9))
print("=== bias / decoupling impedance (ngspice AC) ===")
for a, (probe, title) in zip(ax.flat, (("cold", "Z at cold end of L4 (VCC2_RF)"), ("pads", "Z at RF_OUT pads: C10-12 + feed + PDN only"),
                                       ("vcc1", "Z seen by pin 13 (VCC1)"), ("ven1", "Z seen by pin 16 (VEN1)"))):
    for kw, lab, st in ((dict(bead=True), "FB1 fitted, supply lead 20 nH", "b"), (dict(bead=False), "no bead (FB1 = 0R)", "r--"),
                        (dict(bead=True, lsup=200e-9, rsup=0.2), "FB1 fitted, 200 nH / 0.2 ohm supply lead", "g:")):
        f, z = run(probe=probe, **kw); a.loglog(f, np.abs(z), st, label=lab)
        pk = [(x, y, q) for x, y, q in peaks(f, z) if q > 3]
        ib = (f >= 136e6) & (f <= 174e6)
        print(f"  {probe:5s} {lab:42s} |Z| in band {np.abs(z[ib]).min():7.2f}..{np.abs(z[ib]).max():7.2f} ohm ; "
              f"resonant peaks with Q>3: " + (", ".join(f"{x/1e6:.1f} MHz |Z|={y:.1f} Q={q:.0f}" for x, y, q in pk) or "none"))
    a.axvspan(136e6, 174e6, color="g", alpha=.1); a.set_title(title); a.grid(alpha=.3, which="both"); a.legend(fontsize=8); a.set_xlabel("Hz"); a.set_ylabel("|Z| ohm")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "06_bias_network.png"), dpi=110)

# effect of the real PDN at the cold end of L4 on the in-band match (Python, using the ngspice cold-end impedance)
f, zc = run(probe="cold", bead=True); f2, zc2 = run(probe="cold", bead=False)
fi = np.array([136e6, 155e6, 174e6])
class ZTab:
    def __init__(s, f, z): s.f, s.zz = f, z
    def z(s, fq): return np.interp(fq, s.f, s.zz.real) + 1j * np.interp(fq, s.f, s.zz.imag)
print("\n=== pad-plane load with the full PDN at the cold end of L4 instead of the ideal 1 nF bypass ===")
z0 = zin(out_abcd(fi))
for lab, tab in (("FB1 fitted", ZTab(f, zc)), ("no bead", ZTab(f2, zc2))):
    P = out_parts(); P["C4"] = tab; z1 = zin(out_abcd(fi, parts=P))
    print(f"  {lab:11s}: " + "  ".join(f"{a:.2f} -> {b:.2f}" for a, b in zip(z0, z1)))
# stability re-check with the real PDN impedance at the cold end of L4 (instead of the ideal bypass)
import device as dv
fd, S3 = dv.load()
print("\n=== stability (measured 3-port) with the ngspice PDN impedance at the cold end of L4, pad omitted ===")
for lab, tab in (("ideal 1 nF bypass", None), ("FB1 fitted", ZTab(f, zc)), ("no bead", ZTab(f2, zc2))):
    P = out_parts()
    if tab is not None: P["C4"] = tab
    Sx = dv.amp(S3, z_vcc1(fd), in_abcd(fd, pad=False), out_abcd(fd, parts=P)); m1, m2 = dv.mu(Sx); lf = (fd > 20e6) & (fd < 130e6)
    print(f"  {lab:18s}: mu_min {m1.min():.3f} at {fd[np.argmin(m1)]/1e6:.0f} MHz, mu'_min {m2.min():.3f} at {fd[np.argmin(m2)]/1e6:.0f} MHz ; 20-130 MHz {m1[lf].min():.2f}/{m2[lf].min():.2f}")
# impedance the pads see with the complete output network terminated in 50 ohm (this design vs vendor EVB)
fw = np.logspace(5, np.log10(6e9), 1200)
P = out_parts(); P["C4"] = ZTab(f, zc)
zo = zin(out_abcd(fw, parts=P)); zvn = zin(vendor_vhf_out(fw))
plt.figure(figsize=(8, 4.5)); plt.loglog(fw, np.abs(zo), label="this design (full PDN, 50 ohm load)"); plt.loglog(fw, np.abs(zvn), "k:", label="vendor 146-166 EVB network")
plt.axvspan(136e6, 174e6, color="g", alpha=.1); plt.grid(alpha=.3, which="both"); plt.legend(); plt.xlabel("Hz"); plt.ylabel("|Z| at RF_OUT pads [ohm]")
plt.title("Impedance presented to the collector, 100 kHz - 6 GHz"); plt.tight_layout(); plt.savefig(os.path.join(OUT, "06_collector_impedance.png"), dpi=110)
for lab, zz in (("this design", zo), ("vendor EVB", zvn)):
    pk = [(x, y, q) for x, y, q in peaks(fw, zz) if y > 5]
    print(f"  collector impedance peaks, {lab}: " + ", ".join(f"{x/1e6:.1f} MHz |Z|={y:.0f} ohm Q={q:.1f}" for x, y, q in pk))

# cross-check ngspice vs python for Z_vcc1 (independent implementations of the same network)
fz, zv = run(probe="vcc1")
zp = z_vcc1(fz)        # python model (includes 2 x 1 mm of line; ngspice netlist does not)
k = (fz > 1e6) & (fz < 1e9)
print("\n  cross-check Z_vcc1 ngspice vs Python model, 1 MHz-1 GHz: median |dZ|/|Z| = %.1f %%" % (100 * np.median(np.abs(zv[k] - zp[k]) / np.abs(zp[k]))))
print("wrote out/06_bias_network.png, out/06_collector_impedance.png")
