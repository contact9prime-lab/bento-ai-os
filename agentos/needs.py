"""Kinds of work that need an account somewhere: the agent searches, then asks.

Asked for as "if I say I would like to trade in the stock with AI, the AI needs the tool to
trade, the tool may not be there, hence it may need MCP, so find the list of MCP and ask: do
you have these accounts, Kite, INDmoney or Dhan, because you are in India. That
intuitiveness should be there. Similarly make a video using a character, so it gives the
option of Runway, Higgsfield". The first cut answered from a table of services typed in
here, and the owner's answer was "the idea is not to say these are a fixed catalogue which
are there, but they should be able to search". So:

- **The list of services comes from a search** (servicefind.py, the `find_services` tool):
  the agent names the services people in the person's country use, and each is looked for in
  Bento's checked list, the public MCP registry, npm and GitHub. Nothing here is the list.
- **This file is the head start.** `KINDS` are the kinds of work recognised by plain code, so
  the search is asked for FIRST, before the lead improvises (the way who-does-the-work is
  said first, dispatch.py). `CATALOG_KINDS` and each kind's `others` are names Bento already
  knows for a country: they go into the search so a checked connector is never left out,
  and they are never the whole answer. Any other kind of work is covered by `general_note`.
- **Where the person is comes from the machine** (`localeinfo.effective`), and the line says
  which it was: their own region setting, or the clock's time zone.
- **It only reads.** Nothing here connects anything. Connecting is `install_mcp_server` or
  `add_mcp_server`, which a person confirms on a card every time.
- **Nothing is asked twice**: a way recorded for the request (ways.py) speaks first, and a
  service of the kind that is already set up is simply used.

Kept free of HTTP and asyncio: `bento services` reads the same head start with the server
down, and `bento services find …` is the search.
"""

from __future__ import annotations

import re

#: Every kind of work this file knows. `strong` is a regex that names the kind alone; `pairs`
#: are two word sets that must both be present (a verb and a thing), so "share this file" and
#: "is it in stock" are not trading. `needs` finishes "…which needs".
KINDS: list[dict] = [
    {
        "id": "trading", "label": "trading and investing",
        "needs": "an account with a broker",
        "strong": [r"\bdemat\b", r"\bbroker(age|s)?\b", r"\bintra-?day\b", r"\bnifty\b", r"\bsensex\b",
                   r"\bmutual funds?\b", r"\b(stock|share|equity) ?markets?\b", r"\bf\s?&\s?o\b",
                   r"\balgo(rithmic)? trad", r"\bmy (portfolio|holdings)\b",
                   r"\b(options?|futures) trading\b", r"\btrad(e|ing) (in )?(options|futures)\b",
                   r"\bstock trading\b", r"\bplace (an? )?(buy|sell)? ?orders?\b"],
        "pairs": [({"trade", "trades", "trading", "trader", "buy", "sell", "invest", "investing",
                    "investment"},
                   {"stock", "stocks", "shares", "equity", "equities", "etf", "etfs"})],
        "caution": ("Placing an order spends the person's money. Never place, change or cancel one "
                    "they did not ask for in so many words, and say what an order will do before "
                    "you ask to place it."),
        "without": "explain, research and compare with public market data",
        "others": [
            {"name": "Dhan", "countries": ["IN"], "aliases": ["dhan", "dhanhq"],
             "note": "no hosted connector; the ones people run need its API details"},
            {"name": "Groww", "countries": ["IN"], "aliases": ["groww"]},
            {"name": "Alpaca", "countries": ["US"], "aliases": ["alpaca"]},
            {"name": "Interactive Brokers", "countries": [], "aliases": ["ibkr", "interactive brokers"]},
        ],
    },
    {
        "id": "video", "label": "making video",
        "needs": "a video model, which is paid for by the second",
        "strong": [r"\b(text|image)[- ]to[- ]video\b", r"\bai video\b", r"\bvideo generat"],
        "pairs": [({"make", "makes", "making", "create", "generate", "produce", "animate", "render"},
                   {"video", "videos", "reel", "reels", "clip", "clips", "animation", "trailer", "film"})],
        "native": "video",
        "without": "write the script and the shot list, or show it as a Stage film",
        "others": [],
    },
    {
        "id": "image", "label": "making images",
        "needs": "an image model",
        "strong": [r"\btext[- ]to[- ]image\b", r"\bai (image|art|photo)s?\b"],
        "pairs": [({"make", "create", "generate", "draw", "design", "render"},
                   {"image", "images", "picture", "pictures", "illustration", "illustrations", "logo",
                    "poster", "thumbnail", "artwork", "portrait"})],
        "native": "image",
        "without": "describe it, or draw it as a Stage scene",
        "others": [],
    },
    {
        "id": "design", "label": "design work",
        "needs": "an account with a design tool",
        "strong": [r"\bbrand (kit|template)s?\b", r"\bdesign file\b"],
        "pairs": [({"design", "designs", "lay", "layout", "mock", "mockup"},
                   {"flyer", "brochure", "banner", "invitation", "card", "deck", "wireframe", "mockup",
                    "prototype", "infographic"})],
        "without": "draft the words and the layout as a page",
        "others": [],
    },
    {
        "id": "marketing", "label": "ad and social numbers",
        "needs": "access to the ad and social accounts",
        "strong": [r"\bad (spend|performance|account)s?\b", r"\bcampaign (report|performance|numbers)\b",
                   r"\b(instagram|facebook|linkedin|tiktok|youtube) (insights|analytics|numbers)\b",
                   r"\broas\b", r"\bgoogle ads\b", r"\bmeta ads\b"],
        "pairs": [],
        "without": "work from numbers you paste or a file you share",
        "others": [],
    },
]
_BY_ID = {k["id"]: k for k in KINDS}

