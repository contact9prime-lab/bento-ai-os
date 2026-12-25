"""Search for the services a kind of work needs, and say what exists for each.

The first cut of needs.py named the services from a table somebody typed. The owner's
answer: "the idea is not to say these are a fixed catalogue which are there, but they should
be able to search". So the list comes from a search, every time:

- **The agent names the services** people in the person's country use for the work (it
  knows them: brokers in India, video tools, accounting packages), and this file adds the
  ones Bento has already checked. Nothing here is a closed list of services.
- **Each name is looked for** in Bento's checked catalogue, the public MCP registry (the
  local index, or online while it downloads), then npm and GitHub. The kind of work is
  searched too, for a service nobody named.
- **A hit has to name the service as a whole word.** The registry matches substrings, so
  "dhan" finds "dhanvrit": that is not Dhan, and listing it would be worse than nothing.
- **Each hit says what it is**: checked by Bento, published under the service's own name
  (the registry verifies a namespace against a domain or a GitHub account), in the registry
  by somebody else, an npm package, or a GitHub repository to read first. The agent tells
  the person which, because "a stranger wrote this and it runs on your machine" is not the
  same offer as "sign in to the vendor's own server".
- **It reads; it never connects.** Connecting is install_mcp_server or add_mcp_server, which
  a person confirms on a card every time.

What it finds is kept per chat for a few minutes (`needs.remember_found`), so the chat can
draw a button for each service the reply named and read the person's answer.
"""

from __future__ import annotations

import asyncio
import re

MAX_NAMES = 10
PER_NAME_S = 8.0
ALL_S = 16.0
EXTRA = 4

#: how a hit is said, best first
ORDER = ("connected", "setup", "waiting", "checked", "vendor", "registry", "npm", "github")
WORDS = {
    "connected": "connected here",
    "setup": "set up here",
    "waiting": "set up here, waiting for a sign-in or a switch",
    "checked": "checked by Bento, one step to connect",
    "vendor": "published by the service itself in the public registry",
    "registry": "in the public registry, written by somebody else",
    "npm": "an npm package written by somebody else; it would run on this machine",
    "github": "a GitHub repository, not ready to install: its README has to be read first",
}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _phrase(want: str, hay: str) -> bool:
    return bool(want) and bool(re.search(r"(?<![a-z0-9])" + re.escape(want) + r"(?![a-z0-9])", hay))


def _names_it(name: str, cand: dict, aliases=()) -> bool:
    """Does this candidate name the service? The whole name as a phrase ("zoho books"), the
    name run together ("zohobooks"), or a name Bento already knows it by. One word of a
    two-word name is not enough: "angel" is not Angel One and "books" is not Zoho Books."""
    hay = _norm(" ".join(str(cand.get(k) or "") for k in ("registry_name", "title", "vendor", "description",
                                                           "identifier", "homepage")))
    want = _norm(name)
    return any(_phrase(w, hay) for w in {want, want.replace(" ", ""), *(_norm(a) for a in aliases)} if len(w) >= 3)


def _in_name(name: str, cand: dict, aliases=()) -> bool:
    hay = _norm(" ".join(str(cand.get(k) or "") for k in ("registry_name", "title", "identifier")))
    want = _norm(name)
    return any(_phrase(w, hay) for w in {want, want.replace(" ", ""), *(_norm(a) for a in aliases)} if len(w) >= 3)


def _owner(cand: dict) -> str:
    """Who published it. The registry checks a namespace against a domain (com.upstox is
    upstox.com) or a GitHub account (io.github.<user>), so the owner is the domain's own
    label, never a sub-domain's: com.example-design.angel belongs to example-design."""
    rn = str(cand.get("registry_name") or "")
    if rn.startswith("github:"):
        return rn[7:].split("/")[0].lower()
    if rn.startswith("npm:"):
        pkg = rn[4:]
        return pkg[1:].split("/")[0].lower() if pkg.startswith("@") else ""
    parts = rn.split("/")[0].lower().split(".")
    if len(parts) >= 3 and parts[:2] == ["io", "github"]:
        return parts[2]
    return parts[1] if len(parts) >= 2 else ""


def _theirs(name: str, cand: dict, aliases=()) -> bool:
    """Published by the service itself: the owner IS the service's name (or a name Bento
    knows it by), exactly. A longer or shorter owner is somebody else."""
    own = re.sub(r"[^a-z0-9]", "", _owner(cand))
    names = {_norm(name).replace(" ", ""), *(_norm(a).replace(" ", "") for a in aliases)}
    return bool(own) and own in {n for n in names if len(n) >= 4}


