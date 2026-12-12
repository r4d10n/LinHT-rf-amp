#!/usr/bin/env python3
"""Optimise each dual-band arrangement and compare.  Figure of merit: worst-case
shortfall [dB] below the device's saturated power over both bands (mismatch on the
load line + dissipation in parts and switches), at the 50 ohm output of the match
(before band switch / harmonic filters)."""
import itertools, json, sys
import numpy as np
from scipy.optimize import differential_evolution, minimize
import model as M

def unpack(x, nL, swpos):
    Lf = x[0]; L = list(x[1:1 + nL]); Cf = list(x[1 + nL:2 + 2 * nL]); Cs = [0.0] * (nL + 1)
    for k, i in enumerate(swpos):
        Cs[i] = x[2 + 2 * nL + k]
    return dict(Lf=Lf * 1e-9, L=[l * 1e-9 for l in L], Cf=[c * 1e-12 for c in Cf], Cs=[c * 1e-12 for c in Cs])

def cost(x, nL, swpos, full=False):
    r = M.evaluate(unpack(x, nL, swpos))
    sv = r["v_load"] + r["v_loss"]; su = r["u_load"] + r["u_loss"]
    c = max(sv.max(), su.max()) + 0.05 * (sv.mean() + su.mean())
    return (c, r) if full else c

def optimise(nL, swpos, seed=1):
    b = [(15, 56)] + [(0.8, 40)] * nL + [(0, 500)] + [(0, 250)] * nL + [(1, 500)] * len(swpos)
    best = None
    for s in range(seed, seed + 2):
        r = differential_evolution(cost, b, args=(nL, swpos), seed=s, popsize=18, maxiter=300, tol=1e-7, polish=True)
        if best is None or r.fun < best.fun: best = r
    return best

def snap(x, nL, swpos):
    """round to purchasable values: inductors first, re-optimise capacitors, then round those."""
    x = np.array(x, float); nl = 1 + nL
    x[:nl] = [M.lstd(v * 1e-9) * 1e9 for v in x[:nl]]
    f = lambda c: cost(np.concatenate([x[:nl], np.abs(c)]), nL, swpos)
    r = minimize(f, x[nl:], method="Nelder-Mead", options=dict(xatol=0.01, fatol=1e-5, maxiter=4000))
    c = np.abs(r.x)
    x[nl:] = [M.e24(v) if v > 0.4 else 0.0 for v in c]
    return x

ARR = [("A  fixed wideband, 2 sections", 2, ()), ("A' fixed wideband, 3 sections", 3, ()),
       ("B  2 sections, switch at C3", 2, (2,)), ("B  2 sections, switch at C2", 2, (1,)),
       ("B  2 sections, switch at C1 (pads)", 2, (0,)), ("C  2 sections, switches at C2+C3", 2, (1, 2)),
       ("C  2 sections, switches at C1+C2", 2, (0, 1)), ("D  2 sections, switches at C1+C2+C3", 2, (0, 1, 2)),
       ("C' 3 sections, switches at C3+C4", 3, (2, 3))]
def run(arr):
    name, nL, swpos = arr
    o = optimise(nL, swpos)
    xs = snap(o.x, nL, swpos)
    out = {}; lines = []
    for tag, x in (("ideal values", o.x), ("standard values", xs)):
        c, r = cost(x, nL, swpos, True); p = unpack(x, nL, swpos)
        r2 = M.evaluate(p, M.DEV_V2)
        d = dict(name=name, tag=tag, nL=nL, swpos=list(swpos), x=list(map(float, x)),
            p_v_min=float(r["p_v"].min()), p_v_max=float(r["p_v"].max()), p_u_min=float(r["p_u"].min()), p_u_max=float(r["p_u"].max()),
            v_loss=float(r["v_loss"].max()), u_loss=float(r["u_loss"].max()), v_load=float(r["v_load"].max()), u_load=float(r["u_load"].max()),
            p_v_min_alt=float(r2["p_v"].min()))
        out[f"{name} | {tag}"] = d
        lines.append(f"{name:38s} {tag:15s} VHF {d['p_v_min']:.2f}..{d['p_v_max']:.2f} dBm (mismatch {d['v_load']:.2f} loss {d['v_loss']:.2f}; alt model min {d['p_v_min_alt']:.2f})"
              f" | UHF {d['p_u_min']:.2f}..{d['p_u_max']:.2f} dBm (mismatch {d['u_load']:.2f} loss {d['u_loss']:.2f})")
        lines.append("      Lf %.1f nH  L %s nH  Cfixed %s pF  Cswitched %s pF" % (p["Lf"] * 1e9, [round(l * 1e9, 2) for l in p["L"]],
              [round(c * 1e12, 1) for c in p["Cf"]], [round(c * 1e12, 1) for c in p["Cs"]]))
    return out, lines

if __name__ == "__main__":
    from multiprocessing import Pool
    print(f"device VHF: Pmax {M.DEV_V['pmax']:.2f} dBm Ropt {M.DEV_V['ropt']:.2f} Ls {M.DEV_V['ls']*1e9:.2f} nH | "
          f"UHF: Pmax {M.DEV_U['pmax']:.2f} dBm Ropt {M.DEV_U['ropt']:.2f} Ls {M.DEV_U['ls']*1e9:.2f} nH")
    res = {}
    with Pool(4) as pool:
        for out, lines in pool.imap(run, ARR):
            res.update(out); print("\n".join(lines), flush=True)
    json.dump(res, open(M.OUT + "/architectures.json", "w"), indent=1)
