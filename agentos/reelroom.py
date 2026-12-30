"""The reel room: what is being written and filmed right now, for the page, the agent's tool and the terminal alike.

Work is started here and told as it goes (`tell`, one `reel` event a step), one job a reel. A restart forgets a job, never a
reel: the script is a file from the moment it is written, and a film appears only when it is whole.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import re
import shutil
import time
from pathlib import Path

from . import reel as rm, reelfilm

BUSY: dict[tuple[str, str], dict] = {}
_TASKS: dict[tuple[str, str], asyncio.Task] = {}
ERRS: dict = {}                                                       # how the last job on a reel ended, '' when well
_FOLLOW: set = set()
WRITE_S = 240
FIND_S = 420


def busy(uid: str, rid: str) -> dict | None:
    b = BUSY.get((uid, rid))
    return {k: v for k, v in b.items() if k != "t0"} | {"for": round(time.time() - b["t0"])} if b else None


def show(store, uid: str, r: dict) -> dict:
    return rm.view(store, r, busy(uid, r["id"]))


async def _say(uid, rid, tell, **kw):
    b = BUSY.get((uid, rid))
    if b is not None:
        b.update(kw)
    if tell:
        with contextlib.suppress(Exception):
            await tell({"type": "reel", "id": rid, "busy": busy(uid, rid), **{k: v for k, v in kw.items() if k in ("open", "error", "done")}})


def begin(uid: str, rid: str, what: str, work, tell=None) -> bool:
    """Start `work()` for this reel. False when something is already going on with it."""
    key = (uid, rid)
    if key in _TASKS and not _TASKS[key].done():
        return False
    BUSY[key] = {"what": what, "t0": time.time(), "p": 0.0}

    async def go():
        err = ""
        try:
            await _say(uid, rid, tell, what=what)
            await work()
        except asyncio.CancelledError:
            err = "Stopped."
        except (ValueError, RuntimeError) as e:
            err = str(e)
        except Exception as e:                                        # noqa: BLE001 - said on the page, never a card that waits for good
            err = f"that didn't work: {type(e).__name__}: {e}"
        BUSY.pop(key, None)
        ERRS[key] = err
        await _say(uid, rid, tell, done=not err, **({"error": err} if err else {}))
    _TASKS[key] = asyncio.create_task(go())
    return True


def follow(store, uid: str, cid: str, since: float, bridge, channel: str, to: str):
    """The videos asked for in the turn a phone has just had, sent to that phone when they are made. Called by the bridge the question
    came through, never by a tool: an agent can't send anything to a phone, and a chat carried on at the desk sends nothing."""
    from . import phoneforward
    asked = [r for r in rm.listing(store) if r.get("conversation_id") == cid and (r.get("asked") or 0) >= since]

    async def one(r):
        key = (uid, r["id"])
        await wait(*key)
        fresh = rm.load(store, r["id"])
        got = [f for f in rm.view(store, fresh)["films"] if not f["old"]] if fresh else []
        if got:
            why = await phoneforward.film_to(bridge, channel, to, rm.film_path(store, r["id"], got[-1]["name"]), fresh)
        else:
            why = ERRS.get(key) or "it couldn't be made"
        if why:
            await bridge.send(f"The reel is written, but its video didn't get here: {why[:300]}", int(to) if channel == "telegram" else str(to))

    async def all_():
        with contextlib.suppress(Exception):
            for r in asked:
                await one(r)
    if not asked:
        return None
    t = asyncio.create_task(all_())
    _FOLLOW.add(t)
    t.add_done_callback(_FOLLOW.discard)
    return t


def stop(uid: str, rid: str) -> bool:
    t = _TASKS.get((uid, rid))
    if t and not t.done():
        t.cancel()
        return True
    return False


async def wait(uid: str, rid: str) -> None:
    t = _TASKS.get((uid, rid))
    if t:
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.shield(t)


# ---- where a reel comes from ----

