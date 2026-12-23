"""A scripted OpenAI-compatible model for the knowledge graph and project team run.

    python brain.py PORT

- Asked to fill the graph from memories ("You keep the knowledge graph"), it reads each numbered
  memory and turns "X works at Y", "X uses Y" and the like into facts, as a model would.
- Asked to learn from a chat turn ("memory subsystem"), it keeps what the user said about who
  works where, as facts.
- In a chat it answers in one line, and says which facts about the question it was given, so the
  run can see the graph reaching the lead.
"""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
REL = re.compile(r"^(?P<s>[A-Z][\w' -]*?) (?P<r>works at|uses|is based in|posts on|sells|lives in|runs) (?P<o>.+?)\.?$")


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, model, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": model, "choices": [{"index": 0, "delta": delta,
                                                               "finish_reason": finish}]}) + "\n\n"


def _facts_from(line):
    m = REL.match(line.strip())
    if not m:
        return None
    obj = {"works at": "org", "uses": "tool", "is based in": "place", "lives in": "place", "posts on": "concept",
           "sells": "concept", "runs": "org"}[m["r"]]
    subj = "org" if m["r"] in ("is based in", "sells") else "project" if m["r"] == "posts on" else "person"
    return {"subject": m["s"].strip(), "relation": m["r"], "object": m["o"].strip(),
            "subject_type": subj, "object_type": obj}


def _reply(body):
    msgs = body.get("messages", [])
    allt = "\n".join(_text(m.get("content")) for m in msgs)
    if "You keep the knowledge graph" in allt:
        out = []
        for m in re.finditer(r"^(\d+)\. (.+)$", allt, re.M):
            f = _facts_from(m.group(2))
            if f:
                out.append({"from": int(m.group(1)), **f})
        return json.dumps({"facts": out})
    if "memory subsystem" in allt:
        user = re.search(r"User: (.+?)\n\nAssistant:", allt, re.S)
        facts = [f for f in (_facts_from(x) for x in re.split(r"[.;]\s*", user.group(1) if user else "")) if f]
        return json.dumps({"user_memories": [], "space_memories": [], "session_memories": [],
                           "facts": [{**f, "scope": "global"} for f in facts]})
    system = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "system")
    heard = re.findall(r"^- (.+ —.+→ .+)$", system, re.M)
    return "Noted. Facts I was given: " + ("; ".join(heard[:3]) or "none") + "."


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    model = str(body.get("model") or "fake-1")
    text = _reply(body)

    async def gen():
        yield _chunk({"role": "assistant", "content": text}, model)
        yield _chunk({}, model, "stop")
        yield "data: [DONE]\n\n"
    if body.get("stream"):
        return StreamingResponse(gen(), media_type="text/event-stream")
    return {"id": "x", "object": "chat.completion", "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
