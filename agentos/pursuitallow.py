"""A yes given in advance: what a mission may do by itself, up to amounts plain code checks.

Everything a mission would send, spend or change outside this computer is kept as an exact call and waits
for the person (pursuit.hold). A standing yes is made FROM one of those calls, by the person, on its card:

- it names one tool, and which of its parts must stay the same (the account, the side, the share), which may
  change (the words of a post) and which is the amount;
- it has a ceiling for one, for a day, for how many a day, and in all when they want one;
- a call with a part nobody has seen, a kept part that differs, or an amount that can't be read is not
  covered, and asks as before.

Nothing here is a second way out. A covered call is kept like any other, marked as answered by the standing
yes, and carried out by the same code that carries out a yes on a card: through the whole gate, where a deny,
the ethics check and the tools that are asked every time still decide. The amounts are reserved as the call is
kept, so two at once can't both fit under one ceiling. No agent tool makes, widens or reads one of these.

On paper: a mission with money in it starts by practising. Its orders are written down, with their amount, and
not sent; everything counted meanwhile is marked as paper and is never mixed with real numbers.
"""
from __future__ import annotations

import json
import re
import secrets
import time

from . import pursuit as pm
from .pursuit import PursuitError, num, num_words, plain

#: The kinds a standing yes can cover. A device in the room and mail are asked every time, as everywhere in Bento.
KINDS = ("money", "post", "message", "outside")
MAX_FIELDS = 40
MAX_ALLOWS = 12
#: A balance older than this is read again before money moves.
FLOOR_FRESH_S = 5 * 60
#: Counted against a ceiling: on its way, gone, or nobody knows.
SPENT = "('approved','started','done','unsure')"

_ONE = re.compile(r"(^|[._])(amount|notional|total|cost|budget|spend|credits?|value|order_value|bid)$", re.I)
_QTY = re.compile(r"(^|[._])(quantity|qty|shares|units|volume)$", re.I)
_PRICE = re.compile(r"(^|[._])(price|limit_price|rate|unit_price)$", re.I)
_WORDS = re.compile(r"(^|[._])(text|content|message|body|caption|title|description|notes?|prompt|media|image|video|url|link|tags?|hashtags|subject)$", re.I)


def fields(args: dict) -> list[dict]:
    """A call's parts, one level per dot: {name, value, type: number|word|text}. A list of plain things is one part."""
    out: list[dict] = []

    def walk(name, v, depth):
        if len(out) > MAX_FIELDS:
            return
        if isinstance(v, dict) and v and depth < 4:
            for k in sorted(v, key=str):
                walk(f"{name}.{k}" if name else str(k), v[k], depth + 1)
        elif isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v) and depth < 4:
            for i, x in enumerate(v):
                walk(f"{name}.{i}", x, depth + 1)
        elif v is not None and v != "":
            flat = v if isinstance(v, (str, int, float, bool)) else json.dumps(v, sort_keys=True, default=str)
            n = None if isinstance(flat, bool) else _strict(flat)
            words = isinstance(flat, str) and (len(flat) > 60 or "\n" in flat or bool(_WORDS.search(name)))
            out.append({"name": name, "value": flat, "type": "number" if n is not None and not words else "text" if words else "word"})
    walk("", {k: v for k, v in (args or {}).items() if not str(k).startswith("_")}, 0)
    return out


def unclear(args: dict) -> str:
    """Why a call's parts can't be told apart, or ''. A key with a dot in it has the name of a part inside another one
    ({"order": {"quantity": 9999}, "order.quantity": 2}), so the amount Bento checked wasn't the amount that was sent."""
    def dotted(v, depth=0):
        if depth > 12:
            return True
        if isinstance(v, dict):
            return any("." in str(k) or dotted(x, depth + 1) for k, x in v.items())
        return isinstance(v, list) and any(dotted(x, depth + 1) for x in v)
    fs = [f["name"] for f in fields(args)]
    if dotted({k: v for k, v in (args or {}).items() if not str(k).startswith("_")}) or len(set(fs)) != len(fs):
        return "two of its parts have the same name"
    return "it has too many parts to check" if len(fs) > MAX_FIELDS else ""


def _strict(v) -> float | None:
    """A number that is only a number: "12.5", never "12 shares" or "1e400"."""
    if isinstance(v, bool):
        return None
    if isinstance(v, str) and not re.fullmatch(r"\s*-?\d{1,15}(\.\d{1,8})?\s*", v):
        return None
    return num(v)


