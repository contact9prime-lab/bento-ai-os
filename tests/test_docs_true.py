"""What the guides say exists, exists.

Checked because it had drifted: three links went to headings that had been renamed, and some thirty
places sent people to a Settings page that had moved ("Settings → Sandbox", "Settings → Network").
Plain reading of the files: nothing here starts Bento.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
# The translations follow the English front page, and a dated review describes the day it was written.
DATED = {"ux-review-2026-09.md", "competitive-assessment-2026-09.md"}
GUIDES = [p for p in [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))] if "i18n" not in p.parts]
MAIN = (ROOT / "agentos" / "__main__.py").read_text()
JS = ROOT / "agentos" / "ui" / "src" / "js"


def _prose(p):
    return re.sub(r"```.*?```", "", p.read_text(), flags=re.S)


def _slug(heading):
    h = re.sub(r"[*`]|\[|\]\([^)]*\)", "", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", h).replace(" ", "-")


def _anchors(p):
    seen, out = {}, set()
    for line in p.read_text().splitlines():
        m = re.match(r"#{1,6}\s+(.*)", line)
        if m:
            s = _slug(m[1])
            n = seen.get(s, 0)
            seen[s] = n + 1
            out.add(f"{s}-{n}" if n else s)
        out |= set(re.findall(r'(?:id|name)="([^"]+)"', line))
    return out


def test_every_link_in_a_guide_goes_somewhere():
    bad = []
    for p in GUIDES:
        for m in re.finditer(r'\]\(([^)\s]+)[^)]*\)|(?:src|href)="([^"]+)"', _prose(p)):
            to = m[1] or m[2]
            if re.match(r"(https?:|mailto:|data:)", to):
                continue
            name, _, anchor = to.partition("#")
            f = (p.parent / name) if name else p
            if not f.exists():
                bad.append(f"{p.name}: {to} is not there")
            elif anchor and f.suffix == ".md" and anchor not in _anchors(f):
                bad.append(f"{p.name}: {to} names no heading")
    assert not bad, "\n".join(bad)


def _verbs():
    out = set(re.findall(r'verb\(\s*"([\w-]+)"', MAIN))
    for group in re.findall(r"aliases=[\(\[]([^)\]]*)[\)\]]", MAIN):
        out |= set(re.findall(r'"([\w-]+)"', group))
    # verbs made in a loop or as a plain subparser
    out |= set(re.findall(r'args\.cmd == "([\w-]+)"', MAIN))
    for group in re.findall(r"args\.cmd in \(([^)]*)\)", MAIN):
        out |= set(re.findall(r'"([\w-]+)"', group))
    return out


def test_every_command_in_a_guide_is_one_bento_has():
    verbs, flags, bad = _verbs(), set(re.findall(r'"(--[\w-]+)"', MAIN)), []
    for p in GUIDES:
        if p.name in DATED or p.name == "os-accounts.md":       # a dated review, and a plan
            continue
        for i, line in enumerate(p.read_text().splitlines(), 1):
            for c in re.findall(r"(?:`|^|\$ |&& )(?:uv run )?bento ([a-z][^`#|]*)", line):
                verb = re.match(r"[\w-]+", c)[0]
                if line.lstrip()[:1] in "`$b" or "`bento" in line:
                    if verb not in verbs and f"bento {verb}" in "".join(re.findall(r"`[^`]*`", line)):
                        bad.append(f"{p.name}:{i} bento {verb}")
                if verb in verbs:
                    bad += [f"{p.name}:{i} {f}" for f in re.findall(r"(--[a-z][\w-]*)", c) if f not in flags]
    assert not bad, "\n".join(bad)


def test_every_settings_page_a_guide_names_is_there():
    src = (JS / "11-settings.js").read_text()
    tabs = re.findall(r"\['\w+','[^']*','([^']+)','\w+'\]", src.split("const SETTINGS_TABS=[")[1].split("];")[0])
    system = re.findall(r"'([^']+)'", re.search(r"const SYS_TABS=\[([^\]]*)\]", (JS / "23-syssettings.js").read_text())[1])
    assert len(tabs) > 10 and len(system) > 5
    bad = []
    for p in GUIDES:
        if p.name in DATED or p.name == "os-accounts.md":
            continue
        text = re.sub(r"\s+", " ", _prose(p))
        for m in re.finditer(r"(System )?Settings(?:\*\*)? (?:→|›) \**([A-Z][^.,;:)\]]*)", text):
            if re.search(r"(Figma|perplexity\.ai|WhatsApp)\W+$", text[:m.start()]):
                continue                                         # somebody else's settings
            names = system if m[1] else tabs
            if not any(m[2].startswith(n) for n in names):
                bad.append(f"{p.name}: {m[0][:70]}")
    assert not bad, "\n".join(bad)
