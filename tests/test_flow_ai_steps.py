"""The AI drafts a flow's steps, and the agent does the web parts in the shared browser.

Asked for as "the flow steps could also be made by AI and that AI may open the browser to record
further and ask the user to login". A model only PROPOSES (recordings.read_plan, a closed set);
a part in a web page is words the person hands to their agent, and the steps the agent then took
in the browser go into the flow on a card (flow_add_browser_steps), never a list a model wrote.
"""
import asyncio
from pathlib import Path

import pytest

from agentos import recordings

ROOT = Path(__file__).resolve().parents[1]


def test_a_plan_is_read_field_by_field():
    data = {"steps": [
        {"kind": "browse", "what": "open the shop admin and go to yesterday's orders"},
        {"kind": "click", "target": {"name": "Export"}},                 # a click a model made up
        {"kind": "code", "code": "print(len(last))"},
        {"kind": "ask", "agent": "analyst", "task": "sum {last}"},
        {"kind": "ask", "agent": "nobody", "task": "hi"},                # not one of the agents
        {"kind": "app", "app": "Not here", "input": "x"},               # not one of the apps
        {"kind": "send", "to": "notify", "text": "{last}"},
        {"kind": "browse", "what": ""},
        "junk",
    ]}
    items, dropped = recordings.read_plan(data, ["analyst"], ["My Day"])
    kinds = [i["kind"] for i in items]
    assert kinds == ["browse", "code", "ask", "send"], kinds
    assert items[0]["words"].startswith("In the browser: open the shop admin")
    assert all(i.get("words") for i in items)
    said = " ".join(dropped)
    assert "made up" in said and "nobody" in said and "Not here" in said
    assert "didn't say what to do" in said and "wasn't a step" in said


def test_a_plan_is_capped():
    items, dropped = recordings.read_plan({"steps": [{"kind": "send", "to": "notify", "text": str(i)}
                                                     for i in range(30)]})
    assert len(items) == recordings.PLAN_MAX
    assert any("past the first" in d for d in dropped)


def test_the_prompt_lists_the_agents_and_the_steps_it_has():
    rec = {"id": "abc", "name": "Orders", "steps": [{"kind": "send", "to": "notify", "text": "hi"}]}
    p = recordings.plan_prompt(rec, "total yesterday's orders", ["analyst"], [])
    assert "total yesterday's orders" in p and "analyst" in p and "none (don't use app)" in p
    assert "never invent clicks" in p and recordings.step_words(rec["steps"][0]) in p


def test_a_browser_part_tells_the_agent_to_hand_over_the_sign_in():
    task = recordings.browse_task({"id": "abc123", "name": "Orders"}, "open the admin", 2)
    assert "browser_wait_for_person" in task and "Don't type a password" in task
    assert 'flow_add_browser_steps(flow="abc123", at=2)' in task


def test_adding_the_browser_steps_is_the_persons_card():
    from agentos import policy, tools
    assert "flow_add_browser_steps" in tools.ALWAYS_ASK
    assert policy.action_of("flow_add_browser_steps", {"flow": "Orders"}) == ("recording.write", "recording:Orders")
    assert any(s["name"] == "flow_add_browser_steps" for s in tools.TOOL_SCHEMAS)
    from agentos import executors
    assert "flow_add_browser_steps" in executors.WORKSPACE_DOOR_TOOLS