def suggest(tool: str, args: dict, risk: str) -> dict:
    """What the card starts with. The person changes any of it."""
    fs = fields(args)
    ns = [f["name"] for f in fs if f["type"] == "number"]
    one = [n for n in ns if _ONE.search(n)][:1]
    two = [n for n in ns if _QTY.search(n)][:1] + [n for n in ns if _PRICE.search(n)][:1]
    amount = one or (two if len(two) == 2 else [])
    change = [f["name"] for f in fs if f["type"] == "text"]
    a = amount_of(args, amount)
    return {"fields": fs, "amount": amount, "change": change, "now": a, "money": risk == "money"}


def amount_of(args: dict, names: list[str]) -> float | None:
    """The amount a call carries: one number, or two multiplied. None when any part of it can't be read."""
    if not names:
        return None
    by = {f["name"]: f["value"] for f in fields(args)}
    n = 1.0
    for name in names[:2]:
        v = _strict(by.get(name)) if name in by else None
        if v is None or v <= 0:
            return None
        n *= v
    return round(n, 6)


def can(tool: str, risk: str) -> bool:
    """Whether a standing yes may exist for this at all: never for what Bento asks about every time."""
    from .tools import ALWAYS_ASK
    return risk in KINDS and tool not in ALWAYS_ASK and tool not in ("mail_send", "device_set")


# ---- the person's --------------------------------------------------------------------------------

def _row(r) -> dict:
    d = dict(r)
    for k, v in (("names", []), ("keep", {}), ("change", []), ("amount", [])):
        d[k] = pm._j(d.get(k), v)
    return d


def listing(store, pid: str, on: bool = True) -> list[dict]:
    pm.ensure(store)
    return [_row(r) for r in store.db.execute("SELECT * FROM pursuit_allows WHERE pid=?" + (" AND state='on'" if on else "") + " ORDER BY at", (pid,))]


