"""What an approval is for: whose work it is and why it came up now, for somebody who was doing something else.

Reported from a goal's page: "suddenly it's asking me to run a code on a stock market option chain without the
context and I am unaware of what do I do". The card named an agent and a tool. The story is on record, and every
surface that asks says it the same way (approvalcard.card reads it from `NOW`):

- **whose**: the company, the mission and the goal the run belongs to, climbed from the run that asks to the
  mission that started it; for a chat, the question that led here;
- **why now**: the step the mission is on, in its own words, and what it expects of it;
- **where you are**: `other` when that company isn't the one that is open. The page then offers to open it, and
  answering right here stays the first thing.

Read from rows and settings, never from a model or the caller's words. Free of HTTP. TUI, phones and the page
all print `line`. None when nothing is known: a card says nothing it can't back.
"""
from __future__ import annotations

import contextlib
import contextvars

#: The story of the step being asked about now, for whoever builds the card (the desk, a phone).
NOW: contextvars.ContextVar = contextvars.ContextVar("asked_for", default=None)


def _cut(t, n: int) -> str:
    t = " ".join(str(t or "").split())
    if len(t) <= n:
        return t
    return (t[:n].rsplit(" ", 1)[0] or t[:n]).rstrip(",;:.") + "…"


def _flow_of(store, flow: str, run_id: str) -> tuple[str, str, str]:
    """(mission, the chat it was asked in, the run at the top), climbing from the run that asks."""
    cid, rid, seen = "", run_id, set()
    while rid and rid not in seen and len(seen) < 8:
        seen.add(rid)
        r = store.db.execute("SELECT * FROM fabric_runs WHERE id=?", (rid,)).fetchone()
        if not r:
            break
        r = dict(r)
        cid = r.get("conversation_id") or cid
        if r.get("kind") == "flow":
            flow = flow or r.get("ref") or ""
        flow = flow or r.get("flow") or ""
        up = r.get("parent_run") or ""
        if not up:
            break
        rid = up
    return flow, cid, rid


def story(cfg: dict, store, flow: str = "", run_id: str = "", cid: str = "", offer: dict | None = None) -> dict | None:
    from . import company as cm
    out = {"company": "", "company_id": "", "other": False, "mission": "", "mission_id": "", "goal": "", "goal_id": "", "why": "", "asked": "", "chat": ""}
    co, top = None, ""
    with contextlib.suppress(Exception):
        flow, chat, top = _flow_of(store, flow, run_id)
        cid = cid or chat
    f = store.get_flow(flow) if flow else None
    if f:
        out["mission"] = _cut(f.get("title") or flow.replace("-", " ").replace("_", " ").capitalize(), 90)
        with contextlib.suppress(Exception):
            co = cm.of_flow(cfg, f)
        with contextlib.suppress(Exception):
            _pursuit(store, flow, out, top)
        if not out["why"]:
            out["why"] = _cut(str(f.get("mission") or f.get("description") or "").split("\n")[0], 180)
    if cid and not f:
        with contextlib.suppress(Exception):
            c = store.get_conversation(cid) or {}
            out["chat"] = _cut(c.get("title"), 60)
            r = store.db.execute("SELECT content FROM messages WHERE conversation_id=? AND role='user' ORDER BY rowid DESC LIMIT 1", (cid,)).fetchone()
            out["asked"] = _cut((r or {"content": ""})["content"], 140)
            co = cm.of_space(cfg, c.get("space_id") or "")
    if co is None:
        o = offer or {}
        kind, pid = (o.get("asker_kind"), o.get("asker_id")) if o.get("principal_kind") == "*" else (o.get("principal_kind"), o.get("principal_id"))
        if kind == "subagent":
            with contextlib.suppress(Exception):
                hit = cm.company_of(cfg, kind, pid)
                co = {"id": hit.get("id") or "", "name": hit.get("name") or ""} if hit else None
    if co and co.get("name"):
        out["company"], out["company_id"] = co["name"], str(co.get("id") or "")
        out["other"] = str(co.get("id") or "") != str(((cfg or {}).get("company") or {}).get("id") or "")
    if not (out["company"] or out["mission"] or out["goal"] or out["asked"]):
        return None
    return {**out, "line": line(out)}


def _pursuit(store, flow: str, out: dict, top: str = "") -> None:
    """A goal Bento works on: the goal, and which of its missions is asking (the one whose run this is, for three may be out)."""
    from . import goals, pursuit as pm
    p = pm.by_flow(store, flow)
    if not p or p["state"] not in ("active", "paused"):
        return
    out["mission"], out["mission_id"] = "", p["id"]
    out["goal"] = _cut(p["title"], 90)
    if p.get("goal_id"):
        g = goals.get(store, p["goal_id"])
        if g:
            out["goal"], out["goal_id"] = _cut(g["title"], 90), g["id"]
    rows = pm.steps(store, p["id"], 12)
    s = next((x for x in rows if top and x["run_id"] == top), None) or next((x for x in rows if x["state"] in ("doing", "waiting", "planned")), None)
    if s:
        out["mission"] = _cut(s["title"], 90)
        out["why"] = f"{_cut(s['why'], 160).rstrip('.')}." if s.get("why") else ""
    else:
        out["why"] = _cut(p.get("target"), 160)


def line(s: dict) -> str:
    """Whose work this is, in a sentence: "For Paper & Co, towards your goal “Ten customers”, on the mission “Write to three shops”."."""
    co, m, g = s["company"], s["mission"], s["goal"]
    if g:
        t = (f"For {co}, towards" if co else "Towards") + f" your goal “{g}”" + (f", on the mission “{m}”." if m and m.lower() != g.lower() else ".")
        return t + (f" {s['why']}" if s["why"] else "")
    if m:
        t = f"For {co}, on its mission “{m}”" if co else f"For your mission “{m}”"
        return t + "." + (f" {s['why']}" if s["why"] else "")
    if s["asked"]:
        return (f"For {co}, in " if co else "In ") + (f"the chat “{s['chat']}”" if s["chat"] else "a chat") + f". You asked: “{s['asked']}”"
    return f"For {co}." if co else ""
