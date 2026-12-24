"""The knowledge graph as people read it: facts with names, a search, and your setup beside them.

Reported as "the knowledge graph doesn't look good, I can't search anything in it, and it isn't
populated or used much". The page drew raw rows in a canvas with a filter that re-rendered the
whole pane on each key. This is the one reading of the graph the Graph page, `bento kg` and the
search share:

- `facts(store)` is every assertion with its two names, their types, where it came from and the
  space it belongs to, newest first. Nothing is stored here.
- `setup(cfg, store)` is what Bento already knows about your setup, said as facts: your companies,
  their departments and people, your projects and what they use. It is READ from those records each
  time and never written into the graph, so it can't drift from them or be mistaken for something
  an agent learned. The page shows it only when asked.
- `view(rows, q)` is what is drawn: the matching facts, and the things they connect with how many
  connections each has. A search matches every word somewhere in a fact (its two names and the
  relation), and keeps the facts one step away from what matched, so a name shows its neighbours.

No HTTP and no asyncio: the CLI reads the same answer with the server down.
"""

from __future__ import annotations

import contextlib
import re

TYPES = ("person", "org", "project", "tool", "place", "concept")
#: The most a view draws; the rest is counted and said
MAX_SHOWN = 400
SETUP = "setup"


def _type(t) -> str:
    t = str(t or "").strip().lower()
    return t if t in TYPES else ""


def facts(store, space: str = "") -> list[dict]:
    """Every assertion the account's graph holds (as seen from `space`), newest first."""
    clause, params = store._space_clause(space, "e.space_id")
    cols = {r[1] for r in store.db.execute("PRAGMA table_info(kg_edges)").fetchall()}
    src = "e.source" if "source" in cols else "''"
    rows = store.db.execute(
        f"SELECT e.id, s.name AS s, s.type AS st, e.relation AS r, d.name AS o, d.type AS ot, "
        f"COALESCE(e.space_id,'') AS space_id, {src} AS source, e.created_at AS at "
        f"FROM kg_edges e JOIN kg_nodes s ON s.id = e.src JOIN kg_nodes d ON d.id = e.dst "
        f"WHERE 1=1{clause} ORDER BY e.created_at DESC", params).fetchall()
    return [{"id": r["id"], "s": r["s"], "st": _type(r["st"]), "r": r["r"], "o": r["o"], "ot": _type(r["ot"]),
             "space_id": r["space_id"], "source": r["source"] or "", "at": r["at"] or 0} for r in rows]


def from_graph(g: dict) -> list[dict]:
    """The same rows from a {nodes, edges} graph (a Zero's, read from its hub)."""
    names = {n["id"]: n for n in (g or {}).get("nodes") or []}
    out = []
    for e in (g or {}).get("edges") or []:
        a, b = names.get(e.get("src")), names.get(e.get("dst"))
        if a and b:
            out.append({"id": e.get("id") or "", "s": a.get("name") or "", "st": _type(a.get("type")),
                        "r": e.get("relation") or "", "o": b.get("name") or "", "ot": _type(b.get("type")),
                        "space_id": e.get("space_id") or "", "source": e.get("source") or "",
                        "at": e.get("created_at") or 0})
    out.sort(key=lambda f: -float(f["at"] or 0))
    return out


def setup(cfg: dict, store) -> list[dict]:
    """Your setup said as facts (companies, departments, people, projects), read now."""
    out: list[dict] = []

    def add(s, st, r, o, ot):
        if s and o:
            out.append({"id": "", "s": s, "st": st, "r": r, "o": o, "ot": ot, "space_id": "",
                        "source": SETUP, "at": 0})
    lead = str((cfg or {}).get("agent_name") or "").strip()
    with contextlib.suppress(Exception):
        from . import company as companymod
        for c in companymod.companies(cfg):
            if c["active"] and lead:
                add(lead, "person", "leads", c["name"], "org")
            for d in companymod.departments_of(cfg, store, c["id"]):
                dn = f"{d.get('name')} · {c['name']}"
                add(dn, "org", "is part of", c["name"], "org")
                for m in d.get("members") or []:
                    t = (d.get("titles") or {}).get(m) or ""
                    add(f"@{m}", "person", "is the " + t.lower() + " in" if t else "works in", dn, "org")
    with contextlib.suppress(Exception):
        from . import projects as pm
        for p in pm.load_all():
            title = p.get("title") or p["name"]
            k = pm.kind_of(p)
            add(title, "project", "is a", k.get("label") or "project", "concept")
            if (p.get("company") or {}).get("name"):
                add(title, "project", "is made by", p["company"]["name"], "org")
            if p.get("repo"):
                add(title, "project", "lives in", p["repo"], "tool")
            for e in p.get("extensions") or []:
                add(title, "project", "uses", pm.projtemplates_ext_name(e), "tool")
    with contextlib.suppress(Exception):
        from . import pursuit
        for p in pursuit.listing(store, "active"):
            add(p["title"], "project", "is worked on by", next((c["name"] for c in companymod.companies(cfg) if c["id"] == p["company"]), "") or lead, "org")
            if p["measure"]:
                add(p["title"], "project", "is counted by", p["measure"][:60], "concept")
    return out[:600]


def _words(q: str) -> list[str]:
    return [w for w in re.split(r"\s+", str(q or "").lower().strip()) if w][:8]


def _hit(f: dict, words: list[str]) -> bool:
    text = f"{f['s']} {f['r']} {f['o']}".lower()
    return all(w in text for w in words)


def view(rows: list[dict], q: str = "", limit: int = MAX_SHOWN) -> dict:
    """What the page draws for a search: the facts, the things they join and how connected each is."""
    words = _words(q)
    if words:
        hits = [f for f in rows if _hit(f, words)]
        named = {n.lower() for f in hits for n in (f["s"], f["o"])}
        near = [f for f in rows if f not in hits and (f["s"].lower() in named or f["o"].lower() in named)]
        shown = hits + near
    else:
        hits, shown = rows, rows
    total = len(shown)
    shown = shown[:limit]
    nodes: dict = {}
    for f in shown:
        for name, t in ((f["s"], f["st"]), (f["o"], f["ot"])):
            k = name.lower()
            n = nodes.setdefault(k, {"id": k, "name": name, "type": "", "degree": 0,
                                     "setup": True, "hit": False})
            n["degree"] += 1
            n["type"] = n["type"] or t
            n["setup"] = n["setup"] and f["source"] == SETUP
            if words and any(w in k for w in words):
                n["hit"] = True
    return {"q": " ".join(words), "facts": shown, "matched": len(hits), "total": total,
            "shown": len(shown), "nodes": sorted(nodes.values(), key=lambda n: -n["degree"]),
            "edges": [{"id": f["id"], "src": f["s"].lower(), "dst": f["o"].lower(), "relation": f["r"],
                       "setup": f["source"] == SETUP} for f in shown]}


def source_words(src: str) -> str:
    """Where a fact came from, in words."""
    s = str(src or "")
    if s == SETUP:
        return "your setup"
    if s.startswith("memory:"):
        return "filled in from your memory"
    if s.startswith("chat:"):
        return "learned in a chat"
    if s == "ui":
        return "added by you"
    if s == "agent":
        return "added by an agent"
    return ""


def counts(rows: list[dict]) -> dict:
    things = {n.lower() for f in rows for n in (f["s"], f["o"])}
    return {"facts": len(rows), "things": len(things),
            "learned": sum(1 for f in rows if f["source"].startswith(("chat:", "memory:")))}
