"""When the shared browser won't start, the Web window says why, from Chromium's own words.

Reported with a screenshot: "The browser could not start — the browser did not start (the browser
has closed)", in a narrow box with "starting…" still drawn beside it. Chromium's stderr went to
/dev/null, so nobody could say why. On Ubuntu 23.10 and newer the usual reason is AppArmor
refusing Chromium's sandbox for a program with no rule, which Bento's own browser is: the fix is
one rule, written as root (`ownbrowser.sandbox_allow`)."""
import asyncio
import os
import stat
from pathlib import Path

import pytest

from agentos import cdpbrowser, ownbrowser

ROOT = Path(__file__).resolve().parents[1]


def test_apparmor_is_named_with_its_fix(monkeypatch):
    monkeypatch.setattr(ownbrowser, "userns_restricted", lambda: True)
    w = cdpbrowser.start_words([
        "[1217/101010.1:FATAL:zygote_host_impl_linux.cc(128)] No usable sandbox! If you are running on "
        "Ubuntu 23.10+ or another Linux distro that has disabled unprivileged user namespaces with AppArmor"])
    assert "AppArmor" in w and ownbrowser.SANDBOX_FIX in w


def test_other_causes_are_said():
    assert "libnss3.so" in cdpbrowser.start_words(
        ["chrome: error while loading shared libraries: libnss3.so: cannot open shared object file"])
    assert "another Chromium" in cdpbrowser.start_words(
        ["[ERROR:process_singleton_posix.cc] Failed to create SingletonLock: File exists"])
    assert cdpbrowser.start_words([]) == ""
    assert "Something broke" in cdpbrowser.start_words(["Something broke"])


def test_the_rule_covers_every_version_of_bentos_browser(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTOS_BROWSER_DIR", str(tmp_path / "browser"))
    rule = ownbrowser.apparmor_rule(str(tmp_path / "browser" / "151.0" / "chrome-linux64" / "chrome"))
    assert f"profile bento-browser {tmp_path}/browser/**/chrome flags=(unconfined)" in rule
    assert "userns," in rule and rule.startswith("abi <abi/4.0>")


def test_a_browser_that_dies_at_start_is_explained(tmp_path, monkeypatch):
    """A stand-in Chromium that says what Ubuntu's says and exits."""
    fake = tmp_path / "chrome"
    fake.write_text("#!/bin/sh\necho 'No usable sandbox! namespace' >&2\nexit 1\n")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(ownbrowser, "userns_restricted", lambda: True)
    monkeypatch.setattr(cdpbrowser, "START_WAIT", 5)

    async def go():
        b = cdpbrowser.Browser("", {"browser": {"binary": str(fake)}, "workspace": str(tmp_path)}, tmp_path)
        with pytest.raises(cdpbrowser.CDPError) as e:
            await b.start()
        return str(e.value)
    words = asyncio.run(go())
    assert "AppArmor" in words, words


def test_the_window_fills_the_view_and_offers_the_fix():
    js = (ROOT / "agentos/ui/src/js/04f-streams.js").read_text()
    assert "view.classList.add('sv-failed')" in js and "ownbSandbox(this)" in js
    css = (ROOT / "agentos/ui/src/css/30-streams.css").read_text()
    assert ".sv.sv-failed::after{content:none}" in css
