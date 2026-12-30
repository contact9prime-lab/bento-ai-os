"""Clear before it starts: a blanket goal ("turn this 200 into 1,000") is narrowed down first, and only then does the
mission get its people, tools and permissions (pursuit.py holds the mission, pursuitrun.py asks).

Three things, in order, and none of them changes anything outside this computer:

1. **What's settled.** It looks first (pursuitstudy.py) and asks after: what the study found, what the company says, the goals kept, earlier missions, memory and the person's own words are
   read first. The thinking says which of the things that decide this goal are answered there, and asks only for the
   rest, with answers to tap. What a kind of goal must have settled is a table here (MUSTS), so an AI that forgets to ask how
   much may be lost doesn't start without knowing it. The mission waits: nobody works on a goal nobody understood.
2. **Ways, argued over.** After the study, a few of its own people each propose a way from what was found, then each says
   what is weakest in the others'. Words only: nobody has a tool in there.
3. **The brief.** One plan: the way, who works on it (new people too), what they may use, what it keeps and how, its
   working rules, when it stops. What it needs that it hasn't got is the person's yes, on one card. Until then none
   of it exists. `needs` and `apply` are one reading of the brief, so the card can't promise less than is made.
"""
from __future__ import annotations

import contextlib
import json
import re

from . import pursuit as pm
from .pursuit import para, plain

MAX_ASK, MAX_MORE, ROUNDS = 3, 2, 2
MAX_NEW, MAX_KEEPS, MAX_RULES, MAX_WAYS = 3, 4, 8, 5
MAX_VOICES = 3
#: While it waits for an answer it works on what is useful whatever the answer is: this many missions, once for each time it asks.
MEANWHILE = 2

#: What must be settled before a mission of this kind starts: (key, the question when nobody asked it better, answers to tap).
MUSTS = {
    "money": (("loss", "How much of the money may be lost before it stops?", ["Nothing: stop at a small loss", "Up to a tenth", "Up to a quarter", "All of it"]),
              ("time", "By when, or how long may it take?", ["Three months", "A year", "As long as it takes", "I just want to know if it can work"]),
              ("where", "Where is the money, and what may it be used for?", [])),
    "message": (("who", "Who may it write to?", ["Only people I name", "People we already know", "New people too"]),),
    "post": (("account", "Which account does it post from, and what must it never post?", []),),
    "device": (("which", "Which devices may it change, and when?", []),),
}
FROM = {"you": "you said", "company": "from the company", "goal": "from your goal", "memory": "from memory", "mission": "from an earlier mission", "service": "from a connected service"}


# ---- 1. what's settled, and what must be asked

def musts(p: dict) -> list[tuple]:
    out = [m for r in p["risks"] for m in MUSTS.get(r, ())]
    skip = set()
    if p["due"]:
        skip.add("time")
    if p["services"]:
        skip.add("where")
    return [m for m in out if m[0] not in skip]


def asked(store, pid: str) -> list[dict]:
    """The questions asked before it started, with their answers, oldest first."""
    pm.ensure(store)
    rows = store.db.execute("SELECT * FROM pursuit_asks WHERE pid=? AND kind='question' AND args LIKE '%\"clear\"%' ORDER BY at, rowid", (pid,)).fetchall()
    return [{**dict(r), "args": pm._j(r["args"], {})} for r in rows]


def rounds(store, pid: str) -> int:
    return max([int(a["args"].get("round") or 1) for a in asked(store, pid)] or [0])


