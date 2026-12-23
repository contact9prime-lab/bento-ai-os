"""Bento as an MCP server: another AI app the person connected reads and changes their goals,
projects, companies, missions, agents and apps.

Asked for as "make sure that any tool made has an MCP to it, like goal, projects, companies, mission,
agents". Inside Bento they are on the lead's door (parts.FAMILIES, executors.PARTS_DOOR_TOOLS). This is
the other direction: Claude Desktop, Cursor or a CLI in somebody's own terminal calling this machine.

How it stays the person's:

- **A key is minted by the person, signed in, and shown once.** Only its hash is kept, in the account's
  own `mcp-clients.json`. It names the parts it reaches, whether it may ask for changes, and when it
  ends (never by itself, unless they say). No agent tool makes one.
- **The caller is a principal, `client:<id>`, whose whole reach is the grants the mint wrote**:
  `bento.read` and `bento.change` on `part:<part>`. Everything else is refused before any default
  (policy.PDP._default). Revoke the key, or the grant in Permissions, and it is over.
- **What it may do is the parts table's tools and nothing beside them**: no shell, no files, no mail, no
  settings, no memory.
- **Every change is a yes on the person's own card**, at every autonomy level, naming the app that asked
  (`Agent.ask_always`). The tool then runs as the person's own agent, so it passes the same gate, with
  the turn marked as coming from outside. Nobody at a screen or a paired phone: the answer is no, now.
- **A long step doesn't hold the caller.** An app gives up on a call after about a minute, and a yes or a
  department's work takes longer. Past `HOLD_S` the answer is "[working]" and an id for `bento_result`.

The door is `POST /api/mcp/bento` with `Authorization: Bearer <key>` (server.py), and `bento mcp stdio`
is the same door for an app that can only start a program.
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import re
import secrets
import time
import uuid
from pathlib import Path

from . import constcmp, parts

FILE = "mcp-clients.json"
PREFIX = "bento_"
PATH = "/api/mcp/bento"
SOURCE = "client"                # the grants a mint writes, and a revoke takes back
READ, CHANGE = "bento.read", "bento.change"
MAX_CLIENTS = 20
HOLD_S = 45.0                    # after this a call answers "[working]" instead of holding on
KEEP_S = 3600.0                  # how long a finished answer waits to be read
CALLS = (120, 60)                # calls, seconds, per key
GUESSES = (20, 60)               # wrong keys, seconds, per address
RESULT = {"name": "bento_result", "description": "What came of an earlier call that answered [working] with an id: the person's yes "
          "or no, or the finished work. Ask again if it is still working.",
          "parameters": {"type": "object", "properties": {"id": {"type": "string", "description": "the id from [working]"}},
                         "required": ["id"]}}

_hits: dict[str, list] = {}
_work: dict[str, dict] = {}


class ClientError(ValueError):
    """Why a key can't be made, in a sentence."""


# ---- the keys ------------------------------------------------------------------------------

def _home(uid: str | None = None) -> Path:
    from . import users
    return Path(users.home_for(users.current() if uid is None else uid))


def _read(uid: str | None = None) -> list[dict]:
    with contextlib.suppress(OSError, ValueError):
        rows = json.loads((_home(uid) / FILE).read_text("utf-8"))
        return [r for r in rows if isinstance(r, dict) and r.get("id")] if isinstance(rows, list) else []
    return []


def _write(rows: list[dict], uid: str | None = None) -> None:
    p = _home(uid) / FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{FILE}.{uuid.uuid4().hex[:6]}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    os.replace(tmp, p)


def _hash(key: str) -> str:
    return hashlib.sha256(str(key or "").encode()).hexdigest()


def clean_parts(v) -> list[str]:
    want = [str(x).strip().lower() for x in (v if isinstance(v, (list, tuple)) else str(v or "").split(",")) if str(x).strip()]
    bad = [x for x in want if x not in parts.FAMILIES]
    if bad:
        raise ClientError(f"no part called {', '.join(bad)}. They are: {', '.join(parts.FAMILIES)}")
    return [x for x in parts.FAMILIES if x in want] or list(parts.FAMILIES)


