"""A scripted OpenAI-compatible model for the missions-that-work-by-themselves run.

    python brain.py PORT

It answers the four closed questions a mission asks (set it up, plan, what next, judge a step) and, given
tools, does what a team would: the master hands the step to its people and finishes; the specialist
asks the connected service to send the invitation, which Bento keeps for the person's yes.
"""
import json
import os
import re
import sys
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
SLOW, THINK = 0.6, float(os.environ.get("BRAIN_THINK", "0"))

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
    {"title": "Buy a paid ad", "brief": "Draft an ad.", "value": 3, "evidence": 1, "cost": 4, "risk": 3, "why": "The last one brought nobody"},
    {"title": "Compare who came with who joined", "brief": "Read the sign-up sheets and the class list, and say which evenings brought people who stayed.", "value": 4, "evidence": 3, "cost": 1,
     "risk": 1, "why": "It says which evening to hold again", "expect": {"what": "a list by evening", "low": None, "high": None, "unit": ""}}],
    "pick": 1, "with": [3], "why": "Most people who joined had visited first.", "expect": {"what": "new students", "low": 1, "high": 3, "unit": "students", "judge_in_minutes": 2880},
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


MONEY = {"title": "Grow a small account to $500", "target": "The account is worth 500 dollars", "measure": "The equity the broker shows", "unit": "dollars", "from": 100, "to": 500,
         "due": "", "hours": {}, "risks": ["money"], "limits": {"looks_day": 40}, "services": ["broker"], "first": "Look at the account and one share's prices", "question": ""}
SHARES, BUYS = ["ALDR", "CALO", "ESKO", "BRNX", "FNDX", "DUNE"], [0]


def _money_next():
    s = SHARES[BUYS[0] % len(SHARES)]
    BUYS[0] += 1
    return {"going": "Small orders, one share at a time.", "options": [
        {"title": f"Buy about 20 dollars of {s}", "brief": f"Place the order: about 20 dollars of {s}, at no more than its price now. Then read the account.", "value": 3, "evidence": 2, "cost": 1, "risk": 3, "why": "Small, and it can be sold"},
        {"title": "Wait for a lower price", "brief": "Only look.", "value": 1, "evidence": 1, "cost": 1, "risk": 1, "why": "Nothing says it will come"}],
        "pick": 1, "why": f"{s} isn't held yet.", "expect": {"what": "the account's worth", "low": 98, "high": 103, "unit": "dollars", "judge_in_minutes": 1440}, "wake_in_minutes": 1440,
        "wake_why": "A day of prices says more than an hour", "reached": False, "reachable": True, "reach_why": "",
        "wake_if": [{"kind": "number", "number": _money_next.number, "when": "below", "than": 90, "why": "It is losing"}] if _money_next.number else []}


_money_next.number = ""
BLANKET = {"title": "Turn 200 dollars into 1,000", "target": "The account is worth 1,000 dollars", "measure": "The equity the broker shows", "unit": "dollars", "from_n": 200, "to_n": 1000,
           "risks": ["money"], "services": ["broker"], "first": ""}
