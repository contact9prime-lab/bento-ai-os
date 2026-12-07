"""Bento's mark is one drawing, and every place that shows it draws that one (agentos/brand.py).

Also the registry's pictures of Bento's own apps: each package names its icon and photographs
by hash, the files sit beside it, and `bento registry push` sends them; and the headless browser
that photographs an app (and runs its services) can reach this server at all.
"""
import json
from pathlib import Path

import pytest

from agentos import apppublish, appservices, brand, registryhub as hub, sampleapps

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "agentos" / "ui"
OLD_TRIANGLE = "M12 4.3 L19.6 18.4"


def test_every_place_draws_the_same_glyph():
    braced = brand.GLYPH.replace("{", "{{").replace("}", "}}")     # inside an f-string
    places = {
        UI / "login.html": brand.GLYPH,
        UI / "src" / "shell.html": brand.GLYPH,
        UI / "src" / "js" / "30-init.js": brand.GLYPH,
        ROOT / "agentos" / "session.py": braced,
        ROOT / "agentos" / "remotedesktop.py": braced,
    }
    for f, glyph in places.items():
        assert glyph in f.read_text(), f"{f.name} does not draw brand.GLYPH"
    assert (UI / "src" / "shell.html").read_text().count(brand.GLYPH) == 2      # the start menu and the boot screen


def test_the_triangle_is_gone():
    for f in [*UI.glob("*.html"), *(UI / "src").rglob("*.*"), ROOT / "agentos" / "desktop.py"]:
        if f.suffix in (".html", ".js", ".css", ".py"):
            assert OLD_TRIANGLE not in f.read_text(), f.name
    assert ">▲</div>" not in (UI / "src" / "shell.html").read_text()


def test_the_launcher_icon_and_the_readme_mark_are_the_module_s():
    from agentos import desktop
    assert desktop.ICON_SVG == brand.icon(128)
    assert (ROOT / "docs" / "brand" / "bento-mark.svg").read_text() == brand.icon(256)
    for rel, size, *_ in brand.FILES:
        data = (ROOT / "agentos" / rel).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", rel
        assert int.from_bytes(data[16:20], "big") == size, rel


def test_a_maskable_icon_keeps_the_box_inside_the_safe_circle():
    svg = brand.icon(512, maskable=True)
    assert 'rx="0"' in svg and "scale(.78)" in svg


def test_the_headless_app_browser_may_reach_this_server():
    # Chrome refused a public page's calls to loopback with nobody to ask: no data, no tools
    assert "LocalNetworkAccessChecks" in appservices.LOCAL_OK
    assert '"--mute-audio", LOCAL_OK' in (ROOT / "agentos" / "appservices.py").read_text()
    assert "appservices.LOCAL_OK," in (ROOT / "agentos" / "apppublish.py").read_text()


def test_apps_are_photographed_in_porcelain():
    assert apppublish.SHOT_THEME["mode"] == "light"
    assert apppublish.SHOT_THEME["vars"]["--bg"] == "#f5f4f0"
    assert '"value": "dark"' not in (ROOT / "agentos" / "apppublish.py").read_text()


@pytest.mark.parametrize("slug", list(sampleapps.BY_SLUG))
def test_each_bento_app_carries_an_icon_and_pictures(slug):
    pkg = json.loads(sampleapps.path_of(slug).read_text())
    media = pkg["manifest"].get("media") or []
    roles = [m["role"] for m in media]
    assert roles[0] == "icon" and roles.count("shot") >= 2, roles
    files = apppublish.files_in(sampleapps.media_dir(slug), media)     # every hash matches its file
    assert len(files) == len(media)
    assert (sampleapps.HERE / "icons" / f"{slug}.svg").is_file()


def test_a_package_file_sends_the_pictures_beside_it(tmp_path, monkeypatch):
    slug = "kanban-board"
    pkg = json.loads(sampleapps.path_of(slug).read_text())
    text = hub.text_of(pkg)
    rep = hub.report("app", text, pkg)
    sent = {}
    monkeypatch.setattr(hub, "status", lambda: {"signed_in": True, "handle": "bentoboxos", "registered": True,
                                                "key_id": "k1"})
    monkeypatch.setattr(hub, "_sign", lambda data: "sig")
    monkeypatch.setattr(hub, "_token", lambda: "t")
    monkeypatch.setattr(hub, "_call", lambda m, p, body=None, **k: sent.update(body) or {"ok": True, "media": [1]})
    with pytest.raises(hub.HubError):
        hub.publish("app", slug, "1.1.0", text, ack=rep["ack"], name="Kanban Board")
    hub.publish("app", slug, "1.1.0", text, ack=rep["ack"], name="Kanban Board",
                media_from=sampleapps.media_dir(slug))
    assert [m["role"] for m in sent["media"]] == [m["role"] for m in rep["media"]]
    assert all(m["data"] for m in sent["media"])


def test_the_mark_is_solid_and_smiles():
    # a gradient square read as Instagram, so the mark is one colour, and the face is closed happy eyes
    assert "Gradient" not in brand.icon(64) and brand.ACC in brand.icon(64)
    assert brand._LIDS in brand.GLYPH and brand._GRIN in brand.GLYPH
    css = (UI / "src" / "css")
    for f, sel in (("04-menubar.css", "#mb-brand .mark{"), ("05-dock.css", "#startbtn .mark{"),
                   ("07-startmenu-ctx.css", "#smhead .mark{"), ("08-boot.css", "#boot .mark{")):
        rule = (css / f).read_text().split(sel, 1)[1].split("}", 1)[0]
        assert "background:var(--acc)" in rule, f
