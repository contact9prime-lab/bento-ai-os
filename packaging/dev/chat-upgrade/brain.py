"""A scripted OpenAI-compatible model for the chat-upgrade run.

    python brain.py PORT

Two models, fake-1 and fake-2. Each answer says which model gave it and counts the answers it
has given, so a Try again visibly gives a new one. "steps" makes it list a folder first, so the
answer has a step to show; an attached file is named back; "report" names a file in the
workspace, so the answer gets a file chip.
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
N = {"n": 0}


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
    model = str(body.get("model") or "fake-1")
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    if not tools:
        return "ok", None
    q = users[-1] if users else ""
    ask = q.split("\n\n[Attached")[0].strip()
    if "steps" in ask.lower() and "list_dir" not in called:
        return "", ("list_dir", {"path": "."})
    N["n"] += 1
    if "[Attached file" in q:
        path = q.split("saved in the workspace: ", 1)[-1].split(" (", 1)[0]
        return f"I opened the file you attached, `{path.split('/')[-1]}`. It has a short list in it. (answer {N['n']}, {model})", None
    if "report" in ask.lower():
        return f"I wrote the summary to `report.md` in your workspace. (answer {N['n']}, {model})", None
    return (f"Answer {N['n']} from {model} to “{ask[:80]}”.\n\nHere is a small example:\n\n"
            "```python\nbox = ['rice', 'fish', 'pickles']\nprint(len(box))\n```\n\nThat's three compartments."), None


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}, {"id": "fake-2", "object": "model"}]}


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
            for i in range(0, len(text), 24):
                yield _chunk({"role": "assistant", "content": text[i:i + 24]}, model)
            yield _chunk({}, model, "stop")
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
