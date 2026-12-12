"""Minimal S-expression reader/writer for KiCad files.

Atoms are kept as `Sym` (bare token) or `str` (quoted string) so files
round-trip with the right quoting.
"""


class Sym(str):
    """A bare (unquoted) token."""
    __slots__ = ()


def parse(text):
    pos = 0
    n = len(text)
    stack = [[]]
    while pos < n:
        ch = text[pos]
        if ch in " \t\r\n":
            pos += 1
        elif ch == "(":
            new = []
            stack[-1].append(new)
            stack.append(new)
            pos += 1
        elif ch == ")":
            stack.pop()
            pos += 1
        elif ch == '"':
            pos += 1
            out = []
            while text[pos] != '"':
                if text[pos] == "\\":
                    pos += 1
                    out.append({"n": "\n", "t": "\t"}.get(text[pos], text[pos]))
                else:
                    out.append(text[pos])
                pos += 1
            pos += 1
            stack[-1].append("".join(out))
        else:
            start = pos
            while pos < n and text[pos] not in ' \t\r\n()"':
                pos += 1
            stack[-1].append(Sym(text[start:pos]))
    return stack[0][0]


def _atom(a):
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, str):
        return '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(a, float):
        s = f"{a:.6f}".rstrip("0").rstrip(".")
        return s if s not in ("-0", "") else "0"
    return str(a)


def dump(node, indent=0):
    if not isinstance(node, list):
        return _atom(node)
    simple = all(not isinstance(c, list) for c in node)
    if simple:
        return "(" + " ".join(_atom(c) for c in node) + ")"
    pad = "\t" * (indent + 1)
    out = ["(" + _atom(node[0])]
    i = 1
    while i < len(node) and not isinstance(node[i], list):
        out[0] += " " + _atom(node[i])
        i += 1
    for c in node[i:]:
        out.append(pad + dump(c, indent + 1))
    out.append("\t" * indent + ")")
    return "\n".join(out)


def find(node, name):
    """First child list whose head is `name`."""
    for c in node:
        if isinstance(c, list) and c and c[0] == name:
            return c
    return None


def find_all(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def S(*items):
    """Build a list; bare python strings passed through `Sym` by the caller."""
    return list(items)
