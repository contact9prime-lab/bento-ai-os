"""A story shown on the Stage, as a deck or a document made from its own numbers and words.

It used to be the phone's pictures pasted on slides: the whole question as the title, an "In this
story" page, dark cards on white paper with their sentences cut. A scene that is numbers, a chart,
a table, steps, a timeline or a map says the same thing in a file as a real slide or a real table.
What only a picture can show (a film, a 3D model, a photograph, a blueprint's drawing) stays one."""
from __future__ import annotations

import json
import re

from . import charts

#: scenes whose picture is kept: there is nothing else to show
PICTURED = ("film", "model", "image", "video", "blueprint")


_ASKED = re.compile(r"(?i)^(?:hey |hi )?(?:can you |could you |please |i want you to |i need |i want )*(?:give|show|make|tell|build|create|draw|write|prepare|put together|explain)?\s*(?:me |us )?"
                    r"(?:(?:an? |the |one )?(?:[\w-]+ ){0,3}?(?:about|on|of)\s+|(?=(?:how|why|where|when|what|which|who)\b))(.+?)\s*(?:[,.;?!]|$| and (?:make|show|give|put|send|save)\b| with an? | as an? | for my | that i )")


def title(doc: dict) -> str:
    """A name for the file, never the whole request: the first scene's, unless the question is short and is a question."""
    q = re.sub(r"\s+", " ", doc.get("question") or "").strip()
    m = None if q.endswith("?") else _ASKED.match(q)       # "give me a story about X, with a map" is a story about X
    if m and 6 <= len(m.group(1)) <= 80:
        return m.group(1)[0].upper() + m.group(1)[1:]
    if q.endswith("?") and len(q) <= 70 and not re.match(r"(?i)(can|could|please|make|build|show|give|create|draw)\b", q):
        return q
    sc = doc["scenes"][0]
    return str(sc.get("title") or sc.get("subject") or q or "Story")[:120]


def _chart(sc: dict) -> dict | None:
    """A Stage chart as the maker's: every x either series has, in the order they come."""
    ser = [s for s in sc.get("series") or [] if s.get("points")]
    if not ser or sc.get("chart_type") == "scatter":
        return None
    labels = list(dict.fromkeys(str(p[0]) for s in ser for p in s["points"]))
    if len(ser) == 1 and not all(re.match(r"^\d{4}|^\d{1,2}[/ -]|^[A-Z][a-z]{2}\b", x) for x in labels) and sc.get("chart_type") in ("bar", None):
        kind = "row" if len(labels) > 6 or max(map(len, labels), default=0) > 14 else "bar"
    else:
        kind = {"bar": "bar", "line": "line", "area": "area", "pie": "pie", "row": "row", "hbar": "row"}.get(sc.get("chart_type"), "bar")
    out = []
    for s in ser[:4]:
        at = {str(p[0]): p[1] for p in s["points"]}
        out.append({"name": s.get("name") or "", "values": [at.get(x) for x in labels]})
    return {"type": kind, "labels": labels, "series": out, "unit": sc.get("unit") or ""}


def _num(i: dict, unit: str = "") -> str:
    n = i.get("value")
    v, u = (f"{n:,.6g}" if isinstance(n, (int, float)) and abs(n) < 1e6 else str(n if n is not None else "").strip()), str(i.get("unit") or unit or "").strip()
    return u + v if u in charts.CUR and u and u not in v else v if not u or u in v else v + ("" if u[0] in "%°" else " ") + u


def _more(sc: dict) -> str:
    """The sentence a scene is about: its caption, else what the agent said over it."""
    return str(sc.get("caption") or sc.get("say") or "").strip()


def _said(*parts) -> str:
    """A label and its note as sentences, not run together."""
    return " ".join(p if p[-1:] in ".!?:;" or i == len(ps) - 1 else p + "." for ps in [[str(x).strip() for x in parts if x]] for i, p in enumerate(ps))


def _src(sc: dict) -> str:
    return str(sc.get("source") or ("Illustrative: these numbers were not measured" if sc.get("illustrative") else ""))


