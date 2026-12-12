#!/usr/bin/env python3
"""Impedance of the supply / bias networks from 100 kHz to 6 GHz (new design vs
existing board) to show there are no high-Q resonances, plus an ngspice
cross-check of the rail network."""
import numpy as np, matplotlib, subprocess, tempfile, os, shutil
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf, design as D, sdev

f = np.logspace(5, np.log10(6e9), 1500)
w = 2 * np.pi * f
srlc = lambda r, l, c: r + 1j * w * l + 1 / (1j * w * c)
par = lambda *z: 1 / sum(1 / x for x in z)

# ---- parts as fixed series-RLC (ESR at its own SRF region; same values go to ngspice)
P = dict(c220p=(0.08, 0.5e-9, 220e-12), c10n=(0.05, 0.55e-9, 10e-9), c22u=(0.004, 0.6e-9, 10e-6),   # 22 uF 0805 X5R 10 V -> ~10 uF at 5 V bias
         cpoly=(0.040, 2.0e-9, 47e-6), c100n=(0.03, 0.5e-9, 100e-9), c100p=(0.10, 0.5e-9, 100e-12), c1n=(0.08, 0.5e-9, 1e-9),
         c10u0402=(0.006, 0.45e-9, 2.5e-6))                                                       # 10 uF 0402 6.3 V X6S -> ~2.5 uF at 5 V
lead = 0.05 + 1j * w * 50e-9            # supply lead / connector to a stiff source (50 nH, 50 mOhm)
fet = 0.016 + 1j * w * 1.5e-9           # reverse-polarity P-FET Rds(on) + package

rail_new = par(srlc(*P["c100n"]), srlc(*P["c100n"]), srlc(*P["c22u"]), srlc(*P["c22u"]), srlc(*P["cpoly"]) + 1j * w * 3e-9, lead + fet)
rail_mixed = par(srlc(*P["c220p"]), srlc(*P["c10n"]), srlc(*P["c22u"]), srlc(*P["c22u"]), srlc(*P["cpoly"]) + 1j * w * 3e-9, lead + fet)
rail_old = par(srlc(*P["c1n"]), srlc(*P["c10u0402"]), lead)
rail_new_nolead = par(srlc(*P["c100n"]), srlc(*P["c100n"]), srlc(*P["c22u"]), srlc(*P["c22u"]), srlc(*P["cpoly"]) + 1j * w * 3e-9)

# VCC1 network seen from pin 13
def vcc1(l, rl, cold):
    zl = rf.z_ind(f, l, "LQW15AN", 6e9) + rl
    return rf.zin(rf.cascade([rf.tl(f, 1.5, 50, 2.95), rf.ser(zl), rf.tl(f, 2.3, 50, 2.95)]), cold)
cold_new = par(srlc(*P["c100n"]), 1j * w * 3e-9 + rail_new)
cold_mixed = par(srlc(*P["c100n"]), srlc(*P["c100p"]), 1j * w * 3e-9 + rail_new)
cold_old = par(srlc(*P["c100n"]), 1j * w * 5e-9 + rail_old)
z13_new = vcc1(15e-9, 2.2, cold_new); z13_old = vcc1(20e-9, 0.0, cold_old)
# VEN pins: 1 nF at the pin, resistor to the enable buffer (low-Z source)
zen1 = par(srlc(*P["c1n"]), 1960 + 0j * w); zen2 = par(srlc(*P["c1n"]), 6040 + 0j * w)
# BIAS pin 12: 0R to rail node, 1 nF at pin
zbias = 1j * w * 2e-9 + rail_new                       # vendor style: 0R, no cap at the pin
zbias_cap = par(srlc(*P["c1n"]), 1j * w * 2e-9 + rail_new)   # rejected variant: extra 1 nF at the pin
# isolation: fraction of RF voltage at the L2 cold node (rail) that appears at the VCC1 cold node
iso_new = np.abs(srlc(*P["c100n"]) / (srlc(*P["c100n"]) + 1j * w * 3e-9))
iso_old = np.abs(srlc(*P["c100n"]) / (srlc(*P["c100n"]) + 1j * w * 5e-9))


