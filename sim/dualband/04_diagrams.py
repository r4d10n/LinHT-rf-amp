#!/usr/bin/env python3
"""Explanatory diagrams for docs/dualband-study.md (no simulation)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "dualband")
INK, MUT, ACC, SWC, BG = "#1f2933", "#7b8794", "#0b6e99", "#c2410c", "#f5f7fa"

def wire(ax, x0, y0, x1, y1, c=INK, lw=1.6):
    ax.plot([x0, x1], [y0, y1], color=c, lw=lw, solid_capstyle="round")

def gnd(ax, x, y, c=INK):
    for i, w in enumerate((0.16, 0.10, 0.04)):
        wire(ax, x - w, y - i * 0.06, x + w, y - i * 0.06, c, 1.4)

def inductor(ax, x0, x1, y, label, c=INK):
    import numpy as np
    n = 4; w = (x1 - x0) / n
    for i in range(n):
        t = np.linspace(np.pi, 0, 30)
        ax.plot(x0 + w / 2 + i * w + w / 2 * np.cos(t), y + 0.16 * np.sin(t), color=c, lw=1.6)
    ax.text((x0 + x1) / 2, y + 0.30, label, ha="center", va="bottom", fontsize=9, color=c)

def cap(ax, x, y_top, label, c=INK, switched=False, dx_label=0.14):
    """shunt capacitor hanging from the line at (x, y_top); optional switch below it."""
    wire(ax, x, y_top, x, y_top - 0.30, c)
    wire(ax, x - 0.15, y_top - 0.30, x + 0.15, y_top - 0.30, c, 2.2)
    wire(ax, x - 0.15, y_top - 0.40, x + 0.15, y_top - 0.40, c, 2.2)
    ax.text(x + dx_label + 0.06, y_top - 0.35, label, ha="left", va="center", fontsize=9, color=c)
    if switched:
        wire(ax, x, y_top - 0.40, x, y_top - 0.58, c)
        wire(ax, x, y_top - 0.58, x + 0.16, y_top - 0.80, c, 2.0)       # open blade
        ax.plot([x, x], [y_top - 0.58, y_top - 0.84], "o", color=c, ms=3.5)
        wire(ax, x, y_top - 0.84, x, y_top - 0.96, c)
        gnd(ax, x, y_top - 0.96, c)
    else:
        wire(ax, x, y_top - 0.40, x, y_top - 0.62, c)
        gnd(ax, x, y_top - 0.62, c)

def device(ax, x, y):
    ax.add_patch(Polygon([[x - 0.75, y + 0.42], [x - 0.75, y - 0.42], [x, y]], closed=True, fc="white", ec=INK, lw=1.6))
    ax.text(x - 0.52, y, "PA", ha="center", va="center", fontsize=9, color=INK)
    ax.text(x - 0.5, y - 0.66, "about 2 Ω", ha="center", fontsize=8, color=MUT)

def ladder(ax, y, n, switched=(), title="", note=""):
    """n series-L / shunt-C sections after the capacitor at the device pads."""
    x = 1.2; device(ax, x, y)
    ax.text(0.2, y + 1.12, title, fontsize=11, fontweight="bold", color=INK, ha="left")
    ax.text(0.2, y - 1.42, note, fontsize=9, color=MUT, ha="left")
    wire(ax, x, y, x + 0.5, y); x += 0.5
    shuntpos(ax, x, y, "C1", 0 in switched)
    for i in range(n):
        wire(ax, x, y, x + 0.35, y); inductor(ax, x + 0.35, x + 1.15, y, f"L{i+1}"); wire(ax, x + 1.15, y, x + 1.5, y)
        x += 1.5
        shuntpos(ax, x, y, f"C{i+2}", (i + 1) in switched)
        x0, x1 = x - 1.22, x + 0.2                                     # bracket: one section = series L + shunt C
        wire(ax, x0, y + 0.66, x1, y + 0.66, ACC, 1.0); wire(ax, x0, y + 0.66, x0, y + 0.58, ACC, 1.0); wire(ax, x1, y + 0.66, x1, y + 0.58, ACC, 1.0)
        ax.text((x0 + x1) / 2, y + 0.71, f"section {i+1}", ha="center", va="bottom", fontsize=8, color=ACC)
    wire(ax, x, y, x + 0.9, y); ax.text(x + 0.98, y, "50 Ω out", va="center", fontsize=9, color=INK)

def shuntpos(ax, x, y, label, switched):
    if switched:
        cap(ax, x, y, "", INK)                      # the part that is always connected
        cap(ax, x + 0.42, y, label, SWC, True)      # the part the switch adds for VHF
    else:
        cap(ax, x, y, label, INK)

def canvas(w, h, xmax, ymin, ymax):
    fig, ax = plt.subplots(figsize=(w, h)); fig.patch.set_facecolor("white")
    ax.set_xlim(0, xmax); ax.set_ylim(ymin, ymax); ax.set_aspect("equal"); ax.axis("off")
    return fig, ax

# ---------------------------------------------------------------- figure 1: sections
fig, ax = canvas(10, 9.8, 10.5, -1.75, 8.7)
ladder(ax, 6.9, 2, title="Fixed, 2 sections", note="Too few steps from 2 Ω to 50 Ω to cover both bands: 1.7 W worst case.")
ladder(ax, 3.9, 3, title="Fixed, 3 sections", note="Each extra section makes the step smaller and the match wider: 3.6 W worst case.")
ladder(ax, 0.9, 4, title="Fixed, 4 sections (recommended)", note="Same parts in both bands, nothing switched: 4.1 W worst case at the match output.")
fig.savefig(os.path.join(OUT, "1-sections.png"), dpi=140, bbox_inches="tight"); plt.close(fig)

# ---------------------------------------------------------------- figure 2: switched capacitors
fig, ax = canvas(10, 9.8, 10.5, -1.75, 8.7)
ladder(ax, 6.9, 2, switched=(0,), title="2 sections, 1 switched capacitor (at the device pads)",
       note="Switch closed for VHF adds capacitance. At the pads it carries over 1 A: worst option, 2.1 W.")
ladder(ax, 3.9, 3, switched=(2, 3), title="3 sections, 2 switched capacitors (best switched option)",
       note="Switches sit away from the pads where current is lower: 4.4 W worst case.")
ladder(ax, 0.9, 2, switched=(0, 1, 2), title="2 sections, 3 switched capacitors",
       note="Every capacitor has a VHF and a UHF value: flattest response, 4.5 W worst case, most switch loss.")
ax.text(0.2, -1.62, "Orange = extra capacitor grounded by a switch in VHF mode, open in UHF mode. Black = always connected.", fontsize=9, color=SWC)
fig.savefig(os.path.join(OUT, "2-switched.png"), dpi=140, bbox_inches="tight"); plt.close(fig)

# ---------------------------------------------------------------- figure 3: system options
def block(ax, x, y, w, text, fc="white", ec=INK, h=0.62, fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0.03", fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y, text, ha="center", va="center", fontsize=fs, color=INK)
    return x + w

def ant(ax, x, y, label):
    wire(ax, x, y, x + 0.3, y); wire(ax, x + 0.3, y, x + 0.3, y + 0.35)
    ax.add_patch(Polygon([[x + 0.08, y + 0.72], [x + 0.52, y + 0.72], [x + 0.3, y + 0.35]], closed=True, fc="none", ec=INK, lw=1.3))
    ax.text(x + 0.66, y + 0.2, label, fontsize=9, color=ACC, va="center", fontweight="bold")

def chain(ax, x, y, items):
    for w, t, fc in items:
        wire(ax, x, y, x + 0.25, y); x = block(ax, x + 0.25, y, w, t, fc)
    return x

fig, ax = canvas(11, 10.4, 13.2, -0.6, 11.9)
LB = "#e6f1f6"; LO = "#fdebd9"
ax.text(0.1, 11.5, "A. Two amplifiers, two antennas", fontsize=11, fontweight="bold")
x = chain(ax, 0.1, 10.6, [(1.5, "VHF GRF5604", LB), (1.6, "VHF match", "white"), (1.6, "VHF filter", "white")]); ant(ax, x, 10.6, "5.1–5.4 W")
x = chain(ax, 0.1, 9.5, [(1.5, "UHF GRF5604", LB), (1.6, "UHF match", "white"), (1.6, "UHF filter", "white")]); ant(ax, x, 9.5, "4.8–6.2 W")
ax.text(0.1, 8.75, "Highest power. Two chips, two inputs, two antennas.", fontsize=9, color=MUT)

ax.text(0.1, 7.9, "B. Two amplifiers, one dual-band antenna", fontsize=11, fontweight="bold")
x1 = chain(ax, 0.1, 7.0, [(1.5, "VHF GRF5604", LB), (1.6, "VHF match", "white"), (1.6, "VHF filter", "white")])
x2 = chain(ax, 0.1, 5.9, [(1.5, "UHF GRF5604", LB), (1.6, "UHF match", "white"), (1.6, "UHF filter", "white")])
wire(ax, x1, 7.0, x1 + 0.5, 7.0); wire(ax, x1 + 0.5, 7.0, x1 + 0.5, 6.62); wire(ax, x2, 5.9, x2 + 0.5, 5.9); wire(ax, x2 + 0.5, 5.9, x2 + 0.5, 6.28)
xe = block(ax, x1 + 0.25, 6.45, 1.5, "diplexer\n(passive)", LO, h=0.7)
ant(ax, xe, 6.45, "VHF 4.8–5.1 W\nUHF 4.5–5.8 W")
ax.text(0.1, 5.15, "Each path is already filtered, so a passive diplexer can join them. No switching at the output.", fontsize=9, color=MUT)

ax.text(0.1, 4.3, "C. One amplifier, one dual-band antenna (this study)", fontsize=11, fontweight="bold")
x = chain(ax, 0.1, 2.85, [(1.5, "one GRF5604", LB), (1.75, "fixed 4-section\nmatch", "white"), (1.3, "band\nswitch", LO)])
wire(ax, x, 2.85, x + 0.3, 2.85); wire(ax, x + 0.3, 3.4, x + 0.3, 2.3)
wire(ax, x + 0.3, 3.4, x + 0.55, 3.4); wire(ax, x + 0.3, 2.3, x + 0.55, 2.3)
xa = block(ax, x + 0.55, 3.4, 1.5, "VHF filter", "white"); xb = block(ax, x + 0.55, 2.3, 1.5, "UHF filter", "white")
wire(ax, xa, 3.4, xa + 0.5, 3.4); wire(ax, xa + 0.5, 3.4, xa + 0.5, 3.02); wire(ax, xb, 2.3, xb + 0.5, 2.3); wire(ax, xb + 0.5, 2.3, xb + 0.5, 2.68)
xe = block(ax, xa + 0.25, 2.85, 1.4, "diplexer\n(passive)", LO, h=0.7)
ant(ax, xe, 2.85, "VHF 3.4–4.7 W\nUHF 4.5–4.7 W")
ax.text(0.1, 1.45, "The band switch is required: harmonics of a VHF signal land in the UHF band, so a passive splitter\n"
        "would let them through the UHF path to the antenna. One chip, one input, one antenna.", fontsize=9, color=MUT)
ax.text(0.1, 0.25, "Powers are predicted saturated output at the antenna. Diplexer loss assumed 0.25 dB and band switch 0.3 dB (not simulated).",
        fontsize=8.5, color=MUT)
fig.savefig(os.path.join(OUT, "3-system-options.png"), dpi=140, bbox_inches="tight"); plt.close(fig)
print(os.listdir(OUT))
