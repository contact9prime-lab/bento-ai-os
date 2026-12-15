"""Ways: how the person wants a kind of work done, asked once and remembered.

Asked for as "if there is a native capability in Bento and its LLMs it should do it, but it
can say: I can build this myself, or use an extension, which do you want? The user answers in
the session, and that is remembered unless they change it", and "map it to the company and the
agents". A way is one row: a kind of work in the person's words ("product videos"), and the
choice: do it here (`self`), a tool server (`mcp:<name>`), a skill (`skill:<name>`) or a
specialist (`agent:<name>`). It belongs to the company's space it was said in ('' for
everywhere) and, when it was about one specialist's work, to that specialist.

Four rules:
- **The person's words decide it.** The lead asks in the chat and records the answer with
  `remember_way` (memory.write to the gate, like `remember`); the person can read and forget
  every way in Settings and with `bento ways`. A way is a preference, never a permission: a
  server it names still needs connecting, and every step still passes the gate.
- **It is said first** (`line`), before the lead's own reasoning about the request, in both
  leads' context, only when the request names that kind of work.
- **One way per kind of work in one place.** Saying it again replaces it; `ask` forgets it.
- **Closer wins**: a specialist's own way over the company's, the company's over everywhere.

Kept free of HTTP and asyncio, so `bento ways` reads and forgets with the server down.
"""
from __future__ import annotations

import json
import re
import time

from . import dispatch

KINDS = ("self", "mcp", "skill", "agent")
MAX_WAYS = 200
TOPIC_MAX = 80

_DDL = """
CREATE TABLE IF NOT EXISTS ways (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    space_id TEXT DEFAULT '', agent TEXT DEFAULT '', topic TEXT, stems TEXT,
    choice TEXT, said TEXT DEFAULT '', conversation_id TEXT DEFAULT '',
    set_at REAL, used_at REAL DEFAULT 0, uses INTEGER DEFAULT 0
);
"""
_READY: set = set()


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key in _READY:
        return
    store.db.executescript(_DDL)
    store.db.commit()
    _READY.add(key)


def _clean(text, n: int) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f-\x9f‪-‮⁦-⁩]", " ",
                                      str(text or ""))).strip()[:n]


def parse_choice(choice: str) -> tuple[str, str]:
    """'self', 'mcp:higgsfield', 'skill:deck', 'agent:writer' → (kind, name). Raises ValueError."""
    c = _clean(choice, 120)
    kind, _, name = c.partition(":")
    kind, name = kind.strip().lower(), name.strip()
    if kind in ("native", "here", "yourself", "bento"):
        kind = "self"
    if kind not in KINDS:
        raise ValueError(f"a way is one of: self, mcp:<server>, skill:<name>, agent:<name> (got {c!r})")
    if kind == "self":
        return "self", ""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.@-]{0,63}", name):
        raise ValueError(f"{kind}: needs a name (got {c!r})")
    return kind, name


def label(kind: str, name: str) -> str:
    return {"self": "do it here, with Bento's own tools and its AI",
            "mcp": f"the {name} tool server", "skill": f"the {name} skill",
            "agent": f"{name}"}.get(kind, name)


def where(store, space_id: str, agent: str = "") -> str:
    """'everywhere', 'Acme', 'Acme, for writer' in words."""
    place = "everywhere"
    if space_id:
        try:
            sp = store.get_space(space_id)
            place = (sp or {}).get("name") or space_id
        except Exception:                                            # noqa: BLE001
            place = space_id
    return f"{place}, for {agent}" if agent else place


