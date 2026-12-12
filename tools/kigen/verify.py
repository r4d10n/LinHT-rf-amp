"""Checks that never trust the generators: KiCad's own ERC/DRC/netlist."""
import json
import os
import re
import subprocess
import tempfile


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


def netlist(sch_path):
    """{net_name: set((ref, pin))} from KiCad's netlist export."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        rc, log = run(["kicad-cli", "sch", "export", "netlist", sch_path, "-o", out])
        if not os.path.exists(out):
            raise RuntimeError(log)
        s = open(out).read()
    nets = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\n\s*\(net |\Z)', s, re.S):
        nodes = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2))
        nets[m.group(1).lstrip("/")] = set(nodes)
    return nets


def compare_netlist(sch_path, expected, ignore_refs=("#",)):
    """expected: {net: [(ref, pin), ...]}. Returns list of problems (empty = match).
    Net names must match for named nets; nets named N$... / starting with '_' in
    `expected` are matched by membership only."""
    got = netlist(sch_path)
    got = {k: {n for n in v if not n[0].startswith(ignore_refs)} for k, v in got.items()}
    got = {k: v for k, v in got.items() if v}
    probs = []
    by_node = {}
    for net, nodes in got.items():
        for n in nodes:
            by_node[n] = net
    used = set()
    for net, nodes in expected.items():
        nodes = {(str(r), str(p)) for r, p in nodes}
        names = {by_node.get(n) for n in nodes}
        if None in names:
            probs.append(f"{net}: pins missing from schematic netlist: {sorted(n for n in nodes if n not in by_node)}")
            names.discard(None)
        if len(names) > 1:
            probs.append(f"{net}: split across schematic nets {sorted(names)}")
        for g in names:
            used.add(g)
            extra = got[g] - nodes
            if extra:
                probs.append(f"{net}: schematic net '{g}' has extra pins {sorted(extra)}")
            anon = net.startswith("_") or net.startswith("N$")
            if not anon and g != net and not g.startswith("Net-("):
                probs.append(f"{net}: named '{g}' in schematic")
            if not anon and g.startswith("Net-("):
                probs.append(f"{net}: unnamed in schematic ('{g}')")
    for g in got:
        if g not in used and not g.startswith("unconnected-"):
            probs.append(f"schematic net '{g}' not in expected: {sorted(got[g])}")
    return probs


def erc(sch_path, report=None):
    """Returns (n_errors, n_warnings, list of violation dicts)."""
    report = report or os.path.splitext(sch_path)[0] + "-erc.json"
    run(["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", report, sch_path])
    data = json.load(open(report))
    v = [x for sh in data.get("sheets", []) for x in sh.get("violations", [])]
    return (sum(x["severity"] == "error" for x in v), sum(x["severity"] == "warning" for x in v), v)


def drc(pcb_path, report=None, parity=True):
    report = report or os.path.splitext(pcb_path)[0] + "-drc.json"
    cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "-o", report]
    if parity:
        cmd.append("--schematic-parity")
    run(cmd + [pcb_path])
    data = json.load(open(report))
    return data


def sch_png(sch_path, out_png, dpi=150, crop=None):
    """Plot schematic to PNG (white background). crop=(x0,y0,x1,y1) in mm."""
    d = tempfile.mkdtemp()
    run(["kicad-cli", "sch", "export", "pdf", "--no-background-color", "-o", os.path.join(d, "s.pdf"), sch_path])
    base = os.path.join(d, "p")
    cmd = ["pdftoppm", "-r", str(dpi), "-png", "-singlefile"]
    if crop:
        k = dpi / 25.4
        x0, y0, x1, y1 = crop
        cmd += ["-x", str(int(x0 * k)), "-y", str(int(y0 * k)), "-W", str(int((x1 - x0) * k)), "-H", str(int((y1 - y0) * k))]
    run(cmd + [os.path.join(d, "s.pdf"), base])
    os.replace(base + ".png", out_png)
    return out_png
