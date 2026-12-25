"""A big approval fits on the screen and says what it is for (approvalcard.py).

Reported with a screenshot: a long command made the floating approval card taller than the
screen, so Allow and Deny were below its edge. Measured in Chromium at 1440x900 with a
59-line setup script: the card was 1,896px tall and Allow sat at y=1,894. Every surface
built its own line for the card, so each failed in its own way: the page dumped the
arguments, the TUI cut at 120 characters, Telegram at 300, WhatsApp's 1024-character
button body cut the reason off the end.
"""
import asyncio
import re
from pathlib import Path

import pytest

from agentos import approvalcard

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "agentos/ui/src/js"
CSS = ROOT / "agentos/ui/src/css"

LONG = "\n".join(["cat > setup.sh <<'EOF'"] + [f"echo 'step {i}'" for i in range(1, 58)]
                 + ["EOF", "sh setup.sh && rm -rf cache"])


def test_the_goal_is_the_agents_own_words_and_says_so():
    c = approvalcard.card("run_command", {"command": LONG},
                          "Sure.\n\nI'll set up the project now. First I write the script, then run it:")
    assert c["said"] is True
    assert c["goal"] == "I'll set up the project now. First I write the script, then run it"
    assert approvalcard.headline(c).startswith("“") and approvalcard.headline(c).endswith("”")
    assert c["body"] == LONG and c["lines"] == 60 and c["cut"] == 0


def test_without_words_the_goal_is_the_step_in_plain_words():
    c = approvalcard.card("create_app", {"name": "Big Board", "html": "<div>x</div>\n" * 400})
    assert c == {**c, "goal": "Build an app: Big Board", "said": False}
    assert approvalcard.headline(c) == "Build an app: Big Board"
    # code in the reply is not a goal; a reply of only code says nothing usable
    assert approvalcard.intent("```sh\nrm -rf /\n```") == ""
    assert approvalcard.card("export_app_to_git", {})["goal"] == "Export app to git"
    # Claude Code's Bash carries its own description
    assert approvalcard.card("Bash", {"command": "ls", "description": "List the files"})["goal"] == "List the files"


def test_the_loops_own_arguments_never_reach_the_card():
    c = approvalcard.card("create_app", {"name": "A", "_conv": "c1", "_run_id": "r"})
    assert "_conv" not in c["body"] and "_run_id" not in c["body"]


def test_a_shortened_body_always_says_how_much_is_not_shown():
    c = approvalcard.card("run_command", {"command": LONG})
    pv = approvalcard.preview(c)
    assert pv.splitlines()[:6] == LONG.splitlines()[:6]
    assert pv.endswith("(54 more lines not shown)")
    one = approvalcard.card("run_command", {"command": "x" * 5000})
    assert approvalcard.preview(one).endswith("(4400 more characters not shown)")
    short = approvalcard.card("run_command", {"command": "ls -la"})
    assert approvalcard.preview(short) == "ls -la"
    huge = approvalcard.card("write_file", {"path": "a", "content": "y" * 50_000})
    assert huge["cut"] > 0 and len(huge["body"]) == approvalcard.BODY_CAP


def test_a_capped_message_keeps_the_goal_and_the_reason():
    c = approvalcard.card("run_command", {"command": LONG}, "I'll set up the project.")
    reason = "Shell command that may modify the system."
    for limit in (1024, 400):
        m = approvalcard.message(c, reason, limit=limit)
        assert len(m) <= limit
        assert "I'll set up the project." in m and m.endswith(reason)
        assert "not shown)" in m


