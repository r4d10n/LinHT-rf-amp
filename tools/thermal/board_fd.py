#!/usr/bin/env python3
"""Steady-state conduction model of a KiCad board using its real copper artwork.

Each copper layer is a 2-D conducting sheet whose in-plane conductance follows
the rasterised copper pattern (kicad-cli SVG plot).  Layers are coupled through
the FR-4 dielectric and through every plated via / PTH barrel found in the
board file.  Heat is injected on the top layer under a named footprint pad
(the PA exposed pad) and leaves through a thermal-interface layer into an
isothermal sink over a rectangular contact patch on the bottom side, plus weak
natural convection on both faces.

This is a conduction model of the PCB only.  Junction-to-package-base rise
(datasheet theta_JC) and sink-to-ambient rise are added by the caller.

Run with the python that has pcbnew (python3.12):
    python3.12 tools/thermal/board_fd.py board.kicad_pcb --ref U1 --pad 17 --power 3.3 \
        --sink 12,4,24,16 --tim-k 3 --tim-t 0.25 --out outdir
Coordinates for --sink are board mm relative to the Edge.Cuts bounding box top-left.
"""
import argparse
import json
import os
import subprocess
import tempfile

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

K_CU = 385.0      # W/m/K
K_FR4_Z = 0.30    # through-plane
K_FR4_XY = 0.80   # in-plane (glass weave)
K_SOLDER = 55.0


def board_info(pcb):
    import pcbnew
    b = pcbnew.LoadBoard(pcb)
    bb = b.GetBoardEdgesBoundingBox()
    ox, oy, w, h = bb.GetLeft() / 1e6, bb.GetTop() / 1e6, bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
    vias = []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            vias.append((p.x / 1e6 - ox, p.y / 1e6 - oy, t.GetDrill() / 1e6))
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            bbp = p.GetBoundingBox()
            box = (bbp.GetLeft() / 1e6 - ox, bbp.GetTop() / 1e6 - oy, bbp.GetRight() / 1e6 - ox, bbp.GetBottom() / 1e6 - oy)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0:
                c = p.GetPosition()
                vias.append((c.x / 1e6 - ox, c.y / 1e6 - oy, p.GetDrillSize().x / 1e6))
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD or p.GetNumber():
                key = (fp.GetReference(), p.GetNumber())
                # keep the largest box for a pad number (EP with thermal-via sub-pads share the number)
                if key not in pads or (box[2] - box[0]) * (box[3] - box[1]) > (pads[key][2] - pads[key][0]) * (pads[key][3] - pads[key][1]):
                    pads[key] = box
    stack = []
    try:
        su = b.GetDesignSettings().GetStackupDescriptor()
        for item in su.GetList():
            stack.append((item.GetLayerName(), item.GetTypeName(), item.GetThickness() / 1e6))
    except Exception:
        pass
    if not stack:
        # the stackup descriptor is not reachable through SWIG in KiCad 9.0 -> read the dielectric layers from the file
        import re
        txt = open(pcb, encoding="utf-8").read()
        m = re.search(r"\(stackup(.*?)\(copper_finish", txt, re.S)
        for name, typ, th in re.findall(r'\(layer "([^"]+)"\s*\(type "([^"]+)"\)\s*(?:\(color [^)]*\)\s*)?\(thickness ([0-9.]+)', m.group(1) if m else ""):
            stack.append((name, typ, float(th)))
    return dict(origin=(ox, oy), size=(w, h), vias=vias, pads={f"{k[0]}.{k[1]}": v for k, v in pads.items()}, stack=stack,
                thickness=b.GetDesignSettings().GetBoardThickness() / 1e6)


def copper_mask(pcb, layer, origin, size, dx):
    """Boolean array [ny, nx]: True where copper."""
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        svg = os.path.join(d, "l.svg")
        subprocess.run(["kicad-cli", "pcb", "export", "svg", "--layers", layer, "--black-and-white", "--page-size-mode", "0",
                        "--exclude-drawing-sheet", "--drill-shape-opt", "0", "-o", svg, pcb], capture_output=True)
        png = os.path.join(d, "l.png")
        dpi = 25.4 / dx
        subprocess.run(["rsvg-convert", "-d", str(dpi), "-p", str(dpi), "-b", "white", "-o", png, svg], check=True)
        im = np.asarray(Image.open(png).convert("L"))
    x0, y0 = int(round(origin[0] / dx)), int(round(origin[1] / dx))
    nx, ny = int(round(size[0] / dx)), int(round(size[1] / dx))
    return im[y0:y0 + ny, x0:x0 + nx] < 128


