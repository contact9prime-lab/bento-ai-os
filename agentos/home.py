"""Home: what waits for you, what is being worked on, what was finished, and the next thing.

One reading for the desktop's Home (01j-home.js), the phone's (06c-phone.js) and `bento home`.
Everything is read from where it already lives: approvals from the broker (handed in), the Brief's
items, goals.due_now, works.py, nextup.py. Nothing is stored here and nothing is decided here.
"""
from __future__ import annotations

import contextlib
import time

WAIT_MAX = 5


def waiting(store, approvals: list[dict], cfg: dict | None = None) -> list[dict]:
    """Steps that stop until you answer, then what the Brief asks of you. A goal's own step is
    Today's card, so it isn't listed a second time."""
    from . import brief, company as companymod, pursuit as pm
    ids = {c["name"]: c["id"] for c in companymod.companies(cfg)} if cfg else {}
    called = {v: k for k, v in ids.items() if v}
    whose = companymod.of_mission(cfg, store) if ids else None        # which company each item is, for a scene that shows one
    rows = [{"kind": "approval", "id": a["id"], "title": a["title"], "sub": a.get("sub") or "", "at": a.get("at") or 0}
            for a in approvals]
    with contextlib.suppress(Exception):
        for i in brief.page(store)["items"]:
            co = ""
            if whose:
                m = i.get("mission") or ""
                co = ids.get(whose(m), "") or str((pm.by_flow(store, m) or {}).get("company") or "")        # a goal's own work is its goal's company's
            if i["state"] == "open" and i["kind"] in ("needs_you", "decide") and (i.get("source") or {}).get("type") != "goal":
                rows.append({"kind": "decide" if i["kind"] == "decide" else "brief", "id": i["id"], "title": i["title"],
                             "sub": i.get("mission") or "", "at": i.get("updated_at") or 0,
                             "company": co, "company_name": called.get(co, "")})
    return rows


def recent(store, limit: int = 4) -> list[dict]:
    """The projects, apps and chats touched last: where you'd pick up again."""
    rows = []
    with contextlib.suppress(Exception):
        from . import projects as pm
        for p in pm.load_all():
            at = float(p.get("touched") or p.get("created") or 0)
            cids = [c for c in p.get("chats") or [] if isinstance(c, str)]
            if cids:
                r = store.db.execute("SELECT MAX(updated_at) m FROM conversations WHERE id IN (%s)" % ",".join("?" * len(cids)), cids).fetchone()
                at = max(at, float(r["m"] or 0))
            rows.append({"kind": "project", "id": p["name"], "title": p.get("title") or p["name"], "at": at})
    with contextlib.suppress(Exception):
        for a in store.db.execute("SELECT id,name,icon,updated_at FROM user_apps ORDER BY updated_at DESC LIMIT ?", (limit,)):
            rows.append({"kind": "app", "id": a["id"], "title": a["name"], "icon": a["icon"] or "", "at": float(a["updated_at"] or 0)})
    with contextlib.suppress(Exception):
        for c in store.db.execute("SELECT id,title,updated_at FROM conversations WHERE COALESCE(origin,'user') IN ('user','omni','') "
                                  "AND title NOT LIKE 'build: %' ORDER BY updated_at DESC LIMIT ?", (limit,)):
            rows.append({"kind": "chat", "id": c["id"], "title": c["title"] or "A chat", "at": float(c["updated_at"] or 0)})
    return sorted(rows, key=lambda r: -r["at"])[:limit]


def view(cfg: dict, store, uid: str, approvals: list[dict] | None = None, admin: bool = True, extra: dict | None = None) -> dict:
    from . import nextup, works
    wait = waiting(store, approvals or [], cfg)
    news = works.news(store, uid)
    nxt = nextup.candidates(cfg, store, news, admin, extra)
    live = works.live(store, uid)
    busy = {str(w.get("cid") or w.get("id") or "") for w in live}      # it is above already, being worked on
    return {"waiting": wait[:WAIT_MAX], "waiting_more": max(0, len(wait) - WAIT_MAX),
            "working": live, "finished": [{**w, "key": nextup.work_key(w)} for w in news[:3]],
            "next": nxt[:3], "recent": [r for r in recent(store) if r["id"] not in busy], "at": time.time()}


def words(v: dict, goals: list[dict] | None = None) -> str:
    """What `bento home` prints."""
    from . import nextup
    out = []
    for g in goals or []:
        if g.get("next"):
            out.append(f"Today      {g['next']['title']}  ({g['title']})")
    out += [f"Waiting    {w['title']}" for w in v["waiting"]]
    if v["waiting_more"]:
        out.append(f"           and {v['waiting_more']} more: bento brief")
    for w in v["working"]:
        part = f"  {w['done']} of {w['total']} parts" if w["total"] else ""
        out.append(f"Working    {w['title']}{part}  {w['now']}".rstrip())
    out += [f"Finished   {w['title']}" + ("" if w.get("ok", True) else f"  (it stopped: {w.get('why')})") for w in v["finished"]]
    return "\n".join((out or ["Nothing is waiting for you."]) + ["", nextup.words(v["next"])])
