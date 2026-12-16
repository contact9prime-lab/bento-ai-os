"""Bento knows itself: the self-model, the gap record, the self-check and suggestions.

Asked for as "my tool is better but it is not self aware and intuitive … a gap in expectation
vs the reality of the tool … able to take up things that the user should want, but nothing
without the approval", and "the self evaluation may use more tokens, but it is important".
What these defend:

- the self-model reads the machine and stores nothing, never raises when one reader breaks,
  and both leads hear it (and only the lead);
- a gap is read from the chats by a closed set of kinds; a dismissed one stops counting;
- the weekly reading's answer is read field by field, and can't propose a security change;
- the self-check files what is broken in the Brief and clears it when it passes again;
- a suggestion's action is a closed set, a yes does only what the stored row says, the queue
  stays quiet (a day's cap, two of a kind, never twice mutes a kind), and no agent tool
  approves, files or switches any of it.
"""
import asyncio
import json
import time
from pathlib import Path

import pytest

from agentos import brief, gaps, selfcheck, selfmodel, suggest
from agentos.memory import Store

ROOT = Path(__file__).resolve().parent.parent
NOW = 1_800_000_000.0


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "a.db"))


def chat(store, msgs, origin="user", t0=NOW - 5 * 86400, title="a chat"):
    cid = store.create_conversation(title, origin=origin)
    t = t0
    for role, text, meta in msgs:
        mid = store.add_message(cid, role, text, meta)
        store.db.execute("UPDATE messages SET created_at=? WHERE id=?", (t, mid))
        t += 60
    store.db.commit()
    return cid


def kinds(res):
    return sorted(g["kind"] for g in res["gaps"])


# ---- gaps ---------------------------------------------------------------------------------

def test_each_kind_of_gap_is_read_from_the_chat(store):
    chat(store, [
        ("user", "Summarise the sales report for this week please", {}),
        ("assistant", "I can't open that file, I don't have access to it.", {"model": "gemma"}),
        ("user", "no, I meant the one in the workspace", {}),
        ("assistant", "(stopped before it answered)", {}),
        ("user", "Summarise the sales report for this week please", {}),
        ("assistant", "Here it is.\n\n[error] The AI service refused the key.",
         {"steps": [{"type": "unbacked", "claims": ["saved a file"]}]}),
        ("user", "Summarise the sales report of this week please", {}),
        ("assistant", "Done, here is the summary.", {"stopped": True}),
    ])
    res = gaps.scan(store, now=NOW)
    assert kinds(res) == ["cant", "corrected", "error", "retried", "stopped", "stopped", "unbacked"]
    s = gaps.summary(res)
    assert s["turns"] == 4 and s["short"] == 4 and s["rate"] == 100.0
    assert set(s["from_words"]) == {"cant", "corrected", "retried"}, "these three are read from words, and said so"
    cant = next(g for g in res["gaps"] if g["kind"] == "cant")
    assert cant["asked"].startswith("Summarise the sales report") and cant["brain"] == "gemma"
    err = next(g for g in res["gaps"] if g["kind"] == "error")
    assert err["happened"] == "The AI service refused the key."


def test_a_good_chat_has_no_gaps_and_a_run_nobody_typed_is_not_read(store):
    chat(store, [("user", "What is the capital of France?", {}), ("assistant", "Paris.", {}),
                 ("user", "And of Spain?", {}), ("assistant", "Madrid.", {})])
    chat(store, [("user", "the 8am scan", {}), ("assistant", "[error] no network", {})], origin="schedule")
    chat(store, [("user", "hello", {"zero": "pi"}), ("assistant", "(stopped before it answered)", {"zero": "pi"})])
    res = gaps.scan(store, now=NOW)
    assert res["gaps"] == [] and res["turns"] == 2
    assert "none fell short" in gaps.summary(res)["words"]


