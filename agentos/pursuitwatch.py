"""What can wake a sleeping mission: a number, a file, a page, a finished job or a mail, watched by plain code.

The mission picks from this closed set when it decides to sleep (`clean`), and chooses again at its next look.
No AI is asked to watch. A number is one its own agents already read from a connected service: the reading is kept
with the exact call that made it (`saw`), so a model names a reading and a line to cross, never a tool or an
address. It is read again as the same agent, through the gate, and only reads can be kept.

`hands` does the touching, so the tests and a sped-up run use the same code:
`read(row) -> (numbers, why)`, `page(url) -> (words, why)`, `mail(sender) -> (newest id, why)`.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import secrets
from pathlib import Path

from . import pursuit as pm
from .pursuit import num, num_words, plain

KINDS = ("number", "file", "page", "job", "mail")
MAX_WATCH = 5
MAX_READS = 16
MAX_NUMBERS = 40
#: Seconds between two checks of one: what costs a call is asked less often.
EVERY_S = {"number": 300, "page": 900, "mail": 300, "file": 60, "job": 60}
GIVE_UP = 4                  # failures in a row before it says it can't watch this


# ---- readings -------------------------------------------------------------------------------------

def numbers_in(out: str) -> dict[str, float]:
    """The numbers in a tool's answer, by where they are: `data.equity`, `positions[symbol=ACME].value`."""
    s, got = str(out or ""), {}
    for m in re.finditer(r"[{\[]", s):
        with contextlib.suppress(ValueError):
            d, _ = json.JSONDecoder().raw_decode(s[m.start():])
            if isinstance(d, (dict, list)) and d:
                _walk("", d, got, 0)
                return got
        if m.start() > 4000:
            break
    for k, v in re.findall(r"(?m)^\W*([A-Za-z][\w /]{1,40}?)\s*[:=]\s*[^\d\-\n]{0,3}(-?\d[\d,]*(?:\.\d+)?)(?=(?:\s*[%\w/]{1,12}){0,2}\s*$)", s)[:MAX_NUMBERS]:
        n = num(v.replace(",", ""))
        if n is not None:
            got.setdefault(k.strip(), n)
    return got


def _walk(path: str, d, got: dict, depth: int) -> None:
    if len(got) >= MAX_NUMBERS or depth > 5:
        return
    if isinstance(d, dict):
        for k, v in d.items():
            _walk(f"{path}.{k}" if path else str(k), v, got, depth + 1)
    elif isinstance(d, list):
        if d and all(not isinstance(v, (dict, list)) for v in d):
            return                                                # a history: its 30th number is a day long gone, not something to watch
        for i, v in enumerate(d[:30]):
            key = next((k for k in ("symbol", "id", "name", "ticker") if isinstance(v, dict) and isinstance(v.get(k), (str, int))), None)
            _walk(f"{path}[{key}={v[key]}]" if key else f"{path}[{i}]", v, got, depth + 1)
    elif not isinstance(d, bool) and num(d) is not None and (not isinstance(d, str) or re.fullmatch(r"-?\d+(\.\d+)?", d)):
        if not re.search(r"(^|[._])(id|timestamp|ts|time|phone|account_number)$", path, re.I):
            got[path[:120]] = num(d)


def saw(store, flow: str, tool: str, args: dict, out: str, who: tuple, now: float) -> None:
    """An agent of a mission read something from a connected service: the call is kept, with the numbers in it."""
    p = pm.by_flow(store, flow)
    if not p or p["state"] != "active":
        return
    ns = numbers_in(out)
    if not ns:
        return
    blob = json.dumps({k: v for k, v in (args or {}).items() if not str(k).startswith("_")}, sort_keys=True, default=str)
    old = store.db.execute("SELECT id FROM pursuit_reads WHERE pid=? AND tool=? AND args=?", (p["id"], tool, blob)).fetchone()
    if old:
        return read_set(store, old["id"], ns, now)
    store.db.execute("INSERT INTO pursuit_reads (id,pid,tool,args,who_kind,who_id,numbers,at) VALUES (?,?,?,?,?,?,?,?)",
                     (secrets.token_hex(3), p["id"], tool, blob, who[0], who[1], json.dumps(ns), now))
    keep = {str((p.get("floor") or {}).get("read") or "-")} | {w["spec"].get("read", "-") for w in listing(store, p["id"])}
    rows = [r["id"] for r in store.db.execute("SELECT id FROM pursuit_reads WHERE pid=? ORDER BY at DESC", (p["id"],))]
    for rid in [r for r in rows[MAX_READS:] if r not in keep]:
        store.db.execute("DELETE FROM pursuit_reads WHERE id=?", (rid,))
    store.db.commit()


def _read(r) -> dict:
    d = dict(r)
    d["args"], d["numbers"] = pm._j(d["args"], {}), pm._j(d["numbers"], {})
    return d


def reads(store, pid: str) -> list[dict]:
    pm.ensure(store)
    return [_read(r) for r in store.db.execute("SELECT * FROM pursuit_reads WHERE pid=? ORDER BY at DESC", (pid,))]


