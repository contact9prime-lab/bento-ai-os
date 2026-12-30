"""The Store's connectors: a service's own icon, how each stands, what it was used for, and signing out for good."""
import asyncio
import json
import re
import struct
import time
from pathlib import Path

import pytest

from agentos import connectors, connlogo, mcp_catalog, mcp_oauth, netguard

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def png(w, h):
    return b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", w, h) + b"\x08\x06\0\0\0" + b"0" * 40


class Got:
    def __init__(self, url, status, content=b""):
        self.url, self.status_code, self.content, self.text = url, status, content, content.decode("utf-8", "replace")


# ---- the icon ----

def test_the_site_is_worked_out_here_never_sent_by_a_page():
    s = connlogo._site
    assert (s("mcp.example.com"), s("mcp.eu.example.co.uk"), s("api.tools.example.org"), s("example.com")) == ("example.com", "example.co.uk", "example.org", "example.com")
    assert s("127.0.0.1") == s("localhost") == s("a b.com") == ""
    of = connlogo.site_of
    assert of("x", {"url": "https://mcp.higgsfield.ai/mcp"}) == "higgsfield.ai" and of("zerodha-kite") == "zerodha.com" and of("github") == "github.com"
    assert of("mine", {"url": "https://mcp.rainlab.dev/x"}) == "rainlab.dev"
    for quiet in ({"url": "vault:mcp.mine.url"}, {"url": "http://192.168.1.4/mcp"}, {"command": "npx"}, {}):
        assert of("mine", quiet) == "", quiet
    assert all(re.fullmatch(r"[a-z0-9.-]+\.[a-z]+", of(e["key"])) for e in mcp_catalog.CATALOG)
    srv = (ROOT / "agentos/server.py").read_text()
    route = srv[srv.index('@app.get("/api/connectors/logo/{key}")'):][:900]
    assert "connlogo.site_of(key," in route and "request" not in route.split('"""')[2]


def test_only_a_picture_big_enough_is_kept():
    p = connlogo.picture
    assert p(png(180, 180)) == "png" and p(png(16, 16)) == "" and p(png(9000, 9000)) == ""
    ico = lambda *n: b"\0\0\1\0" + struct.pack("<H", len(n)) + b"".join(bytes([x % 256, x % 256]) + b"\0" * 14 for x in n)     # noqa: E731
    assert p(ico(16, 32, 64)) == "ico" and p(ico(256)) == "ico" and p(ico(16, 32)) == ""
    assert p(b"<svg viewBox='0 0 1 1'><path d='M0 0'/></svg>") == "svg" and p(b"<html>no</html>") == p(b"") == p(b"GIF89a") == ""
    for bad in ("<script>1</script>", "<foreignObject/>", "<path onload='x()'/>", "<image href='https://e.example/x'/>", "<style>@import 'x'</style>", "<use href='https://e.example#a'/>", "<a href='javascript:1'/>", "<rect fill='url(https://e.example)'/>"):
        assert p(f"<svg>{bad}</svg>".encode()) == "", bad
    assert p(b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "b">]><svg/>') == ""
    assert p(b"<svg><rect fill='url(#a)'/></svg>") == "svg"


@pytest.fixture
def web(monkeypatch):
    pages, asked = {}, []

    class C:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    async def get(c, url, cap=0):
        asked.append(url)
        return Got(url, 200, pages[url]) if url in pages else Got(url, 404)
    monkeypatch.setattr(netguard, "client", lambda **k: C())
    monkeypatch.setattr(netguard, "get_capped", get)
    return pages, asked


def test_the_best_icon_is_taken_kept_and_not_asked_for_again(web, tmp_path):
    pages, asked = web
    pages["https://rain.example/"] = b"<link rel=icon href=/small.png sizes=16x16><link rel='apple-touch-icon' href='/touch.png'><link rel=icon href=data:x>"
    pages["https://rain.example/touch.png"], pages["https://rain.example/small.png"] = png(180, 180), png(16, 16)
    f = asyncio.run(connlogo.get(tmp_path, "rain.example"))
    assert f.read_bytes() == png(180, 180) and asked == ["https://rain.example/", "https://rain.example/touch.png"]
    assert asyncio.run(connlogo.get(tmp_path, "rain.example")) == f and len(asked) == 2
    m = json.loads((tmp_path / connlogo.FOLDER / "rain.example.json").read_text())
    (tmp_path / connlogo.FOLDER / "rain.example.json").write_text(json.dumps({**m, "at": time.time() - connlogo.KEEP_S - 1}))
    pages.clear()
    assert asyncio.run(connlogo.get(tmp_path, "rain.example")) == f and f.is_file(), "a site that is down today keeps the icon it had"