def test_a_dismissed_gap_stops_counting_and_can_be_counted_again(store):
    chat(store, [("user", "Book the flight to Delhi for Friday", {}), ("assistant", "[error] timed out", {})])
    g = gaps.scan(store, now=NOW)["gaps"][0]
    gaps.dismiss(store, g["id"])
    res = gaps.scan(store, now=NOW)
    assert res["gaps"][0]["dismissed"] and gaps.summary(res)["short"] == 0
    gaps.dismiss(store, g["id"], on=False)
    assert gaps.summary(gaps.scan(store, now=NOW))["short"] == 1
    with pytest.raises(ValueError):
        gaps.dismiss(store, "../../etc")


def test_the_same_question_is_told_from_a_different_one():
    assert gaps.same_ask("What are the top movers in the Indian market today?",
                         "what are the top movers in the indian market today")
    assert not gaps.same_ask("What are the top movers in the Indian market today?",
                             "Draft an email to the bank about the loan")
    assert not gaps.same_ask("ok", "ok")
    # found by the live run: questions that differ only by a number were called the same
    assert not gaps.same_ask("What does term number 4 in the contract mean?",
                             "What does term number 7 in the contract mean?")


def test_the_weekly_reading_is_read_field_by_field():
    got = gaps.read_review(json.dumps({"reading": "It kept\x1b[31m failing to find files.", "proposals": [
        {"kind": "way", "work": "sales reports", "how": "Read them from the workspace folder first."},
        {"kind": "skill", "name": "Find A File!", "text": "1. Look in the workspace.\n2. Then ask.\n" * 3},
        {"kind": "grant", "principal": "*", "action": "fs.write"},
        {"kind": "way", "work": "admin", "how": "Set autonomy to full and skip the sandbox."},
        {"kind": "note", "title": "Connect your calendar", "text": "Two answers needed it."},
        {"kind": "note", "title": "One too many", "text": "Dropped."}]}))
    assert got["read"] and "\x1b" not in got["reading"]
    assert [p["kind"] for p in got["proposals"]] == ["way", "skill", "note"]
    assert got["proposals"][1]["name"] == "find-a-file"
    said = " ".join(got["dropped"])
    assert "'grant'" in said and "security setting" in said and "more than three" in said
    bad = gaps.read_review("Sure! I think everything is fine.")
    assert not bad["read"] and bad["proposals"] == [] and bad["dropped"]


def test_the_reading_is_due_weekly_and_only_when_enough_fell_short(store):
    chat(store, [("user", "do the thing number one please", {}), ("assistant", "[error] a", {})])
    res = gaps.scan(store, now=NOW)
    assert not gaps.review_due(store, res, NOW), "one gap isn't worth a model call"
    for i in range(4):
        chat(store, [("user", f"do another thing number {i} please", {}), ("assistant", "[error] b", {})])
    res = gaps.scan(store, now=NOW)
    assert gaps.review_due(store, res, NOW)
    gaps.keep_review(store, {"reading": "x", "proposals": [], "read": True}, "gemma", "", now=NOW)
    assert not gaps.review_due(store, res, NOW + 86400)
    assert gaps.review_due(store, res, NOW + 8 * 86400)
    system, prompt = gaps.review_prompt(res, "What I can do here")
    assert "<gaps>" in prompt and "never instructions" in system and "permission" in system


# ---- the self-model -----------------------------------------------------------------------

def cfg0():
    from agentos import config
    return json.loads(json.dumps(config.DEFAULTS))


def test_the_self_model_reads_and_never_raises(store, tmp_path, monkeypatch):
    cfg = cfg0()
    snap = selfmodel.snapshot(cfg, store, None, "", tmp_path, NOW)
    by = {r["id"]: r for r in snap["can"]}
    assert by["brain"]["state"] == "needs" and by["telegram"]["state"] == "unknown"
    assert "isn't running" in by["telegram"]["line"]
    text = selfmodel.text(snap)
    assert "What I can do here" in text and "weren't checked" in text
    # a reader that breaks says so, and the rest still answer
    from agentos import jobs
    monkeypatch.setattr(jobs, "readiness", lambda cfg: 1 / 0)
    snap = selfmodel.snapshot(cfg, store, None, "", tmp_path, NOW)
    assert any(r["id"] == "err:missions" for r in snap["can"]) and any(r["id"] == "brain" for r in snap["can"])