def make(store, aid: str, spec: dict, now: float | None = None) -> dict:
    """The person allows this kind of call from now on, from the card of one. Their yes to the one on
    the card is separate (pursuit.answer)."""
    now = time.time() if now is None else now
    a = pm.ask_get(store, aid)
    p = pm.get(store, a["pid"]) if a else None
    if not p or a["kind"] != "action" or not a["tool"]:
        raise PursuitError("that step is no longer here")
    if not can(a["tool"], a["risk"]):
        raise PursuitError("Bento asks about this every time, so it can't be allowed in advance")
    if len(listing(store, p["id"])) >= MAX_ALLOWS:
        raise PursuitError(f"it has {MAX_ALLOWS} of these already; switch one off first")
    spec = spec if isinstance(spec, dict) else {}
    fs = {f["name"]: f for f in fields(a["args"])}
    if unclear(a["args"]):
        raise PursuitError(f"{unclear(a['args'])}, so it can't be allowed in advance")
    amount = [n for n in spec.get("amount") or [] if n in fs][:2]
    change = [n for n in spec.get("change") or [] if n in fs and n not in amount]
    each, day, total = (num(spec.get(k)) for k in ("each", "day", "total"))
    times = pm._whole(spec.get("times"), 1, 200, 3)
    if a["risk"] == "money" or amount:
        if not amount or amount_of(a["args"], amount) is None:
            raise PursuitError("choose the part that says what it costs. Without one Bento can't check it, so it asks each time")
        if not each or each <= 0:
            raise PursuitError("say the most one may cost")
        day = day if day and day > 0 else each
        if day < each:
            raise PursuitError("the most for a day can't be less than the most for one")
        if total is not None and total < each:
            raise PursuitError("the most in all can't be less than the most for one")
    else:
        each = day = total = None
    row = {"id": secrets.token_hex(4), "pid": p["id"], "tool": a["tool"], "risk": a["risk"], "label": plain(a["title"], 120), "names": json.dumps(sorted(fs)),
           "keep": json.dumps({n: f["value"] for n, f in fs.items() if n not in amount and n not in change}), "change": json.dumps(change), "amount": json.dumps(amount),
           "each_max": each, "day_max": day, "total_max": total, "times_day": times, "unit": plain(spec.get("unit"), 12), "state": "on", "at": now}
    store.db.execute(f"INSERT INTO pursuit_allows ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))
    store.db.commit()
    got = next(x for x in listing(store, p["id"]) if x["id"] == row["id"])
    pm.note(store, p["id"], "you", "You allowed it without asking: " + words(got) + ".", now, data={"allow": row["id"]})
    return got


def off(store, pid: str, lid: str, why: str = "", now: float | None = None) -> bool:
    now = time.time() if now is None else now
    a = next((x for x in listing(store, pid) if x["id"] == lid), None)
    if not a:
        return False
    store.db.execute("UPDATE pursuit_allows SET state='off', why=? WHERE id=?", (plain(why, 200), lid))
    store.db.commit()
    pm.note(store, pid, "limit" if why else "you", (f"{why} It asks again before: {a['label']}." if why else f"You took back: {a['label']}. It asks first again."), now)
    return True


def used(store, lid: str, since: float = 0) -> tuple[float, int]:
    r = store.db.execute(f"SELECT COALESCE(SUM(amount),0) s, COUNT(*) c FROM pursuit_asks WHERE (allow_id=? OR under=?) AND at>=? AND state IN {SPENT}", (lid, lid, since)).fetchone()
    return float(r["s"]), int(r["c"])


def money(n: float, unit: str) -> str:
    return f"{unit}{num_words(n)}" if unit and len(unit) <= 2 else f"{num_words(n)} {unit}".strip()


def words(a: dict) -> str:
    """One of these in a sentence, the same on every face and in the record."""
    keep = " and ".join(f"{n.rsplit('.', 1)[-1].replace('_', ' ')} {plain(v, 40)}" for n, v in list(a["keep"].items())[:4])
    head = pm.tool_words(a["tool"])
    caps = ([f"up to {money(a['each_max'], a['unit'])} each", f"{money(a['day_max'], a['unit'])} a day"] if a["each_max"] else []) + [f"{a['times_day']} a day" if not a["each_max"] else f"{a['times_day']} times a day"]
    if a["total_max"]:
        caps.append(f"{money(a['total_max'], a['unit'])} in all")
    return head + (f", only with {keep}" if keep else "") + ", " + ", ".join(caps)


def view(store, p: dict, now: float) -> list[dict]:
    out = []
    for a in listing(store, p["id"]):
        s, c = used(store, a["id"], pm._midnight(now))
        t = used(store, a["id"])[0]
        today = (f"{money(s, a['unit'])} of {money(a['day_max'], a['unit'])} used today" if a["each_max"] else f"{c} of {a['times_day']} used today")
        out.append({"id": a["id"], "title": pm.tool_words(a["tool"]), "words": words(a), "today": today + (f", {money(t, a['unit'])} of {money(a['total_max'], a['unit'])} in all" if a["total_max"] else ""),
                    "frac": min(1.0, s / a["day_max"]) if a["day_max"] else min(1.0, c / a["times_day"]), "risk": a["risk"]})
    return out


# ---- the check -----------------------------------------------------------------------------------

def count_it(store, a: dict) -> None:
    """A step of an allowed kind that the person said yes to on its card counts towards that kind's limits too:
    the one they allowed it from, and one that was over and that they let through."""
    fs = {f["name"]: f["value"] for f in fields(a["args"])}
    for x in listing(store, a["pid"]):
        if x["tool"] == a["tool"] and not set(fs) - set(x["names"]) and all(str(fs.get(n, "")) == str(v) for n, v in x["keep"].items()):
            store.db.execute("UPDATE pursuit_asks SET under=?, amount=? WHERE id=? AND allow_id=''", (x["id"], amount_of(a["args"], x["amount"]) if x["amount"] else None, a["id"]))
            return


def covers(store, p: dict, tool: str, args: dict, risk: str, now: float) -> tuple[dict | None, str, float | None]:
    """The standing yes that covers this exact call, or why none does ('' when there is none for it)."""
    why = ""
    fs, mixed = {f["name"]: f["value"] for f in fields(args)}, unclear(args)
    for a in listing(store, p["id"]):
        if a["tool"] != tool or not can(tool, risk):
            continue
        if mixed:
            return None, mixed, None
        new = sorted(set(fs) - set(a["names"]))
        if new:
            why = f"it has a part you haven't seen: {new[0].replace('_', ' ')}"
            continue
        diff = next((n for n, v in a["keep"].items() if str(fs.get(n, "")) != str(v)), None)
        if diff:
            why = f"{diff.rsplit('.', 1)[-1].replace('_', ' ')} is {plain(fs.get(diff, 'missing'), 40)}, and you allowed {plain(a['keep'][diff], 40)}"
            continue
        n = None
        if a["amount"]:
            n = amount_of(args, a["amount"])
            if n is None:
                why = "Bento can't read what it costs"
                continue
            if n > a["each_max"] + 1e-9:
                why = f"it is {money(n, a['unit'])}, over your {money(a['each_max'], a['unit'])} for one"
                continue
        s, c = used(store, a["id"], pm._midnight(now))
        if c >= a["times_day"]:
            why = f"it has done this {c} times today, and that is your limit"
            continue
        if n is not None and s + n > a["day_max"] + 1e-9:
            why = f"with today's {money(s, a['unit'])} it would pass your {money(a['day_max'], a['unit'])} a day"
            continue
        if n is not None and a["total_max"] and used(store, a["id"])[0] + n > a["total_max"] + 1e-9:
            why = f"it would pass your {money(a['total_max'], a['unit'])} in all"
            continue
        return a, "", n
    return None, why, None


# ---- a floor: money stops when a balance falls to it ---------------------------------------------

def set_floor(store, pid: str, read: str, path: str, low, now: float | None = None) -> dict:
    """The person says which reading is their balance and where money stops. '' takes it away."""
    now = time.time() if now is None else now
    p = pm.get(store, pid)
    if not p:
        raise PursuitError("that mission is no longer here")
    if not read:
        pm._set(store, pid, floor="{}")
        pm.note(store, pid, "you", "You took the stop on its balance away.", now)
        return {}
    from . import pursuitwatch as pw
    r = pw.read_get(store, pid, read)
    n = num(low)
    if not r or path not in r["numbers"]:
        raise PursuitError("choose a number it has read")
    if n is None:
        raise PursuitError("say where it stops")
    if r["numbers"][path] <= n:
        raise PursuitError(f"{pw.read_words(r, path)} is {num_words(r['numbers'][path])} already, so nothing could be spent. Is that the right number?")
    f = {"read": read, "path": path, "low": n, "words": pw.read_words(r, path)}
    pm._set(store, pid, floor=json.dumps(f))
    pm.note(store, pid, "you", f"You set a stop: nothing is spent once {f['words']} is {num_words(n)} or less.", now)
    return f


async def floor_ok(store, p: dict, read, now: float) -> str:
    """'' when money may move. Otherwise why not. At or under the floor every money yes is taken back.
    `read(row) -> (numbers, why)` reads the balance again, through the gate."""
    f = p.get("floor") or {}
    if not f:
        return ""
    from . import pursuitwatch as pw
    r = pw.read_get(store, p["id"], f["read"])
    if not r:
        return "Bento can't read your balance any more"
    n = r["numbers"].get(f["path"])
    if now - r["at"] > FLOOR_FRESH_S or n is None:
        got, why = await read(r)
        n = (got or {}).get(f["path"])
        if n is None:
            return "Bento couldn't read your balance first" + (f" ({plain(why, 120)})" if why else "")
        pw.read_set(store, r["id"], got, now)
    if n > f["low"]:
        return ""
    for a in listing(store, p["id"]):
        if a["risk"] == "money":
            off(store, p["id"], a["id"], f"{f['words'][:1].upper() + f['words'][1:]} is {num_words(n)}, at your stop of {num_words(f['low'])}.", now)
    return f"{f['words']} is {num_words(n)}, at your stop of {num_words(f['low'])}"


# ---- on paper -------------------------------------------------------------------------------------

ON_PAPER = "[on paper]"


def on_paper(store, p: dict, tool: str, args: dict, what: str, who: tuple, step_id: str, now: float) -> str:
    """Written down, not sent. Never waits for anybody, because nothing leaves."""
    args = {k: v for k, v in (args or {}).items() if not str(k).startswith("_")}
    n = amount_of(args, suggest(tool, args, "money")["amount"])
    store.db.execute("INSERT INTO pursuit_asks (id,pid,step_id,kind,title,risk,tool,args,who_kind,who_id,state,answer,amount,at,answered_at) VALUES (?,?,?,'action',?,'money',?,?,?,?,'paper','On paper',?,?,?)",
                     (secrets.token_hex(5), p["id"], step_id, plain(what, 200), tool, json.dumps(args, sort_keys=True, default=str), who[0], who[1], n, now, now))
    if step_id:
        store.db.execute("UPDATE pursuit_steps SET paper=1 WHERE id=?", (step_id,))
    store.db.commit()
    pm.note(store, p["id"], "result", f"On paper: {plain(what, 160)}." + (f" {num_words(n)}." if n is not None else "") + " Nothing was sent.", now, step_id)
    return (f"{ON_PAPER} Written down and NOT sent: this mission practises first. Treat it as done at the price you just read, keep the practice positions and what "
            "they are worth in a file in the mission's folder, take real prices for them, and say that these are practice results.")


def set_paper(store, pid: str, on: bool, now: float | None = None) -> dict:
    """The person moves it off paper, or back. Numbers from one are never carried into the other."""
    now = time.time() if now is None else now
    p = pm.get(store, pid)
    if not p:
        raise PursuitError("that mission is no longer here")
    if bool(p["paper"]) == bool(on):
        return p
    last = store.db.execute("SELECT n, at, src FROM pursuit_points WHERE pid=? AND paper=? ORDER BY at DESC LIMIT 1", (pid, int(on))).fetchone()
    pm._set(store, pid, paper=int(on), now_n=last["n"] if last else p["from_n"], now_at=last["at"] if last else now, now_src=last["src"] if last else "you")
    for a in pm.asks(store, pid):
        if a["kind"] == "real":
            store.db.execute("UPDATE pursuit_asks SET state='answered', answered_at=? WHERE id=?", (now, a["id"]))
            store.db.commit()
            pm._unfile(store, a["id"])
    pm.note(store, pid, "you", "You moved it back to paper. Nothing is spent." if on else "You said to use real money. Each order asks you until you allow a kind. Practice results stay marked as practice.", now)
    pm.wake(store, pid, "You moved it to paper" if on else "You said to use real money", now)
    return pm.get(store, pid)


def ask_real(store, p: dict, now: float) -> None:
    """Off paper is the person's to say, once in a week at most when they said no."""
    r = store.db.execute("SELECT state, at, answered_at FROM pursuit_asks WHERE pid=? AND kind='real' ORDER BY at DESC LIMIT 1", (p["id"],)).fetchone()
    if r and (r["state"] == "waiting" or now - (r["answered_at"] or r["at"]) < 7 * 86400):
        return
    where = f" Practice stands at {num_words(p['now_n'])} {p['unit']}".rstrip() + "." if p["now_n"] is not None else ""
    pm.add_ask(store, p["id"], "real", "Start using real money?", f"It has practised: {paper_words(store, p['id'])}{where} Each real order asks you first, until you allow a kind. "
               "Practice doesn't show what a real order costs you or what a falling price feels like.", now=now)


def paper_words(store, pid: str) -> str:
    r = store.db.execute("SELECT COUNT(*) c, SUM(amount) s FROM pursuit_asks WHERE pid=? AND state='paper'", (pid,)).fetchone()
    return f"{r['c']} order{'s' if r['c'] != 1 else ''} on paper so far." if r["c"] else "No order on paper yet."


def text(store, p: dict, now: float) -> str:
    """For the thinking: what it may do by itself, and whether money is real."""
    out = []
    if p["paper"]:
        out.append("MONEY IS ON PAPER: an order its agents place is written down and not sent, so practise freely with real prices. The service's own balance can't move meanwhile. "
                   "Count the number as what the written-down orders are worth now at the service's prices, plus what they left over; a step that works it out says how. Don't ask the person "
                   "whether to count it so, and don't call the goal out of reach because nothing is sent. " + paper_words(store, p["id"]))
        rows = store.db.execute("SELECT title, at FROM pursuit_asks WHERE pid=? AND state='paper' ORDER BY at DESC LIMIT 20", (p["id"],)).fetchall()
        if rows:
            out.append("Orders on paper, newest first:\n" + "\n".join(f"- {pm.ago_words(r['at'], now)}: {r['title']}" for r in rows))
    rows = view(store, p, now)
    if rows:
        out.append("THE PERSON ALLOWS THESE WITHOUT ASKING, inside these amounts (anything else that sends, posts or spends asks them first):\n" + "\n".join(f"- {r['words']}. {r['today']}." for r in rows))
    f = p.get("floor") or {}
    if f:
        out.append(f"Money stops when {f['words']} is {num_words(f['low'])} or less.")
    return "\n".join(out)


def near(store, ask: dict, now: float) -> None:
    """Said once a day when a ceiling is close, so the first "it asks again" isn't a surprise."""
    a = next((x for x in listing(store, ask["pid"]) if x["id"] == ask["allow_id"]), None)
    if not a:
        return
    s, c = used(store, a["id"], pm._midnight(now))
    if (s >= 0.8 * a["day_max"] if a["day_max"] else c >= a["times_day"]) and not any(
            x["data"].get("near") == a["id"] for x in pm.log(store, ask["pid"], 60, "limit", pm._midnight(now))):
        pm.note(store, ask["pid"], "limit", f"Close to today's limit: {view_words(a, s, c)}. Past it, it asks you.", now, data={"near": a["id"]})


def view_words(a: dict, s: float, c: int) -> str:
    return (f"{money(s, a['unit'])} of {money(a['day_max'], a['unit'])}" if a["day_max"] else f"{c} of {a['times_day']}") + f" ({pm.tool_words(a['tool'])})"
