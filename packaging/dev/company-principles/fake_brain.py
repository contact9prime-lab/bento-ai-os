"""A scripted OpenAI-compatible model for the company-principles walk.

It decides nothing: it notes whether the lead's prompt carried the company's principles,
answers "make songs on Suno" with the choices the lead is told to lay out, and on "add a
producer" calls the real add_to_company tool, so the card and the seat are the real ones.

    python fake_brain.py 9431
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
LOG = []


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    user = next((_text(m.get("content")) for m in reversed(msgs) if m.get("role") == "user"), "")
    last = msgs[-1] if msgs else {}
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    LOG.append({"principles": "TUNEBOX'S PRINCIPLES" in system and "Original songs only" in system,
                "choice_rule": "let the person pick" in system, "tools": sorted(tools)[:200],
                "user": user[:80]})
    # a mission's orchestrator: its own tool first (notify), then one hand-over, then finish
    if "MASTER ORCHESTRATOR" in system:
        if "notify" in tools and "notify" not in called:
            return "", ("notify", {"title": "Song of the day", "message": "Starting today's song."})
        if "delegate" in tools and "delegate" not in called:
            return "", ("delegate", {"subagent": "suno-producer", "task": "Write today's lyrics for an original song about the first rain."})
        if "finish" not in called:
            return "", ("finish", {"summary": "Today's song: First Rain. Lyrics are ready for Suno."})
        return "Mission complete.", None
    if "first rain" in user.lower():
        return "First Rain: verse, chorus and a short bridge, all original.", None
    if last.get("role") == "tool":
        if called and called[-1] == "add_to_company":
            return "Suno-producer is now in Tunebox's new Studio department. I'll hand the songs to Studio.", None
        return "Done.", None
    low = user.lower()
    if "add" in low and "producer" in low and "add_to_company" in tools:
        return "", ("add_to_company", {
            "name": "suno-producer", "title": "Music producer", "department": "Studio",
            "department_about": "makes the music",
            "job": "Makes one original song a day on Suno from the lyrics it is given, and saves the link.",
            "tools": ["browser_open", "browser_read", "browser_click", "browser_type",
                      "replay_recording", "save_report", "run_command"]})
    if "suno" in low:
        return ("Nobody in Tunebox makes music yet. Which would you like?\n\n"
                "1. Add a Suno producer to Tunebox, in a new Studio department\n"
                "2. Start a new company for music\n"
                "3. I do it myself this once"), None
    return "Hello from the stand-in brain.", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.get("/log")
async def log():
    return LOG


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    text, call = _reply(body)
    if call:
        call = {"name": call[0], "arguments": json.dumps(call[1])}

    async def gen():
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
    msg = {"role": "assistant", "content": text}
    if call:
        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}
    return {"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": msg,
            "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
