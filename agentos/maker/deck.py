"""Slides: a closed set of kinds, each laid out by hand so any words land well.

The agent says what a slide is and what it says; this file decides where everything goes, how large
it can be and still fit, and when a slide has too much on it (said back, never cut in silence).
Sizes are inches on a 13.333 x 7.5 slide."""
from __future__ import annotations

import re

from . import canvas, charts, look, maps
from .canvas import Page, para

W, H = 13.333, 7.5
M = .8
KINDS = ("cover", "section", "statement", "points", "numbers", "steps", "compare", "chart", "table", "map", "quote", "image", "close")
ALIAS = {"title": "cover", "bullets": "points", "list": "points", "text": "points", "content": "points", "cards": "points", "agenda": "points",
         "stats": "numbers", "metrics": "numbers", "kpi": "numbers", "process": "steps", "timeline": "steps", "versus": "compare", "comparison": "compare",
         "graph": "chart", "picture": "image", "photo": "image", "end": "close", "closing": "close", "ask": "close", "cta": "close", "divider": "section"}
MAX_SLIDES = 40


def s_(v, n: int = 400) -> str:
    return re.sub(r"[ \t]+", " ", str(v if v is not None else "")).strip()[:n]


def items(v, most: int, tn: int = 90, xn: int = 260) -> list[dict]:
    out = []
    for x in (v if isinstance(v, list) else [])[:most]:
        if isinstance(x, dict):
            t = s_(x.get("title") or x.get("label") or x.get("name") or x.get("when"), tn)
            b = s_(x.get("text") or x.get("detail") or x.get("note") or x.get("body"), xn)
            d = {"title": t or b[:tn], "text": b if t else "", "value": s_(x.get("value"), 24)}
        else:
            t = s_(x, 220)
            m = re.match(r"^\*\*(.{2,70}?)\*\*[:. ]+(.+)$", t) or re.match(r"^([^:]{2,48}): (.{12,})$", t)
            d = {"title": m.group(1), "text": m.group(2), "value": ""} if m else {"title": t, "text": "", "value": ""}
        if d["title"] or d["value"]:
            out.append(d)
    return out


def clean(raw, said: list) -> list[dict]:
    """The slides as asked for, read field by field. What can't be kept is said."""
    out = []
    for i, x in enumerate((raw if isinstance(raw, list) else [])[:MAX_SLIDES], 1):
        if not isinstance(x, dict):
            said.append(f"slide {i} is not a slide; left out")
            continue
        k = str(x.get("kind") or x.get("type") or "").lower()
        k = ALIAS.get(k, k)
        if k not in KINDS:
            k = next((g for g in ("chart", "table", "quote") if x.get(g)), "numbers" if x.get("numbers") else "points" if x.get("points") else "statement")
        d = {"kind": k, "title": s_(x.get("title"), 160), "text": s_(x.get("text") or x.get("subtitle") or x.get("body"), 700),
             "note": s_(x.get("note"), 200), "source": s_(x.get("source"), 200), "say": s_(x.get("say") or x.get("notes"), 2000),
             "image": x.get("image") if isinstance(x.get("image"), str) else "", "whole": bool(x.get("whole"))}
        rows = x.get("points") or x.get("items") or x.get("numbers") or x.get("steps") or x.get("bullets")
        if k in ("points", "numbers", "steps", "close", "statement", "cover"):
            most = {"points": 8, "numbers": 6, "steps": 8}.get(k, 5)
            d["items"] = items(rows, most)
            if isinstance(rows, list) and len(rows) > most:
                said.append(f"slide {i} shows {most} at most; {len(rows) - most} left out. Split it in two")
            if k in ("points", "numbers", "steps") and not d["items"]:
                k = d["kind"] = "statement" if d["text"] or d["title"] else ""
        if k == "compare":
            d["sides"] = []
            for side in (x.get("sides") or [x.get("left"), x.get("right")])[:2]:
                if isinstance(side, dict):
                    d["sides"].append({"title": s_(side.get("title"), 80), "text": s_(side.get("text"), 200),
                                       "items": [(q["title"] + (": " + q["text"] if q["text"] else "")) for q in items(side.get("points") or side.get("items"), 6)]})
            d["pick"] = {"left": 0, "right": 1, 0: 0, 1: 1}.get(x.get("pick"), None)
            if len(d["sides"]) < 2:
                said.append(f"slide {i} compares two sides and has {len(d['sides'])}; left out")
                continue
        if k == "chart":
            d["chart"] = charts.clean(x.get("chart") if isinstance(x.get("chart"), dict) else x, said)
            if not d["chart"]:
                continue
        if k == "map":
            d["map"] = maps.clean(x, said)
            if not d["map"]:
                said.append(f"slide {i} is a map with no places; left out")
                continue
        if k == "table":
            tb = x.get("table") if isinstance(x.get("table"), dict) else x
            d["table"] = table(tb.get("columns"), tb.get("rows"), tb.get("total"), tb.get("highlight"))
            if not d["table"]:
                said.append(f"slide {i} is a table with no rows; left out")
                continue
        if k == "quote":
            d["text"] = d["text"] or s_(x.get("quote"), 400) or d["title"]
            d["by"] = s_(x.get("by") or x.get("author"), 120)
        if k:
            out.append(d)
    if isinstance(raw, list) and len(raw) > MAX_SLIDES:
        said.append(f"a deck holds {MAX_SLIDES} slides; the rest were left out")
    return out