def read_get(store, pid: str, rid: str) -> dict | None:
    return next((r for r in reads(store, pid) if r["id"] == rid), None)


def read_set(store, rid: str, numbers: dict, now: float) -> None:
    store.db.execute("UPDATE pursuit_reads SET numbers=?, at=? WHERE id=?", (json.dumps(numbers), now, rid))
    store.db.commit()


def read_words(r: dict, path: str) -> str:
    leaf = re.sub(r"\[(?:\w+=)?([^\]]*)\]", r" \1 ", path).replace(".", " ").replace("_", " ")
    names = [plain(v, 24) for v in r["args"].values() if isinstance(v, str) and 0 < len(v) <= 24][:1]
    svc = pm.tool_words(r["tool"]).split(":", 1)[0]
    return re.sub(r"\s+", " ", f"{leaf} {names[0] if names and names[0].lower() not in leaf.lower() else ''} in {svc}").strip()


# ---- what wakes it --------------------------------------------------------------------------------

def _row(r) -> dict:
    d = dict(r)
    d["spec"] = pm._j(d["spec"], {})
    return d


def listing(store, pid: str) -> list[dict]:
    pm.ensure(store)
    return [_row(r) for r in store.db.execute("SELECT * FROM pursuit_watch WHERE pid=? AND state='on' ORDER BY rowid", (pid,))]


def clean(cfg: dict, store, p: dict, raw) -> list[dict]:
    """What a model asked to be woken by, field by field. What can't be watched is left out."""
    out = []
    for w in (raw if isinstance(raw, list) else [])[:20]:
        if not isinstance(w, dict) or w.get("kind") not in KINDS or len(out) >= MAX_WATCH:
            continue
        k, spec = w["kind"], None
        if k == "number":
            rid, _, path = str(w.get("number") or "").partition(":")
            r = read_get(store, p["id"], rid)
            line, op = num(w.get("than")), str(w.get("when") or "")
            if r and path in r["numbers"] and line is not None and op in ("above", "below"):
                spec = {"read": rid, "path": path, "op": op, "than": line, "words": read_words(r, path)}
        elif k == "file":
            f = _inside(cfg, str(w.get("path") or ""))
            spec = {"path": f} if f else None
        elif k == "page":
            u = str(w.get("url") or "").strip()
            spec = {"url": u[:500]} if re.match(r"https://[\w.-]+\.\w+", u) else None
        elif k == "job":
            f = next((x for x in store.list_flows() if str(w.get("name") or "").lower() in (x["name"].lower(), str(x.get("title") or "").lower())), None)
            spec = {"flow": f["name"]} if f and f["name"] != p["flow"] else None
        elif k == "mail":
            who = str(w.get("from") or "").strip().lower()
            spec = {"from": who[:120]} if re.fullmatch(r"[^\s@]+@[\w.-]+\.\w+|[\w.-]+\.\w{2,}", who) else None
        if spec and not any(x["kind"] == k and x["spec"] == spec for x in out):
            out.append({"kind": k, "spec": spec, "why": plain(w.get("why"), 160)})
    return out


def _inside(cfg: dict, path: str) -> str:
    """A file in the person's workspace, never one behind a dot or a link out."""
    root = Path(str(cfg.get("workspace") or "") or ".").expanduser()
    with contextlib.suppress(OSError, ValueError):
        q = (root / path).resolve()
        rel = q.relative_to(root.resolve())
        if path and str(rel) != "." and not any(x.startswith(".") for x in rel.parts):
            return str(rel)
    return ""


def replace(store, pid: str, rows: list[dict], now: float) -> None:
    """What it chose at this look takes the place of what it chose before; the same one keeps what it had seen."""
    old = {(w["kind"], json.dumps(w["spec"], sort_keys=True)): w for w in listing(store, pid)}
    store.db.execute("DELETE FROM pursuit_watch WHERE pid=?", (pid,))
    for w in rows:
        o = old.get((w["kind"], json.dumps(w["spec"], sort_keys=True))) or {}
        store.db.execute("INSERT INTO pursuit_watch (id,pid,kind,spec,why,state,last,last_at,fails,at) VALUES (?,?,?,?,?,'on',?,?,0,?)",
                         (secrets.token_hex(3), pid, w["kind"], json.dumps(w["spec"]), w["why"], o.get("last") or "", o.get("last_at") or 0, now))
    store.db.commit()


def due(store, now: float) -> list[tuple[dict, dict]]:
    """(mission, watch) to check now: only for one that is awake to be woken, and asleep."""
    pm.ensure(store)
    out = []
    for r in store.db.execute("SELECT w.* FROM pursuit_watch w JOIN pursuits p ON p.id=w.pid WHERE w.state='on' AND p.state='active'"):
        w = _row(r)
        if now - (w["last_at"] or 0) >= EVERY_S[w["kind"]]:
            p = pm.get(store, w["pid"])
            if p and p["next_look"] > now + 30:
                out.append((p, w))
    return out


