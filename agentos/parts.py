"""Bento's own parts as tools: goals, projects, companies, missions, agents and apps.

Asked for as "make sure that any tool made has an MCP to it, like goal, projects, companies,
mission, agents". Walked with a real brain first: asked to "set it up as a project", Claude Code
looked three times, said "nothing I have can create an entry in the Projects app", and built a loose
folder instead. A schedule could be made from a chat and never stopped from one; a company, an agent
or an app could be made and never listed.

`FAMILIES` is the one table: for each part, the tools that read it, the ones that make it and the
ones that change it. Everything else follows from it:

- the lead has all of them, on Bento's own loop and, over MCP, on Claude Code, Codex or any other CLI
  that answers here (executors.PARTS_DOOR_TOOLS);
- an AI app outside Bento that the person connected gets the ones they chose (bentomcp.py);
- `tests/test_parts.py` fails when a part has no way to be read, made or changed, so a new part
  can't be built without its tools.

Every tool is decided at the gate under an action of its own part (policy.action_of), and making or
changing something that matters is the person's yes. Nothing here removes a goal, a project, a
company, an agent or an app: that stays on its page.

The functions take the Toolbox (`tb`) and answer in words. The schemas are at the end.
"""
from __future__ import annotations

import asyncio
import contextlib
import time

#: part -> what it is, and its tools by what they do. `read` changes nothing.
FAMILIES: dict[str, dict] = {
    "goals": {"title": "Goals", "what": "what the person wants to reach, and today's step",
              "read": ("goal_status",), "make": ("goal_save",), "change": ("goal_update",)},
    "projects": {"title": "Projects", "what": "what is being built, its team, repository and pages",
                 "read": ("project_list", "project_status"), "make": ("project_create",),
                 "change": ("project_edit", "project_push", "project_pr")},
    "companies": {"title": "Companies", "what": "the companies, their departments and people",
                  "read": ("company_status",), "make": ("new_company", "add_to_company"),
                  "change": ("company_edit", "open_company", "department_task")},
    "missions": {"title": "Missions", "what": "standing work and schedules, and how the last runs went",
                 "read": ("list_flows", "mission_status", "schedule_list"), "make": ("create_flow", "schedule_task", "work_on_goal"),
                 "change": ("run_flow", "enable_flow", "schedule_change", "mission_tell")},
    "agents": {"title": "Agents", "what": "the specialists: what each is for, its tools and its brain",
               "read": ("agent_list",), "make": ("create_subagent",),
               "change": ("agent_edit", "set_agent_brain", "delegate")},
    "apps": {"title": "Apps", "what": "the apps made here, and what is in them",
             "read": ("app_list", "read_app_data"), "make": ("create_app",), "change": ("ask_app", "update_app_data")},
}
#: The tools this module brings; the rest of the table was here before it.
TOOLS = ("work_on_goal", "mission_tell", "project_create", "project_edit", "company_status", "company_edit", "mission_status",
         "schedule_list", "schedule_change", "agent_list", "agent_edit", "app_list")
READS = tuple(t for f in FAMILIES.values() for t in f["read"])


def tools_of(part: str, changes: bool = True) -> tuple:
    f = FAMILIES[part]
    return tuple(f["read"]) + ((tuple(f["make"]) + tuple(f["change"])) if changes else ())


def _plain(v, n: int, newlines: bool = False) -> str:
    from . import teamlink
    t = teamlink.plain(v, n, newlines=newlines)
    return t.strip() if newlines else " ".join(t.split())


# ---- projects ------------------------------------------------------------------------------

def project_spec(store, args: dict) -> dict:
    """What the person is asked about and what is then made: one reading for the card and the tool.
    ValueError in a sentence when it can't be."""
    from . import goals, projects, projtemplates, together
    title = _plain(args.get("title") or args.get("name"), 60)
    if not title:
        raise ValueError("a project needs a name")
    kind = str(args.get("kind") or "custom").strip().lower()
    if kind not in projtemplates.KINDS:
        raise ValueError(f"a project is one of: {', '.join(projtemplates.ORDER)}")
    brief = {"goal": _plain(args.get("goal"), 300) or projtemplates.KINDS[kind].get("goal") or "",
             "audience": _plain(args.get("audience"), 300), "notes": _plain(args.get("notes"), 2000, True)}
    ref = _plain(args.get("for_goal"), 160)
    conv = str(args.get("_conv") or "")
    goal = goals.find(store, ref) if ref and ref.lower() != "none" else None
    if ref and ref.lower() != "none" and not goal:
        raise ValueError(f"they keep no goal called “{ref}”")
    if not ref:
        # asked for in the goal's own chat, or plainly about one of the goals they keep
        goal = next((g for g in goals.listing(store) if conv and g["conversation_id"] == conv), None) \
            or together.likely_goal(store, f"{title} {brief['goal']} {brief['notes']}")
    spec = {"name": projects.clean_name(args.get("name") or title), "title": title, "kind": kind, "brief": brief,
            "for_goal": goal["id"] if goal else ""}
    co = _plain(args.get("company"), 60)
    if co and co.lower() not in ("new", "own", "none"):
        spec["team"] = {"mode": "existing", "company": co, "add_people": True}
    else:
        spec["team"] = {"mode": "new"}
    if args.get("github") is False:
        spec["github"] = "none"
    return spec