def ask_prompt(store, p: dict, known: str, now: float) -> str:
    got = [a for a in asked(store, p["id"]) if a["state"] != "waiting"]
    need = "\n".join(f"- {k}: {q}" for k, q, _c in musts(p))
    n = MAX_MORE if got else MAX_ASK
    return (pm.state_text(store, p, now) + f"\n\nWHAT BENTO HAS ON THIS, AND WHAT IT JUST FOUND OUT:\n<known>\n{para(known, 20000) or 'Nothing.'}\n</known>\n"
            + (f"\nFOR A GOAL LIKE THIS THESE MUST BE SETTLED:\n{need}\n" if need else "") + f"""
IS THIS GOAL CLEAR ENOUGH TO START? A goal is clear when you know what counts, what it may cost, what is off limits, what is there to work with, and which of the very different
ways to reach it they want. A blanket goal (a big result with no word on how, how fast or at what cost) is not.
Answer with:
{{"learned": [{{"text": "one thing the study found that they'd be glad to know, in one plain sentence with its number", "from": "where it comes from, in a few words"}}],
 "blanket": true when two people hearing it would set off in different directions,
 "settled": [{{"about": "what (use the key above when it is one)", "is": "the answer in a few words", "from": "you", "company", "goal", "memory", "mission" or "service"}}],
 "ask": [{{"about": "what (the key above when it is one)", "q": "one plain question", "why": "what the answer changes", "choices": ["two to five short answers to tap, the one you'd advise first. Each is a whole answer, never 'I'll type it': leave them out when only their own words will do"]}}]}}
Two to four learned, the most useful to them first. At most {n} questions, the ones that change the most first, and never one that is answered above or that looking could answer. Where the study found something that bears on a question, say it in
"why" with its number, so they answer knowing what you know. Take what they said as said.
Never ask whether to start, and never ask about Bento itself, or for a site to be allowed on this computer's network: work with what can be reached. An empty "ask" means it can start.
THEY MAY NOT ANSWER FOR HOURS, and the work shouldn't stand still. "meanwhile": [{{"title": "a few words", "brief": "what to do and what to hand back, in full", "why": "why it helps whatever they answer"}}], up to """ + str(MEANWHILE) + """ pieces of real work to start
now that are useful WHATEVER they answer: a first draft of the thing itself with the open parts marked, the list, the comparison, the numbers, the working parts of a tool. Each ends with something they can open. Done with who and what is here; nothing sent, posted,
bought or signed up for. Leave it empty only when nothing at all can be done before an answer.""")


def _ahead(d: dict) -> list[dict]:
    """The work it would do while it waits, field by field."""
    return [{"title": plain(x.get("title"), 100), "brief": para(x.get("brief"), 2500), "why": plain(x.get("why"), 240)}
            for x in (d.get("meanwhile") if isinstance(d.get("meanwhile"), list) else []) if isinstance(x, dict) and plain(x.get("title"), 100) and para(x.get("brief"), 2500)][:MEANWHILE]


def read_ask(reply: str) -> dict | None:
    d = pm._object(reply)
    if not d:
        return None
    many = lambda v: v if isinstance(v, list) else []                                  # noqa: E731
    settled = [{"about": plain(x.get("about"), 40), "is": plain(x.get("is"), 200), "from": x.get("from") if x.get("from") in FROM else "you"}
               for x in many(d.get("settled")) if isinstance(x, dict) and plain(x.get("is"), 200)][:12]
    ask = [{"about": plain(x.get("about"), 40), "q": plain(x.get("q"), 240), "why": plain(x.get("why"), 200),
            "choices": list(dict.fromkeys(plain(c, 60) for c in many(x.get("choices")) if isinstance(c, (str, int, float)) and plain(c, 60)))[:5]}
           for x in many(d.get("ask")) if isinstance(x, dict) and plain(x.get("q"), 240)]
    from . import pursuitgrow
    return {"blanket": bool(d.get("blanket")), "settled": settled, "ask": ask, "meanwhile": _ahead(d), "learned": pursuitgrow.read_learned(d.get("learned"))}