SETTLED = [{"about": k, "is": "as they said when they set it up", "from": "you"} for k in ("loss", "time", "where", "who", "account", "which")]
BRIEF = {"way": "Hold try-out evenings and write to the people who came.", "ways": [], "people": [], "code": False, "services": [], "keeps": [], "rules": [], "stops": "", "odds": ""}
WAY = {"way": "Test two slow rules on a year of prices, practise the better one on paper, then trade small.",
       "ways": [{"title": "A slow trend rule", "for": "It can be tested on the prices here before a dollar moves", "against": "It may do no better than just holding", "chosen": True},
                {"title": "Day trading", "for": "It is the only fast road on paper", "against": "Most people who try it lose, and costs eat small orders"},
                {"title": "Hold one share", "for": "Cheap and simple", "against": "One bad month takes half of it"}],
       "people": [{"name": "trader", "new": False, "job": "Reads prices and prepares each order."}, {"name": "sceptic", "new": False, "job": "Looks for what is wrong before an order goes out."},
                  {"name": "backtester", "new": True, "job": "Tests a rule on past prices and says what it would have made and lost.", "tools": ["read_file", "run_python", "save_report"]}],
       "code": True, "services": [{"name": "broker", "for": "prices and orders"}, {"name": "newswire", "for": "news on the shares it holds"}],
       "keeps": [{"table": "trades", "what": "Each order, on paper or real, and why", "columns": {"day": "date", "symbol": "text", "price": "number", "why": "text"}, "when": "After each order"},
                 {"table": "rule_tests", "what": "What each rule made on past prices", "columns": {"rule": "text", "made": "number", "worst_fall": "number", "tested": "date"}, "when": "After each test"}],
       "rules": ["Never more than 25 dollars in one order", "No borrowing and no options", "Practise a rule on paper for two weeks before real money"],
       "stops": "The account falls to 150 dollars, or a rule loses to holding three times running.", "odds": "Unlikely within a year: it needs five times the money, and a good year is closer to one tenth more."}


MOVED = {"understood": "60 students now, so seats one by one won't get there. Whole evenings for companies carry the difference.", "approach": "Try-out evenings with friends, and whole evenings sold to companies nearby.",
         "stops": [], "starts": [], "stop_now": False, "next": None, "effect": "It needs about four company evenings before the end of February.", "risks": ["message"], "wrong": [], "goal": {},
         "new": [{"title": "Offer whole evenings to five companies nearby", "brief": "Find five offices within a mile and write each an offer.", "done_when": "five offers written"}],
         "road": [{"title": "Find out why people join", "done_when": "We know where all 19 came from", "state": "done"}, {"title": "Fill two try-out evenings", "done_when": "20 people have a seat", "to_n": 20, "unit": "seats", "state": "now"},
                  {"title": "Sell whole evenings to companies", "done_when": "4 evenings booked", "to_n": 4, "unit": "evenings", "state": "todo"}, {"title": "Keep the class full", "done_when": "60 on the list for two weeks", "state": "todo"}]}


ROAD = {"road": [{"title": "Find out why people join", "done_when": "We know where all 19 came from", "state": "done"}, {"title": "Fill the try-out evenings", "done_when": "Two evenings with ten people each", "state": "now"},
                 {"title": "Turn visitors into members", "done_when": "30 on the class list", "state": "todo"}, {"title": "Keep the class full", "done_when": "40 on the list for two weeks", "state": "todo"}],
        "learned": [{"text": "Between 30 and 40 in 100 people who try one evening join within a month.", "from": "two adult-learning boards"},
                    {"text": "12 of the 19 on the list heard of it from a friend.", "from": "classes.csv"}, {"text": "A try-out evening costs about 40 for ten people.", "from": "costs.csv"}]}
PLAN.update(ROAD)
GROW = {**ROAD, "better": {"approach": "Ask every visitor to bring a friend to the next evening.", "why": "Most who joined came through a friend.", "same_direction": True}, "questions": [], "words": "",
        # something that worked and would be used again: a goal may offer an app for it (goalapp.py)
        "app": {"name": "Evening tracker", "does": "Shows who came to each try-out evening and who joined after, and takes a new evening in one line.", "why": "It has counted this by hand for three evenings."}}