def _resolve_company(cfg: dict, spec: dict) -> dict:
    from . import company as companymod
    t = spec.get("team") or {}
    if t.get("mode") == "existing":
        hit = companymod.find(cfg, t["company"])
        if not hit:
            names = ", ".join(c["name"] for c in companymod.companies(cfg)) or "none yet"
            raise ValueError(f"there's no company called {t['company']}. Theirs: {names}")
        spec["team"] = {**t, "company": hit["id"]}
    return spec


def project_card(cfg: dict, store, args: dict) -> str:
    """The plan, as the wizard shows it before anything is made."""
    from . import projects
    try:
        pl = projects.plan(cfg, _resolve_company(cfg, project_spec(store, args)), store)
    except Exception as e:                                           # noqa: BLE001
        return f"It can't be made as asked: {e}"
    head = f"{pl['title']}, a {pl['label'].lower()}"
    if (pl["brief"] or {}).get("goal"):
        head += f"\nWhat it is for: {pl['brief']['goal']}"
    return head + "\n\n" + "\n".join("- " + s for s in pl["steps"])


def card(cfg: dict, store, name: str, args: dict) -> str:
    """What the approval shows for a tool whose yes covers more than its arguments say."""
    if name == "project_create":
        return project_card(cfg, store, args)
    if name == "enable_flow":
        return mission_card(store, args)
    if name == "schedule_change":
        t = find_schedule(store, args.get("schedule"))
        if not t:
            return "It isn't here any more."
        from . import runlog
        what = " ".join(str(t.get("remind") or t.get("prompt") or t.get("flow") or "").split())
        do = {"remove": "It stops, and it is taken off the list.", "resume": "It starts again.", "pause": "It stops until you start it again."}
        return f"{what[:200]}\n({runlog.schedule_words(t)})\n{do.get(str(args.get('action')), 'It changes.')}"
    if name == "work_on_goal":
        from . import pursuit
        return pursuit.summary(pursuit.offer(cfg, store, _pursuit_draft(args, cfg, store), time.time()))
    try:
        old, _, said = agent_change(store, args)
        return f"{old['name']} " + "\n".join(said)
    except Exception as e:                                           # noqa: BLE001
        return f"It can't be changed as asked: {e}"


def _pursuit_draft(a: dict, cfg: dict, store) -> dict:
    """What the lead asked for, read field by field: one reading for the card and for what is made. When the
    person keeps a goal for it, that goal is what it is started from: its words, its finish and its plan."""
    from . import goals, goalwork, pursuit
    d = _pursuit_words(a)
    g = goalwork.goal_for(store, d)
    if not g:
        return d
    kept = goalwork.from_goal(cfg, store, g)
    return {**d, **{k: kept[k] for k in ("title", "target", "unit", "due", "from_n", "to_n") if kept[k] not in ("", None)}, "goal_id": g["id"], "goal": g["title"],
            "bento": kept["bento"], "company": goals._company_name(cfg, g["company"]) or "none"}


def _pursuit_words(a: dict) -> dict:
    from . import pursuit
    return {"title": pursuit.plain(a.get("title"), 90), "target": pursuit.whole(a.get("target"), pursuit.FINISH), "measure": pursuit.whole(a.get("measure"), pursuit.FINISH),
            "unit": pursuit.plain(a.get("unit"), 24), "from_n": pursuit.num(a.get("from_n")), "to_n": pursuit.num(a.get("to_n")),
            "due": pursuit._day(a.get("due")), "hours": pursuit.clean_hours(a.get("hours")), "risks": pursuit.clean_risks(a.get("risks")),
            "limits": pursuit.clean_limits(a.get("limits")), "first": pursuit.plain(a.get("first"), 160), "why": pursuit.plain(a.get("why"), 400),
            "services": [x for x in a.get("services") or [] if isinstance(x, str)][:10] if isinstance(a.get("services"), list) else [],
            "company": pursuit.plain(a.get("company"), 60)}


async def work_on_goal(tb, _conv: str = "", **a) -> str:
    """Start a mission that works on a goal by itself (pursuit.py). The person said yes on the card."""
    from . import goalwork, pursuit
    on = next((p for p in pursuit.listing(tb.store) if p["title"].lower() == pursuit.plain(a.get("title"), 90).lower() and goalwork._open(p)), None)
    if on:
        return f"[error] “{on['title']}” is already being worked on (mission {on['flow']}). Use mission_tell to change it."
    if _conv and not _pursuit_draft(a, tb.cfg, tb.store).get("goal_id"):       # not one it would be tied to anyway
        from . import chatgoal
        kept = chatgoal.meet(tb.store, _conv, str(a.get("title") or ""), str(a.get("target") or ""))
        if kept:
            return kept
    try:
        p = pursuit.create(tb.cfg, tb.store, {**_pursuit_draft(a, tb.cfg, tb.store), "conversation_id": _conv, "wanted": pursuit.said_in(tb.store, _conv)})
    except pursuit.PursuitError as e:
        return f"[error] {e}"
    pursuit.soon()
    hours = " It does that at any hour; only what needs the place open waits for its opening hours." if p["hours"] else ""
    return (f"Started: “{p['title']}”. It is looking into it right now: the thing itself, who does it well, what works and what goes wrong. In a few minutes it asks them, here in this chat and on their phone, only what looking couldn't answer; "
            f"then it plans and works by itself.{hours} {'It is in Goals: what Bento thinks, the smaller goals on the way, and the missions it sends out. ' if p['goal_id'] else ''}"
            + ("Money starts ON PAPER: it practises, and nothing is bought or sold until they press Use real money there; after that each order asks. " if p["paper"] else "It asks them before anything is sent, posted, bought or traded. ")
            + "Say that in two lines: that it's looking first, and that its questions come in a few minutes. Ask them nothing now, and don't do its first step yourself. When they answer its questions "
            "in chat, call mission_tell with this goal and their words.")


