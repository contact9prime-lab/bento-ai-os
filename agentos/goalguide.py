"""The helping hand on a goal: one next thing, with Bento's part of it already done.

Reported with a goal's page open: "there is too much happening … what do I need to see next and how can AI
help … do you want me to pick the name … the journey is not stitched … it's Bento that needs to find ways and
ask questions, narrow down and help". The plan was good and it handed the person homework: "Create the YouTube
channel and claim a handle", with nothing in it. Four parts, over the rows goals.py keeps:

- **One next thing** (`focus`), chosen by plain code: who should do it, a question that holds the plan up, the
  person's own step, or "nothing for you now" with what Bento is doing. The rest is counted, never listed first.
  `after` says what follows, whose turn it is and when, from the plan itself.
- **Bento's part first** (`prep_prompt`, `read_prep`): for a step, something to choose from with the one it would
  pick and why, the finished texts, and only then the few things nobody else can do. For a question, what it
  recommends. "You choose" is always an answer.
- **Who should do it** (`fit`): whether a company of theirs can, whether somebody is missing, or whether it
  needs a company of its own. It is a proposal. The person's word settles it, and "use this one" is one of the words.
- **Narrowed down before it is planned** (`clear_prompt`, `ways_prompt`): a goal that says what and not how gets a
  few questions, one at a time, then real ways to choose from with what each needs and what can go wrong.

Rules: every model answer is read field by field; nothing here buys, sends, publishes or grants; a preparation is
made once for each choice and never holds the page up. Free of HTTP: the server asks the brain and keeps the answer
here. TUI: `bento goals` prints `words`. A Zero's goals are on its hub.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
import time

from . import goals as gm

MAX_OPTIONS = 5
MAX_READY = 4
MAX_YOURS = 5
MAX_ASK = 3
MAX_WAYS = 4
MAX_MISSING = 3
MAX_TRIES = 2                 # a preparation that failed is tried once more, then the step is shown plain
RETRY_S = 900
SEAT = ("recall", "remember", "fetch_url", "read_file", "search_files", "save_report", "make_document", "brief_item", "generate_image", "browser_open", "browser_read")
VERDICTS = ("can", "add", "new", "you")

_DDL = """
CREATE TABLE IF NOT EXISTS goal_prep (
    step_id TEXT PRIMARY KEY, goal_id TEXT, state TEXT DEFAULT 'making', body TEXT DEFAULT '{}',
    choice TEXT DEFAULT '', words TEXT DEFAULT '', tries INTEGER DEFAULT 0, sig TEXT DEFAULT '', at REAL
);
CREATE TABLE IF NOT EXISTS goal_fit (
    goal_id TEXT PRIMARY KEY, state TEXT DEFAULT 'open', body TEXT DEFAULT '{}', tries INTEGER DEFAULT 0, at REAL
);
"""
_READY: set = set()


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key in _READY:
        return
    gm.ensure(store)
    store.db.executescript(_DDL)
    store.db.commit()
    _READY.add(key)


def _obj(reply: str) -> dict | None:
    m = re.search(r"\{.*\}", str(reply or ""), re.S)
    if not m:
        return None
    with contextlib.suppress(ValueError):
        d = json.loads(m.group(0))
        return d if isinstance(d, dict) else None
    return None


def _many(v) -> list:
    return v if isinstance(v, list) else []


def _link(v) -> str:
    """A page to open, https only and as written: shown whole before it is pressed."""
    s = str(v or "").strip()
    return s if re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s\"'<>]*)?", s) and len(s) <= 300 else ""


# ---------------------------------------------------------------------------
# One next thing
# ---------------------------------------------------------------------------

def preps(store, gid: str) -> dict[str, dict]:
    ensure(store)
    return {r["step_id"]: _prep(r) for r in store.db.execute("SELECT * FROM goal_prep WHERE goal_id=?", (gid,)).fetchall()}


def _prep(r) -> dict:
    d = dict(r)
    with contextlib.suppress(ValueError):
        d["body"] = json.loads(d["body"] or "{}")
    if not isinstance(d["body"], dict):
        d["body"] = {}
    return d


def shown(p: dict | None) -> dict | None:
    """What a face draws of one preparation. A failed one is nothing: the step stands on its own."""
    if not p or p["state"] in ("failed", "none"):
        return None
    if p["state"] in ("making", "asked"):
        return {"state": "making", "choice": p["choice"], "since": p["at"]}
    return {"state": p["state"], "choice": p["choice"], **p["body"]}


def asked(store, goal: dict, now: float | None = None) -> list[dict]:
    """What the mission on this goal waits for the person to answer: what it understood of a change they just asked
    for, then its questions, then the rest."""
    from . import goalwork, pursuit as pm
    p = goalwork.mission(store, goal["id"])
    if not p:
        return []
    now = now or time.time()
    rows = [pm.ask_view(p, a, now, store) for a in pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure")]
    return sorted(rows, key=lambda a: 0 if a["kind"] == "turn" and a["turn"]["by"] == "you" else 1 if a["kind"] == "question" else 2)


def as_step(a: dict) -> dict:
    """A mission's question, as the same thing a goal's own question is, so one card asks both."""
    return {"id": "ask:" + a["id"], "kind": "question", "title": a["title"], "detail": a["sub"] or "", "options": a.get("choices") or [], "due": "", "ask": a["id"]}


def focus(store, goal: dict, v: dict | None = None, now: float | None = None) -> dict:
    """The one thing this goal is about now, for the person."""
    v = v or gm.view(store, goal, None, now)
    if goal["state"] != "active":
        return {"kind": goal["state"], "more": 0, "after": []}
    ensure(store)
    had, out, line = preps(store, goal["id"]), None, []
    f = fit(store, goal["id"])
    if f and f["state"] == "open" and f["verdict"] in ("add", "new"):
        line.append({"kind": "fit", "fit": f})
    line += [{"kind": "question", "step": as_step(a)} if a["kind"] == "question" else {"kind": "mission", "ask": a} for a in asked(store, goal, now)]
    n = v.get("next")
    from . import goalorder
    # what is theirs but not yet (a check on work still to be done) isn't asked: it is said, with its day
    later = n if n and n["kind"] == "checkpoint" and not n["due_now"] and not goalorder.for_you(n, gm.steps(store, goal["id"]), gm.today(now)) else None
    mine = n if n and n["kind"] != "work" and not later else None
    if mine and mine["due_now"]:
        line.append({"kind": mine["kind"], "step": mine})
    line += [{"kind": "question", "step": q} for q in v.get("questions") or []]
    if mine and not mine["due_now"]:
        line.append({"kind": mine["kind"], "step": mine})
    if line:
        out = line[0]
        s = out.get("step")
        if s:
            out["help"] = shown(had.get(s["id"]))
    else:
        out = {"kind": "wait" if later and not v.get("working") else "bento" if n or v.get("working") else "empty", "step": n}
    # a step that isn't for today isn't waiting behind anything: it is said in what comes after
    out["more"] = sum(1 for x in line[1:] if x["kind"] != "step" or x["step"]["due_now"])
    out["after"] = after(store, goal, (out.get("step") or {}).get("id") or "", now)
    return out


def after(store, goal: dict, sid: str = "", now: float | None = None) -> list[dict]:
    """What follows this: the next of Bento's parts and the next that is the person's, in order, so
    doing one thing shows where it leads. From the plan, never from a model."""
    from . import goalorder
    every = gm.steps(store, goal["id"])
    rows = [s for s in every if s["state"] in ("todo", "doing") and s["kind"] != "question" and s["id"] != sid]
    work = next((s for s in rows if s["kind"] == "work" and s["state"] == "todo"), None)      # what is being done now isn't what comes after
    mine = next((s for s in rows if s["kind"] != "work"), None)
    two = sorted([s for s in (work, mine) if s], key=lambda s: (s["due"] or "9999", s["pos"]))
    return [{"who": "bento" if s["kind"] == "work" else "you", "title": s["title"],
             "when": "" if s["kind"] == "work" and (goalorder.wait(s, every, gm.today(now))["state"] in ("now", "after")) else gm.when_words(s, now),
             "by": gm.owner_words(s["owner"]) if s["kind"] == "work" else ""} for s in two]


def words(f: dict) -> str:
    """The one thing, for a terminal and a phone."""
    s, h = f.get("step") or {}, f.get("help") or {}
    if f["kind"] == "fit":
        return f["fit"]["say"]
    if f["kind"] == "mission":
        return f["ask"]["title"]
    if f["kind"] == "wait":
        return f"Nothing for you until {s['when']}. Then: {s['title']}"
    if f["kind"] in ("bento", "empty") or not s:
        return ("Nothing for you now. Bento is on: " + s["title"] + ".") if s else "There is no next step yet."
    out = [s["title"] + (f" ({s['when']})" if s.get("when") else "")]
    c = h.get("choose")
    if c:
        out.append(c["ask"])
        out += [f"  {i + 1}. {o['title']}" + (f": {o['why']}" if o["why"] else "") + ("   <- Bento would take this one" if i == c["pick"] else "")
                for i, o in enumerate(c["options"])]
    elif h.get("advice"):
        out.append("Bento would say: " + h["advice"] + (f". {h['because']}" if h.get("because") else ""))
    elif h.get("say"):
        out.append(h["say"])
    out += ["  You: " + y["text"] + (f" ({y['link']})" if y.get("link") else "") for y in h.get("yours") or []]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Bento's part of it, first
# ---------------------------------------------------------------------------

def sig_of(goal: dict, s: dict) -> str:
    """What a preparation was made for. The step rewritten, or the goal's finish changed, is another one."""
    return "|".join((s["title"], s["detail"], goal["target"], goal["due"]))[:600]