def material_of_story(store, cid: str, answer_to: str) -> tuple[list[dict], str, str]:
    """(the scenes, the question, everything it holds in words) of an answer that is on the Stage."""
    from . import stage
    st = next((x for x in stage.stories(store, cid) if x["answer_to"] == answer_to), None) if cid else None
    if not st or not st.get("scenes"):
        raise ValueError("that answer isn't on the Stage any more")
    scenes, q = [x["scene"] for x in st["scenes"]], stage.question_of(store, answer_to) or ""
    said = store.db.execute("SELECT content FROM messages WHERE conversation_id=? AND role='assistant' AND created_at>=(SELECT created_at FROM messages WHERE id=?) ORDER BY created_at LIMIT 1", (cid, answer_to)).fetchone()
    return scenes, q, f"They asked: {q}\n\nThe answer: {said[0] if said else ''}\n\nWhat was shown:\n" + "\n\n".join(stage.text(s) for s in scenes)


def material_of_goal(store, cfg: dict, gid: str) -> tuple[str, str]:
    from . import goals
    g = goals.get(store, gid) if gid else None
    if not g:
        raise ValueError("there is no such goal")
    v = goals.view(store, g, cfg, full=True)
    return v["title"], "One of the person's own goals, and how it stands. Speak as them (I).\n\n" + goals.text(v)


async def from_story(store, cfg: dict, cid: str, answer_to: str, look: str = "") -> dict:
    """The reel of an answer: the one it has, or a first cut of its scenes, made here and now with no AI."""
    had = rm.of_story(store, cid, answer_to)
    scenes, q, _all = await asyncio.to_thread(material_of_story, store, cid, answer_to)
    if had and (had.get("directed") or had.get("edited") or had.get("scenes") == len(scenes) or rm.films(store, had["id"])):
        return had                                                    # a first cut follows its story while the story still grows
    raw = rm.from_story(scenes, q, look)
    x, said = rm.clean(raw)
    more = {"conversation_id": cid, "answer_to": answer_to, "from": q or x["title"], "basis": "story", "scenes": len(scenes)}
    r = rm.save(store, {**had, **more, "reel": x}) if had else rm.new(store, x, **more)
    kept = [s for s in raw["shots"] if str(s.get("say") or "").strip()][:len(x["shots"])]
    await rm.gather(store, cfg, r["id"], kept, x["shots"])
    r["said"] = said
    return rm.save(store, r)


def can_look(cfg: dict) -> bool:
    """The machine's AI can search the web and read pages by itself (an agent app). A plain model answers from what it is given."""
    from . import executors
    engine = executors.resolve_engine(cfg)
    return engine != "aria" and executors.drives(engine)


async def look_up(cfg: dict, store, r: dict, topic: str, say=None) -> list[dict]:
    """The facts, found on the web before a word is written: read by the machine's AI with its search and its page reader and
    nothing else, each with who says it and where. RuntimeError in words when it can't."""
    from . import executors, usage
    engine = executors.resolve_engine(cfg)
    n = [0]

    async def seen(ev):
        if ev.get("type") == "tool_start" and str(ev.get("name") or "") in executors.WEB_ALLOW:
            n[0] += 1
            if say:
                await say(n[0])
    try:
        reply, run = await asyncio.wait_for(executors.forward(engine, rm.FIND + "\n\nTHE VIDEO IS ABOUT\n<topic>\n" + topic[:4000] + "\n</topic>", cfg, executors.default_workspace(cfg),
                                                              emit=seen, tools=executors.WEB_ALLOW), FIND_S)
    except asyncio.TimeoutError:
        raise RuntimeError(f"looking it up took longer than {FIND_S // 60} minutes") from None
    if run is not None:
        with contextlib.suppress(Exception):
            usage.record(store, cfg, engine, {"input": run.tokens_in, "output": run.tokens_out}, surface="task", principal="system:reel", kind="background", cost_usd=run.cost_usd or None)
    if (reply or "").startswith("[error]") or not reply:
        raise RuntimeError(f"it couldn't be looked up: {(reply or '')[7:].strip() or 'nothing came back'}")
    facts = rm.clean_facts(rm.read(reply))
    if len(facts) < 3:
        raise RuntimeError("too little was found to make one from. Say more about it, or give the facts yourself")
    return facts