def solve(pcb, ref="U1", pad="17", power=1.0, sink=None, tim_k=3.0, tim_t=0.25, dx=0.1, plating=0.020,
          h_conv=10.0, t_sink=0.0, cu_t=(0.035, 0.035, 0.035, 0.035), via_fill=None, out=None, src_box=None, extra_sources=()):
    """Returns dict with thermal resistance pad->sink (K/W) and temperature maps (rise above sink)."""
    info = board_info(pcb)
    W, H = info["size"]
    nx, ny = int(round(W / dx)), int(round(H / dx))
    layers = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
    die = [s[2] for s in info["stack"] if s[1] in ("core", "prepreg")] or [0.196, 0.43, 0.196]
    masks = [copper_mask(pcb, L, info["origin"], info["size"], dx) for L in layers]
    for i, m in enumerate(masks):
        if m.shape != (ny, nx):
            mm = np.zeros((ny, nx), bool)
            mm[:m.shape[0], :m.shape[1]] = m[:ny, :nx]
            masks[i] = mm
    nl = len(layers)
    N = nl * nx * ny
    idx = np.arange(N).reshape(nl, ny, nx)
    dxm = dx * 1e-3
    rows, cols, vals = [], [], []
    diag = np.zeros(N)
    rhs = np.zeros(N)

    def couple(a, b, g):
        a, b, g = a.ravel(), b.ravel(), g.ravel()
        rows.extend([a, b]); cols.extend([b, a]); vals.extend([-g, -g])
        np.add.at(diag, a, g); np.add.at(diag, b, g)

    # in-plane sheet conductance per layer: copper (k*t) + a share of FR-4 (k_xy * t_dielectric/2 on each side)
    for l in range(nl):
        t_fr = (die[l - 1] / 2 if l > 0 else 0) + (die[l] / 2 if l < nl - 1 else 0)
        gs = np.where(masks[l], K_CU * cu_t[l] * 1e-3, 0.0) + K_FR4_XY * t_fr * 1e-3  # W/K per square
        gx = 2 * gs[:, :-1] * gs[:, 1:] / (gs[:, :-1] + gs[:, 1:])
        couple(idx[l][:, :-1], idx[l][:, 1:], gx)
        gy = 2 * gs[:-1, :] * gs[1:, :] / (gs[:-1, :] + gs[1:, :])
        couple(idx[l][:-1, :], idx[l][1:, :], gy)
    # through-plane FR-4
    for l in range(nl - 1):
        g = np.full((ny, nx), K_FR4_Z * dxm * dxm / (die[l] * 1e-3))
        couple(idx[l], idx[l + 1], g)
    # vias: barrel conductance between adjacent layers, lumped into the cell at the via centre
    nvia = 0
    for (vx, vy, drill) in info["vias"]:
        i, j = int(vx / dx), int(vy / dx)
        if not (0 <= i < nx and 0 <= j < ny):
            continue
        a_barrel = np.pi * ((drill / 2 + plating) ** 2 - (drill / 2) ** 2) * 1e-6
        if via_fill:
            a_fill = np.pi * (drill / 2) ** 2 * 1e-6
        for l in range(nl - 1):
            g = K_CU * a_barrel / (die[l] * 1e-3)
            if via_fill:
                g += via_fill * a_fill / (die[l] * 1e-3)
            couple(idx[l][j:j + 1, i:i + 1], idx[l + 1][j:j + 1, i:i + 1], np.array([g]))
        nvia += 1
    # convection, both faces
    for l in (0, nl - 1):
        diag[idx[l].ravel()] += h_conv * dxm * dxm
    # sink patch on the bottom through the TIM
    sink_cells = np.zeros((ny, nx), bool)
    if sink:
        x0, y0, x1, y1 = sink
        sink_cells[int(y0 / dx):int(y1 / dx), int(x0 / dx):int(x1 / dx)] = True
        g_tim = tim_k * dxm * dxm / (tim_t * 1e-3)
        diag[idx[nl - 1][sink_cells]] += g_tim
    # source
    box = src_box or info["pads"][f"{ref}.{pad}"]
    src = np.zeros((ny, nx), bool)
    src[int(round(box[1] / dx)):int(round(box[3] / dx)), int(round(box[0] / dx)):int(round(box[2] / dx))] = True
    rhs[idx[0][src]] += power / src.sum()
    for (bx, p_extra) in extra_sources:
        s2 = np.zeros((ny, nx), bool)
        s2[int(round(bx[1] / dx)):int(round(bx[3] / dx)), int(round(bx[0] / dx)):int(round(bx[2] / dx))] = True
        rhs[idx[0][s2]] += p_extra / s2.sum()

    A = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N)).tocsr()
    A = A + sp.diags(diag)
    T = spla.spsolve(A.tocsc(), rhs).reshape(nl, ny, nx)
    t_pad = float(T[0][src].mean())
    t_pad_max = float(T[0][src].max())
    q_sink = float((T[nl - 1][sink_cells] * g_tim).sum()) if sink else 0.0
    res = dict(theta_pad_to_sink=t_pad / power, t_pad_mean=t_pad + t_sink, t_pad_max=t_pad_max + t_sink,
               t_bottom_max=float(T[-1].max()) + t_sink, q_sink_fraction=q_sink / power, n_vias=nvia,
               grid=(nx, ny), dx=dx, power=power, dielectric=die, copper_fraction=[float(m.mean()) for m in masks])
    if out:
        os.makedirs(out, exist_ok=True)
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 2, figsize=(11, 7.2), constrained_layout=True)
        vmax = T.max()
        for k, a in enumerate(ax.ravel()):
            im = a.imshow(T[k] + t_sink, extent=(0, W, H, 0), cmap="inferno", vmin=t_sink, vmax=vmax + t_sink)
            a.contour(masks[k], levels=[0.5], extent=(0, W, 0, H), colors="w", linewidths=0.15, origin="upper", alpha=0.35)
            a.set_title(f"{layers[k]}  (max {T[k].max() + t_sink:.1f})", fontsize=10)
            a.set_xlabel("mm"); a.set_ylabel("mm")
            if sink and k == nl - 1:
                x0, y0, x1, y1 = sink
                a.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "c--", lw=0.8)
        unit = "K above sink" if t_sink == 0 else "deg C"
        fig.colorbar(im, ax=ax, shrink=0.85, label=unit)
        fig.suptitle(f"{os.path.basename(pcb)}: {power:.2f} W into {ref} pad {pad}; "
                     f"theta(pad-sink) = {res['theta_pad_to_sink']:.1f} K/W", fontsize=11)
        fig.savefig(os.path.join(out, "board_thermal.png"), dpi=130)
        plt.close(fig)
        json.dump(res, open(os.path.join(out, "board_thermal.json"), "w"), indent=1)
    res["T"] = T
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pcb")
    ap.add_argument("--ref", default="U1")
    ap.add_argument("--pad", default="17")
    ap.add_argument("--power", type=float, default=1.0)
    ap.add_argument("--sink", default=None, help="x0,y0,x1,y1 board mm; omit for no sink (convection only)")
    ap.add_argument("--tim-k", type=float, default=3.0)
    ap.add_argument("--tim-t", type=float, default=0.25)
    ap.add_argument("--dx", type=float, default=0.1)
    ap.add_argument("--plating", type=float, default=0.020)
    ap.add_argument("--via-fill", type=float, default=None, help="k of via fill (W/m/K), e.g. 55 for solder")
    ap.add_argument("--t-sink", type=float, default=0.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    sink = tuple(float(v) for v in a.sink.split(",")) if a.sink else None
    r = solve(a.pcb, a.ref, a.pad, a.power, sink, a.tim_k, a.tim_t, a.dx, a.plating, via_fill=a.via_fill, t_sink=a.t_sink, out=a.out)
    r.pop("T")
    print(json.dumps(r, indent=1))