async def mission_tell(tb, mission: str, say: str = "", action: str = "") -> str:
    """What the person said about one of their missions, passed on (pursuitsteer.py). Their limits are not here."""
    from . import goalmission, pursuit, pursuitsteer as steer
    p, now = thinking_of(tb.store, mission), time.time()
    one = None if p else goalmission.find(tb.store, mission)          # one mission of a goal: its goal hears it, or it stops
    if one:
        try:
            if action == "stop":
                goalmission.stop(tb.store, one["id"], now)
            else:
                goalmission.tell(tb.store, one["id"], say, now)
        except pursuit.PursuitError as e:
            return f"[error] {e}"
        pursuit.soon()
        return ("Stopped. Its goal decides what to do instead." if action == "stop" else "Its goal hears that now, and decides what it changes.") + "\n" + goalmission.text(goalmission.view(tb.cfg, tb.store, one["id"], now))
    if not p:
        return "[error] Bento works on no goal called that, and has no mission out by that name. " + (", ".join(x["title"] for x in pursuit.listing(tb.store)) or "It works on none yet.")
    if action == "stop":
        return "[error] say which of its missions to stop, by its name or its #id. To stop working on the goal, use pause."
    pid, said = p["id"], ""
    try:
        on = next((a for a in pursuit.asks(tb.store, pid) if a["kind"] == "onward"), None)
        if action == "rethink":
            from . import pursuitgrow
            pursuitgrow.ask_for(tb.store, pid, now)
            pursuit.soon()
            return "It goes over all of it again now. What it changes shows on its page, and it asks first if it wants another direction. Tell them that."
        if on and (say or action in ("yes", "no")):               # it's over, and it asked what comes next
            pursuit.answer(tb.store, on["id"], None if say and action != "no" else action == "yes", say or (on["args"]["choices"][0] if action == "yes" else ""), now)
            pursuit.soon()
            return "\n".join(("Passed on.", pursuit.text(pursuit.view(tb.store, pursuit.get(tb.store, pid), tb.cfg, full=True))))
        if action in ("redirect", "next") and not say:
            return "[error] say what they want, in their words"
        if action == "redirect":
            steer.redirect(tb.store, pid, say, now)
            said = "It says back what it understood in a moment, on its page and in the Brief. Nothing changes until they say yes; tell them that."
        elif action == "next":
            steer.set_next(tb.store, pid, say, now, at_once=True)
        elif action == "knows":
            steer.add_belief(tb.store, pid, say, now)
        elif action == "skip":
            steer.skip(tb.store, pid, now)
        elif action in ("yes", "no"):
            a = steer.pending(tb.store, pid) or next((a for a in pursuit.asks(tb.store, pid) if a["kind"] == "step"), None)
            if not a:
                return "[error] it isn't waiting for a yes to a change or a step. Anything it wants to send, post or buy they answer themselves, on its page."
            pursuit.answer(tb.store, a["id"], action == "yes", say, now)
        elif say:
            pursuit.say(tb.store, pid, say, now)
        if action in ("pause", "resume"):
            pursuit.set_state(tb.store, pid, "paused" if action == "pause" else "active", now=now)
        elif action == "wake":
            pursuit.wake(tb.store, pid, "You asked for a look", now)
    except pursuit.PursuitError as e:
        return f"[error] {e}"
    pursuit.soon()
    return "\n".join(x for x in (said, pursuit.text(pursuit.view(tb.store, pursuit.get(tb.store, pid), tb.cfg, full=True))) if x)


def thinking_of(store, ref: str) -> dict | None:
    """What Bento does for a goal, named by the goal, its id, or how its record is called."""
    from . import goals, goalwork, pursuit
    ref = str(ref or "").strip().strip("#")
    g = goals.get(store, ref) if ref else None
    return (goalwork.mission(store, g["id"]) if g else None) or pursuit.get(store, ref) or next((x for x in pursuit.listing(store) if ref and ref.lower() in x["title"].lower()), None)


