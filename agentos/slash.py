"""/goals, /missions and /projects: what you have going, opened and worked from any chat.

Asked for as "include slash goals, slash missions, slash projects into the Telegram and WhatsApp, chat as well …
we should be able to see those things". The desktop had an app for each; a phone had news of them and no way to
look. One answer for every door: Telegram draws the buttons, WhatsApp numbers them, Chat shows a card and a
terminal prints it.

  /goals                 the list, with a number for each
  /goals 2               one of them: how it stands, what's next, what waits for you
  /goals 2 did           an action on it (each button is one of these)
  /goals new run 10 km   handed to your agent as your own message

Rules:
- **A button is a command** (`cmd`). Nothing is kept on a server for it, so an old message's buttons still work
  and each one is looked up again, in the account that asked.
- **It does only what the person's own buttons on the desktop do**, through the same functions. Turning a mission
  on is agreeing to what it may do, so that stays where all of it can be read.
- **The owner's.** Goals, missions and projects are one account's; anybody else let into a chat is told so.
- Plain words, short lines: it is read on a phone.

GUI and SUI: /api/slash from Chat (10i). TUI: `bento chat` and `bento go`. No agent tool: these are the person's keys."""
from __future__ import annotations

import asyncio
import contextlib
import re
import time

KINDS = {"goals": "goals", "goal": "goals", "missions": "missions", "mission": "missions", "projects": "projects", "project": "projects"}
MENU = (("/goals", "[number|name]", "what you're after: how each stands, what Bento thinks and today's step"),
        ("/missions", "[number|name]", "what is being done now, for your goals and on its own"),
        ("/projects", "[number|name]", "what you're making; carry one on from here"))
SHOWN = 8


def parse(text: str) -> tuple[str, str] | None:
    """('goals', '2 did') for "/goals@mybot 2 did", else None."""
    m = re.match(r"^/([a-z]+)(?:@\w+)?(?:\s+([\s\S]*))?$", str(text or "").strip(), re.I)
    kind = KINDS.get(m[1].lower()) if m else None
    return (kind, (m[2] or "").strip()) if kind else None


def _b(label: str, cmd: str) -> dict:
    return {"label": label[:40], "cmd": cmd}


def out(text: str, buttons=None, **more) -> dict:
    return {"text": text, "buttons": [b for b in buttons or [] if b], **more}


def _cut(t, n: int) -> str:
    from .goals import _plain
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else _plain(t, n)


def _pick(rows: list[dict], said: str, title=lambda r: r["title"]) -> tuple[dict | None, str]:
    """(the one they mean, the words after it). A number from the list, an id (#a1b2), or part of its name."""
    first, _, rest = said.partition(" ")
    if first.isdigit() and 1 <= int(first) <= len(rows):
        return rows[int(first) - 1], rest.strip()
    if first.startswith("#"):
        r = next((r for r in rows if str(r["id"]) == first[1:]), None)
        return r, rest.strip()
    low = said.lower()
    for r in sorted(rows, key=lambda r: -len(title(r))):              # the whole name, with an action after it
        t = title(r).lower()
        if low == t or low.startswith(t + " "):
            return r, said[len(t):].strip()
    hits = [r for r in rows if low and low in title(r).lower()]
    return (hits[0], "") if len(hits) == 1 else (None, "")


async def run(ctx, text: str, where: str = "chat") -> dict | None:
    """One command, answered. `ctx` has cfg, store, toolbox, send, broadcast (a phone bridge is one).
    None when it isn't one of these commands."""
    got = parse(text)
    if not got:
        return None
    kind, arg = got
    if re.match(r"(?i)^(new|start|add)\b", arg):
        rest = re.sub(r"(?i)^(new|start|add)\b[:\s]*", "", arg).strip()
        return _new(kind, rest)
    try:
        return await {"goals": _goals, "missions": _missions, "projects": _projects}[kind](ctx, arg, where)
    except ValueError as e:                                           # the modules' own refusals are sentences
        s = str(e)
        return out("✗ " + s[:1].upper() + s[1:] + ("" if s[-1:] in ".!?" else "."))


