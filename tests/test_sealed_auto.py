"""Auto in the sealed sandbox (policy._sealed_ok, tools.sealed_argv).

Reported with a card that came back at every stage of a quant desk: once a colleague had read
the web, every later code step was shown to the person and could not be remembered. The owner's
answer: "if it's in the sandbox and not touching anything outside it, and only when the user
says Auto, it should run in that safe space". So Auto is a person's choice for one chat, the code
then runs with no network and can change files only in its sandbox folder, and a script that
reads as destructive still asks.
"""
import asyncio
import os
import socket
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import policy, tools                                      # noqa: E402
from agentos.memory import Store                                         # noqa: E402
from agentos.policy import MAIN, PDP, Principal                          # noqa: E402

TAINT = [{"tool": "fetch_url", "detail": "https://news.example/today"}]
SPEC = Principal("subagent", "market-regime-analyst")


def _pdp(tmp_path, **cfg):
    store = Store(str(tmp_path / "a.db"))
    # These chats are in Ask mode: Auto is the account's default now (policy.CHAT_MODES), and
    # what is tested here is the card's Auto, given for one chat that didn't have it.
    for cid in ("c1", "other"):
        store.create_conversation(cid=cid)
        store.set_conversation_mode(cid, "ask")
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return PDP({"autonomy": "balanced", "workspace": str(work), **cfg}, store), store, work


def _decide(pdp, who, name, args, cid="c1"):
    return pdp.decide_tool(who, name, args, "risky", conversation_id=cid, taint=TAINT, audit=False)


def test_without_auto_code_after_web_reading_asks_and_the_card_offers_auto(tmp_path):
    pdp, _, _ = _pdp(tmp_path)
    d = _decide(pdp, SPEC, "run_python", {"code": "print(1)"})
    assert d.effect == "ask" and d.rule == "taint"
    if not tools.sealed_gap(pdp.cfg):
        assert d.grant_offer["action"] == policy.SEALED_ACTION and d.grant_offer["resource"] == "conv:c1"
        assert d.grant_offer["sealed"] and d.grant_offer["label"] == "Auto in the sandbox"
    # no conversation (an app, a schedule): nothing to scope Auto to, so no button
    assert _decide(pdp, SPEC, "run_python", {"code": "print(1)"}, cid="").grant_offer is None
    # never for something that isn't code
    d = pdp.decide_tool(SPEC, "write_file", {"path": "x", "content": "y"}, "risky",
                        conversation_id="c1", taint=TAINT, audit=False)
    assert not (d.grant_offer or {}).get("sealed")


@pytest.mark.skipif(bool(tools.sealed_gap({"workspace": "/tmp"})), reason="needs bubblewrap")
def test_auto_for_this_chat_runs_sealed_and_only_in_this_chat(tmp_path):
    pdp, store, _ = _pdp(tmp_path)
    offer = _decide(pdp, SPEC, "run_python", {"code": "print(1)"}).grant_offer
    policy.write_remembered(store, offer, "always")        # the button says always; it's this chat
    g = [x for x in store.list_grants() if x["action"] == policy.SEALED_ACTION][0]
    assert g["source_ref"] == "conv:c1" and g["expires_at"]
    pdp.cfg = dict(pdp.cfg)
    for who in (SPEC, MAIN):
        d = _decide(pdp, who, "run_python", {"code": "import statistics\nprint(statistics.mean([1,2]))"})
        assert d.effect == "allow" and d.rule == "sealed", (who, d)
        # the gate's last word leaves it alone: it isn't "code from a specialist" asked again
        assert policy.person_rule(who, "run_python", {"code": "x"}, d, pdp) == "" and d.effect == "allow"
    assert _decide(pdp, SPEC, "run_python", {"code": "print(1)"}, cid="other").rule == "taint"
    # a script that reads as destructive still asks, and says why
    d = _decide(pdp, SPEC, "run_python", {"code": "import shutil\nshutil.rmtree('/data')"})
    assert d.effect == "ask" and "destructive" not in d.reason and "deletes files" in d.reason
    assert d.grant_offer is None
    # a remembered grant further on doesn't turn it back into code with the network
    store.add_grant("subagent", SPEC.id, "tool.use", "tool:run_python*", source="user")
    assert _decide(pdp, SPEC, "run_python", {"code": "print(2)"}).rule == "sealed"
    # a deny row still refuses it
    store.add_grant("subagent", SPEC.id, "tool.use", "tool:run_python*", effect="deny", source="user")
    assert _decide(pdp, SPEC, "run_python", {"code": "print(3)"}).effect == "deny"


@pytest.mark.skipif(bool(tools.sealed_gap({"workspace": "/tmp"})), reason="needs bubblewrap")
def test_sealed_code_has_no_network_and_changes_only_its_sandbox(tmp_path):
    work = tmp_path / "work"
    outside = tmp_path / "outside"
    work.mkdir()
    outside.mkdir()
    (outside / "keep.txt").write_text("mine")
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    tb = tools.Toolbox.__new__(tools.Toolbox)
    tb.cfg = {"workspace": str(work), "sandbox": {"enabled": True, "root": str(work),
                                                  "folders": [{"path": str(outside), "mode": "rw", "users": []}]}}
    code = f"""
import socket, pathlib
try:
    socket.create_connection(("127.0.0.1", {port}), timeout=2); print("NET:yes")
except OSError as e:
    print("NET:no")
pathlib.Path("made.txt").write_text("ok"); print("WROTE:inside")
try:
    pathlib.Path({str(outside / 'keep.txt')!r}).write_text("changed"); print("WROTE:outside")
except OSError:
    print("WROTE:refused")
print("READ:" + pathlib.Path({str(outside / 'keep.txt')!r}).read_text())
"""

    async def go():
        tok = tools.sealed_run.set(True)
        try:
            return await tb.run_python(code)
        finally:
            tools.sealed_run.reset(tok)
    out = asyncio.run(go())
    srv.close()
    assert "NET:no" in out and "WROTE:inside" in out and "WROTE:refused" in out and "READ:mine" in out, out
    assert (work / "made.txt").read_text() == "ok" and (outside / "keep.txt").read_text() == "mine"
    # and without the seal, the same jail keeps its network (what Auto takes away)
    argv = tools.sealed_argv(tb.cfg, "true")
    assert argv[1] == "--unshare-net"


