"""The modern default look (Nova) and the Theme Builder.

What these defend:

- Nova is the look a browser that never chose gets, and it ships its own wallpaper
  (gradients only: no blur filter, so a Pi rasterises it in one pass);
- the accent fill and the text on it are TOKENS (--acc-grad, --on-acc), so a violet
  accent gets white text instead of the dark ink written for teal;
- every Builder control writes a token the whole desktop already reads (corners,
  depth, glass, text size, accent), and the AI designer is told the same names;
- a palette generated from three colours is readable in both modes — and the Builder
  says the contrast out loud rather than letting somebody save one nobody can read;
- a live preview never starts the theme crossfade (a snapshot per slider step painted
  the previous screen over every window).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
JS = ROOT / "agentos/ui/src/js"
CSS = ROOT / "agentos/ui/src/css"


def test_porcelain_is_the_default_and_nova_and_porcelain_ship_their_wallpapers():
    th = (JS / "02-themes-shells.js").read_text()
    assert "nova:{label:'Nova (modern)'" in th and "wall_img:'nova'" in th
    assert "porcelain:{label:'Porcelain (light)',mode:'light'" in th and "wall_img:'porcelain'" in th
    assert "var DEFAULT_THEME='porcelain';" in th and "||DEFAULT_THEME;" in th, \
        "a browser that never chose gets Porcelain"
    # a saved choice is read first; only the old default with no choice mark moves
    assert "return t}catch(e){return null}})()||DEFAULT_THEME" in th
    walls = (JS / "08-wallpaper-jarvis-voice.js").read_text().split("const BUILTIN_WALLS")[1].split("\n")[0]
    for name in ("nova", "porcelain"):
        svg = (ROOT / f"agentos/ui/assets/wallpapers/{name}.svg").read_text()
        assert "<filter" not in svg and "Gradient" in svg
        assert f"'{name}'" in walls


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the page's own boot code")
@pytest.mark.parametrize("saved,chosen,want,moved", [
    (None, None, "porcelain", False),        # never chose: light
    ("nova", None, "porcelain", True),       # old builds wrote 'nova' on every load: moved once
    ("nova", "1", "nova", False),            # somebody picked Nova on purpose: kept
    ("ubuntu", None, "ubuntu", False),       # any other theme was a choice: kept
    ("porcelain", None, "porcelain", False),
])
def test_bento_starts_light_and_keeps_a_real_choice(saved, chosen, want, moved):
    th = (JS / "02-themes-shells.js").read_text()
    start = th.index("var THEME_MOVED_LIGHT")
    end = th.index("||DEFAULT_THEME;", start) + len("||DEFAULT_THEME;")
    boot = th[start:end].replace("let CURRENT_THEME", "var CURRENT_THEME")
    store = {k: v for k, v in (("theme", saved), ("theme.chosen", chosen)) if v}
    code = ("var S=" + json.dumps(store) + ";var localStorage={getItem:k=>k in S?S[k]:null,"
            "setItem:(k,v)=>{S[k]=String(v)}};var DEFAULT_THEME='porcelain';" + boot +
            ";console.log(JSON.stringify([CURRENT_THEME,THEME_MOVED_LIGHT,S.theme||null]))")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    cur, was_moved, stored = json.loads(r.stdout)
    assert cur == want and was_moved is moved
    if moved:
        assert stored == "porcelain"


def test_a_theme_picked_by_a_person_is_marked_chosen_and_boot_is_not():
    th = (JS / "02-themes-shells.js").read_text()
    assert "function applyTheme(name,boot,keep)" in th
    assert "if(!boot)localStorage.setItem('theme.chosen','1')" in th
    assert "applyTheme(THEMES[CURRENT_THEME]?CURRENT_THEME:DEFAULT_THEME,true)" in th
    # a theme shown for the open company (`keep`) is never written down as the person's own
    assert "else if(!keep){try{localStorage.setItem(themeKey(),name)" in th          # the account's key
    assert "applyTheme(CURRENT_THEME,true,true)" in th
    ws = (JS / "09-websocket.js").read_text()
    assert "localStorage.setItem('theme.chosen','1')" in ws


def _lum(h):
    r, g, b = (int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4  # noqa: E731
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def _ratio(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def test_porcelain_meets_wcag_contrast():
    import re
    th = (JS / "02-themes-shells.js").read_text()
    block = th[th.index("porcelain:{"):th.index("css:`", th.index("porcelain:{"))]
    v = dict(re.findall(r"'?([a-z0-9-]+)'?:'(#[0-9a-f]{6})'", block))
    surfaces = ("bg", "bg2", "bg3", "bg4")
    for s in surfaces:
        assert _ratio(v["txt"], v[s]) >= 7, f"body text on {s} is not AAA"
        assert _ratio(v["dim"], v[s]) >= 4.5, f"muted text on {s}"
        for t in ("dim2", "acc", "warn", "err", "ok"):
            assert _ratio(v[t], v[s]) >= 4.5, f"{t} on {s}"
    assert _ratio(v["on-acc"], v["acc"]) >= 4.5 and _ratio(v["on-acc"], v["acc2"]) >= 4.5
    for stop in re.findall(r"#[0-9a-f]{6}", block.split("'acc-grad':")[1].split("'")[1]):
        assert _ratio(v["on-acc"], stop) >= 4.5, f"white on the accent fill's {stop}"


def test_the_accent_fill_and_its_text_are_tokens():
    base = (CSS / "00-tokens-base.css").read_text()
    assert "--acc-grad:" in base and "--on-acc:" in base
    for f in CSS.glob("*.css"):
        s = f.read_text()
        if f.name != "00-tokens-base.css":      # where the token itself is defined
            assert "linear-gradient(135deg,var(--acc),var(--acc2))" not in s, f"{f.name}: use var(--acc-grad)"
        for ln in s.splitlines():
            # #06211d is the same teal-era ink; it hid as dark text on the violet Continue
            if ("#04211c" in ln or "#06211d" in ln) and "color:" in ln and "var(--ok)" not in ln and "--on-acc:" not in ln:
                pytest.fail(f"{f.name}: text on the accent must be var(--on-acc): {ln.strip()[:90]}")


def test_every_builder_control_writes_a_token_and_the_ai_is_told_the_same_names():
    b = (JS / "18-themes-personalize.js").read_text()
    for tok in ("'r-md'", "'el-3'", "'glass-blur'", "'glass-tint'", "'fs-base'", "'acc-grad'", "'on-acc'", "wall_img"):
        assert tok in b, tok
    assert "const preview=()=>{_applyThemeObj(WB);tbCheck()}" in b, "no crossfade per slider step"
    assert "tbCheck" in b and "4.5" in b, "the contrast is said out loud"
    tools = (ROOT / "agentos/tools.py").read_text()
    assert "acc-grad" in tools and "on-acc" in tools and "r-sm/r-md/r-lg/r-xl" in tools


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the page's own palette code")
def test_a_generated_palette_is_readable_in_both_modes():
    src = (JS / "18-themes-personalize.js").read_text()
    start = src.index("function tbHex(")
    end = src.index("function themeBuilder(")
    code = src[start:end] + """
