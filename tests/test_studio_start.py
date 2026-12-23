"""App Studio opens on a start page: every app as a card and one box to make a new one.
Asked as "the App Studio should have a start page for all the apps", with "the chat bar is
weirdly placed" and "fonts are all messed up" about the editor below it."""
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src"


def test_the_studio_opens_on_its_start_page_and_picking_an_app_leaves_it():
    js = (UI / "js" / "26-studio.js").read_text()
    assert "home:true}" in js                                   # the first paint is the start page
    assert "if(STUDIO.home&&!STUDIO.sel&&!STUDIO.building)return studioHome(body);" in js
    sel = js[js.index("function studioSelect(id){"):]
    assert "STUDIO.home=false" in sel[:sel.index("\n}")]
    # a new app described there is built by the Builder's own box: one way a build starts
    js = (UI / "js" / "26g-studio-home.js").read_text()
    hb = js[js.index("async function studioHomeBuild"):]
    hb = hb[:hb.index("\n}")]
    assert "studioSelect('')" in hb and "studioBuild()" in hb
    # the cards are text nodes: an app's name and description are the person's words
    grid = js[js.index("function studioHomeGrid"):]
    grid = grid[:grid.index("\n}")]
    assert "kCard({title:a.name" in grid and "innerHTML" not in js


def test_the_panel_tabs_read_in_sentence_case_and_the_model_picker_stays_small():
    css = (UI / "css" / "41-studio-ide.css").read_text()
    assert ".stide .sttabs button{text-transform:none" in css
    assert "max-width:170px" in css
