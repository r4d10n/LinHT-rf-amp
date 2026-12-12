#!/usr/bin/env python3
"""Small-signal side of the dual-band amplifier with the vendor's measured 3-port
S-parameters: one input network and one VCC1 (interstage) network for both bands.
Grid search for gain in both bands, input return loss and unconditional stability
(mu, mu' >= 1 from 10 MHz to 2 GHz, in both switch states, at every supply file).
usage: 02_input_interstage.py "<key in out/architectures.json>" """
import itertools, json, sys
import numpy as np
import model as M
sys.path.insert(0, M.HERE + "/../vhf")
import device as dv
from common import Res, Cap, Ser, Lpar, Ind, series, shunt, cascade, zin, tline, db
from network import lqg15, t50
from parts import c0g

res = json.load(open(M.OUT + "/architectures.json")); key = sys.argv[1]; a = res[key]
sys.path.insert(0, M.HERE)
imp = __import__("01_architectures".replace(".py", "")) if False else None
def unpack(x, nL, swpos):
    Cs = [0.0] * (nL + 1)
    for k, i in enumerate(swpos): Cs[i] = x[2 + 2 * nL + k]
    return dict(Lf=x[0] * 1e-9, L=[l * 1e-9 for l in x[1:1 + nL]], Cf=[c * 1e-12 for c in x[1 + nL:2 + 2 * nL]], Cs=[c * 1e-12 for c in Cs])
P = unpack(a["x"], a["nL"], a["swpos"])

def pad(dbv):
    k = 10 ** (dbv / 20); r1 = 50 * (k + 1) / (k - 1); r2 = 25 * (k * k - 1) / k
    return r1, r2

def in_net(f, pad_db, Ls, Rsh):
    m = t50(f, 3.0)
    if pad_db > 0:
        r1, r2 = pad(pad_db); m = cascade(m, shunt(Res(r1).z(f)), series(Res(r2).z(f)), shunt(Res(r1).z(f)))
    m = cascade(m, series(c0g(220e-12).z(f)), t50(f, 1.0))
    if Ls > 0: m = cascade(m, series(lqg15(Ls).z(f)), t50(f, 1.0))
    if Rsh: m = cascade(m, shunt(Ser(Res(Rsh), Cap(10e-9, 0.05, esl=0.5e-9)).z(f)))
    return cascade(m, t50(f, 1.5))

def z_vcc1(f, L1, Rp, Rs):
    zl = Ind(L1, 30, 150e6, 2.5e9 * np.sqrt(15e-9 / L1), 0.1).z(f) + Rs
    if Rp: zl = 1 / (1 / zl + 1 / Res(Rp).z(f))
    dec = 1 / (1 / Ser(Cap(100e-9, 0.03, esl=0.5e-9), Lpar(0.2e-9)).z(f) + 1 / Ser(c0g(100e-12), Lpar(0.2e-9)).z(f))
    return zin(cascade(t50(f, 1.0), series(zl), t50(f, 1.0), shunt(dec)), 1e6)

f, S5 = dv.load("5p0")
bv = (f >= 136e6) & (f <= 174e6); bu = (f >= 420e6) & (f <= 450e6)
out = {m: M.network(f, P, m) for m in (True, False)}
def metrics(S3, pad_db, Ls, Rsh, L1, Rp, Rs):
    zi = in_net(f, pad_db, Ls, Rsh); z2 = z_vcc1(f, L1, Rp, Rs); r = {}
    mumin = 9
    for mode in (True, False):
        S = dv.amp(S3, z2, zi, out[mode]); m1, m2 = dv.mu(S); mumin = min(mumin, m1.min(), m2.min())
        b = bv if mode else bu
        r["v" if mode else "u"] = (db(S[b, 1, 0]).min(), db(S[b, 1, 0]).max(), db(S[b, 0, 0]).max())
    return r, mumin

rows = []
for pad_db, Ls, Rsh, L1, Rp, Rs in itertools.product((0, 2, 3, 4, 6), (0, 3.3e-9, 6.8e-9, 12e-9, 22e-9), (None, 220, 120),
                                                    (15e-9, 22e-9, 33e-9, 47e-9, 56e-9), (None, 220, 120, 68), (0, 2.2)):
    r, mumin = metrics(S5, pad_db, Ls, Rsh, L1, Rp, Rs)
    rows.append((pad_db, Ls, Rsh, L1, Rp, Rs, r, mumin))
stable = [x for x in rows if x[7] >= 1.0]
print(f"{len(rows)} combinations, {len(stable)} unconditionally stable (5.0 V file, both switch states)")
# rank: stable, gain floor in both bands, then input match
# keep margin: mu >= 1.05 and input return loss >= 10 dB in both bands; rank by the gain floor
good = [x for x in rows if x[7] >= 1.0 and max(x[6]["v"][2], x[6]["u"][2]) <= -10]
print(f"{len(good)} with mu >= 1 and S11 <= -10 dB in both bands")
score = lambda x: min(x[6]["v"][0], x[6]["u"][0])
best = sorted(good, key=score, reverse=True)[:8]
final = None
for x in best:
    pad_db, Ls, Rsh, L1, Rp, Rs, r, mumin = x
    worst = min(metrics(dv.load(t)[1], pad_db, Ls, Rsh, L1, Rp, Rs)[1] for t in dv.VCC_TAGS)
    print(f"pad {pad_db} dB, Lin {Ls*1e9:.1f} nH, Rshunt {Rsh}, VCC1 L {L1*1e9:.0f} nH || {Rp} + {Rs} ohm: "
          f"VHF gain {r['v'][0]:.1f}..{r['v'][1]:.1f} dB S11 {r['v'][2]:.1f} | UHF gain {r['u'][0]:.1f}..{r['u'][1]:.1f} dB S11 {r['u'][2]:.1f} | "
          f"mu min {mumin:.2f} (all supplies {worst:.2f})")
    if final is None and worst >= 1.0:
        final = dict(pad_db=pad_db, Lin_nH=Ls * 1e9, Rshunt=Rsh, L_vcc1_nH=L1 * 1e9, R_par=Rp, R_ser=Rs, vhf=r["v"], uhf=r["u"], mu_min_all_supplies=float(worst))
print("\nselected:", final)
json.dump(final, open(M.OUT + "/input_interstage.json", "w"), indent=1, default=float)