def slides(doc: dict) -> tuple[list[dict], dict]:
    """(the maker's slides, {name: picture bytes})"""
    head, pics = title(doc), {}
    out = [{"kind": "cover", "title": head, "text": ""}]
    for n, sc in enumerate(doc["scenes"]):
        k = sc.get("kind")
        base = {"title": sc.get("title") or sc.get("subject") or "", "text": _more(sc), "source": _src(sc), "say": sc.get("say") or ""}
        if k == "numbers":
            its = [{"value": _num(i, sc.get("unit") or ""), "label": i.get("label") or "", "note": " · ".join(str(x) for x in (i.get("delta"), i.get("note")) if x)} for i in sc.get("items") or []]
            for a in range(0, len(its), 4):
                out.append({**base, "kind": "numbers", "items": its[a:a + 4]})
        elif k == "chart":
            c = _chart(sc)
            out.append({**base, "kind": "chart", "chart": c} if c else {**base, "kind": "table", "columns": ["", "x", "y"], "rows": [
                [str(p[2]) if len(p) > 2 else s.get("name") or "", str(p[0]), str(p[1])] for s in sc.get("series") or [] for p in s["points"]]})
        elif k == "table":
            out.append({**base, "kind": "table", "columns": sc.get("columns") or [], "rows": sc.get("rows") or []})
        elif k in ("steps", "timeline"):
            its = [{"title": i.get("title") or i.get("when") or "", "text": _said(i.get("label"), i.get("text"), i.get("note"))}
                   for i in (sc.get("items") if k == "steps" else sc.get("events")) or []]
            for a in range(0, len(its), 5):
                out.append({**base, "text": base["text"] if not a else "", "kind": "steps", "items": its[a:a + 5]})
        elif k == "map":
            out.append({**base, "kind": "map", "places": [{**p, "label": p.get("label") or ""} for p in sc.get("points") or []], "regions": sc.get("regions") or [], "unit": sc.get("unit") or ""})
        else:
            pg = next((p for p in doc["pages"] if p["scene"] == n and p["png"]), None)
            if pg:
                pics[f"scene{n}"] = pg["png"]
            out.append({**base, "kind": "image" if pg else "statement", "image": f"scene{n}" if pg else "", "whole": True})
    return out, pics


def _md(v) -> str:
    return re.sub(r"\s*\n\s*", " ", str(v if v is not None else "")).replace("|", "/").strip()


def _table(cols: list, rows: list) -> str:
    return "\n".join("| " + " | ".join(_md(c) or " " for c in r) + " |" for r in [cols, ["---"] * len(cols), *rows])


def body(doc: dict) -> tuple[str, dict]:
    """(the maker's markdown, {name: picture bytes})"""
    out, pics = [], {}
    for n, sc in enumerate(doc["scenes"]):
        k, name = sc.get("kind"), sc.get("title") or sc.get("subject") or ""
        if name and name != title(doc):
            out.append("## " + _md(name))
        if _more(sc):
            out.append(_md(_more(sc)))
        if k == "numbers":
            out.append("```facts\n" + "\n".join(f"{_md(i.get('label')) or 'Number'}: **{_md(_num(i, sc.get('unit') or ''))}**" + "".join(f" · {_md(x)}" for x in (i.get("delta"), i.get("note")) if x) for i in sc.get("items") or []) + "\n```")
        elif k == "chart" and _chart(sc):
            out.append("```chart\n" + json.dumps({**_chart(sc), "source": ""}, ensure_ascii=False) + "\n```")
        elif k == "table":
            out.append(_table(sc.get("columns") or [], sc.get("rows") or []))
        elif k == "steps":
            out.append("\n".join(f"{i}. **{_md(s.get('title'))}**" + (": " + _md(" ".join(str(x) for x in (s.get("text"), s.get("note")) if x)) if s.get("text") or s.get("note") else "") for i, s in enumerate(sc.get("items") or [], 1)))
        elif k == "timeline":
            out.append(_table(["When", "What"], [[e.get("when"), _said(e.get("label") or e.get("title"), e.get("note") or e.get("text"))] for e in sc.get("events") or []]))
        elif k == "map":
            rows = [[p.get("label"), "" if p.get("value") is None else _num(p, sc.get("unit") or ""), p.get("note") or ""] for p in sc.get("points") or []] \
                + [[r.get("country"), "" if r.get("value") is None else _num(r, sc.get("unit") or ""), r.get("label") or r.get("note") or ""] for r in sc.get("regions") or []]
            keep = [0] + [j for j in (1, 2) if any(r[j] for r in rows)]
            out.append(_table([["Place", "Number", "What it means"][j] for j in keep], [[r[j] for j in keep] for r in rows]))
        else:
            for m, pg in enumerate(p for p in doc["pages"] if p["scene"] == n):
                if k == "blueprint" and pg["title"] != name:
                    out.append("### " + _md(pg["title"]))
                if pg["png"]:
                    pics[f"scene{n}-{m}"] = pg["png"]
                    out.append(f"![](scene{n}-{m})")
                if k == "blueprint" or not pg["png"]:
                    out += ["- " + _md(w) for w in pg["words"] if w != _more(sc)]
        if _src(sc):
            s = _src(sc)
            out.append("*" + _md(s if s.startswith("Illustrative") else "Source: " + s) + "*")
    return "\n\n".join(out), pics