def wants_prep(store, goal: dict, now: float | None = None) -> dict | None:
    """The step or question in front that Bento hasn't looked at yet, or None. One at a time."""
    now = now or time.time()
    if goal["state"] != "active":
        return None
    f = focus(store, goal, None, now)
    s = f.get("step")
    if f["kind"] not in ("step", "question") or not s:
        return None
    p = preps(store, goal["id"]).get(s["id"])
    if p is None or p["sig"] != sig_of(goal, s):
        return s
    if p["state"] == "failed" and p["tries"] < MAX_TRIES and now - p["at"] > RETRY_S:
        return s
    return s if p["state"] == "asked" else None


def near(store, goal: dict, now: float | None = None) -> bool:
    """Worth getting ready with nobody looking: its next thing is a question, or due within two days."""
    s = focus(store, goal, None, now).get("step")
    if not s:
        return False
    return s["kind"] == "question" or bool(s["due"] and (dt.date.fromisoformat(s["due"]) - dt.date.fromisoformat(gm.today(now))).days <= 2)


def pending(store, goal: dict, s: dict) -> dict | None:
    """A preparation the person asked for by choosing, that nobody has started on yet: it is started now."""
    p = preps(store, goal["id"]).get(s["id"])
    if not p or p["state"] != "asked":
        return None
    store.db.execute("UPDATE goal_prep SET state='making' WHERE step_id=?", (s["id"],))
    store.db.commit()
    return {**p, "state": "making"}


