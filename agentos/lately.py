"""What the person asked for lately, how each ended, and what is still open: one reading of the chats.

Asked "What did I ask you for lately, and what is still open?", Bento searched its memory, found three of twelve jobs
and couldn't say how one of them had ended, while the chats themselves held every word. Memory is what was worth
keeping; this is what happened. Read from the conversations each time, never stored, and only the ones a person
started (what ran by itself is in Missions, History).

Free of HTTP and asyncio."""
from __future__ import annotations

import json
import re
import time

MAX_CHATS = 40
ASK_CHARS, GIST_CHARS, ASKS = 220, 520, 5
#: A step kept with a reply that read a page, a mail or the like: what the reply says may repeat a stranger's words.
OUTSIDE = re.compile(r'"(WebFetch|WebSearch|fetch_url|browser_\w+|mail_\w+|calendar_events|registry_\w+|read_skill|find_services)"')


def _cut(t, n: int) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def _answer(m: dict) -> str:
    """The answer in a reply: a CLI's notes between steps come before `answer_at` (counted as JavaScript counts)."""
    meta = m.get("meta")
    if isinstance(meta, str):
        try:
            meta = json.loads(meta or "{}")
        except ValueError:
            meta = {}
    said, at = str(m.get("content") or ""), int((meta or {}).get("answer_at") or 0)
    return said.encode("utf-16-le")[at * 2:].decode("utf-16-le", "ignore") if at else said


def rows(store, days: float = 14, query: str = "", space: str = "", skip: str = "", now: float | None = None) -> list[dict]:
    """The chats they started, newest first: when, what they asked in their own words, how it ended, what it made."""
    from . import chatmade, chattabs
    since, out = (now or time.time()) - max(0.04, float(days or 14)) * 86400, []
    hits = chattabs.search(store, query, 200) if query else None
    for c in store.list_conversations(400, space):
        if (c.get("updated_at") or 0) < since or c["id"] == skip or str(c.get("origin") or "") in chattabs.AUTO + ("zero", "team", "freetalk") or c.get("incognito"):
            continue
        if hits is not None and c["id"] not in hits:
            continue
        ms = store.db.execute("SELECT role, content, meta, created_at FROM messages WHERE conversation_id=? ORDER BY rowid", (c["id"],)).fetchall()
        asked = [dict(m) for m in ms if m["role"] == "user" and '"by": "bento"' not in str(m["meta"] or "") and str(m["content"] or "").strip()]
        if not asked:
            continue
        reply = next((dict(m) for m in reversed(ms) if m["role"] == "assistant" and str(m["content"] or "").strip()), None)
        try:
            made = [f"{x['kind']}: {x.get('name') or x.get('path', '').rsplit('/', 1)[-1]}" for m in ms if m["role"] == "assistant"
                    for x in chatmade.clean((json.loads(m["meta"] or "{}") or {}).get("made"))]
        except (ValueError, AttributeError, TypeError):
            made = []
        out.append({"id": c["id"], "title": c.get("title") or "", "at": c.get("updated_at") or 0,
                    "asked": [_cut(m["content"], ASK_CHARS) for m in asked[-ASKS:]], "more": max(0, len(asked) - ASKS),
                    "ended": _ends(_answer(reply)) if reply else "", "made": list(dict.fromkeys(made))[:8],
                    "outside": any(m["role"] == "assistant" and OUTSIDE.search(str(m["meta"] or "")) for m in ms) or _read_outside(store, c["id"])})
        if len(out) >= MAX_CHATS:
            break
    return out


def _ends(t: str) -> str:
    """How an answer opened and how it closed: the first says what was done, the last what is wanted."""
    t = " ".join(t.split())
    if len(t) <= GIST_CHARS:
        return t
    return _cut(t, GIST_CHARS * 2 // 3) + " […] " + t[-GIST_CHARS // 3:].split(" ", 1)[-1]


def _read_outside(store, cid: str) -> bool:
    """The same from the ledger, for a turn whose steps weren't kept."""
    try:
        return bool(store.db.execute("SELECT 1 FROM audit WHERE conversation_id=? AND action IN ('net.fetch','mail.read','calendar.read','browser.read','browser.act') LIMIT 1",
                                     (cid,)).fetchone())
    except Exception:                                                # noqa: BLE001
        return False


def still_open(cfg: dict, store) -> list[str]:
    """What carries on or waits, from the records that decide it: schedules, missions, goals and Home's own list."""
    out = []
    try:
        from . import runlog
        for t in runlog.schedules(store):
            if t.get("enabled"):
                out.append(f"runs by itself: {_cut(t['title'], 90)} ({t['words']}" + (f"; last time it {t['last_status']}" if t["last_status"] else "; not yet run") + ")")
    except Exception:                                                # noqa: BLE001
        pass
    try:
        from . import goals
        for g in goals.listing(store, "active"):
            v = goals.view(store, g, cfg)
            out.append(f"goal: {_cut(g['title'], 70)}" + (f", next: {_cut(v['next']['title'], 90)}{' ' + v['next']['when'] if v['next']['when'] else ''}" if v.get("next") else ""))
    except Exception:                                                # noqa: BLE001
        pass
    try:
        from . import home
        for w in home.waiting(store, []):
            out.append(f"waits for them: {_cut(w.get('title') or w.get('text'), 110)}")
    except Exception:                                                # noqa: BLE001
        pass
    return out[:30]


def words(cfg: dict, store, days: float = 14, query: str = "", space: str = "", skip: str = "") -> tuple[str, bool]:
    """The whole answer for the agent, and whether any of it may be a stranger's words."""
    rs = rows(store, days, query, space, skip)
    if not rs:
        head = f"No chat of theirs in the last {days:g} days" + (f" mentions “{query}”." if query else ".")
    else:
        head = f"{len(rs)} chats of theirs in the last {days:g} days, newest first" + (f", about “{query}”" if query else "") + ":"
    parts = [head]
    for r in rs:
        parts.append(f"\n{time.strftime('%a %d %b %H:%M', time.localtime(r['at']))} · {r['title'] or 'chat'}"
                     + (f" ({r['more']} earlier messages too)" if r["more"] else "")
                     + "".join(f"\n  asked: {a}" for a in r["asked"])
                     + (f"\n  how it ended: {r['ended']}" if r["ended"] else "\n  no answer was finished")
                     + (f"\n  made: {', '.join(r['made'])}" if r["made"] else ""))
    op = still_open(cfg, store)
    parts.append("\nSTILL GOING OR WAITING NOW:\n" + ("\n".join("- " + o for o in op) if op else "- nothing by itself"))
    parts.append("\nSay each thing they asked in a few words with whether it is done, waiting for them (say for what) or still going. Leave none out.")
    return "\n".join(parts), any(r["outside"] for r in rs)
