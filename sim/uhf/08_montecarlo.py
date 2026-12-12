#!/usr/bin/env python3
"""Monte-Carlo of the output (match + LPF) and input networks: component
tolerance + PCB parasitic spread.  Also the tuning sensitivities that define
the bench-tuning procedure."""
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf, design as D, sdev

rng = np.random.default_rng(7)
fit = rf.load_fit(); ROPT, LS = fit["ropt"], fit["ls_nh"] * 1e-9
lp = D.load_lpf()
F = np.array([420, 430, 435, 440, 450]) * 1e6
F2 = np.linspace(840e6, 900e6, 7); F3 = np.linspace(1260e6, 1350e6, 7)
N = 2000
u = lambda a: rng.uniform(1 - a, 1 + a)
nrm = lambda s: float(np.clip(rng.normal(1, s / 2.5), 1 - 1.2 * s, 1 + 1.2 * s))   # tolerance ~ 2.5 sigma


def sample():
    t = dict(c1_0=nrm(0.01), lser_0=nrm(0.02), lser_1=nrm(0.02), lser_k=rng.uniform(0.88 / 0.95, 1.02 / 0.95), c2_0=nrm(0.05), c2_1=nrm(0.03),
             lfeed=nrm(0.05), d=rng.uniform(0.75, 1.25), stray=rng.uniform(0.4, 1.8),
             ca=nrm(0.035), cb=nrm(0.03), cc=nrm(0.02), cp1=nrm(0.09), cp2=nrm(0.05), l1=nrm(0.02), l2=nrm(0.02))
    kw = dict(k_esr=rng.uniform(0.7, 1.4), k_q=rng.uniform(0.75, 1.2), mount=rng.uniform(0.0, 0.2e-9))
    return t, kw


def fom(m, f):
    z = rf.zin(m)
    return 10 * np.log10(rf.cripps_prel(z, f, ROPT, LS)) + 10 * np.log10(rf.eff(m)), z


nom, znom = fom(D.full_out(F), F)
rows = []; zs = []
for _ in range(N):
    t, kw = sample()
    m = D.out_match(F, tol=t, **kw) @ D.lpf(F, lp, tol=t, **kw)
    fm, z = fom(m, F)
    il = -20 * np.log10(abs(rf.s21(D.lpf(F, lp, tol=t, **kw))))
    r2 = -20 * np.log10(abs(rf.s21(D.lpf(F2, lp, tol=t, **kw)))).max() * -1
    r3 = -20 * np.log10(abs(rf.s21(D.lpf(F3, lp, tol=t, **kw)))).max() * -1
    r2 = (-20 * np.log10(abs(rf.s21(D.lpf(F2, lp, tol=t, **kw))))).min(); r3 = (-20 * np.log10(abs(rf.s21(D.lpf(F3, lp, tol=t, **kw))))).min()
    rows.append(np.r_[fm - nom, il.max(), r2, r3, -10 * np.log10(rf.eff(m))[2]]); zs.append(z[2])
rows = np.array(rows); zs = np.array(zs)
pc = lambda a, q: float(np.percentile(a, q))
out = dict(n=N, nominal_fom=nom, z435_nom=znom[2])
print(f"Output network Monte-Carlo, N={N} (tolerances: C10 1 %, C12 5 %, C13 +-0.25 pF, L 2 %, effective-L factor 0.88-1.02, trace +-25 %, stray, ESR, Q)")
print(f"  nominal ZL(435) = {znom[2]:.2f};  spread Re {pc(zs.real,5):.2f}..{pc(zs.real,95):.2f}, Im {pc(zs.imag,5):+.2f}..{pc(zs.imag,95):+.2f} (5-95 %)")
out["z435"] = dict(re=[pc(zs.real, 5), pc(zs.real, 95)], im=[pc(zs.imag, 5), pc(zs.imag, 95)])
out["dp"] = {}
for k, f in enumerate(F):
    d = rows[:, k]
    out["dp"][int(f / 1e6)] = [pc(d, 5), pc(d, 50), pc(d, 95), float(d.min())]
    print(f"  delta Pout (model, load factor + loss) vs nominal at {f/1e6:.0f} MHz: median {pc(d,50):+.2f} dB, 5 % {pc(d,5):+.2f} dB, 95 % {pc(d,95):+.2f} dB, worst {d.min():+.2f} dB")