def mission_card(store, args: dict) -> str:
    """Turning a mission on is agreeing to everything it may do, so the card says all of it."""
    from . import flows, missionview
    f = store.get_flow(str(args.get("name") or ""))
    if not f:
        return f"There's no mission called {args.get('name') or 'that'}."
    title = (f.get("description") or f["name"]).split(" (")[0]
    if args.get("enabled") is False:
        return f"Turn off {title}. It stops starting by itself and its permissions are taken back."
    starts = [missionview._trigger(t).get("words") or "" for t in store.flow_triggers(f["name"])]
    seen = list(dict.fromkeys(missionview.grant_words(g, f["name"]) for g in flows.declared_grants({**f, "enabled": 1})))
    return (f"Turn on {title}." + (f"\nStarts: {'; '.join(starts)}" if starts else "")
            + "\nWhat it's told: " + " ".join(str(f.get("mission") or "").split())[:300]
            + "\nWhat it may then do without asking:\n" + ("\n".join("- " + x for x in seen) or "- nothing"))


async def project_create(tb, title: str, kind: str = "custom", goal: str = "", audience: str = "", notes: str = "",
                         for_goal: str = "", company: str = "", name: str = "", github=None, _conv: str = "") -> str:
    from . import config as cfgmod
    from . import projects, projtemplates
    cfg, store = tb.cfg, tb.store
    try:
        spec = _resolve_company(cfg, project_spec(store, {"title": title, "kind": kind, "goal": goal, "audience": audience,
                                                          "notes": notes, "for_goal": for_goal, "company": company,
                                                          "name": name, "github": github, "_conv": _conv}))
        res = await asyncio.to_thread(projects.create, cfg, store, spec)
    except Exception as e:                                           # noqa: BLE001
        return f"[error] {e}"
    with contextlib.suppress(Exception):
        cfgmod.save_config(cfg)
    if not res.get("ok"):
        return f"[error] making {spec['title']} stopped: {res.get('error')}. What was made so far is kept, in Projects."
    p = res["project"]
    here = projects.adopt_chat(store, p["name"], _conv)
    if tb.broadcast:
        with contextlib.suppress(Exception):
            await tb.broadcast({"type": "project_done", "name": p["name"], "ok": True, "error": ""})
    await tb._company_moved()
    v = projects.view(cfg, store, projects.get(p["name"]))
    from . import company as companymod
    open_now = next((c["id"] for c in companymod.companies(cfg) if c.get("active")), "")
    depts: dict = {}
    for t in v["team"]:
        depts.setdefault(t["department"] or "Team", []).append(t["name"])
    out = [f"[made] {v['title']} is in Projects (project=\"{v['name']}\")"
           + (f", working towards the goal {v['goal']['title']}" if v.get("goal") else "") + ".",
           f"Its files: {v['folder']}, a git repository" + (f", on GitHub as {v['repo']}" if v.get("repo") else " on this computer")
           + ", with a starting page or outline for you to replace, never to hand back as it is.",
           "Its people: " + ("; ".join(f"{d}: {', '.join(n)}" for d, n in depts.items()) or "nobody yet") + ". "
           + ("Give them the building with department_task." if (v.get("company") or {}).get("id") == open_now
              else "Give them the building with delegate, by name.")]
    if here:
        out.append("This chat is the project's chat now.")
    qs = projtemplates.questions_for(kind if kind in projtemplates.KINDS else "custom")
    out.append("What this kind needs to know before it is built: " + " | ".join(qs)
               + "\nLeave out what they already told you. If something that would change the result is missing, ask it in one "
                 "message; if they said go ahead, or told you enough, start now and say what you assumed.")
    return "\n".join(out)


async def project_edit(tb, project: str, title=None, goal=None, audience=None, notes=None, for_goal=None,
                       add_app: str = "", remove_app: str = "", add_person: str = "", person_does: str = "",
                       department: str = "", remove_person: str = "", learned: str = "") -> str:
    from . import config as cfgmod
    from . import projects
    store, said = tb.store, []
    try:
        p = projects.need(project)
        brief = {k: v for k, v in (("goal", goal), ("audience", audience), ("notes", notes)) if v is not None}
        if title is not None or brief:
            projects.edit(store, p["name"], title, brief or None)
            said.append("its " + " and ".join((["name on screen"] if title is not None else []) + (["brief"] if brief else [])))
        if for_goal is not None or add_app or remove_app:
            ref = "" if str(for_goal or "").strip().lower() == "none" else for_goal
            projects.link(store, p["name"], ref, add_app, remove_app)
            said.append("what belongs to it")
        if add_person:
            spec = {"agent": add_person} if store.get_subagent(str(add_person).strip().lstrip("@").lower()) \
                else {"title": add_person, "about": person_does}
            got = projects.add_to_team(tb.cfg, store, p["name"], {**spec, **({"department": department} if department else {})})
            said.append(f"@{got['agent']} is on its team")
        if remove_person:
            said.append(projects.remove_from_team(tb.cfg, store, p["name"], str(remove_person).strip().lstrip("@"))["words"])
        if learned:
            projects.add_knowledge(store, p["name"], learned)
            said.append("what it knows")
    except Exception as e:                                           # noqa: BLE001
        by_itself = (" An app made in this project's chat is on the project by itself when this answer ends, so don't "
                     "tell them it isn't linked.") if add_app else ""
        return (f"Changed {'; '.join(said)}. " if said else "") + f"[error] {e}{by_itself}"
    if not said:
        return "[error] say what to change: title, goal, audience, notes, for_goal, an app, a person or something it should know"
    with contextlib.suppress(Exception):
        cfgmod.save_config(tb.cfg)
    if add_person or remove_person:
        await tb._company_moved()
    return f"[changed] {p.get('title') or p['name']}: " + "; ".join(said) + "."