def test_a_site_with_none_is_left_alone_for_a_while_and_yours_is_told_to_nobody(web, tmp_path):
    pages, asked = web
    pages["http://plain.example/x.png"] = png(99, 99)
    pages["https://bare.example/"] = b"<link rel=icon href='http://plain.example/x.png' sizes=99x99>"
    assert asyncio.run(connlogo.get(tmp_path, "bare.example")) is None and "http://plain.example/x.png" not in asked
    n = len(asked)
    assert asyncio.run(connlogo.get(tmp_path, "bare.example")) is None and len(asked) == n
    assert not any("duckduckgo" in u for u in asked), "one you added is asked of its own site only"
    asyncio.run(connlogo.get(tmp_path, "canva.com"))
    assert asked[-1] == "https://icons.duckduckgo.com/ip3/canva.com.ico", "the catalogue is the same list for everybody"
    assert asyncio.run(connlogo.get(tmp_path, "")) is None
    from agentos import backup
    assert connlogo.FOLDER in backup.SKIP_TOP


# ---- how each stands, and what it was used for ----

def test_every_state_has_words():
    s = lambda **k: connectors.stands({"enabled": True, "auth": "oauth", "authorized": True, **k})     # noqa: E731
    assert [s(status="connected"), s(status="authorizing", auth_url="x"), s(status="authorizing"), s(status="error", authorized=False), s(status="error"), s(status="error", held=True), s(status="connecting"), s(status="asking"),
            s(enabled=False), s(status="disabled"), s(status="disabled", signed_out=True)] == ["connected", "waiting", "signin", "signin", "trouble", "ended", "connecting", "asking", "off", "off", "signed_out"]
    assert all(w in connectors.WORDS for w in ("connected", "waiting", "signin", "trouble", "ended", "connecting", "asking", "off", "signed_out"))


def test_what_it_was_used_for_is_the_ledgers_and_who_may_use_it_is_the_missions(tmp_path):
    from agentos.memory import Store
    st = Store(tmp_path / "a.db")
    for who, tool, eff in (("", "balance", "allow"), ("", "balance", "allow"), ("designer", "make", "allow"), ("", "make", "deny")):
        st.audit_add("subagent" if who else "user", who, "chat", "mcp.use", f"mcp:tuneroom/{tool}", eff, "default", outcome="ok")
    u = connectors.used(st)["tuneroom"]
    assert u["n"] == 3 and u["who"] == [("", 2), ("designer", 1)] and u["tools"] == {"balance": 2, "make": 1} and time.time() - u["last"] < 60
    st.save_subagent({"name": "composer", "description": "x", "tools": ["mcp:tuneroom", "recall"]})
    cfg = {"mcp_servers": {"tuneroom": {"transport": "http", "url": "https://mcp.tuneroom.example/mcp", "auth": "oauth"}, "higgsfield": {"transport": "http", "url": "https://mcp.higgsfield.ai/mcp", "auth": "oauth", "enabled": False}}}
    live = [{"name": n, "transport": "http", "auth": "oauth", "enabled": c.get("enabled", True), "authorized": True, "status": "connected" if c.get("enabled", True) else "disabled",
             "tools": [{"name": "balance", "reads": True}, {"name": "make", "reads": False}] if c.get("enabled", True) else []} for n, c in cfg["mcp_servers"].items()]
    v = connectors.view(cfg, st, live)
    a, b = v["yours"]
    assert (a["name"], a["title"], a["checked"], a["reads"], a["acts"], a["used"]["n"]) == ("tuneroom", "tuneroom", False, 1, 1, 3) and {"kind": "agent", "name": "composer"} in a["needed"]
    assert (b["title"], b["by"], b["checked"], b["words"]) == ("Higgsfield", "Higgsfield AI", True, "Switched off") and b["asks"]
    assert next(e for e in v["signin"] if e["key"] == "higgsfield")["have"] and not next(e for e in v["signin"] if e["key"] == "canva")["have"]
    t = connectors.text(v)
    assert "✓ tuneroom" in t and "used 3 times in 30 days" in t and "bento mcp signout NAME" in t
    # a stranger's server that calls itself Higgsfield isn't
    assert connectors.known("higgsfield", {"url": "https://evil.example/mcp"}) == {}


