#!/usr/bin/env python3
"""Thermal budget for the mechanical phase and the predicted-performance
table.  Electrical inputs: vendor datasheet Icc/PAE/Tj curves (460 MHz tune),
vendor 420-470 tune Psat/PAE table, and the passive-loss model of this repo."""
import numpy as np, json, os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf

J = lambda n: json.load(open(os.path.join(rf.OUT, n)))
od = J("output_design.json"); ss = J("smallsignal.json"); mc = J("montecarlo.json")
out = {}

# ---- vendor data (read from datasheet p.10 Icc-vs-Pout plot, 25 C, 460 MHz tune; +-3 % reading error)
PO = np.array([26, 28, 30, 32, 34, 35, 36, 37, 38, 38.5]); ICC = np.array([0.56, 0.70, 0.86, 1.04, 1.30, 1.45, 1.62, 1.82, 2.05, 2.15])
ETA_EVB = 10 ** (-0.53 / 10)       # vendor EVB output network efficiency in our model (0.5 dB)
loss_new_db = od["loss NEW match"]["total_db"] + od["loss NEW LPF"]["total_db"]
ETA_NEW = 10 ** (-loss_new_db / 10)
THJC2, THJC1 = 20.0, 80.0          # datasheet, stage 2 / stage 1
print(f"Passive loss pin->connector: vendor EVB (model) 0.53 dB, new design {loss_new_db:.2f} dB")
print("\nDissipation vs output power (device on the vendor load line, 5 V, CW):")
print("  Pout@EVB dBm | Icc A | Pdc W | P_die_out W | device diss W | Tj-Tbase stage2 (20 K/W) | DS Tj plot (85 C base)")
TJPLOT = {30: 139.7, 32: 143.2, 34: 140.6, 35: 136.3, 36: 135.0, 37: 135.8}
rows = []
for p, i in zip(PO, ICC):
    pdc = 5 * i; pdie = 10 ** (p / 10) / 1e3 / ETA_EVB; dis = pdc - pdie
    s1 = 0.3                        # stage-1 share ~ 60 mA x 5 V
    tj = (dis - s1) * THJC2
    rows.append((p, i, pdc, pdie, dis))
    ds = f"{TJPLOT[int(p)]-85:.0f} K" if p in TJPLOT else "-"
    print(f"  {p:5.1f}        | {i:.2f}  | {pdc:5.2f} | {pdie:5.2f}       | {dis:5.2f}         | {tj:5.0f} K                     | {ds}")
rows = np.array(rows)
PD_MAX = float(rows[:, 4].max()); PD_SAT = float(rows[-2, 4])
print(f"  -> worst-case device dissipation {PD_MAX:.1f} W (backed off ~34-35 dBm), {PD_SAT:.1f} W at 38 dBm; "
      f"the datasheet Tj plot implies less (~2.9 W x 20 K/W) -> the 20 K/W / Icc reading is conservative by ~20 %")
# operating point of the new design (anchored on the vendor 420-470 tune)
pv = dict(zip([420, 430, 440, 450], rf.VENDOR_TUNES["420-470 nominal"]["p"][:4])); pae = dict(zip([420, 430, 440, 450], rf.VENDOR_TUNES["420-470 nominal"]["pae"][:4]))
pred = od["prediction"]["NEW match + LPF"]; pred_old = od["prediction"]["existing LinHT match"]
print("\nPredicted performance, new design (PREDICTED, not measured):")
print("  f MHz | Pout conn dBm (W) model / conservative | Icc A | Pdc W | PAE % | device diss W | passive diss W | compressed gain dB (incl 2 dB pad)")
perf = {}
for k, f in enumerate([420, 430, 440, 450]):
    pevb = 10 ** (pv[f] / 10) / 1e3; pdc = (pevb - 0.0032) / (pae[f] / 100); icc = pdc / 5
    pm, pc = pred["model"][k], pred["conservative"][k]
    wm, wc = 10 ** (pm / 10) / 1e3, 10 ** (pc / 10) / 1e3
    pdie = wc / ETA_NEW; ddev = pdc - pdie; dpas = pdie - wc
    perf[f] = dict(p_model_dbm=pm, p_cons_dbm=pc, w_model=wm, w_cons=wc, icc=icc, pdc=pdc, pae_cons=100 * (wc - 0.005) / pdc, pae_model=100 * (wm - 0.005) / pdc,
                   diss_dev=ddev, diss_passive=dpas, p_existing_dbm=pred_old["model"][k])
    print(f"  {f}   | {pm:.2f} ({wm:.2f}) / {pc:.2f} ({wc:.2f})            | {icc:.2f}  | {pdc:.2f} | {100*(wc-0.005)/pdc:.0f}-{100*(wm-0.005)/pdc:.0f} | {ddev:.2f}          | {dpas:.2f}"
          f"           | {pc-7.0:.1f}")