def set_way(store, topic: str, choice: str, space_id: str = "", agent: str = "",
            said: str = "", conversation_id: str = "") -> dict:
    """Record (or replace) a way. `choice` 'ask' forgets it. Returns the row, or {} when forgotten."""
    ensure(store)
    topic = _clean(topic, TOPIC_MAX)
    stems = [s for s in dispatch.words(topic) if s not in dispatch.WORK_VERBS and s not in dispatch.GENERIC]
    if not stems:
        raise ValueError("say the kind of work in a few words (for example 'product videos')")
    agent = _clean(agent, 64)
    space_id = _clean(space_id, 64)
    key = json.dumps(sorted(stems))
    old = store.db.execute("SELECT id FROM ways WHERE space_id=? AND agent=? AND stems=?",
                           (space_id, agent, key)).fetchone()
    if _clean(choice, 20).lower() in ("ask", "forget", "none", ""):
        if old:
            store.db.execute("DELETE FROM ways WHERE id=?", (old["id"],))
            store.db.commit()
        return {}
    kind, name = parse_choice(choice)
    val = f"{kind}:{name}" if name else kind
    now = time.time()
    if old:
        store.db.execute("UPDATE ways SET topic=?, choice=?, said=?, conversation_id=?, set_at=? WHERE id=?",
                         (topic, val, _clean(said, 300), conversation_id, now, old["id"]))
        wid = old["id"]
    else:
        n = store.db.execute("SELECT COUNT(*) FROM ways").fetchone()[0]
        if n >= MAX_WAYS:
            raise ValueError(f"{MAX_WAYS} ways are kept; forget some first (Settings → Agents, or bento ways)")
        wid = store.db.execute(
            "INSERT INTO ways(space_id, agent, topic, stems, choice, said, conversation_id, set_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (space_id, agent, topic, key, val, _clean(said, 300), conversation_id, now)).lastrowid
    store.db.commit()
    return get(store, wid)


def _row(r) -> dict:
    d = dict(r)
    kind, _, name = (d.get("choice") or "self").partition(":")
    d["kind"], d["name"], d["label"] = kind, name, label(kind, name)
    try:
        d["stems"] = json.loads(d.get("stems") or "[]")
    except ValueError:
        d["stems"] = []
    return d


def get(store, wid: int) -> dict:
    ensure(store)
    r = store.db.execute("SELECT * FROM ways WHERE id=?", (int(wid),)).fetchone()
    return _row(r) if r else {}


def listing(store) -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT * FROM ways ORDER BY set_at DESC").fetchall()
    out = []
    for r in rows:
        d = _row(r)
        d["where"] = where(store, d["space_id"], d["agent"])
        out.append(d)
    return out


def forget(store, wid: int | None = None) -> int:
    ensure(store)
    if wid is None:
        cur = store.db.execute("DELETE FROM ways")
    else:
        cur = store.db.execute("DELETE FROM ways WHERE id=?", (int(wid),))
    store.db.commit()
    return cur.rowcount or 0


def match(store, text: str, space_id: str = "", agent: str = "") -> list[dict]:
    """The ways this request names, closest first: one per kind of work."""
    ensure(store)
    ws = set(dispatch.words(text))
    if not ws:
        return []
    rows = store.db.execute("SELECT * FROM ways WHERE space_id IN ('', ?) AND agent IN ('', ?)",
                            (space_id or "", agent or "")).fetchall()
    best: dict = {}
    for r in rows:
        d = _row(r)
        hit = ws & set(d["stems"])
        if not hit:
            continue
        rank = (len(hit), bool(d["agent"]), bool(d["space_id"]), d["set_at"] or 0)
        k = r["stems"]
        if k not in best or rank > best[k][0]:
            best[k] = (rank, d)
    return [d for _, d in sorted(best.values(), key=lambda x: x[0], reverse=True)][:3]


def used(store, ids: list[int]) -> None:
    if not ids:
        return
    try:
        store.db.executemany("UPDATE ways SET uses=uses+1, used_at=? WHERE id=?",
                             [(time.time(), int(i)) for i in ids])
        store.db.commit()
    except Exception:                                                # noqa: BLE001
        pass


def connected(cfg: dict, name: str) -> bool | None:
    """Is that tool server set up here? None when it can't be told."""
    try:
        servers = (cfg or {}).get("mcp_servers") or {}
        conf = servers.get(name)
        if conf is None:
            low = {k.lower(): v for k, v in servers.items()}
            conf = low.get(name.lower())
        return bool(conf) and conf.get("enabled", True) is not False
    except Exception:                                                # noqa: BLE001
        return None


def line(cfg: dict, store, text: str, space_id: str = "", agent: str = "",
         prefix: str = "") -> str:
    """What the person chose for this kind of work, said first. '' when no way is named."""
    try:
        got = match(store, text, space_id, agent)
    except Exception:                                                # noqa: BLE001
        return ""
    if not got:
        return ""
    parts = []
    for d in got:
        how = d["label"]
        extra = ""
        if d["kind"] == "mcp":
            if connected(cfg, d["name"]) is False:
                extra = (f" It isn't connected right now: say so and offer to connect it "
                         f"({prefix}find_tools, {prefix}install_mcp_server). Don't quietly do it another way.")
            else:
                extra = f" Its tools are mcp_{d['name']}_*."
        elif d["kind"] == "skill":
            extra = f" Load it with {prefix}use_skill."
        elif d["kind"] == "agent":
            extra = f" Hand it over with {prefix}delegate (or {prefix}department_task for a department)."
        parts.append(f"For {d['topic']} ({where(store, d['space_id'], d['agent'])}) the person chose: {how}.{extra}")
    used(store, [d["id"] for d in got])
    return ("\n\nHOW THE PERSON WANTS THIS DONE. " + " ".join(parts)
            + f" Do it that way without asking again. If they say otherwise now, do what they say and "
              f"record it with {prefix}remember_way.")


def ask_note(prefix: str = "") -> str:
    """The standing guidance: offer both ways once, keep working, record the answer."""
    return (f"\n\nNATIVE OR AN EXTENSION. When you could do a job yourself (your own tools and "
            f"reasoning) and an extension could do it too (a connected tool server, one you could "
            f"connect, a skill, a specialist), and no way is recorded for that kind of work, don't "
            f"stop to ask: start it the way that fits best, and say in one line that the other way "
            f"exists and ask which they want for this kind of work from now on. When they answer, "
            f"call {prefix}remember_way with the kind of work in a few words and their choice "
            f"(self, mcp:<server>, skill:<name>, agent:<name>; agent= when it was about one "
            f"specialist's work). A recorded way is used without asking again.")


def record(store, detail: str, action: str = "ways.write") -> None:
    """A person's change to their ways is a ledger row (the agent's is the gate's memory.write)."""
    try:
        from . import users as _users
        uid = _users.current() or ""
    except Exception:                                                # noqa: BLE001
        uid = ""
    try:
        store.audit_add(uid=uid, principal_kind="user", principal_id="", action=action,
                        resource="ways", effect="allow", rule="person", outcome="ok",
                        detail=str(detail)[:1000])
    except Exception:                                                # noqa: BLE001
        pass


def options(cfg: dict, store) -> list[dict]:
    """What a way can be on this machine, for the Settings form: here, each tool server set up,
    each skill, each specialist."""
    out = [{"choice": "self", "label": "Do it here, with Bento's own tools"}]
    for name in sorted(((cfg or {}).get("mcp_servers") or {}).keys())[:60]:
        out.append({"choice": f"mcp:{name}", "label": f"Tool server: {name}"})
    try:
        for sk in (store.list_skills() or [])[:60]:
            out.append({"choice": f"skill:{sk['name']}", "label": f"Skill: {sk['name']}"})
    except Exception:                                                # noqa: BLE001
        pass
    try:
        for a in (store.list_subagents() or [])[:60]:
            out.append({"choice": f"agent:{a['name']}", "label": f"Agent: {a['name']}"})
    except Exception:                                                # noqa: BLE001
        pass
    return out
