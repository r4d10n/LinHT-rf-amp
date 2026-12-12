#!/usr/bin/env python3
"""Step 9 - thermal budget for the mechanical phase.

Inputs: predicted output power / network loss per frequency (step 4), device-plane
efficiency inferred from the vendor PAE table (PAE de-embedded by the vendor
network loss), datasheet theta_JC (stage 1: 80 C/W, stage 2: 20 C/W), Tj max 190 C,
package-base operating limit 85 C.
"""
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from network import *

ENS = load_fit()["ensemble"]
FT = np.array([136, 140, 144, 146, 148, 155, 162, 168, 174]) * 1e6
VCC = 5.0
# device-plane efficiency from vendor data: PAE(connector) / network efficiency
eta_dev_vendor = VHF_PAE / 100 / efficiency(vendor_vhf_out(VHF_F))
print("vendor 146-166 MHz tune, 25 C: PAE at connector %s %%" % np.round(VHF_PAE, 1))
print("  -> efficiency referred to the device pads: %s %%  (load moves from the max-power point at 146 towards the max-efficiency point at 154)" % np.round(100 * eta_dev_vendor, 1))
ETA_TYP, ETA_CONS = 0.65, 0.60        # at the max-power load (146 MHz anchor: 64.7 %); conservative value for the thermal design (covers 85 C: -3 points)
m = out_abcd(FT); eff = efficiency(m)
p_conn = np.median([p_pred(m, FT, d) for d in ENS.values()], axis=0); p_conn_w = 10 ** (p_conn / 10) / 1e3
p_pad_w = p_conn_w / eff
I_STAGE1 = 0.12                       # A, stage-1 collector current under drive (62 mA quiescent; assumption, bench item)
print("\n f[MHz] Pout[W] Ppads[W] | eta=65 %: Pdc[W] Icc[A] die[W] passives[W] total heat[W] | eta=60 %: Pdc Icc die total")
rows = []
for i, f0 in enumerate(FT):
    r = []
    for eta in (ETA_TYP, ETA_CONS):
        pdc = p_pad_w[i] / eta; die = pdc - p_pad_w[i]; pas = p_pad_w[i] - p_conn_w[i]
        r += [pdc, pdc / VCC, die, pas, die + pas]
    rows.append(r)
    print(f"  {f0/1e6:4.0f}  {p_conn_w[i]:5.2f}   {p_pad_w[i]:5.2f}  |        {r[0]:5.2f}  {r[1]:5.2f}  {r[2]:5.2f}   {r[3]:5.2f}       {r[4]:5.2f}       |       {r[5]:5.2f} {r[6]:5.2f} {r[7]:5.2f} {r[9]:5.2f}")
rows = np.array(rows)
DIE = rows[:, 7].max(); PAS = rows[:, 3].max(); TOT = DIE + PAS
P1 = I_STAGE1 * VCC * 0.8; P2 = DIE - P1
print(f"\nthermal design point (worst frequency, eta 60 %): die {DIE:.2f} W (stage 2 ~{P2:.2f} W, stage 1 ~{P1:.2f} W), matching/filter parts {PAS:.2f} W, total {TOT:.2f} W while transmitting")
print(f"  quiescent (enabled, no RF): {0.248*VCC:.2f} W ; mismatch 2:1 can raise die dissipation by ~25 % (current-limited phase angles)")
dT2 = P2 * 20; dT1 = P1 * 80
print(f"  junction rise above package base: stage 2 {dT2:.0f} C (20 C/W), stage 1 {dT1:.0f} C (80 C/W)")
for tj in (190, 160):
    print(f"  package base allowed for Tj <= {tj} C: {tj - max(dT1, dT2):.0f} C" + ("  (but the datasheet operating limit for the base is 85 C -> 85 C governs)" if tj - max(dT1, dT2) > 85 else ""))
TB = 85.0

# ---- PCB path: thermal vias under the exposed pad
def via_r(drill, plating, length, k=385.0, solder_fill=False):
    a = np.pi * (drill - plating) * plating * 1e-6        # m^2 copper barrel
    g = k * a / (length * 1e-3)
    if solder_fill:
        g += 55.0 * np.pi * ((drill - 2 * plating) / 2) ** 2 * 1e-6 / (length * 1e-3)
    return 1 / g
