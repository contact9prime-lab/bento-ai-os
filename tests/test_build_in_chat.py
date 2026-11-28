"""A build from App Studio is a running turn in its own chat ("build: <app>").

Reported with a screenshot: two apps being built, "build: 3D World" open in Chat showed
the question and nothing else, and leaving and coming back lost what had streamed. The
build's events were build_*, which only the Studio read, and on Claude Code its tool
events were relabelled as chat tool events with no chat id, so they were drawn in
whichever chat was open.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WS = (ROOT / "agentos/ui/src/js/09-websocket.js").read_text()
SERVER = (ROOT / "agentos/server.py").read_text()


def _fn(src: str, name: str) -> str:
    i = src.index(f"function {name}(")
    depth, j = 0, src.index("{", i)
    while True:
        c = src[j]
        depth += c == "{"
        depth -= c == "}"
        j += 1
        if depth == 0:
            return src[i:j]


def test_every_build_event_names_its_chat():
    body = SERVER[SERVER.index("async def _run_build"):SERVER.index("async def _run_build") + 2500]
    assert 'ev = {**ev, "conversation_id": build["cid"]}' in body
    assert 'build["cid"] = cid' in SERVER
    # the page that reconnects mid-build is told which chat it is writing into
    assert '"build_conv":' in SERVER


def test_a_cli_build_keeps_its_build_type():
    # {"type": "build_tool", **ev} let the CLI's own "tool_start" win
    assert not re.search(r'bcast\(\{"type": "build_[a-z_]+", \*\*ev\}\)', SERVER)
    for t in ("build_tool", "build_tool_end", "build_error_note", "build_engine"):
        assert f'bcast({{**ev, "type": "{t}"}})' in SERVER


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_build_events_play_into_chat_as_a_turn():
    js = "\n".join([
        "var RUNNING=new Set(), SEEN=[];",
        "function handle(ev){SEEN.push(ev);if(ev.type==='turn_start')RUNNING.add(ev.conversation_id);"
        "if(ev.type==='turn_end')RUNNING.delete(ev.conversation_id)}",
        re.search(r"var BUILD_CONV=.*?;\n", WS).group(0),
        re.search(r"var BUILD_AS_TURN=\{.*?\};\n", WS, re.S).group(0),
        _fn(WS, "buildIntoChat"), _fn(WS, "buildChatEnd"),
        "const c='conv1';",
        "buildIntoChat({type:'build_text',conversation_id:c,text:'early'});",   # never saw it start
        "buildIntoChat({type:'build_start',conversation_id:c});",
        "buildIntoChat({type:'build_text',conversation_id:c,text:'hello'});",
        "buildIntoChat({type:'build_tool',conversation_id:c,name:'Write',call_id:'x'});",
        "buildIntoChat({type:'build_tool_end',conversation_id:c,name:'Write',call_id:'x',ok:true});",
        "buildIntoChat({type:'build_status',conversation_id:c,message:'step 2'});",
        "buildIntoChat({type:'build_done',conversation_id:c,app_id:'a'});",
        "buildIntoChat({type:'build_text',text:'no chat'});",
        "console.log(JSON.stringify({seen:SEEN,conv:BUILD_CONV}));",
    ])
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True,
                                    check=True).stdout)
    assert [e["type"] for e in out["seen"]] == [
        "turn_start", "text_delta", "tool_start", "tool_end", "status", "turn_end"]
    assert all(e["build"] and e["conversation_id"] == "conv1" for e in out["seen"])
    assert out["seen"][1]["text"] == "hello"
    assert out["conv"] == ""


def test_the_chat_does_not_read_a_build_aloud():
    assert "if(ev.build){}   // a build's log is not a reply to read out" in WS
    chat = (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
    # Stop in a building chat stops the build; a message waits for it
    assert "currentConv===BUILD_CONV" in chat and "type:'build_abort'" in chat
    assert "if(chatBuildHere())return;" in chat


STUDIO = (ROOT / "agentos/ui/src/js/26-studio.js").read_text()


def test_the_studio_takes_pictures_and_sends_them_with_the_build():
    assert "STUDIO.att=imageAttach(" in STUDIO and 'id="st-pick"' in STUDIO
    assert "if(imgs.length)msg.images=imgs;" in STUDIO
    body = SERVER[SERVER.index("async def _run_build"):]
    body = body[:body.index("\nasync def ", 10)]
    assert "images = _chat_images(data)" in body
    assert 'store.add_message(cid, "user", prompt, {"images": images} if images else None)' in body
    assert "env.images = tuple(images)" in body


def test_a_studio_change_to_a_chat_built_app_carries_on_in_that_chat():
    body = SERVER[SERVER.index("async def _run_build"):]
    assert "store.app_conversations(existing[\"id\"])" in body
    # and never renames the person's chat to "build: …"
    assert 'store.touch_conversation(cid, f"build: {built' not in body
    assert "def _build_title(" in SERVER


def test_a_chat_turn_on_an_apps_conversation_shows_in_its_builder():
    assert "studioChatTurn(ev)" in WS
    fn = _fn(STUDIO, "studioChatTurn")
    assert "ev.build" in fn          # a build's own events are the Studio's already
    assert "STUDIO.convOf" in _fn(STUDIO, "studioLoadHistory")


def test_the_builders_agent_knows_its_chat():
    # without it create_app saved versions with no conversation, and the Studio could not
    # tell which chats were the app's
    i = SERVER.index("agent = Agent(bcfg, toolbox, use_model, bemit, bapprove,")
    assert "conversation_id=cid" in SERVER[i:i + 400]
