"""A scripted OpenAI-compatible model for the goal-uses run.

    python brain.py PORT

Asked to get a goal's step ready: with a service's reading tool in hand it calls it once and puts what it read
into the answer; with none it says what it would read once the service works. Everything else gets a short
answer. Only the model is scripted: the gate, the service and the page are real."""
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
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": model,
                                  "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


def _reply(body):
    msgs = body.get("messages", [])
    said = "\n".join(_text(m.get("content")) for m in msgs if m.get("role") in ("system", "user"))
    tools = [(t.get("function") or t).get("name") for t in body.get("tools") or []]
    read = next((t for t in tools if t.endswith("_get_holdings")), "")
    got = [_text(m.get("content")) for m in msgs if m.get("role") == "tool"]
    if '"verdict"' in said and "Their next step" not in said:
        return json.dumps({"verdict": "you", "why": "It is their own account."}), None
    if "Their next step" not in said:
        return "ok", None
    if read and not got:
        return "", (read, {"market": "US"})
    if got and "Free cash" in got[-1]:
        return json.dumps({"say": "You hold three US shares worth 2,722.10 dollars, with 240.00 dollars free and settled.",
                           "ready": [{"title": "Your US account today", "text": "AAPL 2 shares at 458.20\nMSFT 1 share at 512.40\nNVDA 3 shares at 431.10\nFree cash 240.00 USD, settled\nRead from Tradebook just now."}],
                           "yours": [{"text": "Check the three holdings look right to you"}], "minutes": 1,
                           "tell": "Is anything missing from this list?", "then": "I work out what 0.75% a day would need from 2,962 dollars."}), None
    if got:
        return json.dumps({"say": "Tradebook answered with an error, so I couldn't read your holdings: " + got[-1][:160],
                           "yours": [], "then": "I read them as soon as it answers again."}), None
    return json.dumps({"say": "I read what you hold from it as soon as that is put right, so there is nothing for you to copy by hand.", "yours": [],
                       "then": "I work out what the daily target needs from what you hold."}), None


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
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function", "function": call}]}, model)
            yield _chunk({}, model, "tool_calls")
        else:
            for i in range(0, len(text), 48):
                yield _chunk({"role": "assistant", "content": text[i:i + 48]}, model)
            yield _chunk({}, model, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    if body.get("stream"):
        return StreamingResponse(gen(), media_type="text/event-stream")
    msg = {"role": "assistant", "content": text}
    if call:
        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}
    return {"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
