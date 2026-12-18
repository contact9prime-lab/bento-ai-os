"""Sign in in a normal window: Google refuses a sign-in in the shared browser, because it is run by
Bento over a debugging pipe and says so. The way round is an ordinary window on this computer's
screen with the same profile and nothing driving it (cdpbrowser.open_plain). These pin that the
window really is ordinary, that it opens only on this computer, and that the shared browser waits
while it is open."""
import asyncio
import re
from pathlib import Path

import pytest

from agentos import cdpbrowser

ROOT = Path(__file__).resolve().parents[1]


def test_the_window_is_chromium_as_a_person_runs_it():
    argv = cdpbrowser.plain_argv("/usr/bin/chromium", Path("/home/ada/.agentos/browser/profile"),
                                 "https://suno.com")
    joined = " ".join(argv)
    # nothing that lets a program drive it, and nothing that makes it headless
    for flag in ("--remote-debugging", "--headless", "--enable-automation", "--mute-audio"):
        assert flag not in joined, flag
    assert "--user-data-dir=/home/ada/.agentos/browser/profile" in argv    # the shared browser's sign-ins
    assert argv[-1] == "https://suno.com"


def test_the_window_gets_none_of_bentos_settings_and_finds_the_desktop(monkeypatch, tmp_path):
    from agentos import screen
    sock = tmp_path / "wayland-1"
    sock.write_text("")
    monkeypatch.setattr(screen, "_wayland", lambda: str(sock))
    env = cdpbrowser.plain_env({"PATH": "/usr/bin", "AGENTOS_HOME": "/x", "BENTO_NET_TAG": "y"})
    assert "AGENTOS_HOME" not in env and "BENTO_NET_TAG" not in env
    assert env["WAYLAND_DISPLAY"] == "wayland-1" and env["XDG_RUNTIME_DIR"] == str(tmp_path)
    # a long temp folder: Chromium's own socket would not fit and it would stop at once
    assert cdpbrowser.plain_env({"TMPDIR": "/tmp/" + "x" * 80})["TMPDIR"] == "/tmp"
    assert cdpbrowser.plain_env({"TMPDIR": "/tmp/short"})["TMPDIR"] == "/tmp/short"


def test_no_screen_is_said(monkeypatch):
    from agentos import screen
    monkeypatch.setattr(cdpbrowser, "status", lambda cfg=None: {"ok": True, "binary": "/usr/bin/chromium"})
    monkeypatch.setattr(screen, "_wayland", lambda: "")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr(cdpbrowser.sys, "platform", "linux")
    assert "no screen" in cdpbrowser.plain_problem({})
    monkeypatch.setenv("DISPLAY", ":0")
    assert cdpbrowser.plain_problem({}) == ""


def test_the_shared_browser_waits_while_the_window_is_open(tmp_path, monkeypatch):
    class Proc:
        returncode = None
    cdpbrowser._PLAIN["ada"] = {"proc": Proc(), "site": "suno.com", "since": 0, "browser": None}
    try:
        b = cdpbrowser.Browser("ada", {}, tmp_path)
        with pytest.raises(cdpbrowser.CDPError) as e:
            asyncio.run(b.start())
        assert "suno.com" in str(e.value) and "Close it" in str(e.value)
        assert cdpbrowser.plain_open("ada")["site"] == "suno.com"
        assert cdpbrowser.plain_open("bo") is None          # somebody else's window is theirs
    finally:
        cdpbrowser._PLAIN.pop("ada", None)


def test_a_second_window_is_refused(tmp_path, monkeypatch):
    class Proc:
        returncode = None
    monkeypatch.setattr(cdpbrowser, "plain_problem", lambda cfg=None: "")
    cdpbrowser._PLAIN["ada"] = {"proc": Proc(), "site": "suno.com", "since": 0, "browser": None}
    try:
        with pytest.raises(cdpbrowser.CDPError, match="already open"):
            asyncio.run(cdpbrowser.open_plain("ada", {}, tmp_path, "udio.com"))
    finally:
        cdpbrowser._PLAIN.pop("ada", None)


def test_the_window_opens_only_from_this_computer(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    monkeypatch.setattr(server, "_at_machine", lambda request: False)
    called = []
    monkeypatch.setattr(cdpbrowser, "open_plain", lambda *a, **k: called.append(a))
    with TestClient(server.app) as c:
        r = c.post("/api/sites/signin-window", json={"site": "suno.com"})
        assert r.status_code == 403 and "this computer" in r.json()["error"]
        w = c.get("/api/sites").json()["window"]
        assert w["can"] is False and w["why"]
    assert not called


def test_the_window_opened_is_a_ledger_row(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    monkeypatch.setattr(server, "_at_machine", lambda request: True)

    async def fake(uid, cfg, home, site, on_done=None):
        return {"site": "suno.com", "pid": 1}
    monkeypatch.setattr(cdpbrowser, "open_plain", fake)
    with TestClient(server.app) as c:
        r = c.post("/api/sites/signin-window", json={"site": "suno.com"})
        assert r.status_code == 200 and r.json()["site"] == "suno.com"
    rows = server.state["store"].db.execute(
        "SELECT reason FROM audit WHERE action='browser.signin' ORDER BY id DESC LIMIT 1").fetchall()
    assert rows and "normal window" in rows[0][0]


def test_the_web_window_offers_it_when_google_refuses():
    js = (ROOT / "agentos/ui/src/js/11n-sites.js").read_text()
    streams = (ROOT / "agentos/ui/src/js/04f-streams.js").read_text()
    assert "sitesSignInWindow(g)" in streams and "sitesFromGoogle" in streams
    # the banner is drawn with text nodes: the site comes from a page's address
    gate = streams[streams.index("bw-gate"):streams.index("rcdPaint(w,m)")]
    assert "innerHTML" not in gate
    body = js[js.index("function sitesFromGoogle"):]
    assert "accounts.google.com" in body and "app_domain" in body


def test_the_terminal_has_it():
    src = (ROOT / "agentos/__main__.py").read_text()
    assert re.search(r'p_sites\.add_argument\("--window"', src)
    assert '"signin-window"' in src
