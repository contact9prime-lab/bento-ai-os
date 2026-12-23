"""What belongs together: a goal, the projects working towards it, and the apps, missions and
schedules made for either.

Asked as "now we have Projects, Goals, Missions, Chat, Apps, do they work together properly?" and
walked with a real brain (packaging/dev/together/walk.py). Chat knew about all of them; the things
did not know about each other. A goal's page had no project on it, an app and a morning check made
in a project's chat were nowhere on that project, and two websites were built for one goal.

Nothing here is a second list. What belongs is read from where each thing already lives:

- a **project** says which goal it works towards (`goal` on the project, the one link that is stored,
  because nothing else records it), and may name apps the person put on it (`apps`);
- an **app** is a project's when it was made in the project's chat, or in its space;
- a **mission** or a **schedule** is a project's when it is filed in the project's space;
- a **goal** has its projects, everything those have, and what was made in the goal's own chat.

`for_goal` and `for_project` are what a page draws under each; `of` is the way back, from an app, a
mission or a schedule to the project and the goal it is for. One reading (`Map`) serves all three, so
two pages can't disagree. Read only, stdlib only, no HTTP: the server, `bento goals`, `bento project`
and the agent's tools read the same answer.
"""
from __future__ import annotations

import contextlib
import re

KINDS = ("app", "mission", "schedule", "project")


def _asked(prompt: str) -> str:
    """A schedule in one line. What it is told is written for the agent that runs it, so the name is
    its first sentence with the asides in brackets taken out, cut at a word."""
    t = re.sub(r"\s*\([^()]*\)", "", " ".join(str(prompt or "").split()))
    t = re.split(r"(?<=[.!?:])\s", t, maxsplit=1)[0].rstrip(" .:")
    if len(t) > 70:
        t = t[:70].rsplit(" ", 1)[0].rstrip(" ,;") + "…"
    return t or "A schedule"


def _title(f: dict) -> str:
    return (f.get("description") or f.get("name") or "").split(" (")[0].strip()[:120] or f.get("name") or ""


class Map:
    """Everything needed to say what belongs to what, read once."""

    def __init__(self, store):
        from . import goals, projects
        self.store = store
        self.projects = {p["name"]: p for p in projects.load_all()}
        self.goals = {}
        with contextlib.suppress(Exception):
            self.goals = {g["id"]: g for g in goals.listing(store)}
        self.by_space = {p["space_id"]: n for n, p in self.projects.items() if p.get("space_id")}
        self.by_chat = {c: n for n, p in self.projects.items() for c in p.get("chats") or [] if isinstance(c, str)}
        self.goal_chat = {g["conversation_id"]: gid for gid, g in self.goals.items() if g.get("conversation_id")}
        self.named = {str(a): n for n, p in self.projects.items() for a in p.get("apps") or []}
        self.taken_off = {str(a) for p in self.projects.values() for a in p.get("not_apps") or []}
        self._apps = self._flows = self._tasks = None

    # ---- each kind, with the project and the goal it is for ------------------------------

    def _where(self, chats: list[tuple[str, str]], space: str = "", named: str = "") -> tuple[str, str]:
        """(project, goal id) for something made in these (conversation, its space) and filed in
        this space. The project's own goal goes with the project."""
        p = named or self.by_space.get(space or "", "")
        g = ""
        for cid, sp in chats:
            p = p or self.by_chat.get(cid, "") or self.by_space.get(sp or "", "")
            g = g or self.goal_chat.get(cid, "")
        return p, self.goal_of(p) or g

    def goal_of(self, project: str) -> str:
        gid = str((self.projects.get(project) or {}).get("goal") or "")
        return gid if gid in self.goals else ""

    def apps(self) -> list[dict]:
        if self._apps is None:
            made: dict = {}
            for r in self.store.db.execute(
                    "SELECT v.app_id AS a, v.conversation_id AS c, COALESCE(k.space_id,'') AS s, MIN(v.version) AS n "
                    "FROM app_versions v LEFT JOIN conversations k ON k.id = v.conversation_id "
                    "WHERE v.conversation_id != '' GROUP BY v.app_id, v.conversation_id ORDER BY n").fetchall():
                made.setdefault(r["a"], []).append((r["c"], r["s"]))
            self._apps = []
            for a in self.store.list_apps():
                aid = str(a["id"])
                named = self.named.get(aid, "")
                p, g = self._where(made.get(aid, []), named=named)
                if aid in self.taken_off and not named:
                    p, g = "", ""
                self._apps.append({"kind": "app", "id": aid, "name": a["name"], "icon": a.get("icon") or "",
                                   "project": p, "goal": g})
        return self._apps

    def missions(self) -> list[dict]:
        if self._flows is None:
            wrote: dict = {}
            from . import chatmade
            chats = [*self.goal_chat, *self.by_chat]
            for i in range(0, len(chats), 400):
                part = chats[i:i + 400]
                for r in self.store.db.execute(
                        "SELECT resource, conversation_id FROM audit WHERE action='flow.write' AND " + chatmade.RAN + " "
                        f"AND conversation_id IN ({','.join('?' * len(part))}) ORDER BY ts", part).fetchall():
                    wrote.setdefault(str(r["resource"])[5:].lower(), []).append((r["conversation_id"], ""))
            named = {str(m).lower(): n for n, p in self.projects.items() for m in p.get("missions") or []}
            self._flows = []
            for f in self.store.list_flows():
                nm = f["name"]
                if f.get("builtin") or nm.endswith("-desk"):
                    continue          # a department's desk is the company, not a piece of the project's work
                p, g = self._where(wrote.get(nm.lower(), []), f.get("space_id") or "", named.get(nm.lower(), ""))
                self._flows.append({"kind": "mission", "id": nm, "name": nm, "title": _title(f),
                                    "enabled": bool(f.get("enabled")), "project": p, "goal": g})
        return self._flows

    def schedules(self) -> list[dict]:
        if self._tasks is None:
            from . import runlog
            home = {a["id"]: a for a in self.apps()}
            self._tasks = []
            for t in self.store.list_tasks():
                if t.get("flow"):
                    continue          # a mission's own clock is the mission
                p, g = self._where([], t.get("space_id") or "")
                a = home.get(str(t.get("app_id") or ""))
                if a and not p:
                    p, g = a["project"], a["goal"]
                self._tasks.append({"kind": "schedule", "id": t["id"], "name": str(t.get("prompt") or "")[:120],
                                    "title": _asked(t.get("prompt")),
                                    "words": runlog.schedule_words(t), "enabled": bool(t.get("enabled")),
                                    "project": p, "goal": g})
        return self._tasks

    def _things(self, key: str, value: str) -> dict:
        return {k: [dict(x) for x in rows if value and x[key] == value]
                for k, rows in (("apps", self.apps()), ("missions", self.missions()), ("schedules", self.schedules()))}

    def goal_row(self, gid: str) -> dict | None:
        from . import goals
        g = self.goals.get(gid)
        return {"id": gid, "title": g["title"], "due": g.get("due") or "",
                "due_words": goals.day_words(g.get("due") or ""), "state": g.get("state") or ""} if g else None

    def project_row(self, name: str) -> dict | None:
        p = self.projects.get(name)
        if not p:
            return None
        from . import projects
        k = projects.kind_of(p)
        return {"name": name, "title": p.get("title") or name, "kind_label": k["label"], "kind_icon": k["icon"],
                "tint": projects._tint(k)}


