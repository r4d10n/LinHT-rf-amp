#!/usr/bin/env python3
"""Back-calculate the impedances the vendor tunes present to the GRF5604 and
fit a consistent large-signal load model (Ropt in series with Ls, Pmax).

INFERRED, not measured: the only measured inputs are the vendor's published
component values/positions (photos) and Psat/OP1dB tables.
"""
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
import rfmodels as rf

rng = np.random.default_rng(1)


def zl_of(netkw, f, **over):
    kw = dict(netkw); kw.update(over)
    m = rf.out_net_vendor(f, **kw)
    return rf.zin(m), rf.eff(m)


def model_p(par, f, zl, eta):
    pmax, ropt, ls = par[:3]
    return pmax + 10 * np.log10(rf.cripps_prel(zl, f, ropt, ls * 1e-9)) + 10 * np.log10(eta)


FMAX_FIT = 485e6   # points above this are dominated by device gain roll-off


def residuals(par, data):
    r = []
    for name, f, p, zl, eta in data:
        off = par[3] if name.startswith("450-470") else 0.0
        r.append((model_p(par, f, zl, eta) + off - p)[f <= FMAX_FIT])
    return np.concatenate(r)


def build_data(**over):
    data = []
    for name, t in rf.VENDOR_TUNES.items():
        f = np.array(t["f"]) * 1e6
        zl, eta = zl_of(t["net"], f, **over)
        data.append((name, f, np.array(t["p"]), zl, eta))
    return data


def fit(**over):
    data = build_data(**over)
    best = None
    for r0 in (1.2, 1.8, 2.5, 3.5):
        for l0 in (0.5, 1.0, 1.5):
            # DS data are OP1dB; Psat is 0.2..0.8 dB above (DS p.8 gain-vs-Pout)
            s = least_squares(residuals, [38.3, r0, l0, -0.5], args=(data,),
                              bounds=([36, 0.5, 0.0, -0.8], [42, 8, 4, -0.2]))
            if best is None or s.cost < best.cost:
                best = s
    return best, data


