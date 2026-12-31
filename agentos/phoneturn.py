"""Who answers a message that came from a phone, for Telegram and WhatsApp alike.

Each bridge had its own copy of this, and the two drifted from the desktop's chat turn
(`server._run_chat`) one seam at a time: no brain fallback (a usage limit or a lapsed
sign-in just failed, on the surfaces where nobody is watching), no huddle (`@a @b …`), a
specialist or a department addressed by name ran without the thread it was addressed in,
a turn on an agent CLI was missing from Usage, and a photo never reached the brain. One
function now, so the next thing a chat turn learns is learned once for both phones.

GUI: the desktop's own turn is `server._run_chat`, which streams; this is its twin for a
surface with no event stream. TUI: the terminal chat goes through the server's socket and
so through `_run_chat`. SUI: nothing here touches a window.
"""
from __future__ import annotations

NO_TEXT = "(done — no text output)"


async def answer(store, cfg: dict, toolbox, *, cid: str, text: str, surface: str, emit, approver,
                 note: str = "", images: tuple = (), on_run=None, steerable: bool = False,
                 tell=None, mine: bool = True) -> dict:
    """One turn for the message just saved as the conversation's last.

    Returns {"reply", "steps", "meta"}; the caller saves and sends it. `note` goes in
    front of the message for the built-in loop (what the channel is). `on_run` is handed
    the CLI run so the bridge can steer it; `tell(sentence)` says something on the phone
    while the turn is still going (a fallback)."""
    from . import executors as execmod
    from . import fabric as fabricmod
    from . import fallback as fb
    from . import knowledge as _k
    from . import usage as _usage
    control = getattr(toolbox, "fabric", None)
    prior = store.get_messages(cid)[:-1]
    # '@both …' (or every question, when the person chose so): the lead asks its other self
    # the same and shows both answers (twin.py), as at the desk
    from . import twin as _twin
    both, text = _twin.wants_opinion(cfg, text) if control else (False, text)
    huddle = fabricmod.parse_huddle(store, text) if control else None
    mention = fabricmod.parse_mention(store, text, cfg) if control and not huddle else None
    from . import company as _company
    dept = None
    if control and not (huddle or mention):
        dept = _company.parse_department(cfg, store, text)
        if dept:
            from . import dispatch as _dispatch
            _dispatch.person_named(store, dept[1], dept[0]["name"])
    if control and text.startswith("@") and not (huddle or mention or dept):
        # '@Acme …' from a phone: asked on the phone, and the rest is answered there
        co_turn = await fabricmod.company_turn(control, cfg, store, text, surface, approver, cid)
        if co_turn and co_turn["reply"]:
            return {"reply": co_turn["reply"], "steps": [], "meta": {"company": co_turn["company"]}}
        if co_turn:
            if co_turn.get("status") and tell:
                await tell(f"▦ {co_turn['status']}.")
            text = co_turn["rest"]
            huddle = fabricmod.parse_huddle(store, text)
            mention = fabricmod.parse_mention(store, text, cfg) if not huddle else None
            if not (huddle or mention):
                dept = _company.parse_department(cfg, store, text)
    # whoever is addressed by name reads the thread they were addressed in
    thread = execmod.thread_note(prior, cfg.get("agent_name") or "Aria") if (huddle or mention or dept) else ""

    def asked(task: str) -> str:
        return task + (("\n\n" + thread) if thread else "")

    _k.turn_started()
    try:
        if dept:        # '@Sales …' from the phone is a task for that department
            d, task = dept
            reply = await fabricmod.department_reply(control, d["name"], asked(task), cid, approver, surface)
            return {"reply": reply, "steps": [], "meta": {"department": d["name"]}}
        if huddle:      # '@a @b …' from the phone convenes them, as it does at the desk
            names, topic = huddle

            async def say(e):
                await emit({"type": "agent_say", **e})
            await emit({"type": "turn_start", "model": "huddle", "huddle": names})
            res = await control.huddle(names, asked(topic), conversation_id=cid, say=say, approver=approver)
            return {"reply": res["text"], "steps": [], "meta": {"huddle": res["agents"]}}
        if mention:     # '@researcher …' goes straight to that specialist
            defn, task = mention
            res = await control.run_subagent(defn, task, context=thread, conversation_id=cid,
                                             approver=approver)
            usage = res.get("usage") or {}
            _usage.turn(store, cfg, res.get("model") or "", {"input": usage.get("in", 0),
                          "output": usage.get("out", 0)}, surface=surface, conversation_id=cid)
            return {"reply": f"@{defn['name']} · {res['status']}\n\n"
                             + (res["content"] or res["fault"] or "(no output)"),
                    "steps": res["steps"], "meta": {}}

        # The lead, on whatever brain this machine runs on; and when that brain isn't
        # available, the next one on the person's list (fallback.py), as at the desk.
        engine, model, exec_model = execmod.resolve_engine(cfg), cfg.get("default_model") or "", ""
        tried: list = []
        from . import chatgoal
        if mine:                    # the goal this is about, as at the desk; a phone's chat is about whichever was named last
            try:
                chatgoal.hear(cfg, store, cid, text)
            except Exception:       # noqa: BLE001
                pass
        # a question or a step this phone was just sent (goalnews.py) isn't in the conversation
        from . import goalnews as _news
        # only the owner answers what a goal said: in a group it talks in, somebody else's words are theirs (`mine`)
        told = _news.heard(store, cid, surface) if mine else ""
        while True:
            errors: list = []

            async def sink(ev, _errors=errors):
                if isinstance(ev, dict) and ev.get("type") == "error":
                    _errors.append(str(ev.get("message") or ""))
                await emit(ev)
            said = (_twin.opinion_note(cfg, "mcp__bento__" if engine != "aria" else "") + text) if both else text
            if engine != "aria":
                said = told + said
            out = await (_on_cli(store, cfg, toolbox, engine, exec_model, cid, said, surface, sink,
                                 approver, prior, images, on_run, steerable) if engine != "aria"
                         else _built_in(store, cfg, toolbox, model, cid, said, surface, sink, approver,
                                        told + note, images, errors))
            nxt = fb.after(cfg, tried, engine, model, errors, out["said"])
            if not nxt:
                break
            why = next((e for e in errors if e.strip()), out["said"])[:160]
            line = f"{tried[-1]} isn't available right now ({why}). Asking {fb.words(nxt)} instead…"
            try:
                store.log("turn", line, {"conversation_id": cid, "fallback": fb.request(nxt)})
                if tell:
                    await tell(line)
            except Exception:
                pass
            engine = nxt["executor"]
            model, exec_model = (nxt["model"], "") if engine == "aria" else (model, nxt.get("model") or "")
        _usage.turn(store, cfg, out["model"], out["tokens"], surface=surface, conversation_id=cid,
                      cost_usd=out.get("cost_usd"))
        card = None
        if mine:
            try:
                card = chatgoal.after(cfg, store, cid, text, out["steps"])
            except Exception:       # noqa: BLE001
                pass
        return {"reply": out["said"] or NO_TEXT, "steps": out["steps"], "meta": {**out["meta"], **({"goal": card} if card else {})}}
    finally:
        _k.turn_ended()