async def write(cfg: dict, toolbox, store, r: dict, material: str, ask: str = "", look: str = "", change: bool = False, find: bool = False, tell=None, uid: str = "") -> dict:
    """The script, written by the machine's brain with no tools and read field by field. `find` has it looked up first."""
    from . import executors, reelstyle
    from .policy import Principal
    said0: list[str] = []
    facts = r.get("facts") or []
    if find and not facts:
        async def step(k):
            await _say(uid, r["id"], tell, what="find", at=k)
        await _say(uid, r["id"], tell, what="find", at=0)
        try:
            facts = await look_up(cfg, store, r, material, step)
            r = rm.save(store, {**(rm.load(store, r["id"]) or r), "facts": facts})
        except RuntimeError as e:
            if len(material.split()) < 25:
                raise
            said0.append(f"written from your own words: {e}")
        await _say(uid, r["id"], tell, what="write")
    if facts:
        material = f"{material}\n\nWHAT WAS FOUND, each fact with who says it:\n{rm.facts_text(facts)}"
    style = reelstyle.load(store, look)
    se = r.get("series") or {}
    part = f"The series is “{se['title']}”. This is part {se['part']} of {se['of']}: {se.get('about') or ''}" if se else ""
    text, who, why = await executors.ask_fenced(cfg, toolbox, rm.prompt(material, ask, style["base"] if style else look, r["reel"] if change else None, bool((cfg.get("stage") or {}).get("contact")),
                                                                       int(r.get("seconds") or 30), part),
                                                principal=Principal("system", "reel"), timeout=WRITE_S)
    if why and not text.strip():
        raise RuntimeError(f"the AI couldn't write it: {why}")
    raw = rm.read(text)
    raw = {**raw, "shots": [s for s in raw.get("shots") or [] if isinstance(s, dict) and str(s.get("say") or "").strip()][:rm.SHOTS[1]]} if isinstance(raw.get("shots"), list) else raw
    if look:
        raw["look"] = look
    raw.pop("voice", None)                                            # who reads it is the person's choice, never the writer's
    if r["reel"].get("voice"):
        raw["voice"] = r["reel"]["voice"]
    spoken = {s["say"]: s["voice"] for s in r["reel"]["shots"] if s.get("voice")}
    for s in raw.get("shots") or []:
        s.pop("voice", None)
        if s.get("say") in spoken:
            s["voice"] = spoken[s["say"]]
    was = r["reel"].get("music") or {}
    if was.get("song") or was.get("off") or was.get("mine") or style and style["track"]:       # a tune the person chose stays theirs
        raw["music"] = was or {"track": style["track"]}
    if change:                                                        # a photograph or a clip it already has stays its own
        old = {s["say"]: s for s in r["reel"]["shots"]}
        for s in raw["shots"]:
            o = old.get(s.get("say")) or {}
            for k in ("clip", "pic"):
                if o.get(k) and not s.get("look_for"):
                    s[k], s["credit"] = o[k], o.get("credit")
    x, said = rm.clean(raw, rm.held(store, r["id"]))
    x, off = rm.unknown(x, material + "\n" + ask + ("\n" + json.dumps(r["reel"]["shots"], ensure_ascii=False) if change else ""))
    if len(x["shots"]) < rm.SHOTS[0]:
        raise ValueError("too little of what the AI wrote was in what it was given. Say more about it, with the facts.")
    said = said0 + said + off
    said += await rm.gather(store, cfg, r["id"], x["shots"], x["shots"])
    fresh = rm.load(store, r["id"]) or r
    return rm.save(store, {**fresh, "reel": x, "directed": True, "said": said, "by": who})


