#!/usr/bin/env python3
"""Step 8 - independent verification of the output match + harmonic filter.

The design scripts use an in-house ABCD cascade.  Here the SAME network is
solved two other ways and compared:
  (1) scikit-rf: every element built as an S-parameter 2-port and cascaded
      with skrf's own S-matrix cascade (transmission lines from skrf media);
  (2) ngspice AC nodal analysis of a netlist generated from the part values
      (frequency-dependent loss via behavioural resistors, T elements for lines).
Compared quantities: load impedance at the pads, dissipative loss, and the
transimpedance used for the harmonic prediction, 100 MHz - 1 GHz.
(Lines are taken lossless in all three for an exact comparison.)
"""
import subprocess, tempfile, os
import numpy as np
import skrf as rf
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import network as nw
from network import *

C0 = 299792458.0
# lossless lines for all three methods
nw.t50 = lambda f, mm: tline(f, 50.0, mm * 1e-3, 3.3)
nw.tlow = lambda f, mm: tline(f, 25.0, mm * 1e-3, 3.4)
_tl = nw.tline
nw.tline = lambda f, z0, l, er=3.0, loss_db_per_m=0.0: _tl(f, z0, l, er, 0.0)

f = np.linspace(100e6, 1000e6, 451)
P = out_parts(); g = GEO
m = nw.out_abcd(f)
z_abcd = zin(m); eff_abcd = efficiency(m); zt_abcd = transz(m)

# ---------------------------------------------------------------- (1) scikit-rf
freq = rf.Frequency.from_f(f, unit="hz")
def ser(z):
    s = np.zeros((len(f), 2, 2), complex); d = z + 2 * Z0
    s[:, 0, 0] = s[:, 1, 1] = z / d; s[:, 0, 1] = s[:, 1, 0] = 2 * Z0 / d
    return rf.Network(frequency=freq, s=s, z0=Z0)
def shn(z):
    y = 1 / z; s = np.zeros((len(f), 2, 2), complex); d = 2 + y * Z0
    s[:, 0, 0] = s[:, 1, 1] = -y * Z0 / d; s[:, 0, 1] = s[:, 1, 0] = 2 / d
    return rf.Network(frequency=freq, s=s, z0=Z0)
def line(z0, er, mm):
    med = rf.media.DefinedGammaZ0(frequency=freq, z0=z0, gamma=1j * 2 * np.pi * f * np.sqrt(er) / C0)
    n = med.line(mm * 1e-3, unit="m")
    n.renormalize(Z0)
    return n
chain = [line(g["z_pad"], 3.3, g["pad_c1"]), shn(P["C10"].z(f)), shn(P["C11"].z(f)), line(25, 3.4, g["c1_feed"]), shn(P["C12"].z(f)),
         shn(Ser(P["L4"], P["C4"]).z(f)), line(25, 3.4, g["feed_l5"]), ser(P["L5"].z(f)), line(25, 3.4, g["l5_c2"]),
         shn(P["C13"].z(f)), shn(P["C14"].z(f)), line(50, 3.3, g["c2_l6"]), ser(Par(P["L6"], P["C15"]).z(f)), line(50, 3.3, g["l6_c3"]),
         shn(P["C16"].z(f)), line(50, 3.3, g["c3_l7"]), ser(Par(P["L7"], P["C17"]).z(f)), line(50, 3.3, g["l7_c4"]), shn(P["C18"].z(f)),
         line(50, 3.3, g["c4_blk"]), ser(P["C19"].z(f)), line(50, 3.3, g["blk_sma"])]
net = chain[0]
for n in chain[1:]:
    net = net ** n
s = net.s
z_skrf = Z0 * (1 + s[:, 0, 0]) / (1 - s[:, 0, 0])
eff_skrf = np.abs(s[:, 1, 0]) ** 2 / (1 - np.abs(s[:, 0, 0]) ** 2)
zt_skrf = Z0 * s[:, 1, 0] / (1 - s[:, 0, 0])            # V2/I1 with port 2 matched

# ---------------------------------------------------------------- (2) ngspice
L = []; cnt = [0]
def nn():
    cnt[0] += 1; return f"n{cnt[0]}"
def spice_ind(name, ind, a, b):
    k = 2 * np.pi * ind.L * np.sqrt(ind.fref) / ind.Qref        # Rs = k*sqrt(f)
    cp = 1 / ((2 * np.pi * ind.srf) ** 2 * ind.L); x = nn()
    L.extend([f"L{name} {a} {x} {ind.L:.6e}", f"R{name} {x} {b} r='max({k:.6e}*sqrt(hertz),{ind.rdc:.6e})'", f"C{name}p {a} {b} {cp:.6e}"])
def spice_cap(name, cap, a, b, lextra=0.0):
    x, y = nn(), nn()
    L.extend([f"C{name} {a} {x} {cap.C:.6e}", f"R{name} {x} {y} r='{cap.esr0:.6e}*sqrt(hertz/{cap.f0:.6e})'", f"L{name}s {y} {b} {cap.esl + lextra:.6e}"])
def spice_line(name, z0, er, mm, a, b):
    L.append(f"T{name} {a} 0 {b} 0 Z0={z0} TD={mm*1e-3*np.sqrt(er)/C0:.6e}")
