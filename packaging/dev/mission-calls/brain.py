"""A scripted OpenAI-compatible model for the mission-calls run.

    python brain.py PORT

The orchestrator of the 'weekly-plan' mission starts the Sales department (run_flow on its
desk), then finishes with what came back. The orchestrator of 'sales-desk' finishes with three
leads. It reads which orchestrator it is from the system prompt, as a real model would.
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, model, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": model, "choices": [{"index": 0, "delta": delta,
                                                               "finish_reason": finish}]}) + "\n\n"


def _reply(body):
    msgs = body.get("messages", [])
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    told = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "tool")
    if "Flow 'sales-desk'" in system and "finish" in tools:
        return "", ("finish", {"summary": "Three leads for the week: Ada Bakery, Bo's Garage, Cy Print."})
    if "Flow 'weekly-plan'" in system and "finish" in tools:
        if "run_flow" in tools and "run_flow" not in called:
            return "", ("run_flow", {"flow": "sales-desk", "input": "Find three leads for this week."})
        lead = told.split("Three leads", 1)[-1].split(".")[0] if "Three leads" in told else ""
        return "", ("finish", {"summary": "This week's plan: call the three leads Sales found" + lead + "."})
    return "ok", None


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    model = str(body.get("model") or "fake-1")
    text, call = _reply(body)
    if call:
        call = {"name": call[0], "arguments": json.dumps(call[1])}

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}",
                                                               "type": "function", "function": call}]}, model)
            yield _chunk({}, model, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text}, model)
            yield _chunk({}, model, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
