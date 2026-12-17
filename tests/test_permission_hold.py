"""One permission held on its own (policy._perm_hold, docs/design/blocks.md → Quarantine).

Asked for as "if a lot of any permission gate has been called or scrutinized, that permission has
to be quarantined as well", after a trace where one INDmoney tool asked fifteen times. Held after
PERM_HOLD_N asks or refusals in PERM_HOLD_S; the rest of the same agent keeps working; a probe
never counts; release once or never again, from the Quarantine list.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import policy                                                # noqa: E402
from agentos.memory import Store                                         # noqa: E402
from agentos.policy import PDP, Principal                                # noqa: E402

ROOT = Path(__file__).parent.parent
SPEC = Principal("subagent", "researcher")
OHLC = "mcp:IndMoney_get_indian_stocks_ohlc"


def _gate(tmp_path):
    store = Store(str(tmp_path / "a.db"))
    pdp = PDP({"autonomy": "balanced", "workspace": str(tmp_path)}, store)
    told = []
    pdp.on_perm_trip = lambda p, key, stats, qid: told.append((key, qid))
    return pdp, store, told


def _ask(pdp, res=OHLC, **ctx):
    return pdp.decide(SPEC, "mcp.use", res, {"surface": "gui", "tool": res[4:], "reason": "x", "risk": "risky", **ctx})


def test_a_permission_asked_again_and_again_is_held_on_its_own(tmp_path):
    pdp, store, told = _gate(tmp_path)
    for _ in range(policy.PERM_HOLD_N - 1):
        assert _ask(pdp).effect == "ask"
    d = _ask(pdp)
    assert d.effect == "deny" and d.rule == "quarantined" and "held" in d.reason
    assert len(told) == 1 and told[0][0] == policy.perm_key(SPEC, "mcp.use", OHLC)
    row = store.quarantined(policy.PERM_KIND, told[0][0])
    assert row and row["kind"] == "permission" and "IndMoney" in row["label"]
    # it stays held, with no card, and is said once
    again = _ask(pdp)
    assert again.effect == "deny" and again.rule == "quarantined" and len(told) == 1


def test_the_rest_of_the_agent_keeps_working(tmp_path):
    pdp, store, _ = _gate(tmp_path)
    for _ in range(policy.PERM_HOLD_N):
        _ask(pdp)
    other = _ask(pdp, res="mcp:IndMoney_lookup_ind_keys")
    assert other.effect == "ask" and other.rule != "quarantined"
    d = pdp.decide(SPEC, "memory.read", "memory:*", {"surface": "gui"})
    assert d.effect == "allow"


def test_a_tools_arguments_dont_make_it_another_permission(tmp_path):
    a = policy.perm_key(SPEC, "tool.use", 'tool:run_python {"code": "print(1)"}')
    b = policy.perm_key(SPEC, "tool.use", 'tool:run_python {"code": "print(2)"}')
    assert a == b and a.endswith("|tool.use|tool:run_python")


def test_a_probe_never_counts(tmp_path):
    pdp, store, told = _gate(tmp_path)
    for _ in range(policy.PERM_HOLD_N * 2):
        _ask(pdp, audit=False)
    assert not told and _ask(pdp).effect == "ask"


def test_release_once_lets_it_ask_again_and_never_exempts_it(tmp_path):
    pdp, store, told = _gate(tmp_path)
    for _ in range(policy.PERM_HOLD_N):
        _ask(pdp)
    key, qid = told[0]
    store.quarantine_release(qid, "once")
    pdp.forget_rate(policy.PERM_KIND, key)
    assert _ask(pdp).effect == "ask"
    store.quarantine_release(store.quarantine_add(policy.PERM_KIND, key, "x"), "forever")
    for _ in range(policy.PERM_HOLD_N * 2):
        d = _ask(pdp)
    assert d.effect == "ask"


def test_a_stop_of_its_own_is_not_counted(tmp_path):
    """A quarantined app's refusals are the app's hold, not a reason to hold a permission too."""
    pdp, store, told = _gate(tmp_path)
    store.quarantine_add("subagent", "researcher", "too fast")
    for _ in range(policy.PERM_HOLD_N * 2):
        _ask(pdp)
    assert not told


def test_the_list_draws_a_held_permission_and_the_server_says_it_once():
    js = (ROOT / "agentos/ui/src/js/20-permissions.js").read_text()
    assert "q.principal_kind==='permission'" in js and "Never hold it" in js
    srv = (ROOT / "agentos/server.py").read_text()
    assert "pdp.on_perm_trip = _perm_held" in srv
