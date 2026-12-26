"""Setup's free way: a cloud AI with a free daily allowance and no card (brainsetup.FREE).

Asked for as "the setup needs to be made a lot easier for people who don't have an LLM: sign up in
some cloud service which offers free tiers". What these defend: the free services are Gemini, Groq
and OpenRouter's free models, each with where its key is and what the allowance is; a free key
starts on the model with the most room in the allowance (Gemini Flash-Lite, a free OpenRouter model
that can use tools, read from OpenRouter's own list); a second free key is kept as a backup and is
what fallback.py moves to; a free allowance that runs out says so; and Groq is a provider like the
others, in the dispatch, the catalogue, the prices, the roster and Settings.
"""
import asyncio
import copy
from pathlib import Path

from agentos import brainsetup as bs
from agentos import modelcatalog as mc
from tests.test_brain_setup import api, keycheck, stand_in  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]


def cfg():
    from agentos import config as cfgmod
    return copy.deepcopy(cfgmod.DEFAULTS)


def check(pid, key, free=False, c=None):
    return asyncio.run(bs.check_key(pid, key, c or cfg(), free=free))


def test_the_free_services_say_where_the_key_is_and_what_the_allowance_is():
    for g in bs.free_guide():
        assert g["key_url"].startswith("https://") and len(g["steps"]) >= 2, g["id"]
        assert "no card" in g["allowance"], g["id"]
        assert not any("credit" in s.lower() and "no credit" not in s.lower() for s in g["steps"]), \
            "a free key's steps never ask for credit"
    assert bs.guess("gsk_" + "x" * 40) == "groq"
    assert bs.entry("google")["free_model"] in mc.suggested("google")


def test_a_free_gemini_key_starts_on_the_model_with_the_biggest_allowance(keycheck):
    key = "AIza-good-" + "x" * 30
    assert check("google", key, free=True)["model"] == "gemini-3.5-flash-lite"
    assert check("google", key)["model"] == mc.default("google"), "a paid start keeps the catalogue's"
    got = check("google", key, free=True)
    assert got["free"] and "no card" in got["allowance"]


def test_a_groq_key_is_checked_on_its_own_address(keycheck):
    got = check("groq", "gsk_good_" + "x" * 30, free=True)
    assert got["ok"] and got["model"] == "openai/gpt-oss-120b"
    assert keycheck.state.seen[-1]["path"] == "/openai/v1/models"
    assert "wasn't accepted" in check("groq", "gsk_nope_" + "x" * 30)["error"]


def test_a_free_openrouter_key_starts_on_a_free_model_that_can_use_tools(keycheck):
    """Read from OpenRouter's own list, never typed: free, takes tools, the longest context."""
    got = check("openrouter", "sk-or-good-free-" + "x" * 20)
    assert got["ok"] and got["model"] == "acme/wide:free" and got["free"], "a free-tier key, found by itself"
    assert check("openrouter", "sk-or-good-" + "x" * 20, free=True)["model"] == "acme/wide:free"
    assert check("openrouter", "sk-or-good-" + "x" * 20)["model"] == mc.default("openrouter"), \
        "a key with credit, on the paid way, keeps the catalogue's"
    assert bs.free_openrouter([{"id": "a:free", "supported_parameters": []}]) == "", "no tools, no brain"


def test_a_second_free_key_is_kept_as_a_backup(api, keycheck):  # noqa: F811
    c, state = api
    state["cfg"]["brain_fallbacks"] = []
    first = c.post("/api/setup/check-key", json={"provider": "google", "key": "AIza-good-" + "x" * 30,
                                                 "save": True, "free": True}).json()
    assert first["saved"] and not first["backup"]
    assert state["cfg"]["default_model"] == "google/gemini-3.5-flash-lite"
    second = c.post("/api/setup/check-key", json={"provider": "groq", "key": "gsk_good_" + "x" * 30,
                                                  "save": True, "free": True, "backup": True}).json()
    assert second["saved"] and second["backup"]
    assert state["cfg"]["default_model"] == "google/gemini-3.5-flash-lite", "the backup never replaces it"
    assert state["cfg"]["brain_fallbacks"] == [{"executor": "aria", "model": "groq/openai/gpt-oss-120b"}]
    from agentos import fallback
    assert fallback.usable(state["cfg"], fallback.chain(state["cfg"])[0])
    d = c.get("/api/setup/brain").json()
    assert d["free"] == list(bs.FREE) and d["backups"] == ["groq/openai/gpt-oss-120b"]
    state["cfg"]["brain_fallbacks"] = []


def test_the_brain_is_never_its_own_backup():
    c = cfg()
    c["default_model"] = ""
    c["providers"]["groq"].update(api_key="gsk_x", enabled=True)
    assert bs.add_backup({**c, "default_model": "groq/openai/gpt-oss-120b"}, "groq",
                         "openai/gpt-oss-120b") == [], "the brain itself is never its own backup"


def test_a_free_allowance_that_runs_out_says_what_keeps_it_answering():
    from agentos import turnerrors
    c = cfg()
    said = turnerrors.explain(RuntimeError("429 quota exceeded"), "groq/openai/gpt-oss-120b", c)
    assert "free allowance" in said["message"] and "Gemini" in said["message"]
    c["brain_fallbacks"] = [{"executor": "aria", "model": "google/gemini-3.5-flash-lite"}]
    said = turnerrors.explain(RuntimeError("429 quota exceeded"), "groq/openai/gpt-oss-120b", c)
    assert "free allowance" not in said["message"], "with a backup, fallback.py has already moved on"


def test_groq_is_a_provider_like_the_others():
    from agentos import executors, providers, usage
    c = cfg()
    assert c["providers"]["groq"]["base_url"] == "https://api.groq.com/openai/v1"
    assert c["providers"]["groq"]["models"] == mc.suggested("groq")
    assert providers.openai_base("groq", c["providers"]["groq"]) == "https://api.groq.com/openai/v1"
    assert "groq" in [p for p, _n, _w in executors.PROVIDER_EXECUTORS]
    assert usage.price_state(c, "groq/openai/gpt-oss-120b") == "priced", "no price card on a first turn"
    assert usage.price_of(c, "openrouter/acme/wide:free") == (0.0, 0.0)
    src = (ROOT / "agentos/providers.py").read_text()
    assert '"moonshot", "groq")' in src
    js = (ROOT / "agentos/ui/src/js/11-settings.js").read_text()
    assert "s-groq-on" in js and "add('groq'" in js and "groq-|" in js


def test_groq_without_a_key_is_said_in_a_sentence():
    from agentos import providers
    c = cfg()

    async def go():
        async for _ in providers.chat(c, "groq/openai/gpt-oss-120b", [{"role": "user", "content": "hi"}], []):
            pass
    try:
        asyncio.run(go())
    except providers.ProviderError as e:
        assert "Groq API key not set" in str(e)
    else:
        raise AssertionError("a keyless Groq call must be refused before it goes out")


def test_the_page_offers_the_free_way_first_when_nothing_else_is_here():
    js = (ROOT / "agentos/ui/src/js/14e-ob-brain.js").read_text()
    assert "[['free','sparkles'" in js and ":'free';" in js
    assert "free:OB_BRAIN.way==='free',backup:OB_BRAIN.backup" in js
    assert "obb-backup" in js and "obb-continue" in js
