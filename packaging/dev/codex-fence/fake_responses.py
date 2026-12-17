"""A scripted stand-in for OpenAI's Responses API, enough for Codex CLI to run one turn.

STEPS is a JSON file: a list of [part of a tool's name, its arguments]. The n-th request of a
turn (counted by the tool outputs it carries) calls the n-th step's tool; past the last step it
answers with a short message. Every request is logged to LOG with the tools it offered and the
outputs it carried, so a test can say what Codex saw and what each call answered.

    python fake_responses.py PORT LOG STEPS
"""
import json
import sys
import uuid

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

PORT, LOGF = int(sys.argv[1]), sys.argv[2]
STEPS = json.loads(open(sys.argv[3]).read()) if len(sys.argv) > 3 else [["remember", {"text": "x"}]]
app = FastAPI()


def sse(events):
    for ev in events:
        yield f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n"


def names(body):
    out = []
    for t in body.get("tools") or []:
        if t.get("type") == "function":
            out.append(t.get("name", ""))
        elif t.get("type") == "namespace" or t.get("tools"):
            out += [f"{t.get('name', '')}.{x.get('name', '')}" for x in t.get("tools") or []]
        else:
            out.append(t.get("name") or t.get("type", ""))
    return out


@app.post("/v1/responses")
async def responses(req: Request):
    body = await req.json()
    tools = names(body)
    items = body.get("input") or []
    outputs = [i for i in items if isinstance(i, dict) and i.get("type") == "function_call_output"]
    with open(LOGF, "a") as f:
        f.write(json.dumps({"tools": tools, "outputs": [str(o.get("output"))[:400] for o in outputs],
                            "raw": [{k: (v if k != "parameters" else "…") for k, v in t.items()
                                     if k not in ("description",)} for t in body.get("tools") or []][:40]}) + "\n")
    rid = "resp_" + uuid.uuid4().hex[:12]
    evs = [{"type": "response.created", "response": {"id": rid}}]
    n = len(outputs)
    if n < len(STEPS):
        want, args = STEPS[n]
        pick = next((t for t in tools if want in t), "")
        ns, _, nm = pick.rpartition(".")
        item = {"type": "function_call", "id": "fc_" + uuid.uuid4().hex[:8], "call_id": "call_" + uuid.uuid4().hex[:8],
                "name": nm or pick or want, "arguments": json.dumps(args)}
        if ns:
            item["namespace"] = ns
        evs.append({"type": "response.output_item.done", "item": item})
    else:
        text = "Done. " + (str(outputs[-1].get("output"))[:80] if outputs else "")
        evs.append({"type": "response.output_item.done",
                    "item": {"type": "message", "role": "assistant", "id": "msg_" + uuid.uuid4().hex[:8],
                             "content": [{"type": "output_text", "text": text}]}})
    evs.append({"type": "response.completed", "response": {"id": rid, "usage": {
        "input_tokens": 100, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 10,
        "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 110}}})
    return StreamingResponse(sse(evs), media_type="text/event-stream")


@app.get("/v1/models")
async def models():
    return JSONResponse({"object": "list", "data": [], "models": []})


uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
