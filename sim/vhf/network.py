"""The chosen VHF design, as one place of truth for all scripts.

Output chain (device pads 9/10 -> SMA):
  T(1.8mm, 50 ohm, as on the vendor EVB) - C10||C11 shunt - T(1.2 low-Z) - [C12 shunt trim, L4 feed to VCC2] - T(1.0) - L5A||L5B series
  - T(1.0) - C13||C14 shunt - T(1.0) - (L6 || C15) trap - T(1.0) - C16 shunt - T(1.0) - (L7 || C17) trap
  - T(1.0) - C18 shunt - T(1.5) - C19 DC block - T(3.0) - J3
Input chain (J2 -> pins 3/4):
  T(3.0) - pi pad R4/R5/R6 - C6 DC block - T(1.0) - L2 series - T(1.0) - (R7 + C7) shunt - T(1.5) - pins
VCC1 (pin 13): T(1.0) - (L1 || R8) - T(1.0) - C3 || C20 to ground (V1 rail)
"""
import numpy as np
from common import *
from parts import *

def lqg15(L):
    """Murata LQG15HS multilayer 0402 (56 nH: Q>=8 @100 MHz min, ~18 typ @150 MHz, SRF ~1.9 GHz, Rdc 0.75 ohm max)."""
    return Ind(L, 18, 150e6, 1.9e9 * np.sqrt(56e-9 / L), 0.5, "LQG15HS")

# ------------------------------------------------------------------ values
OUT_VALUES = dict(
    C10=180e-12, C11=180e-12,                     # shunt at the pads: the vendor's own 2 x 180 pF
    C12=1e-15,                                    # DNP by default: bench trim position (0..22 pF)
    L4=27.3,                                      # 0908SQ-27N collector feed (also a matching element)
    L5=(12.1, 2),                                 # L5A || L5B: 2 x 0908SQ-12N in parallel = 6.05 nH
    C13=82e-12, C14=82e-12,                       # shunt, intermediate node
    L6=21.5, C15=3.3e-12,                         # 0908SQ-22N || C15: trap at ~4 f0 (597 MHz)
    C16=43e-12,
    L7=21.5, C17=15e-12,                          # 0908SQ-22N || C17: trap at ~280 MHz (2 f0 of the low band edge)
    C18=10e-12,
    C19=1e-9,                                     # DC block
)
IN_VALUES = dict(R4=294.0, R5=17.8, R6=294.0, C6=100e-12, L2=56e-9, R7=220.0, C7=10e-9)   # 3 dB pad, block, series L, shunt R
VCC1_VALUES = dict(L1=56e-9, R8=120.0, C3=100e-9, C20=100e-12)
# geometry (mm) of the modelled traces
GEO = dict(z_pad=50.0, pad_c1=1.8, c1_feed=1.2, feed_l5=1.0, l5_c2=1.0, c2_l6=1.0, l6_c3=1.0, c3_l7=1.0, l7_c4=1.0, c4_blk=1.5, blk_sma=3.0)

CAP_TOL = dict(C10=.02, C11=.02, C12=.05, C13=.05, C14=.05, C15=.08, C16=.01, C17=.01, C18=.01, C19=.1)   # purchase tolerances of the BOM parts
IND_TOL = dict(L4=.05, L5=.05, L6=.02, L7=.02)     # L5: 2 % parts + mutual coupling of the paralleled pair

def mkind(x):
    """float -> one 0908SQ of that value; (value, n) -> n in parallel; Ind -> as is."""
    if isinstance(x, Ind): return x
    if isinstance(x, tuple): return sq(x[0], x[1])
    return sq(x)

def out_parts(v=None):
    v = dict(OUT_VALUES, **(v or {}))
    P = {}
    for k in ("C10", "C11", "C12", "C13", "C14", "C16", "C18"):
        P[k] = shunt_c(v[k])
    P["C15"] = c0g(v["C15"], esr=0.12, esl=0.6e-9)   # across the inductor pads: extra loop inductance
    P["C17"] = c0g(v["C17"], esr=0.12, esl=0.6e-9)
    P["C19"] = c0g(v["C19"], esr=0.10, esl=0.6e-9)
    for k in ("L4", "L5", "L6", "L7"):
        P[k] = mkind(v[k])
    P["C4"] = Ser(c0g(1e-9), Lpar(0.2e-9))            # RF bypass at the cold end of L4
    return P

