"""What a goal runs, said in the goal's own chat as it happens, so it is part of the session.

Asked for as "whatever is getting executed by the goal it should be also shown on the chat so its in the session". The chat
beside a goal knew only what was typed in it: missions went out, came back and failed on the page, and "why did that fail?"
in the chat was answered by somebody who hadn't heard of it.

Each turn of the work is one message in the goal's conversation, from Bento, with `meta.goal_work` saying what it is:

- `out`: a mission went out, for what and why. While it works the page keeps this one live (what is being done this minute).
- `back`: it handed its work back, with its first lines and the files it left. `failed` when it didn't finish, in plain words.
- `showed`: what the goal made of the result.
- `ask`: something waits for the person. `said`: what they answered.

They are ordinary messages, so whoever answers next in that chat has read them (executors.carry_over hands a resumed session
what came after its last reply), a reopened chat shows them, and a trace has them. They never wake anybody and never move the
chat up the list. **What a page said doesn't ride in.** A goal that has read outside content (`tainted`) puts only what happened in the message:
its mission's name, how it ended, the files. The detail is in `meta`, which the page draws and no brain is sent; whoever wants it
asks with goal_status or mission_status, whose answer marks the turn as every reading of outside content does.

No HTTP and no asyncio: `WROTE` is the server's hook for the screens that are open."""
from __future__ import annotations

import contextlib

KINDS = ("out", "back", "failed", "showed", "ask", "said")
#: fn(conversation id, message) -> None, set by the server.
WROTE = None


def _text(p: dict, plain: str, full: str) -> str:
    """The message itself, which the agent of this chat reads again every turn. Once the goal has read a page, nothing its
    thinking or its missions wrote rides in here, titles and file names included: only what happened."""
    return f"{plain} The detail is in goal_status." if p.get("tainted") else full


def _say(store, p: dict, kind: str, text: str, s: dict | None = None, **more) -> str:
    """One message in the goal's chat, or '' for a goal that isn't there any more."""
    from . import goals
    with contextlib.suppress(Exception):
        g = goals.get(store, p.get("goal_id") or "")
        if not g:
            return ""
        cid = goals.chat(store, g["id"])
        meta = {"goal_work": {"kind": kind, "goal": g["id"], **({"mission": s["id"], "title": s["title"]} if s else {}), **more}}
        mid = store.add_message(cid, "assistant", text, meta)
        if WROTE:
            WROTE(cid, {"id": mid, "role": "assistant", "content": text, "meta": meta})
        return mid
    return ""


def out(store, p: dict, s: dict) -> None:
    from . import pursuit as pm
    why = pm.plain(s["why"], 300)
    _say(store, p, "out", _text(p, "A mission went out for this goal.", f"Sent out: **{s['title']}**." + (f" {why}" if why else "")), s, why=why)


def gist(text: str, n: int = 420) -> str:
    """What came back, in a sentence or two for a card: its prose, never the pipes of a table it made. A card in a chat
    read "| Evening | Came | Joined | |---|---|" where the mission had handed back a table."""
    from . import pursuit as pm
    said = pm.said_whole(text or "")[2]
    lines = [x.strip() for x in said.splitlines() if x.strip()]
    rows = [x for x in lines if x.startswith("|")]
    from .pursuitstudy import bare
    out = " ".join(bare(x).lstrip("#>*- ").strip() for x in lines if not x.startswith("|"))
    if not out.strip() and rows:
        k = max(1, len(rows) - 2)
        out = f"A table of {k} row{'' if k == 1 else 's'}."
    return pm.plain(out, n)