def peaks(z, name, zlim=1.0):
    a = np.abs(z); res = []
    for i in range(1, len(a) - 1):
        if a[i] > a[i - 1] and a[i] > a[i + 1] and a[i] > zlim:
            # Q from -3 dB width of |Z|
            lo = i; hi = i
            while lo > 0 and a[lo] > a[i] / np.sqrt(2): lo -= 1
            while hi < len(a) - 1 and a[hi] > a[i] / np.sqrt(2): hi += 1
            q = f[i] / max(f[hi] - f[lo], 1.0)
            res.append((f[i], a[i], q))
    txt = "; ".join(f"{p[0]/1e6:.3g} MHz |Z|={p[1]:.2f} ohm Q~{p[2]:.1f}" for p in res) or "none"
    print(f"   {name:42s} max|Z| {a.max():8.2f} ohm @ {f[a.argmax()]/1e6:.3g} MHz | parallel-resonance peaks >{zlim} ohm: {txt}")
    return [dict(f_mhz=p[0] / 1e6, z=p[1], q=p[2]) for p in res]


out = {}
print("Supply rail seen from the L2 (RF choke) cold node:")
out["rail_new"] = peaks(rail_new, "NEW: 2x100n + 2x22u + 47u polymer, lead 50 nH", 0.3)
out["rail_mixed"] = peaks(rail_mixed, "rejected: 220p+10n+2x22u+47u (mixed values)", 0.3)
out["rail_old"] = peaks(rail_old, "EXISTING: 1n + 10u(0402, ~2.5u @5V), lead 50 nH", 0.3)
i435 = np.argmin(abs(f - 435e6)); i870 = np.argmin(abs(f - 870e6))
print(f"   |Z_rail| at 435 / 870 MHz: new {abs(rail_new[i435]):.2f} / {abs(rail_new[i870]):.2f} ohm ; existing {abs(rail_old[i435]):.2f} / {abs(rail_old[i870]):.2f} ohm")
out["rail_435"] = dict(new=float(abs(rail_new[i435])), old=float(abs(rail_old[i435])))
print("Networks seen from device pins:")
out["pin13_new"] = peaks(z13_new, "pin 13 NEW (15 nH + 2.2R, 100n)", 30)
out["pin13_mixed"] = peaks(vcc1(15e-9, 2.2, cold_mixed), "pin 13 rejected variant (100n || 100p)", 30)
out["pin13_old"] = peaks(z13_old, "pin 13 EXISTING (20 nH, 100n)", 30)
out["ven1"] = peaks(zen1, "VEN1 pin (1 nF || 1.96k)", 2500)
out["ven2"] = peaks(zen2, "VEN2 pin (1 nF || 6.04k)", 7000)
out["bias"] = peaks(zbias, "BIAS pin 12 NEW (0R to rail node, no cap)", 3)
out["bias_cap"] = peaks(zbias_cap, "BIAS pin 12 rejected variant (+1 nF at pin)", 3)
# Q of the L1 series resonance (pin 13 short-circuit resonance) : sqrt(L/C)/R
for nm, l, r, c in (("NEW", 15e-9 + 2e-9, 2.2 + 0.1, 100e-9), ("EXISTING", 22e-9, 0.15, 100e-9)):
    print(f"   VCC1 L-C series loop {nm}: f0 = {1/(2*np.pi*np.sqrt(l*c))/1e6:.1f} MHz, Z0 = {np.sqrt(l/c):.2f} ohm, Q = {np.sqrt(l/c)/r:.2f}")
