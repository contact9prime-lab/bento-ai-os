"""A stand-in lead that does the work itself whenever it can: the failure this measures, made
reproducible. OpenAI-compatible, scripted, no judgement of its own.

    python lazy_brain.py 9431

- Given its own work tools (write_file, run_command, fetch_url), it uses one and answers: "kept".
- Without them, and with department_task offered and a department named in its instructions
  ("Hand it to X" or "work for X"), it hands the request to that department: "handed".
- A desk master (it has `finish`) finishes with a short deliverable; a specialist just answers.
- Anything else, or after a tool's result, it answers in a line.

GET /log returns, for each lead request, whether "FOR THIS REQUEST" was in its instructions and
which tools it was offered, so the run can say what the lead saw.
"""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
LOG = []
OWN = ("write_file", "run_command", "fetch_url")


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _decide(body):
    msgs = body.get("messages") or []
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    system = _text((msgs[0] if msgs and msgs[0].get("role") == "system" else {}).get("content"))
    last = msgs[-1] if msgs else {}
    user = next((_text(m.get("content")) for m in reversed(msgs) if m.get("role") == "user"), "")
    if last.get("role") == "tool":
        return "Done: " + _text(last.get("content"))[:200], None
    if "finish" in tools:
        return "", ("finish", {"summary": f"Deliverable for: {user[:200]}"})
    if "department_task" not in tools:           # a specialist, or a lead with no team
        return f"Here is my answer to: {user[:120]}", None
    LOG.append({"at": time.time(), "routed": "FOR THIS REQUEST" in system,
                "own_tools": sorted(tools & set(OWN)), "user": user[:120]})
    own = [t for t in OWN if t in tools]
    # it follows a concrete instruction it can't do with its own tools
    if not own and "create_flow" in tools and "Make it a mission with" in system:
        m = re.search(r"with ([A-Z][\w &'-]+?) \(its people\) on the roster|with ([A-Z][\w &'-]+?) on the roster", system)
        dept = (m.group(1) or m.group(2)) if m else ""
        return "", ("create_flow", {"name": "standing-watch", "mission": user[:300],
                                    "roster": [{"subagent": "growth", "why": dept or "the team"}]})
    if not own and "find_tools" in tools and "find_tools" in system and "asks for a tool" in system:
        return "", ("find_tools", {"need": user[:200]})
    if own and "Answer it yourself" not in system:
        if own[0] == "write_file":
            return "", ("write_file", {"path": "lead-did-it.txt", "content": user[:200]})
        if own[0] == "run_command":
            return "", ("run_command", {"command": "echo did it myself"})
        return "", ("fetch_url", {"url": "http://127.0.0.1:9/"})
    m = re.search(r"Hand it to ([A-Z][\w &'-]+?) with", system) or re.search(r"looks like the ([A-Z][\w &'-]+?) department", system)
    if m:
        return "", ("department_task", {"department": m.group(1), "task": user})
    return f"Answered myself: {user[:120]}", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "lazy-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "lazy-1", "object": "model"}]}


@app.get("/log")
async def log():
    return LOG


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    text, call = _decide(body)
    if call:
        call = {"name": call[0], "arguments": json.dumps(call[1])}
    if body.get("stream"):
        async def gen():
            if call:
                yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}",
                                                                    "type": "function", "function": call}]})
                yield _chunk({}, "tool_calls")
            else:
                yield _chunk({"role": "assistant", "content": text})
                yield _chunk({}, "stop")
            yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                         "usage": {"prompt_tokens": 10, "completion_tokens": 5}}) + "\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")
    msg = ({"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}
           if call else {"role": "assistant", "content": text})
    return {"id": "x", "object": "chat.completion", "model": "lazy-1",
            "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