worst430_440 = rows[:, 1:4].min(axis=1)
print(f"  UNTUNED yield: delta >= -0.3 dB over 430-440 in {100*np.mean(worst430_440>-0.3):.0f} % of boards, >= -0.5 dB in {100*np.mean(worst430_440>-0.5):.0f} %")
out["yield_03"] = float(np.mean(worst430_440 > -0.3)); out["yield_05"] = float(np.mean(worst430_440 > -0.5))
print(f"  LPF max IL 420-450: median {pc(rows[:,5],50):.2f}, 95 % {pc(rows[:,5],95):.2f} dB;  min rejection 2f0: 5 % {pc(rows[:,6],5):.1f} dB (median {pc(rows[:,6],50):.1f});"
      f" 3f0: 5 % {pc(rows[:,7],5):.1f} dB (median {pc(rows[:,7],50):.1f})")
out["lpf"] = dict(il95=pc(rows[:, 5], 95), rej2_p5=pc(rows[:, 6], 5), rej3_p5=pc(rows[:, 7], 5), rej2_min=float(rows[:, 6].min()), rej3_min=float(rows[:, 7].min()))
print(f"  total passive loss pin->connector at 435: median {pc(rows[:,8],50):.2f} dB, 95 % {pc(rows[:,8],95):.2f} dB")
out["loss435"] = [pc(rows[:, 8], 50), pc(rows[:, 8], 95)]

# ---- tuning sensitivities
print("\nTuning sensitivities at 435 MHz (ZL at pins and model delta-P):")
sens = {}
for name, d in {"nominal": {}, "C13 8.2p -> 6.8p": dict(c2=[18e-12, 6.8e-12]), "C13 8.2p -> 10p": dict(c2=[18e-12, 10e-12]),
                "add C14 = 1.5p": dict(c2=[18e-12, 8.2e-12, 1.5e-12]), "L4 5.6n -> 4.7n": dict(lser=[5.6e-9, 4.7e-9]), "L4 5.6n -> 6.8n": dict(lser=[5.6e-9, 6.8e-9]),
                "add C11 = 3p": dict(c1=[39e-12, 3e-12]), "C10 39p -> 33p": dict(c1=[33e-12]), "C10 39p -> 47p": dict(c1=[47e-12])}.items():
    dd = dict(D.OUT); dd.update(d)
    m = D.out_match(F, dd) @ D.lpf(F, lp)
    fm, z = fom(m, F)
    sens[name] = dict(z435=z[2], dp=fm - nom)
    print(f"  {name:20s} ZL(435)={z[2]:.2f}  dP @420/430/435/440/450 = {np.round(fm-nom,2)}")
out["sens"] = sens

# ---- can tuning recover the tails?  For the worst 5 % boards pick the best of the 3x3 (C13, L4) options
opts = [dict(c2=[18e-12, c], lser=[5.6e-9, l]) for c in (6.8e-12, 8.2e-12, 10e-12) for l in (4.7e-9, 5.6e-9, 6.8e-9)]
rec = []
for _ in range(400):
    t, kw = sample()
    best = -9
    base = None
    for o in opts:
        dd = dict(D.OUT); dd.update(o)
        fm, _ = fom(D.out_match(F, dd, tol=t, **kw) @ D.lpf(F, lp, tol=t, **kw), F)
        v = (fm - nom)[1:4].min()
        if o["c2"][1] == 8.2e-12 and o["lser"][1] == 5.6e-9: base = v
        best = max(best, v)
    rec.append((base, best))
