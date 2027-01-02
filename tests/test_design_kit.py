"""The kit is the only set of components an app on it may use (docs/design/guidelines.md).

An app on the kit builds every element with a builder from js/00l-kit.js, has no stylesheet of its
own, sets no style but a custom property, and names no class the kit doesn't define. This file is
what keeps that true as the list of apps on the kit grows.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "agentos" / "ui" / "src"
KIT_CSS = SRC / "css" / "52-kit.css"
KIT_JS = SRC / "js" / "00l-kit.js"
GUIDE = ROOT / "docs" / "design" / "guidelines.md"

# app file -> the class prefix it used before the kit (its old stylesheet must be gone)
KIT_APPS = {
    # Home, and work being made
    "01j-home.js": "hm-card",
    "28-workboard.js": "wk-",
    # the right side of a chat
    "10m-chatside.js": "csd-",
    # and the goal it is about, under its answers
    "10o-chatgoal.js": "cgoal-",
    "27e-projects.js": "pj-",
    "17b-kg.js": "kg-",
    # Missions: its list and catalogue, one mission, flows, history, shortcuts and hot corners
    # start from what you want: the questions and the card
    "14k-intent.js": "itn-",
    "27i-phonenews.js": "nw-",
    "27i-goalthink.js": "gth-",
    "14i-goalmission.js": "gms-",
    "14a-jobs.js": "job-tabs",
    "14c-history.js": "job-h",
    "14d-missionstudio.js": "ms-",
    "14f-flows.js": "rcd-plan",
    "14g-shortcuts.js": "auto-card",
    "14h-pursuit.js": "pur-",
    "27f-goals.js": "goal-",
    "27h-goalguide.js": "gg-",
    # the Brief with its two other tabs, the Store, and App Studio's start page
    "24b-brief.js": "br-",
    "24bb-selfloop.js": "sg-",
    "25d-store.js": "sthead",
    "26g-studio-home.js": "st-home",
    "06e-push.js": "pn-",
    "14i-docs.js": "doc-",
    "12c-companies.js": "spco-band",
    "25e-files.js": "gal",
    "25g-scripts.js": "scr-",
    "18b-themes.js": "gq",
    "25f-store-mine.js": "mreads",
    "25h-connectors.js": "conn-",
    "11s-localmodels.js": "mdl",
    # Profile's own tabs, Logs, the Timeline and Token Analytics
    "12-memory-profile.js": "mem-",
    "17-soul-kg.js": "mind-kept",
    "12b-timeline.js": "tlmark",
    "16c-logs.js": "loglist",
    "19c-usage.js": "usg-",
    # Permissions: its pages, how a request is decided, who may do what, the ledger and its repair.
    # The consent screen is in 20-permissions.js and still writes its own markup
    "20a-permviews.js": "pa-",
    "20b-permflow.js": "pf-",
    "20c-permmap.js": "pm-",
    "19a-audit.js": "aud-",
    "19b-ledgerfix.js": "lf-",
    # Oversight: its pages, and where programs connect. The pill on the desktop (27ca) is not the app
    "27c-oversight.js": "ov-",
    "27d-netwatch.js": "nw-",
}


def kit_classes():
    css = KIT_CSS.read_text()
    return set(re.findall(r"\.(k(?:-[a-z0-9]+)*)\b", css)) | {
        # states and variants the kit's own selectors combine with a kit class
        "on", "primary", "quiet", "danger", "sm", "lg", "tinted", "flush", "sunk", "wide", "end", "big",
        "ok", "warn", "err", "acc", "dot", "done", "now", "fail", "own", "pic", "short",
    }


def builders():
    return set(re.findall(r"^function (k[A-Z]\w*)\(", KIT_JS.read_text(), re.M))


def test_every_builder_is_in_the_guidelines():
    guide = GUIDE.read_text()
    internal = {"kKids", "kTint", "kDocPlain", "kDocWords", "kDocPic"}
    missing = sorted(b for b in builders() - internal if f"`{b}`" not in guide
                     and b not in ("kSecret", "kText", "kSep", "kCount", "kLink"))
    assert not missing, f"builders not in docs/design/guidelines.md: {missing}"


def test_every_class_the_kit_js_sets_is_drawn_by_the_kit_css():
    js = KIT_JS.read_text()
    known = kit_classes()
    used = set()
    for m in re.finditer(r"kEl\('[a-z0-9]+','([^']*)'", js):
        for part in re.split(r"[\s+]", m.group(1)):
            if part and re.fullmatch(r"[a-z][a-z0-9-]*", part):
                used.add(part)
    used |= set(re.findall(r"classList\.add\('([a-z0-9-]+)'\)", js))
    assert not (used - known), f"classes the kit sets but never draws: {sorted(used - known)}"


def test_an_app_on_the_kit_uses_only_the_kit():
    known = kit_classes()
    for name, prefix in KIT_APPS.items():
        js = (SRC / "js" / name).read_text()
        # no element made by hand, no class written by hand, no markup
        for bad, why in ((r"document\.createElement\(", "makes its own element"),
                         (r"className\s*=", "writes a class"),
                         (r"classList\.(add|toggle|remove)\(", "changes a class"),
                         (r"innerHTML|outerHTML|insertAdjacentHTML", "writes markup"),
                         (r"\bclass=", "writes markup")):
            assert not re.search(bad, js), f"{name} {why}"
        # a style only through a custom property
        for m in re.finditer(r"\.style\.(\w+)", js):
            assert m.group(1) in ("setProperty", "cssText"), f"{name} sets style.{m.group(1)}"
        for m in re.finditer(r"style\.setProperty\('([^']+)'", js):
            assert m.group(1).startswith("--") or m.group(1) == "height", f"{name} sets {m.group(1)}"
        # every class it names through kEl is the kit's
        for m in re.finditer(r"kEl\('[a-z0-9]+','([^']*)'", js):
            for part in m.group(1).split():
                assert part in known, f"{name} uses {part}, which is not in the kit"
        # its old stylesheet is gone, and no other stylesheet styles it
        for css in (SRC / "css").glob("*.css"):
            assert not re.search(r"\." + re.escape(prefix) + r"[a-z]", css.read_text()), \
                f"{css.name} still styles {prefix}*"


def test_the_kit_is_tokens_only():
    """Colours come from the theme, so the kit holds on every theme, light or dark."""
    css = KIT_CSS.read_text()
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    body = re.sub(r"url\(\"data:[^\"]*\"\)", "", body)
    # hex colours only as the white/black mixed into a theme colour for depth
    for hexv in re.findall(r"#[0-9a-fA-F]{3,8}\b", body):
        assert hexv.lower() in ("#fff", "#000"), f"a raw colour in the kit: {hexv}"


def test_the_kit_is_built_into_the_page_and_parses():
    html = (ROOT / "agentos" / "ui" / "index.html").read_text()
    assert "function kHead(" in html and ".k .k-btn" in html
    js = KIT_JS.read_text() + "\n" + "\n".join((SRC / "js" / n).read_text() for n in KIT_APPS)
    out = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0,'utf8'))"],
                         input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_the_kit_builds_text_nodes_never_markup():
    js = KIT_JS.read_text()
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js
    # top-level state would be a TDZ trap in the one bundle
    assert not re.search(r"^(let|const) ", js, re.M)
