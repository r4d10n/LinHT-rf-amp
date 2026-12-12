"""Final UHF design definition (single source of truth for all scripts).
Values here must match hw/uhf/design_spec.yaml."""
import numpy as np
import rfmodels as rf

# ---------------- output match (pin 9/10 -> 50 ohm plane) --------------------
OUT = dict(
    c1=[33e-12, 3.0e-12],          # C10, C11 : GJM15 0402, one each side of trace at the pins
    lfeed=23e-9,                   # L2  : Coilcraft 0908SQ-23N
    lser=[4.7e-9, 4.7e-9],         # L3, L4 : 2 x LQW18AN4N7G80 in parallel (2.35 nH)
    c2=[15e-12, 15e-12],           # C12, C13 : GQM18 0603 250 V (C14 = DNP tuning site)
    cblk=100e-12,                  # C15 : GQM18 100 pF DC block
    # layout distances in mm (package edge = reference plane)
    d_pin_c1=0.6, d_c1_feed=1.0, d_feed_l=1.2, d_l_c2=0.6, d_c2_blk=1.0,
)
# ---------------- harmonic low-pass filter (50 ohm -> 50 ohm) ----------------
LPF = dict(ca=None, l1=None, cp1=None, cb=None, l2=None, cp2=None, cc=None)  # filled by 03 (see lpf.json)
STRAY = 0.15e-12        # pad/trace stray C at each LPF node (ground cut-out under L pads assumed)


def par(zs):
    return 1 / sum(1 / z for z in zs)


def out_match(f, d=None, k_esr=1.0, k_q=1.0, mount=0.15e-9, z0=50.0, eeff=3.0,
              tol=None, names=False):
    """pin -> 50 ohm plane (after DC block). tol: dict of multiplicative factors."""
    d = dict(OUT if d is None else d); t = tol or {}
    g = lambda k: t.get(k, 1.0)
    nb = []
    nb.append(("TL pin-C1", rf.tl(f, d["d_pin_c1"] * g("d"), z0, eeff)))
    zc1 = [rf.z_cap(f, c * g(f"c1_{i}"), "GJM15", mount, k_esr) for i, c in enumerate(d["c1"])]
    nb.append(("C1 (C10||C11)", rf.sh(par(zc1))))
    nb.append(("TL", rf.tl(f, d["d_c1_feed"] * g("d"), z0, eeff)))
    nb.append(("Lfeed (L2)", rf.sh(rf.z_ind(f, d["lfeed"] * g("lfeed"), "0908SQ", 2.6e9, k_q)
                                 + rf.z_cap(f, 220e-12, "GJM15", mount))))
    nb.append(("TL", rf.tl(f, d["d_feed_l"] * g("d"), z0, eeff)))
    zl = [rf.z_ind(f, l * g(f"lser_{i}"), "LQW18AN_80", 9e9, k_q, q=60) for i, l in enumerate(d["lser"])]
    nb.append(("Lser (L3||L4)", rf.ser(par(zl) + 1j * 2 * np.pi * f * t.get("lser_extra", 0.0))))
    nb.append(("TL", rf.tl(f, d["d_l_c2"] * g("d"), z0, eeff)))
    zc2 = [rf.z_cap(f, c * g(f"c2_{i}"), "GQM18", mount, k_esr) for i, c in enumerate(d["c2"])]
    nb.append(("C2 (C12||C13)", rf.sh(par(zc2 + [1 / (1j * 2 * np.pi * f * (2 * STRAY * g("stray")))]))))
    nb.append(("TL", rf.tl(f, d["d_c2_blk"] * g("d"), z0, eeff)))
    nb.append(("Cblk (C15)", rf.ser(rf.z_cap(f, d["cblk"], "GQM18", 0.0, k_esr))))
    if names:
        return [n for n, _ in nb], [b for _, b in nb]
    return rf.cascade([b for _, b in nb])


def lpf(f, p, k_esr=1.0, k_q=1.0, mount=0.15e-9, tol=None, names=False, stray=STRAY):
    """C-(L||C)-C-(L||C)-C elliptic-type low-pass, 50 ohm in/out."""
    t = tol or {}
    g = lambda k: t.get(k, 1.0)
    w = 2 * np.pi * f
    def shc(c, key):
        return rf.sh(par([rf.z_cap(f, c * g(key), "GQM18", mount, k_esr), 1 / (1j * w * stray * g("stray"))]))
    def tank(l, cp, fam, srf, kl, kc):
        return rf.ser(par([rf.z_ind(f, l * g(kl), fam, srf, k_q), rf.z_cap(f, cp * g(kc), "GQM18", 0.0, k_esr)]))
    nb = [("Ca", shc(p["ca"], "ca")),
          ("L1||Cp1", tank(p["l1"], p["cp1"], p["l1fam"], p["l1srf"], "l1", "cp1")),
          ("Cb", shc(p["cb"], "cb")),
          ("L2||Cp2", tank(p["l2"], p["cp2"], p["l2fam"], p["l2srf"], "l2", "cp2")),
          ("Cc", shc(p["cc"], "cc")),
          ("TL to conn", rf.tl(f, 3.0))]
    if names:
        return [n for n, _ in nb], [b for _, b in nb]
    return rf.cascade([b for _, b in nb])


def load_lpf():
    import json, os
    with open(os.path.join(rf.OUT, "lpf.json")) as fh:
        return json.load(fh)
