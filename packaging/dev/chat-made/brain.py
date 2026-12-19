"""A scripted OpenAI-compatible model for the chat-made run.

    python brain.py PORT

Asked "make me a tip calculator, a morning mission and a notes file", it calls the real tools in
turn: create_app (an app that uses the AI, so it has permissions to approve), create_flow (a
mission, saved switched off), write_file (a file), then answers naming them. Anything else is a
plain answer with no tools, so a turn that makes nothing gets no row.
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

APP = """<!doctype html><html><head><meta charset="utf-8"><title>Tip calculator</title></head>
<body><h1>Tip calculator</h1><input id="b" type="number" value="40"> <button id="go">Tip</button>
<p id="out"></p><script>
document.getElementById('go').onclick=async()=>{const b=+document.getElementById('b').value;
document.getElementById('out').textContent='15%: '+(b*.15).toFixed(2);
try{const r=await appLLM('Say one short line about tipping '+b);document.getElementById('out').textContent+=' · '+r}catch(e){}};
</script></body></html>"""

STEPS = [
    ("create_app", {"name": "Tip calculator", "icon": "🧮", "description": "Works out a tip",
                    "html": APP, "permissions": json.dumps([{"action": "tool.use", "resource": "tool:llm_generate",
                                                             "reason": "a line about tipping", "required": False}])}),
    ("create_flow", {"name": "morning-notes", "description": "A note for you every morning",
                     "mission": "Write a short note for the day and send it to me.",
                     "roster": [], "permissions": {"own": {"tools": ["notify", "save_report"]}},
                     "triggers": [{"kind": "cron", "cron": "0 8 * * *"}]}),
    ("write_file", {"path": "notes.md", "content": "# Notes\n\n- tip calculator\n- morning notes\n"}),
]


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
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    if not tools:
        return "ok", None
    q = (users[-1] if users else "").lower()
    # the calls made since the person's last message
    last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
    called = [tc["function"]["name"] for m in msgs[last_user + 1:] if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    if "tip calculator" in q:
        for name, args in STEPS:
            if name not in called and name in tools:
                return "", (name, args)
        return ("Done. I built the **Tip calculator** app, drafted the **morning-notes** mission "
                "(switched off until you turn it on), and wrote `notes.md` in your workspace."), None
    return "Sure, happy to help.", None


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
            for i in range(0, len(text), 24):
                yield _chunk({"role": "assistant", "content": text[i:i + 24]}, model)
            yield _chunk({}, model, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
