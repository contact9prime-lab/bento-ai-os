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
            srv, _, tool = r[4:].partition("/")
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
                 f"It's added off; check the address in MCP Servers, then switch it on and sign in.{use}")
    elif kind == "program":
        cmd = " ".join([str(m.get("command") or "")] + [str(a) for a in (m.get("args") or [])])[:160]
        words = (f"{title}: a program on this machine ({cmd}). It's added off and nothing runs until "
                 f"you read the command and switch it on in MCP Servers.{use}")
    elif kind == "key":
        words = f"{title}: needs your own key. It's added off; put your key in MCP Servers, then switch it on.{use}"
    elif kind == "private":
        conf.pop("url", None)
        words = (f"{title}: its address is personal to each account, so it didn't travel. It's added off; "
                 f"type your own address in MCP Servers.{use}")
    else:
        words = f"{title}: an open address ({_host(m.get('url') or '')}). It's added off; switch it on in MCP Servers.{use}"
    return {"name": name, "conf": conf, "enabled": False, "kind": kind, "words": words, "signin": False}


def missing_words(names: list[str]) -> str:
    """What an app says when a server it needs isn't here (for a refused appTool call)."""
    names = [n for n in names if n]
    if not names:
        return ""
    return ("This app needs the MCP server " + ", ".join(names) +
            ", which isn't connected here. Add it in MCP Servers (the app's package lists how), then try again.")