def waits(store, cfg: dict, channel: str, chat: str, cid: str, meta: dict) -> dict | None:
    """What goes after an answer about a goal: the thing it waits for, with the buttons or numbers that answer it."""
    from . import chatgoal, goalnews
    keep = (meta or {}).get("goal") or {}
    if not keep.get("id") or keep.get("twin"):
        return None
    try:
        got = chatgoal.card(cfg, store, keep["id"], cid) or {"waits": []}
        keys = ["mission:" + w["ask"]["id"] for w in got["waits"] if w.get("ask")]
        by = {i["key"]: i["id"] for i in store.brief_items(limit=80) if i["state"] in ("open", "later")}
        items = [by[k] for k in keys if k in by] + [w["brief"]["id"] for w in got["waits"] if w.get("brief")]
        return goalnews.again(store, channel, chat, items) if items else None
    except Exception:                                                # noqa: BLE001
        return None


async def brief_answer(bridge, bid: str, action: str, choice: str = "", who=None) -> str:
    """A Brief item answered from a phone, by a button or a number: what the desktop's own buttons do, and one
    line saying what happened. Raises ValueError with the reason when it can't be answered any more. `who` is
    where a longer answer goes. Telegram's buttons and WhatsApp's numbers both end here."""
    import asyncio

    from . import brief as briefmod
    from . import goals as goalsmod
    store, fab = bridge.store, getattr(bridge.toolbox, "fabric", None)
    before = store.brief_get(bid) or {}
    if before and before["state"] not in ("open", "later"):
        # another phone or the desk was first: a second tap must not answer it again
        raise ValueError(f"That was already answered{': ' + before['decision'] if before.get('decision') else ''}.")
    run_id = briefmod.parked_run(before) if action == "decide" and fab is not None else ""
    if run_id:
        # a mission waiting for this answer: the same rule as the desktop's route, and the run
        # carries on behind the poll loop
        got = fab.answer_parked(run_id, briefmod.allows(before, choice))
        if not got["ok"]:
            store.brief_set(bid, state="done")
            raise ValueError(got["why"])
    item = briefmod.act(store, bid, action, choice)
    title, more = item.get("title", ""), ""
    goal_hit = goalsmod.brief_acted(bridge.cfg, store, item, action, choice)
    from . import pursuit
    pursuit.soon()                                   # an answer from a phone moves its goal now, not at the next minute's look
    if goal_hit is not None and goal_hit.get("goal"):
        # the goal's plan is looked at in the background when the answer calls for it
        # (server._goals_tick); here the person hears what is next
        v = goalsmod.view(store, goal_hit["goal"], bridge.cfg)
        if v["next"] and action in ("done", "decide"):
            more = f"\nNext: {v['next']['title']}" + (f", {v['next']['when']}" if v["next"]["when"] else "")

    async def hear(ev):
        try:
            await bridge.broadcast(ev)
        except Exception:
            pass
    # the bridge has no scheduler of its own: the toolbox carries the one the server wired, and
    # a bridge built without one (tests, CLI) just records
    scheduler = getattr(bridge.toolbox, "scheduler", None)
    if run_id:
        async def _carry_on():
            res = await fab.resume_parked(run_id)
            st = res.get("status", "")
            await bridge.send({"parked": "It carried on and stopped at another question. It is in the Brief.",
                               "ok": "It carried on and finished."}.get(st, f"It carried on and ended: {st}."), who)
            await hear({"type": "brief", "action": "resumed", "run_id": run_id})
        bridge._answer_task = asyncio.create_task(_carry_on())
    elif action == "decide" and scheduler is not None and goal_hit is None:
        # behind the poll loop, not in it: the answer is a whole turn, and a bot that ignores
        # every tap for a minute reads as broken
        async def _reply():
            try:
                cid, text = await scheduler.run_prompt(briefmod.decide_prompt(item, choice), origin="brief",
                                                       title=f"Brief · {title[:40]}")
            except Exception as e:
                cid, text = "", f"could not run the answer: {e}"
            store.brief_set(bid, answer_cid=cid or "")
            await bridge.send(text or "(done)", who)
            await hear({"type": "brief", "id": bid, "action": "answered"})
        bridge._answer_task = asyncio.create_task(_reply())
    await hear({"type": "brief", "id": bid, "action": action})
    said = {"done": "✓ done", "later": "⏸ later"}.get(action, f"→ {choice}")
    return f"{said}: {title}{more}"