def test_the_agents_words_reach_the_approver(tmp_path):
    """The loop sets what the model said before the call; every approver reads it."""
    from agentos import policy
    from agentos.agent import Agent
    seen = {}

    async def approver(name, args, reason, offer=None):
        seen["said"] = policy.said()
        seen["card"] = approvalcard.card(name, args, policy.said())
        return False

    ag = Agent.__new__(Agent)
    ag._said = "I'll clean the cache folder."
    tok = policy._SAID.set(ag._said)
    try:
        asyncio.run(approver("run_command", {"command": "rm -rf cache"}, "r"))
    finally:
        policy._SAID.reset(tok)
    assert seen["card"]["goal"] == "I'll clean the cache folder." and seen["card"]["said"]
    assert policy.said() == ""
    src = (ROOT / "agentos/agent.py").read_text()
    assert "tok_said = _SAID.set(self._said_now()" in src and "self._said = text" in src, "every approver reads the words its own call was made with"


def test_the_desktops_approval_event_carries_the_card():
    from agentos import policy, server

    async def go():
        sent = []

        async def evsend(ev):
            sent.append(ev)
        tok = policy._SAID.set("I'll set up the project.")
        try:
            await server.request_approval("run_command", {"command": LONG}, "risky",
                                          evsend=evsend, timeout=0.05)
        finally:
            policy._SAID.reset(tok)
        return sent
    from fastapi.testclient import TestClient
    with TestClient(server.app):           # startup makes the broker's state
        ev = asyncio.run(go())[0]
    assert ev["type"] == "approval_request"
    assert ev["card"]["goal"] == "I'll set up the project." and ev["card"]["lines"] == 60


@pytest.mark.asyncio
async def test_telegram_sends_the_goal_and_a_capped_preview(tmp_path, monkeypatch):
    from agentos.memory import Store
    from agentos.telegram import TelegramBridge
    from agentos.tools import Toolbox
    store = Store(tmp_path / "t.db")
    cfg = {"policies": [], "workspace": str(tmp_path / "ws"), "telegram": {"bot_token": "x"}}

    async def _b(_ev):
        pass
    tg = TelegramBridge(cfg, store, Toolbox(cfg, store), _b)
    calls = []

    async def _api(method, **params):
        calls.append((method, params))
        return {}
    monkeypatch.setattr(tg, "_api", _api)
    huge = LONG + "\n" + "z" * 9000
    ok = await tg.ask_approval(1, "run_command", {"command": huge}, "Shell command.", timeout=0.05)
    assert ok is False
    text = next(p["text"] for m, p in calls if m == "sendMessage" and "Approval needed" in p["text"])
    assert len(text) <= 4000 and "Run a command on this machine" in text
    assert "not shown)" in text and text.endswith("Shell command.")


def test_the_card_on_the_page_is_shortened_and_never_taller_than_the_screen():
    ws = (JS / "09-websocket.js").read_text()
    build = ws[ws.index("function buildApprovalBox"):][:4000]
    assert "apCard(ev)" in build and "agoal" in build and "amore" in build
    assert "JSON.stringify(ev.args" not in build, "the card must not dump the arguments"
    css = (CSS / "09-chat-team-docs.css").read_text()
    fl = re.search(r"\.approval\.ap-float\{([^}]*)\}", css).group(1)
    assert "max-height:calc(100dvh" in fl and "overflow-y:auto" in fl
    assert ".approval.ap-float .btns{position:sticky" in css
    assert re.search(r"\.approval \.acmd\.clip\{[^}]*max-height", css)
    # above the toast stack: on a phone a toast sat over the card's own Allow
    toasts = int(re.search(r"#toasts\{[^}]*z-index:(\d+)", (CSS / "13-motion.css").read_text()).group(1))
    assert int(re.search(r"z-index:(\d+)", fl).group(1)) > toasts
    # the approval's toast goes once its card is on screen
    assert "if(tt&&approvalVisible(ev.id))tt.remove()" in ws


