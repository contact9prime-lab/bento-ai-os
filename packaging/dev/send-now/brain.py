"""A scripted OpenAI-compatible model for the send-now run.

    python brain.py PORT [STEP_SECONDS]

The lead hands "survey" work to the specialist `analyst` and reports what came back. The analyst
takes two slow steps (a tool call, then its answer), so there is time to send a message into the
run. Its answer says whether it heard the person: "using INDmoney, as you said" when a message
that arrived mid-run is in its prompt, "with the default data source" when not. Asked whether a
mid-run message belongs to the run, it says "later", so only Send now gets it in.
"""
import asyncio
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
STEP = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
MARK = "ANALYST-SOUL"


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


def _reply(body):
    """-> (seconds to wait, text, tool call or None)"""
    msgs = body.get("messages", [])
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    last = msgs[-1] if msgs else {}
    if "dispatcher" in system.lower():
        return 0, '{"mode":"later","reason":"reads as a separate request"}', None
    if not tools:
        return 0, "ok", None
    # the lead's own prompt quotes each specialist's soul in its team list, so the soul alone
    # doesn't say who is asking: the analyst is the one that cannot hand work on
    if MARK in system and "delegate" not in tools:
        heard = [u for u in users if "WHILE you were working" in u]
        if "list_dir" not in called:
            return STEP, "", ("list_dir", {"path": "."})
        if heard:
            said = heard[-1].split("]\n", 1)[-1].strip()
            return STEP, f"Survey done, and I followed what you added while I worked: {said}", None
        return STEP, "Survey done with the default data source.", None
    # the lead
    back = [m for m in msgs if m.get("role") == "tool"]
    if back and "delegate" in called:
        return 0, "Here is what the analyst found. " + _text(back[-1].get("content"))[:400], None
    if "delegate" in tools and "delegate" not in called and "survey" in (users[-1] if users else "").lower():
        return 0, "", ("delegate", {"subagent": "analyst", "task": "Survey the market and report."})
    return 0, "Noted: " + (users[-1] if users else "")[:200], None


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    wait, text, call = _reply(body)
    if call:
        call = {"name": call[0], "arguments": json.dumps(call[1])}

    async def gen():
        await asyncio.sleep(wait)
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
    await asyncio.sleep(wait)
    msg = {"role": "assistant", "content": text}
    if call:
        msg = {"role": "assistant", "content": None,
               "tool_calls": [{"id": "call_1", "type": "function", "function": call}]}
    return {"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": msg,
            "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
