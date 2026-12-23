"""How a made file looks: a closed set of themes, and whether words fit.

A theme is colours and two fonts Office already has on every computer, so nothing is embedded and
nothing falls back to something ugly. A person's own colour (`accent`) replaces the theme's, and the
ink on it is worked out from its brightness, never assumed.

`lines`/`fit` are how a layout knows words fit before anything draws them. PowerPoint shrinks
nothing by itself in a file it did not write, so a box that is too small is words over words. Widths
are Helvetica's, per character, which is close to every font used here; `ROOM` is the margin for the
ones that run wider."""
from __future__ import annotations

import re

ROOM = 1.06

#: bg the page, ink its words, soft the quieter words, rule a hairline, panel a card, accent the colour,
#: deep a dark field for covers and closings, chart the four colours of a chart's series in order (checked for
#: colour-blind readers with the dataviz validator, neighbours apart and 3:1 on the page), the heading and body fonts.
THEMES = {
    "studio": {"title": "Studio", "bg": "FFFFFF", "ink": "15151C", "soft": "6A6A78", "rule": "DEDEE6", "panel": "F5F5F9",
               "accent": "4B3FE0", "deep": "17153B", "chart": ("4B3FE0", "0E9384", "D9680F", "C0339B"), "head": "Arial", "body": "Arial"},
    "paper": {"title": "Paper", "bg": "FBF7F0", "ink": "241F1A", "soft": "6B6156", "rule": "E2D8CA", "panel": "F3EBDF",
              "accent": "B04226", "deep": "2E211B", "chart": ("B9472A", "2C7FB8", "B8860B", "8E4585"), "head": "Georgia", "body": "Calibri"},
    "forest": {"title": "Forest", "bg": "FAFBF7", "ink": "17231D", "soft": "5B675F", "rule": "D8E0D8", "panel": "EDF3EC",
               "accent": "1A7049", "deep": "0F2F24", "chart": ("1A7F55", "2456B8", "D9680F", "8E45A0"), "head": "Georgia", "body": "Calibri"},
    "ocean": {"title": "Ocean", "bg": "FFFFFF", "ink": "0E2230", "soft": "566A77", "rule": "D6E1E8", "panel": "EDF5F9",
              "accent": "0B6FA8", "deep": "072A40", "chart": ("0B6FA8", "C2410C", "0E9384", "7A5BD0"), "head": "Calibri", "body": "Calibri"},
    "sun": {"title": "Sun", "bg": "FFFBF2", "ink": "1E2347", "soft": "5F627A", "rule": "EBE1CC", "panel": "FFF1D2",
            "accent": "C94A17", "deep": "1E2A5A", "chart": ("D9541E", "2456B8", "0E9384", "8E45A0"), "head": "Trebuchet MS", "body": "Trebuchet MS"},
    "mono": {"title": "Mono", "bg": "FFFFFF", "ink": "111111", "soft": "6B6B6B", "rule": "D4D4D4", "panel": "F3F3F3",
             "accent": "D31027", "deep": "111111", "chart": ("D31027", "2A6FBB", "B8860B", "0E9384"), "head": "Arial", "body": "Arial"},
    "night": {"title": "Night", "bg": "10141F", "ink": "F3EFE6", "soft": "A5AEC0", "rule": "2C3548", "panel": "1A2131",
              "accent": "F0BE5C", "deep": "080B13", "chart": ("C9922E", "3F8FD0", "D0623F", "9A74E0"), "head": "Calibri", "body": "Calibri"},
}
DEFAULT = "studio"
STACK = {"Arial": "Arial, 'Liberation Sans', Helvetica, sans-serif", "Georgia": "Georgia, Gelasio, 'Liberation Serif', serif",
         "Calibri": "Calibri, Carlito, 'Segoe UI', Arial, sans-serif",
         "Trebuchet MS": "'Trebuchet MS', 'Fira Sans', 'Segoe UI', Arial, sans-serif"}
_HEX = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16)