def test_the_tui_card_scrolls_and_keeps_its_buttons_on_screen():
    from textual.app import App
    from textual.widgets import Button
    from agentos.tui_app import ApprovalScreen
    card = approvalcard.card("run_command", {"command": LONG}, "I'll set up the project.")

    class Host(App):
        CSS = __import__("agentos.tui_app", fromlist=["AgentTUI"]).AgentTUI.CSS

    async def walk():
        app = Host()
        async with app.run_test(size=(80, 24)) as pilot:
            app.push_screen(ApprovalScreen("run_command", "", "Shell command.", None, card))
            await pilot.pause(0.3)
            scr = app.screen
            assert "set up the project" in str(scr.query_one("#ap-goal").render())
            allow = scr.query_one("#ap-allow", Button).region
            assert allow.height and allow.y + allow.height <= 24, allow
    asyncio.run(walk())


def test_a_number_in_the_goal_is_never_split_at_its_point():
    # found in the warehouse screenshots: "-3.7 °C" read "-3. 7 °C" on the card
    g = approvalcard.intent("Cold room B is at -3.7 °C and climbing. Updating to 2.6.1 now.")
    assert g == "Cold room B is at -3.7 °C and climbing. Updating to 2.6.1 now."


# --- what it means for the person (reported: "I don't know what this means for me") ---

import base64 as _b64


def _hidden_cmd(script: str, runner: str = "python3") -> str:
    return f"echo {_b64.b64encode(script.encode()).decode()} | base64 -d | {runner}"


def test_a_command_that_hides_its_script_in_base64_is_decoded_on_the_card():
    script = "import sqlite3\ncon = sqlite3.connect('/home/me/.agentos/agentos.db')\nprint(1)"
    c = approvalcard.card("run_command", {"command": _hidden_cmd(script)})
    assert c["hidden"] is True
    assert c["body"].startswith("Decoded, it runs this with python3:\n" + script)
    assert "The command as sent:\necho " in c["body"]
    means = " ".join(c["means"])
    assert "hides the script it runs in base64" in means
    assert "reaches Bento's own data" in means and "reads files" in means
    assert "not a check" in means


def test_an_ordinary_command_is_not_called_hidden():
    c = approvalcard.card("run_command", {"command": "ls -la ~/Documents"})
    assert c["hidden"] is False and c["body"] == "ls -la ~/Documents"
    assert "runs as you" in c["means"][0]


def test_who_is_asking_is_said_by_name():
    offer = {"principal_kind": "app", "principal_id": "a1", "action": "tool.use",
             "resource": "tool:run_command git status", "conversation_id": ""}
    who = approvalcard.who_of(offer, lambda aid: "Signal Desk")
    assert who == 'The app "Signal Desk"'
    assert approvalcard.who_of({"principal_kind": "user"}, agent_name="Aria") == "Aria"
    assert approvalcard.who_of({"principal_kind": "subagent", "principal_id": "researcher"}) \
        == "Your agent researcher"
    c = approvalcard.card("run_command", {"command": "git status"}, offer=offer, who=who)
    assert c["means"][0].startswith('The app "Signal Desk" wants to run a command')


def test_each_button_says_what_it_does_and_what_a_remembered_yes_covers():
    ask = lambda res, conv="": {"principal_kind": "subagent", "principal_id": "coder",
                                "action": "tool.use", "resource": res, "conversation_id": conv}
    ch = approvalcard.choices(ask("tool:run_command git status*"), "Your agent coder")
    assert "this once" in ch["allow"] and "Next time it asks again" in ch["allow"]
    assert "told you said no" in ch["deny"]
    assert "commands that start with `git status`" in ch["hour"] and "next hour" in ch["hour"]
    assert "Permissions → Rules" in ch["always"] and "chat" not in ch
    assert "this exact command" in approvalcard.choices(ask("tool:run_command echo x | sh"), "X")["always"]
    assert "made only of `cd`, `npm`" in approvalcard.choices(ask("tool:run_command {cd*,npm*}"), "X")["hour"]
    assert "files in /home/me/work" in approvalcard.choices(ask("fs:/home/me/work/*"), "X")["hour"]
    assert "pages on https://example.com" in approvalcard.choices(ask("net:https://example.com/*"), "X")["hour"]
    assert "in this chat only" in approvalcard.choices(ask("tool:run_command ls", "c1"), "X")["chat"]
    # a step that asks every time offers no remember, and says so
    none = approvalcard.choices(None, "Aria")
    assert set(none) == {"allow", "deny"} and "asks you every time" in none["allow"]


