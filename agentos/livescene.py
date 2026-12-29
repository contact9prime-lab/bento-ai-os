"""A live scene: one real thing, laid out as an object with its facts on it. The new Stage's data.

`mission()` reads a mission that works by itself (pursuit.py) and says what stands where: the goal in the
middle with its number, the steps it took on a dial of time, what it believes, what it studied, its limits,
its lessons and whatever waits for the person. Design: docs/design/missions-that-work-by-themselves.md,
Part B; story: docs/stage.md. big.py gives these facts to whoever draws its picture, and
`bento stage live` prints them.

Five rules:
- **It reads and never writes**, and keeps nothing. Everything here is in a record already, so the object
  and the mission's own page can't disagree.
- **Every fact says how sure it is** (`SURE`), where it came from and how old it is. A number nobody has
  is `unknown` in words. Nothing is filled in to make the picture fuller.
- **Every level of drawing gets the same scene.** What a machine can afford changes the look, never a fact.
- **What needs the person comes first** (`attention`, in order), and the page lights it first.
- **A decision opens to what it knew, dropped, expected and got.** "Knew" is what it had written down by the
  moment it chose, read from its log, never what it knows today.

Standard library only, no HTTP. Faces: GUI, phone and SUI draw it; TUI is `text()`."""
from __future__ import annotations

import datetime as dt
import time

#: How sure a fact is, with the word every face prints beside it.
SURE = {"measured": "Measured", "told": "From you", "estimated": "Estimated", "guessed": "Guess", "unknown": "Not known"}
#: The groups a mission's object is made of, in the order they're listed, each with what it says when empty.
GROUPS = (("ask", "Waiting for you", "Nothing waits for you."),
          ("goal", "The goal", ""),
          ("step", "What it did", "No step yet."),
          ("next", "What's next", "Nothing chosen yet."),
          ("belief", "What it believes", "Nothing yet. It writes down what it thinks once it has studied."),
          ("lesson", "What it learned", "No lesson yet. A guess becomes one only when results back it."),
          ("study", "What it studied", "It hasn't studied anything yet."),
          ("limit", "Its limits", ""))
MAX_STEPS = 24          # the newest ones stand on the dial; the rest are counted, never dropped in silence
MAX_STUDY = 12
KNEW = 4


def _pm():
    from . import pursuit
    return pursuit


def fact(label: str, value: str = "", sure: str = "measured", limit: str = "", trend: str = "", source: str = "", age: str = "",
         n: float | None = None, of: float | None = None) -> dict:
    """One thing known about a part. With no value it is not known, whatever was asked for."""
    value = str(value if value is not None else "").strip()
    if not value:
        value, sure = "Not known", "unknown"
    return {"label": label, "value": value, "sure": sure if sure in SURE else "unknown", "limit": limit, "trend": trend,
            "source": source, "age": age, "n": n, "of": of}


def part(pid: str, group: str, name: str, state: str = "", facts: list | None = None, words: list | None = None, alert: str = "", **more) -> dict:
    return {"id": pid, "group": group, "name": name, "state": state, "alert": alert, "facts": facts or [], "words": [w for w in words or [] if w], **more}


