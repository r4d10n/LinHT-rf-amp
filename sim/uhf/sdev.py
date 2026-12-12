"""GRF5604 measured 3-port S-parameters (vendor data, sim/device/*.s3p) and
helpers to embed them: terminate port 2 (VCC1 / interstage node) with the real
VCC1 network, cascade input/output networks, stability factors.

Ports: 1 = RF_IN (pins 3/4), 2 = VCC1 (pin 13), 3 = RF_OUT/VCC2 (pins 9/10).
Small-signal data (-25 dBm): valid for gain / match / stability, NOT for the
large-signal load-pull optimum.
"""
import os, glob, sys
import numpy as np
import skrf
import rfmodels as rf

DEVDIR = os.path.normpath(os.path.join(rf.HERE, "..", "device"))
MIL = 0.0254
EVB_EEFF = 2.95      # vendor ADS substrate: H=16 mil, Er=3.88, W=34.86 mil (50 ohm)


def s3p_path(vcc="5p0"):
    g = glob.glob(os.path.join(DEVDIR, f"GRF5604_DC2322_Vcc12_{vcc}v_*.s3p"))
    if not g:
        sys.exit(f"ERROR: GRF5604 3-port S-parameter file for Vcc={vcc} not found in {DEVDIR}\n"
                 "       (vendor data, supplied by the project owner; expected at sim/device/). Aborting.")
    return g[0]


_cache = {}


def device(vcc="5p0"):
    if vcc not in _cache:
        _cache[vcc] = skrf.Network(s3p_path(vcc))
    return _cache[vcc]


VCCS = ["2p5", "3p0", "3p3", "3p6", "4p2", "4p6", "5p0", "5p5"]


def reduce2(s3, gam2):
    """3-port -> 2-port (ports 1,3) with port 2 terminated in reflection gam2(f)."""
    s = s3
    k = gam2 / (1 - s[:, 1, 1] * gam2)
    out = np.zeros((s.shape[0], 2, 2), complex)
    for a, i in enumerate((0, 2)):
        for b, j in enumerate((0, 2)):
            out[:, a, b] = s[:, i, j] + s[:, i, 1] * k * s[:, 1, j]
    return out


def s2a(s, z0=50.0):
    s11, s12, s21, s22 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    a = np.zeros_like(s)
    a[:, 0, 0] = ((1 + s11) * (1 - s22) + s12 * s21) / (2 * s21)
    a[:, 0, 1] = z0 * ((1 + s11) * (1 + s22) - s12 * s21) / (2 * s21)
    a[:, 1, 0] = ((1 - s11) * (1 - s22) - s12 * s21) / (2 * s21 * z0)
    a[:, 1, 1] = ((1 - s11) * (1 + s22) + s12 * s21) / (2 * s21)
    return a


def a2s(m, z0=50.0):
    a, b, c, d = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    den = a + b / z0 + c * z0 + d
    s = np.zeros_like(m)
    s[:, 0, 0] = (a + b / z0 - c * z0 - d) / den
    s[:, 0, 1] = 2 * (a * d - b * c) / den
    s[:, 1, 0] = 2 / den
    s[:, 1, 1] = (-a + b / z0 - c * z0 + d) / den
    return s


def mu_factors(s):
    s11, s12, s21, s22 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    dl = s11 * s22 - s12 * s21
    mu = (1 - abs(s11) ** 2) / (abs(s22 - dl * np.conj(s11)) + abs(s12 * s21))
    mup = (1 - abs(s22) ** 2) / (abs(s11 - dl * np.conj(s22)) + abs(s12 * s21))
    k = (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(dl) ** 2) / (2 * abs(s12 * s21))
    return mu, mup, k


