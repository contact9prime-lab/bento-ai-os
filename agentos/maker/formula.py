"""Formulas a person can read, worked out before the file is saved.

The agent writes `=[Qty]*[Price]` in a row and `=SUM([Amount])` above it, or a name it gave a number
(`=Budget-Total`). `resolve` turns those into the cells Excel wants; `Book.value` works every formula
out here, so a phone's preview (which never calculates) shows real numbers and a formula that can't
work is told to the agent instead of arriving as #NAME? on somebody's screen."""
from __future__ import annotations

import datetime
import math
import re

TOKEN = re.compile(r"""\s*(?:(?P<num>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)|(?P<str>"(?:[^"]|"")*")|(?P<ref>(?:'[^']+'|[A-Za-z_][\w.]*)?!?\$?[A-Z]{1,3}\$?\d{1,6}(?::\$?[A-Z]{1,3}\$?\d{1,6})?)(?![\w(])"""
                   r"""|(?P<name>[A-Za-z_][\w.]*)|(?P<op><>|>=|<=|[-+*/^&=<>(),;%]))""")
EPOCH = datetime.date(1899, 12, 30)


class Bad(ValueError):
    pass


def col_n(s: str) -> int:
    n = 0
    for c in s:
        n = n * 26 + ord(c) - 64
    return n - 1


def flat(v) -> list:
    return [y for x in v for y in flat(x)] if isinstance(v, list) else [v]


def nums(args) -> list[float]:
    return [float(x) for x in flat(list(args)) if isinstance(x, (int, float)) and not isinstance(x, bool)]


