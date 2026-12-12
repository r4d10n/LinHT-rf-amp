"""Shared models for the GRF5604 VHF (136-174 MHz) PA design study.

Everything here is a *passive* model.  No device S-parameters exist for this
part (the vendor file is gated), so the device is represented only by
quantities inferred from the vendor's measured tunes (see 01_backcalc.py).

Conventions: Hz, ohm, H, F.  Two-ports are ABCD matrices of shape (nf,2,2),
port 1 = device side, port 2 = connector side unless stated otherwise.
"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
Z0 = 50.0

# --------------------------------------------------------------------------
# Component models
# --------------------------------------------------------------------------
class Ind:
    """Inductor: (Rs(f) + jwL) || Cp ; Rs from Q(f) = Qref*sqrt(f/fref) (skin
    effect, valid well below SRF) plus Rdc; Cp from SRF."""
    def __init__(self, L, Qref, fref, srf, rdc=0.0, name="", irms=None, tol=0.05):
        self.L, self.Qref, self.fref, self.srf, self.rdc = L, Qref, fref, srf, rdc
        self.name, self.irms, self.tol = name, irms, tol
    def scaled(self, k, kq=1.0):
        return Ind(self.L * k, self.Qref * kq, self.fref, self.srf / np.sqrt(k),
                   self.rdc, self.name, self.irms, self.tol)
    def z(self, f):
        f = np.asarray(f, float); w = 2 * np.pi * f
        q = self.Qref * np.sqrt(f / self.fref)
        rs = np.maximum(w * self.L / q, self.rdc)
        zs = rs + 1j * w * self.L
        cp = 1.0 / ((2 * np.pi * self.srf) ** 2 * self.L)
        return zs / (1 + 1j * w * cp * zs)

class Cap:
    """Capacitor: C in series with ESR(f) and ESL.  ESR = esr0*sqrt(f/f0)
    (electrode loss dominated, C0G at VHF/UHF)."""
    def __init__(self, C, esr0=0.08, f0=150e6, esl=0.4e-9, name="", tol=0.05, vr=50):
        self.C, self.esr0, self.f0, self.esl = C, esr0, f0, esl
        self.name, self.tol, self.vr = name, tol, vr
    def scaled(self, k):
        return Cap(self.C * k, self.esr0, self.f0, self.esl, self.name, self.tol, self.vr)
    def z(self, f):
        f = np.asarray(f, float); w = 2 * np.pi * f
        return self.esr0 * np.sqrt(f / self.f0) + 1j * w * self.esl + 1 / (1j * w * self.C)

class Res:
    def __init__(self, R, cpar=0.05e-12, esl=0.4e-9, name="", tol=0.01):
        self.R, self.cpar, self.esl, self.name, self.tol = R, cpar, esl, name, tol
    def scaled(self, k):
        return Res(self.R * k, self.cpar, self.esl, self.name, self.tol)
    def z(self, f):
        w = 2 * np.pi * np.asarray(f, float)
        return self.R / (1 + 1j * w * self.cpar * self.R) + 1j * w * self.esl

class Par:
    """Parallel combination of parts (each with .z)."""
    def __init__(self, *parts):
        self.parts = parts
    def scaled(self, ks):
        return Par(*[p.scaled(k) for p, k in zip(self.parts, ks)])
    def z(self, f):
        return 1 / sum(1 / p.z(f) for p in self.parts)

class Ser:
    def __init__(self, *parts):
        self.parts = parts
    def z(self, f):
        return sum(p.z(f) for p in self.parts)

class Lpar:
    """Ideal small parasitic inductance (pad / trace / via)."""
    def __init__(self, L):
        self.L = L
    def z(self, f):
        return 1j * 2 * np.pi * np.asarray(f, float) * self.L + 0j

# --------------------------------------------------------------------------
# ABCD helpers
# --------------------------------------------------------------------------
def _eye(n):
    m = np.zeros((n, 2, 2), complex); m[:, 0, 0] = 1; m[:, 1, 1] = 1
    return m

def series(z):
    z = np.atleast_1d(z); m = _eye(len(z)); m[:, 0, 1] = z; return m

def shunt(z):
    z = np.atleast_1d(z); m = _eye(len(z)); m[:, 1, 0] = 1 / z; return m

def tline(f, z0, length_m, er_eff=3.0, loss_db_per_m=0.0):
    f = np.atleast_1d(np.asarray(f, float))
    beta = 2 * np.pi * f * np.sqrt(er_eff) / 299792458.0
    alpha = loss_db_per_m / 8.686 * np.sqrt(f / 150e6)
    g = (alpha + 1j * beta) * length_m
    m = np.zeros((len(f), 2, 2), complex)
    m[:, 0, 0] = np.cosh(g); m[:, 0, 1] = z0 * np.sinh(g)
    m[:, 1, 0] = np.sinh(g) / z0; m[:, 1, 1] = np.cosh(g)
    return m

def cascade(*ms):
    out = ms[0]
    for m in ms[1:]:
        out = out @ m
    return out

def build(f, ladder):
    """ladder: list of ('s'|'p', part) from port 1 to port 2; shunt parts go to
    ground.  Returns ABCD."""
    f = np.atleast_1d(np.asarray(f, float))
    m = _eye(len(f))
    for kind, part in ladder:
        z = part.z(f)
        m = m @ (series(z) if kind == 's' else shunt(z))
    return m

def zin(abcd, zl=Z0):
    A, B, C, D = abcd[:, 0, 0], abcd[:, 0, 1], abcd[:, 1, 0], abcd[:, 1, 1]
    return (A * zl + B) / (C * zl + D)

def zout(abcd, zs=Z0):
    A, B, C, D = abcd[:, 0, 0], abcd[:, 0, 1], abcd[:, 1, 0], abcd[:, 1, 1]
    return (D * zs + B) / (C * zs + A)

def efficiency(abcd, zl=Z0):
    """Power delivered to zl / power entering port 1 (dissipative loss only)."""
    A, B, C, D = abcd[:, 0, 0], abcd[:, 0, 1], abcd[:, 1, 0], abcd[:, 1, 1]
    v1 = A * zl + B; i1 = C * zl + D          # for I2 = 1 A into the load
    return np.real(zl) / np.real(v1 * np.conj(i1))

def transz(abcd, zl=Z0):
    """V_load / I_in  (transimpedance from a current source at port 1)."""
    C, D = abcd[:, 1, 0], abcd[:, 1, 1]
    return zl / (C * zl + D)

def abcd2s(abcd, z0=Z0):
    A, B, C, D = abcd[:, 0, 0], abcd[:, 0, 1], abcd[:, 1, 0], abcd[:, 1, 1]
    den = A + B / z0 + C * z0 + D
    s = np.zeros_like(abcd)
    s[:, 0, 0] = (A + B / z0 - C * z0 - D) / den
    s[:, 0, 1] = 2 * (A * D - B * C) / den
    s[:, 1, 0] = 2 / den
    s[:, 1, 1] = (-A + B / z0 - C * z0 + D) / den
    return s

def db(x):
    return 20 * np.log10(np.abs(x))

def gamma(z, zref):
    return (z - np.conj(zref)) / (z + zref)

# --------------------------------------------------------------------------
# Device large-signal load model (Cripps load-line) -- parameters are FITTED
# to vendor measurements in 01_backcalc.py, not taken from a device model.
# --------------------------------------------------------------------------
def cripps_factor(z_int, ropt):
    """P/Pmax for a load z_int at the current-generator plane.
    Current-limited: P = Pmax*R/Ropt ; voltage-limited: P = Pmax*Ropt*G."""
    r = np.real(z_int); g = np.real(1 / z_int)
    return np.minimum(r / ropt, ropt * g)

def soft_factor(z_int, ropt, n=4.0):
    """Smoothed version of cripps_factor (real devices have a soft knee and do
    not show the sharp ridge of the ideal construction).  n -> infinity gives
    the ideal (hard) load-line construction."""
    r = np.real(z_int) / ropt; g = np.real(1 / z_int) * ropt
    return (r ** (-n) + g ** (-n)) ** (-1.0 / n) * 2 ** (1.0 / n)

def zint(zl_pin, f, ls, cout=0.0):
    """Pin-plane load -> intrinsic plane through series ls then shunt cout."""
    w = 2 * np.pi * np.asarray(f, float)
    z = zl_pin + 1j * w * ls
    return 1 / (1 / z + 1j * w * cout)

# --------------------------------------------------------------------------
# Vendor measured data (transcribed from the vendor PDFs, 25 C unless noted)
# --------------------------------------------------------------------------
VHF_F = np.array([146, 148, 150, 152, 154, 156, 158, 160, 162, 164, 166]) * 1e6
VHF_OP1DB = np.array([37.2, 37.1, 37.0, 36.9, 36.8, 36.4, 36.2, 36.0, 35.8, 35.6, 35.4])
VHF_PAE = np.array([57.7, 58.5, 59.3, 60.2, 61.2, 58.5, 58.0, 57.2, 55.9, 54.0, 51.3])
VHF_GAIN = np.array([35.9, 36.2, 36.3, 36.6, 36.7, 36.8, 36.8, 36.9, 36.8, 36.5, 36.3])
VHF_OP1DB_M40 = np.array([37.8, 37.7, 37.5, 37.2, 37.0, 36.8, 36.6, 36.4, 36.2, 36.0, 35.8])
VHF_OP1DB_85 = np.array([36.6, 36.4, 36.4, 36.3, 36.2, 36.0, 35.9, 35.7, 35.5, 35.4, 35.2])
VHF_PAE_85 = np.array([54.4, 54.0, 55.5, 55.9, 56.3, 55.4, 55.7, 54.6, 53.0, 52.0, 49.1])
VHF_PSAT_ENDS = (37.3, 35.7)          # quoted at 146 / 166 MHz
VHF_S11 = {146e6: -8.77, 150e6: -9.77, 166e6: -15.1}      # 146-166 tune
VHF_S22 = {146e6: -4.93, 150e6: -6.34, 166e6: -6.53}
M156_F = np.array([156, 159, 162]) * 1e6                  # 156-162 tune
M156_OP1DB = np.array([36.5, 36.2, 35.9]); M156_PAE = np.array([59.7, 58.9, 57.2])
M156_GAIN = np.array([38.2, 37.8, 37.5])
M156_S11 = {156e6: -17.87, 159e6: -18.73, 162e6: -19.65}
M156_S22 = {156e6: -8.24, 159e6: -8.42, 162e6: -7.89}
UHF_F = np.array([420, 440, 460, 480, 500, 520]) * 1e6    # EVB222 420-520 tune
UHF_PSAT = np.array([34.8, 36.1, 36.9, 36.9, 36.0, 35.1])  # at Pin = +5 dBm
UHF_EFF = np.array([45.6, 54.3, 62.4, 61.0, 46.7, 39.4])
UHF_OP1DB = np.array([33.6, 35.1, 36.3, 36.1, 35.2, 34.2])
DS_F = np.array([450, 455, 460, 465, 470]) * 1e6          # datasheet 450-470 tune
DS_OP1DB = np.array([37.9, 38.05, 38.0, 37.7, 37.3])       # read from the 25 C curve
DS_PAE = np.array([61.6, 62.9, 61.8, 58.2, 53.7])

# --------------------------------------------------------------------------
# Vendor EVB part models (typical data-sheet Q / SRF values)
# --------------------------------------------------------------------------
def gjm(C, esl=0.4e-9):         # Murata GJM/GRM C0G 0402, ESR ~0.08 ohm @150 MHz
    return Cap(C, esr0=0.08, esl=esl)

LQW18_12N = Ind(12e-9, 55, 150e6, 3.0e9, 0.07, "LQW18AN12NG80")
LQW18_2N2 = Ind(2.2e-9, 70, 460e6, 10e9, 0.02, "LQW18AN2N2C80")
LQW18_2N7 = Ind(2.7e-9, 70, 460e6, 9e9, 0.02, "LQW18AN2N7C80")
PFL_220 = Ind(220e-9, 15, 150e6, 600e6, 0.03, "PFL2510-221MEC")   # ferrite, low Q
SQ0908_23 = Ind(23e-9, 110, 460e6, 2.6e9, 0.004, "0908SQ-23N")

MIL = 25.4e-6
EVB_ER_EFF = 2.66      # 50-ohm microstrip on the vendor EVB (16 mil, er 3.38 per the vendor ADS guide)

def evb_tl(f, mil):
    return tline(f, 50.0, mil * MIL, EVB_ER_EFF)

def vendor_out(f, c_sh, feed, l_ser, c_sh2, c_blk=100e-12, traces=True, lvia=0.25e-9):
    """Vendor EVB output network, device pads -> 50 ohm connector, with the trace
    lengths the vendor uses in the ADS model of this same EVB
    (pad -80mil- M12 -60mil- M12A -30mil- M14 feed -30mil- M18 -85mil- M19/M20 -200mil- M23 -200mil-).
    traces=False drops the lines (sensitivity check)."""
    f = np.atleast_1d(np.asarray(f, float))
    t = (lambda mil: evb_tl(f, mil)) if traces else (lambda mil: _eye(len(f)))
    sh = lambda c: shunt(Ser(gjm(c), Lpar(lvia)).z(f))
    m = t(80) @ sh(c_sh[0]) @ t(60)
    for c in c_sh[1:]:
        m = m @ sh(c)
    m = m @ t(30) @ shunt(Ser(feed, Cap(1e-9, 0.1), Lpar(lvia)).z(f)) @ t(30) @ series(l_ser.z(f)) @ t(85)
    for c in c_sh2:
        m = m @ sh(c)
    return m @ t(200) @ series(gjm(c_blk).z(f)) @ t(200)

def vendor_vhf_out(f, **kw):
    return vendor_out(f, [180e-12, 180e-12], PFL_220, LQW18_12N, [82e-12], **kw)

def vendor_uhf_wide_out(f, **kw):       # EVB222 420-520
    return vendor_out(f, [33e-12, 3.0e-12], SQ0908_23, LQW18_2N7, [20e-12], **kw)

def vendor_ds_out(f, **kw):             # datasheet 450-470
    return vendor_out(f, [33e-12, 2.0e-12], SQ0908_23, LQW18_2N2, [27e-12, 1.8e-12], **kw)
