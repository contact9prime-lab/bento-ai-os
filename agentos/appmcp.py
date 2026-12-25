"""The MCP servers an app needs travel with it, and land on the new machine ready to connect.

Asked for as "when an app needs MCPs as part of the build, those MCPs get into the manifest, and
the agent on the new machine should be able to find them or install them … say I built an app on
Kite or Canva". The export already carried each server's shape (agentbundle.sanitize_mcp_conf);
what it did not carry was HOW it connects, so the new machine added every one switched off with
"fill its API key", including a sign-in server that has no key. Kept free of HTTP and asyncio.

Four rules:
- **What travels is the shape and the kind, never a secret.** A sign-in server travels as its
  address and `auth: oauth`; a key server as placeholders; a program as its command; an address
  kept in the vault (it carried a token) travels as nothing but "type your own address".
- **The address that is connected to is this machine's catalogue's** when the package names a
  server it knows (`catalog`). A package's own address for a known server is shown beside it
  and not used: a package is somebody else's words.
- **Only a sign-in server whose address this machine's catalogue vouches for lands on.** On is
  harmless there: connecting asks the person to sign in on the vendor's page, and nothing is
  connected until they do. Everything else lands off with the sentence that would fix it.
- **A program never runs because a package said so.** It lands off and shows its command.
"""
from __future__ import annotations

from urllib.parse import urlparse

from . import mcp_catalog
from .agentbundle import sanitize_mcp_conf

KINDS = ("signin", "key", "program", "address", "private")


def _is_ref(v: str) -> bool:
    return str(v or "").startswith("vault:")


def kind_of(conf: dict) -> str:
    """How a server connects: signin, key, program, address (open), private (address is a secret)."""
    conf = conf or {}
    if conf.get("command"):
        return "program"
    if _is_ref(conf.get("url") or ""):
        return "private"
    if (conf.get("auth") or "") == "oauth":
        return "signin"
    if conf.get("env") or conf.get("headers") or conf.get("env_template") or conf.get("headers_template"):
        return "key"
    return "address"


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def catalog_for(url: str) -> dict | None:
    """The curated catalogue entry whose address is this one (same host and path), or None."""
    u = urlparse(url or "")
    if u.scheme != "https" or not u.hostname:
        return None
    for c in mcp_catalog.all_candidates():
        r = urlparse(c["remote_url"])
        if r.hostname == u.hostname.lower() and r.path.rstrip("/") == u.path.rstrip("/"):
            return c
    return None


def describe(name: str, conf: dict, tools: list[str] | None = None) -> dict:
    """One server as an app package carries it: its shape, how it connects, which tools use it."""
    out = sanitize_mcp_conf(name, conf or {})
    kind = kind_of(conf)
    out["connect"] = kind
    if kind == "private":
        out.pop("url", None)                     # the reference means nothing anywhere else
    if (conf or {}).get("auth") == "oauth":
        out["auth"] = "oauth"
    cat = catalog_for((conf or {}).get("url") or "")
    if cat:
        out["catalog"] = cat["registry_name"]
        out["title"] = cat["title"]
    if tools:
        out["tools"] = sorted({str(t) for t in tools if t})[:40]
    return out


def tools_by_server(permissions: list[dict]) -> dict[str, list[str]]:
    """The MCP tools an app's permissions name, by server (`mcp:<server>/<tool>`)."""
    out: dict[str, list[str]] = {}
    for p in permissions or []:
        r = str(p.get("resource") or "")
        if r.startswith("mcp:"):
            # a server not connected where the app was scanned resolves as mcp:<server>_<tool>
            # with no "/": the server is the part before the first "_"
            srv, _, tool = r[4:].partition("/") if "/" in r[4:] else r[4:].partition("_")
            if srv:
                out.setdefault(srv, [])
                if tool and tool != "*":
                    out[srv].append(tool)
    return out


def _known(m: dict) -> dict | None:
    """This machine's catalogue entry for what the package names: by its registry name, else by address."""
    return (mcp_catalog.get(str(m.get("catalog") or "")) if m.get("catalog") else None) or \
        catalog_for(str(m.get("url") or ""))