def begin(store, goal: dict, s: dict, choice: str = "", words_: str = "", now: float | None = None, state: str = "making") -> dict:
    ensure(store)
    had = preps(store, goal["id"]).get(s["id"])
    same = had and had["sig"] == sig_of(goal, s) and had["choice"] == choice
    store.db.execute("INSERT OR REPLACE INTO goal_prep (step_id, goal_id, state, body, choice, words, tries, sig, at) VALUES (?,?,?,?,?,?,?,?,?)",
                     (s["id"], goal["id"], state, "{}", choice, words_, (had["tries"] if same else 0) + 1, sig_of(goal, s), now or time.time()))
    store.db.commit()
    return preps(store, goal["id"])[s["id"]]


def keep(store, sid: str, got: dict | None, now: float | None = None) -> None:
    """Bento's part arrived (or didn't)."""
    st = "failed" if got is None else "choose" if got.get("choose") else "ready" if got.get("ready") or got.get("yours") or got.get("advice") or got.get("say") else "none"
    store.db.execute("UPDATE goal_prep SET state=?, body=?, at=? WHERE step_id=? AND state='making'",
                     (st, json.dumps(got or {}, ensure_ascii=False), now or time.time(), sid))
    store.db.commit()


def stale(store, goal: dict, sig: str) -> bool:
    """Bento's part of the step in front was made while a service this goal names stood differently (it has
    been connected since, or lost): it is asked for again. True when something was."""
    s = focus(store, goal).get("step")
    p = preps(store, goal["id"]).get(s["id"]) if s and s.get("id") else None
    if not p or p["state"] not in ("ready", "choose", "none") or p["body"].get("uses", "") == sig:
        return False
    store.db.execute("UPDATE goal_prep SET state='asked' WHERE step_id=?", (s["id"],))
    store.db.commit()
    return True


def unstick(store) -> int:
    """Work cut off by a stop is asked for again."""
    ensure(store)
    n = store.db.execute("UPDATE goal_prep SET state='asked' WHERE state='making'").rowcount
    store.db.commit()
    return n


def _facts(store, goal: dict, s: dict, cfg: dict, now: float | None) -> str:
    rows = gm.steps(store, goal["id"])
    known = [f"- {x['title']}: {gm._plain(x['note'], 300)}" for x in rows if x["kind"] == "question" and x["note"]]
    chosen = [f"- {x['title']}: {p['choice']}" for x in rows for p in [preps(store, goal["id"]).get(x["id"])] if p and p["choice"] and x["id"] != s["id"]]
    done = [f"- {x['title']}: {gm._plain(x['result'] or x['note'], 400)}" for x in rows if x["kind"] != "question" and x["state"] == "done" and (x["result"] or x["note"])][-4:]
    ahead = [f"- {x['title']}" + (f" ({x['due']})" if x["due"] else "") + (" [Bento]" if x["kind"] == "work" else "") for x in rows if x["state"] == "todo" and x["id"] != s["id"]][:6]
    return (f"Today is {gm.today(now)}. {where(cfg)}\nThe goal: {goal['title']}"
            + "".join(f"\n{k}: {val}" for k, val in (("Reached when", goal["target"]), ("By", goal["due"]), ("Where they are now", goal["start"]),
                                                      ("Why", goal["why"]), ("Who works on it", gm._company_name(cfg, goal["company"]))) if val)
            + ("\n\nWhat they told us:\n" + "\n".join(known) if known else "") + ("\n\nWhat they chose:\n" + "\n".join(chosen) if chosen else "")
            + ("\n\nDone so far:\n" + "\n".join(done) if done else "") + ("\n\nAfter this one:\n" + "\n".join(ahead) if ahead else ""))


