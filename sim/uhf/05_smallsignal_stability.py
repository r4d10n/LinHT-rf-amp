#!/usr/bin/env python3
"""Small-signal design with the vendor's measured 3-port S-parameters:
gain / match / isolation of the complete new circuit and a full stability
analysis (mu, mu', K 10 MHz - 2 GHz; supply sweep; VCC1-network variations;
worst case over source / load VSWR; stabilisation options).

Data stop at 2 GHz: nothing here verifies stability above 2 GHz."""
import numpy as np, matplotlib, itertools
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rfmodels as rf, sdev, design as D

f = sdev.freqs()
db = lambda x: 20 * np.log10(np.abs(x) + 1e-15)
out = {}


def chain(vcc="5p0", ind=None, vkw=None, tol=None, with_lpf=True, a_out=None):
    a_in = D.in_net(f, ind)
    if a_out is None:
        a_out = D.full_out(f, tol) if with_lpf else D.out_match(f, tol=tol)
    zv = D.z_vcc1(f, **(vkw or {}))
    s, s2 = sdev.embed(f, a_in, a_out, zv, vcc)
    return s, s2


def summ(s, lo=10e6, hi=2000e6):
    mu, mup, k = sdev.mu_factors(s)
    m = (f >= lo) & (f <= hi)
    return dict(mu_min=float(mu[m].min()), f_mu=float(f[m][mu[m].argmin()] / 1e6), mup_min=float(mup[m].min()),
                f_mup=float(f[m][mup[m].argmin()] / 1e6), k_min=float(k[m].min()))


def at(s, fl=(420, 430, 435, 440, 450)):
    i = [np.argmin(abs(f - x * 1e6)) for x in fl]
    return dict(f=list(fl), s11=db(s[i, 0, 0]), s21=db(s[i, 1, 0]), s12=db(s[i, 0, 1]), s22=db(s[i, 1, 1]))


# ----------------------------------------------------------------- nominal
s, s2 = chain()
a = at(s); sm = summ(s)
print("NEW DESIGN, complete circuit (pad %.0f dB, input %s, VCC1 %s)" % (D.IN["pad_db"], D.IN, D.VCC1))
for k in ("s11", "s21", "s12", "s22"):
    print(f"   {k.upper()} dB @420/430/435/440/450: {np.round(a[k], 2)}")
band = (f >= 420e6) & (f <= 450e6)
print(f"   gain flatness 420-450: {db(s[band,1,0]).max()-db(s[band,1,0]).min():.2f} dB ; 430-440: "
      f"{db(s[(f>=430e6)&(f<=440e6),1,0]).max()-db(s[(f>=430e6)&(f<=440e6),1,0]).min():.2f} dB")
print("   stability 10-2000 MHz:", sm)
out["nominal"] = dict(at=a, stab=sm)
dsm = summ(s2)
print("   bare device (port 2 terminated by VCC1 network, 50-ohm ports):", dsm)
mu_d, mup_d, _ = sdev.mu_factors(s2)
unst = f[(mu_d < 1)]
print(f"   -> bare device is only conditionally stable from {unst.min()/1e6:.0f} to {unst.max()/1e6:.0f} MHz (min mu {mu_d.min():.2f})")
out["bare_device"] = dict(stab=dsm, cond_band=[float(unst.min() / 1e6), float(unst.max() / 1e6)])

# small-signal output impedance vs the load-pull target
zo = 50 * (1 + s2[:, 1, 1]) / (1 - s2[:, 1, 1])
zL = rf.zin(D.full_out(f))
i435 = np.argmin(abs(f - 435e6))
print(f"   small-signal Zout(435) = {zo[i435]:.2f} -> conjugate-match load {np.conj(zo[i435]):.2f};"
      f" designed (power) load = {zL[i435]:.2f}  => small-signal S22 is intentionally mediocre")
y = 1 / zo[i435]
out["zout_435"] = zo[i435]; out["zload_435"] = zL[i435]
out["zout_parallel"] = dict(rp=float(1 / y.real), cp_pf=float(y.imag / (2 * np.pi * 435e6) * 1e12))
print(f"   Zout parallel equivalent at 435 MHz: {1/y.real:.2f} ohm || {y.imag/(2*np.pi*435e6)*1e12:.0f} pF (small-signal)")

