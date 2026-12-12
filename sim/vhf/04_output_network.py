#!/usr/bin/env python3
"""Step 4 - chosen output matching + harmonic-filter network (device pads -> SMA).

Load presented at the pads (f0, 2f0, 3f0), dissipative loss and its breakdown,
predicted saturated power for both inferred load models, predicted harmonic
levels, wideband response, part stress (RF current / voltage / dissipation at
6 W and under 3.5:1 load VSWR) and load-pull sensitivity to antenna VSWR.
"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *

fit = load_fit(); ENS = fit["ensemble"]; AN = fit["anchor"]
FT = np.array([136, 140, 144, 146, 148, 155, 162, 168, 174]) * 1e6
fb = np.linspace(130e6, 180e6, 201)

print("=== component values ===")
print({k: (f"{v*1e12:g} pF" if k.startswith("C") else f"{v} nH") for k, v in OUT_VALUES.items()}, "(C12 ~0 = not fitted; L5 = (value, number in parallel))")
m = out_abcd(FT); z1 = zin(m); eff = efficiency(m)
z2 = zin(out_abcd(2 * FT)); z3 = zin(out_abcd(3 * FT))
H = harmonics(FT)
print("\n f[MHz]   ZL(f0) at pads    ZL(2f0)       ZL(3f0)      loss[dB]  Psat: H1   H1hard   H2 [dBm @SMA]   H2    H3    H4    H5 [dBc]")
for i, f0 in enumerate(FT):
    print(f"  {f0/1e6:5.0f}  {z1[i]:.2f}  {z2[i]:.2f}  {z3[i]:.2f}  {10*np.log10(eff[i]):6.2f}   "
          f"{p_pred(m, FT, ENS['H1_vhf_only'])[i]:6.2f}  {p_pred(m, FT, ENS['H1_hard'])[i]:6.2f}  {p_pred(m, FT, ENS['H2_vhf_plus_uhf'])[i]:6.2f}   "
          + " ".join(f"{H[h][i]:6.1f}" for h in (2, 3, 4, 5)))
print(f"\nanchor (vendor 146 MHz): ZL = {AN['z_re']:.2f}{AN['z_im']:+.2f}j ohm -> {AN['p_dev']:.2f} dBm at pads, {AN['p_conn']:.1f} dBm at the vendor's connector")

# loss breakdown at 155 MHz: remove the loss of one part at a time
f0 = np.array([155e6]); base = 10 * np.log10(efficiency(out_abcd(f0)))[0]
print("\n=== dissipative loss breakdown @155 MHz (total %.3f dB) ===" % -base)
P = out_parts()
class Lossless:
    def __init__(s, p): s.p = p
    def z(s, f): return 1j * np.imag(s.p.z(f))
for k in ("C10", "C11", "C12", "L4", "L5", "C13", "C14", "L6", "C15", "C16", "L7", "C17", "C18", "C19"):
    Q = dict(P); Q[k] = Lossless(P[k])
    d = 10 * np.log10(efficiency(out_abcd(f0, parts=Q)))[0] - base
    print(f"   {k:4s} {d*1000:6.1f} mdB")

# ---------------------------------------------------------------- stress
def stress(f0, pout=6.0, gl=0.0):
    """Node voltages / branch currents for pout [W] delivered into the load with
    reflection coefficient gl at the connector (worst part stress under mismatch
    is evaluated at constant *device current*, see text)."""
    f = np.array([f0]); P = out_parts(); g = GEO
    zl = Z0 * (1 + gl) / (1 - gl)
    # walk from the load back to the pads accumulating ABCD of the remaining network
    sh = lambda p: ("p", p); se = lambda p: ("s", p)
    tpad = lambda f_, mm: tline(f_, g["z_pad"], mm * 1e-3, 3.3, 2.0)
    seq = [("t", tpad, g["pad_c1"]), sh(P["C10"]), sh(P["C11"]), ("t", tlow, g["c1_feed"]), sh(P["C12"]), ("p", Ser(P["L4"], P["C4"])),
           ("t", tlow, g["feed_l5"]), se(P["L5"]), ("t", tlow, g["l5_c2"]), sh(P["C13"]), sh(P["C14"]), ("t", t50, g["c2_l6"]),
           ("s", Par(P["L6"], P["C15"])), ("t", t50, g["l6_c3"]), sh(P["C16"]), ("t", t50, g["c3_l7"]), ("s", Par(P["L7"], P["C17"])),
           ("t", t50, g["l7_c4"]), sh(P["C18"]), ("t", t50, g["c4_blk"]), se(P["C19"]), ("t", t50, g["blk_sma"])]
    names = ["", "C10", "C11", "", "C12", "L4", "", "L5", "", "C13", "C14", "", "L6||C15", "", "C16", "", "L7||C17", "", "C18", "", "C19", ""]
    V = np.sqrt(2 * pout * abs(zl) ** 2 / zl.real) + 0j; I = V / zl       # at the load (peak)
    out = {}
    for (el, nm) in reversed(list(zip(seq, names))):
        if el[0] == "t":
            M = el[1](f, el[2])[0]
        elif el[0] == "s":
            zz = el[1].z(f)[0]; M = np.array([[1, zz], [0, 1]])
            if nm:
                vdrop = I * zz
                if "||" in nm:
                    a, b = nm.split("||")
                    out[a] = (abs(vdrop), abs(vdrop / P[a].z(f)[0]), 0.5 * abs(vdrop / P[a].z(f)[0]) ** 2 * P[a].z(f)[0].real)
                    out[b] = (abs(vdrop), abs(vdrop / P[b].z(f)[0]), 0.5 * abs(vdrop / P[b].z(f)[0]) ** 2 * P[b].z(f)[0].real)
                else:
                    out[nm] = (abs(vdrop), abs(I), 0.5 * abs(I) ** 2 * zz.real)
        else:
            zz = el[1].z(f)[0]; M = np.array([[1, 0], [1 / zz, 1]])
            if nm:
                ib = V / zz
                if nm == "L4":
                    zz = P["L4"].z(f)[0]
                out[nm] = (abs(ib * zz) if nm == "L4" else abs(V), abs(ib), 0.5 * abs(ib) ** 2 * zz.real)
        V, I = M[0, 0] * V + M[0, 1] * I, M[1, 0] * V + M[1, 1] * I
    return out, abs(V), abs(I)

print("\n=== part stress, 6 W into 50 ohm (peak V across part, RMS current, dissipation) worst over 136-174 MHz ===")
worst = {}
for f0 in FT:
    st, vp, ip = stress(f0)
    for k, (v, i, p) in st.items():
        w = worst.setdefault(k, [0, 0, 0]); w[0] = max(w[0], v); w[1] = max(w[1], i / np.sqrt(2)); w[2] = max(w[2], p)
worst_m = {}
for f0 in FT:
    st0, vp0, ip0 = stress(f0)
    for ph in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        gl = (3.5 - 1) / (3.5 + 1) * np.exp(1j * ph)
        st, vp, ip = stress(f0, 6.0, gl)
        # the device is both current- and voltage-limited: scale the drive so that neither the pad
        # current nor 1.2x the pad voltage exceeds the matched-load value
        k_i = min(ip0 / ip, 1.2 * vp0 / vp)
        for k, (v, i, p) in st.items():
            w = worst_m.setdefault(k, [0, 0, 0]); w[0] = max(w[0], v * k_i); w[1] = max(w[1], i * k_i / np.sqrt(2)); w[2] = max(w[2], p * k_i ** 2)
print("  part     matched: Vpk[V]  Irms[A]  P[mW]   |  3.5:1 VSWR any phase (device I and 1.2xV limited): Vpk  Irms  P[mW]")
for k in worst:
    a, b = worst[k], worst_m[k]
    print(f"  {k:5s}          {a[0]:6.1f}  {a[1]:6.2f}  {a[2]*1e3:6.1f}   |                      {b[0]:6.1f}  {b[1]:5.2f}  {b[2]*1e3:6.1f}")
st, vp, ip = stress(155e6)
print(f"  device pads @155 MHz, 6 W out: V = {vp:.2f} Vpk, I = {ip:.2f} Apk ({ip/np.sqrt(2):.2f} Arms)")

# ---------------------------------------------------------------- antenna VSWR pulling of the pad-plane load
print("\n=== antenna VSWR -> load at pads / predicted Psat range (model H1), 155 MHz ===")
for vs in (1.5, 2.0, 3.5):
    ps = []; zs = []
    for ph in np.linspace(0, 2 * np.pi, 36, endpoint=False):
        gl = (vs - 1) / (vs + 1) * np.exp(1j * ph); zl = Z0 * (1 + gl) / (1 - gl)
        mm = out_abcd(np.array([155e6])); z = zin(mm, zl)[0]; zs.append(z)
        d = ENS["H1_vhf_only"]
        A, B, C, D = mm[0, 0, 0], mm[0, 0, 1], mm[0, 1, 0], mm[0, 1, 1]
        e = zl.real / np.real((A * zl + B) * np.conj(C * zl + D))
        ps.append(d["pmax"] + 10 * np.log10(p_factor(z, 155e6, d)) + 10 * np.log10(e))
    zs = np.array(zs)
    print(f"  VSWR {vs}:1  Re ZL {zs.real.min():.2f}..{zs.real.max():.2f} ohm, Im ZL {zs.imag.min():.2f}..{zs.imag.max():.2f} ohm, delivered power {min(ps):.1f}..{max(ps):.1f} dBm")

# ---------------------------------------------------------------- plots
fig, ax = plt.subplots(2, 3, figsize=(17, 9))
mb = out_abcd(fb); zb = zin(mb)
ax[0, 0].plot(fb / 1e6, zb.real, label="Re ZL"); ax[0, 0].plot(fb / 1e6, zb.imag, label="Im ZL")
vz = zin(vendor_vhf_out(fb)); ax[0, 0].plot(fb / 1e6, vz.real, "C0:", label="Re, vendor 146-166 network"); ax[0, 0].plot(fb / 1e6, vz.imag, "C1:", label="Im, vendor")
ax[0, 0].axhline(AN["z_re"], color="C0", lw=.5, ls="--"); ax[0, 0].axhline(AN["z_im"], color="C1", lw=.5, ls="--")
ax[0, 0].axvspan(136, 174, color="g", alpha=.08); ax[0, 0].set_title("Load at device pads, fundamental [ohm] (dashed = vendor 146 MHz anchor)"); ax[0, 0].legend(fontsize=8); ax[0, 0].grid(alpha=.3)
ax[0, 1].plot(fb / 1e6, 10 * np.log10(efficiency(mb)), label="this design (match + harmonic filter)")
ax[0, 1].plot(fb / 1e6, 10 * np.log10(efficiency(vendor_vhf_out(fb))), ":", label="vendor 146-166 network (no filter)")
ax[0, 1].axvspan(136, 174, color="g", alpha=.08); ax[0, 1].set_title("Dissipative loss pads -> connector [dB]"); ax[0, 1].legend(fontsize=8); ax[0, 1].grid(alpha=.3)
for (k, d), c in zip(ENS.items(), ("C0", "C2", "C3")):
    ax[0, 2].plot(fb / 1e6, p_pred(mb, fb, d), color=c, label=f"this design, model {k}")
    ax[0, 2].plot(fb / 1e6, p_pred(vendor_vhf_out(fb), fb, d), ":", color=c, label=f"vendor 146-166 network, {k}")
ax[0, 2].plot(VHF_F / 1e6, VHF_OP1DB + np.interp(VHF_F, [146e6, 166e6], [.1, .3]), "ko", ms=4, label="vendor measured Psat")
ax[0, 2].axhline(37, color="r", lw=.8); ax[0, 2].axvspan(136, 174, color="g", alpha=.08); ax[0, 2].set_ylim(34.5, 38.5)
ax[0, 2].set_title("PREDICTED saturated power at connector [dBm], 25 C"); ax[0, 2].legend(fontsize=7); ax[0, 2].grid(alpha=.3)
fw = np.linspace(10e6, 2e9, 2000); sw = abcd2s(out_abcd(fw)); zt = transz(out_abcd(fw))
ax[1, 0].plot(fw / 1e6, db(zt / np.abs(transz(out_abcd(np.array([155e6])))[0])), label="transimpedance |V_load/I_dev| rel. 155 MHz")
ax[1, 0].plot(fw / 1e6, db(sw[:, 1, 0]), lw=.7, label="S21 in a 50 ohm system (not the operating condition)")
for lo, hi, c in ((272, 348, "r"), (408, 522, "m"), (544, 696, "y")):
    ax[1, 0].axvspan(lo, hi, color=c, alpha=.12)
ax[1, 0].axvspan(136, 174, color="g", alpha=.12); ax[1, 0].set_ylim(-120, 10); ax[1, 0].set_xscale("log")
ax[1, 0].set_title("Wideband response (bands: f0, 2f0, 3f0, 4f0)"); ax[1, 0].legend(fontsize=8); ax[1, 0].grid(alpha=.3, which="both")
fh = np.linspace(136e6, 174e6, 77); Hh = harmonics(fh)
for h in (2, 3, 4, 5):
    ax[1, 1].plot(fh / 1e6, Hh[h], label=f"H{h}")
ax[1, 1].axhline(-60, color="r"); ax[1, 1].set_title("PREDICTED harmonics at connector [dBc] (worst-case source model)"); ax[1, 1].legend(); ax[1, 1].grid(alpha=.3)
ax[1, 1].set_xlabel("fundamental [MHz]")
ax[1, 2].plot(zb.real, zb.imag, "b-", label="this design 130-180 MHz"); k = (fb >= 136e6) & (fb <= 174e6); ax[1, 2].plot(zb.real[k], zb.imag[k], "b-", lw=3, label="136-174 MHz")
ax[1, 2].plot(vz.real, vz.imag, "k:", label="vendor network 130-180 MHz"); ax[1, 2].plot(AN["z_re"], AN["z_im"], "r*", ms=14, label="anchor")
R, X = np.meshgrid(np.linspace(0.8, 4, 120), np.linspace(-3.5, 1, 120))
for (kk, d), c in zip(ENS.items(), ("C0", "C2", "C3")):
    cs = ax[1, 2].contour(R, X, d["pmax"] + 10 * np.log10(p_factor(R + 1j * X, 155e6, d)), levels=[36.5, 37, 37.5, 37.8], colors=c, linewidths=.7)
    ax[1, 2].clabel(cs, fontsize=7, fmt="%.1f")
ax[1, 2].set_xlabel("Re ZL"); ax[1, 2].set_ylabel("Im ZL"); ax[1, 2].legend(fontsize=7); ax[1, 2].grid(alpha=.3); ax[1, 2].set_title("Pad-plane load vs inferred power contours (dBm at pads)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "04_output_network.png"), dpi=110)
print("\nwrote out/04_output_network.png")