def _kind(name: str, cand: dict, aliases=()) -> str:
    rn = str(cand.get("registry_name") or "")
    if cand.get("curated"):
        return "checked"
    if rn.startswith("github:") or cand.get("agentic"):
        return "github"
    if rn.startswith("npm:"):
        return "npm"
    return "vendor" if _theirs(name, cand, aliases) else "registry"


def _hit(name: str, cand: dict, cfg: dict, live: dict | None, aliases=(), unnamed: bool = False) -> dict:
    from . import needs
    kind = ("registry" if not str(cand.get("registry_name") or "").startswith(("npm:", "github:"))
            and not cand.get("curated") else _kind(name, cand)) if unnamed else _kind(name, cand, aliases)
    key = str(cand.get("key") or "")
    here = needs._state(cfg, key, live) if key else ""
    if here in ("connected", "setup", "waiting"):
        kind = here            # "setup": a terminal has no running servers to ask
    return {"registry_name": str(cand.get("registry_name") or ""), "key": key, "kind": kind,
            "remote": bool(cand.get("remote_url")),
            "official": (not unnamed) and _theirs(name, cand, aliases),
            "in_name": unnamed or _in_name(name, cand, aliases),
            "needs": [e["name"] for e in cand.get("env") or [] if e.get("required")][:4],
            "says": " ".join(str(cand.get("description") or "").split())[:140],
            "homepage": str(cand.get("homepage") or "")[:200]}


async def _one(name: str, seed: dict | None, cfg: dict, live: dict | None, store) -> dict:
    """Everything found for one named service, best first."""
    from . import mcp_catalog, mcp_store
    hits: list[dict] = []
    note = (seed or {}).get("note") or ""
    al = tuple((seed or {}).get("aliases") or ())
    if seed and seed.get("key"):
        cand = mcp_catalog.get(seed["key"])
        if cand:
            hits.append(_hit(name, cand, cfg, live, al))
    if not hits:
        for cand in mcp_catalog.search(name.split()[0] if name.split() else name, limit=6):
            if _names_it(name, cand, al):
                hits.append(_hit(name, cand, cfg, live, al))
    if not hits:
        try:
            found = await asyncio.wait_for(mcp_store.search_any(name, limit=12, store=store), PER_NAME_S)
        except Exception:                                            # noqa: BLE001
            found = []
        hits += [_hit(name, c, cfg, live, al) for c in found if _names_it(name, c, al)]
    if not any(h["kind"] in ("connected", "setup", "waiting", "checked", "vendor") for h in hits):
        try:
            deep = await asyncio.wait_for(
                mcp_store.search_deep(name, limit=8, exclude={h["registry_name"] for h in hits}), PER_NAME_S)
        except Exception:                                            # noqa: BLE001
            deep = []
        hits += [_hit(name, c, cfg, live, al) for c in deep if _names_it(name, c, al)]
    seen, out = set(), []
    sure = ("connected", "setup", "waiting", "checked", "vendor")
    # what is set up, checked or the service's own comes first; after that, something named
    # for the service beats something that only mentions it, whatever it is packaged as
    for h in sorted(hits, key=lambda h: (h["kind"] not in sure, not h["official"], not h["in_name"],
                                         ORDER.index(h["kind"]))):
        if h["registry_name"] in seen:
            continue
        seen.add(h["registry_name"])
        out.append(h)
    return {"name": name, "note": note, "hits": out[:3], "local": bool((seed or {}).get("local"))}


def _split(services) -> list[str]:
    if isinstance(services, (list, tuple)):
        raw = [str(x) for x in services]
    else:
        raw = re.split(r"[,;\n]| and | or ", str(services or ""))
    out, seen = [], set()
    for n in raw:
        n = " ".join("".join(ch for ch in n if ch >= " ").split()).strip(" .\"'")[:40]
        k = _norm(n)
        if len(k) < 2 or k in seen:
            continue
        seen.add(k)
        out.append(n)
    return out


