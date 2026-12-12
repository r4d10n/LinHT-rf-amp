"""Shared RF models for the LinHT GRF5604 UHF redesign.

Everything here is a *passive* model: lumped parts with ESR/ESL/SRF, short
transmission lines, ABCD cascades.  No device S-parameters are used anywhere
(they are not available); the device is represented only by the inferred
large-signal load model fitted in 01_vendor_backcalc.py.
"""
import numpy as np, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
C0 = 299792458.0

# ----------------------------------------------------------------- part models
# Capacitor families: metal (electrode+termination) loss referred to 1 GHz
# (scales with sqrt(f)), dielectric tan-delta, body ESL.  Typical values taken
# from Murata SimSurfing-class data for these families; treated as +-30 % in
# the Monte-Carlo.  "mount" inductance (pad + GND via) is added separately.
CAPFAM = {
    "GJM15": dict(rm=0.12, tand=2e-4, esl=0.30e-9),   # 0402 high-Q C0G 50 V
    "GRM15": dict(rm=0.22, tand=5e-4, esl=0.30e-9),   # 0402 std C0G
    "GQM18": dict(rm=0.075, tand=1.5e-4, esl=0.42e-9),  # 0603 high-Q C0G 250 V
    "X7R":   dict(rm=0.05, tand=2.5e-2, esl=0.35e-9),  # class-2 decoupling
}
# Inductor families: Q at reference frequency (skin-effect sqrt(f) scaling),
# and SRF (sets the parallel capacitance).
INDFAM = {
    "0908SQ": dict(q=120, fq=400e6),     # Coilcraft square air core
    "0806SQ": dict(q=95,  fq=400e6),
    "LQW18AN_80": dict(q=55, fq=435e6),  # Murata 0603 wirewound high-current
    "LQW18AN_00": dict(q=45, fq=435e6),
    "LQG15HS": dict(q=28, fq=435e6),     # Murata 0402 multilayer
    "LQW15AN": dict(q=45, fq=435e6),     # Murata 0402 wirewound
    "0402HP": dict(q=50, fq=435e6),      # Coilcraft 0402 ceramic wirewound
}


def z_cap(f, c, fam="GJM15", mount=0.15e-9, k_esr=1.0):
    p = CAPFAM[fam]
    w = 2 * np.pi * f
    esr = k_esr * (p["rm"] * np.sqrt(f / 1e9) + p["tand"] / (w * c))
    return esr + 1j * w * (p["esl"] + mount) + 1 / (1j * w * c)


def z_ind(f, l, fam="0908SQ", srf=None, k_q=1.0, q=None, fq=None):
    p = INDFAM[fam]
    q0 = (q or p["q"]) * k_q
    f0 = fq or p["fq"]
    w = 2 * np.pi * f
    r = 2 * np.pi * f0 * l / q0 * np.sqrt(f / f0)
    z = r + 1j * w * l
    if srf:
        cp = 1 / ((2 * np.pi * srf) ** 2 * l)
        z = 1 / (1 / z + 1j * w * cp)
    return z


# ----------------------------------------------------------------- ABCD blocks
def _eye(n):
    m = np.zeros((n, 2, 2), complex); m[:, 0, 0] = 1; m[:, 1, 1] = 1
    return m


def ser(z):
    m = _eye(len(z)); m[:, 0, 1] = z
    return m


def sh(z):
    m = _eye(len(z)); m[:, 1, 0] = 1 / z
    return m


def tl(f, length_mm, z0=50.0, eeff=3.0, loss_db_per_mm_1g=0.004):
    """Short microstrip/GCPW section as an RLC line: all loss is conductor loss
    (series R ~ sqrt(f)), 0.004 dB/mm @1 GHz when matched.  (At the 2-ohm
    impedance level near the pins the series R matters ~2x more than a
    'matched-loss' model would say; ngspice LTRA cross-check agrees.)"""
    w = 2 * np.pi * f
    lpm = z0 * np.sqrt(eeff) / C0; cpm = np.sqrt(eeff) / (z0 * C0)
    alpha = loss_db_per_mm_1g * np.sqrt(f / 1e9) / 8.686 * 1e3
    rpm = 2 * z0 * alpha
    zc = np.sqrt((rpm + 1j * w * lpm) / (1j * w * cpm))
    g = np.sqrt((rpm + 1j * w * lpm) * (1j * w * cpm)) * length_mm * 1e-3
    m = np.zeros((len(f), 2, 2), complex)
    m[:, 0, 0] = np.cosh(g); m[:, 0, 1] = zc * np.sinh(g)
    m[:, 1, 0] = np.sinh(g) / zc; m[:, 1, 1] = np.cosh(g)
    return m