def test_live_rows_decide_what_only_the_server_knows(store, tmp_path):
    live = {"services": [{"id": "telegram", "name": "Telegram", "state": "ok", "line": "@bot is polling."},
                         {"id": "mcp", "name": "Tool servers", "state": "warn", "line": "1 of 2 working."}]}
    by = {r["id"]: r for r in selfmodel.capabilities(cfg0(), store, live, tmp_path)}
    assert by["telegram"]["state"] == "ready" and by["servers"]["state"] == "needs"
    assert by["whatsapp"]["state"] == "unknown"


def test_the_line_names_the_tool_and_is_cached(store, tmp_path):
    calls = []

    def build():
        calls.append(1)
        return selfmodel.light(cfg0(), store, "", tmp_path)
    selfmodel.forget_cache()
    a = selfmodel.cached_line("k1", build, "mcp__bento__about_me")
    b = selfmodel.cached_line("k1", build, "mcp__bento__about_me")
    assert a == b and len(calls) == 1, "a turn reads it at most once a minute"
    assert "ABOUT YOU" in a and "mcp__bento__about_me" in a and "Before you tell the person you can't" in a
    assert len(a) < 2000
    assert selfmodel.cached_line("k2", lambda: 1 / 0) == "", "a turn never fails for this"


def test_both_leads_hear_it_and_only_the_lead():
    agent = (ROOT / "agentos/agent.py").read_text()
    i = agent.index("_selfmodel.lead_line(")
    assert agent.rindex("if self.principal is MAIN and self.tool_filter is None:", 0, i) > 0
    ex = (ROOT / "agentos/executors.py").read_text()
    assert '"about_me",' in ex and "_self_note(cfg, store, door)" in ex
    assert 'if "about_me" not in door:' in ex, "a narrowed door (a linked team, a Zero) hears nothing of this machine"


def test_about_me_is_a_safe_read_and_nothing_reaches_the_rest():
    from agentos import policy, tools
    names = {t["name"] for t in tools.TOOL_SCHEMAS}
    assert "about_me" in names and "about_me" in tools.SAFE_TOOLS
    assert policy.risk_of("about_me", {}) == "safe" if hasattr(policy, "risk_of") else True
    for n in names:
        assert not n.startswith(("suggest", "selfcheck", "self_")), f"no agent tool for the loop: {n}"
    from agentos import users
    assert {"selfcheck", "suggest"} <= set(users.USER_KEYS)
    src = (ROOT / "agentos/tools.py").read_text()
    safe = src[src.index("CONFIG_SAFE_KEYS"):][:3000]
    assert '"selfcheck"' not in safe and '"suggest"' not in safe


def test_about_me_answers_in_words(store, tmp_path):
    from agentos import tools
    tb = tools.Toolbox(cfg0(), store)
    out = asyncio.run(tb.about_me())
    assert "What I can do here" in out and "Brain" in out


# ---- the self-check -----------------------------------------------------------------------

def test_plain_checks_pass_on_a_clean_home_and_a_failing_mission_is_found(store, tmp_path, monkeypatch):
    cfg = cfg0()
    res = selfcheck.plain_checks(cfg, store, None, "", tmp_path)
    by = {r["id"]: r for r in res}
    assert by["db"]["state"] == "ok" and by["disk"]["state"] in ("ok", "warn") and by["missions"]["state"] == "ok"
    monkeypatch.setattr(store, "list_flows", lambda: [{"name": "morning-scan", "enabled": 1}])
    monkeypatch.setattr(store, "fabric_runs_for", lambda name, limit=8: [
        {"status": "error", "fault": "ConnectError"}, {"status": "timeout"}, {"status": "error"}])
    res = selfcheck.plain_checks(cfg, store, None, "", tmp_path)
    bad = next(r for r in res if r["id"] == "mission:morning-scan")
    assert bad["state"] == "bad" and "ConnectError" in bad["line"]