def out_abcd(f, v=None, geo=None, parts=None):
    """Device pads -> output connector."""
    f = np.atleast_1d(np.asarray(f, float))
    P = parts or out_parts(v); g = dict(GEO, **(geo or {}))
    sh = lambda p: shunt(p.z(f)); se = lambda p: series(p.z(f))
    return cascade(
        tline(f, g["z_pad"], g["pad_c1"] * 1e-3, ER_EFF, 2.0), sh(P["C10"]), sh(P["C11"]),
        tlow(f, g["c1_feed"]), sh(P["C12"]), sh(Ser(P["L4"], P["C4"])),
        tlow(f, g["feed_l5"]), se(P["L5"]),
        tlow(f, g["l5_c2"]), sh(P["C13"]), sh(P["C14"]),
        t50(f, g["c2_l6"]), se(Par(P["L6"], P["C15"])),
        t50(f, g["l6_c3"]), sh(P["C16"]),
        t50(f, g["c3_l7"]), se(Par(P["L7"], P["C17"])),
        t50(f, g["l7_c4"]), sh(P["C18"]),
        t50(f, g["c4_blk"]), se(P["C19"]), t50(f, g["blk_sma"]))

def in_abcd(f, v=None, pad=True):
    """Input connector -> device pads 3/4."""
    f = np.atleast_1d(np.asarray(f, float)); v = dict(IN_VALUES, **(v or {}))
    sh = lambda p: shunt(p.z(f)); se = lambda p: series(p.z(f))
    m = t50(f, 3.0)
    if pad:
        m = cascade(m, sh(Res(v["R4"])), se(Res(v["R5"])), sh(Res(v["R6"])))
    m = cascade(m, se(c0g(v["C6"])), t50(f, 1.0), se(lqg15(v["L2"])), t50(f, 1.0))
    if v["R7"]:      # R7 is AC-coupled to ground through C7 (10 nF) so it draws no DC from the base bias
        m = cascade(m, sh(Ser(Res(v["R7"]), Cap(v["C7"], 0.05, esl=0.5e-9))))
    return cascade(m, t50(f, 1.5))

def z_vcc1(f, v=None):
    """Impedance presented to pin 13 (VCC1)."""
    f = np.atleast_1d(np.asarray(f, float)); v = dict(VCC1_VALUES, **(v or {}))
    zl = lqg15(v["L1"]).z(f)
    if v["R8"]:
        zl = 1 / (1 / zl + 1 / Res(v["R8"]).z(f))
    dec = 1 / (1 / Ser(Cap(v["C3"], 0.03, esl=0.5e-9), Lpar(0.2e-9)).z(f) + 1 / Ser(c0g(v["C20"]), Lpar(0.2e-9)).z(f))
    return zin(cascade(t50(f, 1.0), series(zl), t50(f, 1.0), shunt(dec)), 1e6)

# ------------------------------------------------------------------ metrics
import json
def load_fit():
    p = os.path.join(OUT, "device_fit.json")
    if not os.path.exists(p):
        raise SystemExit("run 01_backcalc_load.py first (out/device_fit.json missing)")
    return json.load(open(p))

def p_factor(z_pad, f, d):
    """P/Pmax of load model d for a pad-plane load z_pad."""
    return soft_factor(zint(z_pad, f, d["ls"], d["cout"]), d["ropt"], d.get("n", 4.0))

def p_pred(m, f, d):
    """Predicted saturated power at the connector [dBm] for load-model d."""
    return d["pmax"] + 10 * np.log10(p_factor(zin(m), f, d)) + 10 * np.log10(efficiency(m))

HARM_I = {2: -7.4, 3: -9.5, 4: -14.0, 5: -14.0}     # worst-case harmonic current / fundamental current [dB]
def harmonics(f, v=None, parts=None, geo=None, ls=1.1e-9):
    """Predicted harmonic levels [dBc] at the connector: worst of (a) harmonic
    current source at the pads (class-B half sine 2nd, square wave 3rd/5th) and
    (b) harmonic voltage source (clipped collector voltage, V_n/V_1 = 1/n)
    behind the device series inductance ls."""
    f = np.atleast_1d(np.asarray(f, float))
    m1 = out_abcd(f, v, geo, parts); zt1 = transz(m1); zin1 = zin(m1)
    out = {}
    for h, lev in HARM_I.items():
        mh = out_abcd(h * f, v, geo, parts)
        a = lev + db(transz(mh) / zt1)
        zinh = zin(mh); zsh = 1j * 2 * np.pi * h * f * ls
        # voltage source Vh = V1/h at the intrinsic node, V1 = I1*|zin1 + j w ls|
        ih_over_i1 = np.abs(zin1 + 1j * 2 * np.pi * f * ls) / h / np.abs(zinh + zsh)
        b = 20 * np.log10(ih_over_i1) + db(transz(mh) / zt1)
        out[h] = np.maximum(a, b)
    return out
