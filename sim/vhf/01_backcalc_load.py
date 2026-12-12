#!/usr/bin/env python3
"""Step 1 - back-calculate the load the vendor tunes present at the device pads
(pins 9/10) at f0 / 2f0 / 3f0, correlate with the vendor's measured Psat and
infer a large-signal load model.  Also cross-check against the small-signal
S33 of the measured 3-port (which is NOT the load-pull optimum).

Outputs: out/01_*.png, out/device_fit.json
"""
import json, itertools
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
from common import *
import device as dv

np.set_printoptions(precision=3, suppress=True, linewidth=160)
psat_vhf = VHF_OP1DB + np.interp(VHF_F, [146e6, 166e6], [0.1, 0.3])   # Psat quoted only at band ends
DS_PSAT = DS_OP1DB + 0.4            # datasheet gain-vs-Pout curve saturates ~0.4 dB above OP1dB
SETS = {
    "vhf": (VHF_F, psat_vhf, vendor_vhf_out),
    "uhf_wide": (UHF_F, UHF_PSAT, vendor_uhf_wide_out),
    "ds": (DS_F, DS_PSAT, vendor_ds_out),
}

print("=== Load presented at the device pads by the vendor output networks ===")
tab = {}
for name, (fs, ps, fn) in SETS.items():
    m = fn(fs); z = zin(m); e = 10 * np.log10(efficiency(m))
    z_nt = zin(fn(fs, traces=False))
    z2 = zin(fn(2 * fs)); z3 = zin(fn(3 * fs))
    tab[name] = (fs, z, e, z2, z3, ps)
    print(f"\n{name}:  f[MHz]  ZL(f0)  [no-trace ZL]  network loss[dB]  ZL(2f0)  ZL(3f0)  Psat_meas[dBm]  P_at_device[dBm]")
    for i in range(len(fs)):
        print(f"  {fs[i]/1e6:5.0f}  {z[i]:.2f}  [{z_nt[i]:.2f}]  {e[i]:6.2f}  {z2[i]:.2f}  {z3[i]:.2f}  {ps[i]:5.1f}  {ps[i]-e[i]:5.2f}")

# ---------------------------------------------------------------- model fits
N_HARD = 30.0
def pred(p, f, m, soft=True):
    pmax, ropt, ls, cout = p
    zi = zint(zin(m), f, ls * 1e-9, cout * 1e-12)
    fac = soft_factor(zi, ropt, 4.0 if soft else N_HARD)
    return pmax + 10 * np.log10(fac) + 10 * np.log10(efficiency(m))

def fit(which, cout_free, pmax_hi, soft=True):
    S = [(SETS[k][0], SETS[k][1], SETS[k][2](SETS[k][0])) for k in which]
    res = lambda p: np.concatenate([pred(p, f, m, soft) - d for f, d, m in S])
    best = None
    hi = [pmax_hi, 5, 3.5, 250 if cout_free else 1e-3]
    for x0 in itertools.product((37.6, 38.3), (1.5, 2.2, 3.0), (0.2, 1.2), (20, 100) if cout_free else (1e-4,)):
        r = least_squares(res, x0, bounds=([36, 0.5, 0, 0], hi))
        if best is None or r.cost < best.cost:
            best = r
    return best.x, np.sqrt(np.mean(best.fun ** 2)), np.abs(best.fun).max()

print("\n=== Load-line (Cripps) model fits:  P = Pmax * min(R/Ropt, Ropt*G) at the intrinsic plane,")
print("    intrinsic plane = pad plane + series Ls, then shunt Cout ===")
variants = []
for which, cf, hi, soft in [(("vhf",), False, 40, True), (("vhf",), False, 40, False), (("vhf",), True, 40, True),
                            (("vhf", "ds"), True, 39.2, True), (("vhf", "ds", "uhf_wide"), True, 39.2, True),
                            (("vhf", "ds"), False, 39.2, True)]:
    x, rms, mx = fit(which, cf, hi, soft)
    variants.append((which, cf, soft, x, rms, mx))
    w0 = 2 * np.pi * 150e6
    zopt = 1 / (1 / x[1] - 1j * w0 * x[3] * 1e-12) - 1j * w0 * x[2] * 1e-9
    print(f"  data={'+'.join(which):16s} Cout_free={cf!s:5s} soft={soft!s:5s} -> Pmax={x[0]:.2f} dBm Ropt={x[1]:.2f} ohm "
          f"Ls={x[2]:.2f} nH Cout={x[3]:.0f} pF | rms {rms:.2f} dB max {mx:.2f} dB | Zopt@150MHz = {zopt:.2f}")

# Model ensemble carried forward (see report for the reasoning)
H1 = variants[0][3]      # VHF data only: series-L type optimum
H2 = variants[3][3]      # VHF + datasheet tune, Cout allowed, Pmax bounded to a physically credible 39.2 dBm
H1h = variants[1][3]     # VHF data only, ideal (hard) load-line construction: the most load-sensitive model
ens = {
    "H1_vhf_only": dict(pmax=float(H1[0]), ropt=float(H1[1]), ls=float(H1[2]) * 1e-9, cout=float(H1[3]) * 1e-12, n=4.0),
    "H1_hard": dict(pmax=float(H1h[0]), ropt=float(H1h[1]), ls=float(H1h[2]) * 1e-9, cout=float(H1h[3]) * 1e-12, n=N_HARD),
    "H2_vhf_plus_uhf": dict(pmax=float(H2[0]), ropt=float(H2[1]), ls=float(H2[2]) * 1e-9, cout=float(H2[3]) * 1e-12, n=4.0),
}
# Anchor: the single best measured VHF point (146 MHz)
anchor = dict(f=146e6, z_re=float(tab["vhf"][1][0].real), z_im=float(tab["vhf"][1][0].imag),
              p_conn=float(psat_vhf[0]), p_dev=float(psat_vhf[0] - tab["vhf"][2][0]))