def z_vcc1(f, l=20e-9, fam="0402HP", srf=6e9, cdec=100e-9, d1=60 * MIL, d2=90 * MIL, d3=260 * MIL,
           rser=0.0, q=None, z_rail=None, cdec2=None, rl=0.0, rp=None):
    """Impedance seen by pin 13: TL d1 - L - TL d2 - [Cdec to GND || (Rser + TL d3 -> supply rail)].
    Vendor EVB: 60 mil, 20 nH, 90 mil, 0.1 uF, then 100 mil + 0R + 160 mil to the VCC2 rail (10 uF)."""
    w = 2 * np.pi * f
    zr = z_rail if z_rail is not None else D_rail(f)
    zin_rail = rf.zin(rf.tl(f, d3, 50, EVB_EEFF), zr) + rser
    ydec = 1 / rf.z_cap(f, cdec, "X7R", 0.2e-9) + 1 / zin_rail
    if cdec2:
        ydec = ydec + 1 / rf.z_cap(f, cdec2, "GJM15", 0.2e-9)
    zl = 1 / ydec
    zind = rf.z_ind(f, l, fam, srf, q=q) + rl          # rl: damping resistor in series with the inductor
    if rp:
        zind = 1 / (1 / zind + 1 / rp)
    m = rf.cascade([rf.tl(f, d1, 50, EVB_EEFF), rf.ser(zind), rf.tl(f, d2, 50, EVB_EEFF)])
    return rf.zin(m, zl)


def port_gamma(S, k, gam):
    """Reflection looking INTO port k of the 3-port with the other two ports
    terminated by reflection coefficients gam[j] (arrays over frequency)."""
    idx = [j for j in range(3) if j != k]
    out = np.zeros(S.shape[0], complex)
    for i in range(S.shape[0]):
        sm = S[i]; soo = sm[np.ix_(idx, idx)]; G = np.diag([gam[j][i] for j in idx])
        out[i] = sm[k, k] + sm[k, idx] @ G @ np.linalg.solve(np.eye(2) - soo @ G, sm[idx, k])
    return out


def z_back(a, zs=50.0):
    """Impedance looking back into port 2 of a reciprocal ABCD network whose port 1 is terminated in zs."""
    return (a[:, 1, 1] * zs + a[:, 0, 1]) / (a[:, 1, 0] * zs + a[:, 0, 0])


def D_rail(f):
    """VCC2 rail at the 10 uF / 1 nF decoupling node (vendor EVB)."""
    return 1 / (1 / rf.z_cap(f, 3e-6, "X7R", 0.3e-9) + 1 / rf.z_cap(f, 1e-9, "GRM15", 0.2e-9))


def in_net_vendor(f, c1=10e-12, lsh=10e-9, c2=33e-12, lfam="LQG15HS", d0=500 * MIL, d1=50 * MIL, d2=50 * MIL,
                  d3=120 * MIL, mount=0.2e-9):
    """50 ohm source -> C1 series -> shunt L -> C2 series -> pin 3/4 (vendor ADS lengths)."""
    return rf.cascade([rf.tl(f, d0, 50, EVB_EEFF), rf.ser(rf.z_cap(f, c1, "GJM15", 0.0)), rf.tl(f, d1, 50, EVB_EEFF),
                       rf.sh(rf.z_ind(f, lsh, lfam, 6e9) + 1j * 2 * np.pi * f * mount), rf.tl(f, d2, 50, EVB_EEFF),
                       rf.ser(rf.z_cap(f, c2, "GJM15", 0.0)), rf.tl(f, d3, 50, EVB_EEFF)])


def embed(f_dev_net, a_in, a_out_pin_to_load, zv1, vcc="5p0"):
    """Full 2-port S (50 ohm) = input ABCD * device(port2 terminated by zv1) * output ABCD.
    a_out is ordered pin -> load."""
    s3 = device(vcc).s
    s2 = reduce2(s3, (zv1 - 50) / (zv1 + 50))
    a = a_in @ s2a(s2) @ a_out_pin_to_load
    return a2s(a), s2


def freqs(vcc="5p0"):
    return device(vcc).f