if __name__ == "__main__":
    best, data = fit()
    pmax, ropt, ls, off = best.x
    rms = np.sqrt(np.mean(best.fun ** 2))
    i = 0
    for name, f, p, zl, eta in data:
        n = int((f <= FMAX_FIT).sum()); print(f"  residuals (model-meas, dB) {name}: {np.round(best.fun[i:i+n], 2)}"); i += n
    print(f"Nominal-geometry fit: Pmax={pmax:.2f} dBm  Ropt={ropt:.2f} ohm  Ls={ls:.2f} nH  "
          f"DS offset={off:+.2f} dB  rms residual={rms:.2f} dB  max={np.abs(best.fun).max():.2f} dB")

    # ---- uncertainty: geometry / parasitic spread of the vendor EVB model
    samples = []
    for k in range(120):
        over = dict(d1=rng.uniform(1.0, 2.03), lser_k=rng.uniform(0.85, 1.0), eeff=rng.uniform(2.7, 3.2),
                    z0=rng.uniform(45, 55), mount=rng.uniform(0.0, 0.2e-9),
                    k_esr=rng.uniform(0.7, 1.5), k_q=rng.uniform(0.7, 1.2))
        b, _ = fit(**over)
        samples.append(np.r_[b.x, np.sqrt(np.mean(b.fun ** 2))])
    samples = np.array(samples)
    lo, hi = np.percentile(samples, [5, 95], axis=0)
    print("5-95 % over EVB geometry/parasitic assumptions:")
    for n, a, b_ in zip(["Pmax dBm", "Ropt ohm", "Ls nH", "DS offset dB", "rms dB"], lo, hi):
        print(f"   {n:13s} {a:6.2f} .. {b_:6.2f}")

    # ---- tables of presented impedances
    rows = []
    fl = np.array([420, 430, 435, 440, 450, 460, 470]) * 1e6
    print("\nLoad impedance presented at pins 9/10 (ohm), nominal EVB geometry")
    tunes = dict(rf.VENDOR_TUNES); tunes["existing LinHT"] = dict(net=rf.EXISTING)
    table = {}
    for name, t in tunes.items():
        z1, e1 = zl_of(t["net"], fl); z2, _ = zl_of(t["net"], 2 * fl); z3, _ = zl_of(t["net"], 3 * fl)
        table[name] = dict(f_MHz=fl / 1e6, z_f0=z1, z_2f0=z2, z_3f0=z3, eff=e1)
        print(f"--- {name}")
        for k, f in enumerate(fl):
            print(f"  {f/1e6:5.0f} MHz  ZL(f0)={z1[k].real:5.2f}{z1[k].imag:+6.2f}j  eta={e1[k]*100:4.1f}%"
                  f"  ZL(2f0)={z2[k].real:5.2f}{z2[k].imag:+6.2f}j  ZL(3f0)={z3[k].real:5.2f}{z3[k].imag:+6.2f}j")
    # inferred optimum trajectory at the pin plane: Zopt_pin = Ropt - j w Ls
    zopt = ropt - 1j * 2 * np.pi * fl * ls * 1e-9
    print("\nInferred optimum load at pin plane: " + ", ".join(f"{f/1e6:.0f}: {z.real:.2f}{z.imag:+.2f}j" for f, z in zip(fl, zopt)))

    # ---- measured vs model
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    ff = np.linspace(400e6, 530e6, 131)
    cols = {"450-470 (DS)": "C0", "420-470 nominal": "C1", "420-520 (EVB222)": "C2"}
    for name, f, p, zl, eta in data:
        zz, ee = zl_of(rf.VENDOR_TUNES[name]["net"], ff)
        o = off if name.startswith("450-470") else 0
        ax[0].plot(ff / 1e6, model_p(best.x, ff, zz, ee) + o, cols[name], label=f"{name} model")
        ax[0].plot(f / 1e6, p, cols[name] + "o", label=f"{name} vendor measured ({rf.VENDOR_TUNES[name]['kind']})")
    zz, ee = zl_of(rf.EXISTING, ff)
    ax[0].plot(ff / 1e6, model_p(best.x, ff, zz, ee), "k--", label="existing LinHT match (model, before LFCN-490)")
    ax[0].set_xlabel("MHz"); ax[0].set_ylabel("dBm at EVB connector"); ax[0].grid(alpha=.3)
    ax[0].set_title("Inferred load-line model vs vendor measured power"); ax[0].legend(fontsize=7); ax[0].set_ylim(33, 39)
    # impedance plane
    for name, t in tunes.items():
        fb = np.linspace(420e6, 470e6, 51)
        z, _ = zl_of(t["net"], fb)
        ax[1].plot(z.real, z.imag, label=name, lw=2 if "LinHT" in name else 1.2, ls="--" if "LinHT" in name else "-")
        ax[1].plot(z.real[0], z.imag[0], "k.", ms=4)
    fb = np.linspace(420e6, 470e6, 6)
    zo = ropt - 1j * 2 * np.pi * fb * ls * 1e-9
    ax[1].plot(zo.real, zo.imag, "r*", ms=11, label="inferred Zopt (pin plane) 420..470")
    # 0.5 dB and 1 dB contours at 435 MHz
    R, X = np.meshgrid(np.linspace(0.5, 4.5, 200), np.linspace(-6, -1, 200))
    pr = 10 * np.log10(rf.cripps_prel(R + 1j * X, 435e6, ropt, ls * 1e-9))
    cs = ax[1].contour(R, X, pr, levels=[-1.5, -1.0, -0.5, -0.2], colors="grey", linewidths=.7)
    ax[1].clabel(cs, fmt="%.1f dB", fontsize=7)
    ax[1].set_xlabel("Re ZL (ohm)"); ax[1].set_ylabel("Im ZL (ohm)"); ax[1].grid(alpha=.3)
    ax[1].set_title("Load presented at pins 9/10, 420-470 MHz (dot = 420)\ncontours: model power loss at 435 MHz"); ax[1].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(rf.OUT + "/01_vendor_load_fit.png", dpi=130)

    rf.save_json("device_fit.json", dict(pmax_dbm=pmax, ropt=ropt, ls_nh=ls, ds_offset_db=off, rms_db=rms,
                                         p05=lo, p95=hi, note="INFERRED from vendor tunes; see 01_vendor_backcalc.py"))
    rf.save_json("vendor_loads.json", {k: {kk: (np.c_[v.real, v.imag] if np.iscomplexobj(v) else v) for kk, v in t.items()} for k, t in table.items()})
