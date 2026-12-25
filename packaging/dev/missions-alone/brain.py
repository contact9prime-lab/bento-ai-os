"""A scripted OpenAI-compatible model for the missions-that-work-by-themselves run.

    python brain.py PORT

It answers the four closed questions a mission asks (set it up, plan, what next, judge a step) and, given
tools, does what a team would: the master hands the step to its people and finishes; the specialist
asks the connected service to send the invitation, which Bento keeps for the person's yes.
"""
import json
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
SLOW = 0.6

DRAFT = {"title": "Fill the Thursday pottery class", "target": "40 students on the class list", "measure": "Names on the class list, read from classes.csv",
         "unit": "students", "from": 19, "to": 40, "due": "2027-02-28", "hours": {}, "risks": ["message", "post"], "limits": {"sends_day": 2, "looks_day": 12},
         "first": "Ask the people who came once whether they'd come again", "question": ""}
PLAN = {"approach": "Let people try a class before asking them to join.", "beliefs": [
    {"text": "People join after trying a class", "sure": 60, "evidence": "31 of 38 who joined last year came to an evening first", "wrong_if": "nobody who tries joins"},
    {"text": "Thursdays fill faster than Mondays", "sure": 40, "evidence": "a guess", "wrong_if": "Monday has more names"}],
    "missing": [{"ask": "How many can you teach at once?", "why": "It decides how many evenings to plan."}], "now": {"n": 19, "source": "class list"}}
NEXT = {"going": "Open evenings work better than ads, so it's planning another.", "options": [
    {"title": "Invite last month's visitors back", "brief": "Write a short invitation and send it to the 86 people who came to an evening.", "value": 5, "evidence": 4, "cost": 1,
     "risk": 2, "why": "They already know the room"},
    {"title": "Buy a paid ad", "brief": "Draft an ad.", "value": 3, "evidence": 1, "cost": 4, "risk": 3, "why": "The last one brought nobody"}],
    "pick": 1, "why": "Most people who joined had visited first.", "expect": {"what": "new students", "low": 1, "high": 3, "unit": "students", "judge_in_minutes": 2880},
    "wake_in_minutes": 2880, "wake_why": "Most answers come within two days", "then": {"title": "Ask March's visitors what stopped them", "why": "Half came once and never again"}, "reached": False, "reachable": True}
STUDY = {"questions": [{"q": "What brings people to evening classes, and how many who try one join?", "why": "It decides what to do first", "where": "web"},
                       {"q": "Who is on the class list, and how did each of them find the room?", "why": "The real starting number", "where": "here"},
                       {"q": "What does a try-out evening cost to run?", "why": "How many can be held", "where": "here"}]}
TURN = {"understood": "You want whole evenings sold to companies nearby, instead of filling seats one by one.", "approach": "Sell whole evenings to companies that can walk over.",
        "stops": ["Try-out evenings for single guests", "Paid ads"], "starts": ["Write to five offices nearby", "A fixed price for ten people"], "stop_now": True,
        "next": {"title": "List the offices within a mile", "why": "They can walk over after work"}, "effect": "First bookings usually take two weeks, so February is tighter.",
        "risks": ["message"], "wrong": [2], "goal": {}}
JUDGE = {"actual": 2, "source": "class list", "words": "Two people joined.", "now": {"n": 21, "source": "class list"},
         "beliefs": [{"n": 1, "sure": 75, "evidence": "2 more joined after a visit"}], "new_belief": None}


def _text(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    words = "\n".join(_text(m.get("content")) for m in msgs if m.get("role") != "tool")
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    if not tools:
        if "set up a mission that will work" in words:
            return json.dumps(DRAFT), None
        if "WHAT MUST BE KNOWN" in words:
            return json.dumps(STUDY), None
        if "WANTS TO CHANGE DIRECTION" in words:
            return json.dumps(TURN), None
        if "Write the working plan" in words:
            return json.dumps(PLAN), None
        if "JUDGE THIS STEP" in words:
            return json.dumps(JUDGE), None
        if "What should happen next?" in words:
            n, his = json.loads(json.dumps(NEXT)), re.search(r"- #(\w+) \[todo\] ([^\n]+?) \(YOURS", words)
            if his:                                            # there is a goal behind it: it does the first of its own steps on that plan
                n["options"][0].update(title=his[2], plan="#" + his[1], finishes=True)
                n["plan_change"] = {"add": [{"title": "Compare who came with who joined", "by": "bento"}], "drop": []}
            return json.dumps(n), None
        return "ok", None
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
    if "finish" in tools:                                      # the mission's master
        if "delegate" not in called:
            step = "send the invitation" if "This step of the goal" in words else "look at the class list and what worked before"
            if "Study for this goal" in words:
                return "", ("delegate", {"subagent": "analyst", "task": "Study: read the class list and the costs."})
            return "", ("delegate", {"subagent": "growth", "task": f"Please {step}."})
        if "Study for this goal" in words:
            return "", ("finish", {"summary": "Q1\n31 of 38 who joined last year came to an evening first (classes.csv).\n\nQ2\n19 on the class list today. 12 heard of it from a friend, 7 walked past (classes.csv).\n\nQ3\nAbout 40 in clay and firing for ten people (costs.csv)."})
        return "", ("finish", {"summary": "FINISHED\n\nThe invitation is written and waiting for your yes. 19 on the class list."})
    if "work_on_goal" in tools:                                # the lead, in chat
        if "WAYS TO REACH" in words and "work_on_goal" not in called and re.search("by yourself|40 students", words):
            d = DRAFT
            return "", ("work_on_goal", {"title": "Fill the Monday pottery class", "target": d["target"], "measure": d["measure"], "unit": d["unit"], "from_n": 3, "to_n": 12,
                                         "due": d["due"], "risks": d["risks"], "first": d["first"]})
        return ("It's working on it now. You'll see each step in Missions, and it asks before anything is sent." if "work_on_goal" in called else "Sure."), None
    send = next((t for t in tools if t.startswith("mcp_") and "send_invitation" in t), "")
    if send and send not in called and "send the invitation" in words:
        return "", (send, {"to": "86 people who came to an evening", "words": "Come back on Thursday: the wheel is yours for an hour, and the clay is free."})
    return ("The invitation is saved for a yes. 19 on the class list." if send in called else "19 students are on the class list. Evenings brought most of them."), None


def _chunk(delta, model, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": model,
                                  "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


@app.get("/v1/models")
async def models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    import asyncio
    body = await req.json()
    model = str(body.get("model") or "fake-1")
    text, call = _reply(body)
    await asyncio.sleep(SLOW)
    if not body.get("stream"):
        return {"id": "x", "object": "chat.completion", "model": model, "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 200, "total_tokens": 1100}}

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function",
                                                               "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}, model)
        else:
            yield _chunk({"role": "assistant", "content": text}, model)
        yield _chunk({}, model, "tool_calls" if call else "stop")
        yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": model, "choices": [],
                                     "usage": {"prompt_tokens": 900, "completion_tokens": 200, "total_tokens": 1100}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