def test_the_tool_splices_the_browsers_own_trail(tmp_path, monkeypatch):
    from agentos import approvalcard, cdpbrowser, tools, users as usersmod
    monkeypatch.setattr(usersmod, "home_for", lambda uid: tmp_path)
    rec, _d, _w = recordings.save(tmp_path, {"name": "Orders", "steps": [
        {"kind": "send", "to": "notify", "text": "done"}], "by": "you"})
    trail = [{"kind": "open", "url": "https://shop.example/admin"},
             {"kind": "click", "target": {"tag": "a", "name": "Orders"}}]
    monkeypatch.setattr(cdpbrowser, "trail_steps", lambda uid: [dict(s) for s in trail])
    body = approvalcard.body("flow_add_browser_steps", {"flow": rec["id"], "at": 0})
    assert body.startswith("Adds to the flow “Orders” at place 1, 2 browser steps")
    assert "shop.example" in body and "sign-in isn't kept" in body
    tb = tools.Toolbox.__new__(tools.Toolbox)
    tb.store = type("S", (), {"log": lambda *a, **k: None})()
    out = asyncio.run(tools.Toolbox.flow_add_browser_steps(tb, rec["id"], at=0))
    assert out.startswith("added to “Orders”: 2 browser steps"), out
    got = recordings.get(tmp_path, rec["id"])
    assert [s["kind"] for s in got["steps"]] == ["open", "click", "send"]


def test_no_trail_means_nothing_is_added(tmp_path, monkeypatch):
    from agentos import cdpbrowser, tools, users as usersmod
    monkeypatch.setattr(usersmod, "home_for", lambda uid: tmp_path)
    monkeypatch.setattr(cdpbrowser, "trail_steps", lambda uid: [])
    tb = tools.Toolbox.__new__(tools.Toolbox)
    out = asyncio.run(tools.Toolbox.flow_add_browser_steps(tb, "Orders"))
    assert out.startswith("[error] there are no browser steps")
    assert recordings.get(tmp_path, "Orders") is None


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as cl:
        yield cl, servermod


def test_the_plan_route_proposes_and_saves_nothing(client, monkeypatch):
    cl, srv = client
    from agentos import executors

    async def fake(cfg, system, prompt, timeout=180, model=""):
        assert "JSON" in system and "orders" in prompt
        return ('{"steps":[{"kind":"browse","what":"open the shop admin"},'
                '{"kind":"click","target":{"name":"x"}},{"kind":"send","to":"notify","text":"{last}"}]}',
                "Stand-in", "")
    monkeypatch.setattr(executors, "ask_brain", fake)
    rid = cl.post("/api/recordings/new", json={"name": "Plan check"}).json()["recording"]["id"]
    try:
        r = cl.post(f"/api/recordings/{rid}/plan", json={"request": "total the orders"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert [i["kind"] for i in d["items"]] == ["browse", "send"] and d["by"] == "Stand-in"
        assert d["dropped"]
        assert cl.get("/api/recordings").json()  # still listed
        assert srv._recs.get(srv._rec_home(), rid)["steps"] == [], "a plan adds nothing"
        assert cl.post(f"/api/recordings/{rid}/plan", json={"request": ""}).status_code == 400
        b = cl.post(f"/api/recordings/{rid}/browse", json={"what": "open the shop admin", "at": 0})
        assert b.status_code == 200 and "flow_add_browser_steps" in b.json()["task"]
    finally:
        cl.delete(f"/api/recordings/{rid}")


def test_the_page_offers_a_draft_and_hands_the_web_part_to_the_agent():
    js = (ROOT / "agentos/ui/src/js/04h-recordings.js").read_text()
    tab = (ROOT / "agentos/ui/src/js/14f-flows.js").read_text()
    assert "flowPlan(r)" in tab and "rcdPlanBrowse(r," in tab and "Do it in the browser" in tab
    assert "/plan'" in js and "/browse'" in js
    assert "innerHTML" not in tab, "the proposal is the AI's words: text nodes only"


def test_the_risk_words_name_the_flow_not_its_id(tmp_path, monkeypatch):
    from agentos import tools, users as usersmod
    monkeypatch.setattr(usersmod, "home_for", lambda uid: tmp_path)
    rec, _d, _w = recordings.save(tmp_path, {"name": "Orders", "steps": [], "by": "you"}, empty_ok=True)
    tb = tools.Toolbox.__new__(tools.Toolbox)
    tb.cfg = {}
    risk, words = tools.Toolbox.risk_of(tb, "flow_add_browser_steps", {"flow": rec["id"]})
    assert risk == "risky" and "“Orders”" in words and rec["id"] not in words