def _new(kind: str, rest: str) -> dict:
    ask = {"goals": ("What do you want to reach?", "/goals new run 10 km by June", "Set this up as a goal of mine: "),
           "missions": ("What should run by itself?", "/missions new check the paper prices every morning", "Set this up as a mission that runs by itself: "),
           "projects": ("What do you want to make?", "/projects new a page for my bakery", "Set this up as a project: ")}[kind]
    return out("", say=ask[2] + rest) if rest else out(f"{ask[0]} Write it after the command, like this:\n{ask[1]}")


# ---- goals ---------------------------------------------------------------------------------------

def _goal_line(v: dict) -> str:
    n = v.get("now") or {}
    w = (v.get("working") or {}).get("status")
    if w:                                                    # Bento works on it: what it is at beats what the plan says next
        return " · ".join(x for x in (v["progress_words"], v["standing"]["words"], v["left"]) if x) + f"\n   {w['title']}" + (f": {_cut(w['line'], 90)}" if w["line"] else "")
    return " · ".join(x for x in (v["progress_words"], v["standing"]["words"], v["left"]) if x) + (f"\n   Next: {_cut(n.get('title') or (v['next'] or {}).get('title'), 90)}" if n.get("title") or v["next"] else "")


async def _goals(ctx, arg: str, where: str) -> dict:
    from . import goals as gm
    store, cfg = ctx.store, ctx.cfg
    rows = [g for g in gm.listing(store) if g["state"] in ("active", "paused")]
    if not arg:
        if not rows:
            return out("You have no goals yet.\nTell me one: /goals new run 10 km by June")
        vs = [gm.view(store, g, cfg) for g in rows[:SHOWN]]
        text = "**Your goals**\n\n" + "\n\n".join(f"{i}. **{v['title']}**{' (paused)' if v['state'] == 'paused' else ''}\n   {_goal_line(v)}" for i, v in enumerate(vs, 1))
        return out(text + _more(len(rows)), [_b(f"{i}. {v['title']}", f"/goals #{v['id']}") for i, v in enumerate(vs, 1)], open={"app": "goals"})
    g, act = _pick(rows, arg)
    if not g:
        return _none("goals", arg, rows)
    v = gm.view(store, g, cfg, full=True)
    ref, low = f"/goals #{g['id']}", act.lower()
    mine = next((s for s in v["steps"] if s["state"] in ("todo", "doing") and s["kind"] in ("step", "checkpoint")), None)
    if low in ("did", "done", "later") and mine:
        gm.set_step(store, mine["id"], "move" if low == "later" else "done")
        await _changed(ctx, "goals")
        v = gm.view(store, gm.get(store, g["id"]), cfg, full=True)
        n = v["next"]
        return out(f"{'✓ Done' if low != 'later' else '⏸ Tomorrow'}: {mine['title']}" + (f"\nNext: {n['title']}" + (f", {n['when']}" if n["when"] else "") if n else ""), [_b("See the goal", ref)])
    from . import goalwork, pursuit as pm
    p = goalwork.mission(store, g["id"])
    if p and low in ("pause", "resume", "wake", "rethink"):
        return await _think(ctx, p, low, ref)
    if low == "show":
        return out("", picture={"kind": "mission", "id": p["id"]} if p else {"kind": "goal", "id": g["id"]}, open={"app": "goals", "id": g["id"]})
    if low in ("pause", "resume"):
        gm.edit(cfg, store, g["id"], {"state": "paused" if low == "pause" else "active"})
        await _changed(ctx, "goals")
        return out(f"{v['title']} is {'paused. Nothing about it comes up until you carry on.' if low == 'pause' else 'on again.'}", [_b("Carry on", ref + " resume") if low == "pause" else _b("See it", ref)])
    if act:
        return out("", say=f"About my goal “{v['title']}”: {act}")
    lines = [f"**{v['title']}**", " · ".join(x for x in (v["progress_words"], v["standing"]["words"], v["left"], v["company_name"]) if x)]
    if p:
        return _thought(ctx, g, p, v, lines, ref)
    todo = [s for s in v["steps"] if s["state"] in ("todo", "doing")][:4]
    if todo:
        lines += ["", "**What's next**"] + [f"• {_cut(s['title'], 110)}" + (f", {s['when']}" if s["when"] else "") + (" (Bento)" if s["kind"] == "work" else "") for s in todo]
    done = sum(1 for s in v["steps"] if s["state"] == "done")
    if done:
        lines.append(f"\n{done} of {len(v['steps'])} steps done.")
    waits = _waiting(store, lambda it: str((it.get("source") or {}).get("goal") or (it.get("source") or {}).get("ref") or "") in {g["id"], *(s["id"] for s in v["steps"])})
    return out("\n".join(x for x in lines if x is not None) + _asks(waits), _answers(waits) or [
        _b("✓ I did it", ref + " did") if mine else None, _b("Not today", ref + " later") if mine else None,
        _b("Show me", ref + " show"),
        _b("Carry on", ref + " resume") if v["state"] == "paused" else _b("Pause", ref + " pause")], open={"app": "goals", "id": g["id"]})


