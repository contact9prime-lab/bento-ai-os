"""A scripted OpenAI-compatible model for the projects run.

    python brain.py PORT

Asked to change the launch page's headline and preview it, it calls the real tools in turn:
write_file (the page, inside the project's folder), project_push (a branch), project_pr (a pull
request) and project_preview (that branch on its own address), then answers with the address it
was given. Anything else is a plain answer.
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Launch</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main>
    <h1>Plan your week in a minute</h1>
    <p class="line">Something new is coming. Leave your email and you'll hear first.</p>
    <form id="join">
      <input type="email" name="email" required placeholder="you@example.com">
      <button>Join the waitlist</button>
    </form>
    <p id="said" hidden>Thanks, you're on the list.</p>
  </main>
  <script src="config.js"></script>
  <script src="join.js"></script>
</body>
</html>
"""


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
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    if not tools:
        return "ok", None
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    q = (users[-1] if users else "").lower()
    last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
    done = [m for m in msgs[last_user + 1:] if m.get("role") == "tool"]
    called = [tc["function"]["name"] for m in msgs[last_user + 1:] if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    if "headline" in q and "write_file" not in tools and "delegate" in tools:
        # the lead's own file tools are held back when a specialist fits (dispatch.py): the change
        # is the project's app-builder's, and the preview is the lead's own to give
        steps = [("delegate", {"subagent": "app-builder", "task": (
                     "Change the launch page headline to Plan your week in a minute in "
                     "projects/launch/site/index.html, push it on the branch new-headline and open a pull request.")}),
                 ("project_preview", {"project": "launch", "branch": "new-headline"})]
        for name, args in steps:
            if name not in called and name in tools:
                return "", (name, args)
        last = _text(done[-1].get("content")) if done else ""
        addr = next((w for w in last.split() if w.startswith("http")), "")
        return (f"Done. app-builder changed the headline to **Plan your week in a minute** on the branch "
                f"`new-headline` and opened a pull request. Try it at {addr}"), None
    if "headline" in q:
        steps = [("write_file", {"path": "projects/launch/site/index.html", "content": PAGE}),
                 ("project_push", {"project": "launch", "branch": "new-headline",
                                   "message": "A clearer headline on the launch page"}),
                 ("project_pr", {"project": "launch", "branch": "new-headline", "title": "A clearer headline",
                                 "body": "Changes the headline to 'Plan your week in a minute'."}),
                 ("project_preview", {"project": "launch", "branch": "new-headline"})]
        for name, args in steps:
            if name not in called and name in tools:
                return "", (name, args)
        last = _text(done[-1].get("content")) if done else ""
        addr = next((w for w in last.split() if w.startswith("http")), "")
        return (f"Done. The headline now reads **Plan your week in a minute**, on the branch `new-headline` "
                f"with a pull request open. Try it at {addr}"), None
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
            yield _chunk({"role": "assistant", "content": text}, model)
            yield _chunk({}, model, "stop")
        yield "data: [DONE]\n\n"
    if body.get("stream"):
        return StreamingResponse(gen(), media_type="text/event-stream")
    msg = {"role": "assistant", "content": text or None}
    if call:
        msg["tool_calls"] = [{"id": f"call_{time.time_ns()}", "type": "function", "function": call}]
    return {"id": "x", "object": "chat.completion", "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
