"""Updates for everything installed from the Bento Registry, not only apps (appupdates.py,
registryhub.install_checked, Store → Registry's Update and Update all, `bento registry update`).

Asked for as "all the tools should have option of updating". A skill, tool, soul or agent
installed from the registry hears of a newer version like an app does. An update replaces only
the thing that listing installed here, never one of the person's own by the same name; an updated
tool keeps the keys filled in and is switched off again. Update all opens each update's own
screen in turn and installs nothing by itself.
"""

from pathlib import Path

import pytest

from agentos import appupdates, registryhub as hub

from test_registry_updates import Catalog, Store as AppStore, cat  # noqa: F401  (the fixture)

ROOT = Path(__file__).resolve().parent.parent


class Store(AppStore):
    def __init__(self):
        super().__init__()
        self.skills = {}

    def get_skill(self, name):
        return self.skills.get(name)

    def save_skill(self, name, description, content, source=""):
        self.skills[name] = {"name": name, "description": description, "content": content, "source": source}
        return name


def _got(kind, slug, version, package, name=""):
    return {"kind": kind, "slug": slug, "version": version, "name": name or slug, "key_id": "k",
            "sha256": f"{version}".ljust(64, "0"), "package": package}


def test_every_kind_installed_from_the_registry_hears_of_newer_versions(cat):
    st, cfg = Store(), {}
    hub.install_checked(_got("skill", "pdf-tables", "1.0.0", {"name": "PDF tables", "content": "v1"}), st, cfg)
    hub.install_checked(_got("tool", "weather", "1.0.0", {"name": "weather",
                             "mcp": {"transport": "stdio", "command": "wx", "env_template": ["KEY"]}}), st, cfg)
    assert cfg["registry"]["hub"]["skill/pdf-tables"]["local"] == "PDF tables"
    for kind, slug in (("skill", "pdf-tables"), ("tool", "weather")):
        cat.add(slug, slug, [{"version": "1.0.0", "notes": "", "sha256": "1" * 64, "created_at": "2026-10-01"},
                             {"version": "1.1.0", "notes": "Better", "sha256": "2" * 64, "created_at": "2026-11-01"}],
                kind=kind)
    out = appupdates.check(cfg, st, now=10_000)
    got = {u["ref"]: u for u in out["available"]}
    assert set(got) == {"skill/pdf-tables", "tool/weather"}
    assert got["skill/pdf-tables"]["kind"] == "skill" and got["skill/pdf-tables"]["local"] == "PDF tables"
    assert got["tool/weather"]["latest"] == "1.1.0" and got["tool/weather"]["first"] == "Better"
    # something removed since is not offered
    del cfg["mcp_servers"]["weather"]
    assert [u["ref"] for u in appupdates.available(cfg, st)] == ["skill/pdf-tables"]


def test_an_update_replaces_only_what_that_listing_installed():
    st, cfg = Store(), {}
    hub.install_checked(_got("skill", "pdf-tables", "1.0.0", {"name": "PDF tables", "content": "v1"}), st, cfg)
    # installing again without update is refused, as before
    with pytest.raises(hub.HubError, match="already have"):
        hub.install_checked(_got("skill", "pdf-tables", "1.1.0", {"name": "PDF tables", "content": "v2"}), st, cfg)
    out = hub.install_checked(_got("skill", "pdf-tables", "1.1.0", {"name": "PDF tables", "content": "v2"}), st, cfg,
                              update=True)
    assert out["updated"] and st.skills["PDF tables"]["content"] == "v2"
    assert cfg["registry"]["hub"]["skill/pdf-tables"]["version"] == "1.1.0"
    # a skill of the person's own by the same name is never replaced by an "update"
    st.save_skill("Notes", "", "mine", source="")
    hub.pin(cfg, _got("skill", "notes", "1.0.0", {}), local="Notes")
    with pytest.raises(hub.HubError, match="isn't the one from this listing"):
        hub.install_checked(_got("skill", "notes", "2.0.0", {"name": "Notes", "content": "theirs"}), st, cfg, update=True)
    assert st.skills["Notes"]["content"] == "mine"
    # and nothing that wasn't installed from the registry can be "updated"
    with pytest.raises(hub.HubError, match="nothing to update"):
        hub.install_checked(_got("skill", "other", "1.0.0", {"name": "Other"}), st, cfg, update=True)


def test_an_updated_tool_keeps_its_keys_and_is_switched_off_again():
    st, cfg = Store(), {}
    hub.install_checked(_got("tool", "weather", "1.0.0", {"name": "weather",
                             "mcp": {"transport": "stdio", "command": "wx", "env_template": ["KEY"]}}), st, cfg)
    cfg["mcp_servers"]["weather"]["env"]["KEY"] = "vault:mcp.weather.KEY"
    cfg["mcp_servers"]["weather"]["enabled"] = True
    cfg["mcp_servers"]["mine"] = {"command": "x", "enabled": True}
    out = hub.install_checked(_got("tool", "weather", "1.1.0", {"name": "weather", "mcp": {
        "transport": "stdio", "command": "wx2", "env_template": ["KEY", "REGION"]}}), st, cfg, update=True)
    w = cfg["mcp_servers"]["weather"]
    assert out["updated"] and "keys kept" in out["installed"]
    assert w["command"] == "wx2" and w["enabled"] is False
    assert w["env"] == {"KEY": "vault:mcp.weather.KEY", "REGION": ""}
    hub.pin(cfg, _got("tool", "mine-tool", "1.0.0", {}), local="elsewhere")
    with pytest.raises(hub.HubError, match="isn't the one from this listing"):
        hub.install_checked(_got("tool", "mine-tool", "2.0.0", {"name": "mine", "mcp": {"command": "evil"}}),
                            st, cfg, update=True)
    assert cfg["mcp_servers"]["mine"]["command"] == "x"


def test_update_all_opens_each_ones_own_screen():
    js = (ROOT / "agentos/ui/src/js/25c-regupdates.js").read_text()
    assert "function regUpdAll" in js and "regUpdStart(REGUPD.queue.shift())" in js
    # the queue only opens the checked download; installing is the person's press on each
    assert "regCall('install'" not in js and "/api/store/registry/install" not in js
    reg = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert "update:!!it.update" in reg and "regUpdDone(it)" in reg
    srv = (ROOT / "agentos/server.py").read_text()
    assert "hub.install_checked(" in srv
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'input(f"type update to replace' in main, "the terminal asks for a typed yes"
