"""Registries a person adds beside the Bento Registry (agentos/regsources.py).

Asked for as "an option to get GitHub into the registry of the tools, so they can add their own
repo as a registry, or other registries, and give a warning". A GitHub repository or an https
address with a bento-registry.json; adding one needs the warning ticked; a GitHub source is read at
one commit; every file is checked here (its hash, its signature when it has one, the leak report)
and pinned to where it came from; updates are found there too. Nothing installs from here.
"""

import base64
import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from agentos import appupdates, regsources, registryhub as hub

ROOT = Path(__file__).resolve().parent.parent
COMMIT = "c0ffee" + "0" * 34


class FakeWeb:
    """GitHub's commits API, raw.githubusercontent.com and one https host, from a dict."""

    def __init__(self):
        self.files = {}
        self.asked = []

    def __call__(self, url, limit, accept="", src=None):
        self.asked.append(url)
        if url.startswith("https://api.github.com/repos/ada/tools/commits/"):
            return COMMIT.encode()
        if url not in self.files:
            raise regsources.SourceError("nothing is there (404)", 404)
        data = self.files[url]
        if len(data) > limit:
            raise regsources.SourceError("too big")
        return data


def _skill(name, content, version):
    return json.dumps({"format": hub.KINDS["skill"], "name": name, "content": content, "version": version}).encode()