def for_project(store, name: str, m: Map | None = None) -> dict:
    """{goal, apps, missions, schedules} for one project."""
    m = m or Map(store)
    return {"goal": m.goal_row(m.goal_of(name)), **m._things("project", name)}


def for_goal(store, gid: str, m: Map | None = None) -> dict:
    """{projects, apps, missions, schedules} for one goal: its projects', and its own chat's."""
    m = m or Map(store)
    return {"projects": [m.project_row(n) for n in m.projects if m.goal_of(n) == gid], **m._things("goal", gid)}


def of(store, kind: str, ref: str, m: Map | None = None) -> dict:
    """What one app, mission, schedule or project is for: {project, goal}, each None when nothing."""
    m = m or Map(store)
    if kind == "project":
        return {"project": None, "goal": m.goal_row(m.goal_of(ref))}
    rows = {"app": m.apps, "mission": m.missions, "schedule": m.schedules}.get(kind)
    hit = next((x for x in (rows() if rows else []) if x["id"] == str(ref)), None) or {}
    return {"project": m.project_row(hit.get("project") or ""), "goal": m.goal_row(hit.get("goal") or "")}


def likely_goal(store, text: str) -> dict | None:
    """The goal these words are about, when one clearly is: what the wizard and the agent's
    project_create start from when nobody named one. Two shared words that aren't everybody's."""
    from . import goals
    want = goals._words(text)
    best = (1, None)
    for g in goals.listing(store, "active"):
        n = len(want & goals._words(g["title"] + " " + g["target"]))
        if n > best[0]:
            best = (n, g)
    return best[1]


def words(got: dict) -> list[str]:
    """What belongs, a line each, for a terminal and for the agent."""
    out = []
    if got.get("goal"):
        out.append(f"works towards the goal: {got['goal']['title']}")
    for p in got.get("projects") or []:
        out.append(f"project: {p['title']} ({p['kind_label']}, project=\"{p['name']}\")")
    for a in got.get("apps") or []:
        out.append(f"app: {a['name']}")
    for f in got.get("missions") or []:
        out.append(f"mission: {f['title']} ({f['name']}, {'on' if f['enabled'] else 'switched off'})")
    for t in got.get("schedules") or []:
        out.append(f"schedule: {t['title'][:80]}, {t['words']}" + ("" if t["enabled"] else " (paused)"))
    return out
