#!/usr/bin/env python3
"""Step 3 - architecture trade study numbers.

(a) one wideband multi-section match with integrated harmonic traps (chosen)
(b) vendor-style single L-section tuned on 144-148 MHz, roll-off over 136-174
(c) band-switched single-section match (136-155 / 155-174)
(d) two devices combined
(e) broadband transmission-line transformer
All powers are PREDICTIONS from the load models inferred in step 1.
"""
import numpy as np
from scipy.optimize import minimize
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *

ENS = load_fit()["ensemble"]
fb = np.linspace(136e6, 174e6, 39)
worst = lambda m, f: np.min([p_pred(m, f, d) for d in ENS.values()], axis=0)     # most pessimistic model per frequency

# ---- Bode-Fano for the inferred load (series R-L seen from the pads, model H1)
d = ENS["H1_vhf_only"]; B = 38e6
print("=== Bode-Fano check (model H1: Ropt=%.2f ohm in series with Ls=%.2f nH) ===" % (d["ropt"], d["ls"] * 1e9))
print("  load Q at 155 MHz = %.2f ; best possible |Gamma| over 38 MHz = exp(-R/(2 L B)) = %.1e  -> no fundamental limit;"
      % (2 * np.pi * 155e6 * d["ls"] / d["ropt"], np.exp(-d["ropt"] / (2 * d["ls"] * B))))
print("  the practical limit is the 50:2 ohm transformation with few sections: single L-section Q = %.1f, two sections Q = %.1f each"
      % (np.sqrt(50 / d["ropt"] - 1), np.sqrt(np.sqrt(50 / d["ropt"]) - 1)))

# ---- single-section (vendor topology) on OUR board: C1 | feed | L | C2 | block
def single(f, c1, c2, L=12.1, extra=None):
    f = np.atleast_1d(f); sh = lambda p: shunt(p.z(f)); se = lambda p: series(p.z(f))
    m = cascade(tlow(f, 1.2), sh(shunt_c(c1 / 2)), sh(shunt_c(c1 / 2)), tlow(f, 1.2), sh(Ser(sq(27.3), c0g(1e-9), Lpar(.2e-9))),
                tlow(f, 1.0), se(sq(L)), t50(f, 1.0), sh(shunt_c(c2)))
    if extra is not None:      # PIN-switched extra shunt capacitor: (C, Rs)
        m = cascade(m, sh(Ser(shunt_c(extra[0]), Res(extra[1], cpar=0, esl=0))))
    return cascade(m, t50(f, 1.5), se(c0g(1e-9, esl=.6e-9)), t50(f, 3.0))

def tune(fc, extra_rs=None):
    fo = np.linspace(fc[0], fc[1], 7)
    cost = lambda x: -worst(single(fo, x[0] * 1e-12, x[1] * 1e-12), fo).min()
    best = min((minimize(cost, x0, method="Nelder-Mead") for x0 in ([300, 80], [400, 60], [250, 100])), key=lambda r: r.fun)
    return best.x

FILT = 0.35     # dB, insertion loss of the separate 7-pole LPF that options (b),(c) still need (typ. for Q~75 inductors)
xa = tune((144e6, 148e6)); m_b = single(fb, xa[0] * 1e-12, xa[1] * 1e-12)
p_b = worst(m_b, fb) - FILT
xl = tune((136e6, 155e6)); xh = tune((155e6, 174e6))
m_lo = single(fb, xl[0] * 1e-12, xl[1] * 1e-12); m_hi = single(fb, xh[0] * 1e-12, xh[1] * 1e-12)
p_c = np.where(fb <= 155e6, worst(m_lo, fb), worst(m_hi, fb)) - FILT - 0.10     # 0.10 dB: PIN on-resistance / off-capacitance loss
m_a = out_abcd(fb); p_a = worst(m_a, fb)
p_v = worst(vendor_vhf_out(fb), fb) - FILT
# single wideband L-section tuned for the whole band
xw = tune((136e6, 174e6)); p_w = worst(single(fb, xw[0] * 1e-12, xw[1] * 1e-12), fb) - FILT

def rng(p, lo=136e6, hi=174e6):
    k = (fb >= lo) & (fb <= hi); return p[k].min(), p[k].max()
print("\n=== predicted Psat at connector [dBm], most pessimistic load model, 25 C (min..max) ===")
print("                                               136-174 MHz        144-148 MHz    RF inductors  extra")
rows = [("(a) 2-section match + 2 traps (CHOSEN)", p_a, "4 (0908SQ)", "-"),
        ("(b) single section tuned 144-148 + LPF", p_b, "1 + 3 LPF", "separate LPF"),
        ("    single section tuned 136-174 + LPF", p_w, "1 + 3 LPF", "separate LPF"),
        ("    vendor 146-166 values + LPF", p_v, "1 + 3 LPF", "separate LPF"),
        ("(c) band-switched single section + LPF", p_c, "1 + 3 LPF", "2 PIN + bias, band-select line")]
for n, p, li, ex in rows:
    print(f"  {n:42s} {rng(p)[0]:5.2f} .. {rng(p)[1]:5.2f}    {rng(p,144e6,148e6)[0]:5.2f} .. {rng(p,144e6,148e6)[1]:5.2f}    {li:12s} {ex}")
print("  single-section values: 2 m tune C1=%.0f pF C2=%.0f pF | low band %.0f/%.0f | high band %.0f/%.0f (L = 0908SQ-12N)" % (*xa, *xl, *xh))

# ---- (d) two devices
comb = 0.35      # output combiner (lumped Wilkinson / quadrature hybrid at VHF) insertion loss, dB
pa = rng(p_a)
print("\n(d) two GRF5604 combined (each with network (a)), combiner loss %.2f dB:" % comb)
print("    saturated: %.1f .. %.1f dBm (%.1f..%.1f W); 5.0 W needs only %.1f dBm per device (%.1f dB back-off)"
      % (pa[0] + 3.01 - comb, pa[1] + 3.01 - comb, 10 ** ((pa[0] + 3.01 - comb) / 10) / 1e3, 10 ** ((pa[1] + 3.01 - comb) / 10) / 1e3,
         37.0 - 3.01 + comb, pa[0] - (37.0 - 3.01 + comb)))
print("    cost: 2x device, ~2x RF passives + splitter/combiner (4 more inductors), ~2x board area, Icc up to ~4.4 A at saturation;")
print("    benefit: >= 5 W with ~2.5 dB margin (covers 85 C derating 0.6 dB, unit spread, 2:1 antenna VSWR on a quadrature pair).")
# ---- (e) TLT
print("\n(e) 16:1 transmission-line transformer (50 -> 3.1 ohm): two cascaded 4:1 Guanella/Ruthroff sections on ferrite,")
print("    typ. 0.4-0.6 dB loss at 150 MHz and ~7x7x4 mm per core, needs 12.5/6 ohm line, still needs the pad-plane reactance")
print("    (C at the pads) and a separate harmonic filter -> more loss and volume than (a) for 24.5 % bandwidth; rejected.")

plt.figure(figsize=(9, 5))
for n, p, _, _ in rows:
    plt.plot(fb / 1e6, p, label=n.strip())
plt.axhline(37, color="r", lw=.8); plt.ylim(33.5, 38); plt.grid(alpha=.3); plt.legend(fontsize=8)
plt.xlabel("MHz"); plt.ylabel("predicted Psat at connector [dBm]"); plt.title("Architecture comparison (most pessimistic load model, 25 C)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "03_architecture.png"), dpi=110)
print("\nwrote out/03_architecture.png")
