"""`bento setup` — the same onboarding arc, walked in a terminal.

This is not a terminal-shaped copy of the wizard. It reads the SAME catalogue
(`onboarding.STEPS`) and the same probe (`onboarding.state`), so a step is ticked
here for exactly the reason it is ticked in the browser: the machine has the
thing. Run the GUI wizard half way and finish it over SSH and you will pick up
where you left off, with the right steps already green.

Two properties follow from that and are worth protecting:

  * **There is no "terminal version" of a step to drift.** Where a step creates
    something — an agent, a flow, a job, an account — this calls the same
    function the HTTP route calls. Where it genuinely needs a screen (a
    wallpaper), it says so and sets what it can.
  * **A headless machine gets the whole arc.** That is the point: a Pi over SSH
    is exactly where a machine that works without you earns its keep, and it is
    exactly where there has never been a wizard.

The rail is drawn every time round the loop rather than after each action,
because re-probing is what keeps it honest — including for things changed from
somewhere else while you sit here.
"""

from __future__ import annotations

import asyncio
import getpass
from pathlib import Path
import shutil
import sys
import textwrap

from . import config as cfgmod
from . import onboarding as ob

TICK = {"done": "✓", "skipped": "–", "todo": "○"}


def _wrap(text: str, indent: str = "  ") -> str:
    """Wrap to the terminal, not to 80. A step blurb is a sentence somebody has to
    read to decide whether they want the thing, and an unwrapped one in an 80-column
    SSH window is a sentence nobody reads."""
    width = max(48, min(shutil.get_terminal_size((84, 24)).columns, 96)) - len(indent)
    return textwrap.fill(text, width, initial_indent=indent, subsequent_indent=indent)