# ---- companies -----------------------------------------------------------------------------

async def company_status(tb, company: str = "") -> str:
    from . import company as companymod
    cfg, store = tb.cfg, tb.store
    rows = companymod.companies(cfg)
    if not rows:
        return "No company yet. new_company starts one, from an industry when one fits."
    hit = companymod.find(cfg, company) if company else None
    if company and not hit:
        return f"[error] there's no company called {company}. Theirs: {', '.join(c['name'] for c in rows)}"
    if not hit and len(rows) > 1:
        out = ["Their companies (company_status with a name shows one):"]
        for c in rows:
            d = companymod.detail(cfg, store, c["id"])
            out.append(f"- {c['name']}{' (open)' if c.get('active') else ''}: {len(d['departments'])} departments"
                       + (f". {d.get('about')}" if d.get("about") else ""))
        return "\n".join(out)
    c = hit or rows[0]
    d = companymod.detail(cfg, store, c["id"])
    out = [f"{c['name']}{' (open)' if c.get('active') else ' (not the open one)'}"]
    for k, w in (("about", "What it does"), ("objective", "What it is for")):
        if d.get(k):
            out.append(f"{w}: {d[k]}")
    for x in companymod.principles(companymod.cfg_of(cfg, c["id"]) or cfg) or []:
        out.append(f"Principle: {x}")
    for dep in d["departments"]:
        out.append(f"- {dep['name']}: {', '.join(dep['members']) or 'nobody'}"
                   + (f" (head: {dep['head']})" if dep["head"] else "") + (f". {dep['about']}" if dep["about"] else ""))
    if c.get("active"):
        for s in companymod.stats(cfg, store):
            if s.get("doing") or s.get("waiting") or s.get("failed"):
                out.append(f"  {s['name']} now: {s.get('doing') or 0} doing, {s.get('waiting') or 0} waiting, "
                           f"{s.get('failed') or 0} failed this week")
    return "\n".join(out)


async def company_edit(tb, company: str = "", name=None, about=None, objective=None) -> str:
    from . import company as companymod
    from . import config as cfgmod
    rows = companymod.companies(tb.cfg)
    hit = companymod.find(tb.cfg, company) if company else (rows[0] if rows else None)
    if not hit:
        return f"[error] there's no company called {company or 'that'}. Theirs: {', '.join(c['name'] for c in rows) or 'none yet'}"
    fields = {k: v for k, v in (("name", name), ("about", about), ("objective", objective)) if v is not None}
    if not fields:
        return "[error] say what to change: name, about or objective. Its principles, folders and permissions are the person's, in Settings, Companies"
    try:
        pr = companymod.update_profile(tb.cfg, hit["id"], fields)
    except (ValueError, KeyError) as e:
        return f"[error] {e}"
    cfgmod.save_config(tb.cfg)
    companymod.record(tb.store, f"your agent changed {hit['name']}'s {', '.join(fields)}", action="company.write")
    await tb._company_moved()
    return f"[changed] {pr.get('name') or hit['name']}: {', '.join(fields)}."


# ---- missions and schedules ------------------------------------------------------------------

def tools_tainted() -> str:
    from .tools import TAINTED_REPLY
    return TAINTED_REPLY


