"""Final UHF design definition (single source of truth for all scripts).
Values here must match hw/uhf/design_spec.yaml."""
import numpy as np
import rfmodels as rf

# ---------------- output match (pin 9/10 -> 50 ohm plane) --------------------
OUT = dict(
    c1=[39e-12],                   # C10 : GJM15 0402 at the pins (C11 = DNP tuning site opposite side)
    lfeed=23e-9,                   # L2  : Coilcraft 0908SQ-23N
    lser=[5.6e-9, 5.6e-9],         # L3, L4 : 2 x LQW18AN5N6G80 in parallel (2.8 nH nominal)
    c2=[18e-12, 8.2e-12],          # C12, C13 : GQM18 0603 250 V (C14 = DNP tuning site)
    cblk=100e-12,                  # C15 : GQM18 100 pF DC block
    # layout distances in mm (package edge = reference plane)
    # model lengths; d_pin_c1 = physical 0.6 mm + 0.9 mm reference-plane offset found in
    # the EVB calibration (02_sparam_validation.py); d_l_c2 = EVB M18->M19 equivalent
    d_pin_c1=1.5, d_c1_feed=1.0, d_feed_l=1.2, d_l_c2=2.16, d_c2_blk=1.5,
    lser_k=0.95,                   # effective/nominal L of the series inductor pair (EVB calibration gave 0.9)
)
# ---------------- harmonic low-pass filter (50 ohm -> 50 ohm) ----------------
LPF = dict(ca=None, l1=None, cp1=None, cb=None, l2=None, cp2=None, cc=None)  # filled by 03 (see lpf.json)
L_ESD, L_ESD_SRF = 100e-9, 1.3e9   # L8: shunt 100 nH at the antenna port (DC ground / ESD); part of the LPF
STRAY = 0.15e-12        # pad/trace stray C at each LPF node (ground cut-out under L pads assumed)


def par(zs):
    return 1 / sum(1 / z for z in zs)


def out_match(f, d=None, k_esr=1.0, k_q=1.0, mount=0.1e-9, z0=50.0, eeff=2.95,
              tol=None, names=False):
    """pin -> 50 ohm plane (after DC block). tol: dict of multiplicative factors."""
    d = dict(OUT if d is None else d); t = tol or {}
    g = lambda k: t.get(k, 1.0)
    nb = []
    nb.append(("TL pin-C1", rf.tl(f, d["d_pin_c1"] * g("d"), z0, eeff)))
    zc1 = [rf.z_cap(f, c * g(f"c1_{i}"), "GJM15", mount, k_esr) for i, c in enumerate(d["c1"])]
    nb.append(("C1 (C10)", rf.sh(par(zc1))))
    nb.append(("TL", rf.tl(f, d["d_c1_feed"] * g("d"), z0, eeff)))
    nb.append(("Lfeed (L2)", rf.sh(rf.z_ind(f, d["lfeed"] * g("lfeed"), "0908SQ", 2.6e9, k_q)
                                 + rf.z_cap(f, 50e-9, "X7R", mount) / 1.0)))   # cold end: 2 x 100 nF
    nb.append(("TL", rf.tl(f, d["d_feed_l"] * g("d"), z0, eeff)))
    zl = [rf.z_ind(f, l * d["lser_k"] * g("lser_k") * g(f"lser_{i}"), "LQW18AN_80", 9e9, k_q, q=60) for i, l in enumerate(d["lser"])]
    nb.append(("Lser (L3||L4)", rf.ser(par(zl) + 1j * 2 * np.pi * f * t.get("lser_extra", 0.0))))
    nb.append(("TL", rf.tl(f, d["d_l_c2"] * g("d"), z0, eeff)))
    zc2 = [rf.z_cap(f, c * g(f"c2_{i}"), "GQM18", mount, k_esr) for i, c in enumerate(d["c2"])]
    nb.append(("C2 (C12||C13)", rf.sh(par(zc2 + [1 / (1j * 2 * np.pi * f * (2 * STRAY * g("stray")))]))))
    nb.append(("TL", rf.tl(f, d["d_c2_blk"] * g("d"), z0, eeff)))
    nb.append(("Cblk (C15)", rf.ser(rf.z_cap(f, d["cblk"], "GQM18", 0.0, k_esr))))
    if names:
        return [n for n, _ in nb], [b for _, b in nb]
    return rf.cascade([b for _, b in nb])


