"""The World reads over a dark room, and listening leaves the screen to you.

Reported with two screenshots. The Night Kitchen at night: "Good afternoon" in Porcelain's
dark ink on a dark room, glass suggestions and Brief line the room showed through, the lead's
question over the end of the bar, and two names on top of each other in a row of people.
And voice: "it takes the whole screen, I should be able to have the recording along with
other things too, like play games". Measured live by packaging/dev/look-fixes/run.py.
"""
from pathlib import Path

SRC = Path(__file__).parent.parent / "agentos" / "ui" / "src"


def test_the_worlds_words_are_light_whatever_the_theme():
    css = (SRC / "css" / "25-world.css").read_text()
    assert "body.imm-world .hm-hi{color:#fff;" in css
    assert "body.imm-world .hm-chip,body.imm-world .hm-link{color:#fff;background:rgba(12,14,26,.66)" in css
    assert "body.imm-world .hm-now{padding:6px 14px;border-radius:999px;color:#fff" in css
    # the bar is solid, and keeps clear of the chip on the left and the question on the right
    assert "#omnibar{background:color-mix(in srgb,var(--bg2) 95%,transparent)" in css
    assert "#omnibar{width:min(720px,calc(100vw - 760px))}" in css
    assert ".hm-chips{max-width:min(760px,calc(100vw - 760px))}" in css


def test_world_names_are_placed_by_their_real_boxes_and_never_under_the_dock():
    js = (SRC / "js" / "01e-world.js").read_text()
    assert "worldTagsApart(placed)" in js and "function worldTagsApart(" in js
    body = js[js.index("function worldTagsApart("):]
    body = body[:body.index("\n}\n")]
    assert "getBoundingClientRect" in body                      # the real box, not the feet
    assert "getElementById('dock')" in body                     # the dock is a box no name sits under
    assert "steps=[0,-line,-2*line,-3*line]" in body           # up, never down into the dock
    css = (SRC / "css" / "25-world.css").read_text()
    assert ".wd-tag .wd-name,.wd-tag .wd-dept{translate:0 var(--nl,0px)}" in css


def test_listening_is_a_corner_panel_with_the_full_screen_one_tap_away():
    core = (SRC / "js" / "00-core.js").read_text()
    init = (SRC / "js" / "30-init.js").read_text()
    shell = (SRC / "shell.html").read_text()
    css = (SRC / "css" / "11-jarvis.css").read_text()
    assert 'id="j-size"' in shell and "$('#j-size').onclick" in init
    assert "function jarvisFit()" in core and "jarvisFit();" in core
    assert "localStorage.getItem('jarvis.big')" in core           # remembered per browser
    assert "ov.classList.toggle('compact',!big)" in core
    # no scrim and no blur in the corner: the rest of the screen is yours
    compact = css[css.index("#jarvis-ov.compact{"):]
    compact = compact[:compact.index("}")]
    assert "backdrop-filter:none" in compact and "inset:auto" in compact
    assert "z-index:1000003" in compact                         # over the prompt bar's suggestions
    # the full screen is dark in every theme, so its words are light
    assert "#jarvis-ov:not(.compact) #j-status{color:#8ff3df}" in css