APP_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>Evening tracker</title><style>body{font:16px system-ui;margin:24px}h1{font-size:22px}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:8px;border-bottom:1px solid #ddd}form{display:flex;gap:8px;margin-top:16px}input{flex:1;padding:8px}</style></head><body>
<h1>Evening tracker</h1><table id="t"><tr><th>Evening</th><th>Came</th><th>Joined</th></tr></table>
<form id="f"><input id="e" placeholder="8 January, 12 came, 5 joined" aria-label="A new evening"><button>Add</button></form>
<script>var rows=[["8 October",11,4],["12 November",9,2],["3 December",14,6]];
function draw(){var t=document.getElementById("t");while(t.rows.length>1)t.deleteRow(1);rows.forEach(function(r){var tr=t.insertRow();r.forEach(function(c){tr.insertCell().textContent=c})})}
(window.appData?appData.get("rows"):Promise.resolve(null)).then(function(v){if(v)rows=v;draw()}).catch(draw);
document.getElementById("f").onsubmit=function(ev){ev.preventDefault();var m=/^(.+?),\\s*(\\d+)\\D+(\\d+)/.exec(document.getElementById("e").value);if(!m)return;rows.push([m[1],+m[2],+m[3]]);if(window.appData)appData.set("rows",rows);draw();ev.target.reset()};</script>
</body></html>"""
ONWARD = {"words": "It took nine weeks: 40 on the list, from 19. Six try-out evenings brought 14 of them.",
          "learned": [{"text": "Two in three new students came with a friend.", "from": "the sign-up sheets"}, {"text": "Paid ads brought nobody.", "from": "one ad, three days"},
                      {"text": "18:30 suits people better than 18:00.", "from": "what eleven visitors said"}],
          "aims": [{"words": "Open a second evening and fill it too", "target": "40 students on the Tuesday list", "to_n": 40, "months": 3, "due": "", "why": "Eleven people are waiting for a place."},
                   {"words": "Keep the Thursday class full until summer", "target": "40 on the list every week", "to_n": 40, "due": "", "why": "Two or three leave each month."}]}


def _text(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    words = "\n".join(_text(m.get("content")) for m in msgs if m.get("role") != "tool")
    tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
    cash = "small account to $500" in words or "100 dollars" in words
    big = "200 dollars into 1,000" in words or "200 dollars to 1,000" in words
    if big and not tools:
        if "CLEAR ENOUGH TO START" in words:
            told = "ANSWERED" in words or "They said:" in words
            return json.dumps({"blanket": True, "settled": [{"about": "borrowing", "is": "never", "from": "company"}, {"about": "where", "is": "the connected broker", "from": "service"}],
                               "ask": [] if told else [{"about": "loss", "q": "How much of the 200 can you afford to lose?", "why": "It decides how bold it can be", "choices": ["None of it", "50 dollars", "All of it"]},
                                                       {"about": "time", "q": "By when do you want it?", "why": "Fast means far more risk", "choices": ["Within a year", "In five years", "No hurry"]},
                                                       {"about": "style", "q": "Small orders often, or a few shares held for months?", "why": "They need different people and tools", "choices": ["Hold for months", "Trade often", "Whatever tests best"]}]}), None
        if "WHAT MUST BE KNOWN" in words:
            return json.dumps({"questions": [{"q": "What does the account hold, and what do the shares cost?", "why": "The real starting number", "where": "here"}]}), None
        if "Propose ONE way" in words:
            return ("Day trading can't work with 200 dollars. I'd test one slow rule on past prices first." if "sceptic" in words.lower() else "Follow the shares that are rising, one small order at a time, and sell when they turn."), None
        if "biggest hole" in words:
            return "Nobody has tested it. I'd back a slow rule, tested on a year of prices before any money.", None
        if "HOW WILL THIS BE DONE" in words:
            return json.dumps(WAY), None
        if "Write the working plan" in words:
            return json.dumps({"approach": WAY["way"], "beliefs": [{"text": "A slow rule beats just holding here", "sure": 35, "evidence": "nobody has tested it", "wrong_if": "it makes less on last year's prices"}],
                               "missing": [], "now": {"n": 200, "source": "the broker"}}), None
    cash = cash or big
    if not tools and cash:
        n = re.search(r"- (\w+:\S*equity) = ", words)
        _money_next.number = n[1] if n else ""
        if "set up a mission that will work" in words:
            return json.dumps(MONEY), None
        if "CLEAR ENOUGH TO START" in words:
            return json.dumps({"blanket": False, "settled": SETTLED, "ask": []}), None
        if "HOW WILL THIS BE DONE" in words:
            return json.dumps({**BRIEF, "way": "Small orders in several shares, held for weeks."}), None
        if "WHAT MUST BE KNOWN" in words:
            return json.dumps({"questions": [{"q": "What does the account hold, and what do the shares cost?", "why": "The real starting number", "where": "here"}]}), None
        if "Write the working plan" in words:
            return json.dumps({"approach": "Small orders in several shares, held for weeks.", "beliefs": [{"text": "Five times the money is a long shot", "sure": 95, "evidence": "The best share here rose by half in a year", "wrong_if": "a share doubles in a month"}],
                               "missing": [], "now": {"n": 100, "source": "the broker"}}), None
        if "JUDGE THIS STEP" in words:
            return json.dumps({"actual": 100, "source": "the broker", "words": "The account is worth what it was.", "now": {"n": 100, "source": "the broker"}, "beliefs": [], "new_belief": None}), None
        if "What should happen next?" in words:
            return json.dumps(_money_next()), None
    if not tools:
        if "set up a mission that will work" in words:
            return json.dumps(DRAFT), None
        if "CLEAR ENOUGH TO START" in words:
            return json.dumps({"blanket": False, "settled": SETTLED, "ask": []}), None
        if "HOW WILL THIS BE DONE" in words:
            return json.dumps(BRIEF), None
        if "WHAT MUST BE KNOWN" in words:
            return json.dumps(STUDY), None
        if "THE PERSON CHANGED THE GOAL" in words:             # each mission that is out gets a word of its own
            out = re.findall(r"- #(\w+) ([^\n\[]+?) \[(?:being done|about to go out|ready, waiting for their yes)\]", words)
            return json.dumps({**MOVED, "missions": [{"id": i, "do": "change", "how": "Ask each of them to bring a friend"} if t.startswith("Invite") else {"id": i, "do": "carry", "how": "The same list helps either way"} for i, t in out]}), None
        if "WANTS TO CHANGE DIRECTION" in words:
            return json.dumps(TURN), None
        if "STEP BACK." in words:
            return json.dumps(GROW), None
        if "IT IS OVER:" in words:
            return json.dumps(ONWARD), None
        if "Write the working plan" in words:
            return json.dumps(PLAN), None
        if "JUDGE THIS STEP" in words:
            return json.dumps(JUDGE), None
        if "What should happen next?" in words:
            if "OUT NOW:" in words:
                return json.dumps({**NEXT, "pick": "wait", "with": [], "why": "What is out decides what comes next."}), None
            n, his = json.loads(json.dumps(NEXT)), re.search(r"- #(\w+) \[todo\] ([^\n]+?) \(YOURS", words)
            if his:                                            # there is a goal behind it: it does the first of its own steps on that plan
                n["options"][0].update(title=his[2], plan="#" + his[1], finishes=True)
                n["plan_change"] = {"add": [{"title": "Compare who came with who joined", "by": "bento"}], "drop": []}
            return json.dumps(n), None
        return "ok", None
    called = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
    if "create_app" in tools and "Build an app called" in words:           # the App Studio's builder, asked by a goal
        if "create_app" not in called:
            return "", ("create_app", {"name": "Evening tracker", "html": APP_HTML, "description": "Who came to each try-out evening and who joined."})
        return "Evening tracker is built. It starts with the three evenings you have had.", None
    if cash and "finish" in tools:
        if "delegate" not in called:
            m = re.search(r"Place the order: about 20 dollars of (\w+)", words)
            return "", ("delegate", {"subagent": "trader", "task": f"Place the order: about 20 dollars of {m[1]}." if m and "Study for this goal" not in words else "Read the account and the prices."})
        got = " ".join(_text(m.get("content")) for m in msgs if m.get("role") == "tool")
        return "", ("finish", {"summary": "Q1\n100 in cash and nothing held (the broker)." if "Study for this goal" in words else "FINISHED\n\n" + ("The order is placed." if "filled" in got else "The order is ready.")})
    if "finish" in tools:                                      # the mission's master
        if "delegate" not in called:
            if "This step of the goal" in words and "Compare who came" in words.split("This step of the goal")[1][:400]:
                return "", ("delegate", {"subagent": "analyst", "task": "Compare the sign-up sheets with the class list."})
            step = "send the invitation" if "This step of the goal" in words else "look at the class list and what worked before"
            if "Study for this goal" in words:
                return "", ("delegate", {"subagent": "analyst", "task": "Study: read the class list and the costs."})
            return "", ("delegate", {"subagent": "growth", "task": f"Please {step}."})
        if "Study for this goal" in words:
            return "", ("finish", {"summary": "Q1\n31 of 38 who joined last year came to an evening first (classes.csv).\n\nQ2\n19 on the class list today. 12 heard of it from a friend, 7 walked past (classes.csv).\n\nQ3\nAbout 40 in clay and firing for ten people (costs.csv)."})
        if "This step of the goal" in words and "Compare who came" in words.split("This step of the goal")[1][:400]:
            return "", ("finish", {"summary": "FINISHED\n\n| Evening | Came | Joined |\n|---|---|---|\n| 8 October | 11 | 4 |\n| 12 November | 9 | 2 |\n| 3 December | 14 | 6 |\n\nTwo in three who joined came with a friend."})
        return "", ("finish", {"summary": "FINISHED\n\nThe invitation is written and waiting for your yes. 19 on the class list."})
    told = re.search(r"Stop the open evenings[^\n<]*", next((_text(m.get("content")) for m in msgs[::-1] if m.get("role") == "user"), ""))
    if told and "mission_tell" in tools:                       # a change of direction said in a goal's own chat
        if "mission_tell" not in called:
            return "", ("mission_tell", {"mission": "Thursday pottery", "say": told[0], "action": "redirect"})
        return "I've passed that on. It says back what it understood first, and nothing changes until you say yes.", None
    if "work_on_goal" in tools:                                # the lead, in chat
        if not THINK and "WAYS TO REACH" in words and "work_on_goal" not in called and re.search("by yourself|40 students", words):
            d = DRAFT
            return "", ("work_on_goal", {"title": "Fill the Monday pottery class", "target": d["target"], "measure": d["measure"], "unit": d["unit"], "from_n": 3, "to_n": 12,
                                         "due": d["due"], "risks": d["risks"], "first": d["first"]})
        if big and "work_on_goal" not in called:
            return "", ("work_on_goal", BLANKET)
        if big:
            return ("I can work on that, but it can go very different ways, so three things first:\n\n1. **How much of the 200 can you afford to lose?** None of it, 50 dollars, or all of it.\n"
                    "2. **By when do you want it?** Within a year, in five years, or no hurry.\n3. **Small orders often, or a few shares held for months?**\n\n"
                    "Tell me here, or tap the answers on the goal's page. Nobody works on it until then."), None
        return ("It's working on it now. You'll see each step in Missions, and it asks before anything is sent." if "work_on_goal" in called else "Sure."), None
    if "mcp_broker_place_order" in tools:
        m = re.search(r"about 20 dollars of (\w+)", words)
        sym, got = m[1] if m else "ALDR", " ".join(_text(x.get("content")) for x in msgs if x.get("role") == "tool")
        if "mcp_broker_get_account" not in called:
            return "", ("mcp_broker_get_account", {})
        if "mcp_broker_get_quote" not in called:
            return "", ("mcp_broker_get_quote", {"symbol": sym})
        price = re.search(r'"price\W+([\d.]+)', got)
        if m and price and "mcp_broker_place_order" not in called:
            return "", ("mcp_broker_place_order", {"symbol": sym, "side": "buy", "quantity": round(20 / float(price[1]), 3), "limit_price": float(price[1])})
        return ("The order is filled." if '"filled"' in got.replace("\\", "") else "It is ready, and nothing was bought yet."), None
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
    # a real AI takes its time over these two: long enough to see what the page says meanwhile (asked.py)
    await asyncio.sleep(THINK if THINK and "WANTS TO CHANGE DIRECTION" in str(body.get("messages")) and not body.get("tools") or THINK and body.get("tools") else SLOW)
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


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