def _ask(prompt: str, default: str = "") -> str:
    tag = f" [{default}]" if default else ""
    try:
        val = input(f"  {prompt}{tag}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""
    return val or default


def _yes(prompt: str, default: bool = True) -> bool:
    d = "y" if default else "n"
    return (_ask(f"{prompt} (y/n)", d) or d).lower().startswith("y")


def _save(cfg: dict) -> None:
    cfgmod.save_config(cfg)


# ---------------------------------------------------------------------------
# The rail
# ---------------------------------------------------------------------------

def _draw(st: dict, agent_name: str) -> None:
    print(f"\n▲ Set up {agent_name} — {st['done']} of {st['total']} done\n")
    for i, s in enumerate(st["steps"], 1):
        mark = TICK.get(s["status"], "○")
        detail = s["detail"] or s.get("waits", "")
        line = f"  {mark} {i:>2}  {s['title']:<32}"
        print(line + (f"  {detail}" if detail else ""))
    nxt = st["next"]
    print()
    if nxt:
        n = next(i for i, s in enumerate(st["steps"], 1) if s["id"] == nxt)
        print(f"  next: {n}. {ob.BY_ID[nxt].title}")
    if any(s.get("extra") for s in st["steps"]):
        print("  showing every step · a for only the ones in this setup")
    elif st.get("more"):
        print(f"  {len(st['more'])} more step(s) are not part of this setup · a shows them")
    print("  a number to do a step · s<n> to skip one · q to finish")


# ---------------------------------------------------------------------------
# The steps
# ---------------------------------------------------------------------------

def _step_shape(cfg, store) -> None:
    from . import jobs
    print("\n    1. One agent   an assistant that answers and keeps an eye on things")
    print("    2. A company   departments of agents, drafted from a sentence")
    cur = ob.shape_of(cfg)
    pick = _ask("Which", "2" if cur.get("shape") == "company" else "1")
    shape = "company" if pick.strip() in ("2", "c", "company") else "one"
    print("\n  Mostly for:  " + "   ".join(f"{i}. {p['label']}" for i, p in enumerate(jobs.PERSONAS, 1)))
    u = _ask("Which", "")
    use = jobs.PERSONAS[int(u) - 1]["id"] if u.isdigit() and 1 <= int(u) <= len(jobs.PERSONAS) else ""
    screen = _yes("Does this machine have a small screen of its own (a kiosk, a Pi)?", False)
    ob.set_shape(cfg, shape, use, screen)
    _save(cfg)
    n = len(ob.plan(cfg))
    print(f"  ✓ {'one agent' if shape == 'one' else 'a company'}: {n} steps. "
          f"`a` shows the rest any time.")


def _step_company(cfg, store) -> None:
    """The same draft the Office's Company panel and `bento company setup` make: the
    brain designs it from the sentence, the catalogue when nothing answers."""
    from . import accounts as _acc
    from . import company as co
    from . import executors as _ex
    from . import tools as _tools
    said = ob.outcome_of(cfg)
    desc = _ask("\n  What does your company do?", said.get("text", "") if said.get("kind") == "company" else "")
    if len(desc) < 3:
        return
    goal = _ask("What is it trying to achieve? (optional)")
    names = [t["name"] for t in _tools.TOOL_SCHEMAS]
    plan, how = {}, ""
    if _ex.has_brain(cfg):
        print("  drafting it, this can take a minute…")
        system, prompt = co.design_prompt(desc, names, goal)
        try:
            raw, who = asyncio.run(_ex.ask_once(cfg, system, prompt, timeout=240))
        except Exception:
            raw, who = "", ""
        plan, _ = co.read_plan(raw, names) if raw else ({}, [])
        how = f"designed by {who}" if plan and plan.get("departments") else ""
    if not how:
        raw_plan = co.from_words(desc, [])
        plan, _ = co.normalize(raw_plan, names)
        how = "filled in from the catalogue"
    if goal:
        plan["company"]["objective"] = goal
        if "work" not in plan:
            plan["work"] = co.work_from_words(goal, plan["departments"])
    accts = {k: bool(v.get("ready")) for k, v in _acc.readiness(cfg).items()}
    pv = co.preview(cfg, store, plan, accts)
    print(f"  {how[0].upper() + how[1:]}.")
    for d in pv["departments"]:
        print(f"    {d['name']:<14} " + ", ".join(p["name"] + (" (head)" if p["lead"] else "")
                                           for p in d["people"]))
    print(f"  {pv['new']} new agents, {pv['desks']} desks (each off until you switch it on).")
    for n in pv.get("notes") or []:
        print(_wrap(n, "    "))
    if not pv["fits"] or not _yes("Make it?"):
        print("  Nothing was changed.")
        return
    rep = co.apply(cfg, store, plan, accts)
    _save(cfg)
    co.record(store, f"company set up in bento setup: {', '.join(rep['departments'])}")
    print(f"  ✓ {len(rep['departments'])} departments, {len(rep['made'])} agents made")


def _step_name(cfg, store) -> None:
    v = _ask("\n  Name", cfg.get("agent_name") or "Bento")
    if not v:
        return
    cfg["agent_name"] = v
    _save(cfg)
    print(f"  ✓ it answers to {v} now")


def _step_model(cfg, store) -> None:
    """The brain, for somebody who has never set up an AI: the same three ways, steps to a key,
    key check and refusals as the browser's step (brainsetup.py)."""
    from . import brainsetup as bs
    from . import providers
    print()
    try:
        local = asyncio.run(providers.ollama_models(cfg["providers"]["ollama"]["base_url"]))
    except Exception:
        local = []
    plan = bs.local_plan()
    print("  Four ways:")
    print("    1. Free, in the cloud: sign in to Gemini, Groq or OpenRouter and paste the key. No card.")
    print("    2. A paid AI service: the smartest answers. You add a little credit and paste a key.")
    print("    3. Free, on this computer: " + (f"already here: {', '.join(local[:2])}." if local
                                            else plan["why"]))
    print("    4. Skip for now (Settings → AI providers, or `bento setup` again).")
    way = _ask("Which way", "3" if local else "1")
    if way == "4":
        return
    if way == "3":
        if not local and plan["fits"]:
            if not bs.ollama_installed():
                from . import setup as setupmod
                if not _yes("Install Ollama (MIT), which runs the model?", True) or not setupmod._offer_local_runtime():
                    print("  (not installed: choose an AI service, or try again later)")
                    return
            if _yes(f"Download {plan['model']} now (about {plan['size_gb']:g} GB)?", True):
                local = [plan["model"]] if _pull(cfg, plan["model"]) else []
        if local:
            for i, m in enumerate(local, 1):
                print(f"    {i}. {m}   on this computer, private and free")
            pick = _ask("Which one", "1")
            m = local[int(pick) - 1] if pick.isdigit() and 1 <= int(pick) <= len(local) else local[0]
            cfg["default_model"] = f"ollama/{m}"
            _save(cfg)
            print(f"  ✓ {cfg.get('agent_name') or 'Bento'} thinks with {m}, on this computer.")
            return
        print("  Nothing to run here yet, so a free service in the cloud it is.")
        way = "1"
    free = way != "2"
    got = _key_step(cfg, [g for g in bs.GUIDE if g["id"] in bs.FREE] if free else list(bs.GUIDE), free)
    if not (got and free):
        return
    left = [g for g in bs.GUIDE if g["id"] in bs.FREE and g["id"] != got["provider"]]
    if left and _yes("Free allowances run out, usually late in a busy day. Add a second free key "
                     f"({' or '.join(g['name'] for g in left)}) as a backup?", False):
        _key_step(cfg, left, True, backup=True)


def _key_step(cfg, offer: list, free: bool, backup: bool = False) -> dict | None:
    """Choose a service, follow its steps to a key, paste it, and keep it once it is checked:
    as the brain, or (`backup`) as the brain to fall back on when the first one's allowance runs out."""
    from . import brainsetup as bs
    for i, g in enumerate(offer, 1):
        tag = "  · free, no card" if free else ("  · free to start" if g["free"] else "")
        print(f"    {i}. {bs.label(g)}{tag}")
    pick = _ask("Which service", "1")
    g = offer[int(pick) - 1] if pick.isdigit() and 1 <= int(pick) <= len(offer) else offer[0]
    print(f"\n  Get a key: {g['key_url']}")
    for n, step in enumerate(g["steps"], 1):
        print(f"    {n}. {step}")
    print(f"  {g.get('allowance') if free and g.get('allowance') else g['cost']}\n  {bs.NOT_A_SUBSCRIPTION}")
    for _try in range(3):
        key = bs.clean_key(_ask("Paste the key (Enter to skip)"))
        if not key:
            print("  (nothing set: add one later with `bento setup` or in Settings)")
            return None
        got = asyncio.run(bs.check_key(g["id"], key, cfg, free=free))
        if got.get("ok"):
            prov = got["provider"]
            p = cfg.setdefault("providers", {}).setdefault(prov, {})
            p["api_key"], p["enabled"] = key, True
            if backup and cfg.get("default_model"):
                cfg["brain_fallbacks"] = bs.add_backup(cfg, prov, got["model"])
            else:
                cfg["default_model"] = f"{prov}/{got['model']}"
            _save(cfg)
            if got.get("moved"):
                print(f"  {got['moved']}")
            if backup:
                print(f"  ✓ The key works. {bs.label(bs.entry(prov))} ({got['model']}) answers when the first one can't.")
            else:
                print(f"  ✓ The key works. {cfg.get('agent_name') or 'Bento'} thinks with {got['model']}.")
            return got
        print(f"  ✗ {got.get('error')}")
    return None


def _pull(cfg, model: str) -> bool:
    """Download a model into Ollama with its progress on one line; True when it arrived."""
    import json as _json
    import httpx
    base = cfg["providers"]["ollama"]["base_url"]
    last = ""
    try:
        with httpx.stream("POST", f"{base}/api/pull", json={"model": model}, timeout=None) as r:
            for line in r.iter_lines():
                try:
                    d = _json.loads(line)
                except ValueError:
                    continue
                if d.get("error"):
                    print(f"\n  ✗ the download stopped: {d['error']}")
                    return False
                pct = f" {int(100 * d.get('completed', 0) / d['total'])}%" if d.get("total") else ""
                now = f"{d.get('status', '')}{pct}"
                if now != last:
                    print(f"\r  {now:<60}", end="", flush=True)
                    last = now
    except (httpx.HTTPError, OSError) as e:
        print(f"\n  ✗ couldn't reach Ollama ({type(e).__name__})")
        return False
    print()
    return True


def _step_fork(cfg, store) -> None:
    """Start life as a fork of somebody's shared agent — the arc's version of
    `bento agent fork`, through the same module and the same consent."""
    import json
    import os
    from pathlib import Path

    from . import agentbundle as ab
    src = _ask("Where is it? (a bento.agent.json path, URL, owner/repo — or blank to skip)")
    if not src.strip():
        print("  (nothing imported — `bento agent fork <source>` works any time)")
        return
    key = _ask("Peer key, if it is a hosted share (blank for a published file)")
    if key.strip():
        bundle, err = ab.fetch_peer(src.strip(), key.strip())
    else:
        p = Path(os.path.expanduser(src.strip()))
        bundle, err = ({}, "")
        if p.is_file():
            try:
                bundle = json.loads(p.read_text())
            except Exception as e:                             # noqa: BLE001
                err = f"{src} is not a bundle: {e}"
        else:
            import urllib.request
            last = ""
            for cand in ab.resolve_source(src.strip()):
                try:
                    with urllib.request.urlopen(cand, timeout=30) as r:
                        bundle = json.loads(r.read())
                        break
                except Exception as e:                         # noqa: BLE001
                    last = str(e)
            if not bundle:
                err = f"no shared agent at '{src}' ({last})"
    if err:
        print(f"  ✗ {err}")
        return
    pv = ab.fork_preview(bundle, store, cfg, source=src.strip())
    print(f"\n  {pv['name']}" + (f" — {pv['description']}" if pv["description"] else ""))
    print(f"  integrity: {pv['verify']['status']} · provenance: {pv['tofu']['status']}"
          f" · app scan: {pv['security']['verdict']}")
    for i in pv["items"]:
        print(f"    · {i['kind']}: {i['name']}" + ("  (skipped — exists)" if i["skipped"] else ""))
    print(f"  permissions written now: {pv['grants_written_now']} — enabling each "
          f"flow later is what grants")
    if pv["verify"]["status"] in ("checksum-mismatch", "bad-signature"):
        print(f"  ✗ not forking: {pv['verify']['note']}")
        return
    if not _yes("Fork it — everything disabled, nothing granted?"):
        return
    res = ab.fork(bundle, store, cfg, source=src.strip())
    if not res["ok"]:
        print(f"  ✗ {res['error']}")
        return
    _save(cfg)
    arr = res["arrival"]
    print("\n  What changed:")
    for c in arr["changed"]:
        print(f"    · {c['kind']}: {', '.join(c['names'])}"
              + (f" — {c['note']}" if c["note"] else ""))
    print("  What did not:")
    for u in arr["unchanged"]:
        print(f"    · {u}")
    print(f"\n  Test it:  bento ask "
          f"\"{arr['try_message'][:60]}…\"")


def _step_agent(cfg, store) -> None:
    d = ob.starter_agent(store)
    print(f"\n  {d['name']} — researches, verifies against a second source, and says "
          f"plainly when it could not find something.")
    print("  tools: " + " · ".join(d["tools"]))
    if not _yes("Create this agent?"):
        return
    store.save_subagent(d)
    print(f"  ✓ @{d['name']} exists — call it by name from any chat")


def _step_outcome(cfg, store) -> None:
    text = _ask("\n  In a sentence, what do you want to get done? (empty to pick from a list)")
    guess = ob.guess_outcome(text)
    kinds = list(ob.OUTCOMES)
    for i, w in enumerate(("Reach something      a goal, with a plan and today's step brought to you",
                           "Make something       a project, with a team and a repository",
                           "Have a small tool    an app on your desktop",
                           "Run a company        departments of agents, drafted from your sentence",
                           "Just ask             Bento answers it in chat",
                           "Just look around     nothing yet"), 1):
        print(f"    {i}. {w}")
    pick = _ask("Which", str(kinds.index(guess or ("ask" if len(text) > 1 else "look")) + 1))
    if not (pick.isdigit() and 1 <= int(pick) <= len(kinds)):
        return
    o = ob.set_outcome(cfg, kinds[int(pick) - 1], text)
    _save(cfg)
    print("  ✓ " + (f"Nothing to set up for that. Ask it: bento ask \"{o['text']}\"" if o["kind"] == "ask" and o["text"] else
                    "Nothing to set up for that. Say what you want in chat any time." if o["kind"] == "look"
                    else f"Next: {ob.BY_ID[ob.OUTCOMES[o['kind']]].title}"))


def _step_goal(cfg, store) -> None:
    """The plan `bento goals plan` makes, from the sentence they gave."""
    from . import executors as _ex
    from . import goals as gm
    said = _ask("\n  What do you want to reach?", ob.outcome_of(cfg).get("text") or "")
    if len(said) < 4:
        return
    print("  working out a plan, this can take a minute…")
    reply, _who, why = asyncio.run(_ex.ask_brain(cfg, gm.DRAFT_SYSTEM, gm.draft_prompt(cfg, store, said), timeout=150))
    d = (None if why else gm.read_draft(reply)) or gm.from_words(said)
    d = gm.preview(cfg, store, d)
    print(f"\n  {d['title']}" + (f", by {d['due']}" if d["due"] else ""))
    for s in d["plan"][:12]:
        print(_wrap(f"· {s['when'] or 'then'}: {s['title']}" + (f" ({s['owner_words']})" if s["owner_words"] else "")))
    if not d["plan"]:
        print("  No plan came back. Keep the goal and ask for one in chat.")
    if not _yes("Keep it?"):
        return
    g = gm.create(cfg, store, d["title"], target=d["target"], due=d["due"], start=d["start"], why=d["why"], plan=d["plan"],
                  company=d["company"], unit=d["unit"], from_n=d["from_n"], to_n=d["to_n"])["goal"]
    gm.hello(store, g["id"])
    gm.file_due(store)
    print("  ✓ Kept. Its next step comes to you on the day, and `bento goals` shows it.")


def _step_app(cfg, store) -> None:
    d = ob.starter_app(store)
    print(f"\n  {d['name']} — {d['description']}")
    print("  It goes on the desktop like any other app, and you can rewrite it from "
          "a sentence later in App Studio.")
    if not _yes(f"Create {d['name']}?"):
        return
    store.save_app(d["name"], "", d["description"], d["html"], note="setup")
    print(f"  ✓ {d['name']} exists — open it from the desktop or the launcher")


def _step_project(cfg, store) -> None:
    """What you want to make (projects.py): the same kinds and the same make as the Projects
    app, with a company of its own and the repository on GitHub when it's connected."""
    from . import config as cfgmod
    from . import gitlink, projtemplates
    from . import projects as pm
    kinds = projtemplates.catalogue()
    print()
    for i, k in enumerate(kinds, 1):
        print(f"    {i}. {k['label']:<24} {k['line']}")
    said = ob.outcome_of(cfg)
    g = said.get("project") or {}        # what the sentence already said
    pick = _ask("Which one", str(next((i for i, k in enumerate(kinds, 1) if k["id"] == g.get("kind")), 1)))
    if not (pick.isdigit() and 1 <= int(pick) <= len(kinds)):
        return
    k = kinds[int(pick) - 1]
    title = _ask("Its name", g.get("name") or "")
    if not title.strip():
        return
    gh = gitlink.status(cfg).get("connected")
    spec = {"name": pm.clean_name(title) if title else "", "title": title, "kind": k["id"],
            "brief": {"goal": _ask("What should it achieve", (said.get("text") if g else "") or k.get("goal") or "")},
            "team": {"mode": "new"}, "github": "new" if gh else "none"}
    try:
        pl = pm.plan(cfg, spec)
    except (pm.ProjectError, gitlink.GitError) as e:
        print(f"  ✗ {e}")
        return
    print()
    for st in pl["steps"]:
        print(_wrap(f"· {st}"))
    if not _yes("Make it?"):
        return
    res = pm.create(cfg, store, spec, on_step=lambda w: print(f"  … {w}"), surface="cli")
    cfgmod.save_config(cfg)
    if not res["ok"]:
        print(f"  ✗ {res['error']}")
        return
    p = res["project"]
    print(f"  ✓ {p['title']} is ready: {pm.folder_of(cfg, p)}. Its page is in Projects, or: bento project show {p['name']}")


def _step_flow(cfg, store) -> None:
    from . import flows as flowsmod
    roster = [s["name"] for s in store.list_subagents() if not s.get("builtin")]
    if not roster:
        print("  build an agent first — a flow needs somebody to delegate to")
        return
    d = ob.starter_flow(store, roster)
    print(f"\n  {d['name']} — {d['description']}")
    print(f"  roster: {', '.join(r['subagent'] for r in d['roster'])}")
    print("  may: " + ", ".join(d["permissions"]["tools"]))
    if not _yes("Create the flow?"):
        return
    flow, report = flowsmod.save(store, d)
    print(f"  ✓ {flow['name']} created — {(report.get('grants') or {}).get('added', 0)} "
          f"permissions granted")
    print(f"    run it with:  bento flow run {flow['name']} \"a topic\"")


def _step_schedule(cfg, store) -> None:
    """The same job catalogue as the Jobs app and `bento job` — one list, so what
    is set up here is editable everywhere else."""
    from . import jobs as jobsmod
    recipes = jobsmod.RECIPES
    print()
    for i, r in enumerate(recipes, 1):
        print(f"    {i}. {r.title:<26} {r.blurb}")
    pick = _ask("Which one", "1")
    if not (pick.isdigit() and 1 <= int(pick) <= len(recipes)):
        return
    r = recipes[int(pick) - 1]
    answers = {}
    for need in r.needs:
        if need.key == "deliver":
            ways = [d for d in jobsmod.deliveries(cfg)]
            print("\n  Where should it land?")
            for j, d in enumerate(ways, 1):
                print(f"    {j}. {d['label']:<12} {d['detail']}"
                      + ("" if d["ready"] else "   (not set up)"))
            got = _ask("Choice", "1")
            answers["deliver"] = (ways[int(got) - 1]["id"]
                                  if got.isdigit() and 1 <= int(got) <= len(ways)
                                  else "report")
            continue
        answers[need.key] = _ask(need.label, str(need.default or ""))
    try:
        prev = jobsmod.preview(cfg, store, r.id, answers)
    except ValueError as e:
        print(f"  {e}")
        return
    # The same computation the browser's consent screen runs — `jobs.preview` is
    # `install` one step short of the write, so what is printed here cannot drift
    # from what gets saved.
    print("\n  What you are agreeing to:")
    for t in prev.get("triggers", []):
        c = t.get("config") or {}
        if c.get("type") == "daily":
            print(f"    · runs every day at {c.get('at')}")
        elif c.get("type") == "interval":
            print(f"    · runs every {c.get('minutes')} minutes")
        elif t.get("kind") == "os_event":
            print("    · runs when something changes in that folder")
    for path in prev.get("reads", []):
        print(f"    · reads {path} — and nothing else")
    print(f"    · delivers by: {(prev.get('delivery') or {}).get('label', 'report')}")
    print(f"    · {len(prev.get('grants', []))} permissions, all revocable "
          f"with `bento audit` / the Permissions app")
    if not _yes("Set it up?"):
        return
    res = jobsmod.install(cfg, store, r.id, answers)
    _save(cfg)
    print(f"  ✓ {res['flow']['name']} — runs {res.get('next') or 'when you say so'}")


def _step_channel(cfg, store) -> None:
    """Telegram only, and that is deliberate.

    Pairing WhatsApp means scanning a QR code, which a terminal can print but a
    headless SSH session usually cannot show anybody. So this does the one that
    works entirely with a pasted token, and points at the other rather than
    starting something that will strand somebody half way.
    """
    print("\n  Telegram — message @BotFather, /newbot, and paste the token here.")
    print("  WhatsApp needs a QR scan; `bento channels` sets it up on a machine "
          "with a screen.")
    tok = _ask("Bot token (blank to leave it)")
    if not tok:
        return
    tg = cfg.setdefault("telegram", {})
    tg["bot_token"], tg["enabled"] = tok, True
    cfg.setdefault("channels", {}).setdefault("telegram", {})["enabled"] = True
    _save(cfg)
    print("  ✓ token saved. Start the server, then send /start to your bot —")
    print("    the first person to do that becomes its owner, and nobody else "
          "gets through.")


def _step_crew(cfg, store) -> None:
    """The crew and the office, in a terminal: the faces are the same pixels (half
    blocks), the office is the same plan. What a terminal cannot show is the office
    at work — it says where that is rather than pretending."""
    import os as _os
    from . import avatars, office
    people = avatars.ensure(store, cfg)
    colour = sys.stdout.isatty() and not _os.environ.get("NO_COLOR")
    print("\n  Your crew:")
    if colour:
        row = people[:6]
        faces = [avatars.terminal(p["recipe"], crop="face") for p in row]
        for ln in range(len(faces[0])):
            print("    " + "  ".join(f[ln] if f[ln].strip() else " " * 14 for f in faces))
        print("    " + "  ".join(("you" if p["key"] == avatars.ME else p["label"])[:14].center(14) for p in row))
    else:
        for p in people:
            print(f"    {('you' if p['key'] == avatars.ME else p['label']):<14} {p.get('about', '')}")
    print("\n  The office they work in:")
    styles = list(office.STYLES)
    for i, k in enumerate(styles, 1):
        print(f"    {i}. {office.STYLES[k]['label']:<16} {office.STYLES[k]['blurb']}")
    pick = _ask("Style", "1")
    style = styles[int(pick) - 1] if pick.isdigit() and 1 <= int(pick) <= len(styles) else office.DEFAULT_STYLE
    name = _ask("Name on the door", office.current(cfg)["name"])
    out = ob.crew(cfg, store, style, name)
    _save(cfg)
    office.record(store, "office created in setup: " + office.describe(out["office"]))
    print("  ✓ " + office.describe(out["office"]))
    print("    Watch them work in the desktop's Office app; `bento office` shows the plan here.")


def _step_screen(cfg, store) -> None:
    """The screen's face, from a terminal. The desktop and the kiosk are drawn on the
    screen plugged into the machine, so a terminal chooses it and says where it shows."""
    from . import face as facemod
    print("\n  What should this machine's own screen show?")
    print("    1. The desktop        windows, apps and the dock")
    print("    2. A kiosk            the Office full screen, listening for its name")
    pick = _ask("Choice", "2" if facemod.kiosk(cfg) else "1")
    kiosk = pick.strip() == "2"
    print("\n  Who is drawn: 1. auto (only your agent in Light mode)  2. only your agent  3. the whole crew")
    b = {"1": "auto", "2": "on", "3": "off"}.get(_ask("Choice", "1").strip(), "auto")
    ok, msg = facemod.set_face(cfg, kiosk=kiosk, buddy=b)
    if not ok:
        print(f"  {msg}")
        return
    _save(cfg)
    facemod.record(store, "chosen in setup (terminal): " + msg)
    print("  ✓ " + msg)
    print("    It shows on the screen plugged into this machine, the next time its page loads.")


def _step_voice(cfg, store) -> None:
    """The wake command, proven from a terminal: record here, understand here, check the
    wake word. The same evidence the page writes (face.heard), so the step ticks for the
    same reason in both places."""
    from . import face as facemod
    from . import hearing
    st = hearing.status(cfg)
    print("\n  " + st["line"])
    word = _ask("Wake word of your own (blank for just its name)", facemod.wake_word(cfg))
    ok, msg = facemod.set_face(cfg, wake_word=word)
    if not ok:
        print(f"  {msg}")
        return
    _save(cfg)
    words = facemod.wake_words(cfg)
    if not st["engine"] or st["engine"] == "browser":
        st = _hear_fix(cfg, st)
    if not st["engine"] or st["engine"] == "browser":
        print(_wrap("This terminal cannot check the microphone: nothing here turns speech into text "
                    "for it. Do this step on the machine's screen, or run it again once a voice key or "
                    "whisper.cpp is here."))
        return
    if not hearing.recorder() and _offer_component("alsa-utils"):
        pass
    if not hearing.recorder():
        print(_wrap("There is no recorder here (arecord, rec or parecord). On a Raspberry Pi: "
                    "sudo apt install alsa-utils, then run this step again. Or do it on the screen."))
        return
    for _attempt in range(3):
        if not _yes(f"Ready? Say “{words[0]}, what time is it?” right after you press Enter", True):
            return
        print("  ● listening for 5 seconds…")
        try:
            wav = hearing.record(5)
            text = asyncio.run(hearing.transcribe(cfg, wav))
        except hearing.HearError as e:
            print(f"  {e}")
            continue
        got = facemod.addressed(text, words) if text else None
        if got:
            facemod.mark_heard(cfg, text, got[0], st["engine"])
            _save(cfg)
            facemod.record(store, f"heard the wake word “{got[0]}” ({st['engine']}, terminal)")
            print(f"  ✓ heard “{text}”. The wake word works.")
            _voice_print(cfg, words[0])
            return
        print(f"  I heard “{text or '(nothing)'}”, but not " + " or ".join(f"“{w}”" for w in words) + ".")
    print("  Three tries. `bento face test` tries again any time.")


def _voice_print(cfg, word: str) -> None:
    """After the wake word works: record the person's voice, so only they wake the screen
    (voiceprint.py). On a machine with accounts each person does it on the screen, signed
    in: a terminal has no sign-in, and a print must not be made for somebody else."""
    from . import hearing, users as usersmod, voiceprint
    if usersmod.enabled():
        print(_wrap("To have only your voice wake it, record your voice print on the screen while "
                    "signed in: Settings → Voice → Listening."))
        return
    if not _yes("Record your voice, so only you wake it?", True):
        return
    if not voiceprint.ready() and not _offer_component(voiceprint.COMPONENT):
        return
    home = cfgmod.AGENTOS_HOME
    voiceprint.forget(home)
    tries = 0
    while not voiceprint.enrolled(home) and tries < 6:
        tries += 1
        input(f"  Press Enter, then say “{word}, good morning.” ")
        print("  ● listening for 4 seconds…")
        try:
            got = voiceprint.enroll(home, hearing.record(4))
        except (voiceprint.PrintError, hearing.HearError) as e:
            print(f"  {e}")
            continue
        print(f"  ✓ {got['samples']} of {got['need']}")
    if voiceprint.enrolled(home):
        cfg["voiceprint"] = {"only": True}
        _save(cfg)
        print(_wrap("✓ Your voice print is saved. Only your voice wakes this screen. It is a filter, "
                    "not a lock: `bento face print forget` deletes it."))


def _hear_fix(cfg, st) -> dict:
    """Nothing here understands speech: offer the fixes the screen offers. A free Groq or Gemini
    key (saved under AI providers, checked first, the brain left alone), a voice key (saved under
    Voice, so it also makes the agents speak), or whisper.cpp built here."""
    import asyncio

    from . import brainsetup as bs
    from . import hearing, speech
    print(_wrap("Nothing here understands speech yet. A free Groq or Gemini key is the quickest way "
                "(no card). A voice service key (ElevenLabs, OpenAI or Google Cloud) hears as well as "
                "speaks, and whisper.cpp understands it on this machine for free."))
    pick = _ask("1 = a free Groq or Gemini key, 2 = a voice key, 3 = install whisper.cpp, Enter = skip", "")
    if pick == "1":
        pid = {"1": "groq", "2": "google"}.get(_ask("Which? 1 Groq, 2 Gemini", "1"), "groq")
        g = bs.entry(pid)
        print(f"  Get a key: {g['key_url']}")
        key = bs.clean_key(getpass.getpass(f"  {g['name']} API key (not shown): "))
        if key:
            got = asyncio.run(bs.check_key(pid, key, cfg))
            if got.get("ok"):
                p = cfg.setdefault("providers", {}).setdefault(got["provider"], {})
                p["api_key"], p["enabled"] = key, True
                _save(cfg)
                print(f"  ✓ saved under AI providers. {bs.entry(got['provider'])['name']} understands speech now.")
            else:
                print(f"  ✗ {got.get('error')}")
    elif pick == "2":
        eng = {"1": "elevenlabs", "2": "openai", "3": "google"}.get(
            _ask("Which service? 1 ElevenLabs, 2 OpenAI, 3 Google Cloud", "1"), "elevenlabs")
        key = getpass.getpass(f"  {hearing.TITLES[eng]} API key (not shown): ").strip()
        if key:
            speech.save(cfg, {"engine": eng, "keys": {eng: key}})
            _save(cfg)
            print(f"  ✓ saved under Voice. Your agents speak with {hearing.TITLES[eng]} too.")
    elif pick == "3":
        _offer_component("whisper-cpp")
    st = hearing.status(cfg)
    print("  " + st["line"])
    return st


def _offer_component(cid: str) -> bool:
    """Install one components.py entry here, licence and command in view, on a yes."""
    from . import components
    row = next((r for r in components.catalog() if r["id"] == cid), None)
    if not row or row["installed"]:
        return bool(row)
    if not row["available"]:
        print(_wrap(f"{row['title']} can't be installed from here: {row['reason']}"))
        return False
    print(_wrap(f"{row['title']} ({row['licence']}). {row['unlocks']}"))
    if not _yes("Install it now?", True):
        return False
    print("  installing… this can take a few minutes")
    res = asyncio.run(components.install(cid))
    print("  " + ("✓ " if res.get("ok") else "") + str(res.get("message") or "")[-300:])
    if res.get("needs_terminal") and res.get("command"):
        print(f"    {res['command']}")
    return bool(res.get("ok"))


def _step_look(cfg, store) -> None:
    """A terminal can pick a theme; it cannot show you one.

    So it sets what it can and says what it cannot, rather than pretending or
    silently leaving the step un-doable from here.
    """
    themes = ["bento", "midnight", "aurora", "paper", "terminal"]
    print("\n  Theme (the desktop reads this the next time it loads):")
    for i, t in enumerate(themes, 1):
        print(f"    {i}. {t}")
    pick = _ask("Choice", "1")
    d = cfg.setdefault("desktop", {})
    if pick.isdigit() and 1 <= int(pick) <= len(themes):
        d["theme"] = themes[int(pick) - 1]
    d["voice_tts"] = _yes("Speak replies aloud in the desktop UI?", False)
    _save(cfg)
    print(f"  ✓ theme {d.get('theme', 'default')}, voice "
          f"{'on' if d['voice_tts'] else 'off'}")
    print("    Wallpapers need a screen — Settings → Appearance, or the "
          "Personalize app.")


def _step_registry(cfg, store) -> None:
    """The Bento Registry: browsing needs nothing, publishing needs a sign-in and this machine."""
    from . import registryhub as hub
    st = hub.status()
    if st["registered"]:
        print(f"\n  ✓ publishing as {st['handle']} from {st['machine']}")
        return
    print(_wrap("Anyone can browse and install from the Bento Registry (`bento registry browse`). "
                "To publish your own, sign in with your email and register this machine."))
    if not _yes("Sign in to publish?", False):
        return
    try:
        if not st["signed_in"]:
            email = _ask("Your email", "")
            out = hub.start_login(email)
            print(f"  a code is on its way to {out['to']}")
            st = hub.finish_login(_ask("The code from the email", ""), email)
        if not st["handle"]:
            st = hub.set_handle(_ask("Publisher name (lower case, shown on what you publish)", ""))
        st = hub.register_machine(_ask("A name for this machine", ""))
        print(f"  ✓ publishing as {st['handle']} from {st['machine']}")
    except hub.HubError as e:
        print(f"  {e}. You can do it later: bento registry login")


def _step_copy(cfg, store) -> None:
    """A copy somewhere else (offsite.py): said, and made here if the person wants a file now."""
    from . import offsite
    o = offsite.state(cfg=cfg)
    print("\n  " + o["line"])
    if o["level"] == "ok":
        return
    print(_wrap("Three ways, each sealed: a cloud standby (`bento standby`), a storage bucket "
                "(`bento cloud`), or a backup file you keep on another disk."))
    if not _yes("Make a backup file now?", False):
        return
    dest = _ask("Where (a folder on another disk is best)", str(Path.home()))
    try:
        pw = getpass.getpass("  Passphrase (the only way to open it): ")
        pw2 = getpass.getpass("  The same again: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if pw != pw2:
        print("  The two passphrases are different. Nothing was made.")
        return
    from . import backup as bk
    p = Path(dest).expanduser()
    if p.is_dir():
        p = p / bk.default_name()
    try:
        m = bk.create(p, pw)
    except bk.BackupError as e:
        print(f"  {e}")
        return
    offsite.note_made(m["size"], str(m["path"]))
    print(f"  ✓ {m['path']}. Keep it on another disk: a copy on this one is lost with it.")


def _step_account(cfg, store) -> None:
    """Accounts from a terminal, which is where a headless machine needs them.

    The same credentials are the remote ones: there is no separate passphrase to
    invent, so this says that here rather than letting somebody discover it.
    """
    from . import users as usersmod
    people = usersmod.list_users()
    if people:
        print("\n  " + ", ".join(f"{u['name']} ({u['role']})" for u in people))
    else:
        # A name, as the browser asks for: "Username: Dana" was refused for its capital letter.
        display = _ask("Your name")
        if not display:
            print("  Setup starts with your account. `bento setup` asks again.")
            return
        name = _ask("You'll sign in as", usersmod.name_from(display)).strip().lower()
    if people:
        print(_wrap("They sign in with this username and password, here and from a phone."))
        name = _ask("Username (blank to add nobody)")
        if not name:
            return
    problem = usersmod.name_problem(name)
    if problem:
        print(f"  {problem}")
        return
    if people:
        display = _ask("Display name", name)
    try:
        pw = getpass.getpass("  Password (at least 8 characters, it doesn't show as you type): ")
    except (EOFError, KeyboardInterrupt):
        print()
        return
    role = "executor"
    if people:
        role = "admin" if _ask("Role (executor/admin)", "executor").lower().startswith("a") \
            else "executor"
    try:
        u = usersmod.create(name, pw, role=role, display=display)
    except ValueError as e:
        print(f"  {e}")
        return
    print(f"  ✓ {u.get('display') or u['name']}, you're in." if not people else f"  ✓ {u['name']} ({u['role']})")
    if not people:
        # The rest of this session is theirs. Two reasons, and the second is a bug
        # if it is left out: it is what somebody means by "this machine is mine
        # now", and without it the next `save_config` from this terminal writes the
        # whole config — agent name, channels, theme — straight back into the
        # MACHINE file that `adopt` just stripped, handing it to the next person
        # who signs up. `run()` re-resolves the pair each time round the loop.
        usersmod.set_current(u["id"])


HANDLERS = {
    "shape": _step_shape, "company": _step_company, "outcome": _step_outcome, "goal": _step_goal,
    "name": _step_name, "model": _step_model,
    "fork": _step_fork, "app": _step_app, "project": _step_project,
    "agent": _step_agent, "crew": _step_crew, "screen": _step_screen, "voice": _step_voice,
    "flow": _step_flow, "schedule": _step_schedule,
    "channel": _step_channel, "look": _step_look, "registry": _step_registry, "copy": _step_copy, "account": _step_account,
}


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------

def news(cfg, store) -> int:
    """`bento setup --news`: the steps this machine has not met yet (onboarding.NEWS),
    offered once. Run by `bento update` after it restarts, in a fresh process, because
    the process that pulled the code imported the old one."""
    if ob.needs_account(cfg):
        # a machine set up before the account was asked for is asked once it updates
        print(f"\n{'─' * 60}\n  ◱ Make your account")
        print(_wrap("Bento now starts with an account: yours, an admin, with a password that "
                    "works here and from your phone. Everything on this machine becomes yours."))
        try:
            _step_account(cfg, store)
        except (EOFError, KeyboardInterrupt):
            print("\n  (left it) `bento setup` asks again, and so does the page")
    steps = ob.news(cfg, store)
    for step in steps:
        ob.news_seen(cfg, step["id"])
        _save(cfg)
        print(f"\n{'─' * 60}\n  New in this version: {step['icon']} {step['title']}")
        try:
            HANDLERS[step["id"]](cfg, store)
        except (EOFError, KeyboardInterrupt):
            print("\n  (left that one) `bento setup` has it any time")
    return len(steps)


def _guided(machine) -> bool:
    """The questions one after another, which is what setting up a new machine is: the menu that was
    here asked for a step number before it had asked anything else. True when there is nothing left
    to choose from, so the menu isn't shown. Stopping (Enter on your name, Ctrl-C) leaves the menu."""
    from . import users as usersmod
    seen: set = set()
    while True:
        cfg, store = usersmod.resolve(*machine)
        st = ob.state(cfg, store)
        todo = [s for s in st["steps"] if s["status"] == "todo" and not s["blocked"] and s["id"] not in seen]
        if not todo:
            return not ob.needs_account(cfg)
        step = todo[0]
        seen.add(step["id"])
        at = next(i for i, s in enumerate(st["steps"], 1) if s["id"] == step["id"])
        print(f"\n{'─' * 60}\n  {at} of {st['total']}   {step['title']}\n")
        print(_wrap(step["blurb"]))
        try:
            HANDLERS[step["id"]](cfg, store)
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if ob.needs_account(cfg) and step["id"] == "account":
            return False


def run(cfg=None, store=None, guide: bool = False) -> None:
    if cfg is None:
        cfg = cfgmod.load_config()
        cfgmod.ensure_dirs(cfg)
    if store is None:
        from .memory import Store
        store = Store(cfgmod.DB_PATH)

    # Every handler is present, checked here rather than discovered when somebody
    # types the number: a step in the catalogue with nothing behind it in the
    # terminal is exactly the silent gap the three-faces rule exists to prevent.
    missing = [s.id for s in ob.STEPS if s.id not in HANDLERS]
    if missing:                                              # pragma: no cover
        print(f"  (no terminal handler for: {', '.join(missing)})")

    from . import users as usersmod
    machine = (cfg, store)
    show_all = False
    if guide and not cfg.get("setup_complete"):
        guide = _guided(machine)
    else:
        guide = False
    while not guide:
        # Re-resolved every pass, not bound once: the account step can change WHO
        # this session is half way through the arc, and the steps after it must
        # then be configuring that person rather than the machine.
        cfg, store = usersmod.resolve(*machine)
        st = ob.state(cfg, store, show_all=show_all)
        _draw(st, cfg.get("agent_name") or "your agent")
        if st["finished"]:
            print("\n  Everything is answered. `q` writes that down and leaves.")
        raw = _ask("Step", st["next"] and str(
            next(i for i, s in enumerate(st["steps"], 1) if s["id"] == st["next"])) or "q")
        if not raw or raw.lower() in ("q", "quit", "done", "exit"):
            break
        if raw.lower() == "a":
            show_all = not show_all
            continue
        skip = raw.lower().startswith("s") and raw[1:].strip().isdigit()
        num = raw[1:].strip() if skip else raw
        if not num.isdigit() or not (1 <= int(num) <= len(st["steps"])):
            print("  a step number, `s` and a number to skip it, or `q`")
            continue
        step = st["steps"][int(num) - 1]
        if skip:
            try:
                ob.skip(cfg, step["id"])
                _save(cfg)
                print(f"  – {step['title']} skipped — `bento setup` offers it again")
            except ValueError as e:
                print(f"  {e}")
            continue
        if step["blocked"]:
            print(f"  {step['title']} comes {step.get('waits') or 'later'}")
            continue
        if step["status"] == "skipped":
            ob.unskip(cfg, step["id"])
        print(f"\n{'─' * 60}\n  {step['icon']} {step['title']}")
        print(_wrap(step["blurb"]))
        print(_wrap(f"You will end up with: {step['produces']}"))
        try:
            HANDLERS[step["id"]](cfg, store)
        except (EOFError, KeyboardInterrupt):
            print("\n  (left that one)")
        except Exception as e:                               # pragma: no cover
            print(f"  that did not work: {type(e).__name__}: {e}")

    if ob.needs_account(cfg):
        print("\n  Setup isn't finished: it starts with your account. "
              "`bento setup` picks it up again.")
        return
    cfg, store = usersmod.resolve(*machine)
    thinks = any(s["id"] == "model" and s["status"] == "done" for s in ob.state(cfg, store, show_all=True)["steps"])
    cfgmod.mark_setup_complete(cfg)
    if not thinks:
        print("\n! Your account is ready. Bento has no brain yet, so it can't answer.")
        print("  Add one when you're ready:   bento setup\n")
        return
    print("\n✓ Bento is set up.")
    print("  Talk to it here:       bento tui")
    print("  Or in a browser:       bento")
    print("  One question:          bento ask \"what can you do?\"")
    print("  Change any of this:    bento setup\n")