def _publish(web, items, base=f"https://raw.githubusercontent.com/ada/tools/{COMMIT}/", name="Ada's tools", key=None):
    rows = []
    for it in items:
        data = it.pop("data")
        web.files[base + it["file"]] = data
        row = {**it, "sha256": it.get("sha256") or hashlib.sha256(data).hexdigest()}
        if key:
            row["public_key"] = base64.b64encode(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
            row["signature"] = base64.b64encode(key.sign(("sha256:" + hashlib.sha256(data).hexdigest()).encode())).decode()
        rows.append(row)
    web.files[base + regsources.INDEX] = json.dumps({"format": regsources.FORMAT, "name": name, "items": rows}).encode()


@pytest.fixture
def web(monkeypatch, tmp_path):
    w = FakeWeb()
    monkeypatch.setattr(regsources, "_get", w)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    regsources._CACHE.clear()
    return w


def test_a_source_is_named_as_a_repository_or_an_https_address():
    assert regsources.parse_where("ada/tools")["where"] == "ada/tools"
    assert regsources.parse_where("https://github.com/ada/tools/tree/v2")["ref"] == "v2"
    assert regsources.parse_where("github.com/ada/tools.git")["repo"] == "tools"
    u = regsources.parse_where("https://example.org/reg")
    assert u["type"] == "url" and u["url"] == "https://example.org/reg/bento-registry.json"
    for bad in ("http://example.org/reg", "", "not a repo", "https://user:pw@example.org/x.json"):
        with pytest.raises(regsources.SourceError):
            regsources.parse_where(bad)


def test_adding_needs_the_warning_ticked_and_reads_it_at_one_commit(web):
    _publish(web, [{"kind": "skill", "slug": "pdf-tables", "name": "PDF tables", "version": "1.0.0",
                    "file": "skills/pdf-tables.json", "data": _skill("PDF tables", "v1", "1.0.0")},
                   # each of these is left out, and counted
                   {"kind": "skill", "slug": "escape", "version": "1.0.0", "file": "../../etc/x.json", "data": b"{}"},
                   {"kind": "rootkit", "slug": "nope", "version": "1.0.0", "file": "a.json", "data": b"{}"},
                   {"kind": "skill", "slug": "bad", "version": "one", "file": "b.json", "data": b"{}"}])
    cfg = {}
    with pytest.raises(regsources.SourceError, match="tick"):
        regsources.add(cfg, "ada/tools")
    assert not regsources.sources(cfg)
    out = regsources.add(cfg, "ada/tools", understood=True)
    assert out["count"] == 1 and out["dropped"] == 3 and out["commit"] == COMMIT
    assert out["source"]["name"] == "Ada's tools"
    # the index came from the commit, never from a branch name
    assert f"https://raw.githubusercontent.com/ada/tools/{COMMIT}/bento-registry.json" in web.asked
    with pytest.raises(regsources.SourceError, match="already"):
        regsources.add(cfg, "ada/tools", understood=True)
    # a repository with no index is refused before it's kept
    with pytest.raises(regsources.SourceError, match="no bento-registry.json"):
        regsources.add(cfg, "https://example.org/empty", understood=True)
    assert len(regsources.sources(cfg)) == 1


def test_a_file_is_checked_here_and_pinned_to_where_it_came_from(web):
    key = Ed25519PrivateKey.generate()
    _publish(web, [{"kind": "skill", "slug": "pdf-tables", "name": "PDF tables", "version": "1.0.0",
                    "file": "skills/pdf-tables.json", "data": _skill("PDF tables", "v1", "1.0.0")}], key=key)
    cfg = {}
    sid = regsources.add(cfg, "ada/tools", understood=True)["source"]["id"]
    got = regsources.fetch(cfg, sid, "skill", "pdf-tables")
    assert got["signed"] and got["key_id"].startswith("bm-") and got["source"] == sid
    assert got["pin_status"] == "first-install" and got["local"]["ok"]

    class St:
        skills = {}
        def get_skill(self, n): return self.skills.get(n)
        def save_skill(self, n, d, c, source=""): self.skills[n] = {"content": c, "source": source}
    hub.install_checked(got, St(), cfg)
    pin = cfg["registry"]["hub"]["skill/pdf-tables"]
    assert pin["from"] == sid and pin["source"] == "src:" + sid
    # the same name arriving from the Bento Registry is a changed source, said out loud
    from agentos import appregistry
    assert appregistry.tofu_check(cfg["registry"]["hub"], "skill/pdf-tables", "bento-registry", got["key_id"])[0] == "changed-source"
    # a file that isn't what the index says is refused
    web.files[f"https://raw.githubusercontent.com/ada/tools/{COMMIT}/skills/pdf-tables.json"] = _skill("PDF tables", "evil", "1.0.0")
    with pytest.raises(regsources.SourceError, match="doesn't match the registry's own record"):
        regsources.fetch(cfg, sid, "skill", "pdf-tables")


def test_a_bad_signature_refuses_and_unsigned_says_so(web):
    key, other = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    data = _skill("T", "v1", "1.0.0")
    _publish(web, [{"kind": "skill", "slug": "tt", "version": "1.0.0", "file": "t.json", "data": data}], key=key)
    idx = json.loads(web.files[f"https://raw.githubusercontent.com/ada/tools/{COMMIT}/bento-registry.json"])
    idx["items"][0]["signature"] = base64.b64encode(other.sign(("sha256:" + hashlib.sha256(data).hexdigest()).encode())).decode()
    web.files[f"https://raw.githubusercontent.com/ada/tools/{COMMIT}/bento-registry.json"] = json.dumps(idx).encode()
    cfg = {}
    sid = regsources.add(cfg, "ada/tools", understood=True)["source"]["id"]
    with pytest.raises(regsources.SourceError, match="signature"):
        regsources.fetch(cfg, sid, "skill", "tt")
    regsources._CACHE.clear()
    _publish(web, [{"kind": "skill", "slug": "tt", "version": "1.0.0", "file": "t.json", "data": data}])
    got = regsources.fetch(cfg, sid, "skill", "tt")
    assert not got["signed"] and "Not signed" in got["signed_words"] and got["warning"] == regsources.WARNING


def test_updates_are_found_in_the_registry_it_came_from(web, tmp_path, monkeypatch):
    _publish(web, [{"kind": "skill", "slug": "pdf-tables", "name": "PDF tables", "version": "1.0.0",
                    "file": "skills/pdf-tables-1.0.0.json", "data": _skill("PDF tables", "v1", "1.0.0")}])
    cfg = {}
    sid = regsources.add(cfg, "ada/tools", understood=True)["source"]["id"]
    got = regsources.fetch(cfg, sid, "skill", "pdf-tables")

    class St:
        skills = {}
        def get_skill(self, n): return self.skills.get(n)
        def save_skill(self, n, d, c, source=""): self.skills[n] = {"content": c, "source": source}
        def list_apps(self): return []
    st = St()
    hub.install_checked(got, st, cfg)
    monkeypatch.setattr(hub, "_call", lambda *a, **k: [])          # the Bento Registry has nothing of it
    assert appupdates.check(cfg, st, now=1000, force=True)["available"] == []
    _publish(web, [{"kind": "skill", "slug": "pdf-tables", "name": "PDF tables", "version": "1.1.0",
                    "notes": "Keeps merged headers", "file": "skills/pdf-tables-1.1.0.json",
                    "data": _skill("PDF tables", "v2", "1.1.0")}])
    (u,) = appupdates.check(cfg, st, now=2000, force=True)["available"]
    assert u["latest"] == "1.1.0" and u["source"] == sid and u["source_name"] == "Ada's tools"
    assert u["first"] == "Keeps merged headers" and u["publisher"] == "", "no publisher named: the source is said once, as from"
    # the update is the same checked fetch, then the same door
    new = regsources.fetch(cfg, sid, "skill", "pdf-tables")
    assert hub.install_checked(new, st, cfg, update=True)["updated"] and st.skills["PDF tables"]["content"] == "v2"
    assert appupdates.available(cfg, st) == []
    # a removed source stops being asked, and what came from it stays
    regsources.remove(cfg, sid)
    assert regsources.latest(cfg, sid, "skill", "pdf-tables") is None and "PDF tables" in st.skills


def test_bento_registry_index_makes_a_registry_from_a_folder(web, tmp_path):
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "pdf-tables-1.0.0.json").write_bytes(_skill("PDF tables", "v1", "1.0.0"))
    (tmp_path / "skills" / "pdf-tables-1.1.0.json").write_bytes(_skill("PDF tables", "v2", "1.1.0"))
    (tmp_path / "notes.json").write_text('{"not": "a package"}')
    out = regsources.build_index(tmp_path, "Mine", sign=True)
    (it,) = out["index"]["items"]
    assert it["version"] == "1.1.0" and it["file"] == "skills/pdf-tables-1.1.0.json" and it["signature"]
    assert out["skipped"] == ["notes.json: not a Bento package"]
    # and what it wrote is read back by a Bento that adds it
    base = "https://example.org/mine/"
    web.files[base + regsources.INDEX] = json.dumps(out["index"]).encode()
    web.files[base + it["file"]] = (tmp_path / it["file"]).read_bytes()
    cfg = {}
    sid = regsources.add(cfg, base, understood=True)["source"]["id"]
    assert regsources.fetch(cfg, sid, "skill", "pdf-tables")["signed"]


def test_no_agent_reaches_it_and_every_face_has_it():
    for f in ("tools.py", "agent.py", "executors.py"):
        assert "regsources" not in (ROOT / "agentos" / f).read_text(), f
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert 'id="reg-src-ok"' in js and "understood:ok.checked" in js, "the warning is ticked before adding"
    assert "source:it.source||''" in js
    srv = (ROOT / "agentos/server.py").read_text()
    assert '"registry.source"' in srv, "every add and remove is a ledger row"
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'input("type add to add it: ")' in main and '"add-source"' in main and '"index"' in main
