"""A scene in the registry: one World somebody designed, as data (scenepack.py). Asked for as
"I should be able to create scenes and publish the scenes to registry", and with it a company
that opens on a World of its own."""

import copy
import json
from pathlib import Path

import pytest

from agentos import appupdates, company, scenepack
from agentos import registryhub as hub
from agentos import world as worldmod
from agentos.memory import Store

SRC = Path(__file__).resolve().parent.parent / "agentos" / "ui" / "src"


def _bakery(store, name="Night Bakery"):
    """A world of the person's own: the canal town at night, in snow, renamed."""
    base = next(w for w in worldmod.BUILTIN if w["kit"] == "canal")
    d = {k: copy.deepcopy(base[k]) for k in scenepack.FIELDS}
    d.update(name=name, blurb="Bread rises at 3am.",
             scene={"time": "night", "weather": "snow", "accent": "blue", "props": ["houses", "lanterns"]})
    saved, dropped = worldmod.save_custom(store, d)
    assert not dropped
    return saved


def _got(pkg, slug="night-bakery", version="1.0.0"):
    text = hub.text_of(pkg)
    import hashlib
    return {"kind": "scene", "slug": slug, "version": version, "package": pkg, "name": pkg["name"],
            "sha256": hashlib.sha256(text.encode()).hexdigest(), "key_id": "k1", "publisher": "ada"}


def test_a_world_of_your_own_travels_as_data_and_nothing_that_happened_in_it_goes(tmp_path):
    store = Store(tmp_path / "a.db")
    w = _bakery(store)
    store.world_put(w["id"], state=json.dumps({"agents": {"@agent": {"points9431": 40, "why": ["zz-only-here"]}}}))
    pkg = scenepack.export(store, w["id"])
    assert pkg["format"] == hub.KINDS["scene"] == scenepack.FORMAT
    assert pkg["name"] == "Night Bakery" and pkg["description"] == "Bread rises at 3am."
    assert set(pkg["world"]) == set(scenepack.FIELDS), "the id, the built-in mark and the state never travel"
    assert pkg["world"]["scene"]["weather"] == "snow" and pkg["world"]["scene"]["props"] == ["houses", "lanterns"]
    text = hub.text_of(pkg)
    assert "zz-only-here" not in text and "points9431" not in text
    # by its name too, as the terminal and a chat give it
    assert scenepack.export(store, "night bakery")["world"] == pkg["world"]
    assert [r["id"] for r in scenepack.publishable(store)] == [w["id"]]


def test_a_built_in_world_is_bentos_until_you_redesign_it(tmp_path):
    store = Store(tmp_path / "a.db")
    with pytest.raises(ValueError, match="ships with Bento"):
        scenepack.export(store, "lantern-canal")
    assert scenepack.publishable(store) == []
    worldmod.set_scene(store, "lantern-canal", {"weather": "rain", "accent": "violet"})
    row = scenepack.publishable(store)[0]
    assert row["id"] == "lantern-canal" and row["name"] == "Lantern Canal, redesigned"
    pkg = scenepack.export(store, "lantern-canal")
    assert pkg["name"] == "Lantern Canal, redesigned" and pkg["world"]["scene"]["weather"] == "rain"
    with pytest.raises(ValueError, match="no world called"):
        scenepack.export(store, "nowhere")


def test_a_strangers_scene_is_read_through_the_worlds_own_reader(tmp_path):
    store = Store(tmp_path / "a.db")
    pkg = scenepack.export(store, _bakery(store)["id"])
    bad = copy.deepcopy(pkg)
    bad["world"]["kit"] = "volcano"
    bad["world"]["scene"]["weather"] = "lava"
    bad["world"]["scene"]["shader"] = "void main(){}"
    bad["world"]["script"] = "alert(1)"
    bad["world"]["id"] = "lantern-canal"
    bad["world"]["emotions"][0]["expression"] = "explode"
    d, dropped = scenepack.read(bad)
    said = " | ".join(dropped)
    for word in ("volcano", "lava", "shader", "script", "'id'", "explode"):
        assert word in said, (word, said)
    assert d["kit"] == "canal" and "shader" not in d["scene"] and "script" not in d
    assert d["id"] != "lantern-canal", "a package never names the world it lands as"
    with pytest.raises(ValueError, match="isn't a scene"):
        scenepack.read({"format": "bento-skill/1", "world": {}})
    with pytest.raises(ValueError, match="no world in it"):
        scenepack.read({"format": scenepack.FORMAT})
    with pytest.raises(ValueError, match="two emotions"):
        scenepack.read({"format": scenepack.FORMAT, "world": {"name": "Empty", "kit": "canal"}})
    # the publish check refuses what the reader would drop, so a hand-made file can't promise more
    rep = hub.report("scene", hub.text_of(bad), bad)
    assert not rep["ok"] and any("can't carry" in b["what"] for b in rep["blocking"])