# ---- missions ------------------------------------------------------------------------------------

def _mview(ctx, p: dict, full: bool = False) -> dict:
    from . import pursuit as pm
    return pm.view(ctx.store, p, ctx.cfg, full=full, live=pm.live_of(p))


def _all(ctx) -> list[dict]:
    """What is being done for the goals first, then the person's own, on a schedule or started by hand."""
    from . import goalmission, jobs, pursuit as pm
    from .goalnews import flow_title
    alone = [{**m, "by": "goal"} for m in goalmission.every(ctx.store, time.time())]
    own = {p["flow"] for p in pm.listing(ctx.store)}
    fl = {f["name"]: f for f in ctx.store.list_flows()}
    rest = [{**r, "id": r["name"], "title": flow_title(fl[r["name"]]), "by": "flow"} for r in jobs.installed(ctx.store, every=True, cfg=ctx.cfg)
            if r["name"] not in own and r.get("kind") != "desk" and r["name"] in fl]
    return alone + sorted(rest, key=lambda r: not r["enabled"])


async def _missions(ctx, arg: str, where: str) -> dict:
    from . import pursuit as pm
    store, rows = ctx.store, _all(ctx)
    if not arg:
        on = [p for p in pm.listing(store) if p["state"] == "active"]
        quiet = "" if not on or any(r["by"] == "goal" for r in rows) else f"Nothing is out for your goal{'s' if len(on) > 1 else ''} right now. " + "; ".join(f"{_cut(p['title'], 60)}: {_mview(ctx, p)['status']['title'].lower()}" for p in on[:3]) + "."
        if not rows:
            return out(quiet, [_b("See your goals", "/goals")], open={"app": "missions"}) if quiet else out("No missions yet.\nTell me one: /missions new check the paper prices every morning")
        lines = []
        for i, r in enumerate(rows[:SHOWN], 1):
            if r["by"] == "goal":
                lines.append(f"{i}. **{_cut(r['title'], 80)}**\n   {r['standing']['words']}" + (f" · {_cut(r['line'], 90)}" if r["line"] else "") + f"\n   For: {_cut(r['goal']['title'], 70)}")
            else:
                lines.append(f"{i}. **{_cut(r['title'], 70)}**\n   " + ("Off" if not r["enabled"] else r["next"] or "Started by hand") + (" · waiting for you" if r["waiting"] else " · working" if r["running"] else ""))
        return out("**Your missions**\n\n" + (quiet + "\n\n" if quiet else "") + "\n\n".join(lines) + _more(len(rows)),
                   [_b(f"{i}. {r['title']}", f"/missions #{r['id']}") for i, r in enumerate(rows[:SHOWN], 1)], open={"app": "missions"})
    r, act = _pick(rows, arg)
    if not r:
        old = pm.get(store, arg.partition(" ")[0].lstrip("#"))             # a button from before: the goal does that thinking now
        if old and old["goal_id"]:
            return await _goals(ctx, f"#{old['goal_id']} {arg.partition(' ')[2]}".strip(), where)
        from . import goalmission
        s = goalmission.find(store, arg.partition(" ")[0])                  # one that is over and still asked about
        if not s:
            return _none("missions", arg, rows)
        r, act = {"id": s["id"], "by": "goal"}, arg.partition(" ")[2]
    return await (_one if r["by"] == "goal" else _flow)(ctx, r, act)


