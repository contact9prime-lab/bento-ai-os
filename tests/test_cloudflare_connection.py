"""The Cloudflare connection: linked Bentos reach each other through a relay in the person's own
Cloudflare account, with neither side opening a port (agentos/cfrelay.py, relay/cloudflare).

Asked for as "lets build the cloudflare connection … Tailscale is a local network connection, the
cloudflare will require special handling". These run against packaging/dev/cf-relay/standin.py, which
speaks the Worker's protocol. What they defend: the link's own TLS runs inside, end to end, so a
pinned certificate is still the only way past the door; a relay is claimed once; the door code keeps
strangers out; and an address heard through a relay is never an address to move a link to.
"""
import asyncio
import importlib.util
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))

from agentos import cfrelay, teamlink                                   # noqa: E402
from test_teamlink import _machine                                       # noqa: E402

_spec = importlib.util.spec_from_file_location("standin", ROOT / "packaging/dev/cf-relay/standin.py")
standin = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(standin)


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


async def _relay():
    import uvicorn
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(standin.make_app(), host="127.0.0.1", port=port, log_level="error",
                                        lifespan="off"))
    task = asyncio.ensure_future(srv.serve())
    for _ in range(100):
        if srv.started:
            break
        await asyncio.sleep(0.05)
    return f"http://127.0.0.1:{port}", srv, task


def test_addresses_and_claims_are_read_strictly():
    assert cfrelay.is_address("cf:bento-relay.ada.workers.dev/" + "a" * 24)
    assert not cfrelay.is_address("cf:evil.dev/../x") and not cfrelay.is_address("cf:host/short")
    with pytest.raises(ValueError):
        cfrelay.base_of("http://relay.example.com")          # plain http only on this machine
    assert cfrelay.base_of("https://Bento-Relay.ada.workers.dev/x") == "https://bento-relay.ada.workers.dev"
    assert "deploy.workers.cloudflare.com" in cfrelay.deploy_url({}) and "relay/cloudflare" in cfrelay.deploy_url({})
    inv = teamlink.parse_invite("bento://link/cf:r.ada.workers.dev/" + "d" * 24 + ":0/" + "c" * 20 + "#" + "f" * 64)
    assert inv["host"].startswith("cf:") and inv["port"] == 0
    assert teamlink.parse_address("cf:r.ada.workers.dev/" + "d" * 24) == ("cf:r.ada.workers.dev/" + "d" * 24, 0)


def test_a_link_runs_through_two_relays_with_no_port_open_and_its_tls_end_to_end(tmp_path, monkeypatch):
    from agentos import executors
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg, requested="": "aria")
    A = _machine(tmp_path / "office", "office")
    B = _machine(tmp_path / "home", "home")

    async def go():
        ra, srv_a, ta = await _relay()
        rb, srv_b, tb = await _relay()
        out = {}
        try:
            # each machine claims its own relay; nothing listens on a port
            ca, cb = await asyncio.to_thread(cfrelay.claim, ra), await asyncio.to_thread(cfrelay.claim, rb)
            with pytest.raises(ValueError, match="already claimed"):
                await asyncio.to_thread(cfrelay.claim, ra)
            A["cfg"]["cloudflare"] = {"url": ca["url"], "door": ca["door"], "owner": "vault:x"}
            B["cfg"]["cloudflare"] = {"url": cb["url"], "door": cb["door"], "owner": "vault:x"}
            with teamlink.at(A["home"]):
                A["lst"] = teamlink.Listener(A["cfg"])
                ha = cfrelay.Host(ca["url"], ca["secret"], A["lst"].take_relayed)
                ha.start()
            with teamlink.at(B["home"]):
                B["lst"] = teamlink.Listener(B["cfg"])
                hb = cfrelay.Host(cb["url"], cb["secret"], B["lst"].take_relayed)
                hb.start()
            for _ in range(100):
                if ha.connected and hb.connected:
                    break
                await asyncio.sleep(0.05)
            assert ha.connected and hb.connected
            assert A["lst"].server is None and B["lst"].server is None, "no port was opened"
            u = await asyncio.to_thread(cfrelay.usage, ca["url"], ca["secret"])
            assert u["ok"] and u["host"]
            with teamlink.at(A["home"]):
                inv = teamlink.invite("", "machine", address=cfrelay.address(A["cfg"]), cfg=A["cfg"])
            assert inv["via"] == "cloudflare" and ":0/" in inv["invite"]
            with teamlink.at(B["home"]):
                out["link"] = await teamlink.join(inv["invite"], "", cfg=B["cfg"],
                                                  relay=cfrelay.address(B["cfg"]))
                out["b_to_a"] = await teamlink.call(teamlink.find("", "office"), {"op": "hello"})
            with teamlink.at(A["home"]):
                out["a_to_b"] = await teamlink.call(teamlink.find("", "home"), {"op": "hello"})
                out["a_link"] = teamlink.find("", "home")
            # a stranger with the door code but no pinned certificate gets nowhere past the door
            with teamlink.at(B["home"]):
                real = next(x for x in teamlink._load()["links"] if x["label"] == "office")
            with teamlink.at(tmp_path / "stranger"):
                # it trusts A's real CA, so its TLS reaches A's door; its own certificate is unknown there
                fake = {**real, "label": "office"}
                out["stranger"] = await teamlink.call(fake, {"op": "hello"})
            out["usage"] = await asyncio.to_thread(cfrelay.usage, ca["url"], ca["secret"])
            # a wrong door code is refused by the relay
            bad = "cf:" + ca["url"].split("//")[1] + "/" + "z" * 24
            with pytest.raises(ConnectionError):
                await cfrelay.dial(bad)
        finally:
            await ha.stop()
            await hb.stop()
            srv_a.should_exit = srv_b.should_exit = True
            await asyncio.gather(ta, tb, return_exceptions=True)
        return out

    out = asyncio.run(go())
    assert out["link"]["url"].startswith("cf:") and out["link"]["label"] == "office"
    assert out["b_to_a"].get("ok") and out["b_to_a"].get("name") == "office", out["b_to_a"]
    assert out["a_link"]["url"].startswith("cf:"), "the host records the joiner's relay, so it can reach back"
    assert out["a_to_b"].get("ok") and out["a_to_b"].get("name") == "home", out["a_to_b"]
    assert not out["stranger"].get("ok") and "error" in out["stranger"], out["stranger"]
    assert out["usage"]["opened_today"] >= 3, "the join, the hello and the stranger all went through the relay"


def test_an_address_heard_through_a_relay_never_moves_a_link(tmp_path):
    with teamlink.at(tmp_path / "m"):
        d = teamlink._load()
        teamlink._add_link(d, kind="machine", owner="", label="x", peer_ca="c", peer_host_fp="f" * 64,
                           url="192.168.1.20:8322")
        teamlink._save(d)
        assert teamlink.note_seen("f" * 64, "cf:203.0.113.9") is None
        assert teamlink.find("", "x")["url"] == "192.168.1.20:8322"