def mint(store, name: str, reach=None, changes: bool = True, days: float = 0) -> tuple[str, dict]:
    """(the key, shown once; what is kept). The person's own act: a route or the terminal."""
    from . import teamlink
    name = " ".join(teamlink.plain(name, 40, newlines=False).split())
    if not name:
        raise ClientError("say which app this is for, for example Claude Desktop")
    rows = _read()
    live = [r for r in rows if not ended(r)]
    if any(r["name"].lower() == name.lower() for r in live):
        raise ClientError(f"{name} is connected already. Disconnect it first, or give this one another name")
    if len(live) >= MAX_CLIENTS:
        raise ClientError(f"{MAX_CLIENTS} apps is the most. Disconnect one you don't use")
    try:
        days = max(0.0, min(3650.0, float(days or 0)))
    except (TypeError, ValueError):
        raise ClientError("days is a number") from None
    key, now = PREFIX + secrets.token_urlsafe(32), time.time()
    row = {"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24].strip("-") + "-" + uuid.uuid4().hex[:4],
           "name": name, "hash": _hash(key), "parts": clean_parts(reach), "changes": bool(changes), "created_at": now,
           "expires_at": now + days * 86400 if days else 0, "revoked_at": 0, "last_at": 0}
    row["id"] = row["id"].lstrip("-")
    _write([r for r in rows if not ended(r) or r.get("revoked_at", 0) > now - 30 * 86400] + [row])
    for part in row["parts"]:
        for action in (READ, CHANGE) if row["changes"] else (READ,):
            store.add_grant("client", row["id"], action, f"part:{part}", source=SOURCE, source_ref=f"client:{row['id']}",
                            note=f"{name} may {'read' if action == READ else 'ask to change'} your {part}",
                            **({"expires_at": row["expires_at"]} if row["expires_at"] else {}))
    _ledger(store, "client.connect", row, "connected " + name + ": " + ", ".join(row["parts"])
            + (", reads and asks before each change" if row["changes"] else ", reads only"))
    return key, public(row)


def ended(row: dict) -> str:
    if row.get("revoked_at"):
        return "disconnected"
    return "expired" if row.get("expires_at") and row["expires_at"] < time.time() else ""


def revoke(store, ref: str) -> dict:
    rows = _read()
    row = next((r for r in rows if not ended(r) and ref and ref.lower() in (r["id"], r["name"].lower())), None) \
        or next((r for r in rows if not r.get("revoked_at") and ref and ref.lower() in (r["id"], r["name"].lower())), None)
    if not row:
        raise ClientError(f"no connected app called {ref}")
    row["revoked_at"] = time.time()
    _write(rows)
    store.revoke_grants_for("client", row["id"], SOURCE)
    _ledger(store, "client.disconnect", row, f"disconnected {row['name']}")
    return public(row)


def public(row: dict) -> dict:
    return {k: row.get(k) for k in ("id", "name", "parts", "changes", "created_at", "expires_at", "revoked_at", "last_at")} \
        | {"state": ended(row) or "connected"}


def listing(uid: str | None = None, all_: bool = False) -> list[dict]:
    return [public(r) for r in sorted(_read(uid), key=lambda r: -float(r.get("created_at") or 0)) if all_ or not ended(r)]


def _ledger(store, action: str, row: dict, detail: str) -> None:
    from . import users
    store.audit_add(uid=users.current() or "", principal_kind="user", principal_id="", action=action,
                    resource=f"client:{row['id']}", effect="allow", rule="person", outcome="ok", detail=detail)


def owner_of(key: str) -> tuple[str | None, dict | None, str]:
    """(account, its row, why not). The account comes from the key alone: the caller has no cookie."""
    from . import users
    h = _hash(key)
    if not str(key or "").startswith(PREFIX):
        return None, None, "this door takes the key Bento showed when the app was connected"
    # with accounts a key is always one account's: a machine key from before them went to the first (users.adopt)
    for uid in [u["id"] for u in users.list_users()] if users.enabled() else [""]:
        for r in _read(uid):
            if constcmp.same(str(r.get("hash") or ""), h):
                why = ended(r)
                return uid, r, (f"this app was {why}. Connect it again in Bento, under Settings, Permissions" if why else "")
    return None, None, "that key isn't one of this machine's"


