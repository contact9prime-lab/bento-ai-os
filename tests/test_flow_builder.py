"""A flow is built in Bento, and browser steps are recorded into it at any place.

Asked for as "I should be able to create the flow in Bento and not only on the browser by
recording. The browser recording becomes a part of it, the whole thing visible in X-Ray". A flow
starts with a name and no steps (POST /api/recordings/new, `bento recordings new`, or
`flow_add_step` naming a new flow on a card), gets work steps, and gets the recorder's steps
spliced in at a place by a draft the server holds (never a list from the page)."""
import asyncio
from pathlib import Path

import pytest

from agentos import recordings

ROOT = Path(__file__).resolve().parents[1]


def test_a_flow_can_start_empty_but_a_recorder_draft_cannot():
    home = Path(__import__("tempfile").mkdtemp())
    rec, _d, why = recordings.save(home, {"name": "Morning orders", "steps": []}, empty_ok=True)
    assert rec and rec["steps"] == [] and not why
    got, _d, why = recordings.save(home, {"name": "Nothing kept", "steps": []})
    assert got is None and "nothing in it" in why


def test_recorded_steps_go_in_at_the_place_chosen():
    rec = {"id": "r_0123456789", "name": "x", "steps": [{"kind": "code", "code": "print(1)"},
                                                       {"kind": "send", "to": "notify", "text": "{last}"}]}
    draft = [{"kind": "open", "url": "https://shop.example/orders"},
             {"kind": "click", "target": {"name": "Export", "role": "button"}},
             {"kind": "teleport", "x": 1}]                             # not a step: dropped
    new, why = recordings.splice(rec, 1, draft)
    assert new and not why
    assert [s["kind"] for s in new["steps"]] == ["code", "open", "click", "send"]
    assert recordings.splice(rec, 0, [{"kind": "nope"}])[0] is None


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as cl:
        yield cl, servermod


def test_the_routes_make_a_flow_fill_it_and_splice_a_draft(client):
    cl, srv = client
    r = cl.post("/api/recordings/new", json={"name": "Builder check"})
    assert r.status_code == 200, r.text
    rid = r.json()["recording"]["id"]
    try:
        assert r.json()["recording"]["count"] == 0
        ran = cl.post(f"/api/recordings/{rid}/run", json={})
        assert ran.status_code == 400 and "no steps yet" in ran.text, ran.text
        r = cl.post(f"/api/recordings/{rid}/steps", json={"at": 0, "step": {"kind": "code", "code": "print(2)"}})
        assert r.status_code == 200 and r.json()["recording"]["count"] == 1
        # a draft held for this person, as the recorder leaves it
        srv._REC_DRAFTS["d-builder"] = {"uid": "", "steps": [{"kind": "open", "url": "https://a.example/"}], "by": "you"}
        r = cl.post(f"/api/recordings/{rid}/steps", json={"at": 0, "draft": "d-builder"})
        assert r.status_code == 200 and r.json()["added"] == 1
        assert r.json()["recording"]["steps"][0].startswith("Open")
        assert "d-builder" not in srv._REC_DRAFTS, "a draft is used once"
        assert cl.post(f"/api/recordings/{rid}/steps", json={"at": 0, "draft": "d-builder"}).status_code == 404
        # somebody else's draft is not this person's
        srv._REC_DRAFTS["d-other"] = {"uid": "someone-else", "steps": [{"kind": "open", "url": "https://b.example/"}], "by": "you"}
        assert cl.post(f"/api/recordings/{rid}/steps", json={"at": 0, "draft": "d-other"}).status_code == 404
        # the whole flow is the X-ray's
        xr = cl.get(f"/api/stage/xray?recording={rid}")
        assert xr.status_code == 200, xr.text
        words = str(xr.json())
        assert "a.example" in words and "Run code" in words
    finally:
        cl.delete(f"/api/recordings/{rid}")
        srv._REC_DRAFTS.pop("d-other", None)


def test_chat_can_make_a_new_flow_on_a_card(tmp_path, monkeypatch):
    from agentos import approvalcard, tools, users as usersmod
    monkeypatch.setattr(usersmod, "home_for", lambda uid: tmp_path)
    body = approvalcard.body("flow_add_step", {"flow": "Weekly digest", "kind": "send", "to": "notify", "text": "hi"})
    assert body.startswith("Makes a new flow “Weekly digest”")
    tb = tools.Toolbox.__new__(tools.Toolbox)
    out = asyncio.run(tools.Toolbox.flow_add_step(tb, "Weekly digest", "send", to="notify", text="hi"))
    assert out.startswith("made the flow “Weekly digest” with 1 step")
    body = approvalcard.body("flow_add_step", {"flow": "Weekly digest", "kind": "code", "code": "print(1)"})
    assert body.startswith("Adds to the flow “Weekly digest”")


def test_the_page_offers_new_flow_and_record_here():
    js = (ROOT / "agentos/ui/src/js/04h-recordings.js").read_text()
    tab = (ROOT / "agentos/ui/src/js/14f-flows.js").read_text()
    assert "/api/recordings/new" in js and "Record browser steps here" in tab and "rcdRecordInto(r," in tab
    assert "draft:r.draft,at:into.at" in js, "the splice names the server's draft, never steps"
    jobs = (ROOT / "agentos/ui/src/js/14a-jobs.js").read_text()
    assert "if(JOBS.tab==='flows')return renderFlows(body)" in jobs
