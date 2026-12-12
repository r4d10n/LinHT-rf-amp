#!/usr/bin/env python3
"""Additional cases on the same model: 4-section fixed network, and single-band
references (the network optimised for one band only) so the dual-band penalty is
measured like for like.  Appends to out/architectures.json."""
import json, importlib
import numpy as np
from scipy.optimize import differential_evolution
import model as M
A = importlib.import_module("01_architectures")

def cost1(x, nL, band):
    p = A.unpack(x, nL, ())
    f = M.FV if band == "v" else M.FU
    a, b = M.shortfall(f, M.network(f, p, band == "v"), band)
    return (a + b).max() + 0.05 * (a + b).mean()

def ref(band):
    nL = 2
    b = [(15, 120)] + [(0.8, 40)] * nL + [(0, 500)] + [(0, 250)] * nL
    o = min((differential_evolution(cost1, b, args=(nL, band), seed=s, popsize=18, maxiter=300, tol=1e-7) for s in (1, 2)), key=lambda r: r.fun)
    p = A.unpack(o.x, nL, ()); f = M.FV if band == "v" else M.FU
    a, l = M.shortfall(f, M.network(f, p, band == "v"), band)
    pm = (M.DEV_V if band == "v" else M.DEV_U)["pmax"]
    return band, p, float((pm - a - l).min()), float((pm - a - l).max()), float(l.max())

def run4(_):
    return A.run(("A\" fixed wideband, 4 sections", 4, ()))

if __name__ == "__main__":
    from multiprocessing import Pool
    res = json.load(open(M.OUT + "/architectures.json"))
    with Pool(3) as pool:
        r4 = pool.apply_async(run4, (0,)); rv = pool.apply_async(ref, ("v",)); ru = pool.apply_async(ref, ("u",))
        out, lines = r4.get(); res.update(out); print("\n".join(lines))
        for r in (rv.get(), ru.get()):
            band, p, lo, hi, loss = r
            print(f"single-band reference {band}: {lo:.2f}..{hi:.2f} dBm, loss {loss:.2f} dB; Lf {p['Lf']*1e9:.1f} L {[round(l*1e9,2) for l in p['L']]} C {[round(c*1e12,1) for c in p['Cf']]}")
            res[f"reference {band}"] = dict(p_min=lo, p_max=hi, loss=loss)
    json.dump(res, open(M.OUT + "/architectures.json", "w"), indent=1)
