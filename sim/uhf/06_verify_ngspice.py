#!/usr/bin/env python3
"""Independent check of the final output network (match + LPF): the ABCD
cascade used everywhere else vs an ngspice AC analysis of a separately written
netlist (lossy LTRA lines, per-frequency ESR).  Compares the impedance at the
pins and the pin->load transimpedance at f0 and harmonics."""
import numpy as np, subprocess, tempfile, os, shutil, sys
import rfmodels as rf, design as D

if not shutil.which("ngspice"):
    sys.exit("ngspice not found")
lp = D.load_lpf(); O = D.OUT
EEFF = 2.95; Z0 = 50.0


def cap(n1, n2, name, c, fam, mount, f):
    p = rf.CAPFAM[fam]; esr = p["rm"] * np.sqrt(f / 1e9) + p["tand"] / (2 * np.pi * f * c)
    return (f"R{name} {n1} {name}a {esr:.6g}\nL{name} {name}a {name}b {p['esl']+mount:.6g}\nC{name} {name}b {n2} {c:.6g}\n")


def ind(n1, n2, name, l, fam, srf, f, q=None):
    p = rf.INDFAM[fam]; q0 = q or p["q"]; f0 = p["fq"]
    r = 2 * np.pi * f0 * l / q0 * np.sqrt(f / f0); cp = 1 / ((2 * np.pi * srf) ** 2 * l)
    return f"R{name} {n1} {name}a {r:.6g}\nL{name} {name}a {n2} {l:.6g}\nC{name}p {n1} {n2} {cp:.6g}\n"


def line(n1, n2, name, mm, f):
    lpm = Z0 * np.sqrt(EEFF) / rf.C0; cpm = np.sqrt(EEFF) / (Z0 * rf.C0)
    alpha = 0.004 * np.sqrt(f / 1e9) / 8.686 * 1e3            # Np/m, same as rf.tl
    return (f"O{name} {n1} 0 {n2} 0 m{name}\n.model m{name} ltra(r={2*Z0*alpha:.6g} l={lpm:.6g} c={cpm:.6g} len={mm*1e-3:.6g})\n")


def netlist(f):
    n = "* LinHT UHF output network, single frequency\n.options rshunt=1e12\nI1 0 pin AC 1\n"
    n += line("pin", "n1", "t1", O["d_pin_c1"], f)
    n += cap("n1", "0", "c10", O["c1"][0], "GJM15", 0.1e-9, f)
    n += line("n1", "n2", "t2", O["d_c1_feed"], f)
    n += ind("n2", "nf", "l2", O["lfeed"], "0908SQ", 2.6e9, f) + cap("nf", "0", "cf", 50e-9, "X7R", 0.1e-9, f)
    n += line("n2", "n3", "t3", O["d_feed_l"], f)
    for i, l in enumerate(O["lser"]):
        n += ind("n3", "n4", f"l3{i}", l * O["lser_k"], "LQW18AN_80", 9e9, f, q=60)
    n += line("n4", "n5", "t4", O["d_l_c2"], f)
    for i, c in enumerate(O["c2"]):
        n += cap("n5", "0", f"c12{i}", c, "GQM18", 0.1e-9, f)
    n += f"Cstray5 n5 0 {2*D.STRAY:.6g}\n"
    n += line("n5", "n6", "t5", O["d_c2_blk"], f)
    n += cap("n6", "n7", "c15", O["cblk"], "GQM18", 0.0, f)
    for node, key in (("n7", "ca"), ("n8", "cb"), ("n9", "cc")):
        n += cap(node, "0", key, lp[key], "GQM18", 0.1e-9, f) + f"Cs{key} {node} 0 {D.STRAY:.6g}\n"
    for a, b, lk, ck in (("n7", "n8", "l1", "cp1"), ("n8", "n9", "l2", "cp2")):
        n += ind(a, b, "f" + lk, lp[lk], lp[lk + "fam"], lp[lk + "srf"], f) + cap(a, b, "f" + ck, lp[ck], "GQM18", 0.0, f)
    n += ind("n9", "0", "l7", D.L_ESD, "LQW18AN_00", D.L_ESD_SRF, f)
    n += line("n9", "n10", "t6", 3.0, f)
    n += f"Rload n10 0 50\n.ac lin 1 {f:.6g} {f:.6g}\n.print ac vr(pin) vi(pin) vr(n10) vi(n10)\n.end\n"
    return n


def run(f):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "n.cir"); open(p, "w").write(netlist(f))
        o = subprocess.run(["ngspice", "-b", p], capture_output=True, text=True).stdout
    v = []
    for ln in o.splitlines():
        t = ln.split()
        if len(t) == 4 and t[0] == "0":
            v += [float(x) for x in t[2:]]
    if len(v) == 4:
        return complex(v[0], v[1]), complex(v[2], v[3])
    raise RuntimeError("ngspice output not parsed:\n" + o[-2000:])


fl = np.array([420, 435, 450, 870, 1305, 1740, 2175]) * 1e6
m = D.full_out(fl)
za = rf.zin(m); zta = 1 / (m[:, 1, 0] + m[:, 1, 1] / 50)
print(" f MHz | Zin(pin) ABCD        | Zin(pin) ngspice     | |Zt| dB ABCD / ngspice | diff")
worst = 0; rows = []
for k, f in enumerate(fl):
    zs, vt = run(f)
    dz = abs(zs - za[k]) / abs(za[k]); dt = 20 * np.log10(abs(vt) / abs(zta[k]))
    worst = max(worst, dz)
    rows.append(dict(f=f / 1e6, z_abcd=za[k], z_spice=zs, zt_abcd_db=20 * np.log10(abs(zta[k])), zt_spice_db=20 * np.log10(abs(vt))))
    print(f" {f/1e6:5.0f} | {za[k].real:8.4f}{za[k].imag:+9.4f}j | {zs.real:8.4f}{zs.imag:+9.4f}j | {20*np.log10(abs(zta[k])):7.2f} / {20*np.log10(abs(vt)):7.2f} | dZ {100*dz:.2f} %  dZt {dt:+.3f} dB")
print(f"worst relative Zin difference {100*worst:.2f} %")
rf.save_json("ngspice_check.json", dict(rows=rows, worst_rel=worst))
open(os.path.join(rf.OUT, "output_network_435MHz.cir"), "w").write(netlist(435e6))
