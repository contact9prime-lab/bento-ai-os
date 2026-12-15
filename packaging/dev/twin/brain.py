"""A stand-in lead for the twin walk: when the turn carries the @both note it hands the same
question to its other self with delegate, then answers with both side by side.

    python brain.py 18892
"""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()


def _text(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    turn = []
    for m in reversed(msgs):
        if m.get("role") == "user":
            user = _text(m.get("content"))
            break
        turn.append(m)
    else:
        user = ""
    called = [tc["function"]["name"] for m in turn if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
    twin = re.search(r'delegate\(subagent="([^"]+)"', user)
    if twin and "delegate" not in called:
        q = user.split("]\n\n", 1)[-1].strip()
        return "", ("delegate", {"subagent": twin.group(1), "task": q})
    if twin:
        got = next((_text(m.get("content")) for m in turn if m.get("role") == "tool"), "")
        body = got.split("\n", 1)[-1].strip()[:700]
        return ("My answer: keep the position size small until the backtest covers a full cycle.\n\n"
                f"**{twin.group(1)}:** {body}\n\n**Where we agree and differ:** we both want more evidence "
                "before sizing up; the difference is in how much history counts as enough."), None
    return "Hello from the stand-in lead.", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    text, call = _reply(body)

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function",
                                                               "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
