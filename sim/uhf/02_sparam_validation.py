#!/usr/bin/env python3
"""Validate the embedded 3-port model against the vendor's MEASURED EVB
S-parameters for three published tunes (markers read from the vendor PDFs)."""
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf, sdev

f = sdev.freqs()
MEAS = {   # tune: (input kwargs, marker freqs MHz, S11, S21, S12, S22) measured, dB
    "450-470 (DS, ADS guide DC2422)": (dict(c1=10e-12, lsh=10e-9, c2=33e-12), [450, 460, 470],
                                      [-12.6, -10.9, -9.6], [37.55, 37.45, 37.23], [-51.9, -52.6, -53.3], [-11.2, -14.2, -16.7]),
    "420-470 nominal": (dict(c1=10e-12, lsh=10e-9, c2=33e-12), [420, 445, 470],
                        [-16.8, -14.4, -10.3], [37.09, 37.35, 36.77], [-54.5, -55.6, -52.8], [-7.66, -15.05, -19.77]),
    "420-520 (EVB222)": (dict(c1=10e-12, lsh=8.2e-9, c2=39e-12), [420, 470, 520],
                         [-9.04, -25.0, -10.17], [35.82, 37.06, 35.76], [-56.4, -54.0, -51.9], [-4.24, -10.97, -12.16]),
}
KEY = {"450-470 (DS, ADS guide DC2422)": "450-470 (DS)", "420-470 nominal": "420-470 nominal", "420-520 (EVB222)": "420-520 (EVB222)"}
fig, axs = plt.subplots(3, 3, figsize=(15, 11))
summary = {}
zv1 = sdev.z_vcc1(f)
for r, (name, (inkw, fm, s11m, s21m, s12m, s22m)) in enumerate(MEAS.items()):
    a_in = sdev.in_net_vendor(f, **inkw)
    a_out = rf.out_net_vendor(f, **rf.VENDOR_TUNES[KEY[name]]["net"])
    # EVB output: add the 200 mil of 50-ohm line after the DC block
    a_out = a_out @ rf.tl(f, 5.08, 50, sdev.EVB_EEFF)
    s, _ = sdev.embed(f, a_in, a_out, zv1)
    db = lambda x: 20 * np.log10(np.abs(x))
    idx = [np.argmin(abs(f - x * 1e6)) for x in fm]
    sim = dict(s11=db(s[idx, 0, 0]), s21=db(s[idx, 1, 0]), s12=db(s[idx, 0, 1]), s22=db(s[idx, 1, 1]))
    print(f"--- {name}")
    print("   f MHz   S11 sim/meas     S21 sim/meas     S12 sim/meas     S22 sim/meas")
    for k, x in enumerate(fm):
        print(f"   {x:4d}   {sim['s11'][k]:6.1f}/{s11m[k]:6.1f}   {sim['s21'][k]:6.2f}/{s21m[k]:6.2f}   "
              f"{sim['s12'][k]:6.1f}/{s12m[k]:6.1f}   {sim['s22'][k]:6.1f}/{s22m[k]:6.1f}")
    summary[name] = dict(f=fm, sim=sim, meas=dict(s11=s11m, s21=s21m, s12=s12m, s22=s22m),
                         s21_err_rms=float(np.sqrt(np.mean((sim["s21"] - np.array(s21m)) ** 2))))
    for c, (key, ij, meas, lim) in enumerate([("S11", (0, 0), s11m, (-35, 2)), ("S21", (1, 0), s21m, (0, 42)), ("S22", (1, 1), s22m, (-35, 2))]):
        ax = axs[r, c]
        ax.plot(f / 1e6, db(s[:, ij[0], ij[1]]), label="model (vendor S3P + passive models)")
        ax.plot(fm, meas, "ro", label="vendor measured markers")
        ax.set_xlim(10, 1000); ax.set_ylim(*lim); ax.grid(alpha=.3); ax.set_title(f"{name}: {key} (dB)", fontsize=9)
        if r == 0 and c == 0: ax.legend(fontsize=7)
        if r == 2: ax.set_xlabel("MHz")
fig.tight_layout(); fig.savefig(rf.OUT + "/02_sparam_validation.png", dpi=110)
rf.save_json("sparam_validation.json", summary)
