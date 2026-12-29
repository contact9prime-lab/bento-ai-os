"""Bento's mark: a bento box that smiles.

Three compartments seen from above: the two at the top are closed, happy eyes and the
long one below is a smile, white on the Porcelain indigo. It reads as the box and as the
agent who lives in it. It replaced the triangle, which said nothing about the name, and a
first box on a gradient that read as Instagram ("give it a twist").

Every place the mark is drawn reads it from here or is checked against it by
tests/test_brand.py: the page's glyph (inside a `.mark` that already has the accent
gradient behind it), the full icon for launchers and the files written by
`python -m agentos.brand` (the PNG icons and the Pi's boot logo). The website draws
the same shapes (bento-box-os-com: build.py LOGO).

Stdlib only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

#: The mark's colour, Porcelain's accent. Solid: a gradient square read as Instagram.
ACC = "#5135d9"
#: The ink of the eyes.
INK = "#16151d"

# The shapes, on a 64-unit square: two compartments are the eyes, closed and happy,
# and the third is a smile. Drawn on the accent; the eyes in ink.
_EYES = '<rect x="10" y="10" width="20" height="20" rx="7"/><rect x="34" y="10" width="20" height="20" rx="7"/>'
_SMILE = 'M16 35h32a2 2 0 0 1 2 2c0 8-8 14-18 14S14 45 14 37a2 2 0 0 1 2-2Z'
_LIDS = 'M15 23.5q5-7 10 0M39 23.5q5-7 10 0'
_GRIN = 'M24 41q8 6 16 0'


def _face(grin: str) -> str:
    return (f'<g fill="#fff">{_EYES}<path d="{_SMILE}"/></g>'
            f'<path d="{_LIDS}" fill="none" stroke="{INK}" stroke-width="3.4" stroke-linecap="round"/>'
            f'<path d="{_GRIN}" fill="none" stroke="{grin}" stroke-width="3" stroke-linecap="round"/>')


#: The face alone, for a `.mark` that paints the accent behind it. The grin takes the
#: theme's accent, so it matches whatever the mark sits on.
GLYPH = ('<svg viewBox="8 8 48 48" width="76%" height="76%" style="display:block" aria-hidden="true">'
         + _face("var(--acc,%s)" % ACC).replace(f'stroke="var(--acc,{ACC})"', f'style="stroke:var(--acc,{ACC})"')
         + '</svg>')


def icon(size: int = 64, *, rounded: bool = True, maskable: bool = False) -> str:
    """The whole mark as an SVG file. `maskable` draws it full bleed with the face inside the
    safe circle, for a launcher that cuts its own shape; `rounded=False` is for one that
    rounds corners itself (Apple's touch icon)."""
    inner = _face(ACC)
    if maskable:
        inner = f'<g transform="translate(32 32) scale(.78) translate(-32 -32)">{inner}</g>'
    rx = 18 if rounded and not maskable else 0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{size}" height="{size}">'
            f'<rect width="64" height="64" rx="{rx}" fill="{ACC}"/>{inner}</svg>\n')


# The files written from this module, under agentos/: (path, size, rounded, maskable)
FILES = (("ui/assets/icon-512.png", 512, True, False),
         ("ui/assets/icon-192.png", 192, True, False),
         ("ui/assets/icon-180.png", 180, False, False),
         ("ui/assets/apple-touch-icon.png", 180, False, False),
         ("ui/assets/icon-maskable-512.png", 512, False, True),
         ("de_assets/plymouth/logo.png", 128, True, False))


def _chrome() -> str:
    import os
    import shutil
    for c in (os.environ.get("AGENTOS_CHROMIUM", ""), "/opt/pw-browsers/chromium", "chromium", "chromium-browser",
              "google-chrome", "google-chrome-stable"):
        if not c:
            continue
        if os.path.isdir(c):
            hits = sorted(Path(c).glob("**/chrome"))
            if hits:
                return str(hits[0])
            continue
        got = shutil.which(c) or (c if os.path.isfile(c) else "")
        if got:
            return got
    raise RuntimeError("no Chromium to draw the icons with: set AGENTOS_CHROMIUM")


def write(root: Path | None = None) -> list[Path]:
    """Photograph the SVG into every PNG in FILES with a headless Chromium. Only a person
    rebuilding the icons runs this; the PNGs are checked in."""
    import subprocess
    import tempfile
    root = root or Path(__file__).parent
    chrome, out = _chrome(), []
    with tempfile.TemporaryDirectory() as tmp:
        for rel, size, rounded, mask in FILES:
            page = Path(tmp) / "icon.html"
            page.write_text('<html><body style="margin:0;background:transparent">'
                            f'{icon(size, rounded=rounded, maskable=mask)}</body></html>')
            dest = root / rel
            subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                            "--force-device-scale-factor=1", "--default-background-color=00000000",
                            f"--window-size={size},{size}", f"--screenshot={dest}", page.as_uri()],
                           check=True, capture_output=True, timeout=60)
            out.append(dest)
    return out


if __name__ == "__main__":
    for f in write(Path(sys.argv[1]) if len(sys.argv) > 1 else None):
        print("wrote", f)


NAME = "Bento"


def user_agent() -> str:
    """How Bento says who it is when it reads a page for somebody: its name, its version and where to read about it, in the
    form sites expect. It was "AgentOS/0.1": an old name, and a form Yahoo Finance and others refuse outright (429), so a
    mission told to use their prices was turned away while any browser got them. Nothing about the person is in it."""
    try:
        v = (Path(__file__).parent / "VERSION").read_text().strip()
    except OSError:
        v = ""
    return f"Mozilla/5.0 (compatible; BentoBox/{v or '0'}; +https://bentoboxos.com)"
_OLD_NAME = r"AgentOS(?!\w|/|\.(?:app|lnk|desktop|py|md)\b)"
_AN_OLD = re.compile(r"\b([Aa])n " + _OLD_NAME)
_OLD = re.compile(r"(?<![\w/~\-])" + _OLD_NAME)


def words(text: str) -> str:
    """What a model reads, with the product called by its name. Prompts written over the years
    say "AgentOS" (the old name, still the code's), and a model repeats what it reads: a reply
    said "AgentOS" to a person who has only ever seen Bento. Applied where text leaves for a
    model (the lead's system prompt, a CLI's context and system files, tool descriptions), never
    to the person's own words, a file's contents or a tool's answer. A folder, a header or a file
    that is really called that keeps its name: told `~/Bento`, a model looked in a folder that
    isn't there."""
    if not text or "AgentOS" not in text:
        return text
    return _OLD.sub(NAME, _AN_OLD.sub(r"\1 " + NAME, text))

