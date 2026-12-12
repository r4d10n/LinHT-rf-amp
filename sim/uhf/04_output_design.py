#!/usr/bin/env python3
"""Output side: critique of the existing board, the new output match + discrete
low-pass, loss budget, harmonic rejection, part stress and the anchored
(vendor-measured) output-power prediction."""
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf, design as D

fit = rf.load_fit(); ROPT, LS = fit["ropt"], fit["ls_nh"] * 1e-9
lp = D.load_lpf()
out = {}
F0 = np.array([420, 430, 435, 440, 450]) * 1e6


def M(m, f):
    """model figure of merit: 10log(load-line power factor x network efficiency)"""
    z = rf.zin(m)
    return 10 * np.log10(rf.cripps_prel(z, f, ROPT, LS)), 10 * np.log10(rf.eff(m)), z


def zt(m):
    """transimpedance V_load / I_pin (harmonic current source at the pin)"""
    return 1 / (m[:, 1, 0] + m[:, 1, 1] / 50)


nets = {
    "vendor 420-470 nominal (EVB)": lambda f: rf.out_net_vendor(f, **rf.VENDOR_TUNES["420-470 nominal"]["net"]),
    "vendor 450-470 DS (EVB)": lambda f: rf.out_net_vendor(f, **rf.VENDOR_TUNES["450-470 (DS)"]["net"]),
    "existing LinHT match": lambda f: rf.out_net_vendor(f, **rf.EXISTING),
    "NEW match only": lambda f: D.out_match(f),
    "NEW match + LPF": lambda f: D.full_out(f),
}
print("Load at pins 9/10 and model figure of merit (load-line factor + dissipative loss), dB")
for n, fn in nets.items():
    pl, pe, z = M(fn(F0), F0)
    z2 = rf.zin(fn(2 * F0)); z3 = rf.zin(fn(3 * F0))
    out[n] = dict(f=F0 / 1e6, z=z, prel_db=pl, eff_db=pe, z2=z2, z3=z3)
    print(f"--- {n}")
    for k, f in enumerate(F0):
        print(f"   {f/1e6:.0f} MHz: ZL={z[k]:.2f}  load-line {pl[k]:+.2f} dB, network loss {pe[k]:+.2f} dB | ZL(2f0)={z2[k]:.2f} ZL(3f0)={z3[k]:.2f}")

# ---- loss breakdown at 435 MHz
f1 = np.array([435e6])
print("\nDissipation breakdown at 435 MHz (% of power entering the network)")
for label, (names, blocks) in {
        "existing LinHT match (then LFCN-490+)": rf.out_net_vendor(f1, names=True, **rf.EXISTING),
        "NEW match": D.out_match(f1, names=True),
        "NEW LPF": D.lpf(f1, lp, names=True)}.items():
    br, e = rf.loss_breakdown(names, blocks)
    txt = ", ".join(f"{b[0]} {100*float(b[1][0]):.2f}" for b in br if float(b[1][0]) > 0.0005)
    print(f"   {label}: total {-10*np.log10(e[0]):.3f} dB ({100*(1-e[0]):.1f} %) :: {txt}")
    out["loss " + label] = dict(total_db=float(-10 * np.log10(e[0])), parts={f"{i}:{b[0]}": float(b[1][0]) for i, b in enumerate(br)})
il_lfcn = float(rf.lfcn_il(435e6)); il_lfcn_hot = float(rf.lfcn_il(435e6, True))
print(f"   LFCN-490+ typical insertion loss at 435 MHz (datasheet interpolation): {il_lfcn:.2f} dB at 25 C, {il_lfcn_hot:.2f} dB at 100 C;"
      f" power rating 8.5 W @25 C derating to 3.5 W @100 C -> {8.5-(8.5-3.5)*(60-25)/75:.1f} W at 60 C")
out["lfcn"] = dict(il_435=il_lfcn, il_435_hot=il_lfcn_hot, rating_60c=8.5 - (8.5 - 3.5) * (60 - 25) / 75)

# ---- LPF alone
fw = np.linspace(100e6, 3000e6, 2901)
ml = D.lpf(fw, lp)
il = -20 * np.log10(abs(rf.s21(ml))); rl = -20 * np.log10(abs(rf.s11(ml)))
def rng(a, lo, hi, fn): return float(fn(a[(fw >= lo) & (fw <= hi)]))
out["lpf"] = dict(values=lp, il_max_420_450=rng(il, 420e6, 450e6, max), il_435=float(np.interp(435e6, fw, il)), rl_min_420_450=rng(rl, 420e6, 450e6, min),
                  rej_2f0=rng(il, 840e6, 900e6, min), rej_3f0=rng(il, 1260e6, 1350e6, min), rej_4f0=rng(il, 1680e6, 1800e6, min),
                  rej_5f0=rng(il, 2100e6, 2250e6, min), rej_min_840_3000=rng(il, 840e6, 3000e6, min))
