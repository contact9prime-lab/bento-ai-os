"""Setup's brain step for somebody who has never set up an AI (agentos/brainsetup.py,
14e-ob-brain.js, /api/setup/brain, /api/setup/check-key, `bento setup`).

Asked for as "for a new noob person who doesn't understand how to set up an LLM it's very
difficult". What these defend: a key is checked before it is saved and a refusal says what to do;
a key pasted under the wrong service moves to the right one; the model is the catalogue's, never
typed; a model on this computer is offered only when the machine can run it; a download that
failed never becomes the brain; and the key is never written to the diary.
"""
import asyncio
import copy
import importlib.util
import socket
import threading
import time
from pathlib import Path

import pytest

from agentos import brainsetup as bs
from agentos import modelcatalog as mc

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fake_ai", ROOT / "packaging/dev/brain-setup/fake_ai.py")
fake_ai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fake_ai)


@pytest.fixture(scope="module")
def stand_in():
    import uvicorn
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    app = fake_ai.make_app()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}", app
    srv.should_exit = True
    t.join(5)


@pytest.fixture()
def keycheck(stand_in, monkeypatch):
    base, app = stand_in
    monkeypatch.setenv("AGENTOS_KEYCHECK_BASE", base)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    app.state.seen.clear()
    return app


def cfg():
    from agentos import config as cfgmod
    return copy.deepcopy(cfgmod.DEFAULTS)


def check(pid, key):
    return asyncio.run(bs.check_key(pid, key, cfg()))


def test_every_service_says_where_its_key_is_and_what_it_costs():
    for g in bs.guide():
        assert g["key_url"].startswith("https://") and len(g["steps"]) >= 2 and g["cost"], g["id"]
        assert g["model"] == mc.default(g["id"]), "the model is the catalogue's, never typed"
    free = [g["id"] for g in bs.GUIDE if g["free"]]
    assert free == list(bs.FREE) == ["google", "groq", "openrouter"], "free, no card, and nothing else"
    assert [g["id"] for g in bs.GUIDE][0] == "google", "a free one comes first"
    assert "subscription" in bs.NOT_A_SUBSCRIPTION


def test_a_pasted_key_is_read_as_a_key_and_its_start_names_its_service():
    assert bs.clean_key('  "Bearer sk-ant-abc"  ') == "sk-ant-abc"
    assert bs.guess("sk-ant-api03-x") == "anthropic" and bs.guess("AIzaSyX") == "google"
    assert bs.guess("sk-or-v1-x") == "openrouter" and bs.guess("sk-proj-x") == "openai"
    assert bs.guess("sk-1234567890abcdef") == "", "a bare sk- is shared by several services"


def test_a_key_that_works_is_checked_without_spending_and_gets_the_catalogue_model(keycheck):
    got = check("google", "AIza-good-" + "x" * 20)
    assert got["ok"] and got["provider"] == "google" and got["model"] == mc.default("google")
    assert keycheck.state.seen[-1]["path"] == "/v1beta/models", "a model list, which spends nothing"
    got = check("anthropic", "sk-ant-good-" + "x" * 20)
    assert got["ok"] and got["model"] == mc.default("anthropic")
    assert keycheck.state.seen[-1]["path"] == "/v1/models"
    got = check("openrouter", "sk-or-good-" + "x" * 20)
    assert got["ok"] and keycheck.state.seen[-1]["path"] == "/api/v1/key", \
        "OpenRouter's model list needs no key, so the key itself is asked about"


def test_a_key_under_the_wrong_service_moves_and_says_so(keycheck):
    got = check("google", "sk-ant-good-" + "x" * 20)
    assert got["ok"] and got["provider"] == "anthropic" and "Claude" in got["moved"]


def test_a_refusal_says_what_to_do(keycheck):
    bad = check("anthropic", "sk-ant-wrong-" + "x" * 20)
    assert not bad["ok"] and "wasn't accepted" in bad["error"] and "sk-ant-" in bad["error"]
    broke = check("openai", "sk-proj-nocredit-" + "x" * 20)
    assert not broke["ok"] and "no credit" in broke["error"]
    assert "spaces" in check("google", "AIza good key with spaces inside")["error"]
    assert "too short" in check("google", "AIza123")["error"]
    assert "web address" in check("deepseek", "https://platform.deepseek.com/api_keys")["error"]
    assert "Choose which service" in check("", "1234567890abcdefghijklmn")["error"]