async def mission_status(tb, mission: str = "", part: str = "") -> str:
    from . import jobs, missionview, runlog, together
    store, cfg = tb.store, tb.cfg
    m = together.Map(store)
    from . import goalmission, pursuit
    if mission:
        one = pursuit.step(store, mission.strip().strip("#"))
        p = None if one else thinking_of(store, mission)
        one = one or (None if p else goalmission.find(store, mission))
        if one:
            q = pursuit.get(store, one["pid"])
            return (tools_tainted() if q and q["tainted"] else "") + goalmission.text(goalmission.view(cfg, store, one["id"]))
        if p:
            from . import pursuitmind
            if part in pursuitmind.PARTS and part != "now":
                # its record holds what web pages said, so the turn that reads it is marked as if it had read them
                return (tools_tainted() if p["tainted"] else "") + pursuitmind.part(cfg, store, p, part)
            return (tools_tainted() if p["tainted"] else "") + pursuit.text(pursuit.view(store, p, cfg, full=True))
        d = missionview.detail(store, cfg, mission) or next(
            (missionview.detail(store, cfg, f["name"]) for f in store.list_flows()
             if mission.lower() in ((f.get("description") or "").lower(), f["name"].replace("-", " ").lower())), None)
        if not d:
            return f"[error] no mission called {mission}. Theirs: {', '.join(f['name'] for f in store.list_flows()) or 'none'}"
        out = [missionview.text(d)]
        runs = (runlog.history(store, mission=d["name"], limit=5) or {}).get("runs") or []
        if runs:
            out.append("Last runs:")
            out += [f"- {time.strftime('%a %d %b %H:%M', time.localtime(float(r.get('started_at') or 0)))} {r['status']}"
                    + (f": {r['said'][:160]}" if r.get("said") else "") for r in runs]
        return "\n".join(out)
    rows = jobs.installed(store, every=True, cfg=cfg)
    went = goalmission.every(store, time.time())
    if not rows and not went:
        return "No missions yet. create_flow writes one, switched off for the person to turn on."
    out = [f"- #{x['id']} {x['title']}: {x['standing']['words'].lower()}. For the goal {x['goal']['title']}" + (f". {x['line']}" if x["line"] else "") for x in went]
    if went and any(p["tainted"] for p in pursuit.listing(store)):
        out[0] = tools_tainted() + out[0]
    feeds, thinking = {j["flow"]: j for j in goalmission.joins(store)}, {p["flow"] for p in pursuit.listing(store)}
    for r in rows:
        if r.get("kind") in ("desk", "builtin") or r["name"] in thinking:
            continue
        back = together.of(store, "mission", r["name"], m)
        last = r.get("last") or {}
        out.append(f"- {r['name']}: {'on' if r['enabled'] else 'switched off'}"
                   + (f", {r['next']}" if r.get("next") and r["enabled"] else "")
                   + (f", project {back['project']['title']}" if back["project"] else "")
                   + (", feeds a goal" if r["name"] in feeds else "")
                   + (f". Last run: {last.get('status')}" if last.get("status") else ". Has not run")
                   + (f". {(r.get('title') or '')[:100]}" if r.get("title") else ""))
    return "\n".join(out) or "No missions yet, only the departments' own desks."


async def schedule_list(tb) -> str:
    from . import runlog
    return runlog.schedules_text(runlog.schedules(tb.store))


def find_schedule(store, ref: str) -> dict | None:
    """By id, or by words only one schedule has."""
    ref = " ".join(str(ref or "").split())
    rows = [t for t in store.list_tasks()]
    hit = next((t for t in rows if t["id"] == ref), None)
    if hit or not ref:
        return hit
    near = [t for t in rows if ref.lower() in f"{t.get('remind') or ''} {t.get('prompt') or t.get('flow') or ''}".lower()]
    return near[0] if len(near) == 1 else None


async def schedule_change(tb, schedule: str, action: str, at_time: str = "", schedule_type: str = "", interval_minutes: int = 0,
                          weekday: int = -1, prompt: str = "", remind: str = "", day: str = "") -> str:
    t = find_schedule(tb.store, schedule)
    if not t:
        return "[error] which one? schedule_list shows each with its id"
    if t.get("flow"):
        return (f"[error] that is the clock of the mission {t['flow']}. Turn the mission itself on or off with enable_flow, "
                "or change when it runs by saving it again with create_flow")
    said = " ".join(str(t.get("prompt") or "").split())[:100]
    if action == "remove":
        tb.store.delete_task(t["id"])
        out = f"[removed] It won't run again: {said}. What it did before stays in Missions, History."
    elif action in ("pause", "resume"):
        tb.store.update_task(t["id"], enabled=1 if action == "resume" else 0)
        out = f"[{'on again' if action == 'resume' else 'paused'}] {said}"
    elif action == "change":
        if tb.scheduler is None:
            return "[error] scheduler not running"
        from . import reminders
        got = tb.scheduler.change_task(t["id"], prompt, schedule_type, at_time, interval_minutes, weekday, reminders.clean(remind), day)
        if got.startswith("[error]"):
            return got
        out = f"[{got}] {said}. " + ("" if t.get("app_id") else reminders.reach_words(tb.cfg))
    else:
        return "[error] action is change, pause, resume or remove"
    if tb.broadcast:
        with contextlib.suppress(Exception):
            await tb.broadcast({"type": "tasks"})
    return out


# ---- agents ----------------------------------------------------------------------------------

async def agent_list(tb, agent: str = "") -> str:
    from . import agentmap
    from . import company as companymod
    ov = agentmap.overview(tb.store, tb.cfg)
    rows = [a for a in ov["agents"] if not a["master"]]
    if agent:
        ref = str(agent).strip().lstrip("@").lower()
        a = next((x for x in rows if x["name"].lower() == ref), None)
        if not a:
            return f"[error] no agent called {agent}. Theirs: {', '.join(x['name'] for x in rows) or 'none'}"
        d = tb.store.get_subagent(a["name"]) or {}
        co = companymod.where_is(tb.cfg, tb.store, a["name"])
        return "\n".join(x for x in (
            f"{a['name']}" + (f", works in {co['name']}" if co else ""),
            "What it is told: " + " ".join(str(d.get("soul") or "").split())[:1200],
            "Tools: " + (", ".join(a["tools"]) or "the safe reading ones"),
            "Skills: " + ", ".join(a["skills"]) if a["skills"] else "",
            f"Answers on {a['brain']['provider_name']} {a['brain']['short']}, reaches: {a['hands']['summary']}",
            "Missions: " + ", ".join(a["missions"]) if a["missions"] else "") if x)
    if not rows:
        return "No specialists yet. create_subagent makes one."
    out = []
    for a in rows:
        co = companymod.where_is(tb.cfg, tb.store, a["name"])
        out.append(f"- {a['name']}{' (' + co['name'] + ')' if co else ''}: {a['soul'][:110]}")
    return "\n".join(out)