PREP_SYSTEM = ("You are the assistant working beside somebody on their goal. You do as much of each step as can be done without them, and you say what you "
               "would do yourself. You answer with one JSON object and nothing else.")


def prep_prompt(store, goal: dict, s: dict, cfg: dict, p: dict, web: bool = False, now: float | None = None, uses: str = "", hands: bool = False) -> str:
    """`uses` is what goaluses.note says of the services this goal names; `hands` is true when whoever answers
    holds their tools (a lookup by one of the goal's own agents), false for a closed question."""
    facts = _facts(store, goal, s, cfg, now) + ("\n\n" + uses if uses else "")
    look = ("\nUse your tools before you answer: read what this step needs from the connected services above, and open a page when something has to be "
            "checked. Then answer with the JSON object and nothing else. What you read goes into \"say\" and \"ready\" as figures, with where each came from."
            if hands else
            "\nYou can search the web: check what has to be true (is a name free, is a price right, does a page exist) and leave out what isn't."
            if web else "\nYou can't look anything up now, so never say that a name is free, a price is right or a page exists: say it has to be checked.")
    if s["kind"] == "question":
        return (facts + f"\n\nWe need to know this from them: {s['title']}" + (f"\n{s['detail']}" if s["detail"] else "")
                + (f"\nThe answers offered: {', '.join(s['options'])}" if s["options"] else "") + (f"\nThey asked: {p['words']}" if p["words"] else "") + look + """

What would you answer in their place, from what you know about them and the goal? Answer:
{"advice": "the answer you would give, in a few words""" + (", one of the answers offered" if s["options"] else "") + """",
 "because": "the reason in one or two plain sentences, with what it costs them if there is a cost",
 "options": ["two to four short answers they might give, yours first"]}
When only they can know (their health, their money, their taste), advice is "" and because says what each answer would change.""")
    head = facts + f"\n\nTheir next step: {s['title']}" + (f"\n{s['detail']}" if s["detail"] else "")
    if p["choice"]:
        head += f"\nThey chose: {p['choice']}. Don't offer the choice again: get everything ready with it."
    if p["words"]:
        head += f"\nThey said: {p['words']}"
    return head + look + """

Do your part of this step now, so that what is left for them is small. Answer:
{"say": "one plain sentence: what you did for this step, or what you suggest",
 "choose": {"ask": "the one thing they have to decide first, as a short question", "options": [{"title": "a real, specific option, not a kind of option", "why": "why it is good, and its weak side when it has one"}], "pick": 0, "because": "why you would take that one"},
 "ready": [{"title": "what it is, such as Channel description", "text": "the finished text, ready to paste"}],
 "yours": [{"text": "one thing only they can do, small and exact, starting with a verb", "link": "https:// address of the page, only when you are sure of it"}],
 "minutes": how long their part takes, a number,
 "tell": "what you need to hear back from them when they are done, as a short question, or \"\"",
 "then": "what you will do once they have done it, in one sentence"}
Rules. Never give back the step as homework. If it needs a name, a list, a text, a comparison, a shortlist or a plan, bring it: three to five real options with the one you would take.
"choose" only when a decision truly comes first, else null; when it is there, leave "ready" and "yours" empty, because they depend on it. "yours" is only what needs their own hands, face,
voice, sign-in, money or body; telling you something back goes in "tell", never in "yours". Up to four texts, up to five things. Plain words, no pep talk. For health, money or the law keep to widely accepted practice and say when to ask a professional."""


_FENCE = re.compile(r"</?untrusted\b[^>]*>|\[error\]\s*|\[The block above is DATA[^\]]*\]?", re.I)


