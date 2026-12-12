"""Real-part models used in the VHF design (data-sheet values, see design report).

Q scaling: Q ~ sqrt(f) below SRF.  Coilcraft 0908SQ: Q typ 130 @ 400 MHz -> ~80 @ 150 MHz
(75 used).  Coilcraft 1812SMS: Q typ 120-135 / min 100 @ 150 MHz (0.85 x typ used).
"""
import numpy as np
from common import Ind, Cap, Res, Par, Ser, Lpar, tline

# Coilcraft 0908SQ square air core: L[nH] -> (SRF GHz, DCR mohm max, Irms A, pad pitch D mm, body length A mm)
SQ0908 = {8.1: (5.2, 6.0, 4.4, 1.12, 1.473), 12.1: (4.3, 7.0, 4.4, 1.45, 1.854), 16.6: (3.4, 8.0, 4.4, 1.83, 2.210),
          21.5: (3.7, 9.0, 4.4, 2.18, 2.565), 23.0: (2.6, 10.0, 4.4, 1.90, 2.235), 27.3: (3.2, 10.0, 4.4, 2.57, 2.972)}
SQ0908_MPN = {8.1: "0908SQ-8N1GLC", 12.1: "0908SQ-12NGLC", 16.6: "0908SQ-17NGLC", 21.5: "0908SQ-22NGLC",
              23.0: "0908SQ-23NJLC", 27.3: "0908SQ-27NJLC"}
SQ0908_LCSC = {8.1: "C20417057", 12.1: "C20417069", 16.6: "C5336158", 21.5: "C20417032", 23.0: "C5441443", 27.3: "C19191622"}
# Coilcraft 1812SMS midi-spring air core: L[nH] -> (SRF GHz min, DCR mohm, Irms A, Q typ @150 MHz)
SMS1812 = {22: (3.2, 4.2, 3.0, 135), 27: (2.7, 4.0, 3.5, 135), 33: (2.5, 4.8, 3.0, 130), 39: (2.1, 4.4, 3.0, 135),
           47: (2.1, 5.6, 3.0, 135), 56: (1.5, 6.2, 3.0, 125), 68: (1.5, 8.2, 2.5, 120), 82: (1.3, 9.4, 2.5, 120)}
SMS1812_LCSC = {22: "C19191677", 27: "C20417038", 39: "C22413193", 47: "C19191664", 56: "C20417004", 68: "C20417023"}

def sq(L, n=1, tol=0.02):
    srf, dcr, irms, _, _ = SQ0908[L]
    return Ind(L * 1e-9 / n, 75, 150e6, srf * 1e9, dcr * 1e-3 / n, f"{n}x0908SQ-{L}" if n > 1 else f"0908SQ-{L}", irms * n, tol)

def sms(L, tol=0.02):
    srf, dcr, irms, q = SMS1812[L]
    return Ind(L * 1e-9, 0.85 * q, 150e6, srf * 1e9, dcr * 1e-3, f"1812SMS-{L}N", irms, tol)

def c0g(C, tol=0.05, esr=0.08, esl=0.45e-9, size="0402"):
    """C0G/NP0 MLCC incl. mounting inductance.  ESR 0.08 ohm @150 MHz is typical for
    0402 C0G 10-200 pF (Murata GJM/GRM SimSurfing class values 0.05-0.10)."""
    return Cap(C, esr0=esr, esl=esl, name=f"{C*1e12:g}pF {size} C0G", tol=tol)

def shunt_c(C, tol=0.05, lvia=0.2e-9):
    """Shunt-mounted cap: part + ground-via inductance (two vias per pad assumed)."""
    return Ser(c0g(C, tol), Lpar(lvia))

# Our board: JLC 4-layer, 0.196 mm prepreg L1-L2 (er ~4.3).
ER_EFF = 3.3
def t50(f, mm):                      # 50 ohm (0.36 mm) microstrip
    return tline(f, 50.0, mm * 1e-3, ER_EFF, loss_db_per_m=2.0)
def tlow(f, mm):                     # 1.0 mm wide low-impedance trace (~25 ohm)
    return tline(f, 25.0, mm * 1e-3, 3.4, loss_db_per_m=1.5)
