"""Right-click on the desktop changes this desktop's scene.

Asked for as "the right click I should be able to change the scene". The menu shows the main scenes
of the desk menu as one row (the one in use marked), and "More scenes…" opens the desktop's own menu
with every scene and the company's choice; it says Bento, never AgentOS."""
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "agentos/ui/src/js/06-icon-layout.js"


def test_the_desktop_menu_offers_the_scenes():
    js = JS.read_text()
    assert "${ctxSceneHTML()}" in js and "function ctxSceneHTML()" in js
    assert "setImmersiveScene(b.dataset.scene)" in js and "x==='scenes')deskMenu()" in js
    assert "DESK_MAIN_SCENES.filter" in js, "the same scenes the desk menu leads with"
    assert "About AgentOS" not in js and "About Bento" in js
