"""The reel room: what is being written and filmed right now, for the page, the agent's tool and the terminal alike.

Work is started here and told as it goes (`tell`, one `reel` event a step), one job a reel. A restart forgets a job, never a
reel: the script is a file from the moment it is written, and a film appears only when it is whole.
"""
from __future__ import annotations

import asyncio
import contextlib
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


async def write(cfg: dict, toolbox, store, r: dict, material: str, ask: str = "", look: str = "", change: bool = False) -> dict:
    """The script, written by the machine's brain with no tools and read field by field."""
    from . import executors
    from .policy import Principal
    text, who, why = await executors.ask_fenced(cfg, toolbox, rm.prompt(material, ask, look, r["reel"] if change else None, bool((cfg.get("stage") or {}).get("contact"))),
                                                principal=Principal("system", "reel"), timeout=WRITE_S)
    if why and not text.strip():
        raise RuntimeError(f"the AI couldn't write it: {why}")
    raw = rm.read(text)
    raw = {**raw, "shots": [s for s in raw.get("shots") or [] if isinstance(s, dict) and str(s.get("say") or "").strip()][:rm.SHOTS[1]]} if isinstance(raw.get("shots"), list) else raw
    if look:
        raw["look"] = look
    if change:                                                        # a photograph it already has stays its own
        old = {s["say"]: s for s in r["reel"]["shots"]}
        for s in raw["shots"]:
            o = old.get(s.get("say"))
            if o and o.get("pic") and not s.get("look_for"):
                s["pic"], s["credit"] = o["pic"], o.get("credit")
    x, said = rm.clean(raw, {s["pic"] for s in r["reel"]["shots"] if s.get("pic")} if change else None)
    x, off = rm.unknown(x, material + "\n" + ask)
    if len(x["shots"]) < rm.SHOTS[0]:
        raise ValueError("too little of what the AI wrote was in what it was given. Say more about it, with the facts.")
    said += off
    said += await rm.gather(store, cfg, r["id"], x["shots"], x["shots"])
    fresh = rm.load(store, r["id"]) or r
    return rm.save(store, {**fresh, "reel": x, "directed": True, "said": said, "by": who})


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
    return f"{t}-{rm.LOOK_WORDS[look].lower()}{'' if shape == 'tall' else '-' + shape}.{ext}"


def to_workspace(store, r: dict, f: dict, workspace: str) -> str:
    """A film as a file of the person's own, in the workspace's stage folder, never through a link."""
    at = Path(workspace).expanduser() / "stage"
    if at.is_symlink():
        raise RuntimeError("the stage folder is a link, so nothing was saved there")
    at.mkdir(parents=True, exist_ok=True)
    src = rm.film_path(store, r["id"], f["name"])
    dst = at / file_name(r, f["look"], f["shape"], f["name"].rsplit(".", 1)[1])
    if dst.is_symlink():
        dst.unlink()
    shutil.copyfile(src, dst)
    return str(dst)
