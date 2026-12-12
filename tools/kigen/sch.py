"""Scripted KiCad 9 schematic writer.

Places library symbols at explicit coordinates, draws wires / labels / power
symbols, auto-adds junctions, and writes a single-sheet .kicad_sch.  The
result is always checked afterwards with `kicad-cli sch erc` and a netlist
comparison (see verify.py) -- nothing here is trusted on its own.

Coordinates are millimetres on the sheet (y down), snapped to the 1.27 mm grid.
"""
import copy
import os
import uuid

from .sexpr import Sym, parse, dump, find, find_all

GRID = 1.27
SYSTEM_SYMBOLS = "/usr/share/kicad/symbols"
_NS = uuid.UUID("5e0f5604-0000-4000-8000-000000000000")

# symbol orientation -> matrix applied to library (x, y-up) giving sheet offset
_ROT = {
    0: (1, 0, 0, -1),
    90: (0, -1, -1, 0),
    180: (-1, 0, 0, 1),
    270: (0, 1, 1, 0),
}


def _q(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"')


def snap(v):
    return round(round(v / GRID) * GRID, 4)


def P(x, y):
    return (snap(x), snap(y))


class _Libs:
    def __init__(self):
        self.paths = {}
        self.cache = {}

    def register(self, nickname, path):
        self.paths[nickname] = path

    def lib(self, nick):
        if nick not in self.cache:
            path = self.paths.get(nick) or os.path.join(SYSTEM_SYMBOLS, nick + ".kicad_sym")
            tree = parse(open(path, encoding="utf-8").read())
            self.cache[nick] = {s[1]: s for s in find_all(tree, "symbol")}
        return self.cache[nick]

    def symbol(self, lib_id):
        """Return a flattened (no `extends`) copy named with the full lib_id."""
        nick, name = lib_id.split(":", 1)
        lib = self.lib(nick)
        sym = copy.deepcopy(lib[name])
        ext = find(sym, "extends")
        if ext is not None:
            parent = copy.deepcopy(lib[ext[1]])
            pname = ext[1]
            # child keeps its own properties, takes graphics/pins from parent
            props = find_all(sym, "property")
            body = [c for c in parent if not (isinstance(c, list) and c and c[0] == "property")]
            body[1] = name
            for c in body:
                if isinstance(c, list) and c and c[0] == "symbol":
                    c[1] = name + c[1][len(pname):]
            # insert properties before first sub-symbol
            idx = next((i for i, c in enumerate(body) if isinstance(c, list) and c and c[0] == "symbol"), len(body))
            sym = body[:idx] + props + body[idx:]
        sym[1] = lib_id
        return sym


LIBS = _Libs()


class Part:
    def __init__(self, sch, lib_id, ref, value, at, rot, mirror, fields, libsym):
        self.sch, self.lib_id, self.ref, self.value = sch, lib_id, ref, value
        self.at, self.rot, self.mirror = at, rot, mirror
        self.fields = fields
        self.pins = {}      # number -> (x, y) on sheet
        self.pin_names = {}  # name -> number
        for sub in find_all(libsym, "symbol"):
            for pin in find_all(sub, "pin"):
                num = find(pin, "number")[1]
                nm = find(pin, "name")[1]
                at_ = find(pin, "at")
                self.pins[num] = self._tx(float(at_[1]), float(at_[2]))
                self.pin_names.setdefault(nm, num)

    def _tx(self, x, y):
        return P(*Schematic._tx_raw(self, x, y))

    def pin(self, key):
        key = str(key)
        if key in self.pins:
            return self.pins[key]
        return self.pins[self.pin_names[key]]


class Schematic:
    def __init__(self, project, title="", rev="A", company="", comments=(), paper="A3", date=""):
        self.project = project
        self.title, self.rev, self.company, self.comments, self.paper, self.date = title, rev, company, comments, paper, date
        self.root = str(uuid.uuid5(_NS, project))
        self._n = 0
        self.parts = []
        self.libsyms = {}
        self.wires = []      # list of ((x1,y1),(x2,y2))
        self.labels = []     # (name, (x,y), rot)
        self.noconn = []
        self.texts = []
        self.rects = []
        self._pwr = 0

    def _uuid(self):
        self._n += 1
        return str(uuid.uuid5(_NS, f"{self.project}/{self._n}"))

    # ------------------------------------------------------------------ parts
    def add(self, lib_id, ref, value, at, rot=0, mirror=None, footprint="", fields=None,
            ref_at=None, val_at=None, dnp=False, in_bom=True, hide_value=False):
        """Place a symbol. `fields` = extra properties (MPN, LCSC, ...).
        ref_at / val_at = (dx, dy[, justify]) offsets from the symbol origin."""
        if lib_id not in self.libsyms:
            self.libsyms[lib_id] = LIBS.symbol(lib_id)
        f = dict(fields or {})
        f["Footprint"] = footprint
        part = Part(self, lib_id, ref, value, P(*at), rot, mirror, f, self.libsyms[lib_id])
        part.ref_at, part.val_at, part.dnp, part.in_bom, part.hide_value = ref_at, val_at, dnp, in_bom, hide_value
        self.parts.append(part)
        return part

    def power(self, name, at, rot=0, lib_id=None):
        """Place a power symbol (pin at `at`). rot 0 = symbol's library orientation."""
        lib_id = lib_id or ("power:" + name)
        self._pwr += 1
        p = self.add(lib_id, f"#PWR{self._pwr:03d}", name, at, rot, in_bom=False)
        p.is_power = True
        return p

    def gnd(self, at, rot=0):
        return self.power("GND", at, rot)

    def flag(self, at, rot=0):
        self._pwr += 1
        p = self.add("power:PWR_FLAG", f"#FLG{self._pwr:03d}", "PWR_FLAG", at, rot, in_bom=False)
        p.is_power = True
        return p

    # ------------------------------------------------------------------ wiring
    def wire(self, *pts):
        """Polyline through points; every segment must be horizontal or vertical."""
        pts = [P(*p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            if a[0] != b[0] and a[1] != b[1]:
                raise ValueError(f"diagonal wire {a} -> {b}")
            self.wires.append((a, b))

    def connect(self, a, b, via="h"):
        """L-shaped wire from a to b. via='h': horizontal first, 'v': vertical first."""
        a, b = P(*a), P(*b)
        mid = (b[0], a[1]) if via == "h" else (a[0], b[1])
        self.wire(a, mid, b)

    def label(self, name, at, rot=0):
        self.labels.append((name, P(*at), rot))

    def stub(self, pin_xy, name, dx=0.0, dy=0.0, rot=None):
        """Short wire from a pin plus a net label at its end."""
        end = P(pin_xy[0] + dx, pin_xy[1] + dy)
        self.wire(pin_xy, end)
        if rot is None:
            rot = 0 if dx > 0 else 180 if dx < 0 else 90 if dy < 0 else 270
        self.label(name, end, rot)

    def nc(self, at):
        self.noconn.append(P(*at))

    def text(self, s, at, size=1.27, bold=False, color=None):
        self.texts.append((s, at, size, bold, color))

    def rect(self, a, b, color=(0, 100, 160), fill=None):
        self.rects.append((a, b, color, fill))

    # ------------------------------------------------------------------ output
    def _split_wires(self):
        """Break every wire at symbol pins and at other wires' end points that lie on its interior.
        KiCad's connectivity only sees wire END points (the GUI breaks wires on placement; a file
        loaded by kicad-cli is taken as is), so a pin or T-joint in the middle of a segment would
        otherwise stay unconnected."""
        pts = set()
        for a, b in self.wires:
            pts.add(a)
            pts.add(b)
        for part in self.parts:
            pts.update(part.pins.values())
        out = []
        for a, b in self.wires:
            if a[0] == b[0]:
                inner = sorted(p for p in pts if p[0] == a[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1]))
            else:
                inner = sorted(p for p in pts if p[1] == a[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]))
            chain = [min(a, b)] + inner + [max(a, b)]
            out.extend(zip(chain, chain[1:]))
        self.wires = out

    def _junctions(self):
        deg = {}
        for a, b in self.wires:
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        for part in self.parts:
            for xy in part.pins.values():
                if xy in deg:
                    deg[xy] += 1
        pts = set(deg)
        for part in self.parts:
            pts.update(part.pins.values())
        out = set()
        for p in pts:
            d = deg.get(p, 0)
            for a, b in self.wires:
                if p in (a, b):
                    continue
                if a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1]):
                    d += 2
                elif a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]):
                    d += 2
            if d >= 3:
                out.add(p)
        return sorted(out)

    @staticmethod
    def _fx(size=1.27, justify=None, hide=False, bold=False):
        j = f"\n\t\t\t\t(justify {justify})" if justify else ""
        h = "\n\t\t\t\t(hide yes)" if hide else ""
        bd = "\n\t\t\t\t\t(bold yes)" if bold else ""
        return f"(effects\n\t\t\t\t(font\n\t\t\t\t\t(size {size} {size}){bd}\n\t\t\t\t){j}{h}\n\t\t\t)"

    def _part_sexpr(self, p):
        lib = self.libsyms[p.lib_id]
        libprops = {q[1]: q for q in find_all(lib, "property")}
        horiz = p.rot in (90, 270)
        is_power = getattr(p, "is_power", False)
        two_pin = len(p.pins) == 2 and not is_power

        def place(name, override, default):
            lp = libprops.get(name)
            if override is not None:
                dx, dy = override[0], override[1]
                just = override[2] if len(override) > 2 else "left"
                ang = override[3] if len(override) > 3 else 0   # optional 4th element: field angle
                return p.at[0] + dx, p.at[1] + dy, ang, just
            if two_pin:
                dx, dy, just = default
                return p.at[0] + dx, p.at[1] + dy, 0, just
            if lp is not None:
                at_ = find(lp, "at")
                x, y = p._tx(float(at_[1]), float(at_[2])) if False else self._tx_raw(p, float(at_[1]), float(at_[2]))
                ang = int(float(at_[3])) if len(at_) > 3 else 0
                return x, y, ang, None
            return p.at[0], p.at[1], 0, None

        if horiz:
            dref, dval = (0, -2.2, None), (0, 2.6, None)
        else:
            dref, dval = (1.9, -1.1, "left"), (1.9, 1.3, "left")
        rx, ry, ra, rj = place("Reference", p.ref_at, dref)
        vx, vy, va, vj = place("Value", p.val_at, dval)
        if horiz and two_pin:
            ra = va = 90  # field angle is relative to the rotated symbol -> reads horizontal
        out = [f'\t(symbol\n\t\t(lib_id "{p.lib_id}")\n\t\t(at {p.at[0]} {p.at[1]} {p.rot})']
        if p.mirror:
            out.append(f"\t\t(mirror {p.mirror})")
        out.append(f"\t\t(unit 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom {'yes' if p.in_bom else 'no'})\n\t\t(on_board yes)\n\t\t(dnp {'yes' if p.dnp else 'no'})")
        out.append(f'\t\t(uuid "{self._uuid()}")')
        ref_hidden = is_power
        val_hidden = p.hide_value
        out.append(f'\t\t(property "Reference" "{p.ref}"\n\t\t\t(at {rx:.4f} {ry:.4f} {ra})\n\t\t\t{self._fx(justify=rj, hide=ref_hidden)}\n\t\t)')
        out.append(f'\t\t(property "Value" "{p.value}"\n\t\t\t(at {vx:.4f} {vy:.4f} {va})\n\t\t\t{self._fx(justify=vj, hide=val_hidden)}\n\t\t)')
        desc = libprops.get("Description")
        std = {"Footprint": p.fields.get("Footprint", ""), "Datasheet": p.fields.get("Datasheet", "~"),
               "Description": p.fields.get("Description", desc[2] if desc else "")}
        for k, v in std.items():
            out.append(f'\t\t(property "{k}" "{_q(v)}"\n\t\t\t(at {p.at[0]} {p.at[1]} 0)\n\t\t\t{self._fx(hide=True)}\n\t\t)')
        for k, v in p.fields.items():
            if k in std or v is None:
                continue
            v = _q(v)
            out.append(f'\t\t(property "{k}" "{v}"\n\t\t\t(at {p.at[0]} {p.at[1]} 0)\n\t\t\t{self._fx(hide=True)}\n\t\t)')
        for num in p.pins:
            out.append(f'\t\t(pin "{num}"\n\t\t\t(uuid "{self._uuid()}")\n\t\t)')
        out.append(f'\t\t(instances\n\t\t\t(project "{self.project}"\n\t\t\t\t(path "/{self.root}"\n\t\t\t\t\t(reference "{p.ref}")\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
        return "\n".join(out)

    @staticmethod
    def _tx_raw(p, x, y):
        a, b, c, d = _ROT[p.rot]
        dx, dy = a * x + b * y, c * x + d * y
        if p.mirror == "x":      # mirror about the sheet x axis (after rotation)
            dy = -dy
        elif p.mirror == "y":
            dx = -dx
        return p.at[0] + dx, p.at[1] + dy

    def render(self):
        self._split_wires()
        o = ['(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")',
             f'\t(uuid "{self.root}")\n\t(paper "{self.paper}")']
        tb = [f'\t(title_block\n\t\t(title "{self.title}")']
        if self.date:
            tb.append(f'\t\t(date "{self.date}")')
        tb.append(f'\t\t(rev "{self.rev}")\n\t\t(company "{self.company}")')
        for i, c in enumerate(self.comments, 1):
            tb.append(f'\t\t(comment {i} "{c}")')
        tb.append("\t)")
        o.append("\n".join(tb))
        o.append("\t(lib_symbols")
        for sym in self.libsyms.values():
            o.append("\t\t" + dump(sym, 2))
        o.append("\t)")
        for (x, y) in self._junctions():
            o.append(f'\t(junction\n\t\t(at {x} {y})\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "{self._uuid()}")\n\t)')
        for (x, y) in self.noconn:
            o.append(f'\t(no_connect\n\t\t(at {x} {y})\n\t\t(uuid "{self._uuid()}")\n\t)')
        for a, b in self.wires:
            o.append(f'\t(wire\n\t\t(pts\n\t\t\t(xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "{self._uuid()}")\n\t)')
        for (a, b, col, fill) in self.rects:
            f = f"(fill\n\t\t\t(type color)\n\t\t\t(color {fill[0]} {fill[1]} {fill[2]} 0.12)\n\t\t)" if fill else "(fill\n\t\t\t(type none)\n\t\t)"
            o.append(f'\t(rectangle\n\t\t(start {a[0]} {a[1]})\n\t\t(end {b[0]} {b[1]})\n\t\t(stroke\n\t\t\t(width 0.2)\n\t\t\t(type dash)\n\t\t\t(color {col[0]} {col[1]} {col[2]} 1)\n\t\t)\n\t\t{f}\n\t\t(uuid "{self._uuid()}")\n\t)')
        for (s, at, size, bold, color) in self.texts:
            s = s.replace('"', "'").replace("\n", "\\n")
            bd = "\n\t\t\t\t(bold yes)" if bold else ""
            cl = f"\n\t\t\t\t(color {color[0]} {color[1]} {color[2]} 1)" if color else ""
            o.append(f'\t(text "{s}"\n\t\t(exclude_from_sim no)\n\t\t(at {at[0]} {at[1]} 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size}){bd}{cl}\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid "{self._uuid()}")\n\t)')
        for (name, (x, y), rot) in self.labels:
            just = "left bottom" if rot in (0, 90) else "right bottom"
            o.append(f'\t(label "{name}"\n\t\t(at {x} {y} {rot})\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {just})\n\t\t)\n\t\t(uuid "{self._uuid()}")\n\t)')
        for p in self.parts:
            o.append(self._part_sexpr(p))
        o.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
        return "\n".join(o)

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.render())
        return path
