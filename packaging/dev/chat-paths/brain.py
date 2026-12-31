"""A scripted model for the chat-paths run: builds a small class planner with create_app, one step a turn, two ways.

    python brain.py PORT HEARD_FILE

What it was given each turn (the words of the conversation) is written to HEARD_FILE, so the run can check it only knows the way it is on."""
import json
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
HEARD = Path(sys.argv[2])


def _text(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


DAYS = [("Mon", "Wheel basics", 6), ("Tue", "Glazing", 4), ("Thu", "Open evening", 9), ("Sat", "Kids and clay", 8)]
CSS = """body{margin:0;font:16px/1.5 system-ui;background:var(--bg,#faf7f2);color:var(--txt,#2b2622);padding:26px}
h1{font-size:30px;margin:0 0 4px}
p{margin:0 0 18px;opacity:.7}
.row{display:flex;gap:14px;align-items:center;padding:14px 16px;border-radius:12px;background:#fff;margin-bottom:10px;box-shadow:0 1px 3px #0002}
.row b{width:52px;color:#b4552d}
.row span{flex:1}"""


def page(css="", top="", bars=False, foot="Clay Room"):
    rows = "\n".join(f'<div class="row"><b>{d}</b><span>{n}</span>' + (f'<i class="bar" style="width:{k * 22}px"></i>' if bars else "") + f"<em>{k} coming</em></div>" for d, n, k in DAYS)
    return f"""<!doctype html>
<html><head><title>Class planner</title><style>
{CSS}
{css}
</style></head><body>
<h1>Class planner</h1>
{top}
<p>This week at the studio</p>
{rows}
<footer>{foot}</footer>
</body></html>"""


BARS = ".bar{height:12px;border-radius:6px;background:linear-gradient(90deg,#e08a5b,#b4552d)}"
BOARD = """<!doctype html>
<html><head><title>Class planner</title><style>
body{margin:0;font:16px/1.4 system-ui;background:#17323a;color:#fff;padding:26px}
h1{font-size:30px;margin:0 0 16px}
.g{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.d{border-radius:18px;padding:18px;min-height:230px;display:flex;flex-direction:column;justify-content:space-between;color:#17323a}
.d b{font-size:44px;line-height:1}
.dots{letter-spacing:4px;font-size:20px}
</style></head><body>
<h1>Class planner</h1>
<div class="g">""" + "\n".join(f'<div class="d" style="background:{c}"><span>{d}<br>{n}</span><b>{k}</b><span class="dots">{"●" * k}</span></div>' for (d, n, k), c in zip(DAYS, ("#ffd28f", "#9fe0c8", "#ffb3a7", "#b9c8ff"))) + """</div>
</body></html>"""
STEPS = [("planner for my pottery classes", page(), "Here is your class planner: the week's classes and how many are coming to each."),
         ("bars", page(BARS, bars=True), "Each class has a bar now, so you see at a glance which ones are filling."),
         ("who teaches", page(BARS, bars=True, foot="Taught by Maya and Omar"), "It says who teaches at the bottom."),
         ("colourful board", BOARD, "Now it's a board: one coloured tile for each day, with a big number and a dot for everyone coming."),
         ("next open evening", page(top="<p><strong>Next open evening: Thursday, 7 in the evening</strong></p>"), "The next open evening stands at the top now.")]


def _reply(body):
    msgs = body.get("messages", [])
    said = " ".join(_text(m.get("content")) for m in msgs)
    if not body.get("tools"):
        return ("“The first way” is calmer and quicker to read down, and says who teaches. “Make it a colourful board instead” shows the whole week in one look and would work on a wall. Take the list for yourself and the board for a screen in the studio." if "They parted after" in said else "ok"), None
    at = max(i for i, m in enumerate(msgs) if m.get("role") == "user")
    ask, called = _text(msgs[at].get("content")), [tc["function"]["name"] for m in msgs[at:] for tc in (m.get("tool_calls") or [])]
    if not called:
        with HEARD.open("a") as f:
            f.write(json.dumps({"ask": ask[-200:], "before": [_text(m.get("content"))[:80] for m in msgs[:at] if m.get("role") == "user"]}) + "\n")
    for words, html, answer in STEPS:
        if words in ask.lower() and "attached version" not in ask:
            return ("", ("create_app", {"name": "Class planner", "icon": "🏺", "description": "The week's pottery classes", "html": html})) if "create_app" not in called else (answer, None)
    return "Here you go.", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    text, call = _reply(await req.json())

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            for i in range(0, len(text), 24):
                yield _chunk({"role": "assistant", "content": text[i:i + 24]})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
