"""Bento's mark: a bento box seen from above.

One tall compartment and two small ones, white on the Porcelain indigo, with a dot in
the tall one for the agent that lives in the box. It replaced the triangle, which said
nothing about the name and was teal on a product whose look had moved to indigo.

Every place the mark is drawn reads it from here or is checked against it by
tests/test_brand.py: the page's glyph (inside a `.mark` that already has the accent
gradient behind it), the full icon for launchers and the files written by
`python -m agentos.brand` (the PNG icons and the Pi's boot logo). The website draws
the same shapes (bento-box-os-com: build.py LOGO).

Stdlib only.
"""

from __future__ import annotations

import sys
from pathlib import Path

#: The gradient behind the mark, Porcelain's --acc-grad.
STOPS = (("0", "#4f46e5"), (".55", "#6236e0"), ("1", "#8b2fd6"))
#: The dot's colour where nothing behind it can lend one.
INK = "#5135d9"

# The shapes, on a 64-unit square. The compartments sit 12 in from each edge.
_BOXES = ('<rect x="12" y="12" width="19" height="40" rx="6"/>'
          '<rect x="34" y="12" width="18" height="18" rx="6"/>'
          '<rect x="34" y="34" width="18" height="18" rx="6"/>')
_DOT = (21.5, 32, 4)


def _grad(gid: str = "bg") -> str:
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in STOPS)
    return f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">{stops}</linearGradient>'


#: The glyph alone, for a `.mark` that paints the gradient itself. The dot takes the
#: theme's accent, so it matches whatever the mark sits on.
GLYPH = ('<svg viewBox="10 10 44 44" width="70%" height="70%" style="display:block" aria-hidden="true">'
         f'<g fill="#fff">{_BOXES}</g>'
         f'<circle cx="{_DOT[0]}" cy="{_DOT[1]}" r="{_DOT[2]}" style="fill:var(--acc,{INK})"/></svg>')


def icon(size: int = 64, *, rounded: bool = True, maskable: bool = False) -> str:
    """The whole mark as an SVG file. `maskable` draws it full bleed with the box inside the
    safe circle, for a launcher that cuts its own shape; `rounded=False` is for one that
    rounds corners itself (Apple's touch icon)."""
    inner = f'<g fill="#fff">{_BOXES}</g><circle cx="{_DOT[0]}" cy="{_DOT[1]}" r="{_DOT[2]}" fill="{INK}"/>'
    if maskable:
        inner = f'<g transform="translate(32 32) scale(.78) translate(-32 -32)">{inner}</g>'
    rx = 16 if rounded and not maskable else 0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{size}" height="{size}">'
            f'<defs>{_grad()}</defs><rect width="64" height="64" rx="{rx}" fill="url(#bg)"/>{inner}</svg>\n')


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