def agent_change(store, args: dict) -> tuple[dict, dict, list[str]]:
    """(the agent now, as it would be, what changes in words): one reading for the card and the save."""
    from .tools import TOOL_SCHEMAS
    ref = str(args.get("agent") or "").strip().lstrip("@")
    d = store.get_subagent(ref)
    if not d:
        raise ValueError(f"there's no agent called {ref or 'that'}")
    new, said = dict(d), []
    if args.get("soul") is not None:
        new["soul"] = _plain(args["soul"], 6000, True)
        if not new["soul"]:
            raise ValueError("an agent needs to be told what it is for")
        said.append("is told: " + new["soul"])
    known = {t["name"] for t in TOOL_SCHEMAS}
    for key, have, ok, what in (("tools", list(d.get("tools") or []), known, "tool"),
                                ("skills", list(d.get("skills") or []), {s["name"] for s in store.list_skills()}, "skill")):
        add = [str(x) for x in args.get(f"add_{key}") or []]
        drop = [str(x) for x in args.get(f"remove_{key}") or []]
        bad = [x for x in add if x not in ok and not x.startswith("mcp")]
        if bad:
            raise ValueError(f"there's no {what} called {', '.join(bad)}")
        add = [x for x in add if x not in have]
        drop = [x for x in drop if x in have]
        if add or drop:
            new[key] = [x for x in have if x not in drop] + add
            said += ([f"gets the {what}s: {', '.join(add)}"] if add else []) + ([f"loses the {what}s: {', '.join(drop)}"] if drop else [])
    if not said:
        raise ValueError("say what to change: soul, add_tools, remove_tools, add_skills or remove_skills")
    return d, new, said


async def agent_edit(tb, agent: str, soul=None, add_tools: list | None = None, remove_tools: list | None = None,
                     add_skills: list | None = None, remove_skills: list | None = None) -> str:
    from . import fabric
    try:
        old, new, said = agent_change(tb.store, {"agent": agent, "soul": soul, "add_tools": add_tools, "remove_tools": remove_tools,
                                                 "add_skills": add_skills, "remove_skills": remove_skills})
    except ValueError as e:
        return f"[error] {e}"
    tb.store.save_subagent(new)
    fabric.audit_team(tb.store, "agent.write", f"agent:subagent/{old['name']}", "changed by your agent: " + "; ".join(said)[:600])
    if tb.broadcast:
        for t in ("agents", "fabric_defs"):
            with contextlib.suppress(Exception):
                await tb.broadcast({"type": t})
    return f"[changed] {old['name']} " + "; ".join(s if not s.startswith("is told") else "is told something new" for s in said) \
        + ". A new tool still passes the gate each time it is used."


# ---- apps ------------------------------------------------------------------------------------

async def app_list(tb) -> str:
    from . import together
    m = together.Map(tb.store)
    rows = {a["id"]: a for a in tb.store.list_apps()}
    if not rows:
        return "No apps yet."
    out = []
    for a in m.apps():
        back = together.of(tb.store, "app", a["id"], m)
        r = rows[a["id"]]
        out.append(f"- {a['name']}" + (f" (project {back['project']['title']})" if back["project"] else "")
                   + (f" (goal {back['goal']['title']})" if back["goal"] and not back["project"] else "")
                   + (f": {' '.join(str(r.get('description') or '').split())[:120]}" if r.get("description") else "")
                   + (". Waits for the person to approve what it uses" if r.get("manifest_status") == "proposed" else ""))
    return "\n".join(out)


# ---- what each says to a model -------------------------------------------------------------

def _p(**props) -> dict:
    need = [k for k, v in props.items() if v.pop("need", False)]
    return {"type": "object", "properties": props, "required": need}


def _s(text: str, need: bool = False, **kw) -> dict:
    return {"type": "string", "description": text, "need": need, **kw}


def _l(text: str) -> dict:
    return {"type": "array", "items": {"type": "string"}, "description": text}


