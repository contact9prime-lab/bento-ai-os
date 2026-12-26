"""Permissions → Map (20c-permmap.js): every rule says what it does in a sentence and lands
on one place of the map. The page's own functions are run in Node."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
JS = (ROOT / "agentos/ui/src/js/20c-permmap.js").read_text()


def _run(expr: str):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    src = JS + "\nconsole.log(JSON.stringify(" + expr + "));"
    out = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_each_rule_reads_as_a_sentence():
    cases = [
        ({"action": "tool.use", "resource": "tool:run_command git status*", "effect": "allow"},
         "may run git status…"),
        ({"action": "tool.use", "resource": "tool:fetch_url*", "effect": "allow"}, "may open web pages"),
        ({"action": "fs.write", "resource": "fs:/etc/*", "effect": "deny"}, "may not write files in /etc/…"),
        ({"action": "net.fetch", "resource": "net:*", "effect": "allow"}, "may fetch any web address"),
        ({"action": "net.fetch", "resource": "net:https://query1.finance.yahoo.com/*", "effect": "allow"},
         "may fetch query1.finance.yahoo.com/…"),
        ({"action": "agent.message", "resource": "agent:subagent/writer", "effect": "allow"}, "may ask writer"),
        ({"action": "agent.invoke", "resource": "agent:main", "effect": "allow"}, "may ask your agent to do things"),
        ({"action": "memory.write", "resource": "memory:*", "effect": "deny"}, "may not write memory"),
        ({"action": "mcp.use", "resource": "mcp:github/*", "effect": "allow"}, "may use every tool of github"),
        ({"action": "*", "resource": "*", "effect": "allow"}, "may do anything"),
    ]
    said = _run("[" + ",".join(f"pmSay({json.dumps(g)})" for g, _ in cases) + "]")
    assert said == [want for _, want in cases]


def test_every_action_the_gate_names_has_a_place():
    """An action that fell to 'Other' would be a line to nowhere anybody recognises."""
    actions = ["*", "tool.use", "fs.read", "fs.write", "net.fetch", "agent.invoke", "agent.message",
               "team.act", "pool.work", "memory.read", "memory.write", "kg.write", "mcp.use",
               "skill.use", "plugin.run", "mail.read", "calendar.read", "model.use",
               "app.data.read", "app.data.*", "browser.act", "legacy policy"]
    places = _run("[" + ",".join(f"pmArea({json.dumps(a)})" for a in actions) + "]")
    assert "Other" not in places, dict(zip(actions, places))


def test_where_a_rule_came_from_is_said_in_words():
    got = _run('[pmFrom({source:"definition",source_ref:"flow:daily-briefing"}),'
               'pmFrom({source:"matrix"}),pmFrom({source:"user",source_ref:"conv:abc"}),'
               'pmFrom({source:"manifest"})]')
    assert got == ["From the mission daily-briefing", "Who may ask whom", "You said yes in a chat", "You approved it with the app"]


def test_the_map_replaced_the_cards():
    perm = (ROOT / "agentos/ui/src/js/20-permissions.js").read_text()
    assert "function permMap" not in perm and "perm-card" not in perm, "one map, in 20c"
    views = (ROOT / "agentos/ui/src/js/20a-permviews.js").read_text()
    assert "['map','By name']" in views and "map:()=>permMap()" in views
    assert "function permMap()" in JS and "kReach(" in JS


def test_an_old_pattern_reads_as_words():
    got = _run('[pmPattern("run_command python3 *"),pmPattern("mcp_memory_*"),pmPattern("create_app *"),'
               'pmPattern("run_command *")]')
    assert got == ["run python3 …", "use mcp_memory_…", "use create_app", "run any command"]


def test_every_rule_says_when_it_was_approved():
    # the row is the kit's (kRow): what it is handed is what is read
    js = JS + "\nfunction permLasts(){return ''}function kRow(o){return {...o,dataset:{}}}"
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    import time
    ts = time.time()
    src = js + f"\nconsole.log(JSON.stringify(pmRuleRow({{id:'0123456789ab',action:'fs.read',resource:'fs:/x/*',effect:'allow',source:'user',created_at:{ts}}})))"
    out = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30).stdout
    row = __import__("json").loads(out)
    assert "today" in row["sub"] and "You allowed it" in row["sub"], out


def test_the_ledgers_counts_and_list_use_the_same_space(tmp_path):
    """'2 denied' sat above 'Nothing in this period': the list was narrowed to the open
    space and the counts were not."""
    import sys
    sys.path.insert(0, str(ROOT))
    from agentos.memory import Store
    s = Store(tmp_path / "t.db")
    for sp, eff in (("other", "deny"), ("other", "deny"), ("mine", "allow"), ("", "allow")):
        s.audit_add(principal_kind="user", principal_id="", surface="gui", action="tool.use",
                    resource="tool:x", effect=eff, rule="default", space_id=sp)
    mine = s.audit_summary(space="mine")
    assert mine["effects"] == {"allow": 2}
    assert len(s.audit_list(space="mine")) == sum(mine["effects"].values())
    every = s.audit_summary()
    assert every["effects"] == {"allow": 2, "deny": 2} and len(s.audit_list()) == 4