async def _one(ctx, r: dict, act: str) -> dict:
    """One mission of a goal: its order, where it is, what it handed back."""
    from . import goalmission, pursuit as pm
    store, ref, low, now = ctx.store, f"/missions #{r['id']}", act.lower(), time.time()
    s = goalmission.find(store, r["id"])
    if low == "stop":
        goalmission.stop(store, s["id"], now)
        pm.soon()
        await _changed(ctx, "missions")
        return out(f"Stopped: {s['title']}. The goal decides what to do instead.", [_b("See the goal", f"/goals #{pm.get(store, s['pid'])['goal_id']}")])
    if act:
        goalmission.tell(store, s["id"], act, now)
        pm.soon()
        await _changed(ctx, "missions")
        return out(f"Told its goal: “{_cut(act, 200)}”. The goal decides what that changes.", [_b("See it", ref)])
    v = goalmission.view(ctx.cfg, store, s["id"], now)
    lines = [f"**{v['title']}**", f"{v['standing']['words']}. {_cut(v['line'], 220)}", f"For: {v['aim']['title']}, part of “{v['goal']['title']}”" if v["aim"] else f"For: {v['goal']['title']}",
             "", "**Its order**", _cut(v["order"]["what"], 400)]
    if v["order"]["changed"]:
        lines.append(f"Changed since: {_cut(v['order']['changed'], 200)}")
    if v["off"]:
        lines += ["", f"It says something is off: {_cut(v['off'], 240)}"]
    if v["result"]:
        lines += ["", "**What it handed back**", _cut(v["result"], 500)]
    if v["made_of_it"] and v["made_of_it"]["words"]:
        lines.append(f"What the goal made of it: {_cut(v['made_of_it']['words'], 240)}")
    waits = _waiting(store, lambda it: it["key"] in {"mission:" + a["id"] for a in v["waiting"]})
    return out("\n".join(x for x in lines if x is not None) + _asks(waits), _answers(waits) or [
        _b("Its goal", f"/goals #{v['goal']['id']}"), _b("Stop this one", ref + " stop") if v["open"] else None], open={"app": "missions", "mission": s["id"]})


async def _think(ctx, p: dict, low: str, ref: str) -> dict:
    from . import parts
    said = await parts.mission_tell(_tb(ctx), p["id"], action=low)
    if said.startswith("[error]"):
        raise ValueError(said[8:])
    await _changed(ctx, "goals")
    return out({"pause": "Paused. Nobody works on it until you carry on.", "resume": "It carries on.", "wake": "It's looking now.", "rethink": "It's going over all of it again."}[low],
               [_b("Carry on", ref + " resume") if low == "pause" else _b("See it", ref)])


def _thought(ctx, g: dict, p: dict, gv: dict, lines: list, ref: str) -> dict:
    """A goal Bento works on: what it is at, the way there, its missions, what it found out."""
    store = ctx.store
    v = _mview(ctx, p, full=True)
    s, on = v["status"], p["state"] == "active"
    lines += ["", f"**{s['title']}.**" + (f" {_cut(s['line'], 220)}" if s["line"] else "")]
    if v["aims"]:
        lines += ["", "**The way there**"] + [f"{'✓' if x['state'] == 'done' else '▸' if x['state'] == 'now' else '○'} {x['title']}" + (f" ({x['words']})" if x["words"] else "") for x in v["aims"]]
    if v["missions"]:
        lines += ["", "**Its missions**"] + [f"• {_cut(m['title'], 90)}: {m['standing']['words'].lower()}" for m in v["missions"][:5]]
    if v["grow"]["learned"]:
        lines += ["", "**What it found out**"] + [f"• {_cut(x['text'], 170)}" for x in v["grow"]["learned"][:3]]
    mine = next((x for x in gv["steps"] if x["state"] in ("todo", "doing") and x["kind"] in ("step", "checkpoint")), None)
    if mine:
        lines += ["", f"**Yours:** {_cut(mine['title'], 140)}" + (f", {mine['when']}" if mine["when"] else "")]
    waits = _waiting(store, lambda it: it["key"] in _ask_keys(store, p["id"]) or str((it.get("source") or {}).get("goal") or "") == g["id"])
    return out("\n".join(x for x in lines if x is not None) + _asks(waits), _answers(waits) or [
        _b("✓ I did it", ref + " did") if mine else None, _b("Show me", ref + " show"), _b("Its missions", "/missions") if v["missions"] else None,
        _b("Wake it now", ref + " wake") if on and s["state"] == "asleep" else None, _b("Rethink it", ref + " rethink") if on and v["aims"] else None,
        _b("Pause", ref + " pause") if on else _b("Carry on", ref + " resume") if p["state"] == "paused" else None], open={"app": "goals", "id": g["id"]})