def too_many(who: str, ceiling: tuple = CALLS) -> bool:
    n, window = ceiling
    now = time.time()
    hits = [t for t in _hits.get(who, []) if now - t < window]
    if len(hits) >= n:
        _hits[who] = hits
        return True
    _hits[who] = hits + [now]
    if len(_hits) > 2000:                                 # addresses come and go; none is kept for good
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > window]:
            _hits.pop(k, None)
    return False


# ---- what it is offered ----------------------------------------------------------------------

def part_of(tool: str) -> str:
    return next((p for p in parts.FAMILIES if tool in parts.tools_of(p)), "")


def may(pdp, row: dict, part: str, change: bool, probe: bool = False):
    from .policy import Principal
    return pdp.decide(Principal("client", row["id"]), CHANGE if change else READ, f"part:{part}",
                      {"surface": "mcp", "risk": "risky" if change else "safe", "tool": "",
                       "reason": f"{row['name']} {'asks to change' if change else 'reads'} your {part}", **({"audit": False} if probe else {})})


def tools_for(pdp, row: dict) -> list[dict]:
    from .tools import TOOL_SCHEMAS
    by = {t["name"]: t for t in TOOL_SCHEMAS}
    out = []
    for p, f in parts.FAMILIES.items():
        for k in ("read", "make", "change"):
            if may(pdp, row, p, k != "read", probe=True).effect != "allow":
                continue
            out += [{**by[t], "_read": k == "read"} for t in f[k] if t in by]
    return out + ([RESULT] if out else [])


def mcp_shape(schemas: list[dict]) -> list[dict]:
    return [{"name": t["name"], "description": t["description"], "inputSchema": t["parameters"],
             "annotations": {"readOnlyHint": t["name"] == RESULT["name"] or bool(t.get("_read"))}} for t in schemas]


def words(row: dict) -> str:
    return ("Bento, the person's own agent system, running on their machine. These tools read"
            + (" and change " if row.get("changes") else " ") + "their " + ", ".join(row["parts"]) + ". "
            + ("Bento asks them for a yes before anything changes: a call may answer [working] with an id while it waits, and "
               "bento_result says how it ended. " if row.get("changes") else "This key reads only. ")
            + "Read what is there first (goal_status, project_list, mission_status) and change that before making a second one.")


# ---- a call ------------------------------------------------------------------------------------

def _agent(cfg: dict, toolbox, row: dict, approver):
    from .agent import Agent
    from .policy import MAIN

    async def quiet(_ev):
        return None
    a = Agent(cfg, toolbox, "", quiet, approver, principal=MAIN, surface="mcp",
              tool_filter=[t for p in row["parts"] for t in parts.tools_of(p)])
    a.autonomy = cfg.get("autonomy", "")
    # what it asks for was written outside this machine, by an app that may have read anything
    a.taint = [{"tool": "a connected AI app", "source": row["name"], "at": time.time()}]
    a.ask_always = frozenset(t for p in row["parts"] for t in parts.tools_of(p) if t not in parts.READS)
    a.asked_by = row["name"]
    return a


async def call(cfg: dict, toolbox, row: dict, name: str, args: dict, approver, uid: str = "") -> tuple[str, bool]:
    """One tool call by a connected app: (words, ok). Runs in the account the key is of."""
    if name == RESULT["name"]:
        return await _result(row, str((args or {}).get("id") or ""))
    part = part_of(name)
    if not part or name not in {t["name"] for t in tools_for(toolbox.pdp, row)}:
        have = ", ".join(t["name"] for t in tools_for(toolbox.pdp, row)) or "nothing any more"
        return f"[denied] {row['name']} can't use {name or 'that'} here. It has: {have}", False
    dec = may(toolbox.pdp, row, part, name not in parts.READS)
    if dec.effect != "allow":
        return f"[denied] {dec.reason}", False
    a = _agent(cfg, toolbox, row, approver)
    wid = uuid.uuid4().hex[:10]
    task = asyncio.create_task(a.call_tool(name, dict(args or {}), f"mcp-{wid}", offered=True))
    _work[wid] = {"task": task, "client": row["id"], "tool": name, "at": time.time()}
    for k in [k for k, w in _work.items() if w["task"].done() and time.time() - w["at"] > KEEP_S]:
        _work.pop(k, None)
    return await _wait(wid)