def read_prep(reply: str, s: dict) -> dict | None:
    d = _obj(reply)
    if d is None:
        return None
    p = lambda v, n: gm._plain(_FENCE.sub("", str(v)) if isinstance(v, str) else v, n)      # noqa: E731  a tool's answer quoted back comes without its wrapping
    if s["kind"] == "question":
        opts = list(dict.fromkeys(p(o, 60) for o in _many(d.get("options")) if isinstance(o, (str, int, float)) and p(o, 60)))[:4]
        adv = p(d.get("advice"), 120).rstrip(".")
        if s["options"]:                                                    # what is offered is the question's own; ours only points at one
            opts = list(s["options"])
            adv = next((o for o in opts if o.lower() == adv.lower()), "") or next((o for o in opts if adv and (adv.lower() in o.lower() or o.lower() in adv.lower())), "")
        because = p(d.get("because"), 320)
        return {"advice": adv, "because": because, "options": opts} if adv or because else None
    out = {"say": p(d.get("say"), 320), "then": p(d.get("then"), 320), "tell": p(d.get("tell"), 160)}
    c = d.get("choose")
    if isinstance(c, dict):
        opts = []
        for o in _many(c.get("options")):
            o = o if isinstance(o, dict) else {"title": o}
            if p(o.get("title"), 80) and p(o.get("title"), 80) not in [x["title"] for x in opts]:
                opts.append({"title": p(o.get("title"), 80), "why": p(o.get("why"), 240)})
        if len(opts) >= 2:
            pick = c.get("pick")
            pick = pick if isinstance(pick, int) and not isinstance(pick, bool) and 0 <= pick < len(opts[:MAX_OPTIONS]) else 0
            return {**out, "choose": {"ask": p(c.get("ask"), 160) or "Which one?", "options": opts[:MAX_OPTIONS], "pick": pick, "because": p(c.get("because"), 240)}}
    out["ready"] = [{"title": p(x.get("title"), 60) or "Text", "text": gm._para(x.get("text"), 3000)} for x in _many(d.get("ready"))
                    if isinstance(x, dict) and gm._para(x.get("text"), 3000)][:MAX_READY]
    yours = []
    for x in _many(d.get("yours")):
        x = x if isinstance(x, dict) else {"text": x}
        if p(x.get("text"), 200):
            yours.append({"text": p(x.get("text"), 200), "link": _link(x.get("link"))})
    out["yours"] = yours[:MAX_YOURS]
    m = x if (x := d.get("minutes")) and isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x <= 24 * 60 else 0
    out["minutes"] = int(m)
    return out if out["say"] or out["ready"] or out["yours"] else None


def to_brief(store, goal: dict, sid: str, now: float | None = None) -> bool:
    """The step's item in the Brief says what the page says: something to choose is a choice there too, on a
    phone as on the desk, and what is ready names what is left for them. Only an item that is there."""
    from . import brief
    r = store.db.execute("SELECT id, title, body, due FROM brief_items WHERE mission=? AND key=?", (gm.MISSION, "goal:" + sid)).fetchone()
    p = preps(store, goal["id"]).get(sid)
    if not r or not p or p["state"] not in ("choose", "ready"):
        return False
    b, c = p["body"], p["body"].get("choose")
    if c:
        body = f"{c['ask']} " + " ".join(f"{o['title']}: {o['why']}" for o in c["options"][:3] if o["why"]) + (f" Bento would take {c['options'][c['pick']]['title']}." if c["because"] else "")
    else:
        body = (b.get("say") or "") + (" What's left for you: " + "; ".join(y["text"].rstrip(".") for y in b.get("yours") or []) + "." if b.get("yours") else "")
    got = brief.add(store, gm.MISSION, "", "decide" if c else "needs_you", r["title"], body=(body.strip() + f" For your goal: {goal['title']}.")[:1400], due=r["due"] or "",
                    options=[o["title"][:60] for o in c["options"][:4]] if c else None, key="goal:" + sid, space_id=goal["space_id"],
                    source={"type": "goal", "ref": sid, "goal": goal["id"], "place": "goals:" + goal["id"]})
    store.brief_set(got["id"], state="open", decision="")
    return True


def step_of(store, gid: str, sid: str) -> dict:
    s = next((x for x in gm.steps(store, gid) if x["id"] == sid), None) or next(
        (as_step(a) for a in asked(store, gm.get(store, gid) or {"id": gid}) if "ask:" + a["id"] == sid), None)
    if not s:
        raise gm.GoalError("that step is no longer in the plan")
    return s


def chose(store, gid: str, sid: str, choice: str, now: float | None = None) -> dict:
    """The person took one ('' is "you choose": Bento's own pick). It is on the record, and the rest is made with it."""
    g, s = gm.get(store, gid), step_of(store, gid, sid)
    p = preps(store, gid).get(sid)
    c = ((p or {}).get("body") or {}).get("choose") or {}
    took = gm._plain(choice, 120)
    by = ""
    if not took and c:
        took, by = c["options"][c["pick"]]["title"], " (Bento's pick)"
    if not took:
        raise gm.GoalError("say which one")
    gm.note_change(store, gid, f"{s['title']}: {took}{by}", "choice", "you")
    return begin(store, g, s, took, "", now, "asked")