for k, d in ens.items():      # re-anchor each model so it reproduces the measured 146 MHz point exactly
    m = vendor_vhf_out(np.array([146e6]))
    p = d["pmax"] + 10 * np.log10(soft_factor(zint(zin(m), 146e6, d["ls"], d["cout"]), d["ropt"], d["n"])) + 10 * np.log10(efficiency(m))
    d["pmax"] += float(psat_vhf[0] - p[0])
    print(f"  {k}: re-anchored Pmax = {d['pmax']:.2f} dBm (reproduces 37.3 dBm at 146 MHz through the vendor network)")

# ---------------------------------------------------------------- S33 cross-check (small signal!)
f3, S3 = dv.load()
zs33 = Z0 * (1 + S3[:, 2, 2]) / (1 - S3[:, 2, 2])
print("\n=== Small-signal S33 (-25 dBm, port 1 and 2 in 50 ohm) -- NOT the load-pull optimum ===")
for fq in (50, 100, 136, 150, 174, 300, 460, 1000, 2000):
    i = np.argmin(abs(f3 - fq * 1e6)); z = zs33[i]; y = 1 / z
    print(f"  {fq:5d} MHz  Zout={z:.2f}  -> parallel R={1/y.real:.2f} ohm, C={y.imag/(2*np.pi*f3[i])*1e12:.0f} pF ; "
          f"series-equivalent C={-1/(2*np.pi*f3[i]*z.imag)*1e12 if z.imag<0 else float('nan'):.0f} pF")
i0 = np.argmin(abs(f3 - 150e6))
ss = dict(z_re=float(zs33[i0].real), z_im=float(zs33[i0].imag))
print("  small-signal conjugate load at 150 MHz would be %.2f%+.2fj ohm; the power-anchor load is %.2f%+.2fj ohm"
      % (ss["z_re"], -ss["z_im"], anchor["z_re"], anchor["z_im"]))

json.dump(dict(ensemble=ens, anchor=anchor, smallsignal_zout_150=ss,
               note="Pmax in dBm at the device pads; ls [H] series then cout [F] shunt to the intrinsic plane; "
                    "soft_factor(n=4) load-line model; inferred from vendor measured tunes, not a device model"),
          open(os.path.join(OUT, "device_fit.json"), "w"), indent=1)

# ---------------------------------------------------------------- plots
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
for name, c in (("vhf", "C0"), ("uhf_wide", "C1"), ("ds", "C2")):
    fs, z, e, z2, z3, ps = tab[name]
    ax[0].plot(z.real, z.imag, "o-", color=c, label=f"{name} f0")
    for i in (0, len(fs) - 1):
        ax[0].annotate(f"{fs[i]/1e6:.0f}", (z.real[i], z.imag[i]), fontsize=8)
i = (f3 >= 100e6) & (f3 <= 600e6)
ax[0].plot(zs33[i].real, -zs33[i].imag, "k:", label="conj(small-signal Zout), 100-600 MHz")
ax[0].set_xlabel("Re ZL at pads [ohm]"); ax[0].set_ylabel("Im ZL [ohm]"); ax[0].grid(alpha=.3); ax[0].legend(fontsize=8)
ax[0].set_title("Vendor-tune load at device pads (fundamental)")
fs, z, e, z2, z3, ps = tab["vhf"]
ax[1].plot(fs / 1e6, ps, "ko-", label="vendor Psat (connector)")
ax[1].plot(fs / 1e6, ps - e, "k--", label="de-embedded to device pads")
for k, d in ens.items():
    m = vendor_vhf_out(fs)
    ax[1].plot(fs / 1e6, d["pmax"] + 10 * np.log10(soft_factor(zint(zin(m), fs, d["ls"], d["cout"]), d["ropt"], d["n"])) + 10 * np.log10(efficiency(m)), label=f"model {k}")
ax[1].set_xlabel("MHz"); ax[1].set_ylabel("dBm"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=8); ax[1].set_title("146-166 MHz tune: Psat vs model")
ax2 = ax[1].twinx(); ax2.plot(fs / 1e6, VHF_PAE, "r.-"); ax2.set_ylabel("PAE % (measured)", color="r")
# power contours of both models at 150 MHz in the pad plane
R, X = np.meshgrid(np.linspace(0.6, 5, 150), np.linspace(-4, 3, 150))
for (k, d), c in zip(ens.items(), ("C0", "C2", "C3")):
    P = d["pmax"] + 10 * np.log10(soft_factor(zint(R + 1j * X, 150e6, d["ls"], d["cout"]), d["ropt"], d["n"]))
    cs = ax[2].contour(R, X, P, levels=np.arange(35.5, 39.5, 0.5), colors=c, linewidths=0.8)
    ax[2].clabel(cs, fontsize=7, fmt="%.1f")
ax[2].plot(tab["vhf"][1].real, tab["vhf"][1].imag, "ko-", ms=3, label="vendor 146->166 trajectory")
ax[2].plot(anchor["z_re"], anchor["z_im"], "r*", ms=14, label="anchor (146 MHz, 37.8 dBm at pads)")
ax[2].set_xlabel("Re ZL [ohm]"); ax[2].set_ylabel("Im ZL [ohm]"); ax[2].legend(fontsize=8); ax[2].grid(alpha=.3)
ax[2].set_title("Inferred Pout contours at 150 MHz (blue H1, green H1-hard, red H2) [dBm at pads]")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "01_vendor_load_backcalc.png"), dpi=110)
print("\nwrote out/device_fit.json, out/01_vendor_load_backcalc.png")