print("\n=== thermal resistance of the via array under the 1.7 x 1.7 mm exposed pad (barrel conduction only) ===")
for n, drill, t, fill in ((9, 0.30, 1.0, False), (9, 0.30, 1.0, True), (9, 0.30, 0.8, True), (9, 0.30, 0.6, True), (16, 0.20, 0.8, True)):
    r = via_r(drill, 0.020, t, solder_fill=fill) / n
    print(f"  {n} x {drill} mm, board {t} mm, 20 um plating, {'solder-filled' if fill else 'empty'}: {r:5.1f} C/W -> {r*DIE:4.0f} C drop at {DIE:.1f} W")
# parallel path: radial spreading in the top copper (EP is tied to the GND/NC pins) to a ring of ground vias
import math
r_spread = math.log(3.0 / 1.2) / (2 * math.pi * 385 * 35e-6)
for t in (1.0, 0.8):
    ring = via_r(0.30, 0.020, t) / 16; par = 1 / (1 / (via_r(0.30, 0.020, t, solder_fill=True) / 9) + 1 / (r_spread + ring))
    print(f"  with a ring of 16 extra 0.3 mm ground vias within 3 mm (top-copper spreading {r_spread:.1f} C/W + ring {ring:.1f} C/W) in parallel, board {t} mm: {par:.1f} C/W")
print("  plus lateral spreading into the ground pours through the GND/NC pins and ~0.5 C/W for a 10x10 mm gap pad (0.5 mm, 3 W/mK): 1.7 C/W")

# ---- budget: T_base = T_amb + D*P_tot*R_sa + P_die*R_board   (board path has no thermal mass -> full TX power;
#      heat sink / enclosure averages over the duty cycle; device disabled in RX)
print(f"\n=== required heat-sink (PCB bottom / enclosure -> ambient) thermal resistance for package base <= {TB:.0f} C ===")
print("  R_board = pad-to-heatsink resistance of the PCB + interface (see above).  TX periods assumed short vs the sink time constant.")
print("  ambient  duty   " + "   ".join(f"R_board={rb:4.1f}" for rb in (4.0, 6.0, 8.0, 10.0)))
for ta in (40, 50):
    for duty in (1.0, 0.5, 0.33):
        line = []
        for rb in (4.0, 6.0, 8.0, 10.0):
            rsa = (TB - ta - DIE * rb) / (duty * TOT)
            line.append(f"{rsa:6.1f} C/W" if rsa > 0 else "   n/a    ")
        print(f"   {ta} C   {int(duty*100):3d} %   " + "   ".join(line))
print("  n/a = not achievable with that board path: the drop across the PCB alone exceeds the budget.")
print(f"  If the 85 C base limit is relaxed to the Tj <= 160 C criterion (base <= {160-max(dT1,dT2):.0f} C) add {(160-max(dT1,dT2)-TB)/TOT:.1f} C/W to the 100 % duty figures.")

fig, ax = plt.subplots(1, 2, figsize=(12, 4.3))
ax[0].plot(FT / 1e6, rows[:, 2], "o-", label="die, eta 65 %"); ax[0].plot(FT / 1e6, rows[:, 7], "o-", label="die, eta 60 % (design)"); ax[0].plot(FT / 1e6, rows[:, 3], "s-", label="match + filter parts")
ax[0].set_xlabel("MHz"); ax[0].set_ylabel("W"); ax[0].legend(); ax[0].grid(alpha=.3); ax[0].set_title("Predicted dissipation at saturated output")
po = np.linspace(0.5, 5.6, 30)      # back-off: class-B-like, efficiency ~ sqrt(P/Psat)
for eta in (ETA_TYP, ETA_CONS):
    pp = po / eff.min(); ax[1].plot(po, pp / (eta * np.sqrt(pp / pp.max())) - pp + 0.248 * VCC * 0.3, label=f"die dissipation, eta_sat {int(eta*100)} %")
ax[1].set_xlabel("output power at connector [W]"); ax[1].set_ylabel("W"); ax[1].grid(alpha=.3); ax[1].legend(); ax[1].set_title("Die dissipation vs output power (class-B back-off estimate)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "09_thermal.png"), dpi=110)
print("wrote out/09_thermal.png")