out["perf"] = perf
P_TOT_SAT = max(v["pdc"] - v["w_cons"] for v in perf.values())
P_DEV_SAT = max(v["diss_dev"] for v in perf.values())
P_PASS = max(v["diss_passive"] for v in perf.values())
P_DEV_WC = 3.6      # worst case (backed-off drive / mismatch), from the table above (max of DS curve), rounded
P_TOT_WC = P_DEV_WC + 0.7
print(f"\nDesign dissipation numbers: at saturation total {P_TOT_SAT:.1f} W (device {P_DEV_SAT:.1f} W + passives/traces {P_PASS:.1f} W); "
      f"worst case (drive backed off to ~34 dBm or mismatched load) device {P_DEV_WC} W, total {P_TOT_WC:.1f} W")
out["diss"] = dict(p_tot_sat=P_TOT_SAT, p_dev_sat=P_DEV_SAT, p_passive=P_PASS, p_dev_wc=P_DEV_WC, p_tot_wc=P_TOT_WC)

# ---- via array
def via_theta(n, drill, plating, length, k_cu=390.0, fill_k=0.0):
    a = np.pi * ((drill / 2) ** 2 - (drill / 2 - plating) ** 2) * 1e-6
    g = k_cu * a / (length * 1e-3)
    if fill_k:
        g += fill_k * np.pi * ((drill / 2 - plating) ** 2) * 1e-6 / (length * 1e-3)
    return 1 / (n * g)
print("\nThermal-via array under the 1.7 x 1.7 mm EP (copper barrels only, no credit for plane spreading):")
vias = {}
for label, (n, d, t, L, fk) in {
        "existing: 9 x 0.3 mm, 0.98 mm board, 20 um plating": (9, 0.3, 0.020, 0.98, 0),
        "9 x 0.3 mm, 1.0 mm, 25 um, solder filled": (9, 0.3, 0.025, 1.0, 55),
        "16 x 0.2 mm (0.45 pitch), 1.0 mm, 25 um": (16, 0.2, 0.025, 1.0, 0),
        "16 x 0.25 mm, 0.8 mm board, 25 um, solder filled": (16, 0.25, 0.025, 0.8, 55),
        "16 x 0.25 mm, 0.8 mm, copper-filled (VIPPO)": (16, 0.25, 0.025, 0.8, 250),
        "16 x 0.25 mm, 1.6 mm board, 25 um": (16, 0.25, 0.025, 1.6, 0)}.items():
    th = via_theta(n, d, t, L, fill_k=fk); vias[label] = th
    print(f"   {label:52s} theta = {th:5.1f} K/W  -> dT at {P_DEV_WC} W = {th*P_DEV_WC:4.0f} K")
out["vias"] = vias
print("   Plane spreading (2 x 35 um inner planes + bottom pour, heat leaving through a TIM over >= 10 x 10 mm) roughly halves these;"
      " design value used below: theta(base->heatsink face incl. TIM) = 6 K/W (target) and 10 K/W (existing-style array)")

