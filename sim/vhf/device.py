"""GRF5604 measured 3-port S-parameters (vendor, de-embedded to the device pads).

Port 1 = RF_IN (pins 3/4), port 2 = VCC1 (pin 13, stage-1 collector / interstage),
port 3 = RF_OUT/VCC2 (pins 9/10).  -25 dBm drive => SMALL-SIGNAL data only.
Files are referenced in place under ../device/ (never copied).
"""
import glob, os, sys
import numpy as np
from common import Z0, abcd2s, _eye

DEVDIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "device"))
VCC_TAGS = ["2p5", "3p0", "3p3", "3p6", "4p2", "4p6", "5p0", "5p5"]

def _path(tag):
    g = glob.glob(os.path.join(DEVDIR, f"GRF5604_DC2322_Vcc12_{tag}v_*.s3p"))
    if not g:
        sys.exit(f"ERROR: GRF5604 S-parameter file for Vcc={tag} not found in {DEVDIR}.\n"
                 "These vendor files (GRF5604_DC2322_Vcc12_<v>v_*.s3p) are required for the "
                 "small-signal scripts; obtain them from Guerrilla RF and place them in sim/device/.")
    return g[0]

_cache = {}
def load(tag="5p0"):
    """Returns (f[Hz], S[nf,3,3]) referenced to 50 ohm."""
    if tag not in _cache:
        import skrf as rf
        n = rf.Network(_path(tag))
        _cache[tag] = (n.f.copy(), n.s.copy())
    return _cache[tag]

def reduce2(S3, z2):
    """Terminate port 2 (VCC1) in impedance z2(f) -> 2-port S between RF_IN and RF_OUT."""
    g = (z2 - Z0) / (z2 + Z0)
    idx = [0, 2]
    S = np.zeros((S3.shape[0], 2, 2), complex)
    den = 1 - S3[:, 1, 1] * g
    for a, i in enumerate(idx):
        for b, j in enumerate(idx):
            S[:, a, b] = S3[:, i, j] + S3[:, i, 1] * g * S3[:, 1, j] / den
    return S

def s2abcd(S, z0=Z0):
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    m = np.zeros_like(S)
    m[:, 0, 0] = ((1 + s11) * (1 - s22) + s12 * s21) / (2 * s21)
    m[:, 0, 1] = z0 * ((1 + s11) * (1 + s22) - s12 * s21) / (2 * s21)
    m[:, 1, 0] = ((1 - s11) * (1 - s22) - s12 * s21) / (2 * s21) / z0
    m[:, 1, 1] = ((1 - s11) * (1 + s22) + s12 * s21) / (2 * s21)
    return m

def amp(S3, z2, abcd_in, abcd_out):
    """Complete amplifier 2-port S: source -> abcd_in -> device -> abcd_out -> load.
    abcd_in: port1 = connector, port2 = device pin.  abcd_out: port1 = device pin."""
    dev = s2abcd(reduce2(S3, z2))
    return abcd2s(abcd_in @ dev @ abcd_out)

def mu(S):
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    d = s11 * s22 - s12 * s21
    m1 = (1 - abs(s11) ** 2) / (abs(s22 - d * np.conj(s11)) + abs(s12 * s21))
    m2 = (1 - abs(s22) ** 2) / (abs(s11 - d * np.conj(s22)) + abs(s12 * s21))
    return m1, m2

def kfac(S):
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    d = s11 * s22 - s12 * s21
    return (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(d) ** 2) / (2 * abs(s12 * s21)), d

def gin(S, gl):
    return S[:, 0, 0] + S[:, 0, 1] * S[:, 1, 0] * gl / (1 - S[:, 1, 1] * gl)

def gout(S, gs):
    return S[:, 1, 1] + S[:, 0, 1] * S[:, 1, 0] * gs / (1 - S[:, 0, 0] * gs)
