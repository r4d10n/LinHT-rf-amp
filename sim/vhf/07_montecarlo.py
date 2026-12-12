#!/usr/bin/env python3
"""Step 7 - tolerance / Monte-Carlo analysis of the output match + harmonic filter
and a demonstration of the bench-tuning procedure (C12 at the pads, C14 at the
intermediate node, C17 trap).

Varied: every capacitor and inductor within its purchase tolerance (uniform),
inductor Q +-20 %, mounting/via inductance of every shunt capacitor +-0.15 nH,
trace lengths +-0.3 mm, ESR +-30 %.
"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *
import parts as _p

ENS = load_fit()["ensemble"]
F = np.linspace(136e6, 174e6, 13)
rng = np.random.default_rng(7)

def sample(v_over=None, nominal=False):
    u = (lambda a: 0.0) if nominal else (lambda a: rng.uniform(-a, a))
    v = dict(OUT_VALUES); v.update(v_over or {})
    P = {}
    for k in ("C10", "C11", "C12", "C13", "C14", "C16", "C18"):
        cv = v[k] if (k == "C12" and v[k] < 0.3e-12) else v[k] * (1 + u(CAP_TOL[k]))
        P[k] = Ser(Cap(cv, 0.08 * (1 + u(.3)), esl=0.45e-9), Lpar(0.2e-9 + u(0.15e-9)))
    for k in ("C15", "C17"):
        P[k] = Cap(v[k] * (1 + u(CAP_TOL[k])), 0.12 * (1 + u(.3)), esl=0.6e-9 + u(0.15e-9))
    P["C19"] = Cap(v["C19"] * (1 + u(.1)), 0.10, esl=0.6e-9)
    for k in ("L4", "L5", "L6", "L7"):
        P[k] = mkind(v[k]).scaled(1 + u(IND_TOL[k]), 1 + u(.2))
    P["C4"] = Ser(c0g(1e-9), Lpar(0.2e-9))
    geo = {k: GEO[k] + (u(0.3) if k != "z_pad" else u(4.0)) for k in GEO}
    return P, geo

def evaluate(P, geo):
    m = out_abcd(F, parts=P, geo=geo)
    p = np.min([p_pred(m, F, d) for d in ENS.values()], axis=0)
    h = harmonics(F, parts=P, geo=geo)
    return p.min(), max(h[2].max(), h[3].max(), h[4].max(), h[5].max()), h[2].max(), zin(m)

p0, h0, h20, z0 = evaluate(*sample(nominal=True))
print(f"nominal: worst-case Psat over band and load models {p0:.2f} dBm, worst harmonic {h0:.1f} dBc")

N = 1500
res = np.array([evaluate(*sample())[:3] for _ in range(N)])
q = lambda a, pct: np.percentile(a, pct)
print(f"\n=== Monte Carlo, {N} units, no tuning ===")
print(f"  min-over-band predicted Psat [dBm]: median {q(res[:,0],50):.2f}, 10 % {q(res[:,0],10):.2f}, 1 % {q(res[:,0],1):.2f}, worst {res[:,0].min():.2f}")
print(f"  units with predicted Psat >= 37.0 dBm over the whole band: {100*np.mean(res[:,0]>=37.0):.0f} % ; >= 36.8: {100*np.mean(res[:,0]>=36.8):.0f} % ; >= 36.5: {100*np.mean(res[:,0]>=36.5):.0f} %")
print(f"  worst harmonic [dBc]: median {q(res[:,1],50):.1f}, 90 % {q(res[:,1],90):.1f}, 99 % {q(res[:,1],99):.1f}, worst {res[:,1].max():.1f} ; units worse than -60 dBc: {100*np.mean(res[:,1]>-60):.1f} %")

print("\n=== one-at-a-time sensitivities (part at +tolerance): change of min Psat [dB], worst H2 [dB], pad-plane Z at 155 MHz ===")
for k in ("C10", "C11", "C13", "C14", "C15", "C16", "C17", "C18", "L4", "L5", "L6", "L7"):
    tol = CAP_TOL.get(k, IND_TOL.get(k))
    P, geo = sample(nominal=True)
    if k.startswith("L"):
        P[k] = P[k].scaled(1 + tol)
    else:
        P, geo = sample({k: OUT_VALUES[k] * (1 + tol)}, nominal=True)
    p, h, h2, z = evaluate(P, geo)
    print(f"  {k:4s} +{tol*100:3.1f}%: dPsat {p-p0:+.3f}  dH2 {h2-h20:+5.1f}  dZ(155) {z[6]-z0[6]:+.2f}")
P, geo = sample({"C12": 10e-12}, nominal=True); p, h, h2, z = evaluate(P, geo)
print(f"  C12 = 10 pF fitted    : dPsat {p-p0:+.3f}  dH2 {h2-h20:+5.1f}  dZ(155) {z[6]-z0[6]:+.2f}")
for nm, key in (("pad-C1 trace +0.3 mm", "pad_c1"), ("C1-feed trace +0.3 mm", "c1_feed"), ("feed-L5 trace +0.3 mm", "feed_l5"), ("L5-C2 trace +0.3 mm", "l5_c2")):
    P, geo = sample(nominal=True); geo[key] += 0.3; p, h, h2, z = evaluate(P, geo)
    print(f"  {nm:22s}: dPsat {p-p0:+.3f}  dH2 {h2-h20:+5.1f}  dZ(155) {z[6]-z0[6]:+.2f}")

# ---- tuning demonstration: take the worst 5 % of units and re-tune C12, C14, C17 on E24 values
print("\n=== bench-tuning demonstration: worst units re-tuned with C12 (0..22 pF), C14 (68..100 pF), C17 (13..16 pF) ===")
rng = np.random.default_rng(11); units = []
for _ in range(400):
    st = rng.bit_generator.state; P, geo = sample(); p, h, h2, z = evaluate(P, geo); units.append((p, h, st))
units.sort(key=lambda t: t[0]); before = []; after = []
for p, h, st in units[:20]:
    best = (p - 0.3 * max(0, h + 62), p, h)
    for c12 in (1e-15, 4.7e-12, 10e-12, 15e-12, 22e-12):
        for c14 in (68e-12, 75e-12, 82e-12, 91e-12, 100e-12):
            for c17 in (13e-12, 15e-12, 16e-12):
                rng.bit_generator.state = st; P, geo = sample({"C12": c12, "C14": c14, "C17": c17}); pp, hh, _, _ = evaluate(P, geo)
                s = pp - 0.3 * max(0, hh + 62)
                if s > best[0]: best = (s, pp, hh)
    before.append((p, h)); after.append(best[1:])
before = np.array(before); after = np.array(after)
print(f"  worst 20 of 400 units: Psat before {before[:,0].min():.2f}..{before[:,0].max():.2f} dBm -> after tuning {after[:,0].min():.2f}..{after[:,0].max():.2f} dBm ; "
      f"worst harmonic before {before[:,1].max():.1f} -> after {after[:,1].max():.1f} dBc")

fig, ax = plt.subplots(1, 3, figsize=(15, 4.3))
ax[0].hist(res[:, 0], 40); ax[0].axvline(37, color="r"); ax[0].axvline(p0, color="k", ls=":"); ax[0].set_title("min-over-band predicted Psat [dBm] (worst load model)"); ax[0].grid(alpha=.3)
ax[1].hist(res[:, 1], 40); ax[1].axvline(-60, color="r"); ax[1].set_title("worst predicted harmonic [dBc]"); ax[1].grid(alpha=.3)
for _ in range(60):
    P, geo = sample(); fb = np.linspace(130e6, 180e6, 51); m = out_abcd(fb, parts=P, geo=geo)
    ax[2].plot(fb / 1e6, np.min([p_pred(m, fb, d) for d in ENS.values()], axis=0), "b", lw=.4, alpha=.5)
ax[2].axhline(37, color="r"); ax[2].axvspan(136, 174, color="g", alpha=.1); ax[2].set_ylim(35.5, 38); ax[2].grid(alpha=.3); ax[2].set_title("60 Monte-Carlo units: predicted Psat vs f")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "07_montecarlo.png"), dpi=110)
print("wrote out/07_montecarlo.png")