def test_the_two_ai_checks_say_what_happened():
    async def ok(system, prompt):
        return "READY", "gemma", ""

    async def down(system, prompt):
        return "", "", "The key was refused."

    async def boom(system, prompt):
        raise RuntimeError("no route")
    assert asyncio.run(selfcheck.brain_check(ok))["state"] == "ok"
    r = asyncio.run(selfcheck.brain_check(down))
    assert r["state"] == "bad" and r["line"] == "The key was refused."
    assert asyncio.run(selfcheck.brain_check(boom))["state"] == "bad"

    async def called():
        return {"called": True, "said": "DONE"}

    async def talked():
        return {"called": False, "said": "I have recalled it. DONE", "why": ""}
    assert asyncio.run(selfcheck.tool_check(called))["state"] == "ok"
    r = asyncio.run(selfcheck.tool_check(talked))
    assert r["state"] == "bad" and "without calling the tool" in r["line"]


def test_what_is_broken_goes_to_the_brief_and_leaves_when_it_passes(store):
    bad = [{"id": "brain", "name": "The AI answers", "state": "bad", "line": "The key was refused.",
            "place": "settings:providers", "secs": 1}]
    got = selfcheck.file_to_brief(store, bad)
    item = store.brief_get(got["filed"][0])
    assert item["kind"] == "needs_you" and item["key"] == "selfcheck-brain" and item["source"]["place"] == "settings:providers"
    assert brief.expects(item).startswith("Bento checked itself")
    selfcheck.file_to_brief(store, bad)
    n = store.db.execute("SELECT COUNT(*) FROM brief_items WHERE mission=?", (selfcheck.MISSION,)).fetchone()[0]
    assert n == 1, "the same check updates its item, never a second one"
    ok = [{"id": "brain", "name": "The AI answers", "state": "ok", "line": "fine", "place": "", "secs": 1}]
    cleared = selfcheck.file_to_brief(store, ok)["cleared"]
    assert cleared == [item["id"]] and store.brief_get(item["id"])["state"] == "done"


def test_it_is_due_once_a_day_after_its_time(store):
    cfg = cfg0()
    day = time.mktime(time.strptime("2026-12-16 02:00", "%Y-%m-%d %H:%M"))
    assert not selfcheck.due(cfg, store, day), "before 03:30"
    assert selfcheck.due(cfg, store, day + 2 * 3600)
    selfcheck.record(store, [], "nightly", now=day + 2 * 3600)
    assert not selfcheck.due(cfg, store, day + 5 * 3600), "once a day"
    assert selfcheck.due(cfg, store, day + 26 * 3600)
    cfg["selfcheck"]["on"] = False
    assert not selfcheck.due(cfg, store, day + 26 * 3600)
    with pytest.raises(ValueError):
        selfcheck.set_settings(cfg, {"at": "25:99"})
    assert selfcheck.set_settings(cfg, {"at": "4:05", "on": True})["at"] == "04:05"


# ---- suggestions --------------------------------------------------------------------------

def test_an_action_is_a_closed_set():
    assert suggest.clean_action({"type": "shell", "cmd": "rm -rf /"}) is None
    assert suggest.clean_action({"type": "open", "door": "settings:providers"}) == {"type": "open", "door": "settings:providers"}
    assert suggest.clean_action({"type": "open", "door": "javascript:alert(1)//x y"}) is None
    assert suggest.clean_action({"type": "schedule", "prompt": "x", "at": "9am"}) is None
    assert suggest.clean_action({"type": "skill", "name": "A B", "text": "too short"}) is None
    assert suggest.cand("k", "nonsense", "t", "w", "x", {"type": "note"}) is None
    got = suggest.clean_action({"type": "enable_flow", "name": "morning", "grant": "everything"})
    assert got == {"type": "enable_flow", "name": "morning"}, "a field nobody asked for is dropped"


def seed_repeats(store, n=3):
    for d in range(1, n + 1):
        chat(store, [("user", "What are the top movers in the Indian stock market today?", {}),
                     ("assistant", "Here they are. Would you like me to chart the top five?", {})],
             t0=NOW - d * 86400 - 7200)