def test(v, crit) -> bool:
    m = re.match(r"^(<>|>=|<=|>|<|=)(.*)$", str(crit))
    op, want = (m.group(1), m.group(2)) if m else ("=", crit)
    try:
        a, b = float(v), float(want)
    except (TypeError, ValueError):
        a, b = str(v if v is not None else "").lower(), str(want).lower()
        if op in ("=", "<>") and ("*" in b or "?" in b):
            hit = bool(re.fullmatch(re.escape(b).replace(r"\*", ".*").replace(r"\?", "."), a))
            return hit if op == "=" else not hit
    return {"=": a == b, "<>": a != b, ">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]


def _pmt(r, n, pv, fv=0.0, *_):
    return -(pv + fv) / n if not r else -(pv * (1 + r) ** n + fv) * r / ((1 + r) ** n - 1)


def _ifs(vals, pairs):
    keep = [True] * len(vals)
    for rng, crit in zip(pairs[::2], pairs[1::2], strict=False):
        for i, v in enumerate(flat(rng)[:len(vals)]):
            keep[i] = keep[i] and test(v, crit)
    return [v for v, k in zip(vals, keep, strict=True) if k]


def _look(want, table, col, *_):
    for row in table:
        if test(row[0], want):
            return row[int(col) - 1]
    raise Bad("#N/A")


FUNCS = {
    "SUM": lambda *a: sum(nums(a)), "AVERAGE": lambda *a: sum(nums(a)) / len(nums(a)), "MIN": lambda *a: min(nums(a), default=0), "MAX": lambda *a: max(nums(a), default=0),
    "COUNT": lambda *a: len(nums(a)), "COUNTA": lambda *a: len([x for x in flat(list(a)) if x not in (None, "")]), "ABS": lambda x: abs(x), "INT": lambda x: math.floor(x),
    "ROUND": lambda x, n=0: math.copysign(math.floor(abs(x) * 10 ** n + .5) / 10 ** n, x), "ROUNDUP": lambda x, n=0: math.copysign(math.ceil(abs(x) * 10 ** n - 1e-9) / 10 ** n, x),
    "ROUNDDOWN": lambda x, n=0: math.copysign(math.floor(abs(x) * 10 ** n + 1e-9) / 10 ** n, x), "SQRT": lambda x: math.sqrt(x), "POWER": lambda x, y: x ** y, "MOD": lambda x, y: x % y,
    "AND": lambda *a: all(flat(list(a))), "OR": lambda *a: any(flat(list(a))), "NOT": lambda x: not x, "TODAY": lambda: (datetime.date.today() - EPOCH).days,
    "SUMIF": lambda r, c, s=None: sum(nums([v for k, v in zip(flat(r), flat(s if s is not None else r), strict=False) if test(k, c)])), "COUNTIF": lambda r, c: len([1 for v in flat(r) if test(v, c)]),
    "SUMIFS": lambda s, *p: sum(nums(_ifs(flat(s), p))), "COUNTIFS": lambda *p: len(_ifs(flat(p[0]), p)),
    "AVERAGEIF": lambda r, c, s=None: (lambda v: sum(v) / len(v))(nums([v for k, v in zip(flat(r), flat(s if s is not None else r), strict=False) if test(k, c)])),
    "SUMPRODUCT": lambda *a: sum(math.prod(float(x or 0) for x in t) for t in zip(*(flat(v) for v in a), strict=False)), "PMT": _pmt, "MEDIAN": lambda *a: sorted(nums(a))[len(nums(a)) // 2],
    "VLOOKUP": _look, "LEN": lambda s: len(str(s)), "UPPER": lambda s: str(s).upper(), "LOWER": lambda s: str(s).lower(), "TRIM": lambda s: " ".join(str(s).split()),
    "CONCATENATE": lambda *a: "".join(text(x) for x in flat(list(a))), "CONCAT": lambda *a: "".join(text(x) for x in flat(list(a))),
    "DATE": lambda y, m, d: (datetime.date(int(y), int(m), int(d)) - EPOCH).days, "YEAR": lambda x: (EPOCH + datetime.timedelta(int(x))).year,
    "MONTH": lambda x: (EPOCH + datetime.timedelta(int(x))).month, "DAY": lambda x: (EPOCH + datetime.timedelta(int(x))).day, "DAYS": lambda a, b: a - b,
}
LAZY = ("IF", "IFERROR", "IFS")


def text(v) -> str:
    return "" if v is None else "TRUE" if v is True else "FALSE" if v is False else f"{v:g}" if isinstance(v, float) else str(v)


class Book:
    """Every cell of every sheet: {(sheet, col, row): value or '=formula'}, and the names somebody gave to one."""

    def __init__(self):
        self.cells, self.names, self.done, self.busy = {}, {}, {}, set()

    def value(self, sheet: str, c: int, r: int):
        k = (sheet, c, r)
        if k in self.done:
            return self.done[k]
        v = self.cells.get(k)
        if isinstance(v, str) and v.startswith("="):
            if k in self.busy:
                raise Bad("it goes round in a circle")
            self.busy.add(k)
            try:
                v = Parser(self, sheet, v[1:]).run()
            finally:
                self.busy.discard(k)
        self.done[k] = v
        return v


class Parser:
    def __init__(self, book: Book, sheet: str, src: str):
        self.b, self.sheet, self.toks, at = book, sheet, [], 0
        while at < len(src):
            m = TOKEN.match(src, at)
            if not m or m.end() == at:
                if not src[at:].strip():
                    break
                raise Bad(f"“{src[at:at + 12]}” isn't understood")
            self.toks.append((m.lastgroup, m.group(m.lastgroup)))
            at = m.end()
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("", "")

    def take(self, v=None):
        t = self.peek()
        if v is not None and t[1] != v:
            raise Bad(f"a “{v}” is missing")
        self.i += 1
        return t

    def run(self):
        v = self.compare(True)
        if self.i < len(self.toks):
            raise Bad(f"“{self.peek()[1]}” is where it shouldn't be")
        return v[0][0] if isinstance(v, list) else v

    def _bin(self, nxt, ops, go):
        a = nxt(go)
        while self.peek()[0] == "op" and self.peek()[1] in ops:
            op = self.take()[1]
            b = nxt(go)
            if go:
                a = self.op(op, a, b)
        return a

    def op(self, op, a, b):
        a, b = (x[0][0] if isinstance(x, list) else x for x in (a, b))
        if op == "&":
            return text(a) + text(b)
        if op in ("=", "<>", ">", "<", ">=", "<="):
            if isinstance(a, str) != isinstance(b, str) and a is not None and b is not None:
                return op in ("<>", "<" if isinstance(b, str) else ">")
            a, b = ("" if x is None and isinstance(y, str) else 0 if x is None else x.lower() if isinstance(x, str) else x for x, y in ((a, b), (b, a)))
            return {"=": a == b, "<>": a != b, ">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]
        try:
            a, b = (float(x or 0) for x in (a, b))
        except (TypeError, ValueError):
            raise Bad("it does sums with words") from None
        if op == "/" and not b:
            raise Bad("it divides by zero")
        return a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b if op == "/" else a ** b

    def compare(self, go):
        return self._bin(self.join, ("=", "<>", ">", "<", ">=", "<="), go)

    def join(self, go):
        return self._bin(self.add, ("&",), go)

    def add(self, go):
        return self._bin(self.mul, ("+", "-"), go)

    def mul(self, go):
        return self._bin(self.power, ("*", "/"), go)

    def power(self, go):
        return self._bin(self.unary, ("^",), go)

    def unary(self, go):
        if self.peek()[1] in ("-", "+"):
            s = self.take()[1]
            v = self.unary(go)
            return self.op("*", -1.0 if s == "-" else 1.0, v) if go else 0
        v = self.atom(go)
        while self.peek()[1] == "%":
            self.take()
            v = self.op("/", v, 100.0) if go else 0
        return v

    def atom(self, go):
        kind, v = self.take()
        if kind == "num":
            return float(v)
        if kind == "str":
            return v[1:-1].replace('""', '"')
        if v == "(":
            x = self.compare(go)
            self.take(")")
            return x
        if kind == "ref":
            return self.ref(v) if go else 0
        if kind == "name":
            if self.peek()[1] == "(":
                return self.call(v.upper(), go)
            if v.upper() in ("TRUE", "FALSE"):
                return v.upper() == "TRUE"
            at = next((x for n, x in self.b.names.items() if n.lower() == v.lower()), None)
            if at is None:
                raise Bad(f"nothing here is called “{v}”")
            return self.b.value(*at) if go else 0
        raise Bad(f"“{v or 'the end'}” is where a number should be")

    def ref(self, v: str):
        sheet, _, at = v.rpartition("!")
        sheet = sheet.strip("'") or self.sheet
        if sheet not in {k[0] for k in self.b.cells}:
            raise Bad(f"there is no sheet called “{sheet}”")
        ends = [re.fullmatch(r"([A-Z]+)(\d+)", x) for x in at.replace("$", "").split(":")]
        c0, r0 = col_n(ends[0][1]), int(ends[0][2])
        if len(ends) == 1:
            return self.b.value(sheet, c0, r0)
        c1, r1 = col_n(ends[1][1]), int(ends[1][2])
        return [[self.b.value(sheet, c, r) for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)]

    def call(self, f: str, go):
        self.take("(")
        args, first = [], None
        if self.peek()[1] != ")":
            while True:
                n = len(args)
                live = go
                if f == "IF" and n:
                    live = go and (bool(first) if n == 1 else not first)
                if f in ("IFERROR",):
                    at = self.i
                    try:
                        x = self.compare(live and (n == 0 or first is None))
                    except (Bad, ValueError, ArithmeticError, IndexError):
                        self.i, x = at, None
                        self.compare(False)
                    first = x if n == 0 else first
                else:
                    x = self.compare(live)
                    if n == 0:
                        first = x[0][0] if isinstance(x, list) and f == "IF" else x
                args.append(x)
                if self.peek()[1] in (",", ";"):
                    self.take()
                    continue
                break
        self.take(")")
        if not go:
            return 0
        if f == "IF":
            return args[1] if first else (args[2] if len(args) > 2 else False)
        if f == "IFERROR":
            return args[0] if args[0] is not None else (args[1] if len(args) > 1 else "")
        if f not in FUNCS:
            raise Bad(f"{f} isn't one of the functions Bento can check")
        try:
            return FUNCS[f](*args)
        except Bad:
            raise
        except ZeroDivisionError:
            raise Bad("it divides by zero") from None
        except (TypeError, ValueError, OverflowError, IndexError):
            raise Bad(f"{f} was given something it can't use") from None
