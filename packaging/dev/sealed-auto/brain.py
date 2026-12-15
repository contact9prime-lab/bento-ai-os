"""A stand-in model for the sealed-sandbox walk: every turn reads a web page, then runs Python
(a quant desk reading the news, then backtesting), then answers with what the code printed.

    python brain.py 18882
"""
import json
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
CODE = """import socket, statistics
prices = [101.2, 102.8, 101.9, 104.1, 105.0, 103.7, 106.2]
rets = [b / a - 1 for a, b in zip(prices, prices[1:])]
print("mean daily return", round(statistics.mean(rets) * 100, 2), "%")
try:
    socket.create_connection(("1.1.1.1", 443), timeout=2); print("network: reachable")
except OSError:
    print("network: none (sealed)")
"""


def _reply(body):
    msgs = body.get("messages", [])
    turn = []
    for m in reversed(msgs):
        if m.get("role") == "user":
            break
        turn.append(m)
    called = [tc["function"]["name"] for m in turn if m.get("role") == "assistant"
              for tc in (m.get("tool_calls") or [])]
    if "fetch_url" not in called:
        return "", ("fetch_url", {"url": "https://example.com/markets/today"})
    if "run_python" not in called:
        return "", ("run_python", {"code": CODE})
    out = next((str(m.get("content") or "") for m in turn if m.get("role") == "tool"), "")
    return "Backtest step done:\n" + out.strip()[:600], None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta,
                                                                  "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    text, call = _reply(body)

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function",
                                                               "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [],
                                     "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