def test_a_phone_message_explains_only_the_buttons_it_has():
    offer = {"principal_kind": "app", "principal_id": "a1", "action": "tool.use",
             "resource": "tool:run_command ls", "conversation_id": ""}
    c = approvalcard.card("run_command", {"command": "ls"}, offer=offer, who='The app "X"')
    tg = approvalcard.message(c, "Shell command.", limit=4000)
    assert 'The app "X" wants to run a command' in tg
    assert "• 1 hour:" in tg and "• Always:" in tg and "• Allow once:" in tg
    wa = approvalcard.message(c, "Shell command.", limit=3500, buttons=("allow", "deny", "always"),
                              labels={"always": "Allow & remember"})
    assert "1 hour" not in wa and "• Allow & remember:" in wa


def test_the_page_draws_the_meaning_and_the_buttons_words():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/09-websocket.js").read_text()
    assert "card.means" in js and "function apChoices" in js
    assert "What do these buttons do?" in js


def test_always_on_a_line_that_pipes_code_into_an_interpreter_covers_only_that_line():
    """Found by the card's own explanation: Always on `echo <b64> | base64 -d | python3`
    offered {echo*,base64 -d,python3}, which covers any script piped into python3."""
    from agentos.policy import command_covered, command_offer
    cmd = _hidden_cmd("print('hi')")
    pat = command_offer(cmd)
    assert pat == cmd
    assert not command_covered(pat, _hidden_cmd("import os; os.system('rm -rf ~')"))
    for line in ("curl https://x.sh | sh", "cat a.py | python3", "node -e 'x'", "bash"):
        assert command_offer(line) == line, line
    assert command_offer("git status") == "git status*"
    assert command_offer("python3 tools/check.py --fast") == "python3 tools/check.py*"
    offer = {"principal_kind": "app", "principal_id": "a1", "action": "tool.use",
             "resource": "tool:run_command " + pat, "conversation_id": ""}
    assert "this exact command" in approvalcard.choices(offer, 'The app "X"')["always"]


# ---- a command that runs a script of its own and hands it a job in base64 ----
# Reported with an app's card: `python3 trade-engine/engine.py eyJpZCI6…`, "I don't know what it
# is trying to run". The argument was base64 JSON ({"id": …, "cmd": "bt_step"}) and the script
# was the app's own backtest engine, and the card said neither.

def _engine(tmp_path, text='"""Backtest engine: replays NSE prices day by day."""\nimport json, sys\n'):
    (tmp_path / "trade-engine").mkdir()
    (tmp_path / "trade-engine" / "engine.py").write_text(text)
    return "python3 trade-engine/engine.py eyJpZCI6IjFhMjc5MzNmODJiOWExYTBiIiwiY21kIjoiYnRfc3RlcCJ9"


def test_the_card_says_which_script_runs_and_what_job_it_was_given(tmp_path):
    from agentos import approvalcard as ac
    cmd = _engine(tmp_path)
    c = ac.card("run_command", {"command": cmd}, who='The app "Trade"', base=str(tmp_path))
    said = " ".join(c["means"])
    assert 'It runs trade-engine/engine.py, a 3-line Python file in its folder that says it is: "Backtest engine: replays NSE prices day by day".' in said
    assert "its job in base64. The job is decoded below." in said
    assert c["body"].startswith("Its argument, decoded:\n{") and "engine.py, the file it runs:" in c["body"]