rec = np.array(rec)
print(f"\nWith a 2-part bench tune (C13 in {{6.8, 8.2, 10}} pF, L4 in {{4.7, 5.6, 6.8}} nH): worst-in-430-440 delta improves from 5th-percentile "
      f"{pc(rec[:,0],5):+.2f} dB to {pc(rec[:,1],5):+.2f} dB (min {rec[:,1].min():+.2f} dB)")
out["tuned"] = dict(p5_untuned=pc(rec[:, 0], 5), p5_tuned=pc(rec[:, 1], 5), min_tuned=float(rec[:, 1].min()))

# ---- input network Monte-Carlo with the measured device
f = sdev.freqs(); sel = (f >= 400e6) & (f <= 470e6); fs = f[sel]
zv = D.z_vcc1(f)[sel]
s2 = sdev.reduce2(sdev.device().s[sel], (zv - 50) / (zv + 50)); adev = sdev.s2a(s2); aout = D.full_out(fs)
band = (fs >= 430e6) & (fs <= 440e6); wide = (fs >= 420e6) & (fs <= 450e6)
r11 = []; g = []
for _ in range(1000):
    t = dict(lsh=nrm(0.02), cin1=nrm(0.01), cin2=nrm(0.05), din=rng.uniform(0.7, 1.3))
    s = sdev.a2s(D.in_net(fs, tol=t) @ adev @ aout)
    r11.append([20 * np.log10(abs(s[band, 0, 0])).max(), 20 * np.log10(abs(s[wide, 0, 0])).max()]); g.append(20 * np.log10(abs(s[band, 1, 0])).mean())
r11 = np.array(r11); g = np.array(g)
print(f"\nInput network Monte-Carlo (with 2 dB pad): worst S11 over 430-440: median {pc(r11[:,0],50):.1f} dB, 95 % {pc(r11[:,0],95):.1f} dB; over 420-450: 95 % {pc(r11[:,1],95):.1f} dB;"
      f" small-signal gain 430-440: {pc(g,5):.1f}..{pc(g,95):.1f} dB (passives only; device spread not included)")
out["input"] = dict(s11_core_p95=pc(r11[:, 0], 95), s11_wide_p95=pc(r11[:, 1], 95), gain=[pc(g, 5), pc(g, 95)])

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
ax[0].plot(zs.real, zs.imag, ".", ms=2, alpha=.4, label="MC samples ZL(435 MHz)")
R, X = np.meshgrid(np.linspace(1.2, 4, 150), np.linspace(-2.5, 1.5, 150))
cs = ax[0].contour(R, X, 10 * np.log10(rf.cripps_prel(R + 1j * X, 435e6, ROPT, LS)), levels=[-1, -0.5, -0.25, -0.1], colors="grey", linewidths=.7)
ax[0].clabel(cs, fmt="%.2f dB", fontsize=7); ax[0].plot(znom[2].real, znom[2].imag, "r*", ms=12, label="nominal")
ax[0].set_xlabel("Re ZL"); ax[0].set_ylabel("Im ZL"); ax[0].grid(alpha=.3); ax[0].legend(fontsize=8); ax[0].set_title("Load at pins 9/10, 435 MHz (contours: inferred load-line loss)")
ax[1].hist(rows[:, 1], 50, alpha=.6, label="430"); ax[1].hist(rows[:, 2], 50, alpha=.6, label="435"); ax[1].hist(rows[:, 3], 50, alpha=.6, label="440")
ax[1].set_xlabel("delta Pout vs nominal (dB, model)"); ax[1].legend(); ax[1].grid(alpha=.3); ax[1].set_title("Untuned output-power spread")
ax[2].hist(rows[:, 6], 50, alpha=.6, label="min rejection 2f0"); ax[2].hist(rows[:, 7], 50, alpha=.6, label="min rejection 3f0")
ax[2].set_xlabel("dB"); ax[2].legend(); ax[2].grid(alpha=.3); ax[2].set_title("LPF harmonic rejection spread")
fig.tight_layout(); fig.savefig(rf.OUT + "/08_montecarlo.png", dpi=110)
rf.save_json("montecarlo.json", out)
