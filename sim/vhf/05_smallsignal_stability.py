#!/usr/bin/env python3
"""Step 5 - small-signal design and stability with the measured 3-port.

Complete circuit = input network + GRF5604 3-port (port 2 terminated by the real
VCC1 network) + output network.  Reports S-parameters 136-174 MHz, gain flatness,
VCC1-inductor sweep, mu / mu' / K from 10 MHz to 2 GHz, the evidence for each
stabilising part, supply-voltage sweep, tolerance Monte-Carlo, worst case over
source / load mismatch and the port-2 (VCC1) loop.  Data stops at 2 GHz.
"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *
import device as dv

f, S3 = dv.load(); O = out_abcd(f)
band = (f >= 136e6) & (f <= 174e6)
lf = (f >= 20e6) & (f <= 130e6)

def full(S3x=S3, vv=None, iv=None, pad=True, Ox=None):
    return dv.amp(S3x, z_vcc1(f, vv), in_abcd(f, iv, pad), O if Ox is None else Ox)

def line(tag, S):
    m1, m2 = dv.mu(S); g = db(S[band, 1, 0])
    print(f"  {tag:46s} G {g.min():5.1f}..{g.max():5.1f} dB  S11<= {db(S[band,0,0]).max():6.1f}  S22 {db(S[band,1,1]).min():5.1f}..{db(S[band,1,1]).max():5.1f} | "
          f"mu_min {m1.min():5.2f}@{f[np.argmin(m1)]/1e6:4.0f}  mu'_min {m2.min():5.2f}@{f[np.argmin(m2)]/1e6:4.0f}  (20-130 MHz: {m1[lf].min():5.2f}/{m2[lf].min():5.2f})")

S = full()
print("=== final circuit, Vcc = 5.0 V (3 dB input pad fitted) ===")
print("  f[MHz]   S11     S21     S12     S22   [dB]")
for fq in (136, 140, 144, 146, 148, 155, 162, 168, 174):
    i = np.argmin(abs(f - fq * 1e6))
    print(f"   {fq}  {db(S[i,0,0]):6.1f}  {db(S[i,1,0]):6.2f}  {db(S[i,0,1]):6.1f}  {db(S[i,1,1]):6.1f}")
g = db(S[band, 1, 0]); print(f"  gain {g.min():.1f}..{g.max():.1f} dB (ripple {g.max()-g.min():.2f} dB) ; out-of-band gain peak {db(S[:,1,0]).max():.1f} dB at {f[np.argmax(db(S[:,1,0]))]/1e6:.0f} MHz")
print("  NOTE: S22 is poor by design - the pads are presented with the large-signal power load, not the small-signal conjugate.")

print("\n=== evidence for the stabilising parts (mu = source-side, mu' = load-side geometric stability factor) ===")
Sb = dv.reduce2(S3, np.full(len(f), 50.0)); m1, m2 = dv.mu(Sb)
print(f"  bare device, VCC1 port terminated in 50 ohm:        mu_min {m1.min():.2f}  mu'_min {m2.min():.2f}  -> unconditionally stable")
Sb = dv.reduce2(S3, z_vcc1(f, dict(R8=None))); m1, m2 = dv.mu(Sb)
print(f"  bare device, VCC1 = 56 nH + decoupling (no R8):     mu_min {m1.min():.2f}@{f[np.argmin(m1)]/1e6:.0f} MHz  max|S11| {abs(Sb[:,0,0]).max():.2f}@{f[np.argmax(abs(Sb[:,0,0]))]/1e6:.0f} MHz"
      "  -> the inductive stage-1 collector load creates negative input resistance at 40-90 MHz")
for tag, vv, iv, pad in (("no R7, no R8, no pad", dict(R8=None), dict(R7=None), False),
                         ("R7=220 only", dict(R8=None), {}, False), ("R7=500 only (vendor value at the pin)", dict(R8=None), dict(R7=500.), False),
                         ("R8=120 only", {}, dict(R7=None), False), ("R8=120 + R7=500", {}, dict(R7=500.), False),
                         ("R8=120 + R7=220 (chosen), no pad", {}, {}, False), ("R8=120 + R7=220 + 3 dB pad (chosen)", {}, {}, True),
                         ("R8=240 + R7=440 (both stabilisers halved), no pad", dict(R8=240.), dict(R7=440.), False)):
    line(tag, full(vv=vv, iv=iv, pad=pad))

print("\n=== VCC1 (interstage) inductor sweep, R8=120, R7=220, pad ===")
for L in (27, 33, 39, 47, 56, 68, 82, 100):
    line(f"L1 = {L} nH", full(vv=dict(L1=L * 1e-9)))
print("  without R8:")
for L in (39, 56, 82):
    line(f"L1 = {L} nH, R8 open", full(vv=dict(L1=L * 1e-9, R8=None)))

print("\n=== supply-voltage files (chosen circuit, pad omitted = worst case) ===")
for t in dv.VCC_TAGS:
    ff, Sx = dv.load(t); line(f"Vcc = {t.replace('p','.')} V", full(Sx, pad=False))

# tolerance Monte Carlo on stability (pad omitted)
rng = np.random.default_rng(1); mins = []
for n in range(300):
    ov = {k: OUT_VALUES[k] * (1 + rng.uniform(-1, 1) * CAP_TOL[k]) for k in CAP_TOL}
    ov["C12"] = rng.uniform(0.01e-12, 22e-12)                       # trim range
    P = out_parts(ov)
    for k in ("L4", "L5", "L6", "L7"):
        P[k] = P[k].scaled(1 + rng.uniform(-1, 1) * IND_TOL[k], rng.uniform(0.8, 1.2))
    iv = dict(L2=IN_VALUES["L2"] * rng.uniform(.95, 1.05), C6=IN_VALUES["C6"] * rng.uniform(.95, 1.05), R7=IN_VALUES["R7"] * rng.uniform(.99, 1.01))
    vv = dict(L1=VCC1_VALUES["L1"] * rng.uniform(.95, 1.05), R8=VCC1_VALUES["R8"] * rng.uniform(.99, 1.01), C3=VCC1_VALUES["C3"] * rng.uniform(.5, 1.2))
    Sx = full(vv=vv, iv=iv, pad=False, Ox=out_abcd(f, parts=P)); m1, m2 = dv.mu(Sx); mins.append((m1.min(), m2.min(), m1[lf].min(), m2[lf].min()))
mins = np.array(mins)
print(f"\n=== 300-run tolerance Monte Carlo (no pad): min mu {mins[:,0].min():.3f}, min mu' {mins[:,1].min():.3f}; in 20-130 MHz: {mins[:,2].min():.2f} / {mins[:,3].min():.2f} ===")

# mismatch worst case (no pad)
Sn = full(pad=False)
print("\n=== worst case over terminations (chosen circuit without the pad) ===")
ph = np.exp(1j * np.linspace(0, 2 * np.pi, 72, endpoint=False))
for vs in (3.5, 10.0, 1e9):
    r = (vs - 1) / (vs + 1)
    gi = np.max([abs(dv.gin(Sn, r * p)) for p in ph], axis=0); go = np.max([abs(dv.gout(Sn, r * p)) for p in ph], axis=0)
    print(f"  load VSWR {'inf (|G|=1)' if vs > 1e6 else vs}: max |Gamma_in| = {gi.max():.3f} at {f[np.argmax(gi)]/1e6:.0f} MHz ; "
          f"source VSWR same: max |Gamma_out| = {go.max():.3f} at {f[np.argmax(go)]/1e6:.0f} MHz")
# port-2 (VCC1) loop: reflection looking into device port 2 with ports 1 and 3 terminated by the real
# networks, for source and load anywhere on |Gamma| = 0.999 at the connectors; |G_dev2 * G_net2| < 1
# for all of them is a sufficient condition for no oscillation in the VCC1 loop.
ph8 = 0.999 * np.exp(1j * np.linspace(0, 2 * np.pi, 16, endpoint=False))
def loop2(vv=None, pad=True, iv=None):
    A = in_abcd(f, iv, pad=pad); z2 = z_vcc1(f, vv); g2n = (z2 - Z0) / (z2 + Z0); w = np.zeros(len(f))
    for gs in [0] + list(ph8):
        zsrc = zout(A, Z0 * (1 + gs) / (1 - gs)); g1 = (zsrc - Z0) / (zsrc + Z0)
        for gl in [0] + list(ph8):
            zld = zin(O, Z0 * (1 + gl) / (1 - gl)); g3 = (zld - Z0) / (zld + Z0)
            a_ = 1 - S3[:, 0, 0] * g1; b_ = -S3[:, 0, 2] * g3; c_ = -S3[:, 2, 0] * g1; d_ = 1 - S3[:, 2, 2] * g3; det = a_ * d_ - b_ * c_
            b1 = (d_ * S3[:, 0, 1] - b_ * S3[:, 2, 1]) / det; b3 = (a_ * S3[:, 2, 1] - c_ * S3[:, 0, 1]) / det
            w = np.maximum(w, abs((S3[:, 1, 1] + S3[:, 1, 0] * g1 * b1 + S3[:, 1, 2] * g3 * b3) * g2n))
    return w
print("  VCC1-port loop, max |Gamma_dev2 * Gamma_net2| over all reactive source/load terminations (<1 required):")
for tag, kw in (("chosen (R8=120, R7=220, 3 dB pad)", {}), ("chosen but pad omitted", dict(pad=False)), ("pad omitted, R7 lowered to 150", dict(pad=False, iv=dict(R7=150.))),
                ("R8 open, pad fitted", dict(vv=dict(R8=None))), ("R8 open, pad omitted", dict(vv=dict(R8=None), pad=False))):
    w = loop2(**kw); print(f"    {tag:36s} {w.max():.3f} at {f[np.argmax(w)]/1e6:.0f} MHz")
print("  -> the 3 dB pad is part of the stabilisation (keeps the source from being fully reflective); if it must be")
print("     omitted, lower R7 to 150 ohm.")
print("\n  Unverified: > 2 GHz (no data; vendor datasheet shows mu >= 1 to 20 GHz on its EVB), large-signal / parametric stability,")
print("  bias ramp-up transients (AN007), temperature (-40 C raises gain ~1.5 dB).")

# ------------------------------------------------------------------ plots
fig, ax = plt.subplots(2, 3, figsize=(17, 9))
for r, c, t in ((0, 0, "S11"), (1, 0, "S21"), (1, 1, "S22")):
    ax[0, 0].plot(f / 1e6, db(S[:, r, c]), label=t)
ax[0, 0].set_xscale("log"); ax[0, 0].set_ylim(-60, 40); ax[0, 0].axvspan(136, 174, color="g", alpha=.1); ax[0, 0].legend(); ax[0, 0].grid(alpha=.3, which="both")
ax[0, 0].set_title("Final circuit small-signal S-parameters [dB], 10 MHz - 2 GHz")
k = (f >= 120e6) & (f <= 190e6)
ax[0, 1].plot(f[k] / 1e6, db(S[k, 1, 0]), label="S21"); a2 = ax[0, 1].twinx(); a2.plot(f[k] / 1e6, db(S[k, 0, 0]), "C1", label="S11"); a2.plot(f[k] / 1e6, db(S[k, 1, 1]), "C2", label="S22")
ax[0, 1].axvspan(136, 174, color="g", alpha=.1); ax[0, 1].set_ylabel("S21 dB"); a2.set_ylabel("S11, S22 dB"); a2.legend(fontsize=8); ax[0, 1].grid(alpha=.3); ax[0, 1].set_title("In-band gain and return loss")
for L in (33, 56, 100):
    ax[0, 2].plot(f[f < 400e6] / 1e6, db(full(vv=dict(L1=L * 1e-9))[f < 400e6, 1, 0]), label=f"L1={L} nH, R8=120")
ax[0, 2].plot(f[f < 400e6] / 1e6, db(full(vv=dict(R8=None))[f < 400e6, 1, 0]), "k:", label="L1=56 nH, no R8")
ax[0, 2].set_ylim(0, 40); ax[0, 2].axvspan(136, 174, color="g", alpha=.1); ax[0, 2].legend(fontsize=8); ax[0, 2].grid(alpha=.3); ax[0, 2].set_title("Gain vs VCC1 (interstage) inductor")
for tag, vv, iv, pad, st in (("no stabilisation", dict(R8=None), dict(R7=None), False, "r"), ("R7=500 only", dict(R8=None), dict(R7=500.), False, "y"),
                             ("R8=120 + R7=220, no pad", {}, {}, False, "b"), ("chosen incl. 3 dB pad", {}, {}, True, "g")):
    Sx = full(vv=vv, iv=iv, pad=pad); m1, m2 = dv.mu(Sx)
    ax[1, 0].plot(f / 1e6, m1, st, label=tag); ax[1, 1].plot(f / 1e6, m2, st, label=tag)
for a, t in ((ax[1, 0], "mu (source side)"), (ax[1, 1], "mu' (load side)")):
    a.axhline(1, color="k", lw=.8); a.set_xscale("log"); a.set_ylim(-1, 4); a.grid(alpha=.3, which="both"); a.legend(fontsize=8); a.set_title(t + ", 10 MHz - 2 GHz")
for t in dv.VCC_TAGS:
    ff, Sx = dv.load(t); m1, m2 = dv.mu(full(Sx, pad=False)); ax[1, 2].plot(f / 1e6, np.minimum(m1, m2), label=t.replace("p", ".") + " V")
ax[1, 2].axhline(1, color="k", lw=.8); ax[1, 2].set_xscale("log"); ax[1, 2].set_ylim(0.9, 2.5); ax[1, 2].grid(alpha=.3, which="both"); ax[1, 2].legend(fontsize=7, ncol=2)
ax[1, 2].set_title("min(mu, mu') vs supply voltage (no pad)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "05_smallsignal_stability.png"), dpi=110)

# stability circles at the worst unstabilised frequency
fig, ax = plt.subplots(1, 2, figsize=(11, 5.5)); t = np.linspace(0, 2 * np.pi, 400)
for a, (tag, vv, iv) in zip(ax, (("no stabilisation", dict(R8=None), dict(R7=None)), ("R8=120 + R7=220 (no pad)", {}, {}))):
    Sx = full(vv=vv, iv=iv, pad=False); a.plot(np.cos(t), np.sin(t), "k")
    for fq, c in ((45, "C0"), (62, "C1"), (67, "C2"), (87, "C3"), (155, "C4")):
        i = np.argmin(abs(f - fq * 1e6)); s11, s12, s21, s22 = Sx[i, 0, 0], Sx[i, 0, 1], Sx[i, 1, 0], Sx[i, 1, 1]; dl = s11 * s22 - s12 * s21
        cs = np.conj(s11 - dl * np.conj(s22)) / (abs(s11) ** 2 - abs(dl) ** 2); rs = abs(s12 * s21 / (abs(s11) ** 2 - abs(dl) ** 2))
        a.plot(cs.real + rs * np.cos(t), cs.imag + rs * np.sin(t), c, label=f"{fq} MHz (|S22|={abs(s22):.2f}, |S11|={abs(s11):.2f})")
    a.set_xlim(-2.5, 2.5); a.set_ylim(-2.5, 2.5); a.set_aspect("equal"); a.legend(fontsize=7); a.grid(alpha=.3); a.set_title("Source stability circles: " + tag)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "05_stability_circles.png"), dpi=110)
print("\nwrote out/05_smallsignal_stability.png, out/05_stability_circles.png")