# ----------------------------------------------------------------- options
print("\nStabilisation / input options (complete circuit, 5.0 V):")
opts = {
    "vendor-style: no pad, 10p/10n/33p, VCC1 20n/0R": (dict(c1=10e-12, lsh=10e-9, c2=33e-12, pad_db=0, rstab=None), dict(l=20e-9, rl=0.0, cdec2=None)),
    "new input, no pad": (dict(D.IN, pad_db=0), None),
    "new input + 2 dB pad (SELECTED)": (None, None),
    "new input + 3 dB pad": (dict(D.IN, pad_db=3.0), None),
    "new input, no pad, 330R across shunt L": (dict(D.IN, pad_db=0, rstab=330.0), None),
    "new input + 2 dB pad, VCC1 20n/0R (vendor)": (None, dict(l=20e-9, rl=0.0)),
    "new input + 2 dB pad, VCC1 20n/4.7R": (None, dict(l=20e-9, rl=4.7)),
    "new input + 2 dB pad, VCC1 33n/0R (vendor linear)": (None, dict(l=33e-9, rl=0.0)),
}
out["options"] = {}
for name, (ind, vkw) in opts.items():
    so, _ = chain(ind=ind, vkw=vkw)
    q = summ(so); a_ = at(so, (420, 435, 450))
    q30 = summ(so, 30e6, 2000e6)
    print(f"  {name:50s} S21 {np.round(a_['s21'],1)} S11 {np.round(a_['s11'],1)} mu_min {q['mu_min']:.3f}@{q['f_mu']:.0f} "
          f"mu'_min {q['mup_min']:.3f}@{q['f_mup']:.0f}  (30M-2G: mu {q30['mu_min']:.2f}@{q30['f_mu']:.0f}, mu' {q30['mup_min']:.2f}@{q30['f_mup']:.0f})")
    out["options"][name] = dict(stab=q, stab30=q30, at=a_)

# ----------------------------------------------------------------- supply sweep
print("\nSupply sweep (complete circuit):")
out["vcc"] = {}
fig, ax = plt.subplots(2, 2, figsize=(13, 9))
for v in sdev.VCCS:
    sv, s2v = chain(vcc=v)
    q = summ(sv); a_ = at(sv, (435,))
    print(f"   Vcc {v.replace('p','.')} V: S21(435) {a_['s21'][0]:.2f} dB  mu_min {q['mu_min']:.3f}@{q['f_mu']:.0f} MHz  mu'_min {q['mup_min']:.3f}@{q['f_mup']:.0f}  K_min {q['k_min']:.2f}")
    out["vcc"][v] = dict(stab=q, s21_435=float(a_["s21"][0]))
    mu, mup, _ = sdev.mu_factors(sv)
    ax[1, 0].semilogy(f / 1e6, mu, lw=.8, label=f"{v.replace('p','.')} V")
    ax[1, 1].semilogy(f / 1e6, mup, lw=.8, label=f"{v.replace('p','.')} V")
for a_ in ax[1]:
    a_.axhline(1, color="r", lw=.8); a_.set_xscale("log"); a_.set_xlim(10, 2000); a_.set_ylim(0.9, 300); a_.grid(alpha=.3, which="both"); a_.set_xlabel("MHz"); a_.legend(fontsize=6, ncol=2)
ax[1, 0].set_title("mu (source side) complete circuit vs Vcc"); ax[1, 1].set_title("mu' (load side) complete circuit vs Vcc")
for key, ij in (("S11", (0, 0)), ("S21", (1, 0)), ("S22", (1, 1)), ("S12", (0, 1))):
    ax[0, 0].plot(f / 1e6, db(s[:, ij[0], ij[1]]), label=key)
ax[0, 0].set_xlim(10, 2000); ax[0, 0].set_ylim(-100, 45); ax[0, 0].grid(alpha=.3); ax[0, 0].legend(); ax[0, 0].set_title("New design, complete circuit, 5 V (dB)"); ax[0, 0].set_xlabel("MHz")
z = (f >= 380e6) & (f <= 500e6)
ax[0, 1].plot(f[z] / 1e6, db(s[z, 1, 0]), label="S21"); ax[0, 1].set_ylabel("S21 dB"); ax[0, 1].grid(alpha=.3)
t = ax[0, 1].twinx(); t.plot(f[z] / 1e6, db(s[z, 0, 0]), "C1", label="S11"); t.plot(f[z] / 1e6, db(s[z, 1, 1]), "C2", label="S22"); t.set_ylim(-30, 0); t.set_ylabel("S11, S22 dB")
ax[0, 1].axvspan(430, 440, color="g", alpha=.1); ax[0, 1].axvspan(420, 450, color="g", alpha=.05); ax[0, 1].set_title("In-band (S21 left; S11 orange, S22 green right)"); ax[0, 1].set_xlabel("MHz")
fig.tight_layout(); fig.savefig(rf.OUT + "/05_smallsignal_stability.png", dpi=110)