def lpf(f, p, k_esr=1.0, k_q=1.0, mount=0.1e-9, tol=None, names=False, stray=STRAY):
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
          ("Lesd (L8)", rf.sh(rf.z_ind(f, L_ESD, "LQW18AN_00", L_ESD_SRF))),
          ("TL to conn", rf.tl(f, 3.0))]
    if names:
        return [n for n, _ in nb], [b for _, b in nb]
    return rf.cascade([b for _, b in nb])


def load_lpf():
    import json, os
    with open(os.path.join(rf.OUT, "lpf.json")) as fh:
        return json.load(fh)


# ---------------- input network / pad / VCC1 (interstage) -------------------
IN = dict(c1=10e-12, lsh=8.2e-9, c2=100e-12, pad_db=2.0, rstab=None)
VCC1 = dict(l=15e-9, rl=2.2, cdec=100e-9, cdec2=None, rser=0.0)   # L1, R4 (series damping), C3


def pad_pi(f, db):
    """50-ohm pi attenuator ABCD (ideal resistors)."""
    if not db:
        return rf.ser(np.zeros(len(f), complex))
    k = 10 ** (db / 20)
    rsh = 50 * (k + 1) / (k - 1); rse = 50 * (k * k - 1) / (2 * k)
    o = np.ones(len(f), complex)
    return rf.sh(rsh * o) @ rf.ser(rse * o) @ rf.sh(rsh * o)


def pad_values(db):
    k = 10 ** (db / 20)
    return 50 * (k + 1) / (k - 1), 50 * (k * k - 1) / (2 * k)


def in_net(f, d=None, tol=None):
    """SMA -> 2 mm line -> pi pad -> C1 -> shunt L (|| Rstab) -> C2 -> pin 3/4.
    Lengths next to the device replicate the vendor EVB / ADS model."""
    import sdev
    d = dict(IN if d is None else d); t = tol or {}
    g = lambda k: t.get(k, 1.0)
    zsh = rf.z_ind(f, d["lsh"] * g("lsh"), "LQW15AN", 6e9) + 1j * 2 * np.pi * f * 0.2e-9
    if d.get("rstab"):
        zsh = 1 / (1 / zsh + 1 / d["rstab"])
    return rf.cascade([rf.tl(f, 2.0), pad_pi(f, d["pad_db"]), rf.tl(f, 1.0),
                       rf.ser(rf.z_cap(f, d["c1"] * g("cin1"), "GJM15", 0.0)), rf.tl(f, 50 * sdev.MIL, 50, sdev.EVB_EEFF),
                       rf.sh(zsh), rf.tl(f, 50 * sdev.MIL, 50, sdev.EVB_EEFF),
                       rf.ser(rf.z_cap(f, d["c2"] * g("cin2"), "GRM15", 0.0)), rf.tl(f, 120 * sdev.MIL * g("din"), 50, sdev.EVB_EEFF)])


def z_rail(f, lrail=3e-9):
    """Impedance of the 5 V rail at the L2 cold node of the new design:
    2 x 100 nF 0402 + 2 x 22 uF 0805 (derated to ~9 uF each at 5 V)."""
    y = (2 / rf.z_cap(f, 100e-9, "X7R", 0.2e-9)
         + 2 / (rf.z_cap(f, 9e-6, "X7R", 0.5e-9) + 0.003))
    return 1 / y


def z_vcc1(f, d=None, **over):
    import sdev
    d = dict(VCC1 if d is None else d); d.update(over)
    return sdev.z_vcc1(f, l=d["l"], fam="LQW15AN", cdec=d["cdec"], cdec2=d.get("cdec2"), rser=d["rser"], rl=d.get("rl", 0.0),
                       d1=d.get("d1", 60 * sdev.MIL), d2=d.get("d2", 90 * sdev.MIL), d3=d.get("d3", 4.0),
                       z_rail=d.get("zrail", z_rail(f)))


def full_out(f, tol=None):
    """pin -> connector: output match + low-pass filter."""
    return out_match(f, tol=tol) @ lpf(f, load_lpf(), tol=tol)