async def _on_cli(store, cfg, toolbox, engine, exec_model, cid, text, surface, sink, approver,
                  prior, images, on_run, steerable) -> dict:
    """The turn on an agent CLI (Claude Code, Gemini CLI, Codex), with the team door."""
    from . import executors as execmod
    run = execmod.Run(engine=engine)
    if on_run:
        on_run(run)
    reply, _run = await execmod.forward(
        engine, text, cfg, execmod.default_workspace(cfg), emit=sink,
        session_id=store.exec_session(cid), prior=prior,
        # the team door: "build me a tool" from the phone reaches the toolsmith
        team={"toolbox": toolbox, "store": store, "approver": approver,
              "conversation_id": cid, "surface": surface},
        run=run, steerable=steerable, images=tuple(images), model=exec_model,
        # "build me an app" from a phone goes to App Studio with this chat, as at the desk:
        # it wrote a scratch file and invented a helper agent to save it before (chatapp.py)
        build={"store": store, "cid": cid, "where": surface.capitalize()})
    got = _run or run
    # a phone was shown the steps as they happened; what is sent now is the answer
    reply = (reply or "")[execmod.answer_at(reply or "", getattr(got, "final", "")):]
    meta = {}
    saved = list(getattr(got, "app_saved", None) or [])
    for row in saved:
        if row["saved"]:
            # the desk's App Studio card, the "Open in App Studio" chip and the list repaint
            await sink({"type": "app_saved", "name": row["name"], "new": row["new"], "conversation_id": cid})
    if any(r["saved"] for r in saved):
        await sink({"type": "apps"})
    from . import chatapp as _chatapp
    told = _chatapp.said(saved)
    if told:
        reply = ((reply or "").rstrip() + "\n\n" + told).strip()
    if getattr(got, "session_id", ""):
        # kept in the conversation row, so a restart does not make every phone thread a
        # stranger (an in-memory dict did)
        store.set_exec_session(cid, got.session_id)
        meta = {"engine": engine, "exec_session": got.session_id, **({"told": got.told} if getattr(got, "told", None) else {})}
    cost = getattr(got, "cost_usd", 0) or None
    return {"said": reply or "", "steps": [{"type": "executor", "name": engine, "cost_usd": cost}],
            "meta": meta, "model": engine, "cost_usd": cost,
            "tokens": {"input": getattr(got, "tokens_in", 0), "output": getattr(got, "tokens_out", 0)}}


async def _built_in(store, cfg, toolbox, model, cid, text, surface, sink, approver, note, images,
                    errors) -> dict:
    """The turn on the built-in loop, over the same rebuilt history the desktop reads."""
    from . import history as _history
    from .agent import Agent
    h, _info = await _history.build(store, cid, cfg, model)
    if h and h[-1].get("role") == "user" and str(h[-1].get("content") or "").strip().endswith(text):
        h = h[:-1]          # the message just saved goes in once, with its note
    entry = {"role": "user", "content": note + text}
    if images:
        entry["images"] = list(images)
    agent = Agent(cfg, toolbox, model, sink, approver, conversation_id=cid, surface=surface)
    try:
        result = await agent.run(h + [entry])
    except Exception as e:
        # a failed turn still leaves a message saying so, and may go to the next brain
        errors.append(f"{type(e).__name__}: {e}")
        return {"said": f"[error] {type(e).__name__}: {e}", "steps": list(agent.partial_steps or []),
                "meta": {}, "model": model, "tokens": {}}
    return {"said": result.get("content") or "", "steps": result.get("steps") or [], "meta": {"model": model},
            "model": model, "tokens": result.get("tokens") or {}}
