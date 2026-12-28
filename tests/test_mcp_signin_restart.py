"""A signed-in MCP server stays signed in over a restart of Bento.

Reported as "every time I restart the service, why does INDmoney or some MCP need to be re-initiated".
A real tool server and, on another address, a real sign-in server: the access token has run out while
Bento was stopped, and the start after it must renew it with the refresh token and ask nobody."""
import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pytest

from agentos import mcp_client, mcp_oauth, vault

pytestmark = pytest.mark.skipif(not mcp_oauth.HAVE_OAUTH, reason="this MCP SDK has no OAuth")


class _Http(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _say(self, code, body=None, **heads):
        raw = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in heads.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()


@pytest.fixture()
def service():
    """{url, good, asked}: `good` is the access token it takes now, `asked` what the sign-in server was asked."""
    s = {"good": "fresh", "asked": [], "wrong_door": 0, "refresh": 200, "seen": []}

    class Sign(_Http):
        def do_GET(self):
            if self.path.startswith("/.well-known/oauth-authorization-server"):
                a = s["auth"]
                return self._say(200, {"issuer": a, "authorization_endpoint": a + "/ask", "token_endpoint": a + "/oauth/renew",
                                       "registration_endpoint": a + "/register", "response_types_supported": ["code"],
                                       "code_challenge_methods_supported": ["S256"]})
            self._say(404)

        def do_POST(self):
            q = {k: v[0] for k, v in parse_qs(self._body()).items()}
            s["asked"].append((self.path, q))
            if self.path != "/oauth/renew" or q.get("grant_type") != "refresh_token" or s["refresh"] != 200:
                return self._say(400, {"error": "invalid_grant"})
            self._say(200, {"access_token": "fresh", "token_type": "Bearer", "expires_in": 3600, "refresh_token": "second"})

    class Tools(_Http):
        def do_GET(self):
            if self.path.startswith("/.well-known/oauth-protected-resource"):
                return self._say(200, {"resource": s["url"], "authorization_servers": [s["auth"]]})
            self._say(405)

        def do_DELETE(self):
            self._say(200)

        def do_POST(self):
            m = json.loads(self._body() or "{}") if self.path == "/mcp" else {}
            if self.path != "/mcp":
                s["wrong_door"] += 1
                return self._say(404)
            tok = (self.headers.get("Authorization") or "").replace("Bearer ", "")
            s["seen"].append(tok)
            if tok != s["good"]:
                return self._say(401, {"error": "invalid_token"}, WWW_Authenticate=f'Bearer resource_metadata="{s["base"]}/.well-known/oauth-protected-resource/mcp"')
            if "id" not in m:
                return self._say(202)
            r = {"initialize": {"protocolVersion": (m.get("params") or {}).get("protocolVersion") or "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "funds", "version": "1"}},
                 "tools/list": {"tools": [{"name": "holdings", "description": "What you hold", "inputSchema": {"type": "object", "properties": {}}}]}}.get(m.get("method"), {})
            self._say(200, {"jsonrpc": "2.0", "id": m["id"], "result": r})

    a, b = (ThreadingHTTPServer(("127.0.0.1", 0), h) for h in (Sign, Tools))
    for x in (a, b):
        threading.Thread(target=x.serve_forever, daemon=True).start()
    s["auth"], s["base"] = f"http://127.0.0.1:{a.server_port}", f"http://127.0.0.1:{b.server_port}"
    s["url"] = s["base"] + "/mcp"
    yield s
    a.shutdown()
    b.shutdown()


def _kept(url, age, expires_in=3600, **more):
    """What a sign-in made `age` seconds ago left behind."""
    back = "http://127.0.0.1:8321/api/mcp/oauth/callback/funds"
    t = {"access_token": "old", "token_type": "Bearer", "refresh_token": "first", **({"expires_in": expires_in} if expires_in else {})}
    mcp_oauth._write("funds", url, {"tokens": t, "updated_at": time.time() - age,
                                    "client": {"client_id": "bento-1", "redirect_uris": [back], "token_endpoint_auth_method": "none"}, **more})


async def _start(url, secs=8):
    srv, seen = mcp_client.MCPServer("funds", {"transport": "http", "url": url, "auth": "oauth"}), asyncio.Event()

    async def changed(_):
        seen.set()
    srv.task = asyncio.create_task(srv._run(changed))
    try:
        await asyncio.wait_for(seen.wait(), secs)
    except asyncio.TimeoutError:
        pass
    status, error, tools = srv.status, srv.error, [t["name"] for t in srv.tools]
    srv._closed.set()
    srv.task.cancel()
    await asyncio.gather(srv.task, return_exceptions=True)
    return status, error, tools


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    asked = []
    monkeypatch.setattr(mcp_oauth, "_open_browser", lambda url: asked.append(url) or False)
    monkeypatch.setattr(mcp_oauth, "AUTH_TIMEOUT", 1.0)
    yield asked
    mcp_oauth.forget("funds")


def test_a_token_that_ran_out_while_bento_was_stopped_is_renewed_and_nobody_is_asked(service, quiet):
    _kept(service["url"], age=9000)
    status, error, tools = asyncio.run(_start(service["url"]))
    assert (status, tools) == ("connected", ["holdings"]), error
    assert not quiet, "it started a new sign-in"
    path, q = service["asked"][0]
    assert path == "/oauth/renew" and q["refresh_token"] == "first" and q["client_id"] == "bento-1"
    assert not service["wrong_door"], "the renewal went to the tool server, not the sign-in server"
    assert "old" not in service["seen"], "a token known to have run out isn't sent"
    now = mcp_oauth._read("funds", service["url"])
    assert now["tokens"]["refresh_token"] == "second" and now["found"]["server"]["token_endpoint"].endswith("/oauth/renew")


def test_the_next_start_knows_where_to_renew_without_asking_again(service, quiet):
    _kept(service["url"], age=9000)
    asyncio.run(_start(service["url"]))
    raw = mcp_oauth._read("funds", service["url"])
    mcp_oauth._write("funds", service["url"], {**raw, "updated_at": time.time() - 9000})
    service["seen"].clear()
    status, error, _ = asyncio.run(_start(service["url"]))
    assert status == "connected", error
    assert "" not in service["seen"], "it had to ask the server where sign-ins are renewed, though it was written down"
    assert service["asked"][-1][1]["refresh_token"] == "second" and not quiet


def test_a_token_still_good_is_used_as_it_is(service, quiet):
    service["good"] = "old"
    _kept(service["url"], age=60)
    status, error, _ = asyncio.run(_start(service["url"]))
    assert status == "connected", error
    assert not service["asked"] and not quiet


def test_a_token_that_never_said_how_long_it_lasts_is_tried_when_it_cant_be_renewed(service, quiet):
    service.update(good="old", refresh=400)
    _kept(service["url"], age=9000, expires_in=None)
    status, error, _ = asyncio.run(_start(service["url"]))
    assert status == "connected", error
    assert service["asked"] and not quiet


def test_a_sign_in_the_service_ended_asks_the_person(service, quiet):
    service["refresh"] = 400
    _kept(service["url"], age=9000)
    status, _, _ = asyncio.run(_start(service["url"]))
    assert status == "error"
    assert "refresh_token" in mcp_oauth._read("funds", service["url"])["tokens"] or quiet


def test_a_sign_in_the_vault_cant_open_yet_is_waited_for_and_never_overwritten(service, quiet, monkeypatch):
    """With accounts, a secret kept for while you're signed in can't be opened at start. That read as no sign-in,
    and the first step of a new one was written over the tokens."""
    _kept(service["url"], age=60)
    real = vault.get
    monkeypatch.setattr(vault, "get", lambda *a, **k: "")
    status, error, _ = asyncio.run(_start(service["url"]))
    assert status == "error" and "while you're signed in" in error, error
    assert mcp_oauth.has_tokens("funds", service["url"]) and not quiet and not service["asked"]
    monkeypatch.setattr(vault, "get", real)
    service["good"] = "old"
    assert asyncio.run(_start(service["url"]))[0] == "connected", "it connects once the vault opens"
