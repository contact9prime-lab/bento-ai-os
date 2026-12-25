"""The Bento Registry from a chat: search, download and check, prepare, publish, install.

Asked for as "Bento should publish the apps to the registry, so that MCP should also be there
inbuilt, and download and scan the updated build". The tools go through the Store's own routes
(registryhub.DOORS), so a chat runs the same checks the Store does. Publishing and installing are
the person's on a card that shows the check (ALWAYS_ASK, registryhub.card_text), and refused to
every principal but the person's own agent (policy._NO_REGISTRY).
"""
import asyncio
import json

from agentos import approvalcard, executors, policy, registryhub as hub, tools
from agentos.agent import UNTRUSTED_TOOLS

from test_registry_cloud import FakeHub, _signed_in  # noqa: F401
import pytest


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeHub()
    monkeypatch.setattr(hub, "_call", f)
    monkeypatch.setattr(hub, "_fetch_bytes", f.fetch)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    monkeypatch.setattr(hub, "versions", lambda kind, slug: [])
    hub._ACCESS.clear()
    hub._CARDS.clear()
    return f


def test_a_skill_goes_from_prepare_to_published_through_the_stores_own_checks(fake):
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    _signed_in(fake)
    with TestClient(servermod.app):
        store = servermod.state["store"]
        store.save_skill("Table Reader", "read tables", "# read every table in a PDF")
        tb = tools.Toolbox(servermod.state["cfg"], store)
        try:
            out = asyncio.run(tb.registry_prepare("skill", "Table Reader", "MIT"))
            assert "skill/table-reader version 1.0.0 (new to the registry)" in out and "MIT License" in out
            ack = out.split("registry_publish with ack ")[1].split(".")[0]
            body = approvalcard.card("registry_publish", {"ack": ack})["body"]
            assert "Anyone will be able to download it" in body and "MIT License" in body, \
                "the card is the report the agent read"
            done = asyncio.run(tb.registry_publish(ack, notes="first"))
            assert done.startswith("Published skill/table-reader 1.0.0"), done
            sent = json.loads(fake.last_body["package"])
            assert sent["licence"]["id"] == "MIT" and "every table" in sent["content"]
            assert "prepare it again" in asyncio.run(tb.registry_publish(ack)), "one report, one publish"
        finally:
            store.delete_skill(store.get_skill("Table Reader")["id"])


def test_a_listing_is_checked_here_before_it_is_installed(fake):
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    _signed_in(fake)
    pkg = hub.with_licence({"format": hub.KINDS["skill"], "name": "Csv Tidy", "content": "# tidy a csv"}, "Apache-2.0")
    text = hub.text_of(pkg)
    hub.publish("skill", "csv-tidy", "1.0.0", text, ack=hub.report("skill", text)["ack"])
    with TestClient(servermod.app):
        store = servermod.state["store"]
        tb = tools.Toolbox(servermod.state["cfg"], store)
        try:
            out = asyncio.run(tb.registry_check("skill/csv-tidy"))
            assert "matches the publisher's signature" in out and "Licence: Apache License 2.0" in out
            assert "Scanned here: pass" in out and not store.get_skill("Csv Tidy"), "a check installs nothing"
            sha = out.split("sha256 ")[1].split(" ")[0]
            assert "Install skill 'Csv Tidy'" in approvalcard.card("registry_install", {"sha256": sha})["body"]
            assert asyncio.run(tb.registry_install(sha)).startswith("Installed skill 'Csv Tidy'")
            assert store.get_skill("Csv Tidy")["source"].startswith("bento-registry:skill/csv-tidy@")
        finally:
            s = store.get_skill("Csv Tidy")
            if s:
                store.delete_skill(s["id"])


def test_publishing_and_installing_ask_the_person_every_time_and_nobody_else_may():
    assert {"registry_publish", "registry_install"} <= tools.ALWAYS_ASK
    assert policy.action_of("registry_publish", {"ack": "x"}) == ("registry.publish", "registry:publish")
    assert policy.action_of("registry_install", {"sha256": "x"}) == ("registry.install", "registry:install")
    for kind in ("app", "subagent", "flow", "peer", "team"):
        assert ("registry.publish", "*") in policy.BUILTIN_DENY[kind], kind
        assert ("registry.install", "*") in policy.BUILTIN_DENY[kind], kind
    tb = tools.Toolbox({}, None)
    assert tb.risk_of("registry_publish", {})[0] == "risky" and tb.risk_of("registry_install", {})[0] == "risky"
    assert {"registry_search", "registry_check", "registry_updates", "registry_prepare"} <= tools.SAFE_TOOLS
    from agentos.agent import TAINT_CARRIERS
    assert {"registry_check", "registry_updates"} <= UNTRUSTED_TOOLS and "registry_search" in TAINT_CARRIERS, \
        "a listing's words are its publisher's (a search that found none brings nobody's in: test_ordinary_jobs.py)"
    for n in executors.REGISTRY_DOOR_TOOLS:
        assert n in executors.DOOR_TOOLS, "a forwarded lead (Claude Code) reaches them over the team door"
    names = {s["name"] for s in tools.TOOL_SCHEMAS}
    assert set(executors.REGISTRY_DOOR_TOOLS) <= names


def test_nothing_checked_means_a_card_that_says_so_and_a_refusal():
    hub._CARDS.clear()
    assert "check it again first" in hub.card_text("install", "nope")
    tb = tools.Toolbox({}, None)
    assert "check it again" in asyncio.run(tb.registry_install("nope"))
    assert tools._next_version("1.2.3") == "1.2.4" and tools._next_version("") == "1.0.0"
    assert tools._next_version("2") == "2.0.1"
