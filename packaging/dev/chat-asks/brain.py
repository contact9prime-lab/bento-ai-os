"""A scripted model for the chat-asks run: looks the goal up once, then answers from what it was told.

    python brain.py PORT HEARD_FILE

What it was told each turn is written to HEARD_FILE, so the run can check that the goal's plan is there with nothing named."""
import json
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
HEARD = Path(sys.argv[2])


def _text(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    if not body.get("tools"):
        return "ok", None
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    at = max(i for i, m in enumerate(msgs) if m.get("role") == "user")
    ask, called = _text(msgs[at].get("content")), [tc["function"]["name"] for m in msgs[at:] for tc in (m.get("tool_calls") or [])]
    if not called:
        with HEARD.open("a") as f:
            f.write(json.dumps({"ask": ask[-200:], "waits": "WAITING FOR THEM" in system, "plan": "THIS IS ABOUT A GOAL THE PERSON KEEPS" in system and "Fill the pottery classes" in system,
                                "twin": "THEY MAY ALREADY KEEP THIS GOAL" in system}) + "\n")
    low = ask.lower()
    if "by the end of february" in low:
        return ("You already have a goal like this, **Fill the pottery classes**. It stands at 14 of 40 students and Bento is working on it. Shall I carry on with that one, or is this a different goal?" if "THEY MAY ALREADY KEEP" in system
                else "Let me plan that for you."), None
    if ("goal" in low or "holdup" in low) and "goal_status" not in called and "how" in low:
        return "", ("goal_status", {"goal": "Fill the pottery classes"})
    if "holdup" in low or "stuck" in low:
        return "It can't run its calculations. Its agents asked for that ten times while nobody was there, so Bento put it on hold and its missions come back unfinished. Say yes below and it carries on.", None
    if "how" in low:
        return "You're at **14 of 40 students**. The open evenings bring in about two people each. Nothing new has come back since this morning, because it waits for you on two things.", None
    if "carry on with that one" in low:
        return "Good. It carries on from where it was: 14 of 40 students, with the next open evening on Thursday.", None
    return "Here you go.", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    text, call = _reply(await req.json())

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            for i in range(0, len(text), 24):
                yield _chunk({"role": "assistant", "content": text[i:i + 24]})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
