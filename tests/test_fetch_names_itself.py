"""Bento says who it is when it reads a page for somebody, in the form sites expect, and says a refusal in words.

Found running a goal about shares for real: Yahoo Finance answered every read "429 Too Many Requests" because the
reader called itself "AgentOS/0.1", an old name in a form it turns away, while any browser got the prices."""
import asyncio
import pathlib
import re

from agentos import brand, netguard
from agentos.memory import Store
from agentos.tools import Toolbox

ROOT = pathlib.Path(__file__).resolve().parents[1] / "agentos"


def test_the_reader_names_bento_its_version_and_where_to_read_about_it():
    ua = brand.user_agent()
    v = (ROOT / "VERSION").read_text().strip()
    assert ua == f"Mozilla/5.0 (compatible; BentoBox/{v}; +https://bentoboxos.com)"
    assert "AgentOS" not in ua and "@" not in ua, "the product's name, and nothing about the person"
    old = [p.name for p in ROOT.rglob("*.py") if re.search(r'User-Agent"\s*:\s*"AgentOS', p.read_text())]
    assert not old, f"still calling itself by the old name: {old}"


class _Got:
    def __init__(self, code, text, ctype="application/json"):
        self.status_code, self.text, self.headers = code, text, {"content-type": ctype}


def _fetch(monkeypatch, tmp_path, got, seen):
    class Client:
        def __init__(self, **kw):
            seen.update(kw)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    async def get_capped(c, url, cap=0):
        return got
    monkeypatch.setattr(netguard, "client", lambda **kw: Client(**kw))
    monkeypatch.setattr(netguard, "get_capped", get_capped)
    tb = Toolbox({"workspace": str(tmp_path)}, Store(str(tmp_path / "a.db")))
    return asyncio.run(tb.fetch_url("https://prices.example/chart/ABC"))


def test_a_page_is_asked_for_in_bentos_name(monkeypatch, tmp_path):
    seen = {}
    out = _fetch(monkeypatch, tmp_path, _Got(200, '{"close": [1, 2, 3]}'), seen)
    assert seen["headers"]["User-Agent"] == brand.user_agent()
    assert out.startswith("[200]") and '"close"' in out


def test_a_site_that_turns_it_away_is_said_in_words(monkeypatch, tmp_path):
    for code, word in ((429, "too many requests"), (403, "refused"), (401, "sign-in")):
        out = _fetch(monkeypatch, tmp_path, _Got(code, "Too Many Requests"), {})
        assert out.startswith(f"[{code}]") and word in out and "another source" in out, out
    long = _fetch(monkeypatch, tmp_path, _Got(403, "x" * 900), {})
    assert "another source" not in long, "a real page that happens to be a 403 is shown as it is"


def test_a_page_the_network_wont_reach_is_said_once_and_not_hunted(monkeypatch, tmp_path):
    """A goal's people met a proxy's refusal, asked every site again, and then studied how to change the machine's network."""
    import httpx

    class Client:
        def __init__(self, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    for err, word in ((httpx.ProxyError("403 Forbidden"), "network doesn't let Bento reach prices.example"), (httpx.ReadTimeout("slow"), "didn't answer in time"),
                      (httpx.ConnectError("no route"), "couldn't be reached")):
        async def get_capped(c, url, cap=0, err=err):
            raise err
        monkeypatch.setattr(netguard, "client", lambda **kw: Client(**kw))
        monkeypatch.setattr(netguard, "get_capped", get_capped)
        out = asyncio.run(Toolbox({"workspace": str(tmp_path)}, Store(str(tmp_path / "a.db"))).fetch_url("https://prices.example/chart/ABC"))
        assert out.startswith("[error]") and word in out and "Don't ask for it again" in out, out
