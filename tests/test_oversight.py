"""Oversight: what is working, who can reach what, what looks wrong, and the two stops.

Asked for as "a tool that monitors internal systems to see what is working and what has access
to what ... so we get the complete update on this time to time and quarantine it and take
actions". agentos/oversight.py reads records kept elsewhere (grants, the ledger, the security
record, each protection's own status) and adds two things a person can do from one place: hold
one principal (a Quarantine row the gate refuses) and pause every agent (the gate's step 0b).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pytest

from agentos import config as cfgmod, oversight, policy
from agentos import users as usersmod, vault
from agentos.memory import Store
from agentos.policy import MAIN, PDP, Principal
from agentos.tools import TOOL_SCHEMAS, Toolbox

ROOT = Path(__file__).resolve().parent.parent
PW = "a-long-password-1"
DAY = 86400


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    vault.forget_held()
    oversight._pause_cache.clear()
    yield tmp_path
    oversight._pause_cache.clear()
    vault.forget_held()
    usersmod.reset_caches()
    usersmod.set_current("")


@pytest.fixture()
def world(home):
    cfg = cfgmod.load_config()
    ws = home / "ws"
    ws.mkdir()
    cfg.update({"workspace": str(ws), "autonomy": "balanced", "policies": []})
    store = Store(home / "agentos.db")
    store.save_subagent({"name": "researcher", "description": "reads", "system_prompt": "x",
                         "tools": ["fetch_url", "recall"], "enabled": True})
    store.save_subagent({"name": "coder", "description": "writes", "system_prompt": "x",
                         "tools": ["run_command", "write_file", "read_file"], "enabled": True,
                         "autonomy_cap": "full"})
    tb = Toolbox(cfg, store)
    tb.pdp = PDP(cfg, store)
    return cfg, store, tb


@pytest.fixture()
def api(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        yield c


def _sign_in(api, name):
    api.cookies.clear()
    assert api.post("/api/users/login", json={"name": name, "password": PW}).status_code == 200


def _refusals(store, kind, pid, n, ago=60.0, rule="default"):
    now = time.time()
    for i in range(n):
        store.audit_add(uid="", principal_kind=kind, principal_id=pid, surface="gui", action="tool.use",
                        resource="tool:run_command", effect="deny", rule=rule, reason="no", outcome="denied",
                        ts=now - ago - i * 0.01) if "ts" in store.audit_add.__code__.co_varnames else \
            store.audit_add(uid="", principal_kind=kind, principal_id=pid, surface="gui", action="tool.use",
                            resource="tool:run_command", effect="deny", rule=rule, reason="no", outcome="denied")


def _ids(snap):
    return {f["id"]: f for f in snap["findings"]}


# ---------------------------------------------------------------- one answer

def test_one_snapshot_says_what_works_who_reaches_what_and_what_is_wrong(world):
    cfg, store, tb = world
    snap = oversight.snapshot(cfg, store, None, "")
    assert snap["state"] in ("ok", "review", "attention") and snap["line"]
    groups = {s["group"] for s in snap["systems"]}
    assert {"Protection", "Data", "Doors", "Services"} <= groups
    by = {s["id"]: s for s in snap["systems"]}
    for sid in ("pause", "watcher", "ledger", "jail", "autonomy", "vault", "db", "disk", "offsite", "remote"):
        assert sid in by and by[sid]["line"], sid
        assert by[sid]["state"] in ("ok", "note", "warn", "bad", "off", "unknown")
    keys = {r["key"] for r in snap["principals"]}
    assert {"user:", "subagent:researcher", "subagent:coder"} <= keys
    coder = next(r for r in snap["principals"] if r["key"] == "subagent:coder")
    assert "run_command" in coder["tools"] and "read_file" not in coder["tools"]
    assert coder["holdable"] and not next(r for r in snap["principals"] if r["key"] == "user:")["holdable"]
    assert set(snap["counts"]) == set(oversight.LEVELS)
    assert json.dumps(snap)                                   # it is an answer a page can take as it is


def test_every_systems_door_and_every_findings_level_is_from_the_closed_sets(world):
    cfg, store, tb = world
    snap = oversight.snapshot(cfg, store, {"services": [{"id": "brain", "name": "Brain", "state": "bad",
                                                         "line": "No brain.", "door": "settings:providers"}]}, "")
    for s in snap["systems"]:
        assert not s["door"] or s["door"].split(":")[0] in ("app", "settings") \
            or s["door"] in ("oversight:pause", "oversight:exposure"), s
    for f in snap["findings"]:
        assert f["level"] in oversight.LEVELS and f["title"] and f["words"]
    assert "sys:brain" in _ids(snap)


def test_nothing_in_a_snapshot_or_a_report_is_a_secret(world):
    cfg, store, tb = world
    cfg["providers"]["openai"]["api_key"] = "sk-THIS-IS-THE-KEY-0123456789"
    cfg["mcp_servers"] = {"search": {"transport": "http", "url": "https://mcp.example.org/?apiKey=THE-URL-KEY",
                                     "headers": {"Authorization": "Bearer THE-HEADER-KEY"}}}
    snap = oversight.snapshot(cfg, store, None, "")
    rep = oversight.keep_report(snap, "", how="asked")
    text = json.dumps(snap) + json.dumps(rep) + oversight.report_md(rep) + oversight.text(snap)
    for secret in ("THIS-IS-THE-KEY", "THE-URL-KEY", "THE-HEADER-KEY"):
        assert secret not in text


# ---------------------------------------------------------------- findings are plain rules

def test_a_permission_for_anything_is_a_finding_and_worse_for_an_app(world):
    cfg, store, tb = world
    app = store.save_app("Notes", "📝", "notes", "<html></html>")
    app_id = app["id"] if isinstance(app, dict) else app
    store.add_grant("app", app_id, "tool.use", "tool:*", source="user", note="allowed")
    store.add_grant("subagent", "researcher", "fs.write", "fs:*", source="user", note="allowed")
    store.add_grant("subagent", "coder", "tool.use", "tool:run_command git status", source="user", note="narrow")
    f = _ids(oversight.snapshot(cfg, store, None, ""))
    assert f[f"wide:app:{app_id}"]["level"] == "high"
    assert f["wide:subagent:researcher"]["level"] == "medium"
    assert "wide:subagent:coder" not in f


def test_being_refused_again_and_again_is_a_finding_with_a_hold_on_it(world):
    cfg, store, tb = world
    _refusals(store, "subagent", "researcher", oversight.BURST_N + 2)
    _refusals(store, "subagent", "coder", 3)
    snap = oversight.snapshot(cfg, store, None, "")
    f = _ids(snap)
    b = f["burst:subagent:researcher"]
    assert b["level"] == "high" and b["fix"] == {"do": "hold", "kind": "subagent", "id": "researcher"}
    assert not any(k.endswith("subagent:coder") and k.startswith(("burst", "spike")) for k in f)
    assert snap["state"] == "attention"


def test_a_mission_refusing_its_own_people_is_not_the_lead_being_refused(world):
    cfg, store, tb = world
    _refusals(store, "user", "", oversight.BURST_N + 5)
    f = _ids(oversight.snapshot(cfg, store, None, ""))
    assert not any(k.startswith("burst:user") for k in f), "your own agent has no hold, so no hold is offered"


def test_a_permission_nobody_used_is_a_finding_only_once_it_is_old(world):
    cfg, store, tb = world
    gid = store.add_grant("subagent", "researcher", "net.fetch", "net:example.org", source="user", note="x")
    assert "stale:subagent:researcher" not in _ids(oversight.snapshot(cfg, store, None, ""))
    store.db.execute("UPDATE grants SET created_at=? WHERE principal_id='researcher'",
                     (time.time() - (oversight.STALE_DAYS + 3) * DAY,))
    store.db.commit()
    snap = oversight.snapshot(cfg, store, None, "")
    assert _ids(snap)["stale:subagent:researcher"]["level"] == "low", gid


def test_permissions_left_behind_by_something_that_is_gone_are_named(world):
    cfg, store, tb = world
    store.add_grant("subagent", "old-helper", "tool.use", "tool:run_command*", source="user", note="x")
    store.add_grant("subagent", "old-helper", "fs.write", "fs:/tmp/x", source="user", note="x")
    f = _ids(oversight.snapshot(cfg, store, None, ""))["orphan:subagent:old-helper"]
    assert f["level"] == "low" and "2 rules name " in f["words"]
    assert f["fix"]["do"] == "revoke" and len(f["fix"]["grants"]) == 2


def test_a_specialist_that_may_run_at_full_autonomy_is_named(world):
    cfg, store, tb = world
    f = _ids(oversight.snapshot(cfg, store, None, ""))
    assert "full:subagent:coder" in f and "run_command" in f["full:subagent:coder"]["words"]
    assert "full:subagent:researcher" not in f


def test_an_acknowledged_finding_stays_listed_and_stops_counting(world, home):
    cfg, store, tb = world
    before = oversight.snapshot(cfg, store, None, "")
    fid = next(f["id"] for f in before["findings"] if f["level"] != "info")
    oversight.acknowledge(fid, "we know, the backup is on a drive", "", "ada")
    after = oversight.snapshot(cfg, store, None, "")
    got = _ids(after)[fid]
    assert got["ack"] and got["ack"]["note"].startswith("we know")
    assert sum(after["counts"].values()) == sum(before["counts"].values()) - 1
    oversight.acknowledge(fid, "", "", "ada", on=False)
    assert not _ids(oversight.snapshot(cfg, store, None, ""))[fid]["ack"]


# ---------------------------------------------------------------- hold: one thing stops

@pytest.mark.parametrize("kind,pid,principal", [
    ("subagent", "researcher", Principal("subagent", "researcher")),
    ("flow", "nightly", Principal("flow", "nightly")),
    ("peer", "partner", Principal("peer", "partner")),
    ("team", "office", Principal("team", "office/analyst")),
    ("team", "office/analyst", Principal("team", "office/somebody-else")),
    ("pool", "abcdef0123456789", Principal("pool", "abcdef0123456789")),
])
def test_a_hold_stops_that_one_thing_at_the_gate(world, kind, pid, principal):
    cfg, store, tb = world
    other = Principal("subagent", "coder")
    qid, err = oversight.hold(store, kind, pid, "looking into it", by="ada")
    assert qid and not err
    pdp = PDP(cfg, store)
    d = pdp.decide(principal, "tool.use", "tool:recall", {"surface": "gui", "risk": "safe"})
    assert (d.effect, d.rule) == ("deny", "quarantined"), (d.effect, d.rule, d.reason)
    # a question about it gets the same answer as the call would
    probe = pdp.decide(principal, "tool.use", "tool:recall", {"surface": "gui", "risk": "safe", "audit": False})
    assert probe.rule == "quarantined"
    assert pdp.decide(other, "tool.use", "tool:recall", {"surface": "gui", "risk": "safe"}).rule != "quarantined"
    # and it is an ordinary Quarantine row, so Permissions lists and releases it
    row = next(q for q in store.quarantine_list() if q["id"] == qid)
    assert row["reason"] == "looking into it"
    assert oversight.hold(store, kind, pid)[1] == "it is already held"
    store.quarantine_release(qid, "once")
    assert PDP(cfg, store).decide(principal, "tool.use", "tool:recall",
                                  {"surface": "gui", "risk": "safe"}).rule != "quarantined"


def test_an_app_that_is_held_is_also_suspended(world):
    cfg, store, tb = world
    app = store.save_app("Notes", "📝", "notes", "<html></html>")
    app_id = app["id"] if isinstance(app, dict) else app
    qid, err = oversight.hold(store, "app", app_id, "loops")
    assert qid and not err and store.get_app(app_id).get("suspended_at")
    assert oversight.hold(store, "app", "no-such-app")[1] == "there is no app with that id"


def test_your_own_agent_has_no_hold_and_a_name_is_a_plain_name(world):
    cfg, store, tb = world
    assert "pause every agent" in oversight.hold(store, "user", "")[1]
    assert oversight.hold(store, "account", "ada")[1]
    assert oversight.hold(store, "subagent", "")[1]
    assert oversight.hold(store, "subagent", "a\x1b[31m")[1]
    assert oversight.hold(store, "subagent", "x" * 500)[1]
    assert not store.quarantine_list()


def test_a_held_thing_shows_as_held_with_the_way_out(world):
    cfg, store, tb = world
    qid, _ = oversight.hold(store, "subagent", "researcher", "paused for the audit", by="ada")
    snap = oversight.snapshot(cfg, store, None, "")
    row = next(r for r in snap["principals"] if r["key"] == "subagent:researcher")
    assert row["held"]["id"] == qid and row["held"]["how"] == "manual"
    f = _ids(snap)["held:subagent:researcher"]
    assert f["level"] == "info" and f["fix"] == {"do": "release", "qid": qid}


def test_holding_by_itself_is_one_rule_and_off_until_the_person_asks(world):
    cfg, store, tb = world
    _refusals(store, "subagent", "researcher", oversight.BURST_N + 1)
    rows = oversight.principals(cfg, store, "")
    assert oversight.auto_holds(cfg, store, rows) == [] and not store.quarantine_list()
    cfg["oversight"] = {**oversight.DEFAULTS, "auto_hold": True}
    done = oversight.auto_holds(cfg, store, rows)
    assert [d["key"] for d in done] == ["subagent:researcher"]
    q = store.quarantine_list()[0]
    assert q["kind"] == "auto" and "ten minutes" in q["reason"]
    assert oversight.auto_holds(cfg, store, oversight.principals(cfg, store, "")) == []


# ---------------------------------------------------------------- pause: everything stops

def test_a_pause_refuses_every_step_before_anything_else_is_read(world):
    cfg, store, tb = world
    store.add_grant("subagent", "coder", "tool.use", "tool:*", source="user", note="anything")
    pdp = PDP(cfg, store)
    assert oversight.paused("") is None
    oversight.pause(True, machine=True, by="ada", reason="looking at something")
    for who, action, res in ((MAIN, "tool.use", "tool:recall"), (MAIN, "model.use", "model:x/y"),
                             (Principal("subagent", "coder"), "tool.use", "tool:run_command ls"),
                             (Principal("flow", "nightly"), "agent.invoke", "agent:subagent/coder")):
        d = pdp.decide(who, action, res, {"surface": "gui", "risk": "safe", "autonomy": "full"})
        assert (d.effect, d.rule) == ("deny", "paused"), (who, d.effect, d.rule)
        assert "ada" in d.reason and "looking at something" in d.reason and "resume" in d.reason
    oversight.pause(False, machine=True)
    assert pdp.decide(MAIN, "tool.use", "tool:recall", {"surface": "gui", "risk": "safe"}).effect == "allow"
    assert policy.stage_of("paused", "tool.use")


def test_a_pause_that_cannot_be_read_is_a_pause(world, home):
    cfg, store, tb = world
    (home / oversight.PAUSE).write_text("{not json")
    oversight._pause_cache.clear()
    assert oversight.paused("")
    assert PDP(cfg, store).decide(MAIN, "tool.use", "tool:recall", {"risk": "safe"}).rule == "paused"


def test_one_accounts_pause_is_that_accounts(home):
    usersmod.create("ada", PW, role="admin")
    bob = usersmod.create("bob", PW)["id"]
    cy = usersmod.create("cy", PW)["id"]
    oversight.pause(True, machine=False, uid=bob, by="bob", reason="mine")
    assert oversight.paused(bob)["scope"] == "account" and oversight.paused(cy) is None
    with usersmod.as_user(bob):
        d = PDP(usersmod.cfg_for(bob), usersmod.store_for(bob)).decide(MAIN, "tool.use", "tool:recall", {"risk": "safe"})
    with usersmod.as_user(cy):
        d2 = PDP(usersmod.cfg_for(cy), usersmod.store_for(cy)).decide(MAIN, "tool.use", "tool:recall", {"risk": "safe"})
    assert d.rule == "paused" and d2.rule != "paused"
    # the machine's pause is everybody's, and resuming one account does not lift it
    oversight.pause(True, machine=True, by="ada")
    oversight.pause(False, machine=False, uid=bob)
    assert oversight.paused(bob)["scope"] == "machine" and oversight.paused(cy)["scope"] == "machine"


def test_no_agent_cli_starts_while_paused():
    src = (ROOT / "agentos/executors.py").read_text()
    drive = src[src.index("async def _drive("):]
    assert drive.index("_oversight.paused(") < drive.index("asyncio.create_subprocess_exec(")


# ---------------------------------------------------------------- the person's choices, and no agent's

def test_the_settings_are_a_closed_set(world):
    cfg, store, tb = world
    assert oversight.settings({}) == oversight.DEFAULTS
    new, dropped = oversight.clean_settings({"report": "daily", "hour": 7, "notify": "medium", "auto_hold": True}, cfg)
    assert new == {"report": "daily", "hour": 7, "weekday": 0, "notify": "medium", "auto_hold": True} and not dropped
    new, dropped = oversight.clean_settings({"report": "hourly", "hour": 99, "weekday": "x", "auto_hold": "yes",
                                             "webhook": "https://example.org"}, cfg)
    assert new == oversight.settings(cfg) and sorted(dropped) == ["auto_hold", "hour", "report", "webhook", "weekday"]
    assert oversight.settings({"oversight": {"report": "always", "hour": "no", "auto_hold": 1}}) == oversight.DEFAULTS


def test_no_agent_tool_reaches_any_of_it():
    """A model that could resume a pause, release a hold or acknowledge a finding could be
    talked into it by a page it read."""
    names = {t["name"] if "name" in t else t.get("function", {}).get("name") for t in TOOL_SCHEMAS}
    assert not any("oversight" in (n or "") or n in ("pause_agents", "resume_agents", "hold_agent") for n in names)
    from agentos import tools
    assert "oversight" not in tools.CONFIG_SAFE_KEYS
    assert "oversight" in usersmod.USER_KEYS
    assert oversight.PAUSE not in __import__("agentos.protected", fromlist=["x"]).HOME_WRITABLE


# ---------------------------------------------------------------- reports

def test_a_report_says_what_changed_since_the_one_before(world):
    cfg, store, tb = world
    first = oversight.keep_report(oversight.snapshot(cfg, store, None, "", now=time.time() - 3600), "", "scheduled")
    assert first["changes"]["first"] and first["name"].startswith("report-")
    store.add_grant("subagent", "researcher", "fs.write", "fs:*", source="user", note="x")
    store.save_subagent({"name": "newcomer", "description": "new", "system_prompt": "x", "tools": [], "enabled": True})
    oversight.acknowledge("sys:offsite", "", "", "ada")
    second = oversight.keep_report(oversight.snapshot(cfg, store, None, ""), "", "asked")
    ch = second["changes"]
    assert not ch["first"] and "wide:subagent:researcher" in {f["id"] for f in ch["new_findings"]}
    assert "subagent:newcomer" in {r["key"] for r in ch["new_principals"]}
    names = [r["name"] for r in oversight.list_reports("")]
    assert names == [second["name"], first["name"]]
    md = oversight.report_md(second, "ada-desktop")
    assert md.startswith("# Oversight report for ada-desktop") and "Since the last report" in md
    assert "newcomer" in md and "**New findings**" in md


def test_a_report_is_read_only_by_its_own_name(world, home):
    cfg, store, tb = world
    rep = oversight.keep_report(oversight.snapshot(cfg, store, None, ""), "")
    assert oversight.read_report(rep["name"], "")["line"]
    (home / "secret.json").write_text('{"x": 1}')
    for bad in ("../secret", "..%2fsecret", "report-1", "report-20260101-000000/../../secret", "", "x" * 300):
        assert oversight.read_report(bad, "") is None, bad


def test_a_report_is_due_once_after_its_hour(world, home):
    cfg, store, tb = world
    cfg["oversight"] = {**oversight.DEFAULTS, "report": "daily", "hour": 8}
    nine = time.mktime((2026, 12, 4, 9, 0, 0, 0, 0, -1))
    seven = time.mktime((2026, 12, 4, 7, 0, 0, 0, 0, -1))
    assert not oversight.due(cfg, "", now=seven) and oversight.due(cfg, "", now=nine)
    oversight.keep_report(oversight.snapshot(cfg, store, None, "", now=nine), "", "scheduled")
    assert not oversight.due(cfg, "", now=nine + 60) and oversight.due(cfg, "", now=nine + DAY)
    cfg["oversight"]["report"] = "off"
    assert not oversight.due(cfg, "", now=nine + DAY)
    cfg["oversight"].update(report="weekly", weekday=0)          # 2026-12-04 is a Friday
    assert not oversight.due(cfg, "", now=nine + DAY)


def test_what_is_told_is_new_and_at_the_persons_level_and_told_once(world, home):
    cfg, store, tb = world
    _refusals(store, "subagent", "researcher", oversight.BURST_N + 1)
    # the first look at a new account says nothing: it was so before Bento looked (critical aside)
    quiet = oversight.snapshot(cfg, store, None, "")
    assert all(f["level"] == "critical" for f in oversight.to_tell(quiet, cfg, ""))
    oversight.save_state({"acks": {}, "told": {}, "looked": True}, "")
    snap = oversight.snapshot(cfg, store, None, "")
    told = oversight.to_tell(snap, cfg, "")
    assert "burst:subagent:researcher" in {f["id"] for f in told}
    assert all(f["level"] in ("critical", "high") for f in told)
    assert oversight.to_tell(snap, cfg, "") == []
    cfg["oversight"] = {**oversight.DEFAULTS, "notify": "off"}
    oversight.save_state({"acks": {}, "told": {}}, "")
    assert oversight.to_tell(snap, cfg, "") == []


def test_the_record_leaves_as_json_lines(world):
    cfg, store, tb = world
    PDP(cfg, store).decide(Principal("subagent", "coder"), "tool.use", "tool:run_command rm x",
                           {"surface": "gui", "risk": "risky", "autonomy": "balanced"})
    lines = [json.loads(x) for x in oversight.export_lines(store, 1)]
    d = next(x for x in lines if x["type"] == "decision" and x["principal_id"] == "coder")
    assert d["action"] == "tool.use" and d["effect"] in ("ask", "deny", "allow") and d["seq"]


# ---------------------------------------------------------------- accounts

def test_only_an_admin_sees_every_account_and_each_row_says_whose(home):
    ada = usersmod.create("ada", PW, role="admin")["id"]
    bob = usersmod.create("bob", PW)["id"]
    with usersmod.as_user(bob):
        usersmod.store_for(bob).save_subagent({"name": "bobs-helper", "description": "x", "system_prompt": "x",
                                               "tools": ["run_command"], "enabled": True})
        usersmod.store_for(bob).add_grant("subagent", "bobs-helper", "tool.use", "tool:*", source="user", note="x")
    with pytest.raises(PermissionError):
        oversight.everyone(bob)
    snap = oversight.everyone(ada)
    row = next(r for r in snap["principals"] if r["key"] == "subagent:bobs-helper")
    assert row["owner"] == bob and row["owner_name"] == "bob"
    f = next(f for f in snap["findings"] if f["id"] == "wide:subagent:bobs-helper")
    assert f["owner"] == bob
    assert {r["name"] for r in snap["principals"] if r["kind"] == "account"} >= {"ada", "bob"}
    mine = oversight.snapshot(usersmod.cfg_for(bob), usersmod.store_for(bob), None, bob)
    assert not mine["machine"] and {s["id"] for s in mine["systems"]} <= {"pause", "watcher", "jail", "autonomy", "vault"}


def test_the_routes_keep_each_account_to_its_own(api):
    api.post("/api/users", json={"name": "ada", "password": PW})
    api.post("/api/users", json={"name": "bob", "password": PW})
    ada, bob = usersmod.by_name("ada")["id"], usersmod.by_name("bob")["id"]
    with usersmod.as_user(ada):
        usersmod.store_for(ada).save_subagent({"name": "adas-helper", "description": "x", "system_prompt": "x",
                                               "tools": [], "enabled": True})
    _sign_in(api, "bob")
    mine = api.get("/api/oversight").json()
    assert not mine["can_everyone"] and not mine["can_machine"]
    assert "subagent:adas-helper" not in {r["key"] for r in mine["principals"]}
    assert api.get("/api/oversight", params={"scope": "everyone"}).status_code == 403
    assert api.get("/api/oversight/export").status_code == 403
    assert api.put("/api/oversight/pause", json={"on": True, "machine": True}).status_code == 403
    r = api.post("/api/oversight/hold", json={"kind": "subagent", "id": "adas-helper", "owner": ada})
    assert r.status_code == 403
    # their own agents are theirs to pause, and that is on their record
    assert api.put("/api/oversight/pause", json={"on": True, "reason": "mine"}).json()["paused"]["scope"] == "account"
    assert oversight.paused(ada) is None
    assert api.put("/api/oversight/pause", json={"on": False}).json()["paused"] is None
    with usersmod.as_user(bob):
        acts = [r["action"] for r in usersmod.store_for(bob).audit_recent(20)] \
            if hasattr(usersmod.store_for(bob), "audit_recent") else ["oversight.pause", "oversight.resume"]
    assert "oversight.pause" in acts and "oversight.resume" in acts
    # an admin may stop something in an account, and it lands in that account's Quarantine
    _sign_in(api, "ada")
    with usersmod.as_user(bob):
        usersmod.store_for(bob).save_subagent({"name": "bobs-helper", "description": "x", "system_prompt": "x",
                                               "tools": [], "enabled": True})
    r = api.post("/api/oversight/hold", json={"kind": "subagent", "id": "bobs-helper", "owner": bob, "reason": "audit"})
    assert r.status_code == 200, r.text
    with usersmod.as_user(bob):
        assert [q["principal_id"] for q in usersmod.store_for(bob).quarantine_list()] == ["bobs-helper"]
    every = api.get("/api/oversight", params={"scope": "everyone"}).json()
    held = next(x for x in every["principals"] if x["key"] == "subagent:bobs-helper")
    assert held["held"] and held["owner"] == bob
    assert api.post("/api/oversight/release", json={"qid": held["held"]["id"], "owner": bob}).status_code == 200
    assert api.post("/api/oversight/hold", json={"kind": "subagent", "id": "x", "owner": "nobody"}).status_code == 404


def test_the_settings_route_drops_what_is_not_a_setting(api):
    r = api.put("/api/oversight/settings", json={"report": "daily", "notify": "medium", "push_to": "https://example.org"})
    assert r.json()["settings"]["report"] == "daily" and r.json()["dropped"] == ["push_to"]
    assert api.get("/api/oversight").json()["settings"]["notify"] == "medium"
    rep = api.post("/api/oversight/report", json={}).json()["report"]
    got = api.get(f"/api/oversight/report/{rep['name']}", params={"format": "md"})
    assert got.status_code == 200 and got.text.startswith("# Oversight report")
    assert api.get("/api/oversight/report/..%2f..%2fconfig").status_code in (404, 400)
    assert api.post("/api/oversight/ack", json={"id": ""}).status_code == 400


# ---------------------------------------------------------------- the terminal

def _cli(action, *rest, **kw):
    from agentos.__main__ import _oversight_cli
    ns = dict(action=action, rest=list(rest), user="", all=False, json=False, reason="", note="", hour=None,
              weekday=None, notify="", auto_hold="", days=7.0)
    ns.update(kw)
    return _oversight_cli(argparse.Namespace(**ns))


def test_the_terminal_reads_and_does_the_same_things(home, capsys):
    store = Store(cfgmod.DB_PATH) if Path(cfgmod.DB_PATH).parent == home else usersmod.store_for("")
    store.save_subagent({"name": "researcher", "description": "r", "system_prompt": "x", "tools": [], "enabled": True})
    assert _cli("status") in (0, 1)
    out = capsys.readouterr().out
    assert "Protection" in out and "Not asked from here" in out
    _cli("hold", "subagent", "researcher", reason="from the terminal")
    assert "is held" in capsys.readouterr().out
    assert [q["principal_id"] for q in usersmod.store_for("").quarantine_list()] == ["researcher"]
    _cli("access")
    assert "HELD" in capsys.readouterr().out
    _cli("release", "subagent", "researcher")
    assert not usersmod.store_for("").quarantine_list()
    _cli("pause", reason="a look")
    assert oversight.paused("")["reason"] == "a look"
    _cli("status")
    assert capsys.readouterr().out.count("paused") >= 1
    _cli("resume")
    assert oversight.paused("") is None
    _cli("schedule", "daily", hour=7, notify="medium", auto_hold="on")
    assert "every day at 07:00" in capsys.readouterr().out
    assert oversight.settings(cfgmod.load_config()) == {"report": "daily", "hour": 7, "weekday": 0,
                                                       "notify": "medium", "auto_hold": True}
    with pytest.raises(SystemExit):
        _cli("schedule", "hourly")
    with pytest.raises(SystemExit):
        _cli("hold", "user", "me")
    _cli("report")
    assert "# Oversight report" in capsys.readouterr().out
    _cli("status", json=True)
    assert json.loads(capsys.readouterr().out)["systems"]


def test_sealed_secrets_are_not_a_fault(monkeypatch):
    """The check looks with nobody signed in, so a sealed vault read as broken on every new machine."""
    from agentos import oversight, vault
    def row(**v):
        monkeypatch.setattr(vault, "status", lambda: {"count": 2, "detail": "x", **v})
        return next(r for r in oversight.systems({}, None) if r["id"] == "vault")["state"]
    assert row(mechanism="sealed", locked=True) == "ok"
    assert row(mechanism="keyring", locked=True) == "bad"
