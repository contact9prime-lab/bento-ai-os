"""A scripted OpenAI-compatible model for the recordings run.

    python brain.py PORT SITE_URL [THINK_SECONDS]

Asked to "remind <Customer>", it does the task in the shared browser one step at a time, as a
model does: open, type, click, click, type, click. Asked to remind somebody "again", it replays
the recording called "Remind a customer" with that customer's name. Every request is counted
(GET /calls), so the run can say how many model calls each way took. It answers at once unless
THINK_SECONDS is given: the run's numbers are then the tools' own time, with no model time in them."""
import asyncio
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
SITE = sys.argv[2]
THINK = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
CALLS = {"n": 0}
SEEN: list = []          # every request body, so a run can check what the model was sent


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


def _ref(out: str, tag: str) -> int:
    m = re.search(r"\[(\d+)\] " + tag, out)
    return int(m.group(1)) if m else 1


def _reply(body):
    msgs = body.get("messages", [])
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    if "dispatcher" in system.lower() or not tools:
        return "ok", None
    # only this turn's calls: what came after the last thing the person said
    last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
    turn = msgs[last_user + 1:]
    called = [tc["function"]["name"] for m in turn if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
    back = [_text(m.get("content")) for m in turn if m.get("role") == "tool"]
    ask = users[-1] if users else ""
    # a mission's master: hand the whole thing to the one on its roster, then finish with what came back
    if "MASTER ORCHESTRATOR" in system:
        every = " ".join(_text(m.get("content")) for m in msgs)
        name = (re.search(r"recording “([^”]+)”", every) or [None, ""])[1]
        if "delegate" not in called and not name:
            # a mission with no recording: hand its whole job to the first one on its roster
            first = (re.findall(r"^\s+- ([\w.@-]+):", system.split("Your roster")[1], re.M) or ["writer"])[0] \
                if "Your roster" in system else "writer"
            return "", ("delegate", {"subagent": first, "task": "Add today's entry to the mission's database and say which run this is."})
        if "delegate" not in called:
            return "", ("delegate", {"subagent": "runner", "task": f"Replay the recording “{name}” once, then read "
                                     "the page it ended on and say what it shows."})
        if "finish" not in called:
            return "", ("finish", {"summary": (back[-1] if back else "nothing came back")[:600]})
        return "Mission complete.", None
    # a specialist in a mission that keeps its own database: read what earlier runs left,
    # add this run's row, and say which run this is
    if "mission_db_run" in tools and "database" in ask.lower():
        if "mission_db_query" not in called:
            return "", ("mission_db_query", {"sql": "SELECT COUNT(*) AS n FROM entries"})
        n = int((re.search(r'"n":\s*(\d+)', back[0]) or [0, 0])[1])
        if "mission_db_run" not in called:
            return "", ("mission_db_run", {"sql": "INSERT INTO entries(day, note, n) VALUES(date('now'), ?, ?)",
                                           "params": [f"entry {n + 1}", n + 1]})
        return f"This is run number {n + 1}: {n} earlier entries were on record, and today's is added.", None
    # the runner: replay it, read where it ended, say so
    named = re.search(r"recording “([^”]+)”", ask)
    if named and "replay_recording" in tools:
        if "replay_recording" not in called:
            return "", ("replay_recording", {"name": named[1]})
        if "browser_read" not in called and "browser_read" in tools and back and "stopped" not in back[-1].lower():
            return "", ("browser_read", {})
        said = next((b for b in back if "Replayed" in b or "stopped" in b.lower()), back[0] if back else "")
        page = " ".join((back[-1] if back else "").split())[:160]
        return f"{' '.join(said.split())[:200]} The page it ended on says: {page}", None
    who = (re.search(r"remind (\w+)", ask, re.I) or [None, "Acme"])[1]
    if re.search(r"\bagain\b|replay", ask, re.I):
        if "replay_recording" not in called:
            return "", ("replay_recording", {"name": "Remind a customer", "values": {"customer": who}})
        return "Done. " + (back[-1].splitlines()[0] if back else ""), None
    if re.search(r"remind", ask, re.I):
        n = len(called)
        if n == 0:
            return "", ("browser_open", {"url": SITE + "/"})
        if n == 1:
            return "", ("browser_type", {"text": who, "ref": _ref(back[-1], "input"), "submit": True})
        if n == 2:
            return "", ("browser_click", {"text": f"{who} Traders"})
        if n == 3:
            return "", ("browser_click", {"text": "Invoices"})
        if n == 4:
            return "", ("browser_type", {"text": "Due Friday", "ref": _ref(back[-1], "textarea")})
        if n == 5:
            return "", ("browser_click", {"text": "Send reminder"})
        return f"I sent {who} Traders a reminder that it is due Friday.", None
    return "Noted.", None


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.get("/calls")
async def calls():
    return CALLS


@app.get("/seen")
async def seen():
    return SEEN


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    SEEN.append(body.get("messages"))
    del SEEN[:-400]
    text, call = _reply(body)
    if body.get("tools"):
        CALLS["n"] += 1
    if call:
        call = {"name": call[0], "arguments": json.dumps(call[1])}

    async def gen():
        await asyncio.sleep(THINK)
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}",
                                                               "type": "function", "function": call}]})
            yield _chunk({}, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"

    if body.get("stream"):
        return StreamingResponse(gen(), media_type="text/event-stream")
    await asyncio.sleep(THINK)
    msg = {"role": "assistant", "content": text}
    if call:
        msg = {"role": "assistant", "content": None,
               "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}
    return {"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": msg,
            "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