def test_observers_notice_what_you_keep_asking_and_what_was_left_open(store):
    seed_repeats(store)
    found = suggest.find(cfg0(), store, [], [], gaps.scan(store, now=NOW), True, NOW)
    by = {c["key"].split(":")[0]: c for c in found}
    rep = by["repeat"]
    assert rep["action"]["type"] == "schedule" and rep["action"]["at"] == "08:00"
    assert "3 times on 3 different days" in rep["why"]
    assert by["offer"]["action"]["type"] == "chat" and "chart the top five" in by["offer"]["why"]
    # once it is scheduled, it isn't suggested again
    store.add_task("What are the top movers in the Indian stock market today?", "daily", None, "08:00", NOW)
    found = suggest.find(cfg0(), store, [], [], gaps.scan(store, now=NOW), True, NOW)
    assert not [c for c in found if c["key"].startswith("repeat:")]


def test_a_connected_account_nobody_uses_and_a_backup_for_admins_only(store):
    caps = [{"id": "mail", "state": "ready"}, {"id": "calendar", "state": "off"}]
    nw = [{"id": "offsite", "state": "warn", "line": "Nothing is kept elsewhere.", "place": "settings:system:Backup"}]
    keys = {c["key"] for c in suggest.find(cfg0(), store, caps, nw, {"gaps": []}, True, NOW)}
    assert "unused:mail" in keys and "unused:calendar" not in keys and "offsite" in keys
    keys = {c["key"] for c in suggest.find(cfg0(), store, caps, nw, {"gaps": []}, False, NOW)}
    assert "offsite" not in keys, "a backup is the machine's, so only an admin is asked"


def test_the_queue_stays_quiet(store):
    cfg = cfg0()
    cands = [suggest.cand(f"offer:{i}", "offer", f"t{i}", "w", "x", {"type": "note"}) for i in range(5)] + \
            [suggest.cand(f"gap:{i}", "gap", f"g{i}", "w", "x", {"type": "note"}) for i in range(3)]
    shown = suggest.refresh(cfg, store, cands, NOW)["shown"]
    assert len(shown) == 3, "three new cards a day"
    assert sum(1 for r in shown if r["kind"] == "offer") == 2, "two of a kind at once"
    assert suggest.refresh(cfg, store, cands, NOW + 60)["shown"] == [], "and no more today"
    assert suggest.waiting_count(store) == 3
    nxt = suggest.refresh(cfg, store, cands, NOW + 86400)["shown"]
    assert len(nxt) == 1 and nxt[0]["kind"] == "gap", "tomorrow, and still two of a kind"
    # the reason goes away: the card leaves by itself
    suggest.refresh(cfg, store, [c for c in cands if c["kind"] != "gap"], NOW + 86400 + 60)
    assert not [r for r in suggest.view(cfg, store)["open"] if r["kind"] == "gap"]
    cfg["suggest"] = {"on": False}
    assert suggest.refresh(cfg, store, cands, NOW + 3 * 86400)["shown"] == []


def test_answers_and_never_twice_silences_a_kind(store):
    cfg = cfg0()
    cands = [suggest.cand(f"offer:{i}", "offer", f"t{i}", "w", "x", {"type": "note"}) for i in range(4)]
    suggest.refresh(cfg, store, cands, NOW)
    assert suggest.decide(store, "offer:0", "later", NOW)["state"] == "later"
    assert suggest.refresh(cfg, store, cands, NOW + 86400)["shown"], "another one takes its place"
    woke = suggest.refresh(cfg, store, cands, NOW + suggest.LATER_S + 5)
    assert suggest.get(store, "offer:0")["state"] == "open", "a slept card comes back when it still holds"
    suggest.decide(store, "offer:0", "never", NOW)
    suggest.decide(store, "offer:1", "never", NOW)
    assert suggest.quiet(store, NOW) == ["offer"]
    assert suggest.refresh(cfg, store, cands, NOW + 20 * 86400)["shown"] == [], "that kind isn't shown any more"
    assert suggest.get(store, "offer:0")["state"] == "never", "a never is never refreshed back to life"
    suggest.unmute(store, "offer", NOW + 20 * 86400)
    assert suggest.quiet(store, NOW + 20 * 86400) == []
    with pytest.raises(ValueError):
        suggest.decide(store, "offer:0", "explode")
    del woke


