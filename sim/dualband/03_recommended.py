#!/usr/bin/env python3
"""Detail of the candidate arrangements: power across both bands, switch stress,
what the match lets through at the VHF harmonics, and the end-to-end budget with a
band-select switch and per-band harmonic filters.
usage: 03_recommended.py "<key>" ["<key>" ...]   (keys of out/architectures.json)"""
import importlib, json, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import model as M
from common import zin, efficiency, db
A = importlib.import_module("01_architectures")
res = json.load(open(M.OUT + "/architectures.json"))
SW_BAND, LPF_V, LPF_U = 0.30, 0.25, 0.20      # dB: SPDT band switch, VHF and UHF harmonic filters (single-band studies)

fv = np.linspace(130e6, 180e6, 51); fu = np.linspace(410e6, 460e6, 51)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.3)); summary = {}
for key in sys.argv[1:]:
    a = res[key]; p = A.unpack(a["x"], a["nL"], a["swpos"])
    print(f"\n=== {key}")
    for band, f, mode, dev, axx in (("v", fv, True, M.DEV_V, ax[0]), ("u", fu, False, M.DEV_U, ax[1])):
        m = M.network(f, p, mode); l, e = M.shortfall(f, m, band)
        axx.plot(f / 1e6, dev["pmax"] - l - e, label=a["name"].strip())
    # in-band table at the design points
    for band, f, mode, dev in (("VHF", M.FV, True, M.DEV_V), ("UHF", M.FU, False, M.DEV_U)):
        m = M.network(f, p, mode); l, e = M.shortfall(f, m, band[0].lower()); z = zin(m)
        pm = dev["pmax"] - l - e
        print(f"  {band}: " + "  ".join(f"{x/1e6:.0f}MHz {q:.2f}dBm Z={zz.real:.2f}{zz.imag:+.2f}j" for x, q, zz in zip(f, pm, z)))
    # switch stress at 6 W into 50 ohm
    vl = np.sqrt(6.0 * 50)                     # rms load voltage
    for i in a["swpos"]:
        for mode, f, name in ((True, np.array([136e6, 155e6, 174e6]), "VHF (on)"), (False, np.array([420e6, 435e6, 450e6]), "UHF (off)")):
            mt = M.network(f, p, mode); mu = M.network(f, p, mode, stop_after=i)
            rest = np.linalg.inv(mu) @ mt
            vn = np.abs(rest[:, 0, 0] * vl + rest[:, 0, 1] * vl / 50)          # rms node voltage
            zb = (M.Ser(M.cap(p["Cs"][i]), M.sw(mode))).z(f)
            ib = vn / np.abs(zb)
            if mode:
                print(f"  switch at C{i+1} ({p['Cs'][i]*1e12:.0f} pF) {name}: node {vn.max():.1f} V rms, branch current {ib.max():.2f} A rms, "
                      f"dissipation in {M.RON} ohm {1e3*(ib.max()**2*M.RON):.0f} mW")
            else:
                vsw = ib / (2 * np.pi * f * M.COFF)
                print(f"  switch at C{i+1} {name}: node {vn.max():.1f} V rms -> {np.sqrt(2)*vsw.max():.1f} V peak across the open switch")
    # what the match alone passes at VHF harmonics (current source at the pads -> load), relative to the fundamental
    f0 = np.array([140e6, 150e6, 160e6])
    tz = lambda f, mode: np.abs(50 / (M.network(f, p, mode)[:, 1, 0] * 50 + M.network(f, p, mode)[:, 1, 1]))
    print("  VHF mode, harmonic transfer of the match alone relative to f0: " +
          ", ".join(f"{h}f0 {np.max(db(tz(h*f0, True)/tz(f0, True))):+.0f} dB" for h in (2, 3)))
    pv = M.DEV_V["pmax"] - sum(M.shortfall(M.FV, M.network(M.FV, p, True), "v"))
    pu = M.DEV_U["pmax"] - sum(M.shortfall(M.FU, M.network(M.FU, p, False), "u"))
    summary[key] = dict(vhf_at_antenna=[float(pv.min() - SW_BAND - LPF_V), float(pv.max() - SW_BAND - LPF_V)],
                        uhf_at_antenna=[float(pu.min() - SW_BAND - LPF_U), float(pu.max() - SW_BAND - LPF_U)])
    w = lambda d: 10 ** (d / 10) / 1e3
    print(f"  at the antenna port (band switch {SW_BAND} dB + harmonic filter): VHF {pv.min()-SW_BAND-LPF_V:.2f}..{pv.max()-SW_BAND-LPF_V:.2f} dBm "
          f"({w(pv.min()-SW_BAND-LPF_V):.1f}-{w(pv.max()-SW_BAND-LPF_V):.1f} W), UHF {pu.min()-SW_BAND-LPF_U:.2f}..{pu.max()-SW_BAND-LPF_U:.2f} dBm "
          f"({w(pu.min()-SW_BAND-LPF_U):.1f}-{w(pu.max()-SW_BAND-LPF_U):.1f} W)")
for axx, t, lo, hi in ((ax[0], "VHF mode", 136, 174), (ax[1], "UHF mode", 420, 450)):
    axx.axvspan(lo, hi, color="g", alpha=.08); axx.set_xlabel("MHz"); axx.set_ylabel("predicted saturated power at match output [dBm]")
    axx.grid(alpha=.3); axx.set_title(t); axx.set_ylim(33, 39)
ax[0].axhline(res["reference v"]["p_min"], color="k", ls=":", lw=1); ax[1].axhline(res["reference u"]["p_min"], color="k", ls=":", lw=1)
ax[0].legend(fontsize=7); fig.tight_layout(); fig.savefig(M.OUT + "/dualband_power.png", dpi=120)
json.dump(summary, open(M.OUT + "/recommended.json", "w"), indent=1)