def table(columns, rows, total=False, highlight=None) -> dict | None:
    cols = [s_(c, 60) for c in (columns or [])][:8]
    body = [[s_(c, 160) for c in (r if isinstance(r, list) else r.values() if isinstance(r, dict) else [r])][:8] for r in (rows or [])][:200]
    if not cols or not body:
        return None
    n = len(cols)
    body = [r + [""] * (n - len(r)) for r in (r[:n] for r in body)]
    num = [all(charts.num(re.sub(r"[^\d.,%₹$€£+-]", "", r[j]) or "x") is not None or not r[j] or r[j] in ("-", "–") for r in body) and
           sum(ch.isdigit() for r in body for ch in r[j]) * 2 >= sum(len(r[j].replace(" ", "")) for r in body) and any(r[j] for r in body) for j in range(n)]
    hi = highlight if isinstance(highlight, int) and not isinstance(highlight, bool) else next(
        (i for i, r in enumerate(body, 1) if highlight and str(highlight).lower() == r[0].lower()), None)
    return {"columns": cols, "rows": body, "align": ["r" if num[j] and j else "l" for j in range(n)], "total": bool(total), "highlight": hi}


def size_table(t: dict, w: float, size: float, least: float = .4) -> dict:
    """Column widths from what is in them, and each row as tall as its words need."""
    every = [t["columns"], *t["rows"]]
    n = len(t["columns"])
    want = [max(look.width(r[j], size, i == 0) for i, r in enumerate(every)) + .24 for j in range(n)]
    word = [max((look.width(x, size, True) for r in every for x in r[j].split() or [""]), default=0) + .24 for j in range(n)]
    if sum(want) <= w:
        extra = (w - sum(want)) / n
        ws = [x + extra for x in want]
    else:
        room, lo = w - sum(min(a, b) for a, b in zip(word, want, strict=True)), [min(a, b) for a, b in zip(word, want, strict=True)]
        over = [max(0.0, x - y) for x, y in zip(want, lo, strict=True)]
        ws = [lo[j] + max(0.0, room) * over[j] / (sum(over) or 1) for j in range(n)]
        k = w / sum(ws)
        ws = [x * k for x in ws]
    hs = [max(least, max(look.height(c, ws[j] - .22, size, i == 0 or j == 0) for j, c in enumerate(r)) + .16) for i, r in enumerate(every)]
    return {**t, "size": size, "widths": ws, "heights": hs}


# ---------------------------------------------------------------- the slides