print("\nDiscrete LPF:", {k: (round(v, 2) if isinstance(v, float) else v) for k, v in out["lpf"].items() if k != "values"})
print("   LFCN-490+ datasheet: IL %.2f dB @435, rejection 48 dB @880, 39 dB @1050, 52 dB @1345" % il_lfcn)

# ---- harmonic transfer relative to the vendor EVB network
print("\nHarmonic transfer pin->load (transimpedance), dB relative to the vendor nominal EVB network at the same harmonic")
zt_ref = {h: 20 * np.log10(abs(zt(nets["vendor 420-470 nominal (EVB)"](h * F0)))) for h in (2, 3, 4, 5)}
zt_fund = lambda fn: 20 * np.log10(abs(zt(fn(F0))))
out["harm"] = {}
for n in ("existing LinHT match", "NEW match only", "NEW match + LPF"):
    row = {}
    for h in (2, 3, 4, 5):
        d = 20 * np.log10(abs(zt(nets[n](h * F0)))) - zt_ref[h] - (zt_fund(nets[n]) - zt_fund(nets["vendor 420-470 nominal (EVB)"]))
        if n == "existing LinHT match":
            d = d - rf.lfcn_il(h * F0) + rf.lfcn_il(F0)
        row[h] = d
    out["harm"][n] = row
    lab = n + (" + LFCN-490+" if n.startswith("existing") else "")
    print(f"   {lab:36s} " + "  ".join(f"H{h}: {row[h].max():+.1f} dB (worst over band)" for h in row))

# ---- part stress at 6.0 W at the connector, 435 MHz (rms), new design
names, blocks = D.out_match(f1, names=True); n2, b2 = D.lpf(f1, lp, names=True)
names += n2; blocks += b2
br, e = rf.loss_breakdown(names, blocks, p_in=6.0 / 1.0)
pin = 6.0 / e[0]
br, e = rf.loss_breakdown(names, blocks, p_in=pin)
print(f"\nPart stress at 6.0 W (37.8 dBm) at the connector, 435 MHz: network input power {pin:.2f} W, total loss {-10*np.log10(e[0]):.2f} dB")
print("   block                 P_diss(mW)  V_node(rms)  I_through/branch(rms)")
st = {}
for (n, frac, vi, ii, vo, io) in br:
    p = frac[0] * pin * 1e3
    st[n] = dict(p_mw=float(p), v_in=float(vi[0]), i_in=float(ii[0]), v_out=float(vo[0]), i_out=float(io[0]))
    print(f"   {n:20s} {p:8.1f}    {vi[0]:6.2f} V     in {ii[0]:.2f} A / out {io[0]:.2f} A")
out["stress"] = st
# explicit branch currents
w = 2 * np.pi * 435e6
vpin = st["C1 (C10)"]["v_in"]; v50 = np.sqrt(pin * e[0] * 50)
ic1 = vpin * w * sum(D.OUT["c1"]); ic2 = st["C2 (C12||C13)"]["v_in"] * w * sum(D.OUT["c2"])
il = st["Lser (L3||L4)"]["i_in"]
print(f"   V(pin) = {vpin:.2f} Vrms; C1 total {ic1:.2f} A (C10 39 pF); Lser total {il:.2f} A -> {il/2:.2f} A per 5.6 nH inductor;"
      f" C2 node {st['C2 (C12||C13)']['v_in']:.1f} Vrms, C2 total {ic2:.2f} A (18p: {ic2*18/26.2:.2f} A, 8.2p: {ic2*8.2/26.2:.2f} A)")
print(f"   V at 50-ohm plane {v50:.1f} Vrms ({v50*1.414:.1f} Vpk); with 3.5:1 load VSWR worst phase up to x1.56 -> {v50*1.414*1.556:.0f} Vpk")
out["stress_summary"] = dict(vpin=float(vpin), ic1=float(ic1), il=float(il), ic2=float(ic2), v50=float(v50), pin=float(pin))

