"""A free Groq or Gemini key hears, and an agent app is said to be unable to.

Asked for as "free cloud transcription (Groq, Gemini keys) near real time; say what installed
CLIs can and can't do". Both keys live under AI providers (the brain may already be one of them),
are tried after whisper.cpp and the chosen voice service, and before the paid ones. A free key
added under Listening is checked and saved WITHOUT changing the brain (`brain: false`).
"""
import asyncio
import base64
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import hearing                                     # noqa: E402

WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 28


@pytest.fixture(autouse=True)
def no_whisper(monkeypatch, tmp_path):
    monkeypatch.setattr(hearing.shutil, "which", lambda b: None)
    monkeypatch.delenv("WHISPER_MODEL", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(hearing, "MODEL_DIR", tmp_path / "no-models")


class _R:
    def __init__(self, code, js=None, text=""):
        self.status_code, self._js, self.text = code, js or {}, text or str(js or "")

    def json(self):
        return self._js


def _client(monkeypatch, answer):
    calls = []

    class C:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, **kw):
            calls.append({"url": url, **kw})
            return answer(calls[-1])

    import httpx
    monkeypatch.setattr(httpx, "AsyncClient", C)
    return calls


def _prov(**keys):
    return {"providers": {p: {"api_key": k} for p, k in keys.items()}}


def test_a_groq_or_gemini_key_under_ai_providers_hears():
    assert hearing.status(_prov(groq="g"))["engine"] == "groq"
    st = hearing.status(_prov(google="a"))
    assert st["engine"] == "gemini"
    assert "free within Google's daily allowance" in st["line"]
    assert "may use what it hears" in st["line"], "the free plan's terms are said"


def test_free_comes_after_the_voice_you_chose_and_before_the_paid_ones():
    cfg = {**_prov(groq="g", openai="o", google="a")}
    assert hearing.status(cfg)["engine"] == "groq", "a free key before an OpenAI provider key"
    cfg["speech"] = {"engine": "elevenlabs", "elevenlabs": {"api_key": "xi"}}
    assert hearing.status(cfg)["engine"] == "elevenlabs", "the voice you chose still hears first"
    del cfg["providers"]["groq"]
    cfg["speech"] = {}
    assert hearing.status(cfg)["engine"] == "gemini", "Gemini before a paid OpenAI key"


def test_an_agent_app_as_the_brain_is_said_to_be_unable_to_hear():
    line = hearing.status({"engine": "claude-code"})["line"]
    assert "free Groq or Gemini key" in line
    assert line.endswith("Claude Code can't turn speech into words for Bento.")
    assert "can't turn speech" not in hearing.status({})["line"]


def test_groq_is_sent_the_recording_with_its_whisper_model(monkeypatch):
    calls = _client(monkeypatch, lambda c: _R(200, {"text": " what time is it "}))
    cfg = {"providers": {"groq": {"api_key": "gk", "base_url": "http://groq.test/openai/v1"}}}
    assert asyncio.run(hearing.transcribe(cfg, WAV, "en-GB")) == "what time is it"
    c = calls[0]
    assert c["url"] == "http://groq.test/openai/v1/audio/transcriptions"
    assert c["headers"]["Authorization"] == "Bearer gk"
    assert c["data"]["model"] == hearing.GROQ_MODEL and c["data"]["language"] == "en"
    assert c["files"]["file"][1] == WAV


def test_gemini_hears_the_recording_sent_with_the_question(monkeypatch):
    calls = _client(monkeypatch, lambda c: _R(200, {"candidates": [{"content": {"parts": [
        {"text": "“what time is it”\n"}]}}]}))
    cfg = {"providers": {"google": {"api_key": "ak", "base_url": "http://gem.test"}}}
    assert asyncio.run(hearing.transcribe(cfg, WAV, "")) == "what time is it"
    c = calls[0]
    assert c["url"].startswith("http://gem.test/v1beta/models/") and c["url"].endswith(":generateContent")
    assert c["headers"]["x-goog-api-key"] == "ak"
    part = c["json"]["contents"][0]["parts"][0]["inline_data"]
    assert part["mime_type"] == "audio/wav" and base64.b64decode(part["data"]) == WAV


def test_a_used_up_allowance_and_a_bad_key_are_sentences(monkeypatch):
    cfg = _prov(groq="g")
    _client(monkeypatch, lambda c: _R(429, {"error": {"message": "rate limit"}}))
    with pytest.raises(hearing.HearError, match="free allowance is used up"):
        asyncio.run(hearing.transcribe(cfg, WAV))
    _client(monkeypatch, lambda c: _R(401, {}))
    with pytest.raises(hearing.HearError, match="refused the key under AI providers"):
        asyncio.run(hearing.transcribe(cfg, WAV))


def test_a_free_key_from_listening_is_saved_without_changing_the_brain():
    src = (ROOT / "agentos/server.py").read_text()
    assert 'key_only = b.get("brain") is False' in src
    assert "if not backup and not key_only:" in src
    kiosk = (ROOT / "agentos/ui/src/js/24h-kiosk.js").read_text()
    assert "save:true,brain:false" in kiosk
    assert "['groq','Groq (free)'" in kiosk and "['gemini','Gemini (free)'" in kiosk


def test_the_terminal_offers_a_free_key_and_leaves_the_brain_alone(tmp_path, monkeypatch):
    from agentos import brainsetup, setup_tui
    cfg = {"agent_name": "Aria", "default_model": "ollama/qwen3.5:9b"}
    answers = iter(["1", "1"])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    monkeypatch.setattr(setup_tui.getpass, "getpass", lambda *_: "gsk_typed")
    monkeypatch.setattr(setup_tui, "_save", lambda c: None)

    async def ok(pid, key, cfg=None, **k):
        return {"ok": True, "provider": pid, "model": "x", "models": ["x"]}
    monkeypatch.setattr(brainsetup, "check_key", ok)
    st = setup_tui._hear_fix(cfg, hearing.status(cfg))
    assert cfg["providers"]["groq"]["api_key"] == "gsk_typed"
    assert cfg["default_model"] == "ollama/qwen3.5:9b"
    assert st["engine"] == "groq"