def _day(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {d:%B}" + ("" if d.year == dt.date.today().year else f" {d.year}")


def _end(iso: str) -> float:
    try:
        return dt.datetime.combine(dt.date.fromisoformat(iso) + dt.timedelta(days=1), dt.time()).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _trend(pts: list[dict], now: float) -> str:
    """The last time the number moved, and by how much."""
    for a, b in zip(reversed(pts[:-1]), reversed(pts[1:])):
        if b["n"] != a["n"]:
            pm = _pm()
            d = b["n"] - a["n"]
            return f"{'up' if d > 0 else 'down'} {pm.num_words(abs(d))}, {pm.ago_words(b['at'], now)}"
    return "no change since it was first counted" if len(pts) > 1 else ""


def _goal(p: dict, v: dict, pts: list[dict], now: float) -> dict:
    pm = _pm()
    st, u = v["standing"], f" {p['unit']}" if p["unit"] else ""
    src = p["now_src"] or p["measure"]
    fs = [fact("Now", pm.num_words(p["now_n"]) + ("" if p["to_n"] is not None else u) if p["now_n"] is not None else "", "measured",
               limit=f"of {pm.num_words(p['to_n'])}{u}" if p["to_n"] is not None else "", trend=_trend(pts, now),
               source=src if p["now_n"] is not None else "Nobody has counted it yet", age=v["now_ago"], n=p["now_n"], of=p["to_n"])]
    if st["low"] is not None:
        lo, hi = pm.num_words(round(st["low"], 1)), pm.num_words(round(st["high"], 1))
        fs.append(fact("Expected by today", (lo if lo == hi else f"{lo} to {hi}") + u, "estimated", source="An even pace from the start to the date"))
    if st["pace"] is not None and p["due"]:
        fs.append(fact(f"By {_day(p['due'])}, at this pace", pm.num_words(round(st["pace"], 1)) + u, "estimated", source="The pace so far, carried on"))
    left = max(0, int((_end(p["due"]) - now) // 86400)) if p["due"] else 0
    fs.append(fact("By", _day(p["due"]) if p["due"] else "", "told" if p["due"] else "unknown", trend=f"{left} days left" if p["due"] and v["state"] == "active" else "",
                   source="The goal" if p["due"] else "No date was set"))
    behind = st["state"] in ("behind", "out of reach at this pace") or bool(v["reach"])
    return part("goal", "goal", p["title"], st["state"], fs,
                [v["say"], f"Reached when: {p['target']}" if p["target"] else "", f"How it goes about it: {p['approach']}" if p["approach"] else "", v["reach"]],
                "warn" if behind else "",
                dial={"frac": st["frac"], "from": p["from_n"], "to": p["to_n"], "now": p["now_n"], "low": st["low"], "high": st["high"], "start": p["created_at"], "end": _end(p["due"]),
                      "at": now, "points": [{"at": x["at"], "n": x["n"]} for x in pts][-120:], "band": v["course"], "paper": bool(p["paper"])})


def _knew(store, p: dict, at: float) -> list[str]:
    """What it had written down by then: its newest guesses and what the person had told it."""
    out = []
    for x in _pm().log(store, p["id"], 400):
        if x["at"] <= at and x["kind"] in ("belief", "you") and x["text"] not in out:
            out.append(x["text"])
        if len(out) >= KNEW:
            break
    return out


_STATE = {"judged": "", "judging": "Done, not judged yet", "doing": "Being done now", "waiting": "Waiting", "failed": "Didn't work",
          "cut": "Cut off when Bento stopped", "skipped": "Stopped", "planned": "Planned"}
_HIT = {"inside": "As expected", "above": "Better than expected", "below": "Less than expected", "unclear": "Can't be told"}


def _step(store, p: dict, s: dict, cfg: dict | None, now: float, held: bool) -> dict:
    pm = _pm()
    e, vd = s["expect"], s["verdict"]
    if (e.get("what") or "").lower() == (e.get("unit") or "").lower():
        e = {**e, "what": ""}                                # "new students, 2 to 4 new students" says it twice
    u = f" {e['unit']}" if e.get("unit") else ""
    hit = vd.get("hit") or ""
    one = u[:-1] if s["actual"] == 1 and u.endswith("s") and not u.endswith("ss") else u
    exp = pm.expect_words({**e, "what": "" if e.get("low") is not None or e.get("high") is not None else e.get("what")})
    fs = [fact("Expected", exp, "guessed", source="Written before it started", age=pm.ago_words(s["started_at"], now), n=e.get("low"), of=e.get("high"))]
    if s["state"] == "judged":
        fs.insert(0, fact("Happened", pm.num_words(s["actual"]) + one if s["actual"] is not None else vd.get("words", ""), "measured" if s["actual"] is not None else "estimated",
                          trend=_HIT.get(hit, ""), source=vd.get("source") or "", age=pm.ago_words(s["ended_at"] or s["started_at"], now), n=s["actual"]))
    state = "held" if held else s["state"] if s["state"] != "judged" else hit or "unclear"
    opts = s["options"]
    mine = next((o for o in opts if o.get("picked")), None)
    return part("step:" + s["id"], "step", s["title"], state, fs,
                [("Ready, and waiting for your yes." if held else _STATE.get(s["state"], "")) or vd.get("words", "")],
                "you" if held else "warn" if s["state"] in ("failed", "cut") else "",
                at=s["started_at"], when=pm.ago_words(s["started_at"], now), low=e.get("low"), high=e.get("high"), actual=s["actual"], unit=e.get("unit") or "", file=pm.file_of(cfg, s["file"]),
                xray={"why": s["why"], "knew": _knew(store, p, s["started_at"]), "score": mine.get("score") if mine else None,
                      "dropped": [{"title": o["title"], "why": o["why"], "score": o.get("score")} for o in opts if not o.get("picked")],
                      "expected": pm.expect_words(e), "happened": vd.get("words") or "", "fair": vd.get("fair") or "", "paper": bool(s["paper"])})


def _belief(b: dict, at: float, now: float) -> dict:
    """The person's words are theirs. One the results have tested is an estimate. The rest are guesses."""
    you = b["source"] == "you"
    sure = "told" if you else "estimated" if b["cases"] else "guessed"
    n = 0 if b["mark"] == "wrong" else 100 if you else b["sure"]
    f = fact("You said" if you else "How sure", {"wrong": "Not true"}.get(b["mark"], "True") if you else f"{b['sure']}%", sure,
             trend=f"{b['cases']} result{'s' if b['cases'] != 1 else ''} counted" if b["cases"] else "", source="You" if you else b["evidence"] or "Nothing behind it yet",
             age=_pm().ago_words(at, now), n=n, of=100)
    return part("belief:" + b["id"], "belief", b["text"], "wrong" if b["mark"] == "wrong" else "you" if you else b["source"], [f],
                [b["words"], f"It would be wrong if: {b['wrong_if']}" if b["wrong_if"] else ""], "warn" if b["doubt"] else "", belief=b["id"])


def mission(store, p: dict, cfg: dict | None = None, now: float | None = None, live: dict | None = None) -> dict:
    """The whole object for one mission that works by itself."""
    pm = _pm()
    from . import pursuitsteer
    now = time.time() if now is None else now
    v = pm.view(store, p, cfg, now, full=True, live=live)
    pts, ss = pm.points(store, p["id"]), pm.steps(store, p["id"], 400)
    total = len(ss)
    parts = [_goal(p, v, pts, now)]
    for s in reversed(ss[:MAX_STEPS]):
        if s["state"] != "planned":
            parts.append(_step(store, p, s, cfg, now, pm.held_back(store, s["id"])))
    if v["next"]:
        nx = v["next"]
        parts.append(part("next", "next", nx["title"], "yours" if nx["yours"] else "planned",
                          [fact("When", pm.when_words(nx["at"], now) if nx["at"] else "When this is done" if v["doing"].get("run_id") else "Once you answer", "told" if nx["yours"] else "estimated",
                                source="You chose it" if nx["yours"] else "Its own plan")], [nx["sub"]], at=nx["at"]))
    held = pm.beliefs(store, p["id"])
    for b in held:
        x = _belief(pursuitsteer.belief_view(b), b["at"], now)
        parts.append(x if b["source"] != "learned" else {**x, "group": "lesson"})
    qs = v["study"]["questions"]
    for q in qs[:MAX_STUDY]:
        got = {"done": "Answered", "none": "Couldn't be found out", "doing": "Finding out", "todo": "To come"}[q["state"]]
        parts.append(part(f"study:{q['id']}", "study", q["q"], q["state"], [fact("Answer", got if q["state"] == "done" else "", "estimated", source=q["where"] if q["state"] == "done" else got)],
                          [q["answer"], f"It asked because: {q['why']}" if q["why"] else ""]))
    lim, used = p["limits"], v["used"]
    for k, name, have, u in (("looks", "Looks today", lim["looks_day"], ""), ("sends", "Posts and messages today", lim["sends_day"], ""), ("tokens", "AI tokens today", lim["tokens_day"], "")):
        full = bool(have) and used[k] >= have
        parts.append(part("limit:" + k, "limit", name, "full" if full else "", [fact("Used", f"{used[k]:,}{u}", "measured", limit=f"of {have:,}{u}" if have or k == "sends" else "no daily limit", source="Counted by Bento", age="today", n=used[k], of=have)],
                          ["Only you can change it."], "warn" if full else ""))
    for a in v["allows"]:
        parts.append(part("limit:" + a["id"], "limit", a["title"], "", [fact("Used", a["today"], "measured", source="Counted by Bento", age="today")], [a["words"]]))
    f = v["floor"] or {}
    if f.get("words"):
        parts.append(part("limit:floor", "limit", "Where money stops", "", [fact("Stops at", f"{pm.num_words(f.get('low'))}", "told", source=f["words"])], []))
    for a in v["waiting"]:
        parts.append(part("ask:" + a["id"], "ask", a["title"], a["kind"], [fact("Asked", a["ago"], "measured", source="It waits until you answer")], [a["sub"]], "you", ask=a))
    doing = v["doing"] or {}
    order = {"you": 0, "warn": 1}
    attention = [x["id"] for x in sorted((x for x in parts if x["alert"]), key=lambda x: order.get(x["alert"], 2))]
    n = {g: sum(x["group"] == g for x in parts) for g, _, _ in GROUPS}
    n["step"] = total
    return {"format": "bento-live/1", "kind": "mission", "id": p["id"], "title": p["title"], "sub": " · ".join(x for x in (v["company"], f"by {_day(p['due'])}" if p["due"] else "") if x),
            "say": v["say"], "state": p["state"], "paper": bool(p["paper"]), "at": now, "parts": parts, "attention": attention,
            "groups": [{"id": g, "label": lb, "n": n[g], "empty": "" if n[g] else e} for g, lb, e in GROUPS],
            "doing": {"title": doing.get("title") or "", "sub": doing.get("sub") or "", "busy": bool(doing.get("run_id") or live),
                      "who": sorted({x["who"] for x in v["live"] if x["going"]})[:6], "step": f"step:{doing['id']}" if doing.get("id") else ""},
            "more": max(0, total - MAX_STEPS)}


def fact_words(f: dict) -> str:
    """One fact in a line, the way every face says it: value, limit, trend, how sure, source, age."""
    head = " ".join(x for x in (f["value"], f["limit"]) if x)
    tail = " · ".join(x for x in (f["trend"], SURE[f["sure"]] if f["sure"] != "unknown" else "", f["source"], f["age"]) if x)
    return f"{f['label']}: {head}" + (f"  ({tail})" if tail else "")


def text(sc: dict) -> str:
    """The same object in words, for a machine with no screen."""
    out = [sc["title"] + (f" ({sc['sub']})" if sc["sub"] else ""), sc["say"]]
    if sc["doing"]["title"]:
        out.append(f"Now: {sc['doing']['title']}" + (f". {sc['doing']['sub']}" if sc["doing"]["sub"] else ""))
    by: dict[str, list] = {}
    for x in sc["parts"]:
        by.setdefault(x["group"], []).append(x)
    for g in sc["groups"]:
        if not by.get(g["id"]) and not g["empty"]:
            continue
        out += ["", g["label"] + (f" ({g['n']})" if g["n"] > 1 else "")]
        if g["empty"]:
            out.append("  " + g["empty"])
        for x in by.get(g["id"], []):
            out.append(f"  {'!' if x['alert'] else '-'} {x['name']}" + (f"  [{x['when']}]" if x.get("when") else ""))
            out += ["      " + fact_words(f) for f in x["facts"]]
            r = x.get("xray") or {}
            out += [f"      Why: {r['why']}"] if r.get("why") else []
            out += [f"      Not chosen: {o['title']}. {o['why']}" for o in r.get("dropped", [])]
            out += [f"      What happened: {r['happened']} {r['fair']}".rstrip()] if r.get("happened") else []
    if sc["more"]:
        out.append(f"\n{sc['more']} earlier steps are on its page.")
    return "\n".join(out)