# ----------------------------------------------------------------- VCC1 network variations
print("\nVCC1 / bias-feed network variations (complete circuit, all 8 supply files):")
var = {"nominal": {}, "L1 -10%": dict(l=13.5e-9), "L1 +10%": dict(l=16.5e-9), "R4 = 0": dict(rl=0.0), "feed traces x2": dict(d1=120 * sdev.MIL, d2=180 * sdev.MIL),
       "no 100 pF": dict(cdec2=None), "Cdec 10 nF": dict(cdec=10e-9), "Cdec 1 uF": dict(cdec=1e-6), "VCC1 = vendor 20n/0R": dict(l=20e-9, rl=0.0), "rail = 10 nH to ideal supply (no bulk caps)": dict(zrail=1j * 2 * np.pi * f * 10e-9 + 0.05),
       "rail open (supply lead unplugged)": dict(zrail=np.full(len(f), 1e6 + 0j)), "rail trace 20 mm": dict(d3=20.0)}
out["vcc1_var"] = {}
for name, kw in var.items():
    worst = (9, 0, 9, 0)
    for v in sdev.VCCS:
        q = summ(chain(vcc=v, vkw=kw)[0])
        if min(q["mu_min"], q["mup_min"]) < min(worst[0], worst[2]):
            worst = (q["mu_min"], q["f_mu"], q["mup_min"], q["f_mup"], v)
    print(f"   {name:45s} worst mu {worst[0]:.3f}@{worst[1]:.0f} MHz, mu' {worst[2]:.3f}@{worst[3]:.0f} MHz (Vcc file {worst[4]})")
    out["vcc1_var"][name] = worst

# ----------------------------------------------------------------- source / load VSWR
print("\nWorst case over source / load VSWR at the connectors (|Gamma| <= rho, all phases), 5 V:")
ph = np.exp(1j * np.linspace(0, 2 * np.pi, 73))
s11, s12, s21, s22 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
out["vswr"] = {}
for vswr in (2, 3.5, 6, 10, 1e6):
    rho = (vswr - 1) / (vswr + 1)
    gl = rho * ph[None, :]
    gin = s11[:, None] + s12[:, None] * s21[:, None] * gl / (1 - s22[:, None] * gl)
    gout = s22[:, None] + s12[:, None] * s21[:, None] * gl / (1 - s11[:, None] * gl)
    print(f"   VSWR {vswr if vswr<1e5 else 'inf':>4}: max|Gamma_in| = {abs(gin).max():.3f} @ {f[abs(gin).max(1).argmax()]/1e6:.0f} MHz ; "
          f"max|Gamma_out| = {abs(gout).max():.3f} @ {f[abs(gout).max(1).argmax()]/1e6:.0f} MHz")
    out["vswr"][str(vswr)] = [float(abs(gin).max()), float(abs(gout).max())]

# Device-plane view: what load reflection does the output network + arbitrary antenna present at pins 9/10,
# and is it inside the device's stable region?  (load stability circle test on the reduced 2-port incl. input net)
a_in = D.in_net(f); zv = D.z_vcc1(f)
sd = sdev.a2s(a_in @ sdev.s2a(sdev.reduce2(sdev.device().s, (zv - 50) / (zv + 50))))
mu_dp, mup_dp, _ = sdev.mu_factors(sd)
print(f"\nDevice + input network + VCC1 (output pin left bare, 50-ohm ref): mu' min {mup_dp.min():.3f} @ {f[mup_dp.argmin()]/1e6:.0f} MHz, "
      f"mu min {mu_dp.min():.3f} @ {f[mu_dp.argmin()]/1e6:.0f} MHz")