class Deck:
    def __init__(self, title: str, t: dict, slides: list[dict], pics: dict, said: list, by: str = "", date: str = "", pov: str = ""):
        self.title, self.t, self.raw, self.pics, self.said, self.by, self.date, self.pov = title, t, slides, pics, said, by, date, pov
        self.pages: list[Page] = []
        self.section = 0
        for i, d in enumerate(slides, 1):
            self.i, self.n = i, len(slides)
            p = getattr(self, "k_" + d["kind"])(d)
            for q in p if isinstance(p, list) else [p]:
                q.notes = d["say"]
                self.pages.append(q)
        n = 0
        for q in self.pages:
            n += 1
            if getattr(q, "foot", None) is not None:
                q.text(M, H - .52, 9.6, .25, para(q.foot, 10, t["soft"]))
                q.text(W - M - 1.5, H - .52, 1.5, .25, para(str(n), 10, t["soft"], align="r"))

    def warn(self, what: str) -> None:
        self.said.append(f"slide {self.i} ({(self.raw[self.i - 1]['title'] or self.raw[self.i - 1]['kind'])[:40]}): {what}")

    def pic(self, d: dict):
        return self.pics.get(d.get("image") or "")

    def head(self, d: dict, w: float = W - 2 * M, x: float = M) -> tuple[Page, float]:
        """A page with its title: large and at the left, two lines at most. Returns where the rest begins."""
        t, p = self.t, Page(self.t, W, H)
        p.foot = d["source"] and f"Source: {d['source']}" or self.title
        y = .72
        if d["title"]:
            size, ok = look.fit(d["title"], w, 1.15, 32, 22, True, 1.16)
            if not ok:
                self.warn("the title is too long; one line says it better")
            h = look.height(d["title"], w, size, True, 1.16)
            p.text(x, y, w, h + .05, para(d["title"], size, t["ink"], True, "head"), title=True)
            y += h + .12
        return p, y

    def lead(self, p: Page, d: dict, y: float, w: float = W - 2 * M, x: float = M) -> float:
        if not d["text"]:
            return y + .3
        size, ok = look.fit(d["text"], w, .95, 17, 13)
        if not ok:
            self.warn("the line under the title is too long")
        h = look.height(d["text"], w, size)
        p.text(x, y, w, h + .05, para(d["text"], size, self.t["soft"]))
        return y + h + .38

    def k_cover(self, d: dict) -> Page:
        t, img = self.t, self.pic(d)
        p = Page(t, W, H, t["deep"])
        if img:
            p.image(*img, W * .54, 0, W * .46, H, d["title"])
            w = W * .54 - M - .6
        else:
            p.oval(9.1, -2.4, 7.4, look.mix(t["deep"], t["accent"], .55))
            p.oval(10.9, 2.7, 6.2, t["accent"])
            p.oval(8.7, 4.7, 2.0, look.mix(t["deep"], t["on_deep"], .82))
            w = 7.7
        title = d["title"] or self.title
        size, ok = look.fit(title, w, 2.9, 56, 30, True, 1.16)
        if not ok:
            self.warn("the title is too long for a cover")
        th = look.height(title, w, size, True, 1.16)
        sub, sh, ss = d["text"], 0.0, 20.0
        if sub:
            ss, ok = look.fit(sub, w, 1.5, 21, 15)
            sh = look.height(sub, w, ss) + .35
            if not ok:
                self.warn("the line under the title is too long")
        y = max(1.1, (H - th - sh) / 2 - .1)
        p.rect(M, y - .42, .75, .09, t["accent"] if look.contrast(t["accent"], t["deep"]) > 1.6 else t["on_deep"])
        p.text(M, y, w, th + .05, para(title, size, t["on_deep"], True, "head"), title=True)
        if sub:
            p.text(M, y + th + .3, w, sh, para(sub, ss, t["deep_soft"]))
        by = " · ".join(x for x in (d["note"] or self.by, self.date) if x)
        p.text(M, H - .95, w, .3, para(by, 13, t["deep_soft"]))
        return p

    def k_section(self, d: dict) -> Page:
        t, self.section = self.t, self.section + 1
        p = Page(t, W, H, t["accent"])
        big = look.mix(t["accent"], t["on"], .22)
        p.text(W - 5.4, .1, 5, 4.6, para(str(self.section), 300, big, True, "head", "r"))
        size, _ = look.fit(d["title"], 8.8, 2.4, 48, 28, True, 1.16)
        h = look.height(d["title"], 8.8, size, True, 1.16)
        p.text(M, H - 1.5 - h - (.9 if d["text"] else 0), 8.8, h + .05, para(d["title"], size, t["on"], True, "head"), title=True)
        if d["text"]:
            s, ok = look.fit(d["text"], 8.4, .9, 19, 14)
            p.text(M, H - 2.1, 8.4, 1, para(d["text"], s, look.mix(t["on"], t["accent"], .12)))
        return p

    def k_statement(self, d: dict) -> Page:
        t, img = self.t, self.pic(d)
        words, small = (d["title"], d["text"]) if d["title"] else (d["text"], "")
        p = Page(t, W, H, t["panel"])
        p.foot = d["source"] and f"Source: {d['source']}" or self.title
        w = 6.0 if img else 10.4
        if img:
            p.image(*img, W * .58, 0, W * .42, H, words)
        size, ok = look.fit(words, w, 3.4, 46, 24, True, 1.16)
        if not ok:
            self.warn("one statement is one sentence; this is longer")
        h = look.height(words, w, size, True, 1.16)
        s2, sh = 18.0, 0.0
        if small:
            s2, ok = look.fit(small, w, 1.6, 19, 14)
            sh = look.height(small, w, s2) + .35
            if not ok:
                self.warn("the words under the statement are too long")
        y = (H - h - sh) / 2 - .1
        p.rect(M, y + .08, .09, h + sh - .1, t["accent"])
        p.text(M + .45, y, w, h + .05, para(words, size, t["ink"], True, "head"), title=True)
        if small:
            p.text(M + .45, y + h + .28, w, sh, para(small, s2, t["soft"]))
        return p

    def k_points(self, d: dict) -> Page:
        t, its, img = self.t, d["items"], self.pic(d)
        if img or not any(q["text"] for q in its):
            return self._list(d, its, img)
        p, y = self.head(d)
        y = self.lead(p, d, y)
        n = len(its)
        cols = n if n <= 3 else 2 if n == 4 else 3 if n <= 6 else 4
        rows, gap = -(-n // cols), .35
        cw = (W - 2 * M - gap * (cols - 1)) / cols
        room = (H - .85 - y - .3 * (rows - 1)) / rows
        pad = .3
        ts = min(look.fit(q["title"], cw - 2 * pad, 1.0, 24 if cols < 4 else 18, 14, True)[0] for q in its)
        top = max(look.height(q["title"], cw - 2 * pad, ts, True) for q in its)
        ok_, bs = True, 19.0 if cols < 4 else 16.0
        for q in its:
            s, ok = look.fit(q["text"], cw - 2 * pad, room - top - 2 * pad - .4, bs, 11.5)
            bs, ok_ = min(bs, s), ok_ and ok
        if not ok_:
            self.warn("too many words on the cards; shorten them or split the slide")
        body = max(look.height(q["text"], cw - 2 * pad, bs) for q in its)
        ch = min(room, max(top + body + 2 * pad + .45, 3.0 if rows == 1 else 1.8))
        y += max(0, (H - .95 - y - rows * ch - .3 * (rows - 1)) * .38)
        for i, q in enumerate(its):
            r, c = divmod(i, cols)
            x, yy = M + c * (cw + gap), y + r * (ch + .3)
            p.rect(x, yy, cw, ch, t["panel"], r=.12)
            p.rect(x + pad, yy + pad - .02, .42, .07, t["accent"])
            p.text(x + pad, yy + pad + .2, cw - 2 * pad, top + .05, para(q["title"], ts, t["ink"], True, "head"))
            p.text(x + pad, yy + pad + .3 + top, cw - 2 * pad, ch - top - pad - .35, para(q["text"], bs, t["soft"]))
        return p

    def _list(self, d: dict, its: list, img) -> Page:
        """Short lines: the title down the left, the list at the right with a rule between, or a picture."""
        t = self.t
        p = Page(t, W, H)
        p.foot = d["source"] and f"Source: {d['source']}" or self.title
        if img:
            p.image(*img, W * .6, 0, W * .4, H, d["title"])
            q, y = self.head(d, W * .6 - M - .6)
            q.items = p.items + q.items
            p, y = q, self.lead(q, d, y, W * .6 - M - .6)
            x, w = M, W * .6 - M - .6
        else:
            lw = 4.1
            size, ok = look.fit(d["title"], lw, 3.2, 34, 22, True, 1.16)
            h = look.height(d["title"], lw, size, True, 1.16)
            p.rect(M, .84, .75, .09, t["accent"])
            p.text(M, 1.15, lw, h + .05, para(d["title"], size, t["ink"], True, "head"), title=True)
            if d["text"]:
                s, _ = look.fit(d["text"], lw, 2.0, 16, 12.5)
                p.text(M, 1.15 + h + .25, lw, 2.1, para(d["text"], s, t["soft"]))
            x, w, y = M + lw + .9, W - 2 * M - lw - .9, .9
        room = H - .95 - y
        for size in (24, 22, 20, 18, 16, 15, 14, 13):
            hs = [look.height(q["title"], w - .7, size, bool(q["text"])) + (look.height(q["text"], w - .7, size * .78) + .06 if q["text"] else 0) for q in its]
            pad = min(.36, max(.13, (room - sum(hs)) / len(its) / 2))
            if sum(hs) + 2 * .13 * len(its) <= room:
                break
        else:
            self.warn("the list is too long for one slide")
        yy = y + (max(0, room - sum(hs) - 2 * pad * len(its)) * (.0 if img else .32))
        for i, q in enumerate(its):
            if i:
                p.rule(x, yy, w)
            p.text(x, yy + pad, .55, hs[i], para(str(i + 1), size * .8, t["word"], True, "head"))
            ps = [para(q["title"], size, t["ink"], bool(q["text"]), after=3 if q["text"] else 0)]
            if q["text"]:
                ps.append(para(q["text"], size * .78, t["soft"]))
            p.text(x + .65, yy + pad - .02, w - .65, hs[i] + .05, ps)
            yy += hs[i] + 2 * pad
        return p

    def k_numbers(self, d: dict) -> Page:
        t, its = self.t, d["items"]
        p, y = self.head(d)
        y = self.lead(p, d, y)
        n = len(its)
        cols = n if n <= 4 else 3
        rows, gap = -(-n // cols), .5
        cw = (W - 2 * M - gap * (cols - 1)) / cols
        big = 80 if rows == 1 else 50
        for q in its:
            v = q["value"] or q["title"]
            while big > 22 and look.width(v, big, True) > cw:
                big -= 1
        bh = big * 1.1 / 72
        block = max(bh + .15 + look.height(q["title"], cw, 19, True) + (look.height(q["text"], cw, 15) + .08 if q["text"] else 0) for q in its) + .3
        y += max(0, (H - 1.0 - y - rows * block - .35 * (rows - 1)) * .4)
        for i, q in enumerate(its):
            r, c = divmod(i, cols)
            x, yy = M + c * (cw + gap), y + r * (block + .35)
            p.rule(x, yy, cw, t["ink"], 1.5)
            p.text(x, yy + .22, cw, bh, para(q["value"] or q["title"], big, t["word"], True, "head"))
            ps = [para(q["title"], 19, t["ink"], True, after=4)] if q["value"] else []
            if q["text"]:
                ps.append(para(q["text"], 15, t["soft"]))
            p.text(x, yy + .3 + bh, cw, block - bh - .3, ps)
        return p

    def k_steps(self, d: dict) -> Page:
        t, its = self.t, d["items"]
        n = len(its)
        if n > 5:
            return self._list(d, its, None)
        p, y = self.head(d)
        y = self.lead(p, d, y)
        gap = .4
        cw = (W - 2 * M - gap * (n - 1)) / n
        ts = min(look.fit(q["title"], cw, 1.1, 24 if n < 5 else 19, 13, True)[0] for q in its)
        th = max(look.height(q["title"], cw, ts, True) for q in its)
        bs, good = 18.0 if n < 5 else 15.5, True
        for q in its:
            s, ok = look.fit(q["text"], cw, H - 1.0 - y - 1.1 - th, bs, 11.5)
            bs, good = min(bs, s), good and ok
        if not good:
            self.warn("the steps have too many words")
        bh = max(look.height(q["text"], cw, bs) for q in its)
        y += max(0, (H - 1.0 - y - 1.05 - th - bh) * .42)
        dot = .72
        p.rule(M + dot / 2, y + dot / 2, (cw + gap) * (n - 1), t["accent"], 2)
        for i, q in enumerate(its):
            x = M + i * (cw + gap)
            p.oval(x, y, dot, t["accent"])
            p.text(x, y, dot, dot, para(str(i + 1), 21, t["on"], True, "head", "ctr"), "ctr")
            p.text(x, y + dot + .3, cw, th + .05, para(q["title"], ts, t["ink"], True, "head"))
            p.text(x, y + dot + .4 + th, cw, bh + .1, para(q["text"], bs, t["soft"]))
        return p

    def k_compare(self, d: dict) -> Page:
        t = self.t
        p, y = self.head(d)
        y = self.lead(p, d, y)
        cw, pad = (W - 2 * M - .4) / 2, .42
        size, good = 20.0, False
        while size >= 12 and not good:
            hs = [[look.height(x, cw - 2 * pad - .3, size) + .17 for x in s["items"]] for s in d["sides"]]
            tall = [sum(h) + (look.height(s["text"], cw - 2 * pad, size) + .15 if s["text"] else 0) for h, s in zip(hs, d["sides"], strict=True)]
            good = max(tall) <= H - .95 - y - 1.35
            size -= 0 if good else .5
        if not good:
            self.warn("the two sides have too many words")
        ch = min(H - .95 - y, max(max(tall) + 1.45, 3.0))
        for i, s in enumerate(d["sides"]):
            x, dark = M + i * (cw + .4), d["pick"] == i
            bg, ink, soft = (t["deep"], t["on_deep"], t["deep_soft"]) if dark else (t["panel"], t["ink"], t["ink"])
            p.rect(x, y, cw, ch, bg, r=.14)
            p.text(x + pad, y + .36, cw - 2 * pad, .55, para(s["title"], look.fit(s["title"], cw - 2 * pad, .55, 24, 14, True)[0], ink, True, "head"))
            p.rule(x + pad, y + .98, cw - 2 * pad, look.mix(bg, ink, .25))
            yy = y + 1.18
            if s["text"]:
                h = look.height(s["text"], cw - 2 * pad, size)
                p.text(x + pad, yy, cw - 2 * pad, h + .05, para(s["text"], size, soft))
                yy += h + .15
            for j, q in enumerate(s["items"]):
                p.oval(x + pad, yy + size / 72 * .42, .1, t["accent"] if look.contrast(t["accent"], bg) > 1.8 else ink)
                p.text(x + pad + .3, yy, cw - 2 * pad - .3, hs[i][j], para(q, size, soft))
                yy += hs[i][j]
        return p

    def k_chart(self, d: dict) -> Page:
        t = self.t
        p, y = self.head(d)
        w = W - 2 * M
        side = d["text"]
        if side and len(side) > 110:
            w = 7.9
            sw = W - 2 * M - w - .55
            s, ok = look.fit(side, sw - .1, H - 1.3 - y, 18, 13)
            if not ok:
                self.warn("too many words beside the chart")
            p.rect(M + w + .5, y + .35, .06, look.height(side, sw - .2, s) + .1, t["accent"])
            p.text(M + w + .75, y + .38, sw - .2, H - 1.3 - y, para(side, s, t["ink"]))
            y += .25
        else:
            y = self.lead(p, d, y)
        ch = H - .95 - y
        if d["chart"]["type"] == "pie":
            c, vals = d["chart"], d["chart"]["series"][0]["values"]
            tot, dia = sum(v or 0 for v in vals) or 1, min(ch, w * .5)
            p.chart(M, y, dia, dia, c)
            lx, row = M + dia + .7, min(1.15, dia / len(vals))
            yy = y + (dia - row * len(vals)) / 2
            for j, v in enumerate(vals):
                p.rect(lx, yy + .09, .22, .22, t["series"][j], r=.04)
                p.text(lx + .42, yy, w - dia - 1.2, row, [para(c["labels"][j], 19, t["ink"], True, after=2),
                                                         para(f"{charts.say(v, c['unit'])}  ·  {(v or 0) / tot * 100:.0f}%", 15, t["soft"])])
                yy += row
            return p
        if d["chart"]["type"] == "row":
            ch = min(ch, .62 * len(d["chart"]["labels"]) * max(1, .7 * len(d["chart"]["series"])) + .5)
        p.chart(M, y, w, ch, d["chart"])
        return p

    def k_map(self, d: dict) -> Page:
        t, m = self.t, d["map"]
        p, y = self.head(d)
        y = self.lead(p, d, y)
        rows = m["places"] or m["regions"]
        side = 4.1
        w, h = W - 2 * M - side - .45, H - .95 - y
        g = maps.draw(m["places"], [r["label"] for r in m["regions"]], w, h, self.pov)
        p.rect(M, y, w, h, look.mix(t["bg"], t["accent"], .06), r=.08)
        p.shape(M, y, w, h, g["land"], look.mix(t["bg"], t["ink"], .13), t["bg"])
        for r in g["hot"].values():
            p.shape(M, y, w, h, r, look.mix(t["bg"], t["accent"], .55), t["bg"])
        for i, (px, py) in enumerate(g["at"], 1):
            p.oval(M + px - .17, y + py - .17, .34, t["accent"], t["bg"])
            p.text(M + px - .17, y + py - .17, .34, .34, para(i, 11, t["on"], True, align="ctr"), "ctr")
        x, row = M + w + .45, h / len(rows)
        size = 17 if len(rows) <= 5 else 14 if len(rows) <= 8 else 12
        for i, r in enumerate(rows):
            yy = y + i * min(row, 1.25)
            tx = x + (.5 if m["places"] else 0)
            if m["places"]:
                p.oval(x, yy + .02, .32, t["accent"])
                p.text(x, yy + .02, .32, .32, para(i + 1, 11, t["on"], True, align="ctr"), "ctr")
            v = r["value"]
            n = charts.num(v)
            val = "" if v in (None, "") else charts.say(n, m["unit"]) if n is not None else str(v)[:20]
            paras = [para(r["label"] + (f"  {val}" if val else ""), size, t["ink"], True, after=2)]
            left = min(row, 1.25) - look.height(paras[0]["t"], side - .5, size, True) - .1
            if r["note"]:
                s, ok = look.fit(r["note"], side - .55, max(.2, left), size - 3, 10)
                if ok:
                    paras.append(para(r["note"], s, t["soft"]))
                else:
                    self.warn(f"no room for the note on {r['label']}")
            p.text(tx, yy, side - .5, min(row, 1.25), paras)
        return p

    def k_table(self, d: dict) -> list[Page]:
        tb, out, size = d["table"], [], 21.0 if len(d["table"]["rows"]) < 6 else 17.0
        p, y = self.head(d)
        y = self.lead(p, d, y)
        w = W - 2 * M
        while size > 11.5:
            s = size_table(tb, w, size, .44)
            if sum(s["heights"]) <= H - .85 - y:
                break
            size -= .5
        s = size_table(tb, w, size, .44)
        if sum(s["heights"]) <= H - .85 - y:
            loose = min(1.7, (H - 1.1 - y) / sum(s["heights"]))
            s["heights"] = [h * max(1, loose) for h in s["heights"]]
            p.table(M, y, w, s)
            return [p]
        rows, hs, at = tb["rows"], s["heights"], 0
        while at < len(rows):                                    # over several slides, the header on each
            if out:
                p, y = self.head({**d, "title": d["title"] + " (continued)"})
                y += .3
            used, k = hs[0], at
            while k < len(rows) and used + hs[k + 1] <= H - .85 - y:
                used += hs[k + 1]
                k += 1
            k = max(k, at + 1)
            hi = tb["highlight"]
            p.table(M, y, w, {**s, "rows": rows[at:k], "heights": [hs[0], *hs[at + 1:k + 1]], "total": tb["total"] and k == len(rows),
                              "highlight": hi - at if hi and at < hi <= k else None})
            out.append(p)
            at = k
        return out

    def k_quote(self, d: dict) -> Page:
        t, img = self.t, self.pic(d)
        p = Page(t, W, H, t["deep"])
        w = 6.3 if img else 10.6
        if img:
            p.image(*img, W * .6, 0, W * .4, H, d["by"])
        size, ok = look.fit(d["text"], w, 3.4, 38, 20, False, 1.25)
        if not ok:
            self.warn("the quote is too long")
        h = look.height(d["text"], w, size, False, 1.25)
        y = (H - h) / 2 - .15
        p.text(M, y - 1.3, 2, 1.4, para("“", 110, t["accent"] if look.contrast(t["accent"], t["deep"]) > 1.8 else t["on_deep"], True, "head"))
        p.text(M, y, w, h + .1, para(d["text"], size, t["on_deep"], False, "head"))
        if d["by"]:
            p.text(M, y + h + .35, w, .4, para(d["by"], 16, t["deep_soft"]))
        return p

    def k_image(self, d: dict) -> Page:
        t, img = self.t, self.pic(d)
        if not img:
            self.warn("it is a picture slide and the picture wasn't found")
            return self.k_statement(d)
        if d["whole"]:                                       # shown all of it, with its words beside it
            p, y = self.head(d, 5.2)
            s, ok = look.fit(d["text"], 5.0, H - 1.2 - y, 18, 12)
            if d["text"]:
                p.text(M, y + .1, 5.0, H - 1.2 - y, para(d["text"], s, t["soft"]))
                if not ok:
                    self.warn("too many words beside the picture")
            p.image(*img, M + 5.7, .55, W - 2 * M - 5.7, H - 1.25, d["title"], whole=True)
            return p
        p = Page(t, W, H, t["deep"])
        cap = bool(d["title"] or d["text"])
        p.image(*img, 0, 0, W, H - (1.35 if cap else 0), d["title"])
        if d["title"]:
            p.text(M, H - 1.12, W - 2 * M, .45, para(d["title"], look.fit(d["title"], W - 2 * M, .45, 22, 14, True)[0], t["on_deep"], True, "head"))
        if d["text"]:
            p.text(M, H - .62, W - 2 * M, .35, para(d["text"], look.fit(d["text"], W - 2 * M, .3, 14, 10)[0], t["deep_soft"]))
        return p

    def k_close(self, d: dict) -> Page:
        t = self.t
        p = Page(t, W, H, t["deep"])
        p.oval(10.4, 3.4, 6.4, look.mix(t["deep"], t["accent"], .55))
        p.oval(9.3, 5.6, 2.6, t["accent"])
        title = d["title"] or "Thank you"
        size, _ = look.fit(title, 8.6, 2.2, 48, 28, True, 1.16)
        h = look.height(title, 8.6, size, True, 1.16)
        parts, bh = [], 0.0
        if d["text"]:
            s, ok = look.fit(d["text"], 8.2, 1.4, 20, 14)
            parts.append(para(d["text"], s, t["deep_soft"], after=14))
            bh += look.height(d["text"], 8.2, s) + .2
        for q in d["items"]:
            line = q["title"] + (f": {q['text']}" if q["text"] else "")
            parts.append(para(line, 18, t["on_deep"], after=6, bullet="•"))
            bh += look.height(line, 7.9, 18) + .09
        y = max(.9, (H - h - bh) / 2 - .2)
        p.rect(M, y - .4, .75, .09, t["accent"] if look.contrast(t["accent"], t["deep"]) > 1.6 else t["on_deep"])
        p.text(M, y, 8.6, h + .05, para(title, size, t["on_deep"], True, "head"), title=True)
        p.text(M, y + h + .3, 8.2, H - y - h - 1.2, parts)
        if d["note"] or self.by:
            p.text(M, H - .95, 8, .3, para(d["note"] or self.by, 13, t["deep_soft"]))
        return p

    # ---------------------------------------------------------------- out

    def pptx(self) -> bytes:
        x = canvas.Pptx(self.t, W, H)
        for p in self.pages:
            x.add(p)
        return x.save(self.title, self.by, self.date)

    def html(self) -> str:
        return "".join(canvas.page_html(p) for p in self.pages)
