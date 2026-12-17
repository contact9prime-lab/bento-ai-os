"""A private registry: a sign-in kept in the vault, and one on the company's own network.

Asked for as "in an enterprise setup there could be private registries people connect to and
download or see the applications". A registry source sent no sign-in, and Bento refused every
private address, which is where a company's own registry lives. Now a source may carry a token
(in the vault, sent only to that registry's own hosts) and an admin may say it's on the
company's own network (a private address, never this machine or a metadata address).
"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))
os.environ.setdefault("AGENTOS_VAULT_KEYRING", "0")

from agentos import netguard, regsources, vault               # noqa: E402

TOKEN = "zz-registry-token-for-tests-only"


def _index():
    return json.dumps({"format": regsources.FORMAT, "name": "Our registry", "items": []}).encode()


class _Seen:
    def __init__(self):
        self.calls = []


@pytest.fixture
def wire(monkeypatch):
    """Every GET _get makes, with its headers, answered by a stand-in; the address guard and
    DNS answer as the test says."""
    seen = _Seen()

    def handler(request: httpx.Request):
        seen.calls.append((str(request.url), request.headers.get("authorization", "")))
        host = request.url.host
        if host == "registry.corp.example" and request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401)
        if request.url.path.endswith("/commits/HEAD"):
            return httpx.Response(200, text="a" * 40)
        return httpx.Response(200, content=_index())

    real = httpx.Client

    def client(*a, **k):
        k["transport"] = httpx.MockTransport(handler)
        return real(*a, **k)
    monkeypatch.setattr(httpx, "Client", client)
    addrs = {"registry.corp.example": ["10.1.2.3"], "api.github.com": ["140.82.112.5"],
             "raw.githubusercontent.com": ["185.199.108.133"], "me.corp.example": ["127.0.0.1"],
             "public.example": ["93.184.216.34"]}
    monkeypatch.setattr(netguard, "_resolve", lambda host, port: addrs.get(host, ["93.184.216.34"]))
    return seen


def test_a_private_registry_needs_its_token_and_gets_it(tmp_path, wire, monkeypatch):
    monkeypatch.setattr(vault, "home", lambda: tmp_path, raising=False)
    cfg = {}
    with pytest.raises(regsources.SourceError):
        # on a private address and not marked as on our network: refused before anything is sent
        regsources.add(cfg, "https://registry.corp.example/apps/", understood=True, token=TOKEN)
    assert not wire.calls
    with pytest.raises(regsources.SourceError) as e:
        regsources.add(cfg, "https://registry.corp.example/apps/", understood=True, private=True)
    assert "sign-in" in str(e.value)
    out = regsources.add(cfg, "https://registry.corp.example/apps/", understood=True, token=TOKEN, private=True)
    s = out["source"]
    assert s["network"] == "private" and s["token"].startswith("vault:")
    assert TOKEN not in json.dumps(cfg)                       # the config holds a reference, never the token
    assert wire.calls[-1] == ("https://registry.corp.example/apps/bento-registry.json", f"Bearer {TOKEN}")


def test_the_token_goes_only_to_the_registrys_own_host(tmp_path, wire):
    src = {"type": "url", "url": "https://public.example/r/bento-registry.json", "where": "x",
           "id": "s1", "token": vault.put("registry.src.s1", TOKEN), "name": "x"}
    regsources._get("https://public.example/r/bento-registry.json", 1000, src=src)
    regsources._get("https://other.example/file.json", 1000, src=src)
    assert wire.calls[0][1] == f"Bearer {TOKEN}"
    assert wire.calls[1][1] == ""                             # another host never sees it
    gh = {"type": "github", "owner": "acme", "repo": "apps", "ref": "", "where": "acme/apps", "id": "s2",
          "token": vault.put("registry.src.s2", TOKEN), "name": "acme"}
    regsources._commit(gh)
    assert wire.calls[-1][0].startswith("https://api.github.com/") and wire.calls[-1][1] == f"Bearer {TOKEN}"


def test_own_network_never_means_this_machine(tmp_path, wire):
    src = {"type": "url", "url": "https://me.corp.example/bento-registry.json", "where": "x", "id": "s3",
           "network": "private", "name": "x"}
    with pytest.raises(regsources.SourceError) as e:
        regsources._get(src["url"], 1000, src=src)
    assert "this machine" in str(e.value)
    with pytest.raises(regsources.SourceError):
        regsources.add({}, "acme/apps", understood=True, private=True)   # a GitHub repository isn't on our network


def test_removing_it_forgets_the_token(tmp_path, wire):
    cfg = {}
    out = regsources.add(cfg, "https://registry.corp.example/apps/", understood=True, token=TOKEN, private=True)
    sid = out["source"]["id"]
    assert vault.get(f"registry.src.{sid}") == TOKEN
    regsources.remove(cfg, sid)
    assert vault.get(f"registry.src.{sid}") == ""


def test_only_an_admin_marks_a_registry_as_on_our_network():
    srv = (Path(__file__).parent.parent / "agentos" / "server.py").read_text()
    route = srv[srv.index('@app.post("/api/store/registry/sources")'):]
    route = route[:route.index("\n\n\n")]
    assert 'private and (refused := _require_admin())' in route
    js = (Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js" / "25b-registry.js").read_text()
    assert "secretField('reg-src-tok'" in js and "REG.admin?" in js
    assert hashlib  # keep the import honest for a later checksum test


def test_the_kind_chips_never_shrink_under_their_words():
    """On a phone the row of kinds read "AgentsSkills" and "DatasetCompa": each chip shrank below its word."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / "agentos/ui/src/css/45b-registry.css").read_text()
    rule = css[css.index(".reg-kinds button{"):]
    assert "flex:none" in rule[:rule.index("}")]