def put(store, p: dict, got: dict, now: float) -> int:
    """Keep what is settled and ask the rest. Returns how many questions now wait."""
    before = asked(store, p["id"])
    n = rounds(store, p["id"])
    had = {str(a["args"].get("clear")) for a in before}
    ask = [x for x in got["ask"] if x["about"].lower() not in had or not x["about"]] if n < ROUNDS else []
    known = {x["about"].lower() for x in got["settled"]} | {x["about"].lower() for x in ask} | had
    if n < ROUNDS:                                                    # what must be settled is asked, whatever the AI forgot
        ask = [{"about": k, "q": q, "why": "", "choices": c} for k, q, c in musts(p) if k not in known] + ask
    ask = ask[:MAX_MORE if before else MAX_ASK + (sum(x["about"] in dict((m[0], 1) for m in musts(p)) for x in ask) >= MAX_ASK)]      # what must be settled never pushes its one own question out
    if got.get("learned"):
        pm._set(store, p["id"], learned=got["learned"])
    pm._set(store, p["id"], settled=got["settled"], blanket=int(got["blanket"] or bool(before) or bool(ask)))
    must, held = {m[0] for m in musts(p)}, 0
    for x in ask:
        key = x["about"].lower() or "more"
        # the second time it asks, only what must be settled holds it up: the rest is asked beside the work, which goes on with its own guess
        blocks = not before or key in must
        pm.add_ask(store, p["id"], "question", x["q"], x["why"], args=json.dumps({**({"clear": key, "round": n + 1} if blocks else {}), "choices": x["choices"]}), now=now)
        held += blocks
    return held


def answers(store, pid: str, said: dict, now: float) -> int:
    """The person's answers from the form, by question. An empty one is left to Bento."""
    n = 0
    for a in asked(store, pid):
        if a["state"] == "waiting" and a["id"] in said:
            t = plain(said[a["id"]], 400)
            pm.answer(store, a["id"], True if t else False, t, now)
            n += 1
    return n


def told(store, pid: str, text: str, now: float) -> bool:
    """They wrote instead of filling the form in: it answers all of it, and what is still open is asked once more.
    Written while the brief waits, it is about the brief: that one is thought through again."""
    for a in [a for a in pm.asks(store, pid) if a["kind"] == "brief"]:
        store.db.execute("UPDATE pursuit_asks SET state='dropped' WHERE id=?", (a["id"],))
        pm._unfile(store, a["id"])
        pm._set(store, pid, brief={})
    qs = [a for a in asked(store, pid) if a["state"] == "waiting"]
    for i, a in enumerate(qs):
        store.db.execute("UPDATE pursuit_asks SET state='answered', answer=?, answered_at=? WHERE id=? AND state='waiting'", (plain(text, 400) if not i else "See what they wrote.", now, a["id"]))
        store.db.commit()
        pm._unfile(store, a["id"])
    return bool(qs)


def meanwhile(store, p: dict, got: dict, now: float) -> list[dict]:
    """Its work while the questions, or the brief, wait: written down as the missions they are. Nothing in it can need the answers: each
    is told what is still open. The right to add people, use a service or run code still comes only with the yes to the brief."""
    left = [a["title"] for a in asked(store, p["id"]) if a["state"] == "waiting"]
    if not left and any(a["kind"] == "brief" for a in pm.asks(store, p["id"])):
        left = ["Whether it is done this way, with the new people, services and tools the brief asks for: use none of those yet"]
    had, out = {s["title"].lower() for s in pm.steps(store, p["id"], 20)}, []
    room = max(0, pm.OUT_AT_ONCE - len(pm.at_work(store, p["id"])))
    for x in [x for x in got.get("meanwhile") or [] if x["title"].lower() not in had][:room] if left else []:
        o = {"title": x["title"], "why": x["why"], "value": 3, "evidence": 3, "cost": 2, "risk": 1,
             "brief": x["brief"] + "\n\nThe person hasn't answered these yet, so don't guess the answers into the work. Mark the places they will change:\n" + "\n".join(f"- {q}" for q in left)}
        out.append(pm.start_step(store, p, {"pick": 0, "options": [o], "why": x["why"] or "It helps whatever you answer.", "expect": pm._expect(None), "going": ""}, now))
    return out


def waiting(store, pid: str) -> int:
    return sum(a["state"] == "waiting" for a in asked(store, pid))


