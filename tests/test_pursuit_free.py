"""A mission works inside its limits without asking (pursuitfree.py): one yes for its calculations, whatever AI runs
it. The limits still hold: what leaves this computer, what deletes or installs, and everything outside the mission."""
import re
from pathlib import Path

import pytest

from agentos import pursuit as pm, pursuitfree as pf, tools
from agentos.policy import PDP, Principal
from tests.test_pursuit import World, start
from tests.test_scripts import Person, step

WEB = [{"tool": "fetch_url", "source": "https://news.example"}]
ANA = Principal("subagent", "researcher")
SUM = "import csv\nprint(sum(float(r['close']) for r in csv.DictReader(open('prices.csv'))))"


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    w.cfg.setdefault("autonomy", "balanced")
    w.cfg["sandbox"] = {"enabled": False}
    (Path(w.cfg["workspace"])).mkdir(parents=True, exist_ok=True)
    (Path(w.cfg["workspace"]) / "prices.csv").write_text("close\n10\n12.5\n")
    w.tb = tools.Toolbox(w.cfg, w.store)
    w.tb.pdp = PDP(w.cfg, w.store)
    return w


def sealed(monkeypatch, works: bool):
    monkeypatch.setattr(pf, "gap", lambda cfg: "" if works else "the sandbox can't start here")


def decide(w, p, code, flow=None, taint=WEB, who=ANA, tool="run_python"):
    return w.tb.pdp.decide(who, "tool.use", f"tool:{tool}", {"tool": tool, "args": {"code": code} if tool == "run_python" else {"command": code},
                                                           "risk": "risky", "base_risk": "risky", "flow": p["flow"] if flow is None else flow, "taint": taint, "audit": False})


def test_the_start_says_it_and_the_yes_is_written_only_where_it_was_said(w, monkeypatch):
    sealed(monkeypatch, True)
    o = pm.offer(w.cfg, w.store, {"title": "Grow", "risks": ["money"], "limits": {}}, w.t)
    assert o["free"] and "with no internet" in o["free_words"] and o["free_words"] in pm.summary(o)
    p = start(w)
    assert pf.state(w.cfg, w.store, p["flow"])["on"]
    sealed(monkeypatch, False)
    o = pm.offer(w.cfg, w.store, {"title": "Grow", "risks": ["money"], "limits": {}}, w.t)
    assert not o["free"] and "with your own access" in o["free_words"] and o["free_words"] not in pm.summary(o), "wider than the sandbox is never assumed"
    q = start(w, title="Another goal")
    assert not pf.state(w.cfg, w.store, q["flow"])["on"] and pf.state(w.cfg, w.store, q["flow"])["asks"]


def test_a_calculation_after_reading_the_web_runs_sealed_without_a_card(w, monkeypatch):
    sealed(monkeypatch, True)
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "")
    p = start(w)
    assert decide(w, p, SUM).rule == "sealed"
    assert decide(w, p, SUM, taint=[]).rule == "sealed", "the same when nothing from outside was read"
    assert decide(w, p, SUM, flow="").effect == "ask", "only inside this mission"
    assert decide(w, p, SUM, flow="another").effect == "ask"
    assert decide(w, p, "import shutil; shutil.rmtree('/data')").effect == "ask", "deleting is still asked"


def test_where_the_sandbox_cant_start_it_takes_a_wider_yes_and_still_stops_at_the_limits(w, monkeypatch):
    sealed(monkeypatch, False)
    p = start(w)
    d = decide(w, p, SUM)
    assert d.effect == "ask" and d.grant_offer["mission"] and d.grant_offer["open"], "the card offers it"
    pf.on(w.store, p["flow"], open_=False)
    assert decide(w, p, SUM).effect == "ask", "a yes to the sandbox isn't a yes to running without one"
    pf.on(w.store, p["flow"], open_=True)
    assert decide(w, p, SUM).rule == pf.RULE
    for bad in ("import os; os.remove('a')", "import subprocess; subprocess.run(['ls'])", "import requests; requests.get('https://x.example')",
                "open('/home/x/.ssh/id').read()", "pip install x"):
        d = decide(w, p, bad)
        assert d.effect == "ask" and not d.grant_offer, bad


def test_the_card_asks_once_and_the_loop_runs_it_from_then_on(w, monkeypatch):
    sealed(monkeypatch, False)
    p = start(w)
    who = Person(w.store, "always")
    out = step(w.cfg, w.tb, who, "run_python", {"code": SUM}, who=ANA, taint=WEB, flow=p["flow"])[0]
    assert "22.5" in str(out) and len(who.cards) == 1
    assert pf.state(w.cfg, w.store, p["flow"])["open"]
    for n in range(4):
        out = step(w.cfg, w.tb, who, "run_python", {"code": SUM + f"\nprint({n})"}, who=ANA, taint=WEB, flow=p["flow"])[0]
        assert "22.5" in str(out)
    assert len(who.cards) == 1, "four more calculations, no more cards"


def test_what_leaves_this_computer_is_still_kept_for_a_yes(w, monkeypatch):
    sealed(monkeypatch, True)
    p = start(w)
    assert pm.held(w.store, p["flow"], "mcp_broker_place_order", {"symbol": "ACME"}, "risky", ("subagent", "researcher")).startswith(("[held]", "[on paper]"))


def test_a_refusal_row_wins_and_it_ends_with_the_mission(w, monkeypatch):
    sealed(monkeypatch, True)
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "")
    p = start(w)
    g = w.store.add_grant("subagent", "researcher", "tool.use", "tool:run_python*", effect="deny", source="user")
    assert decide(w, p, SUM).effect == "deny"
    w.store.revoke_grant(g)
    pm.set_state(w.store, p["id"], "ended", "You ended it.")
    assert not pf.rows(w.store, p["flow"]) and decide(w, p, SUM).effect == "ask"


def test_no_agent_can_give_itself_this():
    src = Path(__file__).resolve().parents[1] / "agentos"
    for f in ("tools.py", "parts.py", "fabric.py", "agent.py"):
        assert not re.search(r"pursuitfree\.on\(", (src / f).read_text()), f


@pytest.mark.parametrize("value,ok", [("NIFTY 50", True), ("2026-12-25", True), ("ACME.NS", True), ("", True), ("~/.ssh/id_rsa", False),
                                      ("/etc/passwd", False), ("x" * 80, False), ("a\nb", False), ("../../k", False)])
def test_an_approved_script_that_goes_online_takes_only_plain_inputs_after_the_web(value, ok):
    from agentos.policy import _plain_inputs
    assert _plain_inputs({"symbol": value}) is ok


def test_its_orchestrator_asks_in_one_place_too(w):
    from agentos import fabric
    p = start(w)
    assert "brief_item" not in fabric.master_reads(w.store, w.store.get_flow(p["flow"]))
    assert "brief_item" in fabric.master_reads(w.store, {"name": "morning-round", "permissions": {}})          # an ordinary mission still files


def test_whoever_does_a_step_hears_that_sealed_code_has_no_internet(w, monkeypatch):
    sealed(monkeypatch, True)
    p = start(w)
    assert "no internet" in pf.brief(w.cfg, w.store, p["flow"]) and "save_script" in pf.brief(w.cfg, w.store, p["flow"])
    sealed(monkeypatch, False)
    assert "no internet" not in pf.brief(w.cfg, w.store, p["flow"])
