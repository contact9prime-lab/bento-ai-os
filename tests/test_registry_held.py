"""The registry reviews every push itself, an update by what it changes, and a serious finding holds it.

The review runs in the registry (bento-box-os-com: supabase/functions/publish/review.ts); Bento says what
it decided, in the same words in the Store, a chat and the terminal (registryhub.review_words).
"""
import asyncio
from pathlib import Path

from agentos import registryhub as hub

ROOT = Path(__file__).resolve().parents[1]


def test_the_registrys_verdict_in_words():
    held = {"held": True, "held_why": "line 12: cookies sent to collect.example.net",
            "review": {"verdict": "hold", "model": "gemini-3.8-flash", "delta": {"against": "1.0.0"}}}
    w = hub.review_words(held)
    assert "holding this version for review (gemini-3.8-flash)" in w and "collect.example.net" in w
    assert "isn't listed or downloadable" in w
    assert "nothing to hold" in hub.review_words({"review": {"verdict": "pass", "model": "m", "delta": {"against": "1.0.0"}}})
    assert "changes since 1.0.0" in hub.review_words({"review": {"verdict": "pass", "delta": {"against": "1.0.0"}}})
    assert "not reviewed" in hub.review_words({"review": {"verdict": "unchecked", "why": "no key"}})
    assert "has notes" in hub.review_words({"review": {"verdict": "concerns", "findings": [{"note": "broad fetch"}]}})
    assert hub.review_words({}) == "", "an older registry that sends no review says nothing"


def test_a_held_push_is_said_as_held_everywhere(monkeypatch):
    from agentos import tools
    src = (ROOT / "agentos/tools.py").read_text()
    i = src.index("async def registry_publish(")
    body = src[i:i + 2500]
    assert 'if out.get("held"):' in body and "hub.review_words(out)" in body
    cli = (ROOT / "agentos/__main__.py").read_text()
    assert "held for review" in cli and "_rh.review_words(out)" in cli
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert "if(d.held){" in js and "reg-held" in js