def settled_text(store, p: dict) -> str:
    ls = [f"- {x['about']}: {x['is']} ({FROM[x['from']]})" for x in p["settled"]]
    ls += [f"- {a['title']} {('They said: ' + a['answer']) if a['answer'] else 'They left that to you: choose, and say what you chose.'}" for a in asked(store, p["id"]) if a["state"] != "waiting"]
    return "WHAT IS SETTLED:\n" + "\n".join(ls) if ls else ""


# ---- 2. ways, argued over by its own people

VOICE = ("You are in a short brainstorm with colleagues about how to reach a goal. You answer in words only, in your own field, from the facts given. "
         "No greeting, no headings, at most 130 words. Never invent a number: say where each one comes from, or that nobody knows.")


def voices(store, p: dict) -> list[str]:
    f = store.get_flow(p["flow"]) or {}
    return [r["subagent"] for r in f.get("roster") or [] if "@" not in r["subagent"] and store.get_subagent(r["subagent"])][:MAX_VOICES]


def way_prompt(p: dict, facts: str) -> str:
    return (f"{VOICE}\n\nThe goal: {p['title']}. Reached when: {p['target'] or p['title']}.{pm.wanted_words(p)}\n\n<facts>\n{para(facts, 9000)}\n</facts>\n\n"
            "Propose ONE way to reach it that you would stand behind. Say what would be done first, what the facts say about it, what it needs (people, tools, money), "
            "and what would show within a week or two that it isn't working. If you think it can't be reached, say that and what could be.")


def doubt_prompt(p: dict, facts: str, mine: str, others: list[tuple[str, str]]) -> str:
    said = "\n\n".join(f"{n} proposed:\n{para(t, 1200)}" for n, t in others)
    return (f"{VOICE}\n\nThe goal: {p['title']}.\n\n<facts>\n{para(facts, 5000)}\n</facts>\n\nYou proposed:\n{para(mine, 1200)}\n\n{said}\n\n"
            "Name the biggest hole in each of the others' ways, then say which way you would back now, your own or another, and what you would change in it.")


# ---- 3. the brief

def _tools_here() -> list[str]:
    from . import company
    return [t for t in company.HIRE_TOOLS]


def brief_prompt(store, p: dict, found: str, talk: str, cfg: dict, now: float) -> str:
    people = []
    for n in [r["subagent"] for r in (store.get_flow(p["flow"]) or {}).get("roster") or []]:
        s = store.get_subagent(n) or {}
        people.append(f"- {n}: {plain(s.get('soul') or '', 140)} (has: {', '.join((s.get('tools') or [])[:14]) or 'nothing'})")
    con = pm.services(cfg)
    return (pm.state_text(store, p, now) + f"\n\nWHAT IT FOUND OUT:\n<found>\n{para(found, 12000)}\n</found>\n"
            + (f"\nWHAT ITS PEOPLE SAID, each on their own way and then on the others':\n<talk>\n{para(talk, 7000)}\n</talk>\n" if talk else "")
            + "\nWHO WORKS ON IT NOW:\n" + ("\n".join(people) or "nobody") + f"\n\nTools a new person can have: {', '.join(_tools_here())}."
            + f"\nServices connected here: {', '.join(con) or 'none'}." + (f" It may use: {', '.join(p['services'])}." if p["services"] else "") + """

HOW WILL THIS BE DONE? Write the brief they will read before saying yes:
{"way": "how it will go about it, in one or two plain sentences",
 "ways": [{"title": "each way that was considered, in a few words", "for": "the best reason", "against": "what is wrong with it", "chosen": true for the one or ones used}],
 "people": [{"name": "somebody who works on it now, or a new short name", "new": false or true, "job": "what they do here, in one or two sentences", "tools": [only for a new person, from the list]}],
 "code": true only when somebody must run calculations or tests on data (it runs sealed, with no network),
 "services": [{"name": "a service", "for": "what for"}] it can't do without,
 "keeps": [{"table": "short_name", "what": "what is written there", "columns": {"day": "date", "note": "text"}, "when": "when a row is added or changed", "who": "who does it"}],
 "rules": ["three to six short working rules it will hold itself to, with the numbers from what is settled"],
 "stops": "what makes it stop or ask, in one sentence",
 "odds": "how likely this is to reach the goal, honestly, with the reason",
 "meanwhile": [{"title": "a few words", "brief": "what to do and what to hand back, in full", "why": "why it helps"}] one or two pieces of the way that the people who are here now can do at once with what they have, while the brief waits for a yes}
Add a new person only when nobody there can do a job the way needs. Keep only what the next decision will need to read: one to three tables, with a date or a time in each. Column types: text, integer,
number, date, bool. Nothing here may spend, post or send by itself: those ask as always.""")