def back(cfg: dict | None, store, p: dict, s: dict, ok: bool, made: list[dict] | None = None) -> None:
    from . import pursuit as pm
    if not ok:
        why, kept = pm.fail_words(s["result"])
        _say(store, p, "failed", _text(p, "A mission didn't finish.", f"**{s['title']}** didn't finish. {why.rstrip('. ')}."), s, why=why, kept=kept)
        return
    said, done = gist(s["result"]), "" if s["whole"] >= 0 else ", not finished"
    files = [{"path": f["path"], "name": f["name"], "kind": f["kind"]} for f in (made or [])][:6]
    n = len(files)
    _say(store, p, "back", _text(p, f"A mission is back{done}." + (f" It made {n} file{'' if n == 1 else 's'}." if n else ""),
                                 f"**{s['title']}** is back{done}. {said}" + ("\n\nIt made: " + ", ".join(f"`{f['path']}`" for f in files) if n else "")),
         s, said=said, files=files, whole=s["whole"])


def showed(store, p: dict, s: dict, words: str) -> None:
    if words:
        _say(store, p, "showed", _text(p, "The goal has weighed what a mission brought.", f"What “{s['title']}” showed: {words}"), s, words=words)


def ask(store, p: dict, a: dict) -> None:
    _say(store, p, "ask", _text(p, "Something waits for the person on this goal.", f"This waits for you: {a['title']}"), None, ask=a["id"], what=a["kind"], title=a["title"], body=a["body"][:400])


def said(store, p: dict, words: str, ask: str = "") -> None:
    if words:
        _say(store, p, "said", _text(p, "The goal answered or changed something.", words), None, words=words, **({"ask": ask} if ask else {}))


def ended(a: dict | None) -> str:
    """How something that was asked stands, in the person's words. '' while it still waits for them."""
    if not a:
        return "No longer needed."
    st, kind, text = a["state"], a["kind"], str(a["answer"] or "").strip()
    if st in ("waiting", "unsure"):
        return ""
    if st == "dropped":
        return text or "No longer needed."                       # all in, it settled the question itself and says how (pursuitallin.py)
    if st == "expired":
        return "Nobody answered in time."
    if kind == "question":
        return f"You said: {text}" if st == "answered" and text else "You left that to Bento." if a["args"].get("clear") else "You'd rather not say."
    if st == "refused":
        return "You said no." + (f" {text}" if text else "")
    return "You said yes." + (" It didn't work." if st == "failed" else " It's done." if st == "done" and kind == "action" else "")


def standing(store, ids: list[str]) -> dict[str, dict]:
    """{ask id: {over, words, view}} for what this chat asked. The message was written when it was asked and never changes, so how
    it stands is read each time it is shown: a card that says it waits for an answer you gave is a question asked twice."""
    import time
    from . import pursuit as pm
    out: dict[str, dict] = {}
    for aid in dict.fromkeys(str(i or "") for i in ids if i):
        a = pm.ask_get(store, aid)
        words = ended(a)
        out[aid] = {"over": bool(words), "words": words}
        p = pm.get(store, a["pid"]) if a and not words else None
        if a and not words and not p:
            out[aid] = {"over": True, "words": "No longer needed."}
        elif p:
            out[aid]["view"] = pm.ask_view(p, a, time.time(), store)
    return out


def stand(store, messages: list[dict]) -> list[dict]:
    """A chat's messages with each question's standing on it (`meta.goal_work.now`), and the line that only repeats an answer
    the card above it already shows marked `twin`. Written on what is sent, never on what is kept."""
    works = [(i, (m.get("meta") or {}).get("goal_work") or {}) for i, m in enumerate(messages)]
    asked = [w["ask"] for _, w in works if w.get("kind") == "ask" and w.get("ask")]
    if not asked:
        return messages
    now = standing(store, asked)
    for i, w in works:
        if w.get("kind") == "ask" and w.get("ask"):
            w["now"] = now[w["ask"]]
        elif w.get("kind") == "said" and i:
            was = works[i - 1][1]
            if was.get("kind") == "ask" and (was.get("now") or {}).get("over") and was["now"]["words"].startswith("You ") and (
                    w.get("ask") == was["ask"] or str(w.get("words") or "").startswith(str(was.get("title") or "\0"))):
                w["twin"] = True
    return messages