async def _flow(ctx, r: dict, act: str) -> dict:
    store, ref, low = ctx.store, f"/missions #{r['id']}", act.lower()
    f = store.get_flow(r["name"])
    if low == "run":
        fab = getattr(ctx.toolbox, "fabric", None)
        if not r["enabled"] or fab is None:
            raise ValueError("it's off. Turn it on in Missions, where you can read what it may do.")
        ctx._slash_task = asyncio.create_task(fab.run_flow(f, "", origin={"surface": "chat", "ref": "slash"}))
        return out(f"▶ {r['title']} started. I'll tell you what comes back.")
    if low == "off" and r["enabled"]:
        from . import flows
        flows.set_enabled(store, r["name"], False)
        await _changed(ctx, "missions")
        return out(f"{r['title']} is off and holds no permissions.")
    last = r["last"] or {}
    lines = [f"**{_cut(r['title'], 90)}**", "Off." if not r["enabled"] else (r["next"] or "You start it by hand") + ".",
             f"Last time: {_cut(last.get('said') or last.get('status'), 300)}" if last else "It hasn't run yet.",
             f"{r['ok_7d']} of {r['runs_7d']} runs went well this week." if r["runs_7d"] else ""]
    return out("\n".join(x for x in lines if x), [_b("Run it now", ref + " run") if r["enabled"] else None, _b("Turn it off", ref + " off") if r["enabled"] else None], open={"app": "missions", "flow": r["name"]})


# ---- projects ------------------------------------------------------------------------------------

async def _projects(ctx, arg: str, where: str) -> dict:
    from . import projects as pj, projversions as pv
    store, cfg = ctx.store, ctx.cfg
    rows = [{**p, "id": p["name"], "title": p.get("title") or p["name"]} for p in await asyncio.to_thread(pj.load_all)]
    if not arg:
        if not rows:
            return out("No projects yet.\nTell me one: /projects new a page for my bakery")
        lines = []
        for i, p in enumerate(rows[:SHOWN], 1):
            last = await asyncio.to_thread(_last, pv, cfg, p)
            lines.append(f"{i}. **{p['title']}**\n   {pj.kind_of(p)['label']}" + (f" · {_ago(last)}: {_cut(last['title'], 70)}" if last else ""))
        return out("**Your projects**\n\n" + "\n\n".join(lines) + _more(len(rows)),
                   [_b(f"{i}. {p['title']}", f"/projects #{p['id']}") for i, p in enumerate(rows[:SHOWN], 1)], open={"app": "projects"})
    p, act = _pick(rows, arg)
    if not p:
        return _none("projects", arg, rows)
    ref, low = f"/projects #{p['id']}", act.lower()
    if low == "here":
        cid = await asyncio.to_thread(pj.chat, store, p["name"])
        return out(f"This chat is now {p['title']}'s. What you write here goes to its team, with its brief.\nWhat you had before is kept: /sessions brings it back.", cid=cid, project=p["title"], open={"app": "chat", "cid": cid})
    if low in ("page", "show"):
        return out("", picture={"kind": "project", "id": p["name"]}, open={"app": "projects", "id": p["name"]})
    if low == "versions":
        d = await asyncio.to_thread(pv.listing, cfg, p)
        vs = (d.get("versions") or [])[:6]
        return out(f"**{p['title']}: its versions**\n" + ("\n".join(f"• {_cut(x['title'], 90)}, {_ago(x)}" for x in vs) or "None yet.") + "\n\nGoing back to one is on the project's page.", [_b("See the project", ref)])
    if low == "send":
        await asyncio.to_thread(pv.save, cfg, store, p)
        ok, why = await asyncio.to_thread(pv.send, cfg, pj.need(p["name"]))
        if not ok:
            raise ValueError(why)
        return out(f"✓ {p['title']} is on GitHub, on its own branch. Your main branch didn't change.")
    if act:
        cid = await asyncio.to_thread(pj.chat, store, p["name"])
        return out("", say=act, cid=cid, project=p["title"])
    v = await asyncio.to_thread(pj.view, cfg, store, p)
    last = await asyncio.to_thread(_last, pv, cfg, p)
    b = v.get("brief") or {}
    lines = [f"**{p['title']}**", v["kind_label"], _cut(b.get("goal") or b.get("about") or v["line"], 200), "",
             "Team: " + ", ".join(t["name"] for t in v["team"][:6]) if v["team"] else "", f"Last change: {_cut(last['title'], 100)}, {_ago(last)}" if last else "",
             f"On GitHub: {v['repo_url']}" if v["repo_url"] else "On this computer."]
    return out("\n".join(x for x in lines if x is not None), [
        _b("Work on it here" if where != "chat" else "Open its chat", ref + " here"), _b("See its page", ref + " page") if v["site"] else None, _b("Versions", ref + " versions"),
        _b("Send to GitHub", ref + " send") if v["repo_url"] and last and not last.get("sent") else None], open={"app": "projects", "id": p["name"]})