def read_brief(reply: str) -> dict | None:
    from . import appdb, company
    d = pm._object(reply)
    if not d or not plain(d.get("way"), 500):
        return None
    many = lambda v: v if isinstance(v, list) else []                                  # noqa: E731
    rows = lambda k: [x for x in many(d.get(k)) if isinstance(x, dict)]                # noqa: E731
    kind = {"number": "real", "float": "real", "int": "integer", "bool": "boolean"}
    people = []
    for x in rows("people")[:10]:
        n = re.sub(r"[^a-z0-9-]+", "-", str(x.get("name") or "").lower()).strip("-")[:32]
        if n and n != company.AUDITOR:
            people.append({"name": n, "new": bool(x.get("new")), "job": plain(x.get("job"), 300),
                           "tools": [t for t in dict.fromkeys(str(t) for t in many(x.get("tools"))) if t in company.HIRE_TOOLS][:16]})
    keeps = []
    for x in rows("keeps"):
        t = re.sub(r"[^a-z0-9_]+", "_", str(x.get("table") or "").lower()).strip("_")[:32]
        cols = {re.sub(r"[^a-z0-9_]+", "_", str(c).lower()).strip("_")[:32]: str(ty or "text").lower() for c, ty in (x.get("columns") or {}).items()} if isinstance(x.get("columns"), dict) else {}
        cols = {c: kind.get(ty, ty) if kind.get(ty, ty) in appdb.TYPES else "text" for c, ty in cols.items() if c and c != "id" and not c[0].isdigit()}
        if t and not t[0].isdigit() and cols and t not in [k["table"] for k in keeps]:
            keeps.append({"table": t, "what": plain(x.get("what"), 160), "columns": dict(list(cols.items())[:12]), "when": plain(x.get("when"), 120), "who": plain(x.get("who"), 40)})
    return {"meanwhile": _ahead(d), "way": plain(d["way"], 500), "ways": [{"title": plain(x.get("title"), 90), "for": plain(x.get("for"), 200), "against": plain(x.get("against"), 200), "chosen": bool(x.get("chosen"))}
                                                  for x in rows("ways")[:MAX_WAYS] if plain(x.get("title"), 90)],
            "people": people, "code": d.get("code") is True, "services": [{"name": plain(x.get("name"), 40), "for": plain(x.get("for"), 120)} for x in rows("services")[:5] if plain(x.get("name"), 40)],
            "keeps": keeps[:MAX_KEEPS], "rules": [plain(r, 180) for r in many(d.get("rules")) if isinstance(r, str) and plain(r, 180)][:MAX_RULES],
            "stops": plain(d.get("stops"), 240), "odds": plain(d.get("odds"), 600)}