async def series(cfg: dict, toolbox, store, r: dict, material: str, look: str, n: int, find: bool, tell=None, uid: str = "") -> list[dict]:
    """A series: planned in one go so no part repeats another, then each part written in turn. `r` becomes part 1."""
    from . import executors
    from .policy import Principal
    facts = []
    if find:
        await _say(uid, r["id"], tell, what="find", at=0)

        async def step(k):
            await _say(uid, r["id"], tell, what="find", at=k)
        try:
            facts = await look_up(cfg, store, r, material + f"\n\nIt will be {n} short videos, so find enough for each: 16 facts.", step)
        except RuntimeError:
            if len(material.split()) < 40:
                raise
    await _say(uid, r["id"], tell, what="write")
    text, _who, why = await executors.ask_fenced(cfg, toolbox, [{"role": "system", "content": rm.PARTS.replace("{n}", str(n))},
                                                                {"role": "user", "content": f"MATERIAL\n<material>\n{material[:9000]}\n{rm.facts_text(facts)}\n</material>"}],
                                                 principal=Principal("system", "reel"), timeout=WRITE_S)
    if why and not text.strip():
        raise RuntimeError(f"the AI couldn't plan it: {why}")
    title, parts = rm.clean_parts(rm.read(text), n)
    sid, rows = r["id"], []
    for i, p in enumerate(parts, 1):
        more = {"series": {"id": sid, "title": title, "part": i, "of": len(parts), "about": p["about"]}, "facts": facts, "material": material, "basis": r.get("basis") or "words",
                "seconds": r.get("seconds") or 30, "from": p["title"]}
        blank = {**r["reel"], "title": p["title"], "shots": []}
        rows.append(rm.save(store, {**(rm.load(store, sid) or r), **more, "reel": blank}) if i == 1 else rm.new(store, blank, **more, made=time.time() - i / 100))
    out = []
    for i, row in enumerate(rows, 1):
        await _say(uid, sid, tell, what="write", at=i, of=len(rows))
        out.append(await write(cfg, toolbox, store, row, material, "", look, tell=None, uid=uid))
        if tell and i > 1:
            with contextlib.suppress(Exception):
                await tell({"type": "reel", "id": row["id"], "done": True})
    return out


async def made(cfg: dict, toolbox, control, store, uid: str, rid: str, kind: str, by: str, ask: str = "", shot: int | None = None, seconds: float = 30, bpm: float = 100, tell=None) -> dict:
    """A song, a clip or a picture made for this reel by a connected service (`by` its server) or with the person's own key (`by` 'own'),
    kept with it and put where it was asked for."""
    from . import reelmake
    r = rm.load(store, rid)
    if not r:
        raise ValueError("that reel was deleted")

    async def seen(ev, run):                                          # `run`: the page knows its approval card by it, and says a yes is needed
        await _say(uid, rid, tell, what="make", kind=kind, by=by, run=run, doing=str(ev.get("name") or "").split("_", 2)[-1].replace("_", " ")[:40])
    await _say(uid, rid, tell, what="make", kind=kind, by=by)
    got = await (reelmake.here(toolbox, store, r, kind, ask, shot) if by == "own" else reelmake.make(cfg, control, store, r, kind, by, ask, shot, seconds, bpm, seen))
    r = rm.load(store, rid)
    if not r:
        raise ValueError("that reel was deleted")
    return use(store, r, got["name"], shot, f"{'Read' if kind == 'voice' else 'Made'} with {got['by']}", kind == "voice")


