"""Dual-band (136-174 + 420-450 MHz) output-network study for one GRF5604.

Device: the two load-line models inferred from the vendor tunes in the single-band
studies (sim/vhf/out/device_fit.json, sim/uhf/out/device_fit.json).  They are
*inferred from vendor measurements, not load-pull data*.

Network (device pads -> 50 ohm):
   pads - T - C1 - [Lfeed to VCC2] - L1 - C2 - L2 - C3 (- L3 - C4) - Cblock - 50 ohm
Every shunt capacitor position is a fixed part plus, optionally, a second part that
a switch grounds in VHF mode (PIN diode / SOI shunt switch).
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "vhf"))
from common import Ind, Cap, Ser, Par, Lpar, Res, series, shunt, tline, cascade, zin, efficiency, soft_factor, zint, _eye

OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
FV = np.linspace(136e6, 174e6, 7)
FU = np.linspace(420e6, 450e6, 5)
_v = json.load(open(os.path.join(HERE, "..", "vhf", "out", "device_fit.json")))["ensemble"]
_u = json.load(open(os.path.join(HERE, "..", "uhf", "out", "device_fit.json")))
DEV_V = _v["H1_vhf_only"]; DEV_V2 = _v["H2_vhf_plus_uhf"]
DEV_U = dict(pmax=_u["pmax_dbm"], ropt=_u["ropt"], ls=_u["ls_nh"] * 1e-9)

# switch: on = Ron + Lsw, off = Coff (values of a low-Ron PIN diode / SOI shunt switch)
RON, LSW, COFF = 0.5, 0.4e-9, 0.30e-12

def ind(L):
    """air-core / wire-wound chip inductor, Q = 75 at 150 MHz rising with sqrt(f)."""
    return Ind(L, 75, 150e6, 2.2e9 * np.sqrt(23e-9 / max(L, 2e-9)), 0.004)

def cap(C):
    return Ser(Cap(max(C, 1e-15), esr0=0.08, esl=0.45e-9), Lpar(0.2e-9))

def sw(on):
    return Ser(Res(RON, cpar=0.0, esl=LSW)) if on else Cap(COFF, esr0=1.0, esl=LSW)

def tl(f, mm):
    return tline(f, 25.0, mm * 1e-3, 3.4, 1.5)

def network(f, p, vhf_mode, stop_after=None):
    """p: dict Lf, L=[...], Cf=[...], Cs=[...] (Cs[i]=0 -> no switched part at position i)."""
    f = np.atleast_1d(np.asarray(f, float))
    def shc(i):
        y = 1 / cap(p["Cf"][i]).z(f) if p["Cf"][i] > 0 else 0
        if p["Cs"][i] > 0:
            y = y + 1 / Ser(cap(p["Cs"][i]), sw(vhf_mode)).z(f)
        return shunt(1 / y) if np.any(np.abs(y) > 0) else _eye(len(f))
    m = cascade(tline(f, 50.0, 1.5e-3, 3.3, 2.0), shc(0))
    if stop_after == 0: return m           # pads .. first shunt position (for node voltages)
    m = cascade(m, tl(f, 1.0),
                shunt(Ser(ind(p["Lf"]), cap(1e-9)).z(f)))
    for i, L in enumerate(p["L"]):
        m = cascade(m, tl(f, 1.0), series(ind(L).z(f)), tl(f, 1.0), shc(i + 1))
        if stop_after == i + 1: return m
    return cascade(m, tl(f, 1.0), series(Cap(220e-12, 0.08, esl=0.5e-9).z(f)))

def shortfall(f, m, band, dev=None):
    """dB below the device's maximum saturated power (load-line factor + dissipative loss)."""
    z = zin(m)
    if band == "v":
        d = dev or DEV_V
        fac = soft_factor(zint(z, f, d["ls"], d["cout"]), d["ropt"], d.get("n", 4.0))
    else:
        d = dev or DEV_U
        y = 1 / (z + 1j * 2 * np.pi * f * d["ls"]); g = np.real(y); go = 1 / d["ropt"]
        fac = np.where(np.abs(y) >= go, g * go / np.abs(y) ** 2, g / go)
    return -10 * np.log10(np.maximum(fac, 1e-9)), -10 * np.log10(np.maximum(efficiency(m), 1e-9))

def evaluate(p, dev_v=None):
    lv, ev = shortfall(FV, network(FV, p, True), "v", dev_v)
    lu, eu = shortfall(FU, network(FU, p, False), "u")
    return dict(v_load=lv, v_loss=ev, u_load=lu, u_loss=eu,
                p_v=(dev_v or DEV_V)["pmax"] - lv - ev, p_u=DEV_U["pmax"] - lu - eu)

E24 = np.array([10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91])
def e24(x):
    if x <= 0: return 0.0
    d = 10 ** np.floor(np.log10(x)); c = np.concatenate([E24 * d / 10, E24 * d])
    return float(c[np.argmin(abs(np.log(c / x)))])
# stocked high-Q inductor values [nH] (Coilcraft 0908SQ/0806SQ/0603HP style series)
LSTD = np.array([1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.0, 6.8, 8.1, 8.2, 10, 12.1, 15, 16.6, 18, 21.5, 23, 27.3, 33, 39, 47, 56]) * 1e-9
def lstd(x):
    return float(LSTD[np.argmin(abs(np.log(LSTD / x)))])