async def check(cfg: dict, store, p: dict, w: dict, hands, now: float) -> bool:
    """Look once. The first look only remembers; a later one that differs wakes the mission and is done."""
    k, s, seen, why, said = w["kind"], w["spec"], None, "", ""
    if k == "number":
        r = read_get(store, p["id"], s["read"])
        got, why = await hands.read(r) if r else (None, "the reading is gone")
        n = (got or {}).get(s["path"])
        if n is not None:
            read_set(store, r["id"], got, now)
            seen = "yes" if (n > s["than"] if s["op"] == "above" else n < s["than"]) else "no"
            said = f"{s['words'][:1].upper() + s['words'][1:]} is {num_words(n)}, {s['op']} {num_words(s['than'])}"
        elif not why:
            why = "that number isn't in the answer any more"
    elif k == "file":
        f = Path(str(cfg.get("workspace") or "") or ".").expanduser() / s["path"]
        with contextlib.suppress(OSError):
            st = f.stat()
            seen = f"{st.st_size}:{st.st_mtime_ns}"
        seen, said = seen or "none", f"{s['path']} changed"
    elif k == "page":
        words, why = await hands.page(s["url"])
        if words:
            seen = hashlib.sha256(re.sub(r"\s+", " ", words).encode()).hexdigest()[:16]
        said = f"The page {plain(s['url'], 80)} changed"
    elif k == "job":
        r = store.db.execute("SELECT id FROM fabric_runs WHERE kind='flow' AND ref=? AND finished_at IS NOT NULL ORDER BY finished_at DESC LIMIT 1", (s["flow"],)).fetchone()
        seen, said = (r["id"] if r else "none"), f"{s['flow'].replace('-', ' ')} finished"
    elif k == "mail":
        got, why = await hands.mail(s["from"])
        seen, said = (got or "none") if not why else None, f"A mail came from {s['from']}"
    if seen is None:
        n = int(w["fails"] or 0) + 1
        store.db.execute("UPDATE pursuit_watch SET fails=?, last_at=?, state=? WHERE id=?", (n, now, "off" if n >= GIVE_UP else "on", w["id"]))
        store.db.commit()
        if n >= GIVE_UP:
            pm.note(store, p["id"], "limit", f"It can't watch {words_of(w)} any more: {plain(why, 160) or 'no answer'}. It still wakes at its own time.", now)
        return False
    fired = bool(w["last"]) and seen != w["last"] and not (k == "number" and seen == "no") and not (k in ("mail", "job") and seen == "none")
    store.db.execute("UPDATE pursuit_watch SET last=?, last_at=?, fails=0, state=? WHERE id=?", (seen, now, "fired" if fired else "on", w["id"]))
    store.db.commit()
    if fired:
        pm.wake(store, p["id"], said, now)
        pm.note(store, p["id"], "look", said + ". That woke it.", now)
    return fired


def words_of(w: dict) -> str:
    s = w["spec"]
    return {"number": lambda: f"{s['words']} going {s['op']} {num_words(s['than'])}", "file": lambda: f"{s['path']} changing", "page": lambda: f"a change on {plain(s['url'], 70)}",
            "job": lambda: f"{s['flow'].replace('-', ' ')} finishing", "mail": lambda: f"a mail from {s['from']}"}[w["kind"]]()


ASK = """
 "wake_if": [up to five things that should wake it sooner, only when one would change what you do: {"kind": "number", "number": "an id from NUMBERS IT CAN WATCH", "when": "above" or "below", "than": 0, "why": ""},
   {"kind": "file", "path": "in the workspace"}, {"kind": "page", "url": "https://..."}, {"kind": "job", "name": "another mission here"}, {"kind": "mail", "from": "an address"}],"""


def text(store, p: dict, now: float) -> str:
    """For the thinking: the numbers a watch or a stop can name, and what it is watching."""
    out, n = [], 0
    for r in reads(store, p["id"]):
        for path, v in r["numbers"].items():
            if n < 30:
                out.append(f"- {r['id']}:{path} = {num_words(v)} ({read_words(r, path)}, read {pm.ago_words(r['at'], now)})")
                n += 1
    ws = listing(store, p["id"])
    return ("NUMBERS IT CAN WATCH:\n" + "\n".join(out) if out else "") + ("\nWoken early by: " + "; ".join(words_of(w) for w in ws) + "." if ws else "")


_WORTH = re.compile(r"(?i)(^|[._])(equity|net_?worth|net_?value|total_?value|portfolio_?value|account_?value|balance|total_?balance)$")
_CASH = re.compile(r"(?i)(^|[._])(cash|available\w*|buying_?power|wallet|credits?|funds?)$")


def choices(store, pid: str, now: float) -> list[dict]:
    """The numbers a person can pick for their stop."""
    out = [{"read": r["id"], "path": path, "n": v, "words": read_words(r, path), "ago": pm.ago_words(r["at"], now)} for r in reads(store, pid) for path, v in r["numbers"].items()]
    # what the account is worth before what one share costs: the first one is what the page has picked already
    return sorted(out, key=lambda c: 0 if _WORTH.search(c["path"]) else 1 if _CASH.search(c["path"]) else 2)[:40]