def light(h: str) -> float:
    """Relative luminance, 0 black to 1 white (WCAG)."""
    v = [c / 255 for c in _rgb(h)]
    r, g, b = (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in v)
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a: str, b: str) -> float:
    x, y = sorted((light(a), light(b)), reverse=True)
    return (x + .05) / (y + .05)


def mix(a: str, b: str, k: float) -> str:
    """a with k of b in it, so a pale colour is a solid one: no format's transparency is trusted."""
    return "".join(f"{round(p + (q - p) * k):02X}" for p, q in zip(_rgb(a), _rgb(b), strict=True))


def on(h: str) -> str:
    """The ink for words on this colour."""
    return "FFFFFF" if contrast(h, "FFFFFF") >= contrast(h, "15151C") else "15151C"


def colour(v) -> str:
    m = _HEX.match(str(v or "").strip())
    if not m:
        return ""
    h = m.group(1)
    return (h if len(h) == 6 else "".join(c * 2 for c in h)).upper()


def theme(name: str = "", accent: str = "") -> dict:
    t = dict(THEMES.get(str(name or "").strip().lower()) or THEMES[DEFAULT])
    a = colour(accent)
    if a:
        t["accent"] = a
        if light(t["bg"]) > .5:
            t["deep"] = mix(a, "0B0B12", .78)
    # a colour too pale for words on this page is still a fill; words take a darker (or lighter) one
    ac, k = t["accent"], 0.0
    while contrast(ac, t["bg"]) < 4.5 and k < 1:
        k += .08
        ac = mix(t["accent"], t["ink"], k)
    t["word"] = ac
    t["on"], t["on_deep"] = on(t["accent"]), on(t["deep"])
    t["pale"] = mix(t["bg"], t["accent"], .12)
    t["deep_soft"] = mix(t["deep"], t["on_deep"], .68)
    # a person's own colour leads a chart; the others stay the theme's, whose order was checked
    t["series"] = [a or t["chart"][0], *t["chart"][1:]]
    return t


# ---------------------------------------------------------------- does it fit

_W = {**dict.fromkeys("iljI.,:;'|!", .25), **dict.fromkeys("ftr()[]/\\- ", .31), **dict.fromkeys("Jsckvxyz", .5),
      **dict.fromkeys("abdeghnopqu0123456789$₹€£?*\"", .556), **dict.fromkeys("EFLTZ", .61), **dict.fromkeys("ABKPSVXY&", .667),
      **dict.fromkeys("CDHNRUw", .722), **dict.fromkeys("GOQ", .778), **dict.fromkeys("Mm", .833), **dict.fromkeys("W%@", .92)}


def width(text: str, size: float, bold: bool = False) -> float:
    """About how wide this is, in inches."""
    return sum(_W.get(c, .56 if ord(c) < 0x2E80 else 1.0) for c in text) * size / 72 * (1.07 if bold else 1.0) * ROOM


def lines(text: str, w: float, size: float, bold: bool = False) -> int:
    n = 0
    for seg in str(text).split("\n"):
        n, at = n + 1, 0.0
        for word in seg.split(" "):
            ww = width(word, size, bold)
            if at and at + width(" ", size) + ww > w:
                n, at = n + 1, ww
            else:
                at += (width(" ", size) if at else 0) + ww
            while at > w:                                  # one long word breaks where it must
                n, at = n + 1, at - w
    return n


LEAD = 1.2


def height(text: str, w: float, size: float, bold: bool = False, lead: float = LEAD) -> float:
    return lines(text, w, size, bold) * size * lead / 72


def fit(text: str, w: float, h: float, most: float, least: float, bold: bool = False, lead: float = LEAD) -> tuple[float, bool]:
    """The largest size these words fit this box at, and whether they fit at all."""
    s = most
    while s > least and (height(text, w, s, bold, lead) > h or max((width(x, s, bold) for x in text.split()), default=0) > w):
        s -= 1 if s > 16 else .5
    return s, height(text, w, s, bold, lead) <= h * 1.02