async def _wait(wid: str) -> tuple[str, bool]:
    w = _work[wid]
    done, _ = await asyncio.wait({w["task"]}, timeout=HOLD_S)
    if not done:
        return (f"[working] {w['tool']} isn't finished: it waits for the person's yes in Bento, or it is being done. It carries on "
                f"by itself. Ask bento_result with id {wid} in a while.", True)
    _work.pop(wid, None)
    try:
        out, ok = w["task"].result()[:2]
    except Exception as e:                                           # noqa: BLE001
        return f"[error] {type(e).__name__}: {e}", False
    return str(out or ""), bool(ok)


async def _result(row: dict, wid: str) -> tuple[str, bool]:
    w = _work.get(wid)
    if not w or w["client"] != row["id"]:
        return "[error] nothing is waiting under that id. It was read already, or Bento restarted since", False
    return await _wait(wid)


async def handle(cfg: dict, toolbox, row: dict, msg, approver, uid: str = "") -> dict | None:
    """One JSON-RPC message; None for a notification."""
    from . import mcpbridge
    if not isinstance(msg, dict):
        return mcpbridge._err(None, -32700, "not a JSON-RPC message")
    rid, method = msg.get("id"), str(msg.get("method") or "")
    if rid is None:
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    if method == "initialize":
        from . import __version__
        return ok({"protocolVersion": mcpbridge.PROTOCOL, "capabilities": {"tools": {}},
                   "serverInfo": {"name": "bento", "version": __version__}, "instructions": words(row)})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": mcp_shape(tools_for(toolbox.pdp, row))})
    if method != "tools/call":
        return mcpbridge._err(rid, -32601, f"unknown method '{method}'")
    p = msg.get("params") or {}
    args = p.get("arguments")
    out, fine = await call(cfg, toolbox, row, str(p.get("name") or ""), args if isinstance(args, dict) else {}, approver, uid)
    return mcpbridge._text(rid, out, is_error=not fine)


def used(uid: str, row: dict) -> None:
    """When it last called, written at most once a minute."""
    if time.time() - float(row.get("last_at") or 0) < 60:
        return
    rows = _read(uid)
    for r in rows:
        if r["id"] == row["id"]:
            r["last_at"] = time.time()
    with contextlib.suppress(OSError):
        _write(rows, uid)


# ---- how to add it ------------------------------------------------------------------------------

def setup(base: str, key: str, bento: str = "bento") -> list[dict]:
    """The lines to paste, for the apps people have."""
    url = base.rstrip("/") + PATH
    return [
        {"id": "claude-code", "title": "Claude Code", "how": "Run this in a terminal.",
         "text": f'claude mcp add --transport http bento {url} --header "Authorization: Bearer {key}"'},
        {"id": "config", "title": "Cursor and others that take an address", "how": "Add this to the app's MCP settings (mcp.json).",
         "text": json.dumps({"mcpServers": {"bento": {"url": url, "headers": {"Authorization": f"Bearer {key}"}}}}, indent=2)},
        {"id": "stdio", "title": "Claude Desktop, on this computer", "how": "Settings, Developer, Edit Config, then add this and restart it.",
         "text": json.dumps({"mcpServers": {"bento": {"command": bento, "args": ["mcp", "stdio"],
                                                       "env": {"BENTO_MCP_KEY": key, "BENTO_MCP_URL": url}}}}, indent=2)},
    ]


def stdio(url: str, key: str, lines, write) -> int:
    """`bento mcp stdio`: the same door for an app that only starts programs. A line in, a line out."""
    import httpx
    with httpx.Client(timeout=HOLD_S + 30, trust_env=False) as c:
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                rid = (json.loads(line) or {}).get("id")
            except (ValueError, AttributeError):
                rid = None
            try:
                r = c.post(url, content=line.encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
                body = r.json() if r.content else None
                if r.status_code >= 400:
                    raise ValueError((body or {}).get("error") or f"Bento answered {r.status_code}")
            except Exception as e:                                   # noqa: BLE001
                why = str(e) if isinstance(e, ValueError) else f"Bento isn't answering at {url}. Is it running?"
                body = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": why}} if rid is not None else None
            if body is not None:
                write(json.dumps(body, ensure_ascii=False) + "\n")
    return 0
