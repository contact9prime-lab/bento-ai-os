"""An app is good on a phone and in a window: the kit, the check that opens it on both, and where the check sits (appfit.py)."""
import asyncio
import re
from pathlib import Path

import pytest

from agentos import appcheck, appfit, cdpbrowser, server

ROOT = Path(__file__).resolve().parents[1]


def _page(body, css=""):
    return server._compose_app_page(f"<!doctype html><html><head><title>T</title><style>{css}</style></head><body>{body}</body></html>",
                                    server.APP_RUNTIME % ("0" * 12, "look", "desktop", "m"))


def test_what_was_seen_becomes_the_checks_own_findings():
    fine = {"over": 0, "wide": [], "small": [], "nsmall": 0, "zoom": 0, "words": 40}
    assert appfit.problems({"phone": fine, "desk": fine}) == [] and appfit.words({"phone": fine, "desk": fine}) == "It fits a phone and a desktop window."
    bad = {**fine, "over": 210, "wide": [[210, 'table "Day Share"']], "small": [[24, 'button "x"']]}
    got = {i.rule: i for i in appfit.problems({"phone": bad, "desk": fine})}
    assert got["phone-too-wide"].severity == appcheck.BROKEN and "210 px" in got["phone-too-wide"].message and 'table "Day Share"' in got["phone-too-wide"].message
    assert got["phone-small"].severity == appcheck.CONTRACT and "24 px" in got["phone-small"].message
    assert [i.rule for i in appfit.problems({"phone": {**fine, "words": 0}, "desk": fine})] == ["phone-empty"]
    assert appfit.problems({}) == [] and appfit.words({}) == "", "nothing here could look: nothing is claimed"


def test_every_door_an_app_is_built_through_tries_it_on_both():
    src, tools = (ROOT / "agentos/server.py").read_text(), (ROOT / "agentos/tools.py").read_text()
    chat = src[src.index("async def _chat_app_fix("):][:3000]
    assert "_app_fit(rep, html)" in chat
    assert src.count("_app_fit(") >= 4 and "_app_fit(rep, html)" in tools
    for words in ("A PHONE AND A DESKTOP, ALWAYS", "@media (max-width:640px)", "appSurface.phone"):
        assert words in server.APP_BRIEF and words in server.BUILDER_PERSONA


def test_the_kit_never_touches_the_widget_tile():
    css = server.APP_UI_CSS
    block = css[css.index("/* ---- on a phone"):css.index("@keyframes aospin")]
    block = block[block.index("{") + 1:block.rindex("}")]
    rules = [r for r in re.findall(r"([^{}]+)\{[^{}]*\}", block)]
    assert len(rules) > 10 and all('data-surface="desktop"' in r for r in rules)
    assert 'name="viewport"' in server._compose_app_page("<!doctype html><html><head></head><body>x</body></html>", "")
    assert server._compose_app_page('<!doctype html><html><head><meta name="viewport" content="width=device-width"></head></html>', "").count("viewport") == 1


def test_the_studio_shows_the_phone():
    js = (ROOT / "agentos/ui/src/js/26-studio.js").read_text()
    assert "['desktop','Window'],['phone','Phone'],['widget','Widget']" in js and "function studioPhoneFit()" in js


@pytest.mark.skipif(not cdpbrowser.binary(None), reason="no browser here")
def test_two_real_pages_in_a_real_browser(monkeypatch):
    monkeypatch.delenv(appfit.SKIP_ENV, raising=False)
    ok = _page('<div class="desktop-only"><h1>Spending</h1><div class="card"><div class="row"><input aria-label="Amount"><button class="sm">Add</button></div>'
               '<table><tr>' + "<td>column with words</td>" * 9 + "</tr></table></div></div>")
    wide = _page('<div class="desktop-only"><h1>Trades and what each one made</h1><div class="grid">' + "<div>share</div>" * 6 + '</div><button id="ex" onclick="document.querySelector(\'h1\').textContent=\'filled\'">Try it with an example</button></div>',
                 ".grid{display:grid;grid-template-columns:repeat(6,120px)}")
    a, b = asyncio.run(_both(ok, wide))
    if not a or not b:
        pytest.skip("the browser didn't start in time")
    assert appfit.problems(a) == [], appfit.words(a)
    assert [i.rule for i in appfit.problems(b)] == ["phone-too-wide"] and "div" in appfit.words(b)


async def _both(ok, wide):
    return await appfit.look(ok), await appfit.look(wide)