#: Which kinds a catalogue server does, where it works (empty: anywhere), the names people
#: say for it, and one plain note. A catalogue entry not listed here belongs to no kind.
CATALOG_KINDS: dict[str, dict] = {
    "zerodha-kite": {"kinds": ["trading"], "countries": ["IN"], "aliases": ["kite", "zerodha"],
                     "note": "reads your account and prices; its hosted connector can't place orders"},
    "indmoney": {"kinds": ["trading"], "countries": ["IN"], "aliases": ["indmoney", "ind money"],
                 "note": "reads your whole portfolio and market data; it can't place orders"},
    "upstox": {"kinds": ["trading"], "countries": ["IN"], "aliases": ["upstox"],
               "note": "asks you to sign in again about once a day"},
    "higgsfield": {"kinds": ["video", "image"], "countries": [], "aliases": ["higgsfield"],
                   "note": "video, images and audio, with characters you keep"},
    "runway": {"kinds": ["video", "image"], "countries": [], "aliases": ["runway", "runwayml"],
               "note": "video and images from text, a picture or a character reference"},
    "replicate": {"kinds": ["video", "image"], "countries": [], "aliases": ["replicate"],
                  "note": "many open models, paid per run"},
    "fal": {"kinds": ["video", "image"], "countries": [], "aliases": ["fal", "fal.ai"],
            "note": "fast hosted models, paid per run"},
    "canva": {"kinds": ["design", "image"], "countries": [], "aliases": ["canva"],
              "note": "designs from your templates and brand kit"},
    "figma": {"kinds": ["design"], "countries": [], "aliases": ["figma"],
              "note": "reads your design files"},
    "supermetrics": {"kinds": ["marketing"], "countries": [], "aliases": ["supermetrics"],
                     "note": "numbers from your ad and social accounts"},
}

#: Tools the line names, pinned so a narrowed tool list still offers them.
OFFER = frozenset({"find_services", "find_tools", "install_mcp_server", "add_mcp_server",
                   "discover_mcp_servers", "remember_way"})

MAX_NAMED = 6


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z][a-z0-9&.]*", (text or "").lower()))


def kind_of(text: str) -> dict | None:
    """The kind of work these words name, or None. Whole words and written-out patterns only:
    a kind is a claim about what the person wants, so a loose match is worse than none."""
    low = " ".join((text or "").lower().split())
    if not low:
        return None
    ws = _words(low)
    for k in KINDS:
        if any(re.search(p, low) for p in k.get("strong") or []):
            return k
        if any(ws & a and ws & b for a, b in k.get("pairs") or []):
            return k
    return None