async def search(cfg: dict, store, work: str, services="", live: dict | None = None) -> dict:
    """What exists for each service the agent named, plus what a search for the work found.
    Never raises: a source that fails is one fewer place looked in, and `looked` says so."""
    from . import mcp_store, needs
    work = " ".join(str(work or "").split())[:120]
    at = needs.where(cfg)
    kind = needs.kind_of(work)
    named = _split(services)
    # what Bento already knows for this kind of work in this country goes in too, so a
    # checked connector is never left out because the agent didn't think of its name
    seeds = needs.services(kind["id"], at["country"]) if kind else []
    by = {}
    for s in seeds:
        for a in [s["name"]] + list(s["aliases"]):
            by[_norm(a)] = s
    names, taken = [], set()
    for n in named:
        s = by.get(_norm(n))
        label = s["name"] if s else n
        if _norm(label) not in taken:
            taken.add(_norm(label))
            names.append((label, s))
    for s in seeds:
        if _norm(s["name"]) not in taken and (s["key"] or s["local"]):
            taken.add(_norm(s["name"]))
            names.append((s["name"], s))
    names = names[:MAX_NAMES]

    async def extra():
        if not work:
            return []
        try:
            got = await asyncio.wait_for(mcp_store.search_any(work, limit=8, store=store), PER_NAME_S)
        except Exception:                                            # noqa: BLE001
            got = []
        if len(got) < 2:
            try:
                q = f"{work} {at['name']}".strip() if at["name"] and kind and kind["id"] == "trading" else work
                got += await asyncio.wait_for(mcp_store.search_deep(q, limit=6), PER_NAME_S)
            except Exception:                                        # noqa: BLE001
                pass
        return got

    try:
        done = await asyncio.wait_for(
            asyncio.gather(*[_one(n, s, cfg, live, store) for n, s in names], extra(), return_exceptions=True),
            ALL_S)
    except Exception:                                                # noqa: BLE001
        done = []
    rows = [d for d in done[:-1] if isinstance(d, dict)] if done else []
    more = done[-1] if done and isinstance(done[-1], list) else []
    listed = {h["registry_name"] for r in rows for h in r["hits"]}
    others = []
    for c in more:
        if c.get("registry_name") in listed or any(_names_it(r["name"], c) for r in rows):
            continue
        listed.add(c.get("registry_name"))
        others.append(_hit(str(c.get("title") or c.get("registry_name") or ""), c, cfg, live, unnamed=True)
                      | {"title": str(c.get("title") or c.get("registry_name") or "")[:60]})
    # theirs first, then what can be connected soonest
    rows.sort(key=lambda r: (not r["local"], ORDER.index(r["hits"][0]["kind"]) if r["hits"] else 99))
    native = needs._native(cfg, (kind or {}).get("native") or "")
    return {"work": work, "kind": (kind or {}).get("id") or "", "label": (kind or {}).get("label") or work,
            "needs": (kind or {}).get("needs") or "", "caution": (kind or {}).get("caution") or "",
            "without": (kind or {}).get("without") or "", "where": at, "services": rows,
            "others": others[:EXTRA], "native": native, "timed_out": not done and bool(names)}


def _how(h: dict, prefix: str = "") -> str:
    if h["kind"] in ("connected", "setup"):
        return f"{WORDS[h['kind']]}: use its tools (mcp_{h['key']}_*)"
    if h["kind"] == "waiting":
        return "set up here and waiting for the person: they finish it on its card in the Store, under Connectors"
    if h["kind"] == "github":
        return (f"{h['registry_name']}, a GitHub repository"
                + (" by the service itself" if h["official"] else " somebody else wrote")
                + f": read its README first ({h['homepage'] or 'its page'}), say what it runs and needs, then "
                  f"{prefix}add_mcp_server on the person's yes")
    extra = (f"; needs {', '.join(h['needs'])}" if h["needs"] else "")
    said = WORDS[h["kind"]]
    if h["kind"] == "npm" and h["official"]:
        said = "an npm package from the service itself; it would run on this machine"
    where = "they sign in to it in their browser" if h["remote"] and not h["needs"] else \
        "it runs a program on this machine" if not h["remote"] else "it is reached at an address"
    return (f"{said}: {prefix}install_mcp_server registry_name \"{h['registry_name']}\" "
            f"({where}{extra})")