# ---- anchored output power prediction
print("\nPredicted saturated output power at the connector (anchored to vendor MEASURED Psat of the 420-470 nominal tune)")
vm = dict(zip([420, 430, 440, 450], rf.VENDOR_TUNES["420-470 nominal"]["p"][:4]))
fa = np.array(list(vm)) * 1e6
ref = M(nets["vendor 420-470 nominal (EVB)"](fa), fa)
pred = {}
for n, extra in (("existing LinHT match", -rf.lfcn_il(fa)), ("NEW match + LPF", 0 * fa)):
    pl, pe, z = M(nets[n](fa), fa)
    full = np.array(list(vm.values())) + (pl - ref[0]) + (pe - ref[1]) + extra
    cons = np.array(list(vm.values())) + np.minimum(pl - ref[0], 0) + (pe - ref[1]) + extra
    pred[n] = dict(f=fa / 1e6, model=full, conservative=cons, dload=pl - ref[0], dloss=pe - ref[1] + extra)
    print(f"--- {n}{' + LFCN-490+' if n.startswith('existing') else ''}")
    for k, f in enumerate(fa):
        print(f"   {f/1e6:.0f} MHz: vendor EVB {vm[int(f/1e6)]:.2f} dBm, load-line delta {pl[k]-ref[0][k]:+.2f}, loss delta {pe[k]-ref[1][k]+extra[k]:+.2f}"
              f" -> {full[k]:.2f} dBm ({10**(full[k]/10)/1e3:.2f} W) [no credit for better load: {cons[k]:.2f} dBm = {10**(cons[k]/10)/1e3:.2f} W]")
out["prediction"] = pred

# ---- plots
ff = np.linspace(380e6, 500e6, 241)
fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
for n, fn in nets.items():
    pl, pe, z = M(fn(ff), ff)
    ex = -rf.lfcn_il(ff) if n.startswith("existing") else 0
    ax[0].plot(ff / 1e6, pl + pe + ex, label=n + (" + LFCN-490+" if n.startswith("existing") else ""), ls="--" if "vendor" in n else "-")
    ax[1].plot(z.real, z.imag, label=n, ls="--" if "vendor" in n else "-")
    k = np.argmin(abs(ff - 435e6)); ax[1].plot(z.real[k], z.imag[k], "k.")
ax[0].axvspan(430, 440, color="g", alpha=.1); ax[0].set_xlabel("MHz"); ax[0].set_ylabel("dB rel. inferred device Pmax"); ax[0].grid(alpha=.3)
ax[0].set_title("Model: load-line factor + passive loss (pin -> connector)"); ax[0].legend(fontsize=7); ax[0].set_ylim(-7, 0)
zs = np.conj(out_z := None) if False else None
ax[1].plot(2.72, 1.67, "m^", label="small-signal conj. match (S3P) @435"); ax[1].plot(ROPT, -2 * np.pi * 435e6 * LS, "r*", ms=12, label="inferred load-line optimum @435")
ax[1].set_xlabel("Re ZL"); ax[1].set_ylabel("Im ZL"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=7); ax[1].set_title("Load at pins 9/10, 380-500 MHz (dot = 435)")
ax[1].set_xlim(1, 6); ax[1].set_ylim(-4, 6)
ax[2].plot(fw / 1e6, -20 * np.log10(abs(rf.s21(ml))), label="NEW discrete LPF (lossy model)")
ax[2].plot(rf.LFCN490["f"], rf.LFCN490["il"], "o--", ms=3, label="LFCN-490+ datasheet typ.")
for h in (2, 3, 4, 5):
    ax[2].axvspan(420 * h, 450 * h, color="r", alpha=.08)
ax[2].set_xlim(100, 3000); ax[2].set_ylim(0, 80); ax[2].grid(alpha=.3); ax[2].set_xlabel("MHz"); ax[2].set_ylabel("insertion loss dB"); ax[2].legend(fontsize=8)
ax[2].set_title("Harmonic filter: discrete vs LFCN-490+ (red = harmonic bands)")
fig.tight_layout(); fig.savefig(rf.OUT + "/04_output_design.png", dpi=110)
fz = np.linspace(400e6, 470e6, 141); mlz = D.lpf(fz, lp)
fig, ax = plt.subplots(figsize=(6, 4))
ax.plot(fz / 1e6, -20 * np.log10(abs(rf.s21(mlz))), label="discrete LPF IL"); ax.plot(fz / 1e6, rf.lfcn_il(fz), label="LFCN-490+ (25 C typ)")
ax.plot(fz / 1e6, -10 * np.log10(rf.eff(D.out_match(fz))), label="new output match dissipation")
ax.plot(fz / 1e6, -10 * np.log10(rf.eff(rf.out_net_vendor(fz, **rf.EXISTING))), label="existing match dissipation")
ax.grid(alpha=.3); ax.set_xlabel("MHz"); ax.set_ylabel("dB"); ax.legend(fontsize=8); ax.set_title("Pass-band losses")
fig.tight_layout(); fig.savefig(rf.OUT + "/04_passband_loss.png", dpi=110)
rf.save_json("output_design.json", out)