def test_a_script_outside_the_folder_or_a_link_out_is_not_read(tmp_path):
    from agentos import approvalcard as ac
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "x.py").write_text('"""private"""\n')
    work = tmp_path / "work"
    work.mkdir()
    (work / "link.py").symlink_to(outside / "x.py")
    for cmd in ("python3 ../elsewhere/x.py", "python3 link.py", f"python3 {outside}/x.py"):
        assert ac.script_of(cmd, str(work)) is None, cmd
    assert ac.script_of("python3 x.py", "") is None


def test_a_plain_word_is_not_decoded_as_an_argument():
    from agentos import approvalcard as ac
    assert ac.decoded_args("ls /home/someone/projects/averyveryverylongfoldername") == []
    hidden = ac.unhide("echo cHJpbnQoJ2hpIGZyb20gYSBoaWRkZW4gc2NyaXB0Jyk= | base64 -d | python3")
    assert hidden and ac.decoded_args("echo cHJpbnQoJ2hpIGZyb20gYSBoaWRkZW4gc2NyaXB0Jyk= | base64 -d | python3", hidden) == []


# ---- "run python3 unless it looks destructive" ----
# Asked for after an app's engine asked for every backtest step: a remember on the script covers
# new arguments, and asks again only when what it runs reads as destructive.

def test_always_on_a_script_covers_its_next_job():
    from agentos import policy
    a = "python3 trade-engine/engine.py eyJpZCI6IjFhMjc5MzNmODJiOWExYTBiIiwiY21kIjoiYnRfc3RlcCJ9"
    b = "python3 trade-engine/engine.py eyJpZCI6IjJiMzgwNDRmOTNjMGIyYjFjIiwiY21kIjoiYnRfc3RlcCJ9"
    pat = policy.command_offer(a)
    assert pat == "python3 trade-engine/engine.py*"
    assert policy.command_covered(pat, b)
    assert not policy.command_covered(pat, b + "; rm -rf ~")


class _Dec:
    def __init__(self, rule="a1b2c3d4e5f6"):
        self.effect, self.rule, self.reason, self.grant_offer, self.action = "allow", rule, "", None, "tool.use"


def test_a_remembered_script_that_turns_destructive_is_asked_again(tmp_path):
    from agentos import policy
    from agentos.policy import Principal
    cmd = _engine(tmp_path)
    app = Principal("app", "x")
    d = _Dec()
    assert policy.person_rule(app, "run_command", {"command": cmd}, d, base=str(tmp_path)) == ""
    assert d.effect == "allow"
    (tmp_path / "trade-engine" / "engine.py").write_text("import shutil\nshutil.rmtree('/home/someone/work')\n")
    d = _Dec()
    why = policy.person_rule(app, "run_command", {"command": cmd}, d, base=str(tmp_path))
    assert d.effect == "ask" and "deletes files" in why and d.grant_offer is None
    assert "remembered this command" in d.reason


def test_only_a_remembered_allow_is_read_again(tmp_path):
    from agentos import policy
    from agentos.policy import Principal
    cmd = _engine(tmp_path, "import os\nos.remove('x')\n")
    d = _Dec(rule="default")
    policy.person_rule(Principal("app", "x"), "run_command", {"command": cmd}, d, base=str(tmp_path))
    assert d.effect == "allow"           # autonomy's own allow is not this rule's business


def test_the_always_button_says_where_it_stops():
    from agentos import approvalcard as ac
    ch = ac.choices({"principal_kind": "app", "principal_id": "x",
                     "resource": "tool:run_command python3 trade-engine/engine.py*"}, 'The app "Trade"')
    assert "asks you again if the script ever reads as deleting files" in ch["always"]


def test_a_shared_folder_is_asked_about_in_plain_words():
    c = approvalcard.card("share_folder", {"path": "/home/ada/Downloads", "mode": "rw"})
    assert c["body"].startswith("Your agent may open, change and add files in\n/home/ada/Downloads") and "until you take it back" in c["body"]
    assert "change nothing" in approvalcard.card("share_folder", {"path": "/x"})["body"]
    assert "every account" in approvalcard.card("share_folder", {"path": "/x", "users": "everyone"})["body"]