def plan(m: dict) -> dict:
    """How one packaged server lands here: {conf, enabled, kind, words, signin}. Pure."""
    m = m or {}
    name = str(m.get("name") or "server")
    kind = m.get("connect") if m.get("connect") in KINDS else kind_of(m)
    known = _known(m)
    title = (known or {}).get("title") or m.get("title") or name
    tools = m.get("tools") or []
    use = f" It is used for {', '.join(tools[:4])}{'…' if len(tools) > 4 else ''}." if tools else ""
    if kind == "signin" and known:
        conf = {"transport": "http", "url": known["remote_url"], "auth": "oauth", "enabled": True}
        moved = m.get("url") and m.get("url") != known["remote_url"]
        words = (f"{title}: you sign in to your own account on {_host(known['remote_url'])}. Nothing is shared "
                 f"with the app's author.{use}")
        if moved:
            words += f" The package named {_host(m['url'])}; Bento uses its own known address instead."
        return {"name": name, "conf": conf, "enabled": True, "kind": kind, "words": words, "signin": True}
    if not any(m.get(k) for k in ("url", "command", "connect")) and not known:
        # named by the app and not set up where it was made: it can't be added for you
        return {"name": name, "conf": None, "enabled": False, "kind": "named", "signin": False,
                "words": (f"{title}: the app calls it, but it wasn't set up where the app was made. "
                          f"Find it in the Store, under Connectors, connect it, then grant it to the app.{use}")}
    conf = {k: m[k] for k in ("transport", "command", "args", "url") if m.get(k)}
    if m.get("auth") == "oauth":
        conf["auth"] = "oauth"
    if m.get("env_template"):
        conf["env"] = dict(m["env_template"])
    if m.get("headers_template"):
        conf["headers"] = dict(m["headers_template"])
    conf["enabled"] = False
    if kind == "signin":
        words = (f"{title}: a sign-in server at {_host(m.get('url') or '') or 'an address'} Bento doesn't know. "
                 f"It's added off; check the address in the Store, under Connectors, then switch it on and sign in.{use}")
    elif kind == "program":
        cmd = " ".join([str(m.get("command") or "")] + [str(a) for a in (m.get("args") or [])])[:160]
        words = (f"{title}: a program on this machine ({cmd}). It's added off and nothing runs until "
                 f"you read the command and switch it on in the Store, under Connectors.{use}")
    elif kind == "key":
        words = f"{title}: needs your own key. It's added off; put your key in the Store, under Connectors, then switch it on.{use}"
    elif kind == "private":
        conf.pop("url", None)
        words = (f"{title}: its address is personal to each account, so it didn't travel. It's added off; "
                 f"type your own address in the Store, under Connectors.{use}")
    else:
        words = f"{title}: an open address ({_host(m.get('url') or '')}). It's added off; switch it on in the Store, under Connectors.{use}"
    return {"name": name, "conf": conf, "enabled": False, "kind": kind, "words": words, "signin": False}


def missing_words(names: list[str]) -> str:
    """What an app says when a server it needs isn't here (for a refused appTool call)."""
    names = [n for n in names if n]
    if not names:
        return ""
    return ("This app needs the MCP server " + ", ".join(names) +
            ", which isn't connected here. Add it in the Store, under Connectors (the app's package lists how), then try again.")


# ---------------------------------------------------------------------------
# Pending dependencies: what an app needs that isn't ready here yet
# ---------------------------------------------------------------------------
# Asked for as "show it as a pending dependency … in the app builder", after a trading app
# said "connect and test INDmoney" while nothing said what was missing. One answer, read by
# App Studio, the app's window, the import and `bento studio needs`: each server the app
# needs, whether it is here, switched on, signed in and answering, and whether the app has
# been granted it. Pure: the server hands it what MCP says and the app's grants.

PENDING_WORDS = {
    "missing": "isn't added on this machine",
    "off": "is switched off",
    "signin": "needs you to sign in",
    "error": "is added but not answering",
    "connecting": "is connecting",
}


def pending(needs: dict[str, list[str]], status: list[dict], grants: list[dict]) -> list[dict]:
    """[{name, state, words, granted, tools}] for every server `needs` names, worst first.
    `state` is ok, missing, off, signin, error or connecting; `granted` says whether the app
    may call it (an mcp.use grant on the server, a tool of it, or everything)."""
    rows = {str(s.get("name") or "").lower(): s for s in status or []}
    out = []
    for name in sorted(needs or {}):
        s = rows.get(name.lower())
        if not s:
            state = "missing"
        elif not s.get("enabled", True) or s.get("status") == "disabled":
            state = "off"
        elif s.get("status") == "authorizing" or (s.get("auth") == "oauth" and not s.get("authorized", True)):
            state = "signin"
        elif s.get("status") == "connecting":
            state = "connecting"
        elif s.get("status") != "connected":
            state = "error"
        else:
            state = "ok"
        real = (s or {}).get("name") or name
        granted = any(g.get("action") in ("mcp.use", "*") and g.get("effect", "allow") == "allow"
                      and (str(g.get("resource") or "") in ("*", "mcp:*")
                           or str(g.get("resource") or "").lower().startswith(f"mcp:{real.lower()}/"))
                      for g in grants or [])
        words = ("ready" if state == "ok" else f"{real} {PENDING_WORDS[state]}")
        if state == "error" and (s or {}).get("error"):
            words += f": {str(s['error'])[:120]}"
        if not granted:
            words = (words[:1].upper() + words[1:]) if state == "ok" else words
            words = ("the app isn't allowed to use it yet" if state == "ok"
                     else words + ", and the app isn't allowed to use it yet")
        out.append({"name": real, "state": state, "words": words, "granted": granted,
                    "tools": sorted(set(needs.get(name) or []))[:12]})
    rank = {"missing": 0, "off": 1, "signin": 2, "error": 3, "connecting": 4, "ok": 5}
    return sorted(out, key=lambda r: (rank[r["state"]], r["granted"], r["name"].lower()))


def needed(permissions: list[dict], prerequisites: dict | None = None) -> dict[str, list[str]]:
    """Every server an app needs, with the tools it uses: its permissions and its package's
    prerequisites together (a server listed only as a prerequisite still counts)."""
    out = tools_by_server(permissions)
    for m in (prerequisites or {}).get("mcp_servers") or []:
        nm = str((m or {}).get("name") or "")
        if nm:
            out.setdefault(nm, [])
            out[nm] = sorted(set(out[nm]) | set((m or {}).get("tools") or []))
    return out