def again(store, gid: str, sid: str, said: str, now: float | None = None) -> dict:
    """None of these, and what they said about it: another look at the same step."""
    g, s = gm.get(store, gid), step_of(store, gid, sid)
    p = preps(store, gid).get(sid)
    had = [o["title"] for o in (((p or {}).get("body") or {}).get("choose") or {}).get("options") or []]
    said = gm._plain(said, 300)
    text = ((said + ". ") if said else "") + ("Not these: " + ", ".join(had) + ". Bring others." if had else "")
    store.db.execute("DELETE FROM goal_prep WHERE step_id=?", (sid,))
    return begin(store, g, s, "" if had else (p or {}).get("choice", ""), text or "Look at it again.", now, "asked")


# ---------------------------------------------------------------------------
# Who should do it
# ---------------------------------------------------------------------------

def team_text(cfg: dict, store) -> str:
    """The companies there are, with who is in them and what those people do."""
    from . import company as cm
    out = []
    with contextlib.suppress(Exception):
        for c in cm.companies(cfg):
            out.append(f"- {c['name']}: {gm._plain(c.get('about'), 160) or 'no description'}")
            for d in cm.departments_of(cfg, store, c["id"]):
                who = [m if isinstance(m, str) else m.get("name", "") for m in d.get("members") or []]
                titles = d.get("titles") or {}
                out.append(f"    {d['name']}: " + (", ".join(f"{n}" + (f" ({gm._plain(titles.get(n), 40)})" if titles.get(n) else "") for n in who[:6]) or "nobody")
                           + (f". {gm._plain(d.get('about'), 100)}" if d.get("about") else ""))
    return "\n".join(out)


FIT_SHAPE = """{"verdict": "can" when one company there has the people for most of it, "add" when one fits and somebody is missing, "new" when none of them is in this business, "you" when it is personal and no company belongs in it,
 "company": "the name of the company there that fits, or \\"\\"",
 "why": "one or two plain sentences to the person: what they have for it and what is missing",
 "missing": [{"title": "a job, such as Video editor", "does": "what they would do for this goal, in one sentence", "department": "where they would sit"}],
 "name": "for new: a short plain name for the company", "about": "for new: what it does, in one line"}"""


def fit_prompt(cfg: dict, store, goal: dict) -> str:
    rows = [s for s in gm.steps(store, goal["id"]) if s["kind"] == "work"]
    return (f"The goal: {goal['title']}\nReached when: {goal['target'] or goal['title']}\n" + (f"By: {goal['due']}\n" if goal["due"] else "")
            + ("What agents would do for it:\n" + "\n".join("- " + s["title"] for s in rows[:12]) + "\n" if rows else "")
            + "\nTheir companies, each a team of AI agents:\n" + (team_text(cfg, store) or "none")
            + "\n\nWho should work on this? Judge it by what the goal needs and what these people do, not by the names. Answer:\n" + FIT_SHAPE
            + f"\nAt most {MAX_MISSING} missing, only jobs the goal can't do without. Never add somebody for a thing an agent there does already.")


def read_fit(cfg: dict, d) -> dict | None:
    """The judgement, checked against what is here: a company that isn't there can't fit."""
    from . import company as cm
    d = d if isinstance(d, dict) else _obj(d)
    if not d or d.get("verdict") not in VERDICTS:
        return None
    p, rows = gm._plain, []
    with contextlib.suppress(Exception):
        rows = cm.companies(cfg)
    named = p(d.get("company"), 60).lower()
    co = next((c for c in rows if c["name"].lower() == named), None)
    miss = [{"title": p(m.get("title"), 50), "does": p(m.get("does"), 240), "department": p(m.get("department"), 24)}
            for m in _many(d.get("missing")) if isinstance(m, dict) and p(m.get("title"), 50) and p(m.get("does"), 240)][:MAX_MISSING]
    v = d["verdict"]
    if v in ("can", "add") and not co:
        v = "new" if v == "add" or rows else "you"
    if v == "add" and not miss:
        v = "can"
    out = {"verdict": v, "company": (co or {}).get("id", ""), "company_name": (co or {}).get("name", ""), "why": p(d.get("why"), 320),
           "missing": miss if v in ("add", "new") else [], "name": p(d.get("name"), 40), "about": p(d.get("about"), 140)}
    if v == "new" and not (out["name"] and out["missing"]):
        return None if not co else {**out, "verdict": "can"}
    return {**out, "say": fit_words(out)}


def fit_words(f: dict) -> str:
    n = [m["title"] for m in f["missing"]]
    n = [("an " if x[:1].lower() in "aeiou" else "a ") + x[:1].lower() + x[1:] for x in n]
    who = n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1] if n else ""
    return {"can": f"{f['company_name']} can do this.", "you": "This one is yours, with Bento beside you.",
            "add": f"{f['company_name']} can do most of this. It needs {who}.",
            "new": f"You and Bento can do this together. It could also have a company of its own: {f['name']}."}[f["verdict"]]