def test_an_unreachable_service_is_said_in_words(monkeypatch):
    monkeypatch.setenv("AGENTOS_KEYCHECK_BASE", "http://127.0.0.1:9")
    got = check("google", "AIza-good-" + "x" * 20)
    assert not got["ok"] and "Couldn't reach Google" in got["error"]


def test_a_model_on_this_computer_is_offered_only_when_it_fits():
    big = bs.local_plan(ram=32, free=200)
    assert big["fits"] and big["model"] == "qwen3.5:9b" and "6.6 GB" in big["why"]
    assert bs.local_plan(ram=8, free=200)["model"] == "qwen3.5:4b"
    assert bs.local_plan(ram=5, free=200)["model"] == "qwen3.5:2b"
    small = bs.local_plan(ram=2, free=200)
    assert not small["fits"] and "too little" in small["why"]
    full = bs.local_plan(ram=16, free=3)
    assert not full["fits"] and "free space" in full["why"]


# ---- the HTTP surface ------------------------------------------------------------------

@pytest.fixture()
def api():
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        before = copy.deepcopy(servermod.state["cfg"])
        yield c, servermod.state
        servermod.state["cfg"].clear()
        servermod.state["cfg"].update(before)


def test_the_step_is_told_what_to_offer(api):
    c, _ = api
    d = c.get("/api/setup/brain").json()
    assert [g["id"] for g in d["guide"]] == [g["id"] for g in bs.GUIDE]
    assert {"fits", "model", "why"} <= set(d["local"]) and "installed" in d["ollama"]
    assert d["subscription"] == bs.NOT_A_SUBSCRIPTION


def test_a_checked_key_is_saved_with_its_model_and_never_written_to_the_diary(api, keycheck):
    c, state = api
    key = "sk-ant-good-secret-" + "z" * 16
    bad = c.post("/api/setup/check-key", json={"provider": "anthropic", "key": "sk-ant-nope-" + "z" * 16,
                                               "save": True}).json()
    assert not bad["ok"] and not bad.get("saved")
    got = c.post("/api/setup/check-key", json={"provider": "google", "key": key, "save": True}).json()
    assert got["ok"] and got["saved"] and got["provider"] == "anthropic"
    assert state["cfg"]["default_model"] == "anthropic/" + mc.default("anthropic")
    rows = state["store"].db.execute("select message, coalesce(meta,'') from logs order by rowid desc limit 20").fetchall()
    assert not any(key in (r[0] + r[1]) for r in rows), "the key never goes in the diary"


def test_a_failed_download_never_becomes_the_brain():
    src = (ROOT / "agentos/server.py").read_text()
    pull = src[src.index("async def api_models_pull"):src.index("@app.delete(\"/api/models/")]
    assert 'if d.get("error"):' in pull and "raise RuntimeError" in pull
    assert pull.index("raise RuntimeError") < pull.index("if use:"), "an error line stops before 'use'"


def test_the_page_keeps_no_list_of_its_own_and_offers_no_install_command():
    js = (ROOT / "agentos/ui/src/js/14e-ob-brain.js").read_text()
    assert "/api/setup/brain" in js and "/api/setup/check-key" in js
    for word in ("curl ", "npm install", "ollama pull", "API key\""):
        assert word not in js, word


def test_the_terminal_asks_the_same_and_checks_the_key(keycheck, monkeypatch, capsys):
    """`bento setup` on a headless box: the same ways, steps to the key, check and move."""
    from agentos import setup_tui
    answers = iter(["1", "1", "AIza-wrong-key-copied-badly-123456", "sk-ant-good-" + "y" * 20, "n"])
    monkeypatch.setattr("builtins.input", lambda *_a: next(answers))
    saved = {}
    monkeypatch.setattr(setup_tui, "_save", lambda c: saved.update(c))
    c = cfg()
    c["providers"]["ollama"]["base_url"] = "http://127.0.0.1:9"     # nothing runs here
    setup_tui._step_model(c, None)
    out = capsys.readouterr().out
    assert "Free, in the cloud" in out and "free, no card" in out and "aistudio.google.com/apikey" in out
    assert "wasn't accepted" in out and "That's a Claude key" in out and "✓ The key works" in out
    assert saved["default_model"] == "anthropic/" + mc.default("anthropic")