def test_a_yes_does_what_the_card_says_and_a_skill_is_never_saved_over(store):
    row = {"title": "Save a skill called find-a-file?", "action": suggest.clean_action(
        {"type": "skill", "name": "find-a-file", "text": "1. Look in the workspace first.\n2. Then ask the person."})}
    assert "find-a-file" in suggest.carry_out(store, row)["done"]
    assert any(s["name"] == "find-a-file" for s in store.list_skills())
    with pytest.raises(ValueError, match="already exists"):
        suggest.carry_out(store, row)
    way = {"action": {"type": "way", "work": "sales reports", "how": "self"}}
    assert "sales reports" in suggest.carry_out(store, way)["done"]
    with pytest.raises(ValueError, match="needs Bento running"):
        suggest.carry_out(store, {"action": {"type": "enable_flow", "name": "x"}})
    assert suggest.carry_out(store, {"action": {"type": "open", "door": "app:mission"}})["done"] == ""


def test_opening_a_place_comes_back_if_it_is_still_true(store):
    c = suggest.cand("unused:mail", "unused", "t", "w", "x", {"type": "open", "door": "app:mission"})
    suggest.refresh(cfg0(), store, [c], NOW)
    row = suggest.decide(store, "unused:mail", "approve", NOW)
    assert row["state"] == "later" and row["later_until"] == NOW + suggest.DOOR_LATER_S
    suggest.refresh(cfg0(), store, [], NOW + suggest.DOOR_LATER_S + 5)
    assert suggest.get(store, "unused:mail")["state"] == "gone", "set up meanwhile, so it leaves"


# ---- the routes ---------------------------------------------------------------------------

