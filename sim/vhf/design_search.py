#!/usr/bin/env python3
"""Optional: reproduces how the output-network capacitor values were chosen.
Exhaustive E24 neighbourhood search around the continuous optimum for the
fixed inductor set (0908SQ-8N1, 2 x 0908SQ-22N, feed 0908SQ-27N).
Objective: maximise worst-case predicted Psat over 136-174 MHz and over BOTH load
models (H1, H2; both anchored on the vendor's measured 146 MHz point)
subject to predicted harmonics <= -66 dBc.   Takes a few minutes."""
import itertools, numpy as np
from network import *

E24 = np.array([1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1])
ALL = np.concatenate([E24 * 10 ** k for k in (0, 1, 2)]) * 1e-12
def near(c, n=1):
    i = np.argmin(abs(ALL - c)); return ALL[max(0, i - n): i + n + 1]

F = np.linspace(136e6, 174e6, 9)
ENS = list(load_fit()["ensemble"].values())
def score(v):
    m = out_abcd(F, v); h = harmonics(F, v)
    return min(p_pred(m, F, d).min() for d in ENS) - 0.3 * max(0, max(x.max() for x in h.values()) + 66)

if __name__ == "__main__":
    base = dict(OUT_VALUES); best = (score(base), base)
    print("start", best[0])
    for rnd in range(3):
        for keys in (("C10", "C12"), ("C13", "C14"), ("C15", "C16"), ("C17", "C18"), ("C12", "C13"), ("C16", "C17")):
            cur = best[1]
            for vals in itertools.product(*[near(cur[k]) for k in keys]):
                v = dict(cur, **dict(zip(keys, vals)))
                if "C10" in keys: v["C11"] = v["C10"]
                s = score(v)
                if s > best[0] + 1e-4: best = (s, v)
            print(rnd, keys, f"{best[0]:.3f}", {k: f"{best[1][k]*1e12:g}p" for k in base if k.startswith("C")}, flush=True)
