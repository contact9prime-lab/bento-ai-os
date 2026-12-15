"""A stand-in model for the turn-resume run: it stalls on a question until Bento is restarted.

Asked with no restart note, it waits forever (the server is stopped under it). Asked again
with Bento's "restarted" note in the prompt, it answers at once, and says so.

    python brain.py 9441
"""
import asyncio
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
SEEN = []


def _text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return str(c or "")


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.get("/seen")
async def seen():
    return SEEN


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    allt = "\n".join(_text(m.get("content")) for m in body.get("messages") or [])
    resumed = "Bento restarted while you were answering" in allt
    SEEN.append({"resumed": resumed, "at": time.time()})
    if not resumed:
        await asyncio.sleep(3600)
    answer = "Carrying on after a restart: the three biggest cities are Tokyo, Delhi and Shanghai."

    async def gen():
        for i in range(0, len(answer), 12):
            yield _chunk({"content": answer[i:i + 12]})
            await asyncio.sleep(0.02)
        yield _chunk({}, "stop")
        yield "data: [DONE]\n\n"
    if body.get("stream"):
        return StreamingResponse(gen(), media_type="text/event-stream")
    return {"choices": [{"message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10}}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
