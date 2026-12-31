"""An X-ray and a story open beside the chat they were pressed in, and in the Stage where there is no room (24lb-stagebeside.js)."""
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "agentos" / "ui" / "src" / "js"


def src(name):
    return (JS / name).read_text()


def test_there_is_one_stage_wherever_it_stands():
    s = src("24l-stage.js")
    assert "function stageBody(){if(typeof stageIsBeside==='function'&&stageIsBeside())return SBESIDE.el;const w=typeof WM!=='undefined'" in s, "every repaint asks one function where the Stage is"
    assert "if(stageIsBeside())stageBesideClose(true)" in s.split("async function renderStage")[1][:400], "its window opening brings it along"
    assert "if(stageIsBeside())return false" in src("24w-stagechat.js"), "no second chat beside the chat"


def test_the_buttons_in_a_chat_say_where_they_were_pressed():
    assert "stageXray(q,label,b)" in src("24v-blueprint.js") and "stageOpen(cid,answer_to,0,b)" in src("24l-stage.js")


def test_a_phone_and_a_narrow_window_get_the_stage_itself():
    room = src("24lb-stagebeside.js").split("function stageBesideRoom")[1].split("\n}")[0]
    assert "CHAT_PREVIEW_MIN" in room and "dev-mobile" in room and "'phone'" in room
    x = src("24v-blueprint.js").split("async function stageXray")[1].split("\n}")[0]
    assert "stageBeside(from))return stagePaint()" in x and "openApp('stage')" in x


def test_another_chat_or_a_file_takes_its_place():
    assert "SBESIDE.cid!==cid)stageBesideClose()" in src("10-chat.js") and "stageIsBeside())stageBesideClose()" in src("10i-chatmore.js")