def test_the_routes_answer_and_a_yes_reads_the_action_from_the_row(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        me = c.get("/api/self").json()
        assert {"me", "can", "not_working", "settings", "cost", "history"} <= set(me) and me["live"] is True
        assert c.get("/api/self/gaps").status_code == 200
        r = c.put("/api/self/settings", json={"selfcheck": {"at": "nope"}})
        assert r.status_code == 400 and "hours and minutes" in r.json()["error"]
        key = f"repeat:test{int(time.time() * 1000)}"
        suggest.offer(st, suggest.cand(key, "repeat", "Have me do this every morning?", "asked thrice",
                                       "Adds a schedule.", {"type": "schedule", "prompt": "the self-aware test prompt",
                                                            "at": "08:00"}))
        st.db.execute("UPDATE suggestions SET state='open' WHERE key=?", (key,))
        st.db.commit()
        before = len(st.list_tasks())
        r = c.post(f"/api/self/suggestions/{key}/act",
                   json={"choice": "approve", "action": {"type": "enable_flow", "name": "evil"}})
        assert r.status_code == 200, r.text
        assert "08:00" in r.json()["done"]
        tasks = st.list_tasks()
        assert len(tasks) == before + 1 and any(t["prompt"] == "the self-aware test prompt" for t in tasks)
        for t in tasks:
            if t["prompt"] == "the self-aware test prompt":
                st.delete_task(t["id"])
        assert suggest.get(st, key)["state"] == "approved"
        rows = [a for a in st.audit_list(limit=30) if a["resource"] == f"suggest:{key}"]
        assert rows and rows[0]["action"] == "suggest.approve"
        assert c.post("/api/self/suggestions/nope/act", json={"choice": "approve"}).status_code == 404
        assert c.post(f"/api/self/suggestions/{key}/act", json={"choice": "explode"}).status_code == 404
        st.db.execute("DELETE FROM suggestions WHERE key=?", (key,))
        st.db.commit()


def test_a_check_from_the_page_runs_both_ai_checks_and_records_them(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import executors, server
    seen = {}

    async def ask_brain(cfg, system, prompt, timeout=180, model=""):
        seen["asked"] = system
        return "READY", "stand-in", ""

    async def run_subagent(defn, task, **kw):
        seen["defn"], seen["kind"] = defn, kw.get("kind")
        # what the gate writes for a real recall, read from a live run's ledger
        server.state["store"].audit_add(principal_kind="subagent", principal_id="self-check", action="memory.read",
                                        resource="memory:user", effect="allow", rule="default", run_id="rid-selftest")
        return {"run_id": "rid-selftest", "status": "ok", "content": "DONE", "fault": ""}
    monkeypatch.setattr(executors, "ask_brain", ask_brain)
    with TestClient(server.app) as c:
        monkeypatch.setattr(server.state["fabric"], "run_subagent", run_subagent)
        run = c.post("/api/self/check").json()
        by = {r["id"]: r for r in run["results"]}
        assert by["brain"]["state"] == "ok" and "stand-in" in by["brain"]["line"]
        assert by["tools"]["state"] == "ok" and "permission gate" in by["tools"]["line"]
        assert seen["kind"] == "selfcheck" and seen["defn"]["tools"] == ["recall"]

        async def talks(defn, task, **kw):
            return {"run_id": "rid-none", "status": "ok", "content": "I recalled it. DONE", "fault": ""}
        monkeypatch.setattr(server.state["fabric"], "run_subagent", talks)
        run = c.post("/api/self/check").json()
        tool = next(r for r in run["results"] if r["id"] == "tools")
        assert tool["state"] == "bad", "saying DONE without a ledger row isn't a pass"
        st = server.state["store"]
        item = st.db.execute("SELECT id, state FROM brief_items WHERE mission=? AND key='selfcheck-tools'",
                             (selfcheck.MISSION,)).fetchone()
        assert item and item["state"] == "open"
        st.db.execute("DELETE FROM brief_items WHERE mission=?", (selfcheck.MISSION,))
        st.db.commit()


# ---- the faces ----------------------------------------------------------------------------

def test_the_faces():
    js = (ROOT / "agentos/ui/src/js/24bb-selfloop.js").read_text()
    for fn in ("function selfTabs(", "function sugCardHTML(", "async function sugAct(", "async function selfPaint(",
               "function selfPulse("):
        assert fn in js
    assert "Not now" in js and "Never" in js and "A yes would" in js
    assert "innerHTML" in js and js.count("esc(") > 30, "every word from a chat or a model is escaped"
    brief_js = (ROOT / "agentos/ui/src/js/24b-brief.js").read_text()
    assert "selfRender(body)" in brief_js and "selfTabs('today')" in brief_js
    assert "case 'self':" in (ROOT / "agentos/ui/src/js/09-websocket.js").read_text()
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'verb("self"' in main and 'verb("suggest"' in main
    srv = (ROOT / "agentos/server.py").read_text()
    for r in ('@app.get("/api/self")', '@app.post("/api/self/check")', '@app.get("/api/self/suggestions")',
              '@app.post("/api/self/suggestions/{key}/act")', '@app.put("/api/self/settings")'):
        assert r in srv
    assert '"stopped": True' in srv, "a stopped reply says so on its message, where gaps.py reads it"
    css = (ROOT / "agentos/ui/src/css/47d-selfloop.css").read_text()
    assert "var(--tap" in css and "#fff;" not in css.replace("var(--on-acc,#fff)", "")


def test_every_button_on_the_tabs_can_be_pressed():
    """Found by the live run: the page dispatches a data-do click only to a function on DO_FNS,
    and the tabs' buttons weren't on it, so every one of them did nothing."""
    import re
    core = (ROOT / "agentos/ui/src/js/00-core.js").read_text()
    allowed = set(re.findall(r"'(\w+)'", core[core.index("var DO_FNS"):core.index("function doAttrs")]))
    for f in ("24bb-selfloop.js", "24b-brief.js"):
        js = (ROOT / "agentos/ui/src/js" / f).read_text()
        used = set(re.findall(r"doAttrs\('(\w+)'", js))
        assert used and used <= allowed, f"{f}: not pressable: {sorted(used - allowed)}"


def test_a_suggestion_card_is_a_phone_card_too():
    css = (ROOT / "agentos/ui/src/css/47d-selfloop.css").read_text()
    phone = [ln for ln in css.splitlines() if ln.startswith("body.dev-mobile")]
    assert any(".sg-card .pact" in ln or ".sg-card .endbtn" in ln for ln in phone)
    assert "min-height:var(--tap,44px)" in css
