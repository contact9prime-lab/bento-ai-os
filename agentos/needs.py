"""Kinds of work that need an account somewhere, and the services people use for each.

Asked for as "if I say I would like to trade in the stock with AI, the AI needs the tool to
trade, the tool may not be there, hence it may need MCP, so find the list of MCP and ask: do
you have these accounts, Kite, INDmoney or Dhan, because you are in India. That
intuitiveness should be there. Similarly make a video using a character, so it gives the
option of Runway, Higgsfield".

`find_tools` already found servers by a word match, and the lead was told to offer both ways.
What was missing is the step a person would take: knowing that this KIND of work needs an
account with a service, which services people in this country use, and asking which one the
person has before doing anything. So that is worked out in plain code and said first, the way
who-does-the-work is (dispatch.py):

- **A kind is a row** (`KINDS`): the words that name it, what it needs, the services, and the
  tool Bento has of its own when it has one. Add a kind by adding a row, never a special case.
- **A service names a catalogue entry or says it has none.** `key` is a server in
  mcp_catalog.py, which was probed before it went in. A service with no `key` is named and
  then LOOKED for (`discover_mcp_servers`), and the line says so: Bento never invents an
  address for one.
- **Where the person is comes from the machine** (`localeinfo.effective`), and the line says
  which it was: their own region setting, or the clock's time zone.
- **It only reads.** `decide` connects nothing. Connecting is `install_mcp_server`, which a
  person confirms on a card every time, and every step after it passes the gate as before.
- **Nothing is asked twice**: a way recorded for the request (ways.py) speaks first, and a
  service of the kind that is already set up is simply used.

Kept free of HTTP and asyncio: `bento services` reads the same table with the server down.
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
OFFER = frozenset({"find_tools", "install_mcp_server", "discover_mcp_servers", "remember_way"})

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


def was_asked(store, conversation_id: str) -> str:
    """The kind this chat's last reply asked about ('' when it asked nothing): the reply that
    named the services carries `needs` in its meta (the server writes it)."""
    if store is None or not conversation_id:
        return ""
    try:
        row = store.db.execute("SELECT meta FROM messages WHERE conversation_id=? AND role='assistant' "
                               "ORDER BY created_at DESC LIMIT 1", (conversation_id,)).fetchone()
        import json as _json
        meta = _json.loads((row["meta"] if row else "") or "{}")
        return str((meta.get("needs") or {}).get("kind") or "")
    except Exception:                                                # noqa: BLE001
        return ""


def decide(cfg: dict, store, text: str, space_id: str = "", live: dict | None = None,
           conversation_id: str = "") -> dict | None:
    """What this request needs, or None when it names no kind of work this file knows.

    `live` is {server name: status} from the MCP manager when the caller has one. A service's
    name on its own ("I have INDmoney, connect it") is read as the answer only in the chat
    whose last reply asked the question: "kite", "runway" and "replicate" are ordinary words
    everywhere else."""
    if not isinstance(text, str) or not text.strip():
        return None
    low = " ".join(text.lower().split())
    at = where(cfg)
    k = kind_of(low)
    named = None
    if k is None:
        asked = _BY_ID.get(was_asked(store, conversation_id))
        if not asked:
            return None
        named = next((s for s in services(asked["id"], at["country"]) if _alias_hit(low, s["aliases"])), None)
        if named is None:
            return None
        k = asked
    svcs = services(k["id"], at["country"])
    for s in svcs:
        s["state"] = _state(cfg, s["key"], live) if s["key"] else ""
        if named is None and _alias_hit(low, s["aliases"]):
            named = s
    if named is not None:
        named = next((s for s in svcs if s["name"] == named["name"]), named)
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


def _how(s: dict, prefix: str) -> str:
    return _steps([s], prefix)


def _steps(svcs: list[dict], prefix: str) -> str:
    """How each named service is connected, grouped so the line stays short."""
    waiting = [s["name"] for s in svcs if s.get("state") == "waiting"]
    cat = [s for s in svcs if s["key"] and s.get("state") != "waiting"]
    look = [s["name"] for s in svcs if not s["key"]]
    out = []
    if waiting:
        out.append(f"{_listed(waiting)} is set up here and waiting for the person (a sign-in or a "
                   f"switch): tell them to finish it on its card in MCP Servers")
    if cat:
        names = ", ".join(f"{s['name']} \"{s['registry_name']}\"" for s in cat)
        out.append(f"Connect with {prefix}install_mcp_server and the registry_name ({names}); they "
                   f"confirm on a card and sign in to it in their browser")
    if look:
        out.append(f"For {_listed(look)} Bento has no checked connector: look with "
                   f"{prefix}discover_mcp_servers, say what you found and what it needs, and connect "
                   f"it only on their yes")
    return ". ".join(out)


def line(d: dict | None, prefix: str = "") -> str:
    """What the lead reads first about this request. '' when there is nothing to say."""
    if not d:
        return ""
    at, svcs = d["where"], d["services"]
    caution = (" " + d["caution"]) if d["caution"] else ""
    if d["named"] is not None:
        s = d["named"]
        if s.get("state") == "connected":
            return (f"\n\nTHIS KIND OF WORK. The person named {s['name']} for {d['label']}, and it is "
                    f"connected here: use its tools (mcp_{s['key']}_*)." + caution)
        return (f"\n\nTHIS KIND OF WORK. The person named {s['name']} for {d['label']}. Connect it now, "
                f"before anything else. {_how(s, prefix)}. Then carry on with what they asked, and "
                f"record it with {prefix}remember_way so nobody asks again." + caution)
    if d["connected"]:
        s = next(x for x in svcs if x["name"] == d["connected"][0])
        more = (f" {_listed(d['connected'][1:])} too." if len(d["connected"]) > 1 else "")
        return (f"\n\nTHIS KIND OF WORK. This is {d['label']}, and {s['name']} is connected here: use "
                f"its tools (mcp_{s['key']}_*).{more} Don't ask which service to use." + caution)
    local = [s["name"] for s in svcs if s["local"]][:MAX_NAMED]
    rest = [s["name"] for s in svcs if not s["local"]][:max(0, MAX_NAMED - len(local))]
    notes = "; ".join(f"{s['name']}: {s['note']}" for s in svcs if s["note"]
                      and s["name"] in local + rest)
    steps = _steps([s for s in svcs if s["name"] in local + rest], prefix)
    native = d["native"]
    if native and native["ready"]:
        # Bento can do it itself: start, and say the services exist (ways.ask_note's rule)
        names = _listed(local + rest)
        if not names:
            return ""
        return (f"\n\nTHIS KIND OF WORK. This is {d['label']}. You can do it here with "
                f"{prefix}{native['tool']}; {names} also do it, for people who have an account with "
                f"one ({notes}). Start it here, and say in one line that those exist and ask which "
                f"they want for this kind of work from now on. To connect one they name: {steps}.")
    if not local and not rest:
        return (f"\n\nTHIS KIND OF WORK NEEDS AN ACCOUNT. This is {d['label']}, which needs {d['needs']}, "
                f"and nothing connected here does it. Ask the person which service they use for it, "
                f"then look for its connector with {prefix}discover_mcp_servers and connect it on "
                f"their yes ({prefix}install_mcp_server). Don't build a replacement." + caution)
    who = ""
    if local:
        who = (f"{_listed(local)}" + (f" (they are in {at['name']}, by {at['how']})" if at["name"] else ""))
        if rest:
            who += f", or {_listed(rest)}, which work{'s' if len(rest) == 1 else ''} anywhere"
    else:
        who = _listed(rest)
        if not at["country"] and any(x.get("regional") for x in svcs):
            who += (" (this machine doesn't know which country they are in: ask that too, since some "
                    "of these are for one country)")
    own = ""
    if native and not native["ready"]:
        own = (f" Bento's own {native['tool']} isn't set up ({native['why']}); say that is a way too." )
    return (f"\n\nTHIS KIND OF WORK NEEDS AN ACCOUNT. This is {d['label']}, which needs {d['needs']}, and "
            f"nothing connected here does it. Before anything else, ask the person in this reply which "
            f"of these they have an account with: {who}. Name them, in that order, with a few words on "
            f"what each can do ({notes}).{own} Don't pick for them, don't build a replacement, and don't "
            f"start the work until they answer. When they name one, connect it. {steps}. If they have "
            f"none of them, say what you can still do without an account ({d['without']}) and offer "
            f"that. Once one works, record it with {prefix}remember_way so nobody asks again. A general "
            f"question about the subject that needs no account is just answered." + caution)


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


def asked_in(reply: str, d: dict | None) -> list[dict]:
    """The services a reply actually named, for the chat's buttons: buttons are drawn only
    for a question that was asked, never because a request matched a word."""
    if not d or not d.get("ask") or not reply:
        return []
    low = " ".join(reply.lower().split())
    hit = [s for s in d["services"] if _alias_hit(low, [s["name"].lower()] + s["aliases"])]
    return hit if len(hit) >= 2 else []


def public(d: dict, options: list[dict]) -> dict:
    """What the page gets: names and whether each is one step to connect. No addresses."""
    return {"kind": d["kind"], "label": d["label"], "country": d["where"].get("name") or "",
            "options": [{"name": s["name"], "catalog": bool(s["key"]), "note": s["note"][:120]}
                        for s in options[:MAX_NAMED]]}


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