def _alias_hit(low: str, aliases: list[str]) -> bool:
    return any(re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", low) for a in aliases)


def services(kind_id: str, country: str = "") -> list[dict]:
    """Every service for a kind, the person's country first. Each: name, key (a catalogue
    entry) or '', registry_name, aliases, note, local (it is for their country)."""
    from . import mcp_catalog
    k = _BY_ID.get(kind_id)
    if not k:
        return []
    cc = (country or "").upper()
    out = []
    for key, row in CATALOG_KINDS.items():
        if kind_id not in row["kinds"]:
            continue
        if row["countries"] and cc and cc not in row["countries"]:
            continue                       # a broker for another country is not offered here
        ent = mcp_catalog.get(key)
        if not ent:
            continue
        out.append({"name": ent["title"], "key": key, "registry_name": ent["registry_name"],
                    "aliases": list(row["aliases"]), "note": row.get("note") or "",
                    "local": bool(row["countries"] and cc in row["countries"]),
                    "anywhere": not row["countries"], "regional": bool(row["countries"])})
    for o in k.get("others") or []:
        if o["countries"] and cc and cc not in o["countries"]:
            continue
        out.append({"name": o["name"], "key": "", "registry_name": "", "aliases": list(o["aliases"]),
                    "note": o.get("note") or "", "local": bool(o["countries"] and cc in o["countries"]),
                    "anywhere": not o["countries"], "regional": bool(o["countries"])})
    # theirs first, then the ones Bento can connect in one step, then the ones it must look for
    out.sort(key=lambda s: (not s["local"], not s["key"]))
    return out


def _state(cfg: dict, key: str, live: dict | None) -> str:
    """connected / waiting (set up, wants a sign-in or is off) / setup (set up, and nobody
    here can say whether it is connected: a terminal has no running servers) / '' (not here)."""
    servers = (cfg or {}).get("mcp_servers") or {}
    conf = servers.get(key)
    if conf is None:
        low = {str(n).lower(): v for n, v in servers.items()}
        conf = low.get(key.lower())
    if not conf:
        return ""
    if conf.get("enabled") is False:
        return "waiting"
    if live is None:
        return "setup"
    st = str(live.get(key) or "")
    return "connected" if st in ("connected", "connecting") else "waiting"


def _native(cfg: dict, what: str) -> dict | None:
    """Bento's own tool for this kind, and whether it can run now."""
    if what == "video":
        try:
            from . import videogen
            ok, why = videogen.ready(cfg)
        except Exception:                                            # noqa: BLE001
            ok, why = False, ""
        return {"tool": "generate_video", "ready": bool(ok), "why": why}
    if what == "image":
        return {"tool": "generate_image", "ready": True, "why": ""}
    return None


def where(cfg: dict) -> dict:
    """The person's country, and how the machine knows it."""
    try:
        from . import localeinfo
        lo = localeinfo.effective(cfg or {})
        saved = (cfg or {}).get("locale") if isinstance((cfg or {}).get("locale"), dict) else {}
        own = bool(str((saved or {}).get("country") or "").strip())
        return {"country": str(lo.get("country") or "").upper(), "name": lo.get("country_name") or "",
                "how": "their region setting" if own else "this machine's time zone"}
    except Exception:                                                # noqa: BLE001
        return {"country": "", "name": "", "how": ""}


#: What a search found, per (account, chat), for a few minutes: the chat's buttons and the
#: reading of the person's answer both come from it. Memory only; a restart forgets it and
#: the reply's own `needs` (in the message) still carries the options.
_FOUND: dict = {}
FOUND_TTL = 900.0
FOUND_MAX = 200


def remember_found(uid: str, conversation_id: str, res: dict, now: float | None = None) -> None:
    import time
    if not conversation_id:
        return
    from . import servicefind
    now = now if now is not None else time.time()
    if len(_FOUND) >= FOUND_MAX:
        for k in sorted(_FOUND, key=lambda k: _FOUND[k]["at"])[:FOUND_MAX // 4]:
            _FOUND.pop(k, None)
    _FOUND[(uid or "", conversation_id)] = {"at": now, "kind": res.get("kind") or "", "label": res.get("label") or "",
                                            "country": (res.get("where") or {}).get("name") or "",
                                            "options": servicefind.options(res)}


def found(uid: str, conversation_id: str, since: float = 0.0, now: float | None = None) -> dict | None:
    import time
    now = now if now is not None else time.time()
    rec = _FOUND.get((uid or "", conversation_id or ""))
    if not rec or now - rec["at"] > FOUND_TTL or rec["at"] < since:
        return None
    return rec


def was_asked(store, conversation_id: str) -> dict:
    """What this chat's last reply asked about ({} when it asked nothing): the reply that
    named the services carries `needs` in its meta (the server writes it), with each option
    and how it is connected."""
    if store is None or not conversation_id:
        return {}
    try:
        row = store.db.execute("SELECT meta FROM messages WHERE conversation_id=? AND role='assistant' "
                               "ORDER BY created_at DESC LIMIT 1", (conversation_id,)).fetchone()
        import json as _json
        meta = _json.loads((row["meta"] if row else "") or "{}")
        got = meta.get("needs")
        return got if isinstance(got, dict) and got.get("options") else {}
    except Exception:                                                # noqa: BLE001
        return {}


def _answer(low: str, asked: dict, cfg: dict, live: dict | None) -> dict | None:
    """The option the person's words name, as a service: from the search that was shown."""
    for o in asked.get("options") or []:
        name = str(o.get("name") or "")
        al = [name.lower()] + [w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) >= 4]
        row = next((r for r in CATALOG_KINDS.values() if name.lower() in [a.lower() for a in r["aliases"]]), None)
        if row:
            al += row["aliases"]
        if not _alias_hit(low, al):
            continue
        how, kind = str(o.get("how") or ""), str(o.get("kind") or "none")
        key = how.split("/")[-1] if kind in ("checked", "connected", "setup", "waiting") else ""
        return {"name": name, "key": key, "registry_name": how, "found": kind, "aliases": al,
                "note": str(o.get("note") or ""), "local": False,
                "state": _state(cfg, key, live) if key else ""}
    return None


def decide(cfg: dict, store, text: str, space_id: str = "", live: dict | None = None,
           conversation_id: str = "", searching: bool = False) -> dict | None:
    """What this request needs, or None when it names no kind of work this file knows.

    `live` is {server name: status} from the MCP manager when the caller has one. A service's
    name on its own ("I have INDmoney, connect it") is read as the answer only in the chat
    whose last reply asked the question: "kite", "runway" and "replicate" are ordinary words
    everywhere else. `searching` is the agent looking for a service on purpose (find_tools)."""
    if not isinstance(text, str) or not text.strip():
        return None
    low = " ".join(text.lower().split())
    at = where(cfg)
    k = kind_of(low)
    if k is not None and k["id"] == "video" and not searching:
        from . import making
        if making.thing(text) == "reel":
            return None                     # Bento makes reels itself, on the Stage; a service named for its music is stage_file's
    named = None
    if k is None:
        asked = was_asked(store, conversation_id)
        named = _answer(low, asked, cfg, live) if asked else None
        if named is None:
            return None
        k = _BY_ID.get(str(asked.get("kind") or "")) or {"id": "", "label": str(asked.get("label") or "this work"),
                                                          "needs": "an account with a service"}
    svcs = services(k["id"], at["country"]) if k.get("id") else []
    for s in svcs:
        s["state"] = _state(cfg, s["key"], live) if s["key"] else ""
        if named is None and _alias_hit(low, s["aliases"]):
            named = {**s, "found": "checked" if s["key"] else ""}
    try:
        from . import ways
        if store is not None and ways.match(store, text, space_id or ""):
            return None                     # they already said how: ways.line speaks
    except Exception:                                                # noqa: BLE001
        pass
    native = _native(cfg, k.get("native") or "")
    have = [s for s in svcs if s.get("state") in ("connected", "setup")]
    ask = not have and named is None and not (native and native["ready"])
    return {"kind": k["id"], "label": k["label"], "needs": k["needs"], "caution": k.get("caution") or "",
            "without": k.get("without") or "", "where": at, "services": svcs[:MAX_NAMED + 2],
            "connected": [s["name"] for s in have], "named": named, "native": native, "ask": ask}


def live_of(toolbox) -> dict:
    """{server: status} from a toolbox's MCP manager, {} when it has none."""
    try:
        return {x["name"]: x.get("status") or "" for x in (toolbox.mcp.status() if toolbox.mcp else [])}
    except Exception:                                                # noqa: BLE001
        return {}


def offer(d: dict | None) -> frozenset:
    return OFFER if d else frozenset()


def _listed(names: list[str]) -> str:
    names = [n for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " or " + names[-1]


def _connect(s: dict, prefix: str) -> str:
    """How the service the person named is connected, from what the search found for it."""
    f = s.get("found") or ("checked" if s.get("key") else "")
    if s.get("state") == "waiting" or f == "waiting":
        return (f"{s['name']} is set up here and waiting for the person (a sign-in or a switch): tell them "
                f"to finish it on its card in the Store, under Connectors")
    rn = s.get("registry_name") or ""
    if f == "github" and rn:
        return (f"What was found for it is a GitHub repository ({rn}): read its README with {prefix}fetch_url, "
                f"tell the person what it runs and what it needs, then {prefix}add_mcp_server on their yes")
    if rn and f in ("checked", "vendor", "registry", "npm"):
        whose = {"checked": "Bento checked this one", "vendor": "it is published under the service's own name",
                 "registry": "somebody else wrote this one: say so", "npm": "somebody else wrote this one and it "
                 "runs on this machine: say so"}[f]
        return (f"{prefix}install_mcp_server with registry_name \"{rn}\" ({whose}); they confirm on a card")
    return (f"No connector is known for it yet: look with {prefix}find_services (services=\"{s['name']}\"), "
            f"say what you found and what it needs, and connect it only on their yes")


def line(d: dict | None, prefix: str = "") -> str:
    """What the lead reads first about this request. '' when there is nothing to say."""
    if not d:
        return ""
    at, svcs = d["where"], d["services"]
    caution = (" " + d["caution"]) if d["caution"] else ""
    if d["named"] is not None:
        s = d["named"]
        if s.get("state") in ("connected", "setup") or s.get("found") == "connected":
            return (f"\n\nTHIS KIND OF WORK. The person named {s['name']} for {d['label']}, and it is "
                    f"set up here: use its tools (mcp_{s['key']}_*)." + caution)
        return (f"\n\nTHIS KIND OF WORK. The person named {s['name']} for {d['label']}. Connect it now, "
                f"before anything else. {_connect(s, prefix)}. Then carry on with what they asked, and "
                f"record it with {prefix}remember_way so nobody asks again." + caution)
    if d["connected"]:
        s = next(x for x in svcs if x["name"] == d["connected"][0])
        more = (f" {_listed(d['connected'][1:])} too." if len(d["connected"]) > 1 else "")
        return (f"\n\nTHIS KIND OF WORK. This is {d['label']}, and {s['name']} is connected here: use "
                f"its tools (mcp_{s['key']}_*).{more} Don't ask which service to use." + caution)
    checked = [s["name"] for s in svcs if s["key"]][:MAX_NAMED]
    known = [s["name"] for s in svcs if not s["key"] and s["local"]][:MAX_NAMED]
    place = (f"people in {at['name']} (where they are, by {at['how']})" if at["name"]
             else "people where they live (this machine doesn't know their country: ask that too)")
    head = ""
    if checked:
        head = f" Bento has a checked connector for {_listed(checked).replace(' or ', ' and ')}; include them"
        if known:
            head += f", and {_listed(known).replace(' or ', ' and ')}, which {place.split(' (')[0]} also use"
        head += ", and add the others you know."
    native = d["native"]
    if native and native["ready"]:
        # Bento can do it itself: start, and say the services exist (ways.ask_note's rule)
        names = _listed(checked)
        if not names:
            return ""
        return (f"\n\nTHIS KIND OF WORK. This is {d['label']}. You can do it here with "
                f"{prefix}{native['tool']}: start it here. Services also do it for people who have an account "
                f"({names} have a checked connector; {prefix}find_services looks for others). Say in one "
                f"line that they exist and ask which they want for this kind of work from now on.")
    own = ""
    if native and not native["ready"]:
        own = f" Bento's own {native['tool']} isn't set up ({native['why']}); say that is a way too."
    return (f"\n\nTHIS KIND OF WORK NEEDS AN ACCOUNT. This is {d['label']}, which needs {d['needs']}, and "
            f"nothing connected here does it. Don't start the work and don't answer from memory. First call "
            f"{prefix}find_services with work=\"{d['label']}\" and services= the names of the services "
            f"{place} use for it, up to ten.{head} It searches Bento's checked list, the public MCP "
            f"registry, npm and GitHub and says what exists for each name. Then, in this reply, ask the person "
            f"which of them they have an account with: name each one with what was found for it, the ready "
            f"ones first, and say when a connector was written by somebody else or when nothing was found."
            f"{own} Don't pick for them and don't build a replacement. When they name one, connect it the way "
            f"the search said; they confirm it on a card. If they have none of them, say what you can still do "
            f"without an account ({d['without']}) and offer that. Once one works, record it with "
            f"{prefix}remember_way so nobody asks again. A general question about the subject that needs no "
            f"account is just answered." + caution)


def general_note(prefix: str = "") -> str:
    """The standing rule, for every kind of work this file has no row for."""
    return (f"\n\nA SERVICE THE PERSON HAS AN ACCOUNT WITH. When a job needs one (a bank, a broker, a "
            f"shop, an accounting or booking tool, an ad or social account, a media model) and nothing "
            f"connected here does it, don't guess and don't build a replacement: call {prefix}find_services "
            f"with the kind of work and the names of the services people in their country use for it. It "
            f"searches Bento's checked list, the public MCP registry, npm and GitHub. Then ask which of them "
            f"they have an account with, saying what was found for each, and connect only the one they name.")


def tool_text(d: dict | None) -> str:
    """The same reading for find_tools' answer: what the services are and what each needs."""
    if not d:
        return ""
    at = d["where"]
    out = [f"\nThis is {d['label']}, which needs {d['needs']}."
           + (f" The person is in {at['name']} (by {at['how']})." if at["name"] else "")]
    for s in d["services"]:
        st = s.get("state") or ""
        how = ("connected here" if st == "connected" else "set up here" if st == "setup" else
               "set up here, waiting for a sign-in or a switch" if st == "waiting" else
               f"one step to connect: install_mcp_server \"{s['registry_name']}\", then they sign in" if s["key"]
               else "no checked connector: look with discover_mcp_servers")
        out.append(f"- {s['name']}" + (" (for their country)" if s["local"] else "")
                   + f": {how}" + (f". {s['note']}" if s["note"] else ""))
    nat = d["native"]
    if nat:
        out.append(f"- Bento's own {nat['tool']}: " + ("ready" if nat["ready"] else f"not set up. {nat['why']}"))
    if d["ask"]:
        out.append("Ask the person which of these they have an account with before you connect "
                   "or build anything.")
    if d["caution"]:
        out.append(d["caution"])
    return "\n".join(out)


def asked_in(reply: str, d: dict | None, searched: dict | None = None) -> list[dict]:
    """The services a reply actually named, for the chat's buttons: buttons are drawn only
    for a question that was asked, never because a request matched a word. `searched` is what
    find_services found in this turn (`found`): its services come first, since they are the
    ones the agent was shown; without a search, the head start's names are read."""
    if not reply:
        return []
    low = " ".join(reply.lower().split())
    out = []
    if searched:
        for o in searched.get("options") or []:
            words = [w for w in re.findall(r"[a-z0-9]+", o["name"].lower()) if len(w) >= 4]
            if o.get("kind") not in ("connected", "setup") and _alias_hit(low, [o["name"].lower()] + words):
                out.append(o)
    elif d and d.get("ask"):
        for s in d["services"]:
            if _alias_hit(low, [s["name"].lower()] + s["aliases"]):
                out.append({"name": s["name"], "catalog": bool(s["key"]), "kind": "checked" if s["key"] else "none",
                            "how": s.get("registry_name") or "", "note": s["note"][:120]})
    return out if len(out) >= 2 else []


def public(kind: str, label: str, country: str, options: list[dict]) -> dict:
    """What the reply's message and the page get: each service by name, whether it is one
    step to connect, and the registry name it was found under. Never an address."""
    return {"kind": kind or "", "label": label or "", "country": country or "",
            "options": [{"name": str(o["name"])[:40], "catalog": bool(o.get("catalog")),
                         "kind": str(o.get("kind") or "none"), "how": str(o.get("how") or "")[:120],
                         "note": str(o.get("note") or "")[:120]} for o in options[:MAX_NAMED + 2]]}


def text(cfg: dict, kind_id: str = "") -> str:
    """The table in words, for `bento services`."""
    at = where(cfg)
    out = []
    for k in KINDS:
        if kind_id and k["id"] != kind_id:
            continue
        out.append(f"{k['label']} (needs {k['needs']})")
        svcs = services(k["id"], at["country"])
        for s in svcs:
            st = _state(cfg, s["key"], None) if s["key"] else ""
            out.append(f"  {s['name']:<22}"
                       + ("connected" if st == "connected" else "set up here" if st == "setup"
                          else "set up, switched off" if st == "waiting"
                          else "one step to connect" if s["key"] else "looked for when you ask")
                       + (f"  · {s['note']}" if s["note"] else ""))
        nat = _native(cfg, k.get("native") or "")
        if nat:
            out.append(f"  {'Bento itself':<22}" + ("ready" if nat["ready"] else "not set up"))
        out.append("")
    how = {"their region setting": "your region setting"}.get(at["how"], at["how"])
    head = (f"Services by kind of work, for {at['name']} (from {how}).\n" if at["name"]
            else "Services by kind of work.\n")
    return head + "\n".join(out).rstrip()