def needs(cfg: dict, store, p: dict, b: dict) -> dict:
    """What the brief takes that the mission hasn't got, checked against what is here now. The card shows this, and
    `apply` makes exactly this."""
    from . import flows
    roster = [r["subagent"] for r in (store.get_flow(p["flow"]) or {}).get("roster") or []]
    new, join = [], []
    for x in b["people"]:
        if x["name"] in roster:
            continue
        there = store.get_subagent(x["name"])
        if there and not x["new"]:
            join.append(x["name"])
        elif len(new) < MAX_NEW and x["job"]:
            n, i = x["name"], 2
            while store.get_subagent(n) or n in [y["name"] for y in new]:
                n, i = f"{x['name'][:28]}-{i}", i + 1
            new.append({**x, "name": n, "tools": x["tools"] or ["recall", "save_report"]})
    con = {n.lower(): n for n in pm.services(cfg)}
    use = [con[s["name"].lower()] for s in b["services"] if s["name"].lower() in con and con[s["name"].lower()] not in p["services"]]
    missing = [s for s in b["services"] if s["name"].lower() not in con]
    code = ""
    if b["code"]:
        with contextlib.suppress(Exception):
            from .tools import sealed_gap
            code = "ask" if sealed_gap(cfg) else "sealed"
    db = {}
    with contextlib.suppress(ValueError):
        db = flows.clean_db({"tables": {k["table"]: k["columns"] for k in b["keeps"]}}) if b["keeps"] else {}
    return {"new": new, "join": join, "use": use, "missing": missing, "code": code, "db": db}


def asks_for(n: dict) -> bool:
    """Whether the person must say yes: somebody new, a service, or code."""
    return bool(n["new"] or n["join"] or n["use"] or n["code"])


def need_words(n: dict) -> list[str]:
    out = []
    for x in n["new"]:
        tools = list(dict.fromkeys(pm.tool_words(t).lower() for t in x["tools"]))
        out.append(f"Add {x['name']}: {x['job']} It can use: {', '.join(tools[:8])}.")
    out += [f"Have {x} work on it too" for x in n["join"]]
    out += [f"Use {x}: it looks by itself, and changing something asks" for x in n["use"]]
    if n["code"]:
        out.append("Run calculations and tests in a sealed place with no network, without asking each time" if n["code"] == "sealed" else "Run calculations and tests, asking you each time")
    return out


def propose(cfg: dict, store, p: dict, b: dict, now: float) -> bool:
    """Keep the brief. Asks for a yes when it needs something new, else it is used at once. True when it waits."""
    pm._set(store, p["id"], brief=b)
    n = needs(cfg, store, p, b)
    if not asks_for(n):
        apply(cfg, store, pm.get(store, p["id"]), now)
        return False
    pm.add_ask(store, p["id"], "brief", "This is how it would be done. Is that right?", b["way"], args=json.dumps({"needs": need_words(n)}), now=now)
    return True


def settle(cfg: dict, store, p: dict, yes: bool, now: float) -> None:
    """The person's answer to the brief. A no goes on with who and what is there, and is told so."""
    if yes:
        apply(cfg, store, p, now)
    else:
        b = {**p["brief"], "people": [], "services": [], "code": False}
        pm._set(store, p["id"], brief=b)
        apply(cfg, store, pm.get(store, p["id"]), now)
        pm.note(store, p["id"], "you", "You said no to the extra people and tools. It works with what it has.", now)


def apply(cfg: dict, store, p: dict, now: float) -> dict:
    """Make what the brief needs, now that it is agreed: people, services, tables and the right to run sealed code."""
    from . import company, flows
    b = p["brief"]
    if not b or p["brief_at"]:
        return {}
    n = needs(cfg, store, p, b)
    made = []
    for x in n["new"]:
        soul = f"{x['job']} You say where every number comes from, and you say so when something can't be known."
        if any(t.startswith("browser_") for t in x["tools"]):
            soul += " " + company._PAGE_WORDS
        store.save_subagent({"name": x["name"], "soul": soul, "tools": x["tools"], "builtin": 0, "model": "", "max_steps": 24, "max_seconds": 900})
        made.append(x["name"])
        if p["company"]:
            with contextlib.suppress(Exception):
                rooms = company.departments_of(cfg, store, p["company"])
                at = next((d["name"] for d in rooms if set(_members(d)) & {y["name"] for y in b["people"]}), rooms[0]["name"] if rooms else "")
                if at:
                    company.add_person(cfg, store, p["company"], x["name"], at)
    if n["use"]:
        pm._set(store, p["id"], services=[*p["services"], *n["use"]])
    f = store.get_flow(p["flow"])
    if f and (made or n["join"] or n["db"]):
        perms = dict(f.get("permissions") or {})
        if n["db"]:
            perms["db"] = n["db"]
        flows.save(store, {**f, "roster": [*(f.get("roster") or []), *({"subagent": x} for x in [*made, *n["join"]])], "permissions": perms, "enabled": bool(f.get("enabled"))})
    if n["code"] == "sealed":
        code_on(store, p["flow"])
    if n["code"]:
        for x in (store.get_flow(p["flow"]) or {}).get("roster") or []:
            pm_code(store, x["subagent"], b)
    pm._set(store, p["id"], brief_at=now)
    if made:
        pm.note(store, p["id"], "you", f"Added for it: {', '.join(made)}.", now)
    if b["keeps"]:
        pm.note(store, p["id"], "plan", "It keeps: " + "; ".join(f"{k['table'].replace('_', ' ')} ({k['what']})" if k["what"] else k["table"] for k in b["keeps"]) + ".", now)
    return {"made": made, **n}


