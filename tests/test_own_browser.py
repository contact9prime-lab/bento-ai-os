"""Bento's own browser (agentos/ownbrowser.py): fetched on a yes, kept in Bento's folder, used
ahead of what the machine has.

Asked for as "we would need chromium inside the bento". These run against a stand-in for
Google's two hosts (packaging/dev/own-browser/standin.py): the real download is not reachable
from a build machine, and nothing here is a browser."""
import importlib.util
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

from agentos import cdpbrowser
from agentos import ownbrowser as own

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "agentos" / "ui" / "src"

pytestmark = pytest.mark.skipif(not sys.platform.startswith(("linux", "darwin")), reason="POSIX only")


def _standin(what="ok", url_override=""):
    spec = importlib.util.spec_from_file_location("ownb_standin", ROOT / "packaging" / "dev" / "own-browser" / "standin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    srv, handler = mod.make(0, what, url_override)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, handler, mod


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A folder for the browser, a stand-in to fetch from, and a machine that has a build."""
    monkeypatch.setenv("AGENTOS_BROWSER_DIR", str(tmp_path / "browser"))
    monkeypatch.setenv("AGENTOS_BROWSER_HOSTS", "127.0.0.1")
    monkeypatch.delenv("AGENTOS_CHROMIUM", raising=False)
    monkeypatch.setattr(own, "platform_key", lambda: ("linux64", ""))
    monkeypatch.setattr(own, "missing_libs", lambda exe: [])
    made = []

    def start(what="ok", url_override=""):
        srv, handler, mod = _standin(what, url_override)
        made.append(srv)
        monkeypatch.setenv("AGENTOS_BROWSER_INDEX", f"http://127.0.0.1:{srv.server_address[1]}/list.json")
        return handler, mod
    yield start, tmp_path / "browser"
    for s in made:
        s.shutdown()


def test_it_is_fetched_tried_and_then_used_ahead_of_the_machines_own(place, monkeypatch):
    start, folder = place
    handler, mod = start()
    assert own.installed() is None and own.binary() == ""
    seen = []
    res = own.install(progress=lambda got, total: seen.append((got, total)))
    assert res["ok"] and res["version"] == mod.VERSION and "its own browser" in res["words"]
    assert seen and seen[-1][0] == seen[-1][1] > 0
    exe = Path(res["path"])
    assert exe.is_file() and os.access(exe, os.X_OK) and folder in exe.parents
    assert not (folder / "download.part").exists() and not list(folder.glob("*.new"))
    # every part of Bento that wants a browser asks cdpbrowser.binary: its own comes first
    monkeypatch.setattr(cdpbrowser.shutil, "which", lambda name: "/usr/bin/" + name)
    assert cdpbrowser.binary({}) == str(exe)
    assert cdpbrowser.status({})["ok"]
    # but a browser somebody named still wins
    assert cdpbrowser.binary({"browser": {"binary": "/bin/sh"}}) == "/bin/sh"
    # asked again, the newest is not fetched twice
    n = len(handler.hits)
    again = own.install()
    assert again["ok"] and "already" in again["words"]
    assert len([h for h in handler.hits[n:] if h.endswith(".zip")]) == 0


def test_with_no_browser_the_sentence_offers_bentos_own(place, monkeypatch):
    start, _ = place
    start()
    monkeypatch.setattr(cdpbrowser.shutil, "which", lambda name: None)
    monkeypatch.setattr(cdpbrowser, "MAC_APPS", ())
    st = cdpbrowser.status({})
    assert not st["ok"] and st["install"] == "bento-browser" and "fetch its own" in st["why"]
    s = own.status(system="")
    assert s["using"] == "none" and s["can_install"] and "Bento can fetch its own" in s["line"]
    assert "Google" in s["source"] and "BSD" in s["licence"]


def test_a_build_that_will_not_start_changes_nothing(place):
    start, folder = place
    start("ok")
    first = own.install()
    start("broken")
    with pytest.raises(ValueError) as e:
        own.install(force=True)
    assert "would not start" in str(e.value) and "nothing was changed" in str(e.value)
    # the one that worked is still there and still the one Bento uses
    got = own.installed()
    assert got and got["path"] == first["path"] and own._runs(got["path"])[0]
    assert not list(folder.glob("*.new"))


@pytest.mark.parametrize("what,words", [("slip", "outside its own folder"), ("link", "leads outside"),
                                        ("notzip", "not a whole archive")])
def test_an_archive_that_reaches_outside_its_folder_is_refused(place, what, words):
    start, folder = place
    start(what)
    with pytest.raises(ValueError) as e:
        own.install()
    assert words in str(e.value)
    assert own.installed() is None
    assert not (folder.parent / "outside.txt").exists()
    assert not any(p.is_symlink() for p in folder.rglob("*"))


def test_an_address_off_the_two_hosts_is_never_fetched(place, monkeypatch):
    start, _ = place
    handler, _mod = start(url_override="https://downloads.example/chrome.zip")
    with pytest.raises(ValueError) as e:
        own.install()
    assert "isn't right" in str(e.value)
    assert not [h for h in handler.hits if h.endswith(".zip")]
    with pytest.raises(ValueError):
        own._fetch("https://downloads.example/x.zip")
    with pytest.raises(ValueError):
        own._fetch("http://storage.googleapis.com/x.zip")          # never plain http to a real host
    monkeypatch.delenv("AGENTOS_BROWSER_HOSTS")
    with pytest.raises(ValueError):
        own._fetch("http://127.0.0.1:9/x.zip")                      # the stand-in's door is the test's only


def test_missing_libraries_are_named_with_the_command_that_brings_them(place, monkeypatch):
    start, _ = place
    start()
    monkeypatch.setattr(own, "missing_libs", lambda exe: ["libnss3.so", "libasound.so.2", "libmystery.so.9"])
    res = own.install()
    assert not res["ok"] and "libnss3.so" in res["words"] and "sudo apt-get install -y" in res["words"]
    assert own.binary() == ""                              # here, and not used until it can start
    assert not cdpbrowser.binary({}) == res["path"]
    s = own.status(system="")
    assert "can't start" in s["line"]
    monkeypatch.setattr(own, "missing_libs", lambda exe: [])
    got = own.recheck()
    assert got and not got["missing"] and own.binary()


def test_package_names_follow_the_release():
    old = own.deps({"ID": "debian", "VERSION_ID": "12"})
    new = own.deps({"ID": "ubuntu", "VERSION_ID": "24.04"})
    assert "libasound2" in old and "libasound2t64" not in old
    assert "libasound2t64" in new and "libasound2" not in new and "libnss3" in new
    assert own.packages_for(["libasound.so.2", "libnss3.so"], {"ID": "debian", "VERSION_ID": "13"}) == ["libasound2t64", "libnss3"]
    assert own.deps({"ID": "linuxmint", "ID_LIKE": "ubuntu debian", "VERSION_ID": "22"}) == old


def test_it_says_when_it_is_old(place):
    start, folder = place
    start()
    own.install()
    cur = json.loads((folder / "current.json").read_text())
    cur["at"] = time.time() - (own.STALE_DAYS + 3) * 86400
    (folder / "current.json").write_text(json.dumps(cur))
    s = own.status()
    assert s["stale"] and "update is due" in s["line"]


def test_a_pi_and_windows_are_told_what_to_do_instead(monkeypatch):
    monkeypatch.setattr(own.sys, "platform", "linux")
    monkeypatch.setattr(own.platform, "machine", lambda: "aarch64")
    key, why = own.platform_key()
    assert key == "" and "sudo apt install chromium" in why
    monkeypatch.setattr(own.platform, "machine", lambda: "x86_64")
    assert own.platform_key() == ("linux64", "")
    monkeypatch.setattr(own.sys, "platform", "darwin")
    monkeypatch.setattr(own.platform, "machine", lambda: "arm64")
    assert own.platform_key() == ("mac-arm64", "")


def test_removing_it_leaves_nothing_and_bento_goes_back_to_the_machines(place):
    start, folder = place
    start()
    own.install()
    assert own.remove() and own.installed() is None and not any(folder.iterdir())


def test_it_lives_outside_bentos_home_so_no_backup_carries_it(monkeypatch, tmp_path):
    monkeypatch.delenv("AGENTOS_BROWSER_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path / "home"))
    assert own.home() == tmp_path / "data" / "bento" / "browser"
    assert tmp_path / "home" not in own.home().parents


def test_the_routes_are_the_machines_and_no_agent_tool_reaches_it():
    from agentos import machineroutes
    from agentos import tools
    pats = [p for methods, p in machineroutes.MACHINE_ONLY if "POST" in methods or "DELETE" in methods]
    assert "/api/browser/own" in pats and "/api/browser/own/*" in pats
    assert not [t["name"] for t in tools.TOOL_SCHEMAS if "own_browser" in t["name"] or t["name"].startswith("browser_install")]
    src = (ROOT / "agentos" / "tools.py").read_text()
    assert "ownbrowser" not in src


def test_the_module_stays_free_of_the_server_and_of_third_party_code():
    src = (ROOT / "agentos" / "ownbrowser.py").read_text()
    for bad in ("import httpx", "import asyncio", "from . import", "from .", "fastapi"):
        assert bad not in src, bad


def test_the_card_is_drawn_with_text_nodes_and_is_in_both_places():
    js = (SRC / "js" / "04i-ownbrowser.js").read_text()
    assert "innerHTML" not in js and "replaceChildren" in js
    assert "ownb-box" in (SRC / "js" / "21-skills-web-native-models.js").read_text()
    st = (SRC / "js" / "11-settings.js").read_text()
    assert "Bento’s browser" in st and "ownb-box" in st
    assert "['Browser','Bento’s browser']" in (SRC / "js" / "11l-setsubs.js").read_text()
    assert "case 'browser_own': ownbEvent(ev)" in (SRC / "js" / "09-websocket.js").read_text()


def test_the_installer_gets_it_by_default_and_names_its_step():
    """Chromium ships with Bento (the owner's call): the install fetches it as one of its
    steps, with a flag to leave it out, and never for a Zero."""
    sh = (ROOT / "install.sh").read_text()
    block = sh[sh.index("# A browser for Bento (ownbrowser.py)"):sh.index("# 4. install the launcher")]
    assert "bento browser install --yes" in block and "ask " not in block and "ask_deliberate" not in block
    assert '[ -z "$NO_BROWSER" ] && [ -z "$ZERO" ]' in block
    assert "--no-browser) NO_BROWSER=1" in sh and "#   --no-browser" in sh
    from agentos import remoteinstall
    assert remoteinstall.stage_of("▲ getting Bento a browser of its own") == "setup"


def test_the_image_is_built_with_it_and_proves_it_starts():
    df = (ROOT / "Dockerfile").read_text()
    assert "ARG BROWSER=1" in df and 'if [ "$BROWSER" = "1" ]' in df
    assert "agentos browser deps" in df and "agentos browser install --yes" in df
    # an image whose browser can't start is a failed build
    assert df.index("agentos browser install --yes") < df.index("agentos browser check")
    assert "ENV AGENTOS_BROWSER_DIR=/opt/bento-browser" in df


def test_a_machine_with_none_fetches_it_at_a_start_unless_told_not_to(place, monkeypatch):
    """An install that updated into this, or whose installer had no network, gets its browser
    at a start: once every AUTO_EVERY, never when an admin switched it off, never when it
    has one, never where there is no build."""
    start, _folder = place
    start()
    assert own.auto_wanted({}) and own.auto_wanted({"browser": {}})
    assert not own.auto_wanted({"browser": {"auto": False}})
    assert own.auto_due({})
    assert not own.auto_due({"browser": {"auto": False}})
    own.note_try()
    assert not own.auto_due({})                       # tried a moment ago
    monkeypatch.setattr(own, "AUTO_EVERY", 0)
    assert own.auto_due({})
    with monkeypatch.context() as m:
        m.setattr(own, "platform_key", lambda: ("", "no build here"))
        assert not own.auto_due({})
    own.install()
    assert not own.auto_due({})                       # it has one


def test_only_the_server_fetches_at_a_start():
    """The suite's in-process server must never start a 170 MB download: the task is made
    beside the connection watcher's, which only `bento serve` arms."""
    src = (ROOT / "agentos" / "server.py").read_text()
    i = src.index("if _netwatch.armed():")
    assert "_ownb_auto()" in src[i:i + 400]
    assert '(WRITE, "/api/browser/own/*")' in (ROOT / "agentos" / "machineroutes.py").read_text()