def test_preview_is_what_install_makes_and_nothing_of_yours_is_replaced(tmp_path):
    a, b = Store(tmp_path / "a.db"), Store(tmp_path / "b.db")
    pkg = scenepack.export(a, _bakery(a)["id"])
    mine = _bakery(b)                                   # the same name is already here
    worldmod.set_scene(b, mine["id"], {"weather": "petals"})
    pv = scenepack.preview(b, pkg)
    assert pv["name"] == "Night Bakery 2" and pv["renamed"] and pv["fits"]
    assert pv["kit_name"] == "Canal town" and any("snow" in w for w in pv["words"])
    assert b.world_row(pv["id"]) is None, "a preview writes nothing"
    made = scenepack.install(b, pkg)
    assert (made["world"]["name"], made["world"]["id"]) == (pv["name"], pv["id"])
    assert worldmod.world(b, mine["id"])["scene"]["weather"] == "petals", "yours is as it was"
    assert worldmod.world(b, pv["id"])["scene"]["weather"] == "snow"
    assert worldmod.live_world("") == "", "it never opens by itself"
    # a full list refuses in a sentence, in the preview and at the install
    for i in range(worldmod.MAX_WORLDS):
        try:
            _bakery(b, f"Filler {i}")
        except ValueError:
            break
    pv = scenepack.preview(b, pkg)
    assert not pv["fits"] and "Delete one first" in pv["why_not"]
    with pytest.raises(ValueError, match="Delete one first"):
        scenepack.install(b, pkg)


def test_the_registry_knows_the_kind_installs_it_and_updates_only_its_own_world(tmp_path):
    a, b, cfg = Store(tmp_path / "a.db"), Store(tmp_path / "b.db"), {}
    assert hub.parse_ref("scene/night-bakery@1.2") == ("scene", "night-bakery", "1.2")
    assert hub.KIND_WORDS["scene"] == "Scene" and "scene" in appupdates.UPDATABLE
    w = _bakery(a)
    pkg = hub.with_licence(hub.package("scene", a, {}, name=w["id"]), "MIT")
    rep = hub.report("scene", hub.text_of(pkg), pkg)
    assert rep["ok"], rep["blocking"]
    assert rep["scene_kit"] == "canal" and any(s.startswith("Setting: Canal town") for s in rep["scene_words"])
    with pytest.raises(hub.HubError, match="ships with Bento"):
        hub.package("scene", a, {}, name="lantern-canal")

    out = hub.install_checked(_got(pkg), b, cfg)
    wid = out["world"]["id"]
    assert out["ok"] and not out["updated"] and "World's list" in out["installed"]
    assert cfg["registry"]["hub"]["scene/night-bakery"]["local"] == wid
    assert [r["kind"] for r in appupdates.installed(cfg, b)] == ["scene"]
    # what happened in it here, and the name the person sees, outlive an update
    b.world_put(wid, state=json.dumps({"agents": {"@agent": {"xp": 12}}}))
    worldmod.set_scene(a, w["id"], {"weather": "fireflies"})
    v2 = hub.with_licence(hub.package("scene", a, {}, name=w["id"]), "MIT")
    out = hub.install_checked(_got(v2, version="1.1.0"), b, cfg, update=True)
    assert out["updated"] and out["world"]["id"] == wid
    assert worldmod.world(b, wid)["scene"]["weather"] == "fireflies"
    assert json.loads(b.world_row(wid)["state"])["agents"]["@agent"]["xp"] == 12
    assert len([x for x in worldmod.worlds(b) if not x.get("builtin")]) == 1, "an update makes no second world"
    # a world deleted since is nothing to update, and is no longer offered one
    worldmod.delete_custom(b, wid)
    assert appupdates.installed(cfg, b) == []
    with pytest.raises(hub.HubError, match="nothing to update"):
        hub.install_checked(_got(v2, version="1.2.0"), b, cfg, update=True)
    # never an update of something that was not installed from a listing
    with pytest.raises(hub.HubError, match="wasn't installed"):
        hub.install_checked(_got(v2, slug="other"), b, cfg, update=True)


def test_a_company_can_open_on_a_world_of_its_own():
    cfg = {"company": {"name": "Forgeline", "id": "forgeline"}}
    got = company.set_desktop(cfg, "forgeline", {"scene": "world", "world": "night-bakery"})
    assert (got["scene"], got["world"]) == ("world", "night-bakery")
    assert cfg["company"]["desktop"] == {"scene": "world", "world": "night-bakery", "kept": True}
    assert company.companies(cfg)[0]["world"] == "night-bakery"
    # a world means nothing with another scene, and never outlives the World scene
    got = company.set_desktop(cfg, "forgeline", {"scene": "mind"})
    assert got["world"] == "" and "world" not in cfg["company"]["desktop"]
    got = company.set_desktop(cfg, "forgeline", {"world": "night-bakery"})
    assert got["world"] == ""
    with pytest.raises(ValueError, match="named by its id"):
        company.set_desktop(cfg, "forgeline", {"scene": "world", "world": "../etc"})
    assert company.desktop_of({"desktop": {"scene": "world", "world": "<b>"}})["world"] == ""