def _ago(v: dict) -> str:
    from .pursuit import ago_words
    return ago_words(v["at"], time.time())


def _last(pv, cfg: dict, p: dict) -> dict | None:
    with contextlib.suppress(Exception):
        d = pv.listing(cfg, p)
        return next(iter(d.get("versions") or []), None)
    return None


# ---- shared --------------------------------------------------------------------------------------

class _tb:                                                             # what parts.py's functions read of a toolbox
    def __init__(self, ctx):
        self.store, self.cfg, self.fabric = ctx.store, ctx.cfg, getattr(ctx.toolbox, "fabric", None)


def _more(n: int) -> str:
    return f"\n\nAnd {n - SHOWN} more, on your computer." if n > SHOWN else ""


def _none(kind: str, said: str, rows: list[dict]) -> dict:
    names = ", ".join(f"{i} {_cut(r['title'], 40)}" for i, r in enumerate(rows[:SHOWN], 1))
    return out(f"I found no {kind[:-1]} like “{_cut(said, 60)}”." + (f" You have: {names}." if names else ""), [_b(f"See your {kind}", "/" + kind), _b("Make it one", f"/{kind} new {_cut(said, 30)}") if len(said) < 30 else None])


def _ask_keys(store, pid: str) -> set:
    from . import pursuit as pm
    return {"mission:" + a["id"] for a in pm.asks(store, pid) + pm.asks(store, pid, "unsure")}


def _waiting(store, mine) -> list[dict]:
    """What waits for the person about it: the Brief's open items, so an answer here is the answer everywhere."""
    with contextlib.suppress(Exception):
        return [it for it in store.brief_items(open_only=True) if it["kind"] in ("needs_you", "decide") and mine(it)][:2]
    return []


def _asks(waits: list[dict]) -> str:
    return "".join(f"\n\n**It asks you**\n{_cut(it['title'], 300)}" + (f"\n{_cut(it['body'], 400)}" if it.get("body") else "") for it in waits[:1])


def _answers(waits: list[dict]) -> list[dict]:
    if not waits:
        return []
    it = waits[0]
    return [{"label": str(o)[:40], "brief": [it["id"], "decide", str(o)], "cmd": ""} for o in it.get("options") or []] or [{"label": "✓ Done", "brief": [it["id"], "done", ""], "cmd": ""}]


async def _changed(ctx, topic: str) -> None:
    """Every open window that shows it draws it again."""
    from . import livetopics, users
    with contextlib.suppress(Exception):
        livetopics.changed((topic, "brief"), users.current() or "")


def as_text(r: dict, numbers: bool = True) -> str:
    """For a chat with no buttons: the same choices, numbered."""
    bs = r.get("buttons") or []
    said = [ln.split(".", 1)[0] for ln in r["text"].split("\n") if ln[:1].isdigit()]
    listed = bool(bs) and all(b["label"].startswith(f"{i}. ") for i, b in enumerate(bs, 1)) and len(said) == len(bs)      # the list itself has the numbers
    text = r["text"] + ("" if listed or not bs or not numbers else "\n\n" + "\n".join(f"{i}. {b['label']}" for i, b in enumerate(bs, 1)))
    return text + ("\n\nReply with a number." if bs and numbers else "")