def cascade(blocks):
    m = blocks[0]
    for b in blocks[1:]:
        m = m @ b
    return m


def zin(m, zl=50.0):
    return (m[:, 0, 0] * zl + m[:, 0, 1]) / (m[:, 1, 0] * zl + m[:, 1, 1])


def eff(m, zl=50.0):
    """Power delivered to zl / power entering port 1 (dissipative efficiency)."""
    v1 = m[:, 0, 0] + m[:, 0, 1] / zl
    i1 = m[:, 1, 0] + m[:, 1, 1] / zl
    return np.real(1 / np.conj(zl)) / np.real(v1 * np.conj(i1))


def s21(m, z0=50.0):
    a, b, c, d = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    return 2 / (a + b / z0 + c * z0 + d)


def s11(m, z0=50.0):
    a, b, c, d = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    return (a + b / z0 - c * z0 - d) / (a + b / z0 + c * z0 + d)


def loss_breakdown(names, blocks, zl=50.0, p_in=1.0):
    """Per-block dissipation (fraction of input power) and V/I at each node.
    blocks ordered source->load. Returns list of (name, frac, |V_in|, |I_in|)
    normalised to p_in watts entering block 0 (rms values)."""
    n = len(blocks)
    # start from load: V=1, I=1/zl
    v = np.ones(blocks[0].shape[0], complex); i = v / zl
    vs = [v]; is_ = [i]
    for b in reversed(blocks):
        v, i = b[:, 0, 0] * v + b[:, 0, 1] * i, b[:, 1, 0] * v + b[:, 1, 1] * i
        vs.append(v); is_.append(i)
    vs = vs[::-1]; is_ = is_[::-1]
    p = [np.real(a * np.conj(b)) for a, b in zip(vs, is_)]
    scale = np.sqrt(p_in / p[0])
    out = []
    for k in range(n):
        out.append((names[k], (p[k] - p[k + 1]) / p[0], np.abs(vs[k]) * scale,
                    np.abs(is_[k]) * scale, np.abs(vs[k + 1]) * scale, np.abs(is_[k + 1]) * scale))
    return out, p[-1] / p[0]


def gamma(z, z0=50.0):
    return (z - z0) / (z + z0)


# ----------------------------------------------------- inferred device model
def cripps_prel(zpin, f, ropt, ls):
    """Relative output power (<=1) of a load-line limited device whose die sees
    zpin + j*w*ls (ls = inferred series inductance between die and the pin
    reference plane).  Classic Cripps load-line argument:
      |Y| >= Gopt : current limited,  P/Popt = G*Gopt/|Y|^2
      |Y| <  Gopt : voltage limited,  P/Popt = G/Gopt
    """
    y = 1 / (zpin + 1j * 2 * np.pi * f * ls)
    g = np.real(y); go = 1 / ropt
    return np.where(np.abs(y) >= go, g * go / np.abs(y) ** 2, g / go)


def load_fit():
    with open(os.path.join(OUT, "device_fit.json")) as fh:
        return json.load(fh)


def save_json(name, obj):
    def conv(o):
        if isinstance(o, (np.floating, np.integer)): return float(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, complex): return [o.real, o.imag]
        raise TypeError(type(o))
    with open(os.path.join(OUT, name), "w") as fh:
        json.dump(obj, fh, indent=1, default=conv)