SCHEMAS = [
    {"name": "project_create",
     "description": "Make a project in Bento: a website or landing page, a web or mobile product, a backend, a social channel, "
                    "an ad campaign, or anything else built over days with files. It gets a team, a git repository, a space that "
                    "remembers, and its missions, switched off. Use it when they ask for something to be built or run as a project, "
                    "and for a website they will keep; a small tool they use here is an app, not a project. Never make a folder of "
                    "your own instead. They see the plan and say yes first. Check project_list so you don't make a second one.",
     "parameters": _p(title=_s("what it is called", True),
                      kind=_s("saas (a web product with accounts and a database), landing (a website or a page), mobile, api, "
                              "social, ads, or custom", enum=["saas", "landing", "mobile", "api", "social", "ads", "custom"]),
                      goal=_s("what it should achieve, in their words"), audience=_s("who it is for"),
                      notes=_s("everything they already told you about it: product, prices, look, pages, limits"),
                      for_goal=_s("the goal of theirs it works towards, by its title. Left out, this chat's goal or the one it is "
                                  "plainly about; 'none' for none"),
                      company=_s("one of their companies to do it in. Left out, it gets a small team of its own"),
                      github={"type": "boolean", "description": "false keeps it on this computer even when GitHub is connected"})},
    {"name": "project_edit",
     "description": "Change a project: its name on screen, its brief, the goal it works towards, the apps that belong to it, who is "
                    "on its team, or something it should know. Give only what changes.",
     "parameters": _p(project=_s("its name, from project_list", True), title=_s("its name on screen"), goal=_s("what it should achieve"),
                      audience=_s("who it is for"), notes=_s("the brief's notes, whole"),
                      for_goal=_s("the goal it works towards, by title, or 'none'"), add_app=_s("an app of theirs that belongs to it"),
                      remove_app=_s("an app that doesn't"), add_person=_s("one of their agents by name, or a job title for someone new"),
                      person_does=_s("what someone new does"), department=_s("where they sit"), remove_person=_s("an agent to take off"),
                      learned=_s("a fact or decision its team should know"))},
    {"name": "company_status",
     "description": "Their companies, or one of them: what it does, its departments and who works there, and what each is doing now.",
     "parameters": _p(company=_s("its name; left out, all of them"))},
    {"name": "company_edit",
     "description": "Change what a company of theirs is called, does or is for.",
     "parameters": _p(company=_s("its name now; left out, the open one"), name=_s("a new name"), about=_s("one line on what it does"),
                      objective=_s("what it is for"))},
    {"name": "mission_status",
     "description": "What is being done: the missions out for their goals and the ones of their own, or one in full. Named a goal Bento "
                    "works on, it says what Bento thinks about it: read the part that answers the question.",
     "parameters": _p(mission=_s("a mission's name or #id, or a goal's; left out, all of them"),
                      part={"type": "string", "enum": ["now", "thinking", "research", "data", "knows", "ran"]})},
    {"name": "work_on_goal",
     "description": "Work towards a goal BY ITSELF: Bento studies, sets smaller goals, sends missions out and learns from each. "
                    "For work you and the agents do over days, not the person's own steps (goal_save) or one timed job "
                    "(create_flow). They see one card. Never invent where they start.",
     "parameters": _p(title=_s("a few words, a verb first, no date", True), target=_s("the finish in one sentence, clear enough to check. Their rules for how to do it are kept from their own words: don't repeat them here", True),
                      measure=_s("how it is counted, and from where, in one sentence", True), unit=_s("what is counted"),
                      from_n={"type": "number", "description": "now, if they said"}, to_n={"type": "number"}, due=_s("YYYY-MM-DD, if there is one"),
                      first=_s("its first step"), risks={"type": "array", "items": {"type": "string", "enum": ["money", "post", "message", "device", "outside"]}},
                      hours=_s("when that is open: 'mon-fri 09:15-15:30'"), company=_s("whose people, or none"),
                      services={"type": "array", "items": {"type": "string"}, "description": "connected ones to use"})},
    {"name": "mission_tell",
     "description": "Pass on what they said about a goal Bento works on, or one mission of it. Words alone are heard next; redirect: another way "
                    "(they confirm); rethink: all of it again; knows: a fact; skip: drop the step; stop: that mission; yes/no: what it asked. A new finish or date is goal_update.",
     "parameters": _p(mission=_s("the goal's name, or a mission's #id", True), say=_s("their words"),
                      action=_s("", enum=["redirect", "rethink", "next", "knows", "skip", "stop", "yes", "no", "pause", "resume", "wake"]))},
    {"name": "schedule_list", "description": "The schedules set up here, each with its id, when it runs and what it does.",
     "parameters": _p()},
    {"name": "schedule_change", "description": "Change, pause, resume or remove a schedule or a reminder. "
                                                       "To move one, change it: never make a second and remove the first.",
     "parameters": _p(schedule=_s("its id, or words only that one has", True),
                      action={"type": "string", "enum": ["change", "pause", "resume", "remove"], "need": True},
                      at_time={"type": "string"}, schedule_type={"type": "string"},
                      day=_s("for once: 'tomorrow', '2026-12-27'"),
                      interval_minutes={"type": "integer"}, weekday={"type": "integer"},
                      prompt={"type": "string"}, remind=_s("a reminder's words"))},
    {"name": "agent_list",
     "description": "Their specialists and what each is for, or one in full: what it is told, its tools, skills, brain and missions.",
     "parameters": _p(agent=_s("its name; left out, all of them"))},
    {"name": "agent_edit",
     "description": "Change one of their agents: what it is told, its tools or its skills. They see the change and say yes. Its brain is "
                    "set_agent_brain.",
     "parameters": _p(agent=_s("its name", True), soul=_s("what it is told, whole: it replaces what is there"),
                      add_tools=_l("tools to give it"), remove_tools=_l("tools to take away"), add_skills=_l("skills to give it"),
                      remove_skills=_l("skills to take away"))},
    {"name": "app_list", "description": "The apps made here, what each does, and the project or goal it is for.", "parameters": _p()},
]