def _members(d: dict) -> list[str]:
    return [m if isinstance(m, str) else m.get("name", "") for m in d.get("members") or []]


def pm_code(store, name: str, b: dict) -> None:
    """The tool itself, for somebody the brief names (or everybody when it names nobody). A tool on a list is not a permission."""
    s = store.get_subagent(name)
    named = {x["name"] for x in b["people"]}
    if s and "run_python" not in (s.get("tools") or []) and (not named or name in named):
        store.save_subagent({**{k: v for k, v in s.items() if k != "profile"}, "tools": [*(s.get("tools") or []), "run_python"]})


def code_on(store, flow: str) -> None:
    from . import policy
    store.add_grant("*", "*", policy.SEALED_ACTION, f"flow:{flow}", effect="allow", source="user", source_ref=f"mission:{flow}", note="Sealed code for this mission, from its brief")


def code_off(store, flow: str) -> None:
    for g in store.list_grants("*"):
        if g["source_ref"] == f"mission:{flow}":
            store.revoke_grant(g["id"])


def text(store, p: dict) -> str:
    """For the thinking and for whoever works on it: what is settled and what was agreed."""
    b, out = p["brief"], [settled_text(store, p)]
    if b and p["brief_at"]:
        out.append("THE BRIEF THEY AGREED TO: " + b["way"])
        if b["rules"]:
            out.append("Rules it holds itself to:\n" + "\n".join(f"- {r}" for r in b["rules"]))
        if b["keeps"]:
            out.append("What it keeps, in the mission's own tables:\n" + "\n".join(f"- {k['table']}: {k['what']}. {k['when']}".rstrip(". ") + "." + (f" {k['who']} does it." if k["who"] else "") for k in b["keeps"]))
        if b["stops"]:
            out.append("It stops or asks when: " + b["stops"])
        who = [f"- {x['name']}: {x['job']}" for x in b["people"] if x["job"]]
        if who:
            out.append("Who does what:\n" + "\n".join(who))
    return "\n".join(x for x in out if x)


def view(cfg: dict, store, p: dict) -> dict | None:
    """For the page and the terminal."""
    qs = asked(store, p["id"])
    if not qs and not p["settled"] and not p["brief"]:
        return None
    b = p["brief"]
    n = needs(cfg, store, p, b) if b and not p["brief_at"] else None
    ask = next((a["id"] for a in pm.asks(store, p["id"]) if a["kind"] == "brief"), "")
    return {"ask": ask, "settled": [{**x, "from": FROM[x["from"]]} for x in p["settled"]], "asked": [{"id": a["id"], "q": a["title"], "answer": a["answer"], "state": a["state"]} for a in qs],
            "waiting": sum(a["state"] == "waiting" for a in qs), "brief": {**b, "agreed": bool(p["brief_at"]), "needs": need_words(n) if n else [], "connect": n["missing"] if n else []} if b else None}
