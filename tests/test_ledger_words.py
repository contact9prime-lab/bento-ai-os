"""The Ledger says each row in words, with accounts named (reported as "I don't know what @ means here").

`memory:user@a1beaa25b84e` is an account's own memory; the row now reads "Ada wanted to save to your own
memory", with the raw record kept on hover and in small type. Run in Node over the page's own functions.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path("agentos/ui/src/js")


def _run(rows, names):
    if not shutil.which("node"):
        pytest.skip("no node")
    src = (JS / "20c-permmap.js").read_text() + "\n" + (JS / "19a-audit.js").read_text()
    prog = ("var window={},document={};function agentName(){return 'Aria'}\n" + src +
            f"\nAUD_NAMES={json.dumps(names)};\n"
            f"console.log(JSON.stringify({json.dumps(rows)}.map(a=>[audWho(a),audSay(a),a.duration_ms?audTook(a):''])))")
    out = subprocess.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def test_an_accounts_memory_is_named_and_an_ask_never_reads_as_done():
    names = {"a1beaa25b84e": {"name": "Ada", "me": True}, "ff00ff00ff00": {"name": "Bob", "me": False}}
    got = _run([
        {"principal_kind": "user", "principal_id": "", "action": "memory.write",
         "resource": "memory:user@a1beaa25b84e", "effect": "ask", "duration_ms": 300005},
        {"principal_kind": "user", "principal_id": "", "action": "memory.read",
         "resource": "memory:user@ff00ff00ff00", "effect": "deny"},
        {"principal_kind": "user", "principal_id": "", "action": "memory.read",
         "resource": "memory:community", "effect": "allow", "duration_ms": 1200},
        {"principal_kind": "user", "principal_id": "a1beaa25b84e", "action": "backup.create",
         "resource": "machine", "effect": "allow"},
        {"principal_kind": "subagent", "principal_id": "researcher", "action": "net.fetch",
         "resource": "net:https://example.com/x", "effect": "allow"},
        {"principal_kind": "system", "principal_id": "definition", "action": "grant.write",
         "resource": "subagent:writer kg.write kg:*", "effect": "deny"},
        {"principal_kind": "user", "principal_id": "", "action": "seal.create",
         "resource": "user:a1beaa25b84e", "effect": "allow"},
        {"principal_kind": "user", "principal_id": "", "action": "account.scope",
         "resource": "user:ff00ff00ff00", "effect": "allow"},
    ], names)
    assert got[0] == ["Aria", "wanted to save to your own memory", "waited 5 min"]
    assert got[1][1] == "tried to read Bob’s memory"
    assert got[2] == ["Aria", "read the community notes", "took 1.2 s"]
    assert got[3][:2] == ["You", "made a backup"]
    assert got[4][0] == "researcher (specialist)" and got[4][1].startswith("fetched example.com")
    assert got[5] == ["A mission’s setup", "wrote the rule “writer (specialist) may not write the knowledge graph”", ""]
    assert got[6][1] == "sealed your own secrets"
    assert got[7][1] == "account scope · Bob"                 # an action with no words: still no hex id


def test_the_route_names_only_the_accounts_its_rows_mention():
    from agentos import server
    rows = [{"principal_kind": "user", "principal_id": "", "resource": "memory:user@abcdef012345"}]
    assert server._audit_names(rows) == {}          # no such account: no name invented
    assert server._ACCOUNT_ID.findall("memory:user@a1beaa25b84e") == ["a1beaa25b84e"]