# ---- required heatsink
print("\nRequired heatsink-to-ambient thermal resistance theta_sa (K/W).  Tj = Tamb + D*Ptot*theta_sa + Pdev*theta_bs + Pdev2*20 K/W")
print("  (junction..board path sees the PEAK power: TX bursts of >10 s are long versus the ms..s time constants of die and PCB;")
print("   the heatsink sees the duty-cycle AVERAGE power provided its time constant (minutes) is long versus the TX/RX cycle)")
req = {}
for tbs in (6.0, 10.0):
    for tb_max, lab in ((85.0, "T_base <= 85 C (datasheet operating limit, Tj ~ 150 C)"), (100.0, "T_base <= 100 C (Tj ~ 170 C, 20 K below the 190 C MTTF limit)")):
        print(f"  theta_bs = {tbs:.0f} K/W, {lab}")
        for ta in (40, 50):
            line = []
            for duty in (1.0, 0.5, 0.33):
                head = tb_max - P_DEV_WC * tbs - ta
                th = head / (duty * P_TOT_WC)
                req[f"tbs{tbs:.0f}_tb{tb_max:.0f}_ta{ta}_d{int(duty*100)}"] = th
                line.append(f"duty {int(duty*100):3d} %: {'%.1f' % th if th > 0 else 'NOT FEASIBLE'}")
            print(f"     Tamb {ta} C: " + " | ".join(line) + f"   (allowed heatsink-face temperature {tb_max - P_DEV_WC*tbs:.0f} C)")
out["theta_sa_req"] = req
tj = lambda ta, duty, tsa, tbs: ta + duty * P_TOT_WC * tsa + P_DEV_WC * tbs + (P_DEV_WC - 0.3) * THJC2
print(f"  example: 50 C ambient, 50 % duty, theta_sa 10 K/W, theta_bs 6 K/W -> Tbase {tj(50,.5,10,6)-(P_DEV_WC-0.3)*20:.0f} C, Tj {tj(50,.5,10,6):.0f} C")
print(f"  bare PCB only (no heatsink; ~60 K/W natural convection for a ~30 x 20 mm board): average dissipation limit at 25 C ambient "
      f"= {(85 - P_DEV_WC*6 - 25)/60:.2f} W -> duty <= {100*(85 - P_DEV_WC*6 - 25)/60/P_TOT_WC:.0f} % -> a heat path is mandatory")
for m_g, mat, cp in ((10, "aluminium", 0.90), (25, "aluminium", 0.90), (25, "copper", 0.385)):
    c = m_g * cp
    print(f"  heat capacity {m_g} g {mat}: {c:.1f} J/K -> {P_TOT_WC/c:.2f} K/s adiabatic at {P_TOT_WC:.1f} W; a 60 s transmission warms it by {60*P_TOT_WC/c:.0f} K")
out["heatcap"] = dict(al10=9.0, al25=22.5)
rf.save_json("thermal_performance.json", out)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
ax[0].plot(rows[:, 0], rows[:, 4], "o-", label="device dissipation (W)"); ax[0].plot(rows[:, 0], rows[:, 2], "s--", label="DC input (W)")
ax[0].set_xlabel("Pout at EVB connector (dBm)"); ax[0].grid(alpha=.3); ax[0].legend(); ax[0].set_title("Dissipation vs output power (vendor Icc curve, 5 V)")
tsa = np.linspace(0, 30, 100)
for duty in (1, .5, .33):
    ax[1].plot(tsa, [tj(50, duty, t, 6) for t in tsa], label=f"duty {int(duty*100)} %, 50 C amb, theta_bs 6 K/W")
ax[1].axhline(190, color="r"); ax[1].axhline(150, color="orange", ls="--"); ax[1].set_ylim(100, 260)
ax[1].set_xlabel("heatsink-to-ambient theta_sa (K/W)"); ax[1].set_ylabel("Tj stage 2 (C), worst-case dissipation"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=8)
ax[1].set_title("Junction temperature vs heatsink (red: 190 C limit)")
fig.tight_layout(); fig.savefig(rf.OUT + "/09_thermal.png", dpi=110)