# ------------------------------------------------- output network builders
def out_net_vendor(f, c1a, c1b, lser, c2a, c2b=None, *, lfeed=23e-9, cblk=100e-12,
                   d1=1.5, d2=1.52, d3=0.76, d4=0.76, d5=2.16, d6=2.54, d7=5.08, lser_k=0.9,
                   c1fam="GRM15", c2fam="GJM15", lfam="LQW18AN_80", lsrf=9e9,
                   z0=50.0, eeff=2.95, mount=0.1e-9, k_esr=1.0, k_q=1.0,
                   names=False):
    """Vendor EVB / existing-board style output network, pin -> 50 ohm.
    d1 pin->C1a, d2 C1a->C1b, d3 C1b->feed, d4 feed->Lser, d5 Lser->C2a,
    d6 C2a->C2b, d7 ->DC block.  Defaults = trace lengths of the vendor's own
    ADS model of the EVB (3Port_ADS_Sim_Guide_5604.pdf: 80/60/30/30/85/100/200
    mil), then calibrated against the vendor's measured S22 of three tunes
    using the real device S3P (02_sparam_validation.py): pin->C1 1.5 mm, cap
    ESL 0.4 nH total, effective series L = 0.9 x nominal (lser_k)."""
    nb = []
    def add(n, b): nb.append((n, b))
    add("TL pin-C1", tl(f, d1, z0, eeff))
    add("C1a", sh(z_cap(f, c1a, c1fam, mount, k_esr)))
    add("TL", tl(f, d2, z0, eeff))
    if c1b: add("C1b", sh(z_cap(f, c1b, "GJM15", mount, k_esr)))
    add("TL", tl(f, d3, z0, eeff))
    add("Lfeed", sh(z_ind(f, lfeed, "0908SQ", 2.6e9, k_q) + z_cap(f, 1e-9, "GRM15", mount)))
    add("TL", tl(f, d4, z0, eeff))
    add("Lser", ser(z_ind(f, lser * lser_k, lfam, lsrf, k_q)))
    add("TL", tl(f, d5, z0, eeff))
    add("C2a", sh(z_cap(f, c2a, c2fam, mount, k_esr)))
    add("TL", tl(f, d6, z0, eeff))
    if c2b: add("C2b", sh(z_cap(f, c2b, "GJM15", mount, k_esr)))
    add("TL", tl(f, d7, z0, eeff))
    add("Cblk", ser(z_cap(f, cblk, "GRM15", 0.0, k_esr)))
    if names:
        return [n for n, _ in nb], [b for _, b in nb]
    return cascade([b for _, b in nb])


VENDOR_TUNES = {
    # name: kwargs for out_net_vendor + measured data (connector-referenced)
    "450-470 (DS)": dict(net=dict(c1a=33e-12, c1b=2.0e-12, lser=2.2e-9, c2a=27e-12, c2b=1.8e-12),
                         f=[450, 455, 460, 465, 470], p=[37.9, 38.05, 38.0, 37.7, 37.3], kind="OP1dB (25C, DS p.10)"),
    "420-470 nominal": dict(net=dict(c1a=33e-12, c1b=3.0e-12, lser=2.4e-9, c2a=27e-12, c2b=None, d5=2.9),  # 27 pF sits further out than M19 (photo); 2.9 mm fits measured S22
                            f=[420, 430, 440, 450, 460, 470], p=[36.88, 37.41, 37.72, 37.74, 37.27, 36.44],
                            pae=[54.3, 59.1, 62.6, 62.7, 55.6, 46.6], kind="Psat @ Pin=5 dBm"),
    "420-520 (EVB222)": dict(net=dict(c1a=33e-12, c1b=3.0e-12, lser=2.7e-9, c2a=20e-12, c2b=None),
                             f=[420, 440, 460, 480, 500, 520], p=[34.8, 36.1, 36.9, 36.9, 36.0, 35.1],
                             pae=[45.6, 54.3, 62.4, 61.0, 46.7, 39.4], kind="Psat @ Pin=5 dBm"),
}
# Existing LinHT board (distances from the KiCad PCB): C9 1.2 mm from package
# edge, C10 +1.0, L2 pad +2.1, L3 pad +2.3, C11 +1.2 after L3, C12 +1.0, C8 +1.4
EXISTING = dict(c1a=33e-12, c1b=6.8e-12, lser=2.4e-9, c2a=27e-12, c2b=3.0e-12,
                d1=1.5 + 0.6, d2=1.0, d3=2.1, d4=2.3, d5=2.16, d6=1.0, d7=1.4, c1fam="GJM15")
# (LinHT C9 sits 0.6 mm further from the pads than the EVB's M12; L3->C11 pad spacing as EVB M18->M19)

# LFCN-490+ typical data (Mini-Circuits datasheet rev N / view data, 25 C)
LFCN490 = dict(f=[1, 50, 100, 490, 545, 650, 670, 700, 730, 750, 765, 780, 790, 800, 810, 880, 895, 1050, 1345, 1485, 1720, 2065, 2500, 3000],
               il=[0.05, 0.18, 0.25, 0.82, 1.04, 2.45, 3.19, 5.34, 10.24, 15.54, 20.47, 26.27, 30.75, 35.89, 41.27, 48.37, 51.96, 39.38, 52.31, 67.14, 57.46, 66.75, 54.57, 47.60],
               il100c=[0.08, 0.21, 0.29, 0.96, 1.23, 2.91, 3.81, 6.43, 12.07, 17.78, 23.0, 29.11, 33.83, 38.94, 42.83, 49.73, 51.46, 39.49, 53.37, 65.29, 57.39, 65.92, 54.19, 45.88])


def lfcn_il(f_hz, hot=False):
    return np.interp(np.asarray(f_hz) / 1e6, LFCN490["f"], LFCN490["il100c" if hot else "il"])
