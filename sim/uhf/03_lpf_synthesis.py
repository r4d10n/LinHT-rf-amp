#!/usr/bin/env python3
"""Synthesize the discrete harmonic low-pass (replacement for LFCN-490+) by
exhaustive search over *stocked* part values with lossy part models.
Topology: Ca - (L1||Cp1) - Cb - (L2||Cp2) - Cc  (5th-order elliptic type).
Writes out/lpf.json which design.py / later scripts read."""
import numpy as np, itertools, json
import rfmodels as rf, design as D

CAPS = np.array([1.0, 1.1, 1.3, 1.5, 1.8, 2.0, 2.2, 2.4, 2.8, 3.0, 3.3, 3.6, 4.3, 4.7, 5.6, 6.2, 6.8,
                 8.2, 9.1, 10, 15, 18, 20, 22]) * 1e-12       # GQM1875C2E values in LCSC stock (12/2026)
INDS = {  # name: (L, family, SRF)  -- Coilcraft square air-core, LCSC/JLC stocked
    "0806SQ-12N": (12.3e-9, "0806SQ", 4.8e9),
    "0806SQ-16N": (15.7e-9, "0806SQ", 4.0e9),
}
CPS = np.r_[0.0, CAPS[CAPS <= 4.7e-12]]
REJ2, REJ3, REJ45, RLMIN = 48.0, 48.0, 42.0, 20.0   # design floors incl. ~8 dB tolerance margin (see 06_montecarlo)
fp = np.linspace(420e6, 450e6, 7)
f2 = np.linspace(840e6, 900e6, 7)
f3 = np.linspace(1260e6, 1350e6, 7)
f45 = np.r_[np.linspace(1680e6, 1800e6, 5), np.linspace(2100e6, 2250e6, 5)]
f = np.r_[fp, f2, f3, f45]
sl = [slice(0, 7), slice(7, 14), slice(14, 21), slice(21, 31)]
w = 2 * np.pi * f


def shc(c):
    return rf.sh(D.par([rf.z_cap(f, c, "GQM18", 0.1e-9), 1 / (1j * w * D.STRAY)]))


def tank(name, cp):
    l, fam, srf = INDS[name]
    zl = rf.z_ind(f, l, fam, srf)
    return rf.ser(D.par([zl, rf.z_cap(f, cp, "GQM18", 0.0)]) if cp else zl)


shunts = np.array([shc(c) for c in CAPS[CAPS >= 2.8e-12]]); scaps = CAPS[CAPS >= 2.8e-12]
tl_end = rf.sh(rf.z_ind(f, D.L_ESD, 'LQW18AN_00', D.L_ESD_SRF)) @ rf.tl(f, 3.0)   # ESD shunt inductor + line to connector
best = []
for n1, n2 in itertools.product(INDS, INDS):
    for cp1, cp2 in itertools.product(CPS, CPS):
        t1, t2 = tank(n1, cp1), tank(n2, cp2)
        right = np.einsum("fij,cfjk,fkl->cfil", t2, shunts, tl_end)        # (nc,F,2,2)
        for ia, ca in enumerate(scaps):
            left = shunts[ia] @ t1                                         # (F,2,2)
            mid = np.einsum("fij,bfjk->bfik", left, shunts)                # (nb,F,2,2)
            m = np.einsum("bfij,cfjk->bcfik", mid, right)                  # (nb,nc,F,2,2)
            a, b, c, d = m[..., 0, 0], m[..., 0, 1], m[..., 1, 0], m[..., 1, 1]
            den = a + b / 50 + c * 50 + d
            il = -20 * np.log10(np.abs(2 / den)); rl = -20 * np.log10(np.abs((a + b / 50 - c * 50 - d) / den) + 1e-12)
            ilp = il[..., sl[0]].max(-1); rlp = rl[..., sl[0]].min(-1)
            r2 = il[..., sl[1]].min(-1); r3 = il[..., sl[2]].min(-1); r45 = il[..., sl[3]].min(-1)
            # minimise pass-band loss subject to rejection / return-loss floors
            score = (-ilp - 0.05 * np.maximum(REJ2 - r2, 0) - 0.05 * np.maximum(REJ3 - r3, 0)
                     - 0.05 * np.maximum(REJ45 - r45, 0) - 0.05 * np.maximum(RLMIN - rlp, 0))
            ib, ic = np.unravel_index(np.argmax(score), score.shape)
            best.append((score[ib, ic], n1, cp1, n2, cp2, ca, scaps[ib], scaps[ic], ilp[ib, ic], rlp[ib, ic], r2[ib, ic], r3[ib, ic], r45[ib, ic]))
best.sort(key=lambda r: -r[0])
print("score  L1 Cp1  L2 Cp2 | Ca Cb Cc | IL(420-450) RL  rej2f0 rej3f0 rej4-5f0")
for r in best[:12]:
    print(f"{r[0]:6.3f}  {r[1]} {r[2]*1e12:.1f}p  {r[3]} {r[4]*1e12:.1f}p | {r[5]*1e12:.1f} {r[6]*1e12:.1f} {r[7]*1e12:.1f} |"
          f" {r[8]:.3f} dB  {r[9]:.1f}  {r[10]:.1f}  {r[11]:.1f}  {r[12]:.1f}")
r = best[0]
p = dict(ca=r[5], l1=INDS[r[1]][0], l1name=r[1], l1fam=INDS[r[1]][1], l1srf=INDS[r[1]][2], cp1=r[2],
         cb=r[6], l2=INDS[r[3]][0], l2name=r[3], l2fam=INDS[r[3]][1], l2srf=INDS[r[3]][2], cp2=r[4], cc=r[7])
rf.save_json("lpf.json", p)
print("selected:", json.dumps({k: (round(v * 1e12, 2) if k.startswith("c") else v) for k, v in p.items()}))