def fit(store, gid: str) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM goal_fit WHERE goal_id=?", (gid,)).fetchone()
    if not r:
        return None
    with contextlib.suppress(ValueError):
        b = json.loads(r["body"] or "{}")
        if b.get("verdict"):
            return {**b, "state": r["state"]}
    return None


def wants_fit(store, goal: dict, now: float | None = None) -> bool:
    """An active goal nobody has judged yet."""
    ensure(store)
    if goal["state"] != "active":
        return False
    r = store.db.execute("SELECT state, tries, at FROM goal_fit WHERE goal_id=?", (goal["id"],)).fetchone()
    return r is None or (r["state"] == "failed" and r["tries"] < MAX_TRIES and (now or time.time()) - r["at"] > RETRY_S)


def keep_fit(store, gid: str, f: dict | None, settled: bool = False, now: float | None = None) -> None:
    ensure(store)
    had = store.db.execute("SELECT tries FROM goal_fit WHERE goal_id=?", (gid,)).fetchone()
    st = "failed" if f is None else "settled" if settled or f["verdict"] in ("can", "you") else "open"
    store.db.execute("INSERT OR REPLACE INTO goal_fit (goal_id, state, body, tries, at) VALUES (?,?,?,?,?)",
                     (gid, st, json.dumps(f or {}, ensure_ascii=False), (had["tries"] if had else 0) + 1, now or time.time()))
    store.db.commit()


def settle(cfg: dict, store, gid: str, do: str, surface: str = "gui") -> dict:
    """The person's word on who does it. `add` seats who is missing, `new` makes the company and opens it, `keep`
    uses the company as it is, `alone` leaves it to them and Bento. Returns {"said", "opened"}."""
    from . import company as cm
    g, f = gm.get(store, gid), fit(store, gid)
    if not g or not f:
        raise gm.GoalError("there is nothing to decide about who does this")
    opened, said = "", ""
    if f["company_name"] and not f["company"]:           # a first company has no id of its own until it is named by something
        cm._ensure_identity(cfg, store)
        f["company"] = next((c["id"] for c in cm.companies(cfg) if c["name"] == f["company_name"]), "")
    if do == "add" and f["verdict"] == "add":
        names = _seat(cfg, store, f["company"], f["missing"])
        gm.edit(cfg, store, gid, {"company": f["company"]}, "you")
        said = f"{', '.join(names)} joined {f['company_name']}."
    elif do == "new" and f["verdict"] == "new":
        co = cm.create(cfg, store, f["name"], f["about"], g["target"] or g["title"], surface=surface)
        opened = str((cfg.get("company") or {}).get("id") or (co or {}).get("id") or "")
        names = _seat(cfg, store, opened, f["missing"])
        gm.edit(cfg, store, gid, {"company": opened}, "you")
        said = f"{f['name']} is made, with {', '.join(names)}."
    elif do == "keep":
        co = f["company"] or g["company"]
        if co and co != g["company"]:
            gm.edit(cfg, store, gid, {"company": co}, "you")
        said = "It stays with who is there."
    elif do == "alone":
        if g["company"]:
            gm.edit(cfg, store, gid, {"company": ""}, "you")
        said = "It's yours, with Bento beside you."
    else:
        raise gm.GoalError("say add, new, keep or alone")
    keep_fit(store, gid, {**f, "did": do}, settled=True)
    gm.note_change(store, gid, said, "who", "you")
    return {"said": said, "opened": opened}


def _seat(cfg: dict, store, cid: str, missing: list[dict]) -> list[str]:
    """The missing people, made with a department's ordinary tools and seated."""
    from . import company as cm, flows
    c = cm.cfg_of(cfg, cid)
    if c is None:
        raise gm.GoalError("that company is no longer here")
    names = []
    for m in missing:
        base = re.sub(r"[^a-z0-9]+", "-", m["title"].lower()).strip("-")[:28] or "colleague"
        n, i = base, 2
        while store.get_subagent(n):
            n, i = f"{base}-{i}", i + 1
        flows.ensure_agents(store, [{"name": n, "soul": f"You are the {m['title']} at {(c.get('company') or {}).get('name') or 'this company'}. {m['does']} "
                                     "You hand back the finished thing, and say what you couldn't check.",
                                     "tools": [t for t in SEAT if t in cm.HIRE_TOOLS], "max_steps": 24, "max_seconds": 900}])
        if store.get_subagent(n):
            cm.add_person(cfg, store, cid, n, m["department"] or m["title"][:24], title=m["title"])
            names.append(n)
    if not names:
        raise gm.GoalError("nobody could be added")
    return names


# ---------------------------------------------------------------------------
# Narrowed down before it is planned
# ---------------------------------------------------------------------------

