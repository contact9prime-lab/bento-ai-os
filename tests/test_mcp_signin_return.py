"""Connecting to an MCP server that signs you in, from wherever your browser is.

Reported as "connecting to Higgsfield and the others in the catalogue is not working, and it isn't
going online to find out why". Measured against the real services: Bento registered itself and
opened the real sign-in page, but told the service to send the browser back to
http://127.0.0.1:8321 whatever port it was on, an address no other computer or phone can open, so
the sign-in never finished. The page opened the sign-in tab after two awaits (Safari blocks that),
nothing in the page listened for a sign-in the server started, and a failed connection read
"ExceptionGroup: unhandled errors in a TaskGroup". Pinned here:
- the return address is the page's own https address when the machine answers to it, else loopback
  on the port this server is on, and a server already signed in keeps the one it registered with;
- a browser that can't come back pastes the address it landed on (`finish_pasted`);
- a client registered for another return address is registered again;
- a failed connection is diagnosed by asking the service, step by step, and one that only wants a
  sign-in is switched to one;
- the page opens the tab in the click, hears `mcp_oauth`, and offers Sign in after a Store install.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from agentos import mcp_oauth

JS = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text()


@pytest.fixture()
def home(tmp_path, monkeypatch):
    from agentos import config as cfgmod
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "load_config", lambda: {"port": 8321})
    monkeypatch.setenv("AGENTOS_BOUND_PORT", "18999")
    monkeypatch.setattr(mcp_oauth, "_RETURN", {})
    monkeypatch.setattr(mcp_oauth, "_pending", {})
    return tmp_path


def test_the_return_address_is_the_port_this_server_is_on_or_the_page_it_was_started_from(home, monkeypatch):
    back = mcp_oauth.redirect_uri("higgsfield", "https://mcp.higgsfield.ai/mcp", "")
    assert back == "http://127.0.0.1:18999/api/mcp/oauth/callback/higgsfield", "the real port, not 8321"
    mcp_oauth.use_origin("higgsfield", "https://bento.example.ts.net")
    assert mcp_oauth.redirect_uri("higgsfield", "https://mcp.higgsfield.ai/mcp", "") == \
        "https://bento.example.ts.net/api/mcp/oauth/callback/higgsfield"
    mcp_oauth.use_origin("higgsfield", "")
    # signed in already: the address it registered with stays, so a restart never asks again
    monkeypatch.setattr(mcp_oauth, "_read", lambda *a, **k: {
        "tokens": {"access_token": "t"}, "client": {"redirect_uris": ["https://old.example/api/mcp/oauth/callback/higgsfield"]}})
    assert mcp_oauth.redirect_uri("higgsfield", "https://mcp.higgsfield.ai/mcp", "").startswith("https://old.example/")


def test_whether_a_browser_can_follow_the_return_address_by_itself():
    assert mcp_oauth.comes_back("https://bento.example/api/mcp/oauth/callback/x", at_machine=False)
    assert mcp_oauth.comes_back("http://127.0.0.1:8321/api/mcp/oauth/callback/x", at_machine=True)
    assert not mcp_oauth.comes_back("http://127.0.0.1:8321/api/mcp/oauth/callback/x", at_machine=False)


def test_a_pasted_address_finishes_only_this_servers_waiting_sign_in(home):
    assert "isn't the address" in mcp_oauth.finish_pasted("higgsfield", "https://example.com/x?code=1")
    assert "no sign-in code" in mcp_oauth.finish_pasted(
        "higgsfield", "http://127.0.0.1:18999/api/mcp/oauth/callback/higgsfield")
    good = "http://127.0.0.1:18999/api/mcp/oauth/callback/higgsfield?code=abc&state=s1&iss=https%3A%2F%2Fi"
    assert "isn't waiting" in mcp_oauth.finish_pasted("higgsfield", good)

    async def go():
        p = mcp_oauth.Pending("higgsfield", "https://auth/x", "", "http://127.0.0.1:18999/x")
        mcp_oauth._pending[("", "higgsfield")] = p
        assert mcp_oauth.finish_pasted("higgsfield", good) == ""
        assert (p.code, p.state, p.iss) == ("abc", "s1", "https://i") and p.event.is_set()
        # another server's address is not this one's
        assert "isn't the address" in mcp_oauth.finish_pasted("canva", good)
    asyncio.run(go())


def test_a_client_registered_for_another_return_address_is_registered_again(home, monkeypatch):
    data = {"client": {"client_id": "c1", "redirect_uris": ["http://127.0.0.1:8321/api/mcp/oauth/callback/h"]}}
    monkeypatch.setattr(mcp_oauth, "_read", lambda *a, **k: data)

    async def go():
        same = mcp_oauth._Storage("h", "u", "", "http://127.0.0.1:8321/api/mcp/oauth/callback/h")
        other = mcp_oauth._Storage("h", "u", "", "https://bento.example/api/mcp/oauth/callback/h")
        assert (await same.get_client_info()).client_id == "c1"
        assert await other.get_client_info() is None
    asyncio.run(go())


def _service(routes):
    def handler(req: httpx.Request):
        for (meth, url), resp in routes.items():
            if req.method == meth and str(req.url) == url:
                return resp() if callable(resp) else resp
        return httpx.Response(404, text="not here")
    return handler


def _diagnose(monkeypatch, routes, url):
    from agentos import netguard
    monkeypatch.setattr(netguard, "client", lambda **kw: httpx.AsyncClient(
        transport=httpx.MockTransport(_service(routes)), **{k: v for k, v in kw.items() if k == "timeout"}))
    return asyncio.run(mcp_oauth.diagnose(url))


MCP = "https://mcp.svc.example/mcp"
META = "https://mcp.svc.example/.well-known/oauth-protected-resource/mcp"
ASKS = httpx.Response(401, headers={"www-authenticate": f'Bearer resource_metadata="{META}"'})


def test_a_failed_connection_is_diagnosed_step_by_step(monkeypatch):
    res = httpx.Response(200, json={"authorization_servers": ["https://auth.svc.example/_clerk"]})
    with_reg = httpx.Response(200, json={"issuer": "x", "registration_endpoint": "https://auth.svc.example/_clerk/oauth/register"})
    d = _diagnose(monkeypatch, {("POST", MCP): ASKS, ("GET", META): res,
                                ("GET", "https://auth.svc.example/.well-known/oauth-authorization-server/_clerk"): with_reg}, MCP)
    assert d["step"] == "needs_signin" and d["signin"] and "Press Sign in" in d["words"]
    d = _diagnose(monkeypatch, {("POST", MCP): ASKS, ("GET", META): res,
                                ("GET", "https://auth.svc.example/.well-known/oauth-authorization-server/_clerk"):
                                    httpx.Response(200, json={"issuer": "x"})}, MCP)
    assert d["step"] == "no_registration" and not d["signin"] and "made by hand" in d["words"]
    assert _diagnose(monkeypatch, {}, MCP)["step"] == "not_mcp"
    d = _diagnose(monkeypatch, {("POST", MCP): httpx.Response(403, text='{"error":{"code":"challenge"}}')}, MCP)
    assert d["step"] == "refused" and "browser" in d["words"]
    assert _diagnose(monkeypatch, {("POST", MCP): httpx.Response(401, text="no")}, MCP)["step"] == "needs_key"


def test_the_first_real_error_is_said_never_exceptiongroup():
    class Group(Exception):                     # BaseExceptionGroup's shape (3.10 has no builtin)
        def __init__(self, msg, excs):
            super().__init__(msg)
            self.exceptions = excs
    eg = Group("unhandled errors in a TaskGroup", [ConnectionError("TLS handshake failed")])
    assert mcp_oauth._leaf(eg) == "ConnectionError: TLS handshake failed"


def test_a_server_that_only_wants_a_sign_in_is_switched_to_one(monkeypatch, tmp_path):
    from agentos import config as cfgmod, mcp_client
    saved = []
    monkeypatch.setattr(cfgmod, "save_config", lambda cfg: saved.append(json.loads(json.dumps(cfg))))
    started = []

    async def fake_run(self, on_change):
        started.append((self.name, dict(self.conf)))
    monkeypatch.setattr(mcp_client.MCPServer, "_run", fake_run)
    cfg = {"mcp_servers": {"h": {"transport": "http", "url": MCP, "enabled": True}}}
    mgr = mcp_client.MCPManager(cfg)

    async def go():
        srv = mcp_client.MCPServer("h", cfg["mcp_servers"]["h"])
        mgr.servers["h"] = srv
        srv.status, srv.wants_signin = "error", True
        await mgr._on_change(srv)
        await asyncio.sleep(0)
        return mgr.servers["h"]
    fresh = asyncio.run(go())
    assert cfg["mcp_servers"]["h"]["auth"] == "oauth" and saved[-1]["mcp_servers"]["h"]["auth"] == "oauth"
    assert started == [("h", {"transport": "http", "url": MCP, "enabled": True, "auth": "oauth"})]
    assert fresh.status == "connecting", "started again as a sign-in"


def test_every_way_in_probes_for_a_sign_in_and_says_when_one_waits():
    src = (Path(__file__).resolve().parents[1] / "agentos" / "tools.py").read_text()
    inst = src[src.index("async def install_mcp_server"):src.index("async def delete_skill")]
    assert "asks_sign_in" in inst and "_connected_words" in inst
    words = src[src.index("async def _connected_words"):src.index("async def discover_mcp_servers")]
    assert "Sign in card is on their" in words and "replacement" in words
    server = (Path(__file__).resolve().parents[1] / "agentos" / "server.py").read_text()
    store = server[server.index('@app.post("/api/store/mcp/install")'):server.index('@app.get("/api/store/mcp/discover_more")')]
    assert "asks_sign_in" in store and '"signin"' in store
    conn = server[server.index('@app.post("/api/mcp/oauth/{name}/connect")'):server.index('@app.delete("/api/mcp/oauth/{name}")')]
    assert "use_origin(name, _railway_origin(request))" in conn and '"returns"' in conn and "/finish" in conn


def test_the_page_opens_the_tab_in_the_click_and_hears_a_sign_in_the_server_started():
    mcp = _js("16-mcp-telegram-logs.js")
    sign = mcp[mcp.index("async function mcpSignIn("):mcp.index("async function mcpSignInPaste")]
    assert sign.index("mcpSignInTab()") < sign.index("await fetch"), "Safari blocks a tab opened after an await"
    cur = mcp[mcp.index("async function mcpConnectCurated"):mcp.index("async function mcpSignIn(")]
    assert cur.index("mcpSignInTab()") < cur.index("await fetch")
    assert "if(d.returns===false){" in sign and "mcpSignInPaste(name);" in sign
    assert "'/finish'" in mcp and "function mcpOAuthEvent" in mcp
    ws = _js("09-websocket.js")
    assert "case 'mcp_oauth': if(typeof mcpOAuthEvent==='function')mcpOAuthEvent(ev)" in ws
    assert "setTimeout(()=>{if(typeof mcpConnectCurated" not in _js("24g-company.js")
    assert "if(d.signin)toast(" in _js("25-files-store.js")


# ---- finding a server: the catalogue first, and online while the index is not whole ----

def _cand(name):
    return {"registry_name": name, "name": name}


def _search_with(monkeypatch, status, local, curated, upstream):
    from agentos import mcp_store, mcp_catalog
    monkeypatch.setattr(mcp_store, "ensure_index", lambda *a, **k: False)
    monkeypatch.setattr(mcp_store, "index_status", lambda: status)
    monkeypatch.setattr(mcp_store, "search_local", lambda q, limit=30: list(local))
    monkeypatch.setattr(mcp_catalog, "search", lambda q, limit=30: list(curated))
    asked = []

    async def up(q, limit=20):
        asked.append(q)
        if isinstance(upstream, Exception):
            raise upstream
        return list(upstream)
    monkeypatch.setattr(mcp_store, "search", up)
    import asyncio
    return asyncio.run(mcp_store.search_any("q", limit=10)), asked


def test_a_whole_index_answers_without_going_online(monkeypatch):
    got, asked = _search_with(monkeypatch, {"count": 9, "complete": True},
                              [_cand("a")], [], [_cand("b")])
    assert [c["registry_name"] for c in got] == ["a"] and asked == []


def test_a_half_downloaded_index_also_asks_the_registry(monkeypatch):
    got, asked = _search_with(monkeypatch, {"count": 9, "complete": False},
                              [_cand("a")], [], [_cand("a"), _cand("b")])
    assert [c["registry_name"] for c in got] == ["a", "b"] and asked == ["q"]


def test_no_index_puts_the_catalogue_before_the_registry(monkeypatch):
    got, _ = _search_with(monkeypatch, {"count": 0, "complete": False},
                          [], [_cand("ai.higgsfield/higgsfield")],
                          [_cand("app.lookalike/x"), _cand("ai.higgsfield/higgsfield")])
    assert [c["registry_name"] for c in got] == ["ai.higgsfield/higgsfield", "app.lookalike/x"]


def test_an_unreachable_registry_still_gives_what_is_here(monkeypatch):
    got, _ = _search_with(monkeypatch, {"count": 0, "complete": False},
                          [], [_cand("c")], OSError("offline"))
    assert [c["registry_name"] for c in got] == ["c"]


# ---- coming back to an address nobody is signed in at --------------------------------------------

@pytest.fixture()
def far(tmp_path, monkeypatch):
    """A machine with an account, reached at two addresses; the cookie is only ever at one of them."""
    from fastapi.testclient import TestClient
    from agentos import remote, server, users
    users.create("ada", "ada-password-1", role="admin")
    monkeypatch.setattr(server, "_SIGNIN_FROM", {})
    monkeypatch.setattr(remote, "host_allowed", lambda cfg, h: h.split(":")[0] in ("127.0.0.1", "localhost", "testserver"))
    with TestClient(server.app, base_url="http://127.0.0.1:8321") as c:
        yield c, server
    server._SIGNIN_FROM.clear()


class _Page:
    def __init__(self, origin):
        self.headers = {"origin": origin}


BACK = "/api/mcp/oauth/callback/tuneroom?code=c%26d&state=st-1&iss=https%3A%2F%2Fx.example"


def test_a_sign_in_goes_on_to_the_address_it_was_started_from_once(far):
    """Reported with a picture of {"error":"sign in required"}: the page was at another address than 127.0.0.1."""
    c, server = far
    server._signin_from(_Page("http://localhost:8321"), "st-1")
    r = c.get(BACK, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "http://localhost:8321" + BACK and "no-store" in r.headers["cache-control"]
    r = c.get(BACK, follow_redirects=False)
    assert r.headers["location"].startswith("/login?back=%2Fapi%2Fmcp%2Foauth%2Fcallback%2Ftuneroom%3Fcode%3Dc%2526d"), "once: a second try is Bento's own sign-in"
    server._signin_from(_Page("http://127.0.0.1:8321"), "st-1")
    assert c.get(BACK, follow_redirects=False).headers["location"].startswith("/login?back="), "never to itself"


def test_nobody_elses_address_is_remembered_and_no_other_door_opens(far):
    c, server = far
    for bad in ("https://evil.example", "http://localhost:8321/x", "http://localhost:8321@evil.example", "null", "", "javascript:alert(1)"):
        server._signin_from(_Page(bad), "st-1")
        assert not server._SIGNIN_FROM, bad
    server._signin_from(_Page("http://localhost:8321"), "")
    assert not server._SIGNIN_FROM
    for i in range(200):
        server._signin_from(_Page("http://localhost:8321"), f"s{i}")
    assert len(server._SIGNIN_FROM) <= server.SIGNIN_FROM_MAX
    for m, path in (("GET", "/api/mcp"), ("POST", BACK), ("GET", "/api/mcp/oauth/callback/a/b"), ("POST", "/api/mcp/oauth/tuneroom/finish"), ("GET", "/api/cloud/railway")):
        assert c.request(m, path, follow_redirects=False).status_code == 401, (m, path)
    assert "/login?back=" in c.get("/api/cloud/railway/callback?code=x&state=y", follow_redirects=False).headers["location"]


def test_the_sign_in_page_goes_on_only_to_a_sign_ins_return():
    import re
    import shutil
    import subprocess
    login = (JS.parents[1] / "login.html").read_text()
    line = next(x for x in login.splitlines() if x.startswith("const BACK="))
    assert login.count("location.replace(BACK||") == 2
    if not shutil.which("node"):
        pytest.skip("node runs the page's line")
    tries = {BACK: BACK, "/api/cloud/railway/callback?code=1": "/api/cloud/railway/callback?code=1", "//evil.example/api/mcp/oauth/callback/x": "", "https://evil.example": "", "/api/grants": "", "javascript:alert(1)": ""}
    js = "const out=[];for(const t of " + json.dumps(list(tries)) + "){const location={search:'?back='+encodeURIComponent(t)};out.push((()=>{" + line + ";return BACK})())}console.log(JSON.stringify(out))"
    assert json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout) == list(tries.values())
    assert re.search(r"case 'mcp_oauth_done': .*mcpSignInDone\(ev\)", _js("09-websocket.js"))
