"""The registry from App Studio's right-click and from the chat, and Bento's own terms
beside every publisher's disclaimer (asked for as "the disclaimers of any piece should not
be taking bento's disclaimer out" and "registry should be available in the App Studio in the
right click and in the Chat")."""

import asyncio
import json
from pathlib import Path

from agentos import apppublish, registryhub as hub

SRC = Path(__file__).resolve().parent.parent / "agentos" / "ui" / "src" / "js"


def test_a_disclaimer_cannot_put_a_duty_on_bento():
    assert not apppublish.takes_bento_out(apppublish.DEFAULT_DISCLAIMER)
    assert not apppublish.takes_bento_out(apppublish.BENTO_CLAUSE)
    assert not apppublish.takes_bento_out("Neither the publisher nor Bento is liable.")
    assert not apppublish.takes_bento_out("Provided as is. Use it at your own risk.")
    for bad in ("Bento is fully liable for any loss.", "Bento Box AI warrants this app works.",
                "Use at your own risk. Bento takes full responsibility."):
        assert apppublish.takes_bento_out(bad), bad


def test_every_report_carries_bentos_terms_and_refuses_a_disclaimer_that_removes_them():
    pkg = {"format": hub.KINDS["skill"], "name": "x", "description": "", "content": "hello"}
    rep = hub.report("skill", hub.text_of(pkg), pkg)
    assert rep["bento_terms"] == apppublish.BENTO_CLAUSE and rep["ok"]
    bad = {**pkg, "disclaimer": "Bento is liable for anything this does."}
    rep = hub.report("skill", hub.text_of(bad), bad)
    assert not rep["ok"] and any("Bento's own terms" in b["what"] for b in rep["blocking"])


def test_the_manifest_keeps_bentos_terms_beside_the_publishers_words(tmp_path):
    apppublish.put_doc(tmp_path, "a1", "disclaimer", "My own words only.")
    got = apppublish.manifest_docs(tmp_path, "a1", "Thing")
    assert got["disclaimer"] == "My own words only."
    assert got["bento_terms"] == apppublish.BENTO_CLAUSE


class _Store:
    def list_apps(self):
        return [{"id": "abc123", "name": "Stock Watch"}, {"id": "zz", "name": "Notes"}]

    def get_skill(self, n):
        return {"name": n} if n == "pdf" else None


def _toolbox(sent):
    from agentos.tools import Toolbox
    tb = Toolbox.__new__(Toolbox)
    tb.store, tb.cfg = _Store(), {"mcp_servers": {}}

    async def b(ev):
        sent.append(ev)
    tb.broadcast, tb.broadcast_user = b, None
    return tb


def test_the_chat_opens_the_publish_card_and_never_publishes():
    sent = []
    tb = _toolbox(sent)
    out = asyncio.run(tb.open_registry("publish", "app", "stock watch"))
    assert sent == [{"type": "registry_open", "mode": "publish", "kind": "app", "item": "abc123"}]
    assert "Nothing has been sent" in out
    assert asyncio.run(tb.open_registry("publish", "app", "nope")).startswith("[error]")
    assert asyncio.run(tb.open_registry("publish", "skill", "missing")).startswith("[error]")
    sent.clear()
    asyncio.run(tb.open_registry("browse", "", "", "pdf; drop"))
    assert sent[0]["mode"] == "browse" and sent[0]["q"] == "pdf  drop"


def test_open_registry_is_safe_on_the_team_door_and_has_no_publish_power():
    from agentos import executors, tools
    assert "open_registry" in tools.SAFE_TOOLS and "open_registry" in executors.DOOR_TOOLS
    src = Path(tools.__file__).read_text()
    body = src[src.index("async def open_registry"):src.index("async def usage_report")]
    assert "hub.publish" not in body and "fetch(" not in body


def test_right_click_offers_the_registry_where_apps_are():
    studio = (SRC / "26-studio.js").read_text()
    assert 'oncontextmenu="studioCtx(event' in studio and studio.count("studioCtx(event") >= 2
    assert "Publish to the Bento Registry" in (SRC / "05-apps-registry.js").read_text()
    assert "Publish to the Bento Registry" in (SRC / "06a-deck.js").read_text()
    assert "Publish to the Bento Registry" in (SRC / "06-icon-layout.js").read_text()
    assert "case 'registry_open'" in (SRC / "09-websocket.js").read_text()
