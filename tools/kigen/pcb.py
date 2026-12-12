"""Scripted KiCad 9 board builder on top of the `pcbnew` Python API.

The schematic is the source of truth: components, footprints, fields and
pad->net assignments are read from KiCad's own netlist export, so the board
cannot drift from the schematic.  All dimensions in mm, y down, origin at the
board's top-left corner offset by `origin`.
"""
import math
import os
import re
import shutil
import subprocess
import tempfile

import pcbnew

from .sexpr import parse, find, find_all

SYSTEM_FP = "/usr/share/kicad/footprints"
MM = 1e6
LAYERS = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu,
          "F.SilkS": pcbnew.F_SilkS, "B.SilkS": pcbnew.B_SilkS, "Edge.Cuts": pcbnew.Edge_Cuts,
          "F.Mask": pcbnew.F_Mask, "B.Mask": pcbnew.B_Mask, "F.Fab": pcbnew.F_Fab, "B.Fab": pcbnew.B_Fab,
          "F.Paste": pcbnew.F_Paste, "Cmts.User": pcbnew.Cmts_User, "Dwgs.User": pcbnew.Dwgs_User,
          "F.CrtYd": pcbnew.F_CrtYd, "B.CrtYd": pcbnew.B_CrtYd}
COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]


def read_netlist(sch_path):
    """Export + parse the schematic netlist.
    Returns (components, nets): components[ref] = dict(value, footprint, fields, tstamp, sheetpath)
    nets[name] = [(ref, pin), ...]."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", sch_path, "-o", out], capture_output=True)
        tree = parse(open(out, encoding="utf-8").read())
    comps = {}
    for c in find_all(find(tree, "components"), "comp"):
        ref = find(c, "ref")[1]
        fields = {}
        fl = find(c, "fields")
        if fl:
            for f in find_all(fl, "field"):
                fields[find(f, "name")[1]] = f[2] if len(f) > 2 else ""
        props = {p[1][1]: (p[2][1] if len(p) > 2 and len(p[2]) > 1 else "") for p in find_all(c, "property")}
        sp = find(c, "sheetpath")
        comps[ref] = dict(value=find(c, "value")[1], footprint=(find(c, "footprint") or [0, ""])[1], fields=fields,
                          tstamp=find(c, "tstamps")[1], sheet=find(sp, "tstamps")[1], props=props)
    nets = {}
    for nnode in find_all(find(tree, "nets"), "net"):
        nets[find(nnode, "name")[1]] = [(find(x, "ref")[1], find(x, "pin")[1]) for x in find_all(nnode, "node")]
    return comps, nets


def V(x, y):
    return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))


class Board:
    def __init__(self, template_pcb, out_path, sch_path, origin=(100.0, 100.0), fp_libs=None):
        """template_pcb supplies stackup + board setup; everything else is stripped."""
        # Strip the template at file level (BOARD.Remove() from Python corrupts SWIG state in KiCad 9).
        tree = parse(open(template_pcb, encoding="utf-8").read())
        drop = {"footprint", "segment", "arc", "via", "zone", "net", "group", "generated", "dimension", "image",
                "gr_line", "gr_arc", "gr_rect", "gr_circle", "gr_poly", "gr_text", "gr_curve", "gr_text_box", "table"}
        tree = [c for c in tree if not (isinstance(c, list) and c and str(c[0]) in drop)]
        from .sexpr import dump
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(dump(tree) + "\n")
        self.path = out_path
        self.b = pcbnew.LoadBoard(out_path)
        self.ox, self.oy = origin
        self.fp_libs = dict(fp_libs or {})
        self.comps, self.netlist = read_netlist(sch_path)
        self.pin_net = {}
        for net, nodes in self.netlist.items():
            for ref, pin in nodes:
                self.pin_net[(ref, pin)] = net
        self.nets = {}
        for name in self.netlist:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
        self.fps = {}

    # ------------------------------------------------------------ helpers
    def P(self, x, y):
        return V(self.ox + x, self.oy + y)

    def net(self, name):
        if name in self.nets:
            return self.nets[name]
        if "/" + name in self.nets:
            return self.nets["/" + name]
        raise KeyError(f"net {name!r} not in schematic netlist; have {sorted(self.nets)}")

    def netname(self, name):
        return self.net(name).GetNetname()

    # ------------------------------------------------------------ footprints
    def _load_fp(self, fpid):
        lib, name = fpid.split(":", 1)
        libdir = self.fp_libs.get(lib) or os.path.join(SYSTEM_FP, lib + ".pretty")
        fp = pcbnew.PCB_IO_KICAD_SEXPR().FootprintLoad(libdir, name)
        if fp is None:
            raise FileNotFoundError(f"footprint {fpid} not found in {libdir}")
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        return fp

    def place(self, ref, x, y, rot=0, side="F", footprint=None, ref_xy=None, hide_ref=False):
        """Place the schematic component `ref` (footprint from the schematic unless overridden)."""
        c = self.comps[ref]
        fp = self._load_fp(footprint or c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        self.b.Add(fp)
        fp.SetPosition(self.P(x, y))
        if side == "B":
            fp.Flip(self.P(x, y), False)
        fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH(f"{c['sheet']}{c['tstamp']}"))
        for k, v in c["fields"].items():
            if k in ("Footprint", "Datasheet", "Description") or not v:
                continue
            fp.SetField(k, v)
            fld = fp.GetFieldByName(k)
            if fld is not None:
                fld.SetVisible(False)
                fld.SetLayer(pcbnew.F_Fab if side == "F" else pcbnew.B_Fab)
        for pad in fp.Pads():
            n = self.pin_net.get((ref, pad.GetNumber()))
            if n is not None:
                pad.SetNet(self.nets[n])
        attr = fp.GetAttributes()
        if "exclude_from_bom" in c["props"]:
            attr |= pcbnew.FP_EXCLUDE_FROM_BOM
        if "exclude_from_board" in c["props"]:
            attr |= pcbnew.FP_BOARD_ONLY
        if "dnp" in c["props"]:
            attr |= pcbnew.FP_DNP
        fp.SetAttributes(attr)
        fp.Value().SetVisible(False)
        r = fp.Reference()
        if hide_ref:
            r.SetVisible(False)
        if ref_xy is not None:
            r.SetPosition(self.P(*ref_xy))
        self.fps[ref] = fp
        return fp

    def add_mech(self, fpid, ref, x, y, rot=0, net=None):
        """Board-only footprint (mounting hole, fiducial, logo) not present in the schematic."""
        fp = self._load_fp(fpid)
        fp.SetReference(ref)
        self.b.Add(fp)
        fp.SetPosition(self.P(x, y))
        fp.SetOrientationDegrees(rot)
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        if net:
            for pad in fp.Pads():
                pad.SetNet(self.net(net))
        self.fps[ref] = fp
        return fp

    def pad(self, ref, num):
        """(x, y) of a pad centre in board coordinates."""
        for p in self.fps[ref].Pads():
            if p.GetNumber() == str(num):
                c = p.GetPosition()
                return (c.x / MM - self.ox, c.y / MM - self.oy)
        raise KeyError((ref, num))

    def pad_size(self, ref, num):
        for p in self.fps[ref].Pads():
            if p.GetNumber() == str(num):
                bb = p.GetBoundingBox()
                return (bb.GetWidth() / MM, bb.GetHeight() / MM)
        raise KeyError((ref, num))

    def ref_text(self, ref, x=None, y=None, size=0.6, rot=None, visible=True):
        r = self.fps[ref].Reference()
        r.SetVisible(visible)
        r.SetTextSize(V(size, size))
        r.SetTextThickness(int(0.1 * MM))
        if x is not None:
            r.SetPosition(self.P(x, y))
        if rot is not None:
            r.SetTextAngleDegrees(rot)

    # ------------------------------------------------------------ copper
    def track(self, net, pts, width=0.2, layer="F.Cu"):
        """Polyline track. pts may contain pad references as ('C1', '2')."""
        pts = [self.pad(*p) if isinstance(p[0], str) else p for p in pts]
        for a, b in zip(pts, pts[1:]):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(self.P(*a))
            t.SetEnd(self.P(*b))
            t.SetWidth(int(width * MM))
            t.SetLayer(LAYERS[layer])
            t.SetNet(self.net(net))
            self.b.Add(t)

    def via(self, net, x, y, drill=0.3, dia=0.6):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(self.P(x, y))
        v.SetDrill(int(drill * MM))
        v.SetWidth(pcbnew.F_Cu, int(dia * MM))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(net))
        self.b.Add(v)
        return v

    def zone(self, net, layer, pts, clearance=0.2, min_width=0.2, solid=True, priority=0, name=None, island="always"):
        """Copper pour. net=None -> unconnected. layer may be a list. pts in board mm."""
        z = pcbnew.ZONE(self.b)
        layers = [layer] if isinstance(layer, str) else list(layer)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(LAYERS[l])
        z.SetLayerSet(ls)
        if net:
            z.SetNet(self.net(net))
        o = z.Outline()
        o.NewOutline()
        for (x, y) in pts:
            o.Append(self.P(x, y).x, self.P(x, y).y)
        z.SetLocalClearance(int(clearance * MM))
        z.SetMinThickness(int(min_width * MM))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(int(0.25 * MM))
        z.SetThermalReliefSpokeWidth(int(0.4 * MM))
        z.SetAssignedPriority(priority)
        z.SetIslandRemovalMode({"always": pcbnew.ISLAND_REMOVAL_MODE_ALWAYS, "never": pcbnew.ISLAND_REMOVAL_MODE_NEVER}[island])
        if name:
            z.SetZoneName(name)
        self.b.Add(z)
        return z

    def keepout(self, layer, pts, tracks=False, vias=False, pours=True, pads=False, footprints=False, name="keepout"):
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        layers = [layer] if isinstance(layer, str) else list(layer)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(LAYERS[l])
        z.SetLayerSet(ls)
        z.SetDoNotAllowTracks(tracks)
        z.SetDoNotAllowVias(vias)
        # KiCad 9.0.x: SetDoNotAllowCopperPour; other builds: SetDoNotAllowZoneFills
        (getattr(z, "SetDoNotAllowZoneFills", None) or z.SetDoNotAllowCopperPour)(pours)
        z.SetDoNotAllowPads(pads)
        z.SetDoNotAllowFootprints(footprints)
        z.SetZoneName(name)
        o = z.Outline()
        o.NewOutline()
        for (x, y) in pts:
            o.Append(self.P(x, y).x, self.P(x, y).y)
        self.b.Add(z)
        return z

    def fill(self):
        # nets were created by this script: bind them to the project's net classes first, otherwise the
        # zone filler only applies the zones' own clearance (not the per-class clearances)
        try:
            self.b.SynchronizeNetsAndNetClasses(True)
        except Exception:
            pass
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())

    # ------------------------------------------------------------ via helpers
    def _obstacles(self, net_keep):
        obs = []
        for t in self.b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                obs.append(("via", t.GetNetname(), p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetDrill() / MM / 2))
            else:
                s, e = t.GetStart(), t.GetEnd()
                obs.append(("seg", t.GetNetname(), s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2))
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                drill = p.GetDrillSize().x / MM / 2 if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else 0
                obs.append(("box", p.GetNetname(), bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, drill,
                            p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH))
        return obs

    @staticmethod
    def _dseg(px, py, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
        return math.hypot(px - ax - t * dx, py - ay - t * dy)

    def via_ok(self, net, x, y, dia=0.6, clearance=0.2, hole_gap=0.25, drill=0.3, pad_gap=0.0, obs=None, extra=()):
        """True if a via of `net` at board (x, y) clears all other-net copper, all holes and SMD pads of its own net by pad_gap."""
        X, Y = self.ox + x, self.oy + y
        name = self.netname(net)
        r = dia / 2
        for o in (obs if obs is not None else self._obstacles(name)):
            if o[0] == "via":
                d = math.hypot(X - o[2], Y - o[3])
                if d < drill / 2 + o[5] + hole_gap:
                    return False
                if o[1] != name and d < r + o[4] + clearance:
                    return False
            elif o[0] == "seg":
                if o[1] != name and self._dseg(X, Y, o[2], o[3], o[4], o[5]) < r + o[6] + clearance:
                    return False
            else:
                dx = max(o[2] - X, 0, X - o[4])
                dy = max(o[3] - Y, 0, Y - o[5])
                d = math.hypot(dx, dy)
                if o[1] != name or o[7]:
                    if d < r + clearance:
                        return False
                elif d < r + pad_gap and pad_gap > 0:
                    return False
                if o[6] and math.hypot(X - (o[2] + o[4]) / 2, Y - (o[3] + o[5]) / 2) < drill / 2 + o[6] + hole_gap:
                    return False
        for (ex, ey, er) in extra:
            if math.hypot(x - ex, y - ey) < r + er:
                return False
        return True

    def stitch(self, net, region, pitch=1.5, dia=0.6, drill=0.3, clearance=0.25, edge=0.5, pad_gap=0.15, stagger=True, avoid=()):
        """Fill rectangle region=(x0,y0,x1,y1) with a via grid, skipping any that would violate clearance.
        avoid = list of (x0,y0,x1,y1) boxes with no vias. Returns number placed."""
        x0, y0, x1, y1 = region
        n = 0
        row = 0
        y = y0 + edge
        obs = self._obstacles(self.netname(net))
        placed = []
        while y <= y1 - edge + 1e-9:
            x = x0 + edge + (pitch / 2 if (stagger and row % 2) else 0)
            while x <= x1 - edge + 1e-9:
                if not any(a[0] <= x <= a[2] and a[1] <= y <= a[3] for a in avoid) and \
                        self.via_ok(net, x, y, dia, clearance, drill=drill, pad_gap=pad_gap, obs=obs,
                                    extra=[(px, py, dia / 2 + 0.2) for px, py in placed]):
                    self.via(net, x, y, drill, dia)
                    placed.append((x, y))
                    n += 1
                x += pitch
            y += pitch
            row += 1
        return n

    def fence(self, net, pts, offset, pitch=1.2, dia=0.6, drill=0.3, clearance=0.2, sides=(1, -1)):
        """Via fence along a polyline at +/- offset. Skips colliding vias."""
        n = 0
        obs = self._obstacles(self.netname(net))
        placed = []
        for a, b in zip(pts, pts[1:]):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1e-6:
                continue
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            k = max(1, int(L / pitch))
            for i in range(k + 1):
                t = i * L / k
                for s in sides:
                    x, y = a[0] + ux * t - uy * offset * s, a[1] + uy * t + ux * offset * s
                    if self.via_ok(net, x, y, dia, clearance, drill=drill, obs=obs,
                                   extra=[(px, py, dia / 2 + 0.15) for px, py in placed]):
                        self.via(net, x, y, drill, dia)
                        placed.append((x, y))
                        n += 1
        return n

    # ------------------------------------------------------------ graphics
    def _shape(self, layer, width):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetLayer(LAYERS[layer])
        s.SetWidth(int(width * MM))
        self.b.Add(s)
        return s

    def line(self, a, b, layer="F.SilkS", width=0.12):
        s = self._shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.P(*a))
        s.SetEnd(self.P(*b))
        return s

    def arc(self, center, start, angle_deg, layer="Edge.Cuts", width=0.05):
        s = self._shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(self.P(*center))
        s.SetStart(self.P(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(angle_deg, pcbnew.DEGREES_T), True)
        return s

    def circle(self, center, radius, layer="Edge.Cuts", width=0.05):
        s = self._shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(self.P(*center))
        s.SetEnd(self.P(center[0] + radius, center[1]))
        return s

    def outline(self, w, h, r=1.0):
        """Rounded-rectangle board edge from (0,0) to (w,h)."""
        self.size = (w, h)
        L = "Edge.Cuts"
        self.line((r, 0), (w - r, 0), L, 0.05)
        self.line((w, r), (w, h - r), L, 0.05)
        self.line((w - r, h), (r, h), L, 0.05)
        self.line((0, h - r), (0, r), L, 0.05)
        if r > 0:
            self.arc((r, r), (0, r), 90)
            self.arc((w - r, r), (w - r, 0), 90)
            self.arc((w - r, h - r), (w, h - r), 90)
            self.arc((r, h - r), (r, h), 90)

    def text(self, s, x, y, size=0.8, layer="F.SilkS", rot=0, thickness=None, mirror=None, justify="center"):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetLayer(LAYERS[layer])
        t.SetPosition(self.P(x, y))
        t.SetTextSize(V(size, size))
        t.SetTextThickness(int((thickness or size * 0.15) * MM))
        t.SetTextAngleDegrees(rot)
        t.SetHorizJustify({"center": pcbnew.GR_TEXT_H_ALIGN_CENTER, "left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justify])
        if mirror if mirror is not None else layer.startswith("B."):
            t.SetMirrored(True)
        self.b.Add(t)
        return t

    def poly(self, pts, layer="F.Mask", width=0.0, filled=True):
        s = self._shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetPolyPoints([self.P(x, y) for x, y in pts])
        s.SetFilled(filled)
        return s

    # ------------------------------------------------------------ output
    def unplaced(self):
        return sorted(set(self.comps) - set(self.fps))

    def save(self, fill=True):
        if fill:
            self.fill()
        self.b.Save(self.path)
        return self.path


# ---------------------------------------------------------------- RF helpers
def microstrip_z0(w, h, er, t=0.035):
    """Hammerstad-Jensen microstrip Z0 (ohm) and eps_eff. w,h,t in mm."""
    we = w + (t / math.pi) * (1 + math.log(2 * h / t)) if t > 0 else w
    u = we / h
    a = 1 + (1 / 49) * math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) + (1 / 18.7) * math.log(1 + (u / 18.1) ** 3)
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    z01 = 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))
    return z01 / math.sqrt(ee), ee


def microstrip_width(z0, h, er, t=0.035):
    lo, hi = 0.02, 20.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if microstrip_z0(mid, h, er, t)[0] > z0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