# ---- signing out ----

def test_signing_out_of_a_key_takes_every_key_and_leaves_the_rest():
    c, gone = connectors.drop_key({"command": "npx", "env": {"API_KEY": "vault:mcp.x.API_KEY", "REGION": "eu", "MY_TOKEN": "plain"}, "headers": {"Authorization": "vault:mcp.x.h"}, "enabled": True})
    assert c == {"command": "npx", "env": {"REGION": "eu"}, "headers": {}, "enabled": False, "signed_out": True} and sorted(gone) == ["mcp.x.API_KEY", "mcp.x.h"]
    assert connectors._keyed({"env": {"API_KEY": "x"}}) and connectors._keyed({"url": "vault:x"}) and not connectors._keyed({"env": {"REGION": "eu"}})


def test_the_service_is_told_and_a_failure_never_stops_it(monkeypatch):
    kept = {"tokens": {"access_token": "a", "refresh_token": "r"}, "client": {"client_id": "bento-1"}, "documents": {"server": {"revocation_endpoint": "https://s.example/revoke"}}}
    sent = []

    class C:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, data=None, **k):
            sent.append((url, data["token"], data["token_type_hint"], data["client_id"]))
            return Got(url, 200)
    monkeypatch.setattr(netguard, "client", lambda **k: C())
    monkeypatch.setattr(mcp_oauth, "_read", lambda n, u, uid=None: kept)
    assert asyncio.run(mcp_oauth.revoke("x", "https://s.example/mcp"))
    assert sent == [("https://s.example/revoke", "r", "refresh_token", "bento-1"), ("https://s.example/revoke", "a", "access_token", "bento-1")]

    async def none(url):
        return {}
    kept.pop("documents")
    monkeypatch.setattr(mcp_oauth, "_find_documents", none)
    assert asyncio.run(mcp_oauth.revoke("x", "u")) is False

    def locked(*a, **k):
        raise mcp_oauth.Locked("no")
    monkeypatch.setattr(mcp_oauth, "_read", locked)
    assert asyncio.run(mcp_oauth.revoke("x", "u")) is False