const out=[];
for (const mode of ['dark','light']) for (const [tint,acc,acc2] of [['#1b2a24','#10b981','#a3e635'],['#222244','#7c6cff','#c084fc'],['#302018','#f97316','#facc15'],['#eeeeee','#2563eb','#06b6d4']]){
  const v=tbPalette(tint,mode,acc,acc2);
  out.push({mode,acc,txt:tbContrast(v.txt,v.bg2),dim:tbContrast(v.dim,v.bg2),onacc:tbContrast(v['on-acc'],v.acc)});
}
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    for row in json.loads(r.stdout):
        assert row["txt"] >= 7, row
        assert row["dim"] >= 4.5, row
        assert row["onacc"] >= 3, row       # the accent's own button text: large, bold


def test_porcelain_fields_have_a_soft_line_and_keep_the_select_arrow():
    # Reported as "the lines in the text boxes in appearance look really bad": a 48% ink
    # border round every field, and a `background:` shorthand that wiped the select's
    # chevron. The fill is a colour only, the border a hairline, and focus shows the accent.
    src = (JS / "02-themes-shells.js").read_text()
    rule = re.search(r"body\.immersive :where\(select\)\{([^}]*)\}", src)
    assert rule, "Porcelain's field rule is gone"
    body = rule.group(1)
    assert "background-color:" in body and not re.search(r"(^|;)background:", body)
    alpha = float(re.search(r"border-color:rgba\(22,21,29,([\d.]+)\)", body).group(1))
    assert alpha < 0.3
    assert re.search(r"body\.immersive :where\(select\):focus\{[^}]*--acc", src)


def test_every_theme_can_be_read_on_its_main_button_and_no_window_is_see_through_on_a_phone():
    """Minimal's main button was black on dark green, Clay's white on pink, and in a glass theme Home's words read through every app on a phone."""
    src = (JS / "02-themes-shells.js").read_text()
    base = re.search(r"--on-acc:(#[0-9a-f]{6})", (CSS / "00-tokens-base.css").read_text())[1]
    heads = list(re.finditer(r"^  (\w+):\{label:'", src, re.M))
    assert len(heads) >= 14
    for i, h in enumerate(heads):
        seg = src[h.start():heads[i + 1].start() if i + 1 < len(heads) else h.start() + 2600]
        def tok(k, seg=seg):
            m = re.search(r"(?:'%s'|\b%s):'([^']+)'" % (k, k), seg)
            return m and m[1]
        fill = tok("acc-grad") or f"{tok('acc')} {tok('acc2')}"
        for stop in re.findall(r"#[0-9a-fA-F]{6}", fill):
            assert _ratio(tok("on-acc") or base, stop.lower()) >= 4.2, f"{h[1]}: the words on its main button can't be read on {stop}"
    phone = re.search(r"body\.dev-mobile \.win,body\.phone \.win\{([^}]*)\}", (CSS / "15-responsive.css").read_text())[1]
    assert "var(--bg)!important" in phone and "backdrop-filter:none!important" in phone