def text(res: dict, prefix: str = "") -> str:
    """What the agent reads back. Says what was found for each service, and what to ask."""
    at = res["where"]
    out = [f"Looked for services for '{res['work']}'"
           + (f", for someone in {at['name']} (by {at['how']})" if at["name"] else "")
           + ": Bento's checked list, the public MCP registry, npm and GitHub."]
    if res.get("timed_out"):
        out.append("The search didn't finish in time. Say so, and offer to look again.")
    for r in res["services"]:
        head = f"- {r['name']}" + (" (for their country)" if r["local"] else "")
        if not r["hits"]:
            out.append(head + ": no connector found anywhere. Say so plainly if they pick it.")
            continue
        h0 = r["hits"][0]
        about = r["note"] or (f"It says: {h0['says']}" if h0["says"] and h0["kind"] not in ("checked", "connected", "waiting")
                              else "")
        out.append(head + ": " + _how(h0, prefix) + (f". {about}" if about else ""))
        for h in r["hits"][1:]:
            out.append(f"    also {h['registry_name']} ({WORDS[h['kind']]})")
    if res["others"]:
        out.append("Also found for this kind of work (nobody named these; read what each says before "
                   "you mention it, most will not be what the person means):")
        for h in res["others"]:
            out.append(f"- {h['title']}: {_how(h, prefix)}" + (f". It says: {h['says']}" if h["says"] else ""))
    nat = res.get("native")
    if nat:
        out.append(f"- Bento's own {nat['tool']}: " + ("ready" if nat["ready"] else f"not set up. {nat['why']}"))
    have = [r["name"] for r in res["services"] if r["hits"] and r["hits"][0]["kind"] in ("connected", "setup")]
    if have:
        out.append(f"{have[0]} is connected: use it and don't ask which service.")
    elif res["services"] or res["others"]:
        out.append("Now ask the person, in your reply, which of these they have an account with. Name each one "
                   "with what was found for it, the ready ones first, and say when a connector was written by "
                   "somebody else or when nothing was found. Don't pick for them and don't build a replacement. "
                   "Connect only the one they name, the way it says above; they confirm it on a card.")
    else:
        out.append("Nothing was found. Ask the person which service they use, and look again with its name.")
    if res["caution"]:
        out.append(res["caution"])
    return "\n".join(out)


#: the same, said to the person in a terminal
SHORT = {"connected": "connected here", "setup": "set up here", "waiting": "set up here, waiting for you",
         "checked": "ready to connect, checked by Bento", "vendor": "ready to connect, from the service itself",
         "registry": "in the public registry, written by somebody else",
         "npm": "an npm package by somebody else; it runs on this machine",
         "github": "a GitHub repository by somebody else; read before adding"}


def report(res: dict) -> str:
    """What was found, for a person at a terminal (`bento services`)."""
    at = res["where"]
    how = {"their region setting": "your region setting"}.get(at.get("how"), at.get("how") or "")
    out = [f"Services for '{res['work']}'" + (f", for {at['name']} (from {how})" if at.get("name") else "")
           + ". Looked in Bento's checked list, the public MCP registry, npm and GitHub."]
    if res.get("timed_out"):
        out.append("The search didn't finish in time. Try again.")
    for r in res["services"]:
        if not r["hits"]:
            out.append(f"  {r['name']:<20}nothing found")
            continue
        h = r["hits"][0]
        said = SHORT[h["kind"]]
        if h["official"] and h["kind"] in ("npm", "github"):
            said = said.replace("by somebody else", "from the service itself")
        out.append(f"  {r['name']:<20}{said}" + (f"   {h['registry_name']}" if h["kind"] not in ("connected", "setup") else ""))
        if r["note"]:
            out.append(f"  {'':<20}{r['note']}")
        elif h["says"] and h["kind"] in ("registry", "npm", "github"):
            out.append(f"  {'':<20}it says: {h['says'][:90]}")
        if len(r["hits"]) > 1:
            out.append(f"  {'':<20}and {len(r['hits']) - 1} more: " + ", ".join(x["registry_name"] for x in r["hits"][1:]))
    if res["others"]:
        out.append("Also found for this work, which nobody named:")
        for h in res["others"]:
            out.append(f"  {h['registry_name']:<44} {h['says'][:70]}")
    nat = res.get("native")
    if nat:
        out.append(f"  {'Bento itself':<20}" + ("ready" if nat["ready"] else "not set up"))
    out.append("Your agent asks which of these you have an account with, says whose connector each is, and "
               "connects only the one you name, on a card.")
    return "\n".join(out)


def options(res: dict) -> list[dict]:
    """For the chat's buttons and for reading the answer: each service by name, with how its
    best hit is connected. No addresses."""
    out = []
    for r in res["services"]:
        h = r["hits"][0] if r["hits"] else None
        out.append({"name": r["name"], "catalog": bool(h and h["kind"] in ("checked", "vendor") and h["remote"]
                                                      and not h["needs"]),
                    "kind": h["kind"] if h else "none", "how": h["registry_name"] if h else "",
                    "note": (r["note"] or (WORDS[h["kind"]] if h else "no connector found"))[:120]})
    return out