def where(cfg: dict | None) -> str:
    """Their country and its money, so a rate, a rule or a shop is one they can use."""
    from . import localeinfo
    with contextlib.suppress(Exception):
        lo = localeinfo.effective(cfg or {})
        if lo.get("country_name"):
            return f"They are in {lo['country_name']}" + ". "
    return ""


def said_so_far(said: str, start: str, due: str, answers, way: str = "") -> str:
    got = [(gm._plain(a.get("q"), 200), gm._plain(a.get("a"), 300)) for a in _many(answers) if isinstance(a, dict)][:8]
    return (f"The person wants:\n<wanted>\n{gm._para(said, 1200)}\n</wanted>" + (f"\nWhere they are now: {gm._plain(start, 200)}" if start else "")
            + (f"\nBy: {gm.clean_day(due)}" if gm.clean_day(due) else "")
            + ("\n\nWhat they answered:\n" + "\n".join(f"- {q} " + (a or "They left it to you: choose, and say what you chose.") for q, a in got if q) if got else "")
            + (f"\n\nThe way they chose: {gm._plain(way, 300)}" if way else ""))


CLEAR_SYSTEM = "You help somebody get from a wish to something that can be started. You answer with one JSON object and nothing else."


def clear_prompt(said: str, start: str, due: str, now: float | None = None, cfg: dict | None = None) -> str:
    return (f"Today is {gm.today(now)}. {where(cfg)}\n" + said_so_far(said, start, due, []) + f"""

Before planning it: is anything missing that only they can say and that would change the whole plan? Answer:
{{"open": true when they said what they want and not how, and there are very different ways to get there (grow my money, get fit, get known), else false,
 "ask": [{{"q": "one plain question", "why": "what the answer changes, in a few words", "choices": ["two to four short answers to tap"], "pick": 0, "because": "why you would take that one, from what they said"}}]}}
At most {MAX_ASK} questions, the one that changes the most first; none when it is clear enough to start. For money, how much there is and how much may be lost come first. Never ask what you could find out, a
name or a detail that can wait, whether to start, where they live, or what they already said. because is one sentence, twenty words at most. pick is -1 when only they can know, and because then says what each answer would change.""")


def read_clear(reply: str) -> dict | None:
    d = _obj(reply)
    if d is None:
        return None
    ask = []
    for x in _many(d.get("ask")):
        if not isinstance(x, dict) or not gm._plain(x.get("q"), 200):
            continue
        ch = list(dict.fromkeys(gm._plain(c, 60) for c in _many(x.get("choices")) if isinstance(c, (str, int, float)) and gm._plain(c, 60)))[:4]
        k = x.get("pick")
        ask.append({"q": gm._plain(x["q"], 200), "why": gm._plain(x.get("why"), 160), "choices": ch,
                    "pick": k if isinstance(k, int) and not isinstance(k, bool) and 0 <= k < len(ch) else -1, "because": gm._plain(x.get("because"), 420)})
    return {"open": d.get("open") is True, "ask": ask[:MAX_ASK]}


def ways_prompt(said: str, start: str, due: str, answers, web: bool = False, now: float | None = None, cfg: dict | None = None) -> str:
    return (f"Today is {gm.today(now)}. {where(cfg)}\n" + said_so_far(said, start, due, answers) + f"""

Find ways to get there that suit THEM, from what they said. Answer:
{{"ways": [{{"title": "the way, in a few words", "how": "what would happen, in one or two plain sentences", "needs": "what it takes from them: money, hours, skills", "could": "what it could bring, honestly, and by when", "risk": "what can go wrong or be lost"}}],
 "pick": 0, "because": "why you would take that one for them", "honest": "one sentence if the finish or the date is out of reach whichever way, else \\"\\""}}
Two to {MAX_WAYS} ways, really different from each other, the plain and boring one among them when it is good. """
            + ("Look up what has to be right, such as rates and rules, and use today's. " if web else "Say a number only when it is common knowledge, and call it rough. ")
            + "Each field is one short sentence, twenty words at most. Promise nothing. For money, health or the law keep to widely accepted practice, and say in risk what can be lost.")


def read_ways(reply: str) -> dict | None:
    d = _obj(reply)
    rows = [{k: gm._plain(x.get(k), n) for k, n in (("title", 80), ("how", 420), ("needs", 340), ("could", 340), ("risk", 340))}
            for x in _many((d or {}).get("ways")) if isinstance(x, dict)]
    rows = [r for r in rows if r["title"] and r["how"]][:MAX_WAYS]
    if len(rows) < 2:
        return None
    k = d.get("pick")
    return {"ways": rows, "pick": k if isinstance(k, int) and not isinstance(k, bool) and 0 <= k < len(rows) else 0,
            "because": gm._plain(d.get("because"), 420), "honest": gm._plain(d.get("honest"), 420)}