print(f"   rail->VCC1 cold-node voltage coupling at 435 MHz: new {20*np.log10(iso_new[i435]):.1f} dB, existing {20*np.log10(iso_old[i435]):.1f} dB (before L1 and the device's own S32)")
out["iso_435_db"] = dict(new=float(20 * np.log10(iso_new[i435])), old=float(20 * np.log10(iso_old[i435])))

# ---- TX keying droop estimate
for nm, c in (("NEW", 10e-6 * 2 + 47e-6), ("NEW without the polymer cap", 20e-6), ("EXISTING", 2.5e-6)):
    z0 = np.sqrt(50e-9 / c)
    print(f"   keying a 2 A step through a 50 nH supply lead, {nm} ({c*1e6:.1f} uF effective): surge impedance {z0*1e3:.0f} mOhm -> ~{2*z0*1e3:.0f} mV ring amplitude (undamped estimate; the 40 mOhm polymer ESR ~ critically damps the NEW rail)")

# ---- ngspice cross-check of the new rail
if shutil.which("ngspice"):
    def rlc(n, k, node="rail"):
        r, l, c = P[k]; return f"R{n} {node} {n}a {r}\nL{n} {n}a {n}b {l}\nC{n} {n}b 0 {c}\n"
    net = ("* rail impedance\n.options rshunt=1e12\nI1 0 rail AC 1\n" + rlc("a", "c100n") + rlc("b", "c100n") + rlc("c", "c22u") + rlc("d", "c22u")
           + "Lpl rail pl 3e-9\n" + rlc("e", "cpoly", "pl") + "Rlead rail l1 0.066\nLlead l1 0 51.5e-9\n"
           + ".ac dec 100 1e5 6e9\n.control\nrun\nwrdata OUTFILE vm(rail)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as td:
        of = os.path.join(td, "o.txt"); open(os.path.join(td, "n.cir"), "w").write(net.replace("OUTFILE", of))
        subprocess.run(["ngspice", "-b", os.path.join(td, "n.cir")], capture_output=True, text=True)
        dat = np.loadtxt(of)
    zi = np.interp(dat[:, 0], f, np.abs(rail_new))
    err = np.max(np.abs(20 * np.log10(dat[:, 1] / zi)))
    print(f"ngspice cross-check of rail |Z| (701 points 100 kHz-6 GHz): max deviation {err:.3f} dB")
    out["ngspice_rail_maxdev_db"] = float(err)

fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
ax[0].loglog(f / 1e6, abs(rail_new), label="NEW rail at L2 cold node"); ax[0].loglog(f / 1e6, abs(rail_old), "--", label="EXISTING rail (1 nF + 10 uF 0402)")
ax[0].loglog(f / 1e6, abs(rail_new_nolead), ":", label="NEW rail, supply lead open")
ax[0].axvline(435, color="g", lw=.6); ax[0].axvline(870, color="g", lw=.6, ls=":")
ax[0].set_xlabel("MHz"); ax[0].set_ylabel("|Z| ohm"); ax[0].grid(alpha=.3, which="both"); ax[0].legend(fontsize=8); ax[0].set_title("5 V rail impedance")
ax[1].loglog(f / 1e6, abs(z13_new), label="pin 13: NEW VCC1 net (15 nH + 2.2R)"); ax[1].loglog(f / 1e6, abs(z13_old), "--", label="pin 13: EXISTING (20 nH)")
ax[1].loglog(f / 1e6, abs(zen1), label="VEN1 pin"); ax[1].loglog(f / 1e6, abs(zen2), label="VEN2 pin"); ax[1].loglog(f / 1e6, abs(zbias), label="BIAS pin")
ax[1].set_xlabel("MHz"); ax[1].grid(alpha=.3, which="both"); ax[1].legend(fontsize=8); ax[1].set_title("Bias-network impedance at the device pins")
fig.tight_layout(); fig.savefig(rf.OUT + "/07_bias_decoupling.png", dpi=110)
rf.save_json("bias_decoupling.json", out)
