"""A scripted OpenAI-compatible model for the flow-ai-steps run.

    python brain.py PORT SITE_URL

Asked to plan a flow ("You plan flows"), it answers JSON: a part in the browser, a made-up click
(which Bento drops and names), a question for an agent and a message. Handed the browser part, it
opens the sign-in page, hands the sign-in to the person (browser_wait_for_person), presses
"Download statement" and adds what it did to the flow (flow_add_browser_steps)."""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
SITE = sys.argv[2]


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


PLAN = {"steps": [
    {"kind": "browse", "what": f"open the Ledger at {SITE}/login, sign in, and press Download statement"},
    {"kind": "click", "target": {"name": "Download"}},
    {"kind": "ask", "agent": "researcher", "task": "Say in two lines what this statement shows: {last}"},
    {"kind": "send", "to": "notify", "text": "{last}"},
]}


def _reply(body):
    msgs = body.get("messages", [])
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    if "You plan flows" in system or (users and "Plan the steps of a flow" in users[-1]):
        return json.dumps(PLAN), None
    if not tools:
        return "ok", None
    last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
    turn = msgs[last_user + 1:]
    called = [tc["function"]["name"] for m in turn if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
    back = [_text(m.get("content")) for m in turn if m.get("role") == "tool"]
    ask = users[-1] if users else ""
    if "In the shared browser:" in ask:
        flow = (re.search(r'flow_add_browser_steps\(flow="([^"]+)", at=(\d+)\)', ask) or [None, "", "0"])
        if "browser_open" not in called:
            return "", ("browser_open", {"url": SITE + "/login"})
        if "browser_wait_for_person" not in called:
            return "", ("browser_wait_for_person", {"reason": "Sign in to the Ledger, then press Done."})
        if "browser_click" not in called:
            return "", ("browser_click", {"text": "Download statement"})
        if "flow_add_browser_steps" not in called:
            return "", ("flow_add_browser_steps", {"flow": flow[1], "at": int(flow[2])})
        return ("Done. You signed in, I opened the statement, and those steps are in your flow now. "
                "Your sign-in isn't kept, so a replay stops at the sign-in page for you."), None
    return "Noted.", None


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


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
