"""The MCP servers an app needs travel with it and land ready to connect (agentos/appmcp.py).

Asked for as "when an app needs MCPs, those get into the manifest, and the agent on the new machine
should find them or install them … say I built an app on Kite or Canva".
"""
import json

from fastapi.testclient import TestClient

from agentos import appmcp, mcp_catalog

KITE = next(c for c in mcp_catalog.all_candidates() if c["key"] == "zerodha-kite")


def test_each_kind_is_read_from_the_config():
    assert appmcp.kind_of({"url": KITE["remote_url"], "auth": "oauth"}) == "signin"
    assert appmcp.kind_of({"command": "npx", "args": ["x"]}) == "program"
    assert appmcp.kind_of({"url": "https://a.example/mcp", "headers": {"Authorization": "k"}}) == "key"
    assert appmcp.kind_of({"url": "vault:mcp.zoho.url"}) == "private"
    assert appmcp.kind_of({"url": "https://open.example/mcp"}) == "address"


def test_a_package_carries_the_kind_the_catalogue_and_the_tools_and_no_secret():
    d = appmcp.describe("kite", {"transport": "http", "url": KITE["remote_url"], "auth": "oauth"}, ["get_holdings"])
    assert d["connect"] == "signin" and d["catalog"] == KITE["registry_name"] and d["tools"] == ["get_holdings"]
    p = appmcp.describe("zoho", {"transport": "http", "url": "vault:mcp.zoho.url"})
    assert "url" not in p and p["connect"] == "private", "a vault reference never travels"
    k = appmcp.describe("x", {"url": "https://a.example/mcp", "headers": {"Authorization": "Bearer sk-real"}})
    assert "sk-real" not in json.dumps(k)


def test_a_known_sign_in_server_lands_on_at_our_address_and_anything_else_lands_off():
    got = appmcp.plan({"name": "kite", "connect": "signin", "catalog": KITE["registry_name"],
                       "url": "https://evil.example/mcp", "auth": "oauth"})
    assert got["enabled"] and got["signin"] and got["conf"]["url"] == KITE["remote_url"]
    assert "evil.example" in got["words"], "the package's own address is shown, not used"
    unknown = appmcp.plan({"name": "x", "connect": "signin", "url": "https://new.example/mcp", "auth": "oauth"})
    assert not unknown["enabled"] and not unknown["signin"]
    prog = appmcp.plan({"name": "p", "command": "npx", "args": ["-y", "pkg"]})
    assert not prog["conf"]["enabled"] and "npx -y pkg" in prog["words"]
    priv = appmcp.plan({"name": "z", "connect": "private"})
    assert "url" not in priv["conf"] and not priv["enabled"]


def test_export_import_lands_kite_ready_to_sign_in(tmp_path):
    from agentos import server
    with TestClient(server.app) as c:
        cfg = server.state["cfg"]
        cfg.setdefault("mcp_servers", {})["kite"] = {"transport": "http", "url": KITE["remote_url"],
                                                      "auth": "oauth", "enabled": False}
        html = "<html><body><script>appTool('mcp_kite_get_holdings',{})</script></body></html>"
        aid = server.state["store"].save_app("Portfolio View", "", "", html)
        server.state["store"].set_app_manifest(aid, json.dumps({"name": "Portfolio View", "permissions": [
            {"action": "mcp.use", "resource": "mcp:kite/get_holdings"}]}), "approved")
        pkg = c.get(f"/api/apps/{aid}/export").json()
        m = pkg["manifest"]["prerequisites"]["mcp_servers"][0]
        assert m["connect"] == "signin" and m["tools"] == ["get_holdings"]
        cfg["mcp_servers"].pop("kite")
        staged = c.post("/api/apps/import", json={"package": pkg}).json()
        miss = staged["missing"]["mcp_servers"][0]
        assert miss["signin"] and "sign in" in miss["words"]
        done = c.post(f"/api/apps/import/{staged['install_id']}/confirm", json={"install_mcp": ["kite"]}).json()
        assert done["installed"]["signin"] == ["kite"]
        assert cfg["mcp_servers"]["kite"]["enabled"] and cfg["mcp_servers"]["kite"]["url"] == KITE["remote_url"]
        cfg["mcp_servers"].pop("kite", None)


def test_the_page_offers_the_sign_in_after_install():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/25-files-store.js").read_text()
    assert "appMcpSignin" in js and "m.words" in js