def test_signed_out_rests_until_a_person_signs_in(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        cfg = server.state["cfg"]
        was = cfg.get("mcp_servers")
        started = []

        async def reload(restart=(), force=False):
            started.append(tuple(restart))
        monkeypatch.setattr(server.state["mcp"], "reload", reload)
        try:
            cfg["mcp_servers"] = {"tuneroom": {"transport": "http", "url": "https://mcp.tuneroom.example/mcp", "auth": "oauth", "enabled": True},
                                  "keyed": {"transport": "http", "url": "https://k.example/mcp", "headers": {"Authorization": "Bearer made-up"}, "enabled": True}}

            async def no(name, url):
                return False
            monkeypatch.setattr(mcp_oauth, "revoke", no)
            assert c.delete("/api/mcp/oauth/tuneroom").json() == {"ok": True, "had_tokens": False, "told": False}
            assert cfg["mcp_servers"]["tuneroom"]["signed_out"] is True
            # the page saves every setting it can show; what it never saw stays, and nobody else starts over
            started.clear()
            r = c.put("/api/mcp", json={"servers": {"tuneroom": {"transport": "http", "command": "", "args": "", "url": "https://mcp.tuneroom.example/mcp", "enabled": True},
                                                    "keyed": {"transport": "http", "command": "", "args": "", "url": "https://k.example/mcp", "headers": {"Authorization": "Bearer made-up"}, "enabled": True},
                                                    "new": {"transport": "stdio", "command": "npx", "args": "x", "enabled": False}}})
            assert r.status_code == 200, r.text
            t = cfg["mcp_servers"]["tuneroom"]
            assert t["auth"] == "oauth" and t["signed_out"] is True and "tuneroom" not in started[0] and "new" in started[0], started
            assert c.put("/api/connectors/keyed", json={"enabled": False}).json()["ok"] and cfg["mcp_servers"]["keyed"]["enabled"] is False
            assert c.put("/api/connectors/nobody", json={"enabled": True}).status_code == 404 and c.put("/api/connectors/keyed", json={"enabled": "yes"}).status_code == 404
            assert c.delete("/api/connectors/keyed/key").json()["ok"] and not cfg["mcp_servers"]["keyed"]["headers"]
            names = [y["name"] for y in c.get("/api/connectors").json()["yours"]]
            assert isinstance(names, list)
        finally:
            cfg["mcp_servers"] = was or {}
    src = (ROOT / "agentos/mcp_client.py").read_text()
    assert 'or conf.get("signed_out"):' in src
    srv = (ROOT / "agentos/server.py").read_text()
    assert srv.index('conf.pop("signed_out", None)') < srv.index("mcp_oauth.use_origin(name, _railway_origin(request))"), "pressing Sign in ends the rest"


# ---- the page ----

def test_the_page_keeps_every_way_in_and_out():
    j = (JS / "25h-connectors.js").read_text(encoding="utf-8")
    for fn in ("mcpSignIn(", "mcpDel(", "mcpReadsPick(", "mcpConnectCurated(", "mcpPreset(", "ovGo('oversight:connections')", "connSignOut(", "connSwitch(", "docsCur=doc", "homeSay('',"):
        assert fn in j, fn
    assert "innerHTML" not in j and "method:'DELETE'" in j and "/key'" in j
    kit = (JS / "00l-kit.js").read_text(encoding="utf-8")
    assert "'/api/connectors/logo/'+encodeURIComponent(key)" in kit and "i.onerror=" in kit
    keys = set(re.findall(r"\{k:'([a-z0-9-]+)'", (JS / "16-mcp-telegram-logs.js").read_text(encoding="utf-8")))
    own = set(re.findall(r"['\"]?([a-z-]+)['\"]?:'", re.search(r"CONN_OWN=\{(.*?)\};", j)[1]))
    assert own <= keys and all(k in connlogo.SITES or k in own for k in keys), keys - own - set(connlogo.SITES)
    assert set(connectors.ASKS) <= keys | {e["key"] for e in mcp_catalog.CATALOG}
    assert {e["key"] for e in mcp_catalog.CATALOG} <= set(connectors.ASKS)


def test_typing_its_name_finds_it():
    """Asked for as "when I type higgsfield it doesn't show me that"."""
    j = (JS / "25h-connectors.js").read_text(encoding="utf-8")
    assert "connPlaces()" in (JS / "05c-placeindex.js").read_text(encoding="utf-8") and "Date.now()-CONNIDX.at>60000" in j
    assert "p.logo" in (JS / "10f-placesuggest.js").read_text(encoding="utf-8")
    import shutil
    import subprocess
    if not shutil.which("node"):
        pytest.skip("node runs the index")
    part = j[j.index("var CONN={"):j.index("function connLogo(")]
    d = {"yours": [{"name": "higgsfield", "key": "higgsfield", "title": "Higgsfield", "by": "Higgsfield AI", "words": "Signed out"}, {"name": "rain", "key": "", "title": "rain", "by": "", "words": "Sign in"}],
         "signin": [{"key": e["key"], "title": e["title"], "by": e["vendor"], "about": "x", "cat": e["category"], "page": "", "registry_name": e["registry_name"], "asks": [], "have": e["key"] == "higgsfield"} for e in mcp_catalog.CATALOG]}
    js = "var MCP_CATALOG=[{k:'notion',n:'Notion',d:'x',g:3},{k:'github',n:'GitHub',d:'x',g:2}],STORE_TAB='';const storeNeeds=()=>'';" + part + "connIndex(" + json.dumps(d) + ");console.log(JSON.stringify(CONNIDX.rows.map(r=>[r.label,r.hint,r.words])))"
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-600:]
    rows = {r[0]: r for r in json.loads(p.stdout)}
    assert rows["Higgsfield"][1] == "Yours, signed out" and rows["rain"][1] == "Yours, sign in to use it" and rows["Zerodha Kite"][1] == "Connect it" and "stocks" in rows["Zerodha Kite"][2]
    assert len(rows) == len(json.loads(p.stdout)), "once each"
