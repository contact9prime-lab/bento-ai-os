"""An app wears the desktop's theme, and changes with it while it is open.

Reported as "the applications created, their themes are not changing with the change of
the themes". The runtime asked 'theme?' once at load and the desktop answered with three
accent tokens, so switching theme reached no open window or widget, and a light theme left
every app on the kit's dark surfaces. Now every theme change is pushed to the app frames
that asked, with the kit's whole palette and the mode, and the runtime sets data-mode.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import server                                         # noqa: E402

ROOT = Path(__file__).parent.parent
NODE = shutil.which("node")
REG = (ROOT / "agentos/ui/src/js/05-apps-registry.js").read_text()
THEMES = (ROOT / "agentos/ui/src/js/02-themes-shells.js").read_text()


def _desk_block():
    a = REG.index("var APP_THEME_ASKED")
    b = REG.index("APP_THEME_ASKED.add(e.source);")
    return REG[a:REG.index("});", b) + 3]


def _run(tmp_path, js):
    f = tmp_path / "t.js"
    f.write_text(js)
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_every_theme_change_is_pushed_to_the_open_apps():
    body = THEMES[THEMES.index("function _applyThemeObj"):THEMES.index("/* ================= experience shells")]
    assert "appThemePush()" in body, "a theme change must reach the open app frames"


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_desktop_answers_and_then_pushes_only_to_frames_that_asked(tmp_path):
    js = """
const sent = {a: [], b: [], x: []};
const win = n => ({postMessage(m){ sent[n].push(m) }});
const A = {contentWindow: win('a')}, B = {contentWindow: win('b')}, X = win('x');
let tokens = {'--acc':'#7c6cff','--acc2':'#c084fc','--on-acc':'#fff','--bg':'#09090f','--bg2':'#111120',
  '--bg3':'#181829','--bg4':'#212136','--txt':'#ececf6','--dim':'#a3a3c2','--hairline':'rgba(255,255,255,.10)',
  '--hairline-strong':'rgba(255,255,255,.16)','--err':'#fb7185','--ok':'#34d399','--warn':'#fbbf24'};
const root = {dataset: {theme: 'dark'}};
globalThis.document = {body: {}, documentElement: root, querySelectorAll: () => [A, B]};
globalThis.getComputedStyle = () => ({getPropertyValue: k => tokens[k] || ''});
globalThis.requestAnimationFrame = f => { f(); return 0 };
let listener; globalThis.window = {addEventListener: (t, f) => { listener = f }};
""" + _desk_block() + """
listener({data: {agentos: 'theme?'}, source: A.contentWindow});
listener({data: {agentos: 'theme?'}, source: X});        // a frame this page did not draw
const first = sent.a[0];
tokens = {...tokens, '--bg':'#faf9f8', '--bg3':'#ecebe9', '--txt':'#1d1b19'};
root.dataset.theme = 'light';
appThemePush();
console.log(JSON.stringify({first, a: sent.a, b: sent.b.length, x: sent.x.length}));
"""
    out = _run(tmp_path, js)
    assert out["first"]["mode"] == "dark" and out["first"]["vars"]["--bg"] == "#09090f"
    assert out["first"]["vars"]["--s"] == "#181829" and out["first"]["vars"]["--tx"] == "#ececf6"
    assert out["first"]["vars"]["--r"].startswith("color-mix(")
    assert len(out["a"]) == 2, "the theme change was not pushed to the open app"
    assert out["a"][1]["mode"] == "light" and out["a"][1]["vars"]["--bg"] == "#faf9f8"
    assert out["b"] == 0, "a frame that never asked (not running the runtime) is not written to"
    assert out["x"] == 0, "a window this page did not draw is never answered"
    for v in out["a"][1]["vars"].values():
        assert "url(" not in v and "var(" not in v


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_app_takes_the_mode_and_colours_from_its_parent_only(tmp_path):
    rt = server.APP_RUNTIME % ("a1", "tok", "window", "m")
    rt = rt[rt.index(">") + 1:rt.rindex("</script>")]
    js = """
const listeners = [], events = [], props = {};
const el = () => ({style:{setProperty(){}}, classList:{add(){},remove(){}}, appendChild(c){return c},
  remove(){}, addEventListener(){}, querySelector(){return null}, setAttribute(){}});
const root = {dataset:{}, style:{setProperty(k, v){ props[k] = v }}, classList:{add(){}}};
globalThis.document = {createElement: el, head: el(), body: el(), documentElement: root,
  addEventListener(){}, getElementById(){return null}, querySelector(){return null}, readyState:'complete'};
globalThis.window = globalThis;
globalThis.parent = {postMessage(){}};
globalThis.addEventListener = (t, f) => { if (t === 'message') listeners.push(f) };
globalThis.dispatchEvent = e => events.push(e);
globalThis.CustomEvent = class { constructor(t, o){ this.type = t; this.detail = o && o.detail } };
globalThis.matchMedia = () => ({matches:true}); globalThis.requestAnimationFrame = () => 0;
globalThis.navigator = {}; globalThis.location = {href:'x'};
globalThis.fetch = async () => ({ok:true, json: async () => ({}), text: async () => ''});
""" + rt + """
const send = (data, source) => listeners.forEach(f => f({data, source}));
send({agentos:'theme', mode:'light', vars:{'--bg':'#ffffff'}}, {});          // not the parent
const before = root.dataset.mode;
send({agentos:'theme', mode:'light', vars:{'--bg':'#faf9f8', '--tx':'rgb(29, 27, 25)',
  '--s':'url(https://evil/x)', 'color':'red'}}, parent);
const theme = events.filter(e => e.type === 'apptheme').map(e => e.detail.mode);
console.log(JSON.stringify({before: before || null, mode: root.dataset.mode, scheme: root.style.colorScheme,
  props, theme, appTheme: window.appTheme}));
"""
    out = _run(tmp_path, js)
    assert out["before"] is None, "a message from anywhere but the parent changed the theme"
    assert out["mode"] == "light" and out["scheme"] == "light" and out["appTheme"] == "light"
    assert out["props"] == {"--bg": "#faf9f8", "--tx": "rgb(29, 27, 25)"}
    assert out["theme"] == ["light"], "an app drawing its own colours is told the theme moved"


def test_the_kit_has_a_light_mode_and_the_builder_is_told_to_use_its_colours():
    css = server.APP_UI_CSS
    assert ':root[data-mode="light"]' in css and "color-scheme:light" in css
    assert "--acc-grad" in css and "#fecaca" not in css
    assert "apptheme" in server.BUILDER_PERSONA and "var(--tx)" in server.BUILDER_PERSONA
    assert "apptheme" in server.APP_CRAFT