def shc(name, node):        # shunt cap built by parts.shunt_c: Ser(Cap, Lpar)
    spice_cap(name, P[name].parts[0], node, "0", P[name].parts[1].L)
node = "pads"; i = 0
def adv(z0, er, mm):
    global node, i
    i += 1; nxt = f"t{i}"; spice_line(f"l{i}", z0, er, mm, node, nxt); node = nxt
adv(g["z_pad"], 3.3, g["pad_c1"]); shc("C10", node); shc("C11", node)
adv(25, 3.4, g["c1_feed"]); shc("C12", node)
x = nn(); spice_ind("L4", P["L4"], node, x); spice_cap("C4", P["C4"].parts[0], x, "0", P["C4"].parts[1].L)
adv(25, 3.4, g["feed_l5"]); x = nn(); spice_ind("L5", P["L5"], node, x); node = x
adv(25, 3.4, g["l5_c2"]); shc("C13", node); shc("C14", node)
adv(50, 3.3, g["c2_l6"]); x = nn(); spice_ind("L6", P["L6"], node, x); spice_cap("C15", P["C15"], node, x); node = x
adv(50, 3.3, g["l6_c3"]); shc("C16", node)
adv(50, 3.3, g["c3_l7"]); x = nn(); spice_ind("L7", P["L7"], node, x); spice_cap("C17", P["C17"], node, x); node = x
adv(50, 3.3, g["l7_c4"]); shc("C18", node)
adv(50, 3.3, g["c4_blk"]); x = nn(); spice_cap("C19", P["C19"], node, x); node = x
adv(50, 3.3, g["blk_sma"])
with tempfile.TemporaryDirectory() as td:
    out = os.path.join(td, "o.txt"); cir = os.path.join(td, "c.cir")
    txt = "\n".join(["* VHF output network verification", "I1 0 pads dc 0 ac 1", f"Rload {node} 0 50"] + L +
                    [".control", "set wr_singlescale", "ac lin 451 100e6 1000e6", f"wrdata {out} vr(pads) vi(pads) vr({node}) vi({node})", ".endc", ".end"])
    open(cir, "w").write(txt); open(os.path.join(OUT, "08_output_network.cir"), "w").write(txt.replace(out, "out.txt"))
    r = subprocess.run(["ngspice", "-b", cir], capture_output=True, text=True)
    if not os.path.exists(out):
        raise SystemExit("ngspice failed\n" + r.stdout[-3000:] + r.stderr[-3000:])
    d = np.loadtxt(out)
z_sp = d[:, 1] + 1j * d[:, 2]; vo = d[:, 3] + 1j * d[:, 4]
eff_sp = np.abs(vo) ** 2 / 50 / z_sp.real; zt_sp = vo

def rep(name, z, e, zt):
    k = (f >= 136e6) & (f <= 174e6)
    print(f"  {name:10s} in-band: max |dZL| = {np.abs(z-z_abcd)[k].max():.1e} ohm ; max |d loss| = {np.abs(10*np.log10(e/eff_abcd))[k].max():.1e} dB ; "
          f"100-1000 MHz: max |d transimpedance| = {np.abs(db(zt/zt_abcd)).max():.1e} dB, max |dZL|/|ZL| = {np.max(np.abs(z-z_abcd)/np.abs(z_abcd)):.1e}")
print("=== agreement with the ABCD result used by the design scripts ===")
rep("scikit-rf", z_skrf, eff_skrf, zt_skrf); rep("ngspice", z_sp, eff_sp, zt_sp)
for fq in (136e6, 155e6, 174e6, 310e6, 465e6):
    i_ = np.argmin(abs(f - fq))
    print(f"  {fq/1e6:5.0f} MHz  ZL: abcd {z_abcd[i_]:.4f}  skrf {z_skrf[i_]:.4f}  ngspice {z_sp[i_]:.4f} | |Zt| dB-ohm: {db(zt_abcd[i_]):8.3f} {db(zt_skrf[i_]):8.3f} {db(zt_sp[i_]):8.3f}")

fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
ax[0].plot(f / 1e6, db(zt_abcd), label="ABCD (design scripts)"); ax[0].plot(f / 1e6, db(zt_skrf), "--", label="scikit-rf cascade"); ax[0].plot(f / 1e6, db(zt_sp), ":", label="ngspice AC")
ax[0].set_title("Transimpedance |V_load / I_pads| [dB-ohm]"); ax[0].legend(); ax[0].grid(alpha=.3); ax[0].set_xlabel("MHz")
k = (f >= 120e6) & (f <= 190e6)
for z, st, lab in ((z_abcd, "-", "ABCD"), (z_skrf, "--", "scikit-rf"), (z_sp, ":", "ngspice")):
    ax[1].plot(f[k] / 1e6, z.real[k], "C0" + st, label="Re " + lab); ax[1].plot(f[k] / 1e6, z.imag[k], "C1" + st, label="Im " + lab)
ax[1].set_title("Load at pads [ohm]"); ax[1].legend(fontsize=7, ncol=3); ax[1].grid(alpha=.3); ax[1].set_xlabel("MHz")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "08_verify_independent.png"), dpi=110)
print("wrote out/08_verify_independent.png, out/08_output_network.cir")