bad = f[mup_dp < 1]
if len(bad):
    print(f"   load-side conditional band at the pin: {bad.min()/1e6:.0f}-{bad.max()/1e6:.0f} MHz -> check Gamma_in over all antenna loads there")
    m = D.full_out(f)
    A, B, C, Dd = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    worst = 0
    for rho in (1.0,):
        gl = rho * ph[None, :]; zl = 50 * (1 + gl) / (1 - gl + 1e-12)
        zp = (A[:, None] * zl + B[:, None]) / (C[:, None] * zl + Dd[:, None])
        gp = (zp - 50) / (zp + 50)
        gin = sd[:, 0, 0][:, None] + sd[:, 0, 1][:, None] * sd[:, 1, 0][:, None] * gp / (1 - sd[:, 1, 1][:, None] * gp)
        worst = abs(gin).max(1)
    print(f"   max |Gamma_in| at the input connector over ALL passive antenna loads (|Gamma|=1 any phase): {worst.max():.4f} @ {f[worst.argmax()]/1e6:.0f} MHz")
    out["gin_max_all_loads"] = float(worst.max())
out["device_plane"] = dict(mup_min=float(mup_dp.min()), f=float(f[mup_dp.argmin()] / 1e6))

# ----------------------------------------------------------------- per-port return ratio at the device pins
# The 2-port mu above cannot see a marginal *internal* loop.  Here: reflection looking into each device
# pin with the two other pins terminated by the real networks, times the reflection of the network on
# that pin.  |G_dev| < 1 at a pin => no passive network on that pin can make it oscillate.
print("\nPer-pin analysis (device-plane), worst case over the 8 supply files and antenna loads (matched + |Gamma|=1, 12 phases):")
g = lambda zz: (zz - 50) / (zz + 50)
m_out = D.full_out(f)
ant = [0j] + list(np.exp(1j * np.linspace(0, 2 * np.pi, 13)[:-1]))


def pin_analysis(vkw, ind=None, label=""):
    a_in = D.in_net(f, ind)
    zs = sdev.z_back(a_in); zv = D.z_vcc1(f, **vkw)
    res = {}
    for k, pn in enumerate(("RF_IN pins 3/4", "VCC1 pin 13", "RF_OUT pins 9/10")):
        worst = dict(gdev=0, prod=0, ret=9)
        for v in sdev.VCCS:
            S = sdev.device(v).s
            for ga in (ant if k != 2 else [0j]):
                zl = rf.zin(m_out, 50 * (1 + ga) / (1 - ga + 1e-9))
                gam = [g(zs), g(zv), g(zl)]
                gd = sdev.port_gamma(S, k, gam); pr = gd * gam[k]
                if abs(gd).max() > worst["gdev"]:
                    worst.update(gdev=float(abs(gd).max()), f_gdev=float(f[abs(gd).argmax()] / 1e6), vcc=v,
                                 band=[float(f[abs(gd) > 1].min() / 1e6), float(f[abs(gd) > 1].max() / 1e6)] if (abs(gd) > 1).any() else None)
                worst["prod"] = max(worst["prod"], float(abs(pr).max()))
                if abs(1 - pr).min() < worst["ret"]:
                    worst.update(ret=float(abs(1 - pr).min()), f_ret=float(f[abs(1 - pr).argmin()] / 1e6))
        res[pn] = worst
        print(f"   {label:28s} {pn:17s} max|G_dev| {worst['gdev']:.3f} @ {worst['f_gdev']:.0f} MHz (Vcc {worst['vcc']}), |G_dev|>1 band {worst['band']},"
              f" max|G_dev*G_net| {worst['prod']:.3f}, min|1-G_dev*G_net| {worst['ret']:.3f} @ {worst['f_ret']:.0f} MHz")
    return res


out["pins"] = {}
for label, vkw in (("VCC1 20 nH / 0R (vendor)", dict(l=20e-9, rl=0.0)), ("VCC1 33 nH / 0R (linear)", dict(l=33e-9, rl=0.0)),
                   ("VCC1 20 nH / 4.7R", dict(l=20e-9, rl=4.7)), ("VCC1 15 nH / 0R", dict(l=15e-9, rl=0.0)),
                   ("VCC1 33 nH / 6.8R (linear opt.)", dict(l=33e-9, rl=6.8)), ("VCC1 15 nH / 2.2R (SELECTED)", {}), ("SELECTED, L1 +10 %", dict(l=16.5e-9)), ("SELECTED, R4 -20 %", dict(rl=1.76))):
    out["pins"][label] = pin_analysis(vkw, label=label)

# stability of the existing board for reference
se, _ = sdev.embed(f, sdev.in_net_vendor(f), rf.out_net_vendor(f, **rf.EXISTING), sdev.z_vcc1(f))
out["existing"] = dict(at=at(se), stab=summ(se))
print("\nExisting LinHT board (no LFCN model):", {k: np.round(v, 1) for k, v in at(se).items()}, summ(se))
rf.save_json("smallsignal.json", out)
