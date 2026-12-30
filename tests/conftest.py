"""Test-suite guards.

The one here is not a convenience. `agentos.config` resolves `AGENTOS_HOME` and
`CONFIG_PATH` at import time from the real environment, and `save_config()` reads
those module globals — so ANY test that reaches a code path calling it writes the
developer's own `~/.agentos/config.json`. That is not hypothetical: a test for the
Telegram admin console did exactly that, replacing a live 7KB config (provider
keys, the paired Telegram owner, every setting) with a four-key stub built for the
test. It was recoverable only because the running server still held the real one
in memory.

Nothing about the test looked wrong. It built its own `cfg` dict and passed it in
— the write happened three calls deeper, in code whose whole job is to persist
configuration. Which is the point: this cannot be left to each test author
remembering, so it is enforced here for every test, automatically.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# The suite's own home, decided before anything imports `agentos`. `config` reads AGENTOS_HOME
# once, at import, and the in-process server opens `DB_PATH` then: without this the suite's server
# wrote into the developer's real ~/.agentos/agentos.db. Found when a run left five test rows in
# that machine's ledger (signed with a test home's key), and its chain stopped verifying. A run that
# names a home on purpose keeps it.
if not os.environ.get("AGENTOS_HOME") or os.environ.get("AGENTOS_HOME") == str(Path.home() / ".agentos"):
    os.environ["AGENTOS_HOME"] = tempfile.mkdtemp(prefix="bento-suite-home-")
# the tests' stand-in relay listens on loopback; a real relay is never there (cfrelay.relay_refusal)
os.environ.setdefault("AGENTOS_RELAY_LOCAL", "1")
# A suite home has no account, and Bento now asks for one before anything (onboarding.needs_account).
# The tests about that step take this away themselves.
os.environ.setdefault("AGENTOS_NO_ACCOUNT_STEP", "1")
os.environ.setdefault("AGENTOS_NO_APPFIT", "1")          # no test starts a browser to try an app on two screens (appfit.py); its own test does
# No test fetches Bento's browser from Google: the list of builds is an address nothing
# answers, and a folder of the suite's own. A test that means to fetch one points both at a
# stand-in (tests/test_own_browser.py). One test that forgot reached for the real host.
os.environ.setdefault("AGENTOS_BROWSER_INDEX", "http://127.0.0.1:9/no-builds.json")
os.environ.setdefault("AGENTOS_BROWSER_DIR", tempfile.mkdtemp(prefix="bento-suite-browser-"))

sys.path.insert(0, str(Path(__file__).parent.parent))

# The suite's fake CLIs live in temp folders, which a forwarded CLI's jail hides. The tests that
# are about the jail switch it back on (tests/test_cli_jail.py).
from agentos import executors as _executors  # noqa: E402
_executors.JAIL_ENFORCED = False
# Auto-learn asking a CLI brain is one more call to whatever fake CLI a test counts.
# tests/test_agy_first_run.py switches it back on.
from agentos import knowledge as _knowledge  # noqa: E402
_knowledge.CLI_LEARN = False


@pytest.fixture(autouse=True)
def _never_touch_the_real_config(tmp_path, monkeypatch):
    """Point every config write at a throwaway directory, for every test."""
    from agentos import config as cfgmod
    # The server's store is opened at import, on the developer's own home. A judgement that read
    # the real diary would clear the real machine's alarms and write that back into it.
    from agentos import devboard
    monkeypatch.setattr(devboard.Alarms, "restored", True)
    # The watcher's hold is process state: one test's hold must not stop every agent in the tests
    # after it, which is what it is built to do in a real server.
    # What the developer's real Ollama has loaded is not a test's business: a model in memory
    # there would change the window a test's stand-in call is given (providers.fit_loaded).
    from agentos import providers as _providers

    async def _nothing_loaded(base_url):
        return {}
    monkeypatch.setattr(_providers, "ollama_loaded", _nothing_loaded)
    # No test starts a browser to draw an ordinary scene (storyroom.py): the phones' stories would each wait for one.
    from agentos import storyroom as _storyroom
    monkeypatch.setattr(_storyroom, "cant", lambda cfg: "Nothing is drawn in the tests.")
    from agentos import integrity
    monkeypatch.setattr(integrity, "_hold", None)
    monkeypatch.setattr(integrity, "_cache", (0.0, None))

    home = tmp_path / "agentos-home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", home)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", home / "config.json")
    # An in-process server picks a default model at start from whatever answers on this
    # machine. On a developer's machine that is a real local model: tests that expect
    # "no brain" got one, slowly, sometimes (test_company_objective::test_the_routes failed
    # every time on a machine running Ollama; other route tests flickered). A test that
    # wants a model sets one.
    monkeypatch.setenv("AGENTOS_NO_AUTOPICK", "1")
    # TestClient's own name for the server. The Host guard reads this at call time.
    monkeypatch.setenv("AGENTOS_ALLOWED_HOSTS", "testserver")
    # Switching remote access off stops tunnels. In a test that must never reach the real tailscale.
    from agentos import tunnel
    monkeypatch.setattr(tunnel, "_which", lambda name: "")
    yield