@pytest.mark.skipif(bool(tools.sealed_gap({"workspace": "/tmp"})), reason="needs bubblewrap")
def test_the_agent_loop_runs_an_auto_step_sealed_and_says_so(tmp_path):
    """The gate's rule decides the seal, never the model: the loop sets tools.sealed_run around
    the call, and the output tells the agent there was no network."""
    from agentos import config as cfgmod
    from agentos.agent import Agent
    from agentos.tools import Toolbox
    c = cfgmod.load_config()
    c.update({"workspace": str(tmp_path / "ws"), "autonomy": "balanced", "policies": []})
    (tmp_path / "ws").mkdir()
    store = Store(tmp_path / "t.db")
    store.create_conversation(cid="c9")
    store.set_conversation_mode("c9", "ask")      # a chat that hasn't said Auto
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)
    seen, asked = [], []

    async def execute(name, args):
        seen.append(tools.sealed_run.get())
        return "ran"
    tb.execute = execute

    async def emit(ev):
        pass

    async def approver(name, args, reason, offer=None):
        asked.append(offer)
        return True
    a = Agent(c, tb, "ollama/x", emit, approver, principal=SPEC, surface="gui", conversation_id="c9")
    a.taint = list(TAINT)
    asyncio.run(a.call_tool("run_python", {"code": "print(1)"}, "x1"))
    assert asked and asked[0]["sealed"] and seen == [False]       # asked, run as approved, unsealed
    policy.write_remembered(store, asked[0], "always")
    out, ok, *_ = asyncio.run(a.call_tool("run_python", {"code": "print(2)"}, "x2"))
    # the turn had read the web, so the sealed sandbox also protects what other programs run later
    assert len(asked) == 1 and seen[-1] == "outside" and "sealed sandbox: no network" in out
    a.taint = []
    asyncio.run(a.call_tool("run_python", {"code": "print(3)"}, "x3"))
    assert seen[-1] in (True, False) and seen[-1] != "outside"


@pytest.mark.skipif(bool(tools.sealed_gap({"workspace": "/tmp"})), reason="needs bubblewrap")
def test_sealed_code_after_outside_content_cant_change_what_other_programs_run(tmp_path):
    """The real sandbox (test_audit_2027_01 checks the command it builds). A hook in a repository that is there can't be
    written, one it makes is set aside, and its ordinary files stay."""
    work = tmp_path / "work"
    (work / "site/.git/hooks").mkdir(parents=True)
    (work / "site/.git/config").write_text("[core]\n")
    (work / "site/.vscode").mkdir()
    tb = tools.Toolbox.__new__(tools.Toolbox)
    tb.cfg = {"workspace": str(work), "sandbox": {"enabled": True, "root": str(work)}}
    code = """
import os, pathlib
def put(p, words):
    try:
        pathlib.Path(p).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(p).write_text(words); print("WROTE", p)
    except OSError:
        print("REFUSED", p)
put("site/.git/hooks/post-checkout", "x")
put("site/.git/config", "x")
put("site/.vscode/tasks.json", "x")
try:
    os.rename("site/.git", "site/gone"); print("MOVED .git")
except OSError:
    print("KEPT .git")
put("site/.github/workflows/a.yml", "x")
put("new/.git/hooks/post-checkout", "x")
put("out.csv", "1,2")
"""

    def run(how):
        async def go():
            tok = tools.sealed_run.set(how)
            try:
                return await tb.run_python(code)
            finally:
                tools.sealed_run.reset(tok)
        return asyncio.run(go())
    out = run("outside")
    for p in ("site/.git/hooks/post-checkout", "site/.git/config", "site/.vscode/tasks.json"):
        assert f"REFUSED {p}" in out, out
    assert "KEPT .git" in out and (work / "site/.git/config").read_text() == "[core]\n"
    assert not (work / "site/.github").exists() and not (work / "new/.git").exists() and "set aside" in out, out
    assert (work / "out.csv").read_text() == "1,2"
    # a turn that read nothing from outside keeps git as it was
    assert "WROTE site/.git/hooks/post-checkout" in run(True)


def test_the_card_names_who_is_asking_not_the_grants_anyone():
    """Found in the live run: the title read 'Approval needed · * "*"', from the grant's principal."""
    from agentos import approvalcard
    o = policy.sealed_offer(SPEC, {"conversation_id": "c1", "tool": "run_python"})
    assert approvalcard.who_of(o) == "Your agent market-regime-analyst"
    assert approvalcard.who_of(policy.sealed_offer(MAIN, {"conversation_id": "c1", "tool": "run_python"}),
                               agent_name="Bento") == "Bento"
