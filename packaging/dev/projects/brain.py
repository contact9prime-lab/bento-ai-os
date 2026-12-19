"""A scripted OpenAI-compatible model for the projects run.

    python brain.py PORT

As the lead in a project's chat:
- asked about the project's goal, it answers from the brief it was given (the "Goal:" line the
  project's space puts in its prompt), so the run can see the brief reached the model;
- asked to change the headline, it hands the work to the project's site-builder.

As the site-builder (its tools include the Supabase extension's, from "mcp:supabase" in its kit):
it reads the page, writes the new headline, pushes a branch, opens a pull request, then asks the
Supabase extension to add a table, which the gate asks the person about.
"""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
HEADLINE = "Plan your week in a minute"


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
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    users = [_text(m.get("content")) for m in msgs if m.get("role") == "user"]
    q = (users[-1] if users else "").lower()
    last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
    done = [m for m in msgs[last_user + 1:] if m.get("role") == "tool"]
    called = [tc["function"]["name"] for m in msgs[last_user + 1:] if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    ext = sorted(t for t in tools if t.startswith("mcp_supabase_"))

    if "goal" in q:
        goal = re.search(r"Goal: (.+)", system)
        name = re.search(r"The project you're working on: ([^(]+)\(", system)
        if goal and name:
            return f"{name.group(1).strip()} is for this: {goal.group(1).strip()}", None
        return "I don't have a brief for that.", None

    if "headline" in q and "delegate" in tools:
        if "delegate" not in called:
            return "", ("delegate", {"subagent": "site-builder", "task": (
                f"Change the launch page headline to {HEADLINE} in projects/launch/site/index.html, push it on "
                "the branch new-headline and open a pull request. Then add a signups table with the "
                "Supabase extension.")})
        last = _text(done[-1].get("content")) if done else ""
        return "Here is what site-builder said:\n\n" + last[:600], None

    if "headline" in q and "mcp_supabase_apply_migration" in tools:     # the site-builder: no delegate
        page = ""
        for m in done:
            t = _text(m.get("content"))
            if "<h1>" in t:
                page = t[t.find("<!doctype"):] if "<!doctype" in t else t
        steps = [("read_file", {"path": "projects/launch/site/index.html"})]
        if page:
            new = re.sub(r"<h1>.*?</h1>", f"<h1>{HEADLINE}</h1>", page, count=1, flags=re.S)
            new = new[:new.rfind("</html>") + 7] if "</html>" in new else new
            steps.append(("write_file", {"path": "projects/launch/site/index.html", "content": new}))
        steps += [("project_push", {"project": "launch", "branch": "new-headline",
                                    "message": "A clearer headline on the launch page"}),
                  ("project_pr", {"project": "launch", "branch": "new-headline", "title": "A clearer headline",
                                  "body": f"Changes the headline to '{HEADLINE}'."}),
                  ("mcp_supabase_list_tables", {}),
                  ("mcp_supabase_apply_migration", {"name": "0002_signups",
                                                    "query": "create table public.signups(id bigint primary key)"})]
        for name, args in steps:
            if name not in called and name in tools:
                return "", (name, args)
        return ("Changed the headline on new-headline, opened a pull request and added the signups table. "
                f"Extensions I could use here: {', '.join(ext) or 'none'}."), None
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