def use(store, r: dict, name: str, shot: int | None = None, credit: str = "", read: bool = False) -> dict:
    """Put a file that is kept with the reel in its place: a song under it all, all its lines read aloud (`read`), a clip or a
    picture in its line."""
    x = r["reel"]
    if read and name.startswith("song-"):
        x = {**x, "voice": {"by": "take", "take": name, "name": credit or "Your recording"}}
    elif name.startswith("song-"):
        x = {**x, "music": {"song": name, "song_name": credit or "Your song"}}
    else:
        if shot is None or not 0 <= shot < len(x["shots"]):
            raise ValueError("say which line it is for")
        k = "clip" if name.startswith("clip-") else "pic"
        old = x["shots"][shot]
        x = {**x, "shots": [{"say": old["say"], "key": old["key"], k: name, "credit": credit} if i == shot else s for i, s in enumerate(x["shots"])]}
    x, _ = rm.clean(x, rm.held(store, r["id"]))
    return rm.save(store, {**r, "reel": x, "edited": True})


async def style(cfg: dict, toolbox, store, ask: str, sid: str = "") -> tuple[dict, list[str]]:
    """A style of the person's own, from their words: chosen by the machine's AI off the lists, or matched when none answers."""
    from . import executors, reelstyle
    from .policy import Principal
    now = reelstyle.load(store, sid) if sid else None
    if sid and not now:
        raise ValueError("that style isn't here any more")
    if not str(ask or "").strip():
        raise ValueError("say what it should be like")
    text, _who, why = await executors.ask_fenced(cfg, toolbox, reelstyle.prompt(ask, now), principal=Principal("system", "reel"), timeout=120)
    said: list[str] = []
    try:
        raw = rm.read(text)
    except ValueError:
        raw = reelstyle.from_words(ask, now)
        said.append("no AI answered, so the closest match to your words was used")
    if now:
        raw = {**{k: now[k] for k in reelstyle.FIELDS}, **{k: v for k, v in raw.items() if k in reelstyle.FIELDS}}
    row, more = reelstyle.save(store, raw, sid)
    return row, said + more


async def film(cfg: dict, store, uid: str, rid: str, looks: list[str], shape: str = "tall", voice: bool = True, tell=None, workspace: str = "") -> list[dict]:
    """The films of the looks asked for, one after another, each told as it goes."""
    out = []
    for i, look in enumerate(looks):
        async def step(p, look=look, i=i):
            await _say(uid, rid, tell, what="film", look=look, p=round((i + p) / len(looks), 3), at=i + 1, of=len(looks))
        await step(0.0)
        r = rm.load(store, rid)
        if not r:
            raise ValueError("that reel was deleted")
        f = await reelfilm.film(cfg, store, r, look, shape, voice, step)
        if workspace:
            f["path"] = await asyncio.to_thread(to_workspace, store, r, f, workspace)
        out.append(f)
    return out


def file_name(r: dict, look: str, shape: str, ext: str = "mp4") -> str:
    t = re.sub(r"[^\w]+", "-", (r["reel"]["title"] or "reel").lower(), flags=re.U).strip("-")[:46] or "reel"
    name = rm.LOOK_WORDS.get(look) or next((f.get("look_name") for f in r.get("films") or [] if f["look"] == look), "") or r.get("style_name") or "my-style"
    return f"{t}-{re.sub(r'[^a-z0-9-]+', '-', name.lower()).strip('-') or 'style'}{'' if shape == 'tall' else '-' + shape}.{ext}"


def to_workspace(store, r: dict, f: dict, workspace: str) -> str:
    """A film as a file of the person's own, in the workspace's stage folder, never through a link."""
    at = Path(workspace).expanduser() / "stage"
    if at.is_symlink():
        raise RuntimeError("the stage folder is a link, so nothing was saved there")
    at.mkdir(parents=True, exist_ok=True)
    src = rm.film_path(store, r["id"], f["name"])
    from . import reelstyle
    dst = at / file_name({**r, "style_name": reelstyle.name_of(store, f["look"])}, f["look"], f["shape"], f["name"].rsplit(".", 1)[1])
    if dst.is_symlink():
        dst.unlink()
    shutil.copyfile(src, dst)
    return str(dst)