def test_from_the_desktop_publish_a_world_then_get_it_and_give_it_to_a_company(monkeypatch, tmp_path):
    """The Store's steps over HTTP for a scene, then the company's desktop naming the world it made."""
    import test_registry_cloud as trc
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    f = trc.FakeHub()
    monkeypatch.setattr(hub, "_call", f)
    monkeypatch.setattr(hub, "_fetch_bytes", f.fetch)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    hub._ACCESS.clear()
    trc._signed_in(f)
    with TestClient(servermod.app) as c:
        cfg, st = servermod.state["cfg"], servermod.state["store"]
        kept = {k: copy.deepcopy(cfg.get(k)) for k in ("company", "office", "companies", "registry")}
        before = {w["id"] for w in worldmod.worlds(st)}
        try:
            w = _bakery(st, "Reg Scene")
            can = c.get("/api/store/registry/publishables").json()
            row = next(r for r in can["scene"] if r["id"] == w["id"])
            assert row["licence"] == "MIT" and row["licence_suggested"]
            assert any(x["id"] == w["id"] and not x["builtin"] for x in c.get("/api/worlds").json()["worlds"])
            rep = c.post("/api/store/registry/report", json={"kind": "scene", "item": w["id"], "licence": "MIT"}).json()
            assert rep["ok"], rep
            assert any("snow" in s for s in rep["scene_words"])
            r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "reg-scene", "version": "1.0.0",
                                                            "understood": True}).json()
            assert r["ok"], r
            assert f.last_body["kind"] == "scene" and f.last_body["report"]["scene_kit"] == "canal"

            got = c.post("/api/store/registry/get", json={"ref": "scene/reg-scene"}).json()
            pv = got["preview"]
            assert got["licence"]["id"] == "MIT" and pv["name"] == "Reg Scene 2" and pv["fits"]
            r = c.post("/api/store/registry/install", json={"sha256": got["sha256"]}).json()
            assert r["ok"] and r["world"]["name"] == "Reg Scene 2", r
            wid = r["world"]["id"]
            assert cfg["registry"]["hub"]["scene/reg-scene"]["local"] == wid
            assert worldmod.world(st, w["id"])["name"] == "Reg Scene", "the one it was made from is untouched"

            # a company opens on it; a world that isn't here is refused
            for k in ("company", "office", "companies"):
                cfg.pop(k, None)
            cfg["company"] = {"name": "Scene Co"}
            r = c.put("/api/companies/desktop", json={"id": "", "scene": "world", "world": "no-such-world"})
            assert r.status_code == 404
            r = c.put("/api/companies/desktop", json={"id": "", "scene": "world", "world": wid}).json()
            assert r["ok"] and (r["company"]["scene"], r["company"]["world"]) == ("world", wid)
            listed = c.get("/api/companies").json()
            assert listed["companies"][0]["world"] == wid
            assert any(x["id"] == wid and not x["builtin"] for x in listed["worlds"]), "Settings lists worlds by name"
        finally:
            for k, v in kept.items():
                if v is None:
                    cfg.pop(k, None)
                else:
                    cfg[k] = v
            for x in worldmod.worlds(st):
                if x["id"] not in before and not x.get("builtin"):
                    st.world_delete(x["id"])
            from agentos import config as cfgmod
            cfgmod.save_config(cfg)


def test_the_page_draws_a_scene_and_offers_it_from_the_world():
    js = (SRC / "js" / "25b-registry.js").read_text()
    for name in ("['scene','Scenes']", "function regSceneGet", "function regSceneShownHTML", "function regSceneOpen",
                 "if(d.kind==='scene'){ regSceneGet(d, it, out, head); return }"):
        assert name in js
    body = js[js.index("function regSceneGet"):js.index("function regSceneOpen")]
    assert "innerHTML" in body and body.count("esc(") >= 8, "every word from a package is escaped"
    assert "pv.scene" not in body, "the strip reads the closed set through regSceneStripHTML's tables"
    strip = js[js.index("function regSceneStripHTML"):js.index("function regSceneShownHTML")]
    assert "REG_SCENE_SKY[sc.sky]||" in strip and "REG_SCENE_ACC[sc.accent]||" in strip, "a colour is looked up, never taken"
    world = (SRC / "js" / "01e-world.js").read_text()
    assert "function worldPublish" in world and "regPublishFrom('scene',id)" in world
    assert "companyWorld()" in world and "companyDesktopPut({world:id})" in world
    imm = (SRC / "js" / "01b-immersive.js").read_text()
    assert "function companyWorld()" in imm and "world:co.world||''" in imm
    co = (SRC / "js" / "11k-companies.js").read_text()
    assert "co-s-world" in co and "look('co-s-world','world')" in co
    assert "/api/world" not in co, "the World's own routes stay the scene's: the list comes with the companies"


def test_the_terminal_reads_scene_world_world_as_pairs():
    src = (SRC.parent.parent / "__main__.py").read_text()
    assert 'if words[i] in ("scene", "theme", "world"):' in src
    assert "def _scene_get_cli" in src and "bento registry push scene WORLD" in src
