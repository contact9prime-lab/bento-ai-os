"""The Stage: an answer shown, not only written.

Asked for as "if I ask what are the hottest places on earth it shows them on the map in
front of me … every answer becomes a story of images in front of me". While the agent
answers it may call `show_scene`, and each scene appears on the person's screen as it
arrives: a chart, a world map with places and countries, key numbers, a timeline, a chain
of steps, a table. A forwarded brain is silent until its last word (fifty seconds, measured
in chat), and these arrive DURING that silence, so the screen is telling the story while
the text is still being written.

Four rules keep it honest, each pinned by tests/test_stage.py:

- **A scene is a closed set, read field by field** (`clean`), the avatars/office argument:
  the page draws exactly these kinds and fields, an unknown field is dropped and NAMED, and
  every list is capped, because a scene is drawn on a phone too.
- **Numbers say where they came from.** A chart, a map with values, key numbers and a table
  need a `source`, or `illustrative: true`, which the page prints on the scene as
  "Illustrative, not data". A plausible chart of numbers nobody measured is the most
  convincing kind of wrong this OS could put on a screen.
- **The scene belongs to the chat, never the model's choice of chat.** `_conv` is injected
  by the agent loop (like `create_app`'s), and a scene is filed under the question it
  answers (`answer_to`, the conversation's last message from the person), so a reopened
  chat replays each answer's own story. A call with no conversation is refused in words.
- **Everything is text on the page.** The page builds every label with textContent and SVG
  text nodes, never markup, because a scene's words are often a web page's.

Kept free of HTTP and asyncio, like brief.py: `bento story` reads the same rows with the
server down, and `text()` is the terminal's face of a scene.
"""

from __future__ import annotations

import json
import math
import re
import time
import uuid

KINDS = ("chart", "map", "numbers", "timeline", "steps", "table", "image", "video", "film",
         "blueprint", "model")
CHART_TYPES = ("line", "area", "bar", "scatter", "pie")
NEEDS_SOURCE = ("chart", "map", "numbers", "table")   # the kinds that carry measurements

MAX_PER_ANSWER = 8       # a story, not a slideshow
MAX_SERIES = 8
MAX_POINTS = 1500        # per series; a year of daily closes fits
MAX_MARKERS = 300
MAX_ITEMS = 12
MAX_EVENTS = 40
MAX_COLS = 8
MAX_ROWS = 60
TEXT = 300               # a caption or a note
LABEL = 80

COMMON = ("kind", "title", "caption", "say", "source", "illustrative")
FIELDS = {
    "chart": ("chart_type", "series", "x_label", "y_label", "unit", "marks"),
    "map": ("points", "regions", "view", "unit"),
    "numbers": ("items",),
    "timeline": ("events",),
    "steps": ("items", "ordered"),
    "table": ("columns", "rows"),
    "image": ("url", "asset", "alt", "credit"),
    "video": ("url", "start"),
    "film": ("shots", "look"),
    "blueprint": ("subject", "form", "unit", "parts", "links", "unknowns", "facts", "look_for",
                  "model", "style", "ground"),
    "model": ("solids", "style", "weather", "ground"),
}

# an ordinary answer stands in a world that fits it (storyroom.py), and a place on a city's map carries what it is about.
# Bento picks both from the words; the agent may name them.
WORLD_KINDS = ("chart", "map", "numbers", "timeline", "steps", "table", "image")
WORLDS = ("studio", "night", "space", "sea", "paper")
PLACE_THINGS = ("cup", "glass", "bowl", "bed", "book", "bag", "tree", "house", "temple", "health", "ball")

# A blueprint takes a thing apart instead of presenting it: its parts, how they connect,
# the real numbers and how sure anyone is of each, and what nobody can tell from outside.
# Asked for as "give me a fine blueprint of Burj Khalifa … opens the building inside out and
# I can literally drill into anything". The parts nest, so the person drills on the page
# without waiting on a model; past the last level, Go deeper asks for that part's own.
# `form` is how a level is laid out: tower (built in layers along a height, bottom first),
# exploded (a thing made of parts round a core) or flow (a process, in order).
BP_FORMS = ("tower", "exploded", "flow")
BP_CERTAINTY = ("known", "estimated", "unclear")
# a state is never colour alone: the page draws each with its icon and its word
BP_STATUS = ("ok", "refused", "asked", "waiting", "failed", "stopped", "running")
BP_DEPTH = 4             # levels of parts under the subject
BP_CHILDREN = 12         # parts at one level: more than that is a list, not a drawing
BP_NODES = 160           # parts in all; a blueprint is drawn on a phone too
BP_FACTS = 6
BP_LINKS = 160
BP_UNKNOWNS = 6
BP_HEADLINE = 8          # the whole's own key numbers, the spec table
# what a part carries besides its parts: what it does (role), HOW it works, what it is made
# of, its limits or how it fails. A blueprint that only names parts is a list with lines.
BP_PART = ("name", "id", "role", "detail", "how", "made_of", "limits", "facts", "from", "to",
           "width", "certainty", "status", "source", "evidence", "form", "parts", "unknowns",
           "steps", "like", "look_for")
BP_STEPS = 6             # how it works, in order: what happens first, then next
# A part's or the whole's picture (bppicture.py) is set by the server only: found on Commons
# from `look_for` (search words, never an address) or drawn on the person's tap.
# what flows along a link. Each is drawn with its own line and a word, never colour alone.
BP_FLOWS = ("load", "power", "fluid", "heat", "air", "data", "signal", "control", "material",
            "money", "people")
# a part with fewer facts than this and no how is THIN: the page says so rather than letting
# a name with a line under it pass for a part that was taken apart
BP_THIN_FACTS = 2

# A film is a short 3D animation the page plays from a shot list, asked for as "stage
# generation should have video generation too … the AI should decide the level". The model
# never writes code for it: it picks each shot's subject and camera from these closed sets,
# and the page's own three.js painter (24l-stage.js `stageFilm`) builds and moves the scene.
# A picture somebody can believe is drawn from what the model said, and nothing it wrote runs.
FILM_SUBJECTS = ("city", "tower", "bars", "rocket", "factory", "solar", "road", "conveyor",
                 "crowd", "globe")
FILM_CAMERAS = ("orbit", "push", "rise", "fly", "top")
FILM_LOOKS = ("day", "dusk", "night")
MAX_SHOTS = 6
SHOT_S = (2, 8)          # seconds a shot may last; a film is under half a minute
# A model is a thing or a place built in 3D from solids, asked for as "paper style detailed
# blueprint with brown paper and black lines, a bit animated … if I have to build Kyoto with
# pink leaves and trees I should be able to see them coming to life". The film's rule again:
# the model picks shapes, places and colours from these closed sets and the page's own painter
# (24x-model.js) inks the plan on the sheet, raises it into 3D and sets it moving. Nothing the
# model wrote runs. A blueprint may carry the same solids as `model`, each naming the part it draws.
MODEL_PRIMS = ("box", "cylinder", "cone", "pyramid", "sphere", "dome", "roof", "ring", "arch")
MODEL_PROPS = ("tree", "blossom", "pine", "palm", "bamboo", "bush", "rock", "mountain", "cloud",
               "water", "house", "building", "pagoda", "torii", "bridge", "lantern", "wall",
               "column", "stairs", "path", "person", "bird", "boat", "car", "plane")
MODEL_SHAPES = MODEL_PRIMS + MODEL_PROPS
MODEL_STYLES = ("real", "paper", "blueprint", "hologram")
MODEL_WEATHER = ("none", "petals", "leaves", "snow", "rain", "fireflies", "sparks")
MODEL_GROUND = ("none", "grass", "water", "sand", "snow", "stone", "space")
MODEL_MOVES = ("spin", "sway", "bob", "drift", "orbit", "flow", "walk")
# a colour is one of these words or #rrggbb; on paper it is a wash under the ink
MODEL_COLORS = ("pink", "red", "orange", "gold", "yellow", "green", "leaf", "teal", "blue", "sky",
                "navy", "purple", "brown", "wood", "stone", "grey", "white", "black", "sand", "glass")
# a ready-made thing with no size given stands at its usual one, in metres
MODEL_SIZE = {"tree": (4, 6, 4), "blossom": (5, 5.5, 5), "pine": (3.5, 8, 3.5), "palm": (4, 8, 4),
              "bamboo": (1.6, 7, 1.6), "bush": (2, 1.4, 2), "rock": (2, 1.4, 1.8),
              "mountain": (40, 22, 40), "cloud": (8, 2.4, 5), "water": (30, 0.1, 12),
              "house": (7, 6, 6), "building": (10, 24, 10), "pagoda": (9, 26, 9), "torii": (7, 7, 1),
              "bridge": (12, 3, 3.5), "lantern": (1, 2, 1), "wall": (12, 2.6, 0.5),
              "column": (1.2, 8, 1.2), "stairs": (4, 2, 4), "path": (3, 0.05, 20),
              "person": (0.6, 1.8, 0.4), "bird": (1.4, 0.5, 0.8), "boat": (6, 5, 2.2),
              "car": (4.2, 1.5, 1.8), "plane": (10, 3, 10)}
MODEL_SOLIDS = 80        # things in one model
MODEL_COPIES = 60        # one thing scattered: a grove is one solid
MODEL_PIECES = 600       # copies in all; it is drawn on a laptop with no graphics card too
MODEL_SPAN = 2000.0      # any unit: the page fits the whole model to the sheet
VIEWS = ("world", "africa", "asia", "europe", "north america", "south america", "oceania",
         "middle east", "india")
# lon_min, lat_min, lon_max, lat_max
VIEW_BOX = {
    "world": (-180, -58, 180, 84), "africa": (-20, -36, 53, 38), "asia": (25, -12, 150, 60),
    "europe": (-25, 34, 45, 72), "north america": (-170, 7, -50, 75),
    "south america": (-85, -57, -32, 14), "oceania": (110, -50, 180, 5),
    "middle east": (25, 10, 65, 42), "india": (66, 5, 98, 37),
}


# C0/C1 controls (a terminal escape retitles windows) and bidi overrides, the
# teamlink.plain rule: a scene's words are often a web page's.
_CONTROLS = re.compile("[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def _s(v, n: int = LABEL) -> str:
    """A label: one line of plain text, no controls, cut at a word."""
    t = " ".join(_CONTROLS.sub(" ", str(v if v is not None else "")).split())
    if len(t) <= n:
        return t
    cut = t[:n - 1].rsplit(" ", 1)[0] if " " in t[:n - 1] else t[:n - 1]
    return cut + "…"


def _num(v):
    """A finite number, or None. Strings like '1,234.5' and '12%' are numbers too:
    a model copying a table off a page writes them that way."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        t = v.strip().replace(",", "").rstrip("%").strip()
        try:
            f = float(t)
        except ValueError:
            return None
        return f if math.isfinite(f) else None
    return None


def _x(v):
    """An x value keeps its kind: a number, or a label (a date, a category)."""
    n = _num(v) if not isinstance(v, str) else None
    return n if n is not None else _s(v, 40)


def _list(v) -> list:
    return v if isinstance(v, list) else []


def clean(spec: dict) -> tuple[dict, list[str]]:
    """The scene the page will draw, and the names of what was dropped. Raises ValueError
    with a sentence the model can act on when the scene cannot be drawn at all."""
    if not isinstance(spec, dict):
        raise ValueError("a scene is an object with a kind")
    kind = str(spec.get("kind") or "").strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    own = {"look": WORLDS, "thing": PLACE_THINGS if kind == "map" else ()} if kind in WORLD_KINDS else {}
    dropped = [k for k in spec if k not in COMMON + FIELDS[kind] and k not in own and not k.startswith("_")]
    sc: dict = {"kind": kind, "title": _s(spec.get("title"), 120),
                "caption": _s(spec.get("caption"), TEXT),
                "say": _s(spec.get("say") or "", TEXT),
                "source": _s(spec.get("source"), 200),
                "illustrative": bool(spec.get("illustrative"))}
    getattr(_KIND, kind)(spec, sc, dropped)
    for k, may in own.items():
        v = str(spec.get(k) or "").strip().lower()
        if v in may:
            sc[k] = v
        elif v:
            dropped.append(f"{k} {v[:24]!r}")
    measured = (kind in NEEDS_SOURCE and not (kind == "map" and not any(
        r.get("value") is not None for r in sc.get("regions", []) + sc.get("points", [])))) or (
        kind == "film" and any(sh.get("value") is not None or sh.get("items")
                               for sh in sc.get("shots", []))) or (
        kind == "blueprint" and (bool(sc.get("facts")) or _bp_measured(sc.get("parts", []))))
    if measured and not sc["source"] and not sc["illustrative"]:
        raise ValueError("say where these numbers came from (source: a site, a dataset or "
                         "a URL), or set illustrative: true when they are an example")
    return sc, dropped


class _KIND:
    @staticmethod
    def chart(spec, sc, dropped):
        ct = str(spec.get("chart_type") or "line").lower()
        if ct not in CHART_TYPES:
            dropped.append(f"chart_type {ct!r}")
            ct = "line"
        series = []
        for s in _list(spec.get("series"))[:MAX_SERIES]:
            if not isinstance(s, dict):
                continue
            pts = []
            for p in _list(s.get("points"))[:MAX_POINTS]:
                if isinstance(p, dict):
                    p = [p.get("x"), p.get("y")]
                if not isinstance(p, (list, tuple)) or len(p) < 2:
                    continue
                y = _num(p[1])
                if y is None:
                    continue
                pts.append([_x(p[0]), y])
            if pts:
                series.append({"name": _s(s.get("name"), 40), "points": pts})
        if not series:
            raise ValueError("a chart needs series: [{name, points: [[x, y], …]}] with numbers for y")
        if ct == "pie":
            series = series[:1]
            series[0]["points"] = [p for p in series[0]["points"] if p[1] > 0][:MAX_ITEMS]
        marks = []
        for m in _list(spec.get("marks"))[:12]:
            if not isinstance(m, dict):
                continue
            y = _num(m.get("y"))
            x = m.get("x")
            if y is None and x is None:
                continue
            marks.append({**({"y": y} if y is not None else {}),
                          **({"x": _x(x)} if x is not None else {}), "text": _s(m.get("text"), 60)})
        sc.update(chart_type=ct, series=series, marks=marks, x_label=_s(spec.get("x_label"), 40),
                  y_label=_s(spec.get("y_label"), 40), unit=_s(spec.get("unit"), 12))

    @staticmethod
    def map(spec, sc, dropped):
        pts = []
        for p in _list(spec.get("points"))[:MAX_MARKERS]:
            if not isinstance(p, dict):
                continue
            lat, lon = _num(p.get("lat")), _num(p.get("lon"))
            if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            pts.append({"lat": round(lat, 4), "lon": round(lon, 4), "label": _s(p.get("label"), 48),
                        "value": _num(p.get("value")), "note": _s(p.get("note"), 120)})
        regions = []
        for r in _list(spec.get("regions"))[:200]:
            if not isinstance(r, dict) or not str(r.get("country") or "").strip():
                continue
            regions.append({"country": _s(r.get("country"), 60), "value": _num(r.get("value")),
                            "label": _s(r.get("label"), 60)})
        if not pts and not regions:
            raise ValueError("a map needs points: [{lat, lon, label, value?}] or "
                             "regions: [{country, value?}]")
        view = str(spec.get("view") or "").strip().lower()
        if view and view not in VIEWS:
            dropped.append(f"view {view!r}")
            view = ""
        # lines join the places only when they are a journey (route: true); a set of places
        # that are each their own story is pins with notes, never a route nobody took
        sc.update(points=pts, regions=regions, view=view or "", unit=_s(spec.get("unit"), 12),
                  route=bool(spec.get("route")))

    @staticmethod
    def numbers(spec, sc, dropped):
        items = []
        for it in _list(spec.get("items"))[:MAX_ITEMS]:
            if not isinstance(it, dict) or it.get("value") in (None, ""):
                continue
            items.append({"label": _s(it.get("label"), 48), "value": _s(it.get("value"), 24),
                          "unit": _s(it.get("unit"), 12), "delta": _s(it.get("delta"), 24),
                          "note": _s(it.get("note"), 120), "open": _open(it.get("open"))})
        if not items:
            raise ValueError("numbers needs items: [{label, value, unit?, delta?, note?}]")
        sc["items"] = items

    @staticmethod
    def timeline(spec, sc, dropped):
        ev = []
        for e in _list(spec.get("events"))[:MAX_EVENTS]:
            if isinstance(e, dict) and (e.get("when") or e.get("label")):
                ev.append({"when": _s(e.get("when"), 32), "label": _s(e.get("label"), 80),
                           "note": _s(e.get("note"), 160)})
        if not ev:
            raise ValueError("a timeline needs events: [{when, label, note?}]")
        sc["events"] = ev

    @staticmethod
    def steps(spec, sc, dropped):
        items = []
        for it in _list(spec.get("items"))[:MAX_ITEMS]:
            if isinstance(it, str):
                it = {"title": it}
            if isinstance(it, dict) and (it.get("title") or it.get("text")):
                items.append({"title": _s(it.get("title"), 100), "text": _s(it.get("text"), 200),
                              "note": _s(it.get("note"), 120), "open": _open(it.get("open"))})
        if not items:
            raise ValueError("steps needs items: [{title, text?}], in order")
        sc["items"] = items
        # ordered: false is a list (things waiting, not a sequence): no numbers, no arrows
        sc["ordered"] = spec.get("ordered") is not False

    @staticmethod
    def image(spec, sc, dropped):
        """A picture: an https address on the web, or an asset this machine made or keeps
        (generate_image, save_asset), drawn from /api/assets/<id>/file."""
        url, asset = str(spec.get("url") or "").strip(), str(spec.get("asset") or "").strip()
        if asset and not _ASSET.match(asset):
            raise ValueError("asset must be the id of one of your assets (list_assets shows them)")
        if not asset and not (url.startswith("https://") and len(url) <= 2000 and " " not in url):
            raise ValueError("an image needs url: an https address, or asset: one of your assets' ids")
        sc.update(url="" if asset else url, asset=asset, alt=_s(spec.get("alt") or sc["title"], 160),
                  credit=_s(spec.get("credit"), 120))

    @staticmethod
    def video(spec, sc, dropped):
        """A YouTube video, played from youtube-nocookie.com: a tutorial, a talk, a clip."""
        vid = youtube_id(str(spec.get("url") or ""))
        if not vid:
            raise ValueError("a video needs url: a YouTube address (watch, youtu.be, shorts or embed)")
        start = _num(spec.get("start"))
        sc.update(video=vid, start=int(start) if start and start > 0 else 0,
                  url=f"https://www.youtube.com/watch?v={vid}")

    @staticmethod
    def film(spec, sc, dropped):
        """A short 3D animation, as a shot list: each shot a subject and a camera move from
        the closed sets, a few seconds, and the line said over it. Numbers in a shot (a bar
        each, a tower's height, a crowd's size) need a source like any chart."""
        look = str(spec.get("look") or "day").strip().lower()
        if look not in FILM_LOOKS:
            dropped.append(f"look {look!r}")
            look = "day"
        shots = []
        for sh in _list(spec.get("shots"))[:MAX_SHOTS]:
            if not isinstance(sh, dict):
                continue
            subj = str(sh.get("subject") or "").strip().lower()
            if subj not in FILM_SUBJECTS:
                dropped.append(f"subject {subj!r}")
                continue
            cam = str(sh.get("camera") or "orbit").strip().lower()
            if cam not in FILM_CAMERAS:
                dropped.append(f"camera {cam!r}")
                cam = "orbit"
            secs = _num(sh.get("seconds"))
            secs = int(min(SHOT_S[1], max(SHOT_S[0], secs))) if secs is not None else 4
            out = {"subject": subj, "camera": cam, "seconds": secs,
                   "text": _s(sh.get("text"), 120), "unit": _s(sh.get("unit"), 12),
                   "value": _num(sh.get("value"))}
            if subj == "bars":
                out["items"] = [{"label": _s(it.get("label"), 24), "value": v}
                                for it in _list(sh.get("items"))[:8]
                                if isinstance(it, dict) and (v := _num(it.get("value"))) is not None]
                if not out["items"]:
                    dropped.append("a bars shot with no items")
                    continue
            if subj == "globe":
                out["points"] = [{"lat": round(la, 3), "lon": round(lo, 3), "label": _s(pt.get("label"), 32)}
                                 for pt in _list(sh.get("points"))[:12] if isinstance(pt, dict)
                                 and (la := _num(pt.get("lat"))) is not None and (lo := _num(pt.get("lon"))) is not None
                                 and -90 <= la <= 90 and -180 <= lo <= 180]
            shots.append(out)
        if not shots:
            raise ValueError("a film needs shots: [{subject, camera, seconds, text}], subject one of "
                             + ", ".join(FILM_SUBJECTS) + "; camera one of " + ", ".join(FILM_CAMERAS))
        sc.update(shots=shots, look=look)

    @staticmethod
    def blueprint(spec, sc, dropped):
        """A thing taken apart: parts that nest, each with what it does, its numbers, how sure
        anyone is, and its own parts. Read field by field at every level; what is dropped is
        named with where it was (parts[2].colour), so the model can correct itself."""
        form = str(spec.get("form") or "").strip().lower()
        if form and form not in BP_FORMS:
            dropped.append(f"form {form!r}")
            form = ""
        seen: set[str] = set()
        count = [0]
        parts = _bp_parts(spec.get("parts"), 1, "parts", seen, count, dropped)
        if len(parts) < 2:
            raise ValueError("a blueprint needs parts: at least two [{name, role, parts?: […]}], "
                             "each part what it is and what it does")
        if count[0] > BP_NODES:
            dropped.append(f"{count[0] - BP_NODES} parts past the limit of {BP_NODES}")
        links = []
        for i, ln in enumerate(_list(spec.get("links"))[:BP_LINKS]):
            if not isinstance(ln, dict):
                continue
            a, b = _bp_ref(ln.get("from"), seen), _bp_ref(ln.get("to"), seen)
            if not a or not b or a == b:
                dropped.append(f"links[{i}] (names a part that is not there)")
                continue
            links.append(_bp_link(ln, a, b, f"links[{i}]", dropped))
        sc.update(subject=_s(spec.get("subject") or sc["title"], 80) or "The whole",
                  form=form or _bp_form_of(parts), unit=_s(spec.get("unit"), 12), parts=parts,
                  links=links, facts=_bp_facts(spec.get("facts"), BP_HEADLINE),
                  unknowns=[_s(u, 160) for u in _list(spec.get("unknowns"))[:BP_UNKNOWNS]
                            if str(u or "").strip()], look_for=_s(spec.get("look_for"), 90))
        if not sc["title"]:
            sc["title"] = sc["subject"]
        # what it looks like, in 3D: the same solids a model scene is made of, each naming its part
        if spec.get("model"):
            raw = spec["model"].get("solids") if isinstance(spec["model"], dict) else spec["model"]
            solids = _solids(raw, "model", dropped, seen)
            if solids:
                sc["model"] = solids
        if spec.get("style"):
            sc["style"] = _one_of(spec.get("style"), MODEL_STYLES, "real", "style", dropped)
        if spec.get("ground") and sc.get("model"):       # where its 3D form stands: space, water…
            g = _one_of(spec.get("ground"), MODEL_GROUND, "none", "ground", dropped)
            if g != "none":
                sc["ground"] = g

    @staticmethod
    def model(spec, sc, dropped):
        """A thing or a place in 3D, as solids from the closed set: where each stands, how big,
        what colour, how many, and whether it moves. Read field by field; what is dropped is named."""
        solids = _solids(spec.get("solids"), "solids", dropped, None)
        if not solids:
            raise ValueError("a model needs solids: [{shape, at: [x, y, z], size: [w, h, d], color?, "
                             "label?, count?, spread?, turn?, move?}], shape one of "
                             + ", ".join(MODEL_SHAPES))
        sc.update(solids=solids,
                  style=_one_of(spec.get("style"), MODEL_STYLES, "real", "style", dropped),
                  weather=_one_of(spec.get("weather"), MODEL_WEATHER, "none", "weather", dropped),
                  ground=_one_of(spec.get("ground"), MODEL_GROUND, "none", "ground", dropped))

    @staticmethod
    def table(spec, sc, dropped):
        cols = [_s(c, 40) for c in _list(spec.get("columns"))[:MAX_COLS]]
        rows = []
        for r in _list(spec.get("rows"))[:MAX_ROWS]:
            if isinstance(r, dict):
                r = [r.get(c) for c in cols]
            if isinstance(r, (list, tuple)) and r:
                rows.append([_s(c, 60) for c in list(r)[:len(cols) or MAX_COLS]])
        if not cols or not rows:
            raise ValueError("a table needs columns: [...] and rows: [[...], …]")
        sc.update(columns=cols, rows=rows)


def _one_of(v, allowed: tuple, default: str, name: str, dropped: list) -> str:
    w = str(v or default).strip().lower()
    if w not in allowed:
        dropped.append(f"{name} {w!r}")
        return default
    return w


_HEX = re.compile(r"^#[0-9a-f]{6}$")


def _vec(v, n: int, lo: float, hi: float, default: float):
    """n numbers held to a range; a single number fills every place (size: 3 is a cube)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = [v] * n
    out = []
    for i in range(n):
        x = _num(v[i]) if isinstance(v, (list, tuple)) and i < len(v) else None
        out.append(round(min(hi, max(lo, x)), 3) if x is not None else default)
    return out


def _solids(raw, where: str, dropped: list, parts: set | None) -> list:
    """A model's solids, each read alone. `parts` is the blueprint's part ids when the model
    belongs to one: a solid may name the part it draws, and a name that is no part is dropped."""
    out, pieces = [], 0
    items = _list(raw)
    if len(items) > MODEL_SOLIDS:
        dropped.append(f"{where}: {len(items) - MODEL_SOLIDS} past {MODEL_SOLIDS}")
    known = ("shape", "at", "size", "color", "colour", "label", "count", "spread", "turn", "tilt",
             "move", "tiers", "part", "note", "look_for")
    for i, so in enumerate(items[:MODEL_SOLIDS]):
        at = f"{where}[{i}]"
        if not isinstance(so, dict):
            continue
        shape = str(so.get("shape") or "").strip().lower()
        if shape not in MODEL_SHAPES:
            dropped.append(f"{at}.shape {shape!r}")
            continue
        dropped += [f"{at}.{k}" for k in so if k not in known and not str(k).startswith("_")]
        pos = so.get("at")
        if isinstance(pos, (list, tuple)) and len(pos) == 2:      # [x, z] on the ground
            pos = [pos[0], 0, pos[1]]
        node = {"shape": shape, "at": _vec(pos, 3, -MODEL_SPAN, MODEL_SPAN, 0.0),
                "size": _vec(so.get("size") or MODEL_SIZE.get(shape), 3, 0.01, MODEL_SPAN, 1.0)}
        col = str(so.get("color") or so.get("colour") or "").strip().lower()
        if col:
            if col in MODEL_COLORS or _HEX.match(col):
                node["color"] = col
            else:
                dropped.append(f"{at}.color {col!r}")
        if str(so.get("label") or "").strip():
            node["label"] = _s(so.get("label"), 40)
            if str(so.get("note") or "").strip():      # what the tour says at this stop
                node["note"] = _s(so.get("note"), 160)
        # words to look a real model up by (stagemodels.py); the model it finds is the server's
        # field (`mesh`), which nothing the agent sends can set
        if str(so.get("look_for") or "").strip():
            node["look_for"] = _s(so.get("look_for"), 60)
        n = _num(so.get("count"))
        n = int(min(MODEL_COPIES, max(1, n))) if n is not None else 1
        n = max(1, min(n, MODEL_PIECES - pieces))
        pieces += n
        if n > 1:
            node["count"] = n
            node["spread"] = _vec(so.get("spread"), 2, 0.0, MODEL_SPAN, 10.0)
        turn = _num(so.get("turn"))
        if turn:
            node["turn"] = round(turn % 360, 1)
        tilt = _num(so.get("tilt"))
        if tilt:
            node["tilt"] = round(tilt % 360, 1)
        move = str(so.get("move") or "").strip().lower()
        if move:
            if move in MODEL_MOVES:
                node["move"] = move
            else:
                dropped.append(f"{at}.move {move!r}")
        tiers = _num(so.get("tiers"))
        if tiers is not None:
            node["tiers"] = int(min(12, max(1, tiers)))
        if so.get("part"):
            pid = _bp_ref(so.get("part"), parts) if parts is not None else ""
            if pid:
                node["part"] = pid
            else:
                dropped.append(f"{at}.part (names a part that is not there)")
        out.append(node)
    return out


def has_model(sc: dict) -> bool:
    """True when the page draws this scene in 3D: a model, a blueprint that carries one, or a
    tower blueprint with heights, which the page stacks into one itself (bpAutoModel)."""
    if sc.get("kind") == "model":
        return True
    if sc.get("kind") != "blueprint":
        return False
    if sc.get("model"):
        return True
    return sc.get("form") == "tower" and sum(
        1 for p in sc.get("parts") or [] if p.get("from") is not None and p.get("to") is not None) >= 2


def _bp_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32] or "part"


def _bp_ref(v, seen: set) -> str:
    """A link end: a part's id, or its name as the model wrote it."""
    v = str(v or "").strip()
    if v in seen:
        return v
    sl = _bp_slug(v)
    return sl if sl in seen else ""


def _bp_link(ln: dict, a: str, b: str, at: str, dropped: list) -> dict:
    kind = str(ln.get("kind") or "").strip().lower()
    if kind and kind not in BP_FLOWS:
        dropped.append(f"{at}.kind {kind!r}")
        kind = ""
    return {"from": a, "to": b, "verb": _s(ln.get("verb"), 40), "kind": kind}


# what a model writes in a unit when there is none
_NO_UNIT = {"n/a", "na", "none", "-", "—", "null"}


def _bp_facts(raw, cap: int = BP_FACTS) -> list:
    out = []
    for f in _list(raw)[:cap]:
        if isinstance(f, dict) and str(f.get("value") if f.get("value") is not None else "").strip():
            unit = _s(f.get("unit"), 12)
            out.append({"label": _s(f.get("label"), 40), "value": _s(f.get("value"), 28),
                        "unit": "" if unit.lower() in _NO_UNIT else unit})
    return out


def bp_thin(p: dict) -> bool:
    """A part that names a thing and says almost nothing about it."""
    return len(p.get("facts") or []) < BP_THIN_FACTS and not p.get("how") and not p.get("detail")


def _bp_form_of(parts: list) -> str:
    """The layout a level gets when the model named none: heights mean a tower."""
    return "tower" if any(p.get("from") is not None or p.get("to") is not None for p in parts) \
        else "exploded"


def _bp_parts(raw, depth: int, where: str, seen: set, count: list, dropped: list) -> list:
    out = []
    items = _list(raw)
    if len(items) > BP_CHILDREN:
        dropped.append(f"{where}: {len(items) - BP_CHILDREN} past {BP_CHILDREN} at one level")
    for i, p in enumerate(items[:BP_CHILDREN]):
        at = f"{where}[{i}]"
        if isinstance(p, str):
            p = {"name": p}
        if not isinstance(p, dict) or not str(p.get("name") or "").strip():
            dropped.append(f"{at} (a part needs a name)")
            continue
        count[0] += 1
        if count[0] > BP_NODES:
            continue
        dropped += [f"{at}.{k}" for k in p if k not in BP_PART and not str(k).startswith("_")]
        name = _s(p.get("name"), 60)
        pid = _bp_slug(str(p.get("id") or name))
        base, n = pid, 2
        while pid in seen:
            pid, n = f"{base}-{n}", n + 1
        seen.add(pid)
        cert = str(p.get("certainty") or "known").strip().lower()
        if cert not in BP_CERTAINTY:
            dropped.append(f"{at}.certainty {cert!r}")
            cert = "known"
        status = str(p.get("status") or "").strip().lower()
        if status and status not in BP_STATUS:
            dropped.append(f"{at}.status {status!r}")
            status = ""
        form = str(p.get("form") or "").strip().lower()
        if form and form not in BP_FORMS:
            dropped.append(f"{at}.form {form!r}")
            form = ""
        facts = _bp_facts(p.get("facts"))
        lo, hi = _num(p.get("from")), _num(p.get("to"))
        if lo is not None and hi is not None and hi < lo:
            lo, hi = hi, lo
        w = _num(p.get("width"))
        node = {"id": pid, "name": name, "role": _s(p.get("role"), 160),
                "detail": _s(p.get("detail"), 600), "how": _s(p.get("how"), 600),
                "made_of": _s(p.get("made_of"), 200), "limits": _s(p.get("limits"), 300),
                "facts": facts, "certainty": cert,
                "status": status, "source": _s(p.get("source"), 200),
                "evidence": _s(p.get("evidence"), 240),
                "unknowns": [_s(u, 160) for u in _list(p.get("unknowns"))[:4] if str(u or "").strip()],
                "steps": [_s(x, 160) for x in _list(p.get("steps"))[:BP_STEPS]
                          if isinstance(x, (str, int, float)) and str(x).strip()],
                "like": _s(p.get("like"), 160), "look_for": _s(p.get("look_for"), 90),
                "from": lo, "to": hi,
                # 0 to 1 is a share of the widest; over 1 is the real width in the scene's unit
                "width": (round(max(0.02, w), 3) if w <= 1 else round(min(w, 1e7), 3))
                if w is not None and w > 0 else None}
        kids = []
        if p.get("parts"):
            if depth >= BP_DEPTH:
                dropped.append(f"{at}.parts (deeper than {BP_DEPTH} levels; Go deeper asks for them)")
            else:
                kids = _bp_parts(p.get("parts"), depth + 1, f"{at}.parts", seen, count, dropped)
        node["parts"] = kids
        node["form"] = (form or _bp_form_of(kids)) if kids else ""
        out.append(node)
    return out


def _bp_measured(parts: list, covered: bool = False) -> bool:
    """True when a part carries numbers (facts, heights) that nothing says the source of.
    A part's own source covers it and everything inside it."""
    for p in parts:
        mine = covered or bool(p.get("source"))
        if not mine and (p.get("facts") or p.get("from") is not None or p.get("to") is not None):
            return True
        if _bp_measured(p.get("parts") or [], mine):
            return True
    return False


def bp_walk(parts: list, depth: int = 1):
    """Every part with its depth, parents before children: the terminal's and the tests' view."""
    for p in parts:
        yield p, depth
        yield from bp_walk(p.get("parts") or [], depth + 1)


_ASSET = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
# A card that opens something on this machine: only a Brief item or a Brief group, so a
# story the Brief built can be acted on. Nothing a model writes can name another door.
_OPEN = re.compile(r"^brief:(needs_you|decide|fyi|done|[0-9a-f]{6,32})$")


def _open(v) -> str:
    v = str(v or "").strip()
    return v if _OPEN.match(v) else ""
_YT = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})")


def youtube_id(url: str) -> str:
    """The 11-character id of a YouTube address, or ''. Nothing but YouTube is played."""
    from urllib.parse import urlparse
    u = (url or "").strip()
    host = (urlparse(u if "://" in u else "https://" + u).hostname or "").lower()
    if host not in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
                    "www.youtube-nocookie.com", "youtube-nocookie.com", "music.youtube.com"):
        return ""
    m = _YT.search(u)
    return m.group(1) if m else ""


# -- the terminal's face -----------------------------------------------------------------

_BARS = "▁▂▃▄▅▆▇█"


def _spark(ys: list[float]) -> str:
    if not ys:
        return ""
    if len(ys) > 48:
        step = len(ys) / 48
        ys = [ys[int(i * step)] for i in range(48)]
    lo, hi = min(ys), max(ys)
    span = (hi - lo) or 1
    return "".join(_BARS[min(7, int((y - lo) / span * 7.999))] for y in ys)


def _fmt(n) -> str:
    if n is None:
        return ""
    return f"{n:,.0f}" if abs(n) >= 100 else f"{n:,.2f}".rstrip("0").rstrip(".")


def model_line(solids: list) -> str:
    """A model in words: what stands in it, named things first. The terminal and a phone's
    caption say this, because neither can turn it round."""
    named = [f"{so['label']} ({so['shape']})" for so in solids if so.get("label")]
    counts: dict[str, int] = {}
    for so in solids:
        if not so.get("label"):
            counts[so["shape"]] = counts.get(so["shape"], 0) + so.get("count", 1)
    rest = [f"{n} × {k}" if n > 1 else k for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]
    return "Built in 3D: " + ", ".join((named + rest)[:14])


def text(sc: dict) -> str:
    """A scene in plain lines, for `bento story` and the terminal chat."""
    head = f"▶ {sc.get('title') or sc['kind']}"
    out = [head]
    if sc.get("caption"):
        out.append(f"  {sc['caption']}")
    k = sc["kind"]
    if k == "chart":
        u = sc.get("unit") or ""
        for s in sc["series"]:
            ys = [p[1] for p in s["points"]]
            if sc["chart_type"] in ("bar", "pie") and len(ys) <= MAX_ITEMS * 2:
                top = max(abs(y) for y in ys) or 1
                out.append(f"  {s['name']}" if s["name"] else "")
                for x, y in s["points"]:
                    out.append(f"  {str(x)[:18]:<18} {'█' * max(1, round(abs(y) / top * 24))} {_fmt(y)}{u}")
            else:
                out.append(f"  {s['name'] or 'series'}: {_spark(ys)}  "
                           f"{_fmt(ys[0])}{u} → {_fmt(ys[-1])}{u} (low {_fmt(min(ys))}, high {_fmt(max(ys))})")
        for m in sc.get("marks", []):
            out.append(f"  ┄ {m['text']}" + (f" at {_fmt(m['y'])}{u}" if "y" in m else f" at {m.get('x')}"))
    elif k == "map":
        u = sc.get("unit") or ""
        for p in sc["points"]:
            v = f" {_fmt(p['value'])}{u}" if p["value"] is not None else ""
            out.append(f"  ● {p['label'] or '·'}{v}  ({p['lat']:.1f}, {p['lon']:.1f})"
                       + (f" — {p['note']}" if p["note"] else ""))
        for r in sc["regions"]:
            v = f" {_fmt(r['value'])}{u}" if r["value"] is not None else ""
            out.append(f"  ▧ {r['country']}{v}" + (f" — {r['label']}" if r["label"] else ""))
    elif k == "numbers":
        for it in sc["items"]:
            out.append(f"  {it['label']}: {it['value']}{it['unit']}"
                       + (f" ({it['delta']})" if it["delta"] else "")
                       + (f" — {it['note']}" if it["note"] else ""))
    elif k == "timeline":
        for e in sc["events"]:
            out.append(f"  {e['when']:>10} │ {e['label']}" + (f" — {e['note']}" if e["note"] else ""))
    elif k == "steps":
        for i, it in enumerate(sc["items"], 1):
            out.append(f"  {i}. {it['title']}" + (f" — {it['text']}" if it["text"] else ""))
    elif k == "image":
        out.append(f"  🖼 {sc.get('alt') or 'a picture'}  {sc.get('url') or '(one of your assets: ' + sc.get('asset', '') + ')'}")
    elif k == "video":
        out.append(f"  ▶ https://youtu.be/{sc['video']}" + (f"?t={sc['start']}" if sc.get("start") else ""))
    elif k == "film":
        for i, sh in enumerate(sc["shots"], 1):
            v = f" {_fmt(sh['value'])}{sh['unit']}" if sh.get("value") is not None else ""
            out.append(f"  {i}. [{sh['seconds']}s {sh['camera']} · {sh['subject']}]{v}"
                       + (f" {sh['text']}" if sh["text"] else ""))
            for it in sh.get("items") or []:
                out.append(f"       {it['label']}: {_fmt(it['value'])}{sh['unit']}")
            if sh.get("points"):
                out.append("       " + ", ".join(p["label"] or f"{p['lat']:.1f}, {p['lon']:.1f}"
                                                for p in sh["points"]))
    elif k == "big":
        out.append(f"  ◉ a picture to stand in: bento stage pictures {sc.get('big', '')}")
    elif k == "model":
        out.append("  ◈ " + model_line(sc["solids"]))
        extra = [w for w in (sc.get("ground"), sc.get("weather")) if w and w != "none"]
        if extra:
            out.append("    " + ", ".join(extra))
    elif k == "blueprint":
        u = sc.get("unit") or ""
        out.append(f"  ⌖ {sc['form']} · {sum(1 for _ in bp_walk(sc['parts']))} parts")
        if sc.get("facts"):
            out.append("  " + " · ".join(f"{f['label']} {bp_value(f)}".strip() for f in sc["facts"]))
        if sc.get("picture"):
            out.append("  " + bp_picture_line(sc["picture"]))
        out += _bp_lines(sc["parts"], "  ", u)
        for x in sc.get("unknowns") or []:
            out.append(f"  ? {x}")
    elif k == "table":
        w = [max(len(c), *(len(r[i]) if i < len(r) else 0 for r in sc["rows"])) for i, c in enumerate(sc["columns"])]
        w = [min(x, 24) for x in w]
        out.append("  " + "  ".join(c[:w[i]].ljust(w[i]) for i, c in enumerate(sc["columns"])))
        for r in sc["rows"][:20]:
            out.append("  " + "  ".join((r[i] if i < len(r) else "")[:w[i]].ljust(w[i]) for i in range(len(w))))
    if sc.get("illustrative"):
        out.append("  (illustrative, not data)")
    elif sc.get("source"):
        out.append(f"  source: {sc['source']}")
    return "\n".join(x for x in out if x != "")


BP_MARK = {"ok": "✓", "refused": "✕", "asked": "?", "waiting": "⏸", "failed": "⚠",
           "stopped": "■", "running": "●"}


def bp_value(f: dict) -> str:
    """A fact's value with its unit: '828 m', '$1.69', '12%'. A word unit gets a space."""
    v, u = str(f.get("value") or ""), str(f.get("unit") or "")
    if not u or u in v:          # "$1.69" with unit "$" already says it
        return v
    return f"{v} {u}" if u[:1].isalpha() else v + u


def bp_picture_line(pic: dict) -> str:
    """A picture in words, always with where it came from."""
    if pic.get("made") == "drawn":
        return f"▣ drawing: illustrative, drawn by {pic.get('credit') or 'an image model'}"
    return (f"▣ picture: {pic.get('title') or ''} · {pic.get('credit') or ''} · "
            f"{pic.get('licence') or ''} · {pic.get('page') or ''}")


def _bp_lines(parts: list, pad: str, unit: str) -> list[str]:
    out = []
    for i, p in enumerate(parts):
        last = i == len(parts) - 1
        span = ""
        if p.get("from") is not None or p.get("to") is not None:
            span = f" [{_fmt(p.get('from'))} → {_fmt(p.get('to'))}{(' ' + unit) if unit else ''}]"
        mark = f"{BP_MARK[p['status']]} " if p.get("status") else ""
        cert = "" if p.get("certainty", "known") == "known" else f" ({p['certainty']})"
        facts = "; ".join(f"{f['label']} {bp_value(f)}".strip() for f in p.get("facts") or [])
        out.append(f"{pad}{'└─' if last else '├─'} {mark}{p['name']}{span}{cert}"
                   + (f" — {p['role']}" if p.get("role") else "") + (f"  · {facts}" if facts else ""))
        more = pad + ("   " if last else "│  ")
        if p.get("how"):
            out.append(f"{more}  how: {p['how'][:160]}")
        for n, st in enumerate(p.get("steps") or [], 1):
            out.append(f"{more}  {n}. {st}")
        if p.get("like"):
            out.append(f"{more}  like: {p['like']}")
        if p.get("picture"):
            out.append(f"{more}  {bp_picture_line(p['picture'])}")
        if p.get("evidence"):
            out.append(f"{more}  ↳ {p['evidence']}")
        out += _bp_lines(p.get("parts") or [], pad + ("   " if last else "│  "), unit)
    return out


# -- kept with the chat ------------------------------------------------------------------

def _ensure(store) -> None:
    """The tables are in memory.SCHEMA; this covers a Store opened by older code."""
    if getattr(store, "_stage_ready", False):
        return
    names = {r[0] for r in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"stage_scenes", "stage_boards", "stage_links"} <= names:
        from .memory import SCHEMA
        store.db.executescript(SCHEMA)
    store._stage_ready = True


def add(store, conversation_id: str, scene: dict, answer_to: str = "") -> dict:
    """File a cleaned scene under the question it answers. Returns the row the page gets.
    `answer_to`: a question already known (a BIG picture asked for later, big.py)."""
    if not conversation_id:
        raise ValueError("this run has no chat to show it in, so put it in words instead")
    _ensure(store)
    row = store.db.execute("SELECT id FROM messages WHERE conversation_id=? AND role='user' "
                           "ORDER BY created_at DESC LIMIT 1", (conversation_id,)).fetchone()
    answer_to = answer_to or (row[0] if row else "")
    n = store.db.execute("SELECT COUNT(*) FROM stage_scenes WHERE conversation_id=? AND answer_to=?",
                         (conversation_id, answer_to)).fetchone()[0]
    if n >= MAX_PER_ANSWER:
        raise ValueError(f"this answer already has {MAX_PER_ANSWER} scenes; say the rest in words")
    if n == 0:
        # the first scene of a new story: was it asked for by "Go deeper" on a scene?
        ask = _DEEPER.pop((_who(), conversation_id), None)
        if not ask:
            # asked from the Stage's chat inside a part of a blueprint: the story that answers
            # is that part gone deeper, a branch of the tree, and Back returns to that part
            ask = _asked_inside(store, conversation_id, answer_to)
        if ask and time.time() - ask[2] < DEEPER_S and ask[0] != answer_to:
            store.db.execute("INSERT OR REPLACE INTO stage_links (conversation_id, answer_to, "
                             "parent_answer_to, parent_seq, created_at) VALUES (?,?,?,?,?)",
                             (conversation_id, answer_to, ask[0], ask[1], time.time()))
    sid = uuid.uuid4().hex[:12]
    now = time.time()
    store.db.execute("INSERT INTO stage_scenes (id, conversation_id, answer_to, seq, scene, created_at) "
                     "VALUES (?,?,?,?,?,?)",
                     (sid, conversation_id, answer_to, n + 1, json.dumps(scene), now))
    store.db.commit()
    return {"id": sid, "conversation_id": conversation_id, "answer_to": answer_to,
            "seq": n + 1, "scene": scene, "created_at": now}


# "Go deeper" on a scene: the page asks for it, then sends the question as an ordinary chat
# message. The story that answers it is linked to the scene when its first scene arrives,
# whichever brain answers (Claude Code saves its messages in another place than the
# built-in loop). Kept in memory per person and chat, for DEEPER_S.
DEEPER_S = 1800
_DEEPER: dict = {}


def _who() -> str:
    try:
        from . import users
        return users.current() or ""
    except Exception:
        return ""


def ask_deeper(store, conversation_id: str, answer_to: str, seq: int, part: str = "") -> str:
    """Remember that the next story in this chat goes deeper on that scene, and return
    the question to send. Refused for a scene that is not there. `part` is a blueprint
    part's id: the question asks for that part taken apart, named with where it sits."""
    scenes = story(store, conversation_id, answer_to)
    hit = next((s for s in scenes if s["seq"] == int(seq)), None)
    if not hit:
        raise ValueError("that scene is not there")
    sc = hit["scene"]
    path = []
    if part:      # checked before it is remembered: a refusal must not move the link
        if sc.get("kind") != "blueprint":
            raise ValueError("only a blueprint has parts")
        path = _bp_path(sc.get("parts") or [], str(part))
        if not path:
            raise ValueError("that part is not in this blueprint")
    _DEEPER[(_who(), conversation_id)] = (answer_to, int(seq), time.time())
    if path:
        p, within = path[-1], [x["name"] for x in path[:-1]]
        where = " › ".join([sc.get("subject") or sc.get("title") or "it"] + within)
        return (f"Go deeper on \"{p['name']}\" in {where}"
                + (f" ({p['role']})" if p.get("role") else "")
                + ". Take it apart as its own blueprint on the Stage: what it is made of, how the "
                  "pieces work together, the real numbers with their source, and what is unclear.")
    about = sc.get("title") or sc["kind"]
    return (f"Go deeper on \"{about}\"" + (f" ({sc['caption']})" if sc.get("caption") else "")
            + ". Explain it properly and show it as its own story on the Stage: what is behind it, "
              "the numbers, places, pictures or videos that make it clear.")


def _bp_path(parts: list, pid: str) -> list:
    """The parts from the top down to the one with this id, or []."""
    for p in parts:
        if p.get("id") == pid:
            return [p]
        sub = _bp_path(p.get("parts") or [], pid)
        if sub:
            return [p] + sub
    return []


def stage_at_of(store, message_id: str) -> dict | None:
    """Where in a blueprint's tree a message was asked (the Stage's chat files it), or None."""
    if not message_id:
        return None
    r = store.db.execute("SELECT meta FROM messages WHERE id=?", (message_id,)).fetchone()
    try:
        at = (json.loads(r[0]) if r and r[0] else {}).get("stage_at")
    except (ValueError, TypeError):
        return None
    return at if isinstance(at, dict) and at.get("scene") else None


def _asked_inside(store, conversation_id: str, answer_to: str):
    """(parent answer_to, parent seq, now) when this question was asked inside a part of a
    blueprint in this chat; None at a blueprint's top level, which is a new version instead."""
    at = stage_at_of(store, answer_to)
    if not at or not at.get("path"):
        return None
    r = store.db.execute("SELECT answer_to, seq FROM stage_scenes WHERE id=? AND conversation_id=?",
                         (at["scene"], conversation_id)).fetchone()
    return (r[0], r[1], time.time()) if r else None


def links(store, conversation_id: str) -> dict:
    """Each deeper story -> its parent, and the part it went into (`path`) when it was asked
    from inside a blueprint, so Back opens the blueprint at that part."""
    _ensure(store)
    rows = store.db.execute("SELECT answer_to, parent_answer_to, parent_seq FROM stage_links "
                            "WHERE conversation_id=?", (conversation_id,)).fetchall()
    out = {}
    for a, p, q in rows:
        out[a] = {"answer_to": p, "seq": q}
        at = stage_at_of(store, a) or {}
        if at.get("path"):
            out[a].update(path=at["path"], scene=at.get("scene") or "")
    return out


def stories(store, conversation_id: str) -> list[dict]:
    """Each answer's scenes, oldest answer first: [{answer_to, scenes: [...]}]."""
    _ensure(store)
    rows = store.db.execute("SELECT id, answer_to, seq, scene, created_at FROM stage_scenes "
                            "WHERE conversation_id=? ORDER BY created_at", (conversation_id,)).fetchall()
    out: dict[str, dict] = {}
    for sid, ans, seq, scene, at in rows:
        try:
            sc = json.loads(scene)
        except ValueError:
            continue
        st = out.setdefault(ans or "", {"answer_to": ans or "", "scenes": []})
        st["scenes"].append({"id": sid, "seq": seq, "scene": sc, "created_at": at})
    ln = links(store, conversation_id)
    for a, st in out.items():
        st["parent"] = ln.get(a)
        # which of its scenes others went deeper on: {seq: [answer_to, …]}
        st["deeper"] = {}
    for a, p in ln.items():
        if p["answer_to"] in out:
            out[p["answer_to"]]["deeper"].setdefault(str(p["seq"]), []).append(a)
            # a branch of the tree: a story asked from inside one of its blueprint's parts
            if p.get("path") and a in out and out[a]["scenes"]:
                first = out[a]["scenes"][0]["scene"]
                out[p["answer_to"]].setdefault("branches", []).append(
                    {"answer_to": a, "scene": p["scene"], "path": p["path"],
                     "title": first.get("subject") or first.get("title") or ""})
    return list(out.values())


def latest_conversation(store) -> str:
    _ensure(store)
    row = store.db.execute("SELECT conversation_id FROM stage_scenes ORDER BY created_at DESC LIMIT 1").fetchone()
    return row[0] if row else ""


def story(store, conversation_id: str, answer_to: str) -> list[dict]:
    for st in stories(store, conversation_id):
        if st["answer_to"] == (answer_to or ""):
            return st["scenes"]
    return []


def library(store, limit: int = 200) -> list[dict]:
    """Every story this person has been shown, newest first: the visual memory. Each
    carries the question it answered, so the list reads as what was asked."""
    _ensure(store)
    rows = store.db.execute(
        "SELECT s.conversation_id, s.answer_to, COUNT(*), MIN(s.created_at), MAX(s.created_at), "
        "m.content, c.title FROM stage_scenes s "
        "LEFT JOIN messages m ON m.id = s.answer_to "
        "LEFT JOIN conversations c ON c.id = s.conversation_id "
        "GROUP BY s.conversation_id, s.answer_to ORDER BY MAX(s.created_at) DESC LIMIT ?",
        (int(limit),)).fetchall()
    out = []
    for cid, ans, n, first, last, question, title in rows:
        top = store.db.execute("SELECT scene FROM stage_scenes WHERE conversation_id=? AND answer_to=? "
                               "ORDER BY seq LIMIT 4", (cid, ans)).fetchall()
        kinds, titles, big = [], [], ""
        for (raw,) in top:
            try:
                sc = json.loads(raw)
            except ValueError:
                continue
            kinds.append(sc.get("kind", ""))
            big = big or str(sc.get("big") or "")
            titles.append(sc.get("title", ""))
        out.append({"conversation_id": cid, "answer_to": ans or "", "scenes": n,
                    "question": _s(_question(question or ""), 160), "chat": title or "",
                    "kinds": kinds, "titles": [t for t in titles if t], **({"big": big} if big else {}),
                    "first_at": first, "last_at": last})
    return out


def _question(text: str) -> str:
    """The person's words, without a schedule's or a refresh's bracketed preamble."""
    t = (text or "").strip()
    while t.startswith("["):
        end = t.find("]")
        if end < 0:
            break
        t = t[end + 1:].strip()
    return t


# -- boards: a saved story that can keep itself fresh -------------------------------------

EVERY = {"": 0, "hour": 3600, "day": 86400, "week": 7 * 86400}
EVERY_WORDS = {"": "kept as it is", "hour": "refreshed every hour", "day": "refreshed every day",
               "week": "refreshed every week"}
REFRESH_LINE = ("[Refreshing a saved Stage board. Nobody is waiting on this answer, so do not ask "
                "questions. Look the facts up again now and show the answer with show_scene, as "
                "you did before: the board replaces its old scenes with these.]")


def save_board(store, conversation_id: str, answer_to: str, title: str = "", every: str = "") -> dict:
    _ensure(store)
    if every not in EVERY:
        raise ValueError("every must be one of: never, hour, day, week")
    scenes = story(store, conversation_id, answer_to)
    if not scenes:
        raise ValueError("there is no story there to save")
    row = store.db.execute("SELECT content FROM messages WHERE id=?", (answer_to,)).fetchone()
    question = _question(row[0] if row else "")
    if every and not question:
        raise ValueError("this story has no question to ask again, so it can only be kept as it is")
    now = time.time()
    hit = store.db.execute("SELECT id FROM stage_boards WHERE conversation_id=? AND answer_to=?",
                           (conversation_id, answer_to)).fetchone()
    bid = hit[0] if hit else uuid.uuid4().hex[:12]
    title = _s(title or scenes[0]["scene"].get("title") or question, 80)
    nxt = now + EVERY[every] if every else None
    if hit:
        store.db.execute("UPDATE stage_boards SET title=?, every=?, next_run=? WHERE id=?",
                         (title, every, nxt, bid))
    else:
        store.db.execute("INSERT INTO stage_boards (id, title, question, conversation_id, answer_to, every, "
                         "next_run, last_run, last_status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (bid, title, question, conversation_id, answer_to, every, nxt, None, "", now))
    store.db.commit()
    return board(store, bid)


def _board_row(r) -> dict:
    keys = ("id", "title", "question", "conversation_id", "answer_to", "every", "next_run",
            "last_run", "last_status", "created_at")
    d = dict(zip(keys, r))
    d["when"] = EVERY_WORDS.get(d["every"] or "", "")
    return d


def board(store, bid: str) -> dict | None:
    _ensure(store)
    r = store.db.execute("SELECT id, title, question, conversation_id, answer_to, every, next_run, "
                         "last_run, last_status, created_at FROM stage_boards WHERE id=?", (bid,)).fetchone()
    return _board_row(r) if r else None


def boards(store) -> list[dict]:
    _ensure(store)
    rows = store.db.execute("SELECT id, title, question, conversation_id, answer_to, every, next_run, "
                            "last_run, last_status, created_at FROM stage_boards "
                            "ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        b = _board_row(r)
        b["scenes"] = story(store, b["conversation_id"], b["answer_to"])
        out.append(b)
    return out


def due_boards(store, now: float | None = None) -> list[dict]:
    _ensure(store)
    now = time.time() if now is None else now
    rows = store.db.execute("SELECT id FROM stage_boards WHERE every != '' AND next_run IS NOT NULL "
                            "AND next_run <= ?", (now,)).fetchall()
    return [board(store, r[0]) for r in rows]


def claim(store, bid: str) -> None:
    """Taken before the refresh runs, so a slow one is not started twice."""
    store.db.execute("UPDATE stage_boards SET next_run=NULL, last_status='refreshing' WHERE id=?", (bid,))
    store.db.commit()


def refreshed(store, bid: str, conversation_id: str, answer_to: str, ok: bool, note: str = "") -> dict | None:
    """Point the board at the new story when the refresh showed one; otherwise keep the
    old story and say why. A board that silently went blank would be worse than stale."""
    b = board(store, bid)
    if not b:
        return None
    now = time.time()
    nxt = now + EVERY[b["every"]] if b["every"] else None
    if ok and story(store, conversation_id, answer_to):
        store.db.execute("UPDATE stage_boards SET conversation_id=?, answer_to=?, last_run=?, "
                         "last_status='ok', next_run=? WHERE id=?",
                         (conversation_id, answer_to, now, nxt, bid))
    else:
        store.db.execute("UPDATE stage_boards SET last_run=?, last_status=?, next_run=? WHERE id=?",
                         (now, _s(note or "the refresh showed nothing new, so the last story stays", 200),
                          nxt, bid))
    store.db.commit()
    return board(store, bid)


def drop_board(store, bid: str) -> bool:
    _ensure(store)
    cur = store.db.execute("DELETE FROM stage_boards WHERE id=?", (bid,))
    store.db.commit()
    return cur.rowcount > 0


# -- the person's settings ---------------------------------------------------------------

DEFAULTS = {"big": True, "app": ""}


def settings(cfg: dict) -> dict:
    """`big`: show answers on the Stage without being asked. `app`: '' is the Stage,
    otherwise the id of one of the person's own apps that is handed each scene."""
    st = cfg.get("stage") if isinstance(cfg.get("stage"), dict) else {}
    return {"big": bool(st.get("big", DEFAULTS["big"])), "app": str(st.get("app") or "")}


#: How the live Stage may be drawn, and "auto": what the device's own timing says.
LEVELS = ("auto", "light", "full", "cinematic")
MAX_DEVICES = 12


def clean_device(d) -> dict | None:
    """One screen's look and its timings, read field by field. The page measures them (24zm-big.js);
    they are numbers and a short name, kept so the choice holds on that device and can be read back."""
    if not isinstance(d, dict) or not re.fullmatch(r"[a-z0-9]{6,24}", str(d.get("id") or "")):
        return None
    t = d.get("t") if isinstance(d.get("t"), dict) else {}

    def ms(k):
        try:
            v = float(t[k])
        except (KeyError, TypeError, ValueError):
            return None
        return round(v, 1) if 0 <= v < 60000 else None
    word = lambda v, n: "".join(c for c in str(v or "") if c.isprintable())[:n].strip()     # noqa: E731
    return {"id": d["id"], "name": word(d.get("name"), 60) or "A browser", "level": d.get("level") if d.get("level") in LEVELS else "auto", "asked": bool(d.get("asked")),
            "t": {"full": ms("full"), "cine": ms("cine"), "none": bool(t.get("none")), "soft": bool(t.get("soft")), "card": word(t.get("card"), 90), "size": word(t.get("size"), 16), "at": _when(t.get("at"))}}


def _when(v) -> int:
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def devices(cfg: dict) -> list[dict]:
    st = cfg.get("stage") if isinstance(cfg.get("stage"), dict) else {}
    return [x for x in (clean_device(d) for d in st.get("devices") or []) if x][:MAX_DEVICES]


def keep_device(cfg: dict, d) -> dict | None:
    """The newest first; one row a device."""
    x = clean_device(d)
    if x:
        st = dict(cfg.get("stage") or {})
        st["devices"] = [x, *[y for y in devices(cfg) if y["id"] != x["id"]]][:MAX_DEVICES]
        cfg["stage"] = st
    return x


BP_LINE = ("Asked what is inside something, how a building, a machine, a body, an organisation or a "
           "system is built, or for a blueprint, show ONE blueprint scene, and make it the main scene: it "
           "takes the thing apart so the person can open any part on their screen. form is tower for "
           "something built in layers along a height (a building, a rocket, the earth; parts bottom "
           "first, with from and to as heights in unit, and width as how wide each part really is in the "
           "same unit, so the outline is drawn to scale; only when you cannot know it, 0 to 1 as a share "
           "of the widest), exploded for a thing made of parts round a core (an engine, "
           "a watch, a cell, a company) or flow for a process in order. Show the OUTLINE quickly: six to "
           "ten parts, each with its role, how it works (how), two or three facts, and the names of the "
           "parts inside it; the whole's own key numbers in facts; links between parts (from, to, a "
           "verb, and kind: what flows along it, one of " + ", ".join(BP_FLOWS) + "); what nobody "
           "outside can know in unknowns. The Stage then fills in every part on its own, looked up and "
           "three levels deep, so show it once and do not show it again while it fills. Each part may "
           "say what it is made of (made_of), its limits or how it fails (limits), and how sure anyone "
           "is (certainty known, estimated or unclear). A child part may take another form (a tower's "
           "foundation drawn exploded). Give look_for: the words to search for a cutaway or diagram of "
           "the whole (\"CFM56 turbofan cutaway\"); the Stage finds a free drawing with them. Never "
           "give a picture address in a blueprint. Give model too: what the thing looks like as "
           "five to thirty solids (the shapes of a model scene), each with part: the name of the "
           "part it draws, so the blueprint opens as a 3D drawing the person turns, pulls apart and "
           "taps into. A tower with heights is stacked in 3D for you. A blueprint explains a thing that "
           "exists: never show one, or a model, of something you are making for the person in this turn "
           "(a website, an app, a document). They watch that being made on its plan, with work_plan.")
MODEL_LINE = ("Asked to build, imagine, design or show a place, a scene or an object (Kyoto in spring, a "
              "castle on a hill, a space station, a battle on a city street), show ONE model scene: it is "
              "drawn in ink on the sheet, rises into 3D and comes to life, and the person turns it round. "
              "You place solids: each {shape, at: [x, y, z] (x right, z towards the viewer, y the height "
              "of its base, 0 on the ground), size: [width, height, depth], color, label}. Shapes: "
              + ", ".join(MODEL_PRIMS) + " to build anything, and ready-made " + ", ".join(MODEL_PROPS)
              + ". count with spread: [width, depth] scatters one thing over an area (a grove of 30 "
              "blossom trees is one solid). turn is degrees round the vertical, tilt lays it over (90 "
              "is on its side along x, so an engine or a pipe is cylinders with tilt 90 on one axis; y "
              "is still its lowest point); move is one of "
              + ", ".join(MODEL_MOVES) + "; tiers is the storeys of a pagoda or a building. color is one of "
              + ", ".join(MODEL_COLORS) + " or #rrggbb. style is real (inked and raised on paper, then it comes to life in "
              "sunlight with cast shadows, the default), paper (ink on brown paper), "
              "blueprint or hologram (projected in the air); weather is one of "
              + ", ".join(MODEL_WEATHER[1:]) + "; ground one of " + ", ".join(MODEL_GROUND[1:]) + " (space "
              "puts it among the stars with no ground: the sphere in the middle shines on the rest, "
              "and whatever has move orbit goes round it, the nearer the faster, its path drawn; a "
              "solar system is a sun at the middle and each planet a sphere at its distance, not to "
              "scale, Saturn with a ring at the same place). Compose it "
              "like a set designer: a ground to stand on, one main thing in the middle and named, "
              "supporting things round it, something that moves, 15 to 50 solids, sizes in metres. "
              "Label only what matters, five to eight things, and give each a note: one sentence the "
              "tour says when the eye stops there (what it is, why it matters). People, boats and cars "
              "move on their own. For a real object that people make or that grows (a chair, a table, "
              "a lamp, a plant, a rock, a barrel, a statue), also give look_for: two or three plain "
              "words for it, the noun last (\"wooden armchair\"). A real model is looked up and stands "
              "where your solid is, at your size; your solid stays as its plan, so still choose the "
              "nearest shape. Not for buildings, vehicles or people: none are in the library yet.")
BIG_LINE = ("Answer BIG: the person watches your answers on the Stage, so anything worth seeing is "
            "SHOWN with show_scene before you write the text: three to six scenes, in story order. "
            "Tell a story, not a slide: open on what matters most (the headline numbers, or a "
            "picture of the main thing), then the detail, and END on what it means for this person "
            "(what to do, what to watch, how it touches what they told you about themselves). Every "
            "caption is the takeaway as a sentence with a verb ('A stampede in Kolkata and a red "
            "alert in Chennai lead the day'), never a label ('Stories by location'). On a map, give "
            "every point a note saying what happened there, in a few words; set route: true only when "
            "the places are a journey. News: the top stories' key numbers, a map with a note on each "
            "place, a picture of the biggest story, and what it means for them. "
            "A how-to or a tutorial: the steps, a picture, and a YouTube video (search the web for "
            "the best tutorial on it and pass its youtube.com address as a video scene). A place: "
            "a map, and a picture of it. Numbers or a trend: a chart or key numbers. A process or a "
            "cause: steps or a timeline. "
            "Choose how big each answer is yourself: a fact gets none, a comparison a chart, and "
            "something that moves, grows or gets built (a launch, a factory, a city growing, a "
            "supply chain, a startup's first year) earns a film: a short 3D animation you write "
            "as three to six shots, each a subject and a camera move with the line said over "
            "it. Open or close a big story with one; never more than one film per answer. "
            "A picture is an https image address you found (a photo "
            "on Wikipedia or the maker's site) or one you made with generate_image. Use real "
            "figures you looked up and name the source; if a picture is only an example, set "
            "illustrative: true. A plain question (a fact, a yes or no, small talk) gets no scenes. "
            + BP_LINE + " " + MODEL_LINE + " "
            "When the person asks to change what is on the Stage (add a place, another chart, "
            "newer figures), show the whole story again with the change: it is kept as a new "
            "version beside the old one.")
ASKED_LINE = ("show_scene puts a chart, a map, key numbers, a timeline, steps, a table, a picture, a "
              "YouTube video, a film (a short 3D animation from a shot list), a blueprint (a thing "
              "taken apart into parts the person can open, level by level) or a model (a place or a "
              "thing built in 3D from solids) on the "
              "person's screen. Use it when they ask to see something; name the source of any "
              "numbers, or set illustrative: true. Asked to change what is on the Stage, show the "
              "whole story again with the change; the old version is kept.")


#: How an answer worth seeing gets made: words first, then the offer (big.py). `SHOW` is the tool's name.
OFFER_LINE = ("Answer in words, short and complete. When they ask to SEE something (show me, where is, compare, map, chart), or the "
              "answer is places, amounts, dates or a list worth looking at, call show_scene with the answer itself as soon as you have "
              "it, before you write: one to three scenes, the first saying it all. It is on their screen at once, each in a world that "
              "fits it: places in one city stand on that city's own streets, so give each its exact name, lat, lon and a note of a few "
              "words; a map of the world is seen from orbit; numbers, charts, steps, dates and tables stand in a room of their own. "
              "Then, when a picture made for this one question would tell them more still (a place and what happened there, a journey, "
              "how something works or grew, how their own week or money or mission is going), call show_big with their question, your "
              "short answer and the facts. Bento draws a real place for it in several minutes, and it asks them first with a button "
              "under your answer, so never ask it in words yourself. Pass now: true only when they said BIG. Give it the facts you have "
              "looked up with where each came from, and for their own things (files, sales, tables) the actual figures, because the "
              "picture may show nothing else. Neither is for a fact, a yes or no, small talk, or something you did for them. When they "
              "want something shown changed, call the same tool again with the change: it is kept as a new version. ")
#: with Answer BIG off: a scene only when they ask to see something, a BIG one only when they say so
OFFER_ASKED = (("or the answer is places, amounts, dates or a list worth looking at, call show_scene", "call show_scene"),
               ("Then, when a picture made for this one question would tell them more still (a place and what happened there, a journey, "
                "how something works or grew, how their own week or money or mission is going), call show_big", "When they ask to see it BIG, call show_big"))

PHONE_LINE = ("This person is on their phone ({surface}). They do not see the Stage live: right after "
              "your reply, every scene you show is sent to them as pictures with a caption each, so "
              "show it exactly as you would at the desk; it is how they see charts, maps, pictures "
              "and videos there. A blueprint works on a phone too: it arrives as pictures (the "
              "drawing, the parts, how it works, each main part opened), as a video with sound, and "
              "as a PDF of drawing sheets. The video shows the thing built in 3D and goes round its "
              "named parts when the blueprint has a 3D form (yours in model, or one the Stage adds), "
              "and walks through its pictures otherwise; never tell them a blueprint cannot be a "
              "video. So asked for a blueprint there, show a blueprint scene, never a list of steps "
              "called a blueprint.")


FILE_LINE = ("Asked for a story as a deck, slides, a presentation, a Word document or a PDF: call stage_file with "
             "the format and name the path it gives in your reply. When this chat already has a story on the "
             "Stage, call it straight away: it saves that story as it was shown, so do not research, redraw or "
             "hand the work to anybody first unless they asked for changes. That is only for a story already "
             "shown here: a deck or a document they ask for on its own is make_deck or make_document. Asked for a reel, a short "
             "video, a clip to post or something for Instagram or TikTok: stage_file with format reel, from the story shown here, "
             "or from the facts you have (look them up first when they aren't known) in about. A look of their own for reels is format reel_style. Never write a video with code.")


#: Said when how to make a blueprint or a model isn't: both are pages of their own, and most questions want neither.
HOW_LINE = ("Before the first blueprint or model of a chat, when how to make one isn't written here, call show_scene with how: \"blueprint\" or "
            "how: \"model\". It answers with what one needs, and shows nothing.")
_WANTS_BP = re.compile(r"blue ?print|cut-?away|cross.?section|exploded|anatomy|x-?ray of|what'?s inside|inside (?:an?|the|of|my)\b|take .{0,40} apart|made of\b"
                       r"|how (?:is|are|does|do|did|was|were) .{0,60}\b(?:built|made|work|works|structured|organi[sz]ed|put together)\b", re.I)
_WANTS_MODEL = re.compile(r"\b3-?d\b|\bimagine\b|\bdraw\b|\bscenes?\b|\bmodel of\b|\bdiorama\b|solar system|space ?(?:station|ship)|\bcastle\b|\bpagoda\b"
                          r"|\b(?:build|design|show) (?:me |us )?(?:a|an|the|my) .{0,30}\b(?:city|town|village|street|garden|island|house|room|temple|bridge|tower|harbou?r|forest|mountain)\b", re.I)


def kinds_shown(store, conversation_id: str) -> set[str]:
    """The kinds of scene this chat has had lately: changing one needs what making one did."""
    try:
        return {str(s.get("kind")) for st in stories(store, conversation_id)[-3:] for s in ((x.get("scene") or x) for x in st["scenes"])} if conversation_id else set()
    except Exception:                                                     # noqa: BLE001
        return set()


def how(kind: str) -> str:
    """What show_scene answers to `how`."""
    return BP_LINE + " " + MODEL_LINE if kind == "blueprint" else MODEL_LINE


def note(cfg: dict, tool: str = "show_scene", surface: str = "", offer: bool = True, text: str | None = None, shown: set | None = None) -> str:
    """`_note`, with how to make a blueprint or a model said only when this question or this chat has to do with one. `text` None says it all."""
    out = _note(cfg, tool, surface, offer)
    if text is None:
        return out
    shown = shown or set()
    bp = "blueprint" in shown or bool(_WANTS_BP.search(text))
    if not bp:
        out = out.replace(BP_LINE.replace("show_scene", tool) + " ", "")
        if "model" not in shown and not _WANTS_MODEL.search(text):
            out = out.replace(MODEL_LINE.replace("show_scene", tool), HOW_LINE.replace("show_scene", tool))
    return out


def _note(cfg: dict, tool: str = "show_scene", surface: str = "", offer: bool = True) -> str:
    """What the lead is told, built-in or forwarded (`tool` is the name it calls it by). On a
    phone channel the Stage line said "the person watches your answers on the Stage", which
    was not true there, and Claude Code answered a Nifty question in words: the phone line
    says where the scenes go instead."""
    # asking for a blueprint is asking to see one, so its guidance goes with Answer BIG off too
    line = BIG_LINE if settings(cfg)["big"] else ASKED_LINE + " " + BP_LINE + " " + MODEL_LINE
    if offer and tool.endswith("show_scene") and surface not in ("telegram", "whatsapp", "task"):
        line = OFFER_LINE
        if not settings(cfg)["big"]:
            for a, b in OFFER_ASKED:
                line = line.replace(a, b)
        line = line + ASKED_LINE + " " + BP_LINE + " " + MODEL_LINE
        line = line.replace("show_big", tool[:-len("show_scene")] + "show_big")
    out = "THE STAGE. " + line.replace("show_scene", tool)
    if tool.endswith("show_scene"):
        from . import maker
        pre = tool[:-len("show_scene")]
        out += " " + FILE_LINE.replace("stage_file", pre + "stage_file").replace("make_", pre + "make_")
        out = maker.LINE.replace("make_", pre + "make_") + "\n\n" + out
    if surface in ("telegram", "whatsapp"):
        out += " " + PHONE_LINE.format(surface={"telegram": "Telegram", "whatsapp": "WhatsApp"}[surface])
    return out


# -- the story as one file: what a phone channel sends ------------------------------------

_UI = __import__("pathlib").Path(__file__).parent / "ui"
REPORT_TOKENS = """:root{--bg:#0b0d1a;--bg2:#13162a;--bg3:#1b1f38;--bg4:#242a4a;--txt:#eef0ff;--dim:#a3a8c9;
--dim2:#7c82a8;--line:#2b3157;--acc:#8b7cff;--acc-grad:linear-gradient(135deg,#6d7cff,#a77bff);
--on-acc:#fff;--warn:#fbbf24;--err:#f87171;--r-sm:8px;--r-md:12px;--r-lg:18px;--tap:36px;
--fs-2xs:11px;--fs-xs:12px;--fs-sm:14px;--fs-md:16px;--fs-base:15px;--fs-lg:21px;
--sans:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;--ease-out:cubic-bezier(.2,.8,.2,1);--el-4:0 10px 30px #0008}
@media (prefers-color-scheme: light){:root{--bg:#f6f6fb;--bg2:#ffffff;--bg3:#eef0f7;--bg4:#e3e6f1;--txt:#14162b;
--dim:#555b7d;--dim2:#7a809f;--line:#dadff0;--acc:#5b4dff;--warn:#b45309}}
body{margin:0;background:#05060e;color:#eef1ff;font:16px/1.5 var(--sans)}
.rp{max-width:980px;margin:0 auto;padding:22px 16px 60px}
.rp-h{font-size:13px;color:rgba(238,241,255,.6);letter-spacing:.04em;text-transform:uppercase}
.rp-q{font-size:26px;font-weight:800;line-height:1.25;margin:8px 0 22px}
.rp .stg.rp-sc{display:block;container-type:normal;border-radius:22px;margin:0 0 18px;padding:18px 0 16px;contain:none;transform:none}
.rp .stg-scene{display:block;padding:0 18px}
.rp .stg-art{height:min(62vh,520px);min-height:260px}
.rp .stg-scene.k-chart .stg-art,.rp .stg-scene.k-map .stg-art,.rp .stg-scene.k-video .stg-art,.rp .stg-scene.k-steps .stg-art,.rp .stg-scene.k-numbers .stg-art,.rp .stg-scene.k-timeline .stg-art,.rp .stg-scene.k-table .stg-art{height:auto}
.rp .stg-foot{margin-top:10px}
.rp .stg-cap span{opacity:1;animation:none}
.rp .st-svg{height:auto}
.rp .stg-vid{display:block}.rp .stg-vid-link{width:100%;height:auto}
.rp-a{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:var(--r-lg);padding:16px 18px;white-space:pre-wrap;line-height:1.55}
.rp-f{color:rgba(238,241,255,.45);font-size:12px;margin-top:22px;text-align:center}
.st-card:not(.seen) .st-art{visibility:hidden}"""


def still_caption(sc: dict, i: int, n: int) -> str:
    """The words under a scene's picture in Telegram: where it is in the story, its title,
    its caption, and where the numbers came from (the picture shows them too, but a caption
    is what a phone reads aloud and searches)."""
    head = f"{i + 1}/{n} · {sc.get('title') or STILL_KIND.get(sc.get('kind'), 'Scene')}" if n > 1 \
        else (sc.get("title") or "")
    out = [head]
    if sc.get("caption"):
        out.append(sc["caption"])
    if sc.get("kind") == "map":
        # the notes the picture lists, so a caption read aloud says them too
        out += [f"{k}. {p['label']}: {p['note']}" for k, p in
                enumerate([p for p in sc.get("points") or [] if p.get("note")], 1)][:8]
    if sc.get("illustrative"):
        out.append("Illustrative, not data.")
    elif sc.get("source"):
        out.append(f"Source: {sc['source']}")
    if sc.get("kind") == "video" and sc.get("video"):
        out.append(f"https://www.youtube.com/watch?v={sc['video']}")
    if sc.get("kind") == "blueprint":
        # a picture cannot be drilled: the caption says what is inside each part
        out += [f"{k}. {p['name']}" + (f": {p['role']}" if p.get("role") else "")
                + (f" ({len(p['parts'])} part{'s' if len(p['parts']) != 1 else ''} inside)" if p.get("parts") else "")
                for k, p in enumerate(sc.get("parts") or [], 1)][:12]
    if sc.get("kind") == "model":
        out.append(model_line(sc.get("solids") or []))
    if sc.get("kind") == "film":
        # the picture is the storyboard; the caption says each shot, so it reads aloud
        out += [f"{k}. {sh['text']}" for k, sh in enumerate(sc.get("shots") or [], 1) if sh.get("text")]
    return "\n".join(x for x in out if x)[:1024]


BP_STILL_PARTS = 6       # parts opened one picture each in a phone's album
STILL_MAX = 20


def _bp_top_of(parts: list) -> dict:
    """Every part's id -> the id of the top-level part it is in."""
    out = {}
    for t in parts or []:
        out[t["id"]] = t["id"]
        for k, _ in bp_walk(t.get("parts") or []):
            out[k["id"]] = t["id"]
    return out


def bp_top_links(sc: dict) -> list:
    """The links between top-level parts, a link deeper down counting for the parts holding it."""
    top, seen, out = _bp_top_of(sc.get("parts") or []), set(), []
    for ln in sc.get("links") or []:
        a, b = top.get(ln["from"]), top.get(ln["to"])
        if a and b and a != b and (a, b) not in seen:
            seen.add((a, b))
            out.append({**ln, "from": a, "to": b})
    return out


def still_views(sc: dict) -> list:
    """What a phone is shown of one scene, one picture each. A blueprint cannot be tapped in a
    chat, so it is opened for the person: its drawing, its parts, how it works, then each
    top-level part that has parts of its own."""
    if sc.get("kind") != "blueprint":
        return [None]
    v = []
    if has_model(sc):
        v.append({"mode": "model", "path": []})      # what it looks like, built in 3D
    if sc.get("picture"):
        v.append({"mode": "look", "path": []})
    v.append({"mode": "parts", "path": []})
    if bp_top_links(sc):
        v.append({"mode": "flows", "path": []})
    v += [{"mode": "parts", "path": [p["id"]]} for p in sc.get("parts") or [] if p.get("parts")][:BP_STILL_PARTS]
    return v


def still_items(scenes: list) -> list:
    """(scene, view) for each picture of a story, in order, at most STILL_MAX. A BIG answer is not one of
    them: it isn't drawn by this painter, and it has finished pictures of its own (big.still)."""
    return [(sc, v) for sc in scenes if sc.get("kind") != "big" for v in still_views(sc)][:STILL_MAX]


def _inline_picture(store, sc: dict) -> dict:
    """A drawn picture is an asset: the photographed page has no server to ask for it."""
    if sc.get("kind") != "blueprint":
        return sc
    import base64

    def inl(pic):
        if not pic or not pic.get("asset"):
            return pic
        try:
            from . import assets as assetmod
            row = store.asset_get(pic["asset"])
            path = assetmod.path_of(row) if row else None
            data = open(path, "rb").read() if path else b""
        except Exception:
            data, row = b"", None
        if not data or len(data) > REPORT_IMG_CAP:
            return pic
        return {**pic, "url": f"data:{row.get('mime') or 'image/png'};base64," + base64.b64encode(data).decode()}
    sc = dict(sc, picture=inl(sc.get("picture")))
    sc["parts"] = [dict(p, picture=inl(p.get("picture"))) if p.get("picture") else p for p in sc.get("parts") or []]
    return sc


def still_caption_for(sc: dict, view, i: int, n: int) -> str:
    """The words under one picture of a story. A blueprint's views each say what they show."""
    if not view or sc.get("kind") != "blueprint" or (view["mode"] == "parts" and not view["path"]):
        return still_caption(sc, i, n)
    head = f"{i + 1}/{n} · " if n > 1 else ""
    subject = sc.get("subject") or sc.get("title") or "Blueprint"
    out = []
    if view["mode"] == "model":
        out.append(f"{head}{subject}: built in 3D")
        named = [so["label"] for so in sc.get("model") or [] if so.get("label")]
        out.append(", ".join(named[:12]) if named else ", ".join(p["name"] for p in sc.get("parts") or []))
    elif view["mode"] == "look":
        pic = sc.get("picture") or {}
        out.append(f"{head}{subject}: the drawing")
        out.append(bp_picture_line(pic).removeprefix("▣ "))
    elif view["mode"] == "flows":
        name = {p["id"]: p["name"] for p, _ in bp_walk(sc.get("parts") or [])}
        out.append(f"{head}{subject}: how it works")
        out += [f"{name.get(ln['from'], ln['from'])} {ln.get('verb') or '→'} {name.get(ln['to'], ln['to'])}"
                + (f" ({ln['kind']})" if ln.get("kind") else "") for ln in bp_top_links(sc)][:10]
    else:
        p = next((x for x in sc.get("parts") or [] if x["id"] == view["path"][0]), None) or {}
        out.append(f"{head}{subject} › {p.get('name') or ''}")
        for k in ("role", "how"):
            if p.get(k):
                out.append(p[k])
        out += [f"{k}. {st}" for k, st in enumerate(p.get("steps") or [], 1)]
        if p.get("like"):
            out.append(f"≈ {p['like']}")
        facts = "; ".join(f"{f['label']} {bp_value(f)}".strip() for f in p.get("facts") or [])
        if facts:
            out.append(facts)
        if p.get("parts"):
            out.append("Inside: " + ", ".join(k["name"] for k in p["parts"]))
        if p.get("source"):
            out.append(f"Source: {p['source']}")
    return "\n".join(x for x in out if x)[:1024]


STILL_KIND = {"chart": "Chart", "map": "Map", "numbers": "Numbers", "timeline": "Timeline",
              "steps": "How it works", "table": "Table", "image": "Picture", "video": "Video",
              "film": "Film", "blueprint": "Blueprint", "model": "3D model"}


# A photograph per scene (stagestill.py): the page's chrome goes, each card stands alone with
# the question over it, and nothing moves.
STILL_CSS = """
body.still{background:#05060e}
body.still .rp{padding:0;max-width:none}
body.still .rp-h,body.still .rp-q,body.still .rp-f{display:none}
.still-card{padding:22px 18px 16px;background:radial-gradient(120% 80% at 0 0,#141a3a,#05060e 70%)}
.still-q{font:700 17px/1.3 var(--sans);color:rgba(238,241,255,.78);margin:0 2px 14px}
.still-f{font:600 11px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:rgba(238,241,255,.4);
  margin:12px 2px 0;text-align:right}
body.still .stg.rp-sc{margin:0}
body.still .rp .stg-art{height:420px}
/* a picture has no scrolling: a map's notes are a grid under it, and the card grows to hold them */
body.still .stg .st-mapnotes{display:grid;overflow:visible;grid-template-columns:1fr 1fr}
body.still .stg .st-mapnotes li{flex:none}
body.still .rp .stg-art:has(.st-mapnotes){height:auto;min-height:420px}
body.still *,body.still *::before,body.still *::after{animation:none!important;transition:none!important}
"""


def _inline_asset(store, sc: dict) -> dict:
    """A picture this machine keeps travels inside the page (a phone cannot reach it here);
    one over REPORT_IMG_CAP stays out, and the page says the picture is on the machine."""
    if sc.get("kind") != "image" or not sc.get("asset"):
        return sc
    import base64
    try:
        from . import assets as assetmod
        row = store.asset_get(sc["asset"])
        path = assetmod.path_of(row) if row else None
        data = open(path, "rb").read() if path else b""
    except Exception:
        data, row = b"", None
    if data and len(data) <= REPORT_IMG_CAP:
        sc["url"] = f"data:{(row or {}).get('mime') or 'image/png'};base64," + base64.b64encode(data).decode()
    else:
        sc["url"], sc["credit"] = "", "The picture is on your machine, in Assets"
    sc["asset"] = ""
    return sc


REPORT_IMG_CAP = 3 * 1024 * 1024
# the Stage's painters, which the phone's page embeds as they are: one painter, two places
PAINTER_JS = ("24l-stage.js", "24v-blueprint.js", "24x-model.js")
PAINTER_CSS = ("31-stage.css", "40-blueprint.css", "42-model.css")


def report_html(store, conversation_id: str, answer_to: str, answer: str = "",
                agent: str = "", still: bool = False) -> str:
    """One self-contained page: the question, every scene drawn by the Stage's own code
    (24l-stage.js, so there is one painter), the written answer, and the map inline. It
    is what Telegram sends when it cannot send pictures: opened on a phone it plays the
    story without this machine.

    `still` is the same page laid out for photographs (stagestill.py): each scene a card of
    its own with the question over it, drawn at once, and `STAGE_STILL_DONE` set when it is."""
    from . import tgformat
    scenes = [_inline_asset(store, dict(s["scene"])) for s in story(store, conversation_id, answer_to)]
    if still:
        # a blueprint is a walk on a phone: its drawing, its parts, how it works, each part opened
        scenes = [dict(sc, _view=v) if v else sc for sc, v in still_items(scenes)]
    scenes = [_inline_picture(store, sc) for sc in scenes]
    row = store.db.execute("SELECT content FROM messages WHERE id=?", (answer_to,)).fetchone()
    question = _question(row[0] if row else "")
    answer_html = tgformat.to_html(answer) if answer.strip() and not still else ""
    return page_html(scenes, question, answer_html, agent, still)


def builds_3d(sc: dict) -> bool:
    """Whether the page builds this scene in 3D (24x-model.js): a model, a blueprint with one, a
    bar, line or area chart, a map with places or countries. The same rule the page applies."""
    k = sc.get("kind")
    if k == "model":
        return bool(sc.get("solids"))
    if k == "blueprint":
        return has_model(sc)
    if k == "chart":
        n = sum(len(x.get("points") or []) for x in sc.get("series") or [])
        return sc.get("chart_type") in ("bar", "line", "area") and 2 <= n <= 220
    if k == "map":
        return bool(sc.get("points") or sc.get("regions"))
    return False


CLIP_COUNT = 12     # how many places or bars a counted video visits: mdlClip's `o.stops||12`


def clip_words(sc: dict, stops: int = 5) -> str:
    """What is read aloud over a scene's clip: its line, then each named thing the tour stops at
    with its note, in the order the page visits them. Only the scene's own words."""
    out = [str(sc.get("say") or sc.get("caption") or sc.get("title") or "").strip()]
    named = []
    for so in (sc.get("solids") or sc.get("model") or []):
        if so.get("label") and so.get("note"):
            named.append(f"{so['label']}. {so['note']}")
    # a map's video stops at every place (24x-model.js mdlClip), so every place is said, with its number
    for pt in sc.get("points") or []:
        if isinstance(pt, dict) and pt.get("label"):
            val = pt.get("value")
            num = "" if val is None else f", {val:,.0f}" if float(val).is_integer() else f", {val:,}"
            named.append(f"{str(pt['label']).split(',')[0]}{num}. {pt.get('note') or ''}".strip())
    if sc.get("kind") == "map":
        stops = max(stops, CLIP_COUNT)
    out += named[:stops]
    return " ".join(x if x.endswith((".", "!", "?")) else x + "." for x in out if x)


def clip_html(sc: dict, narration: str = "", paint: tuple | None = None, three: str = "") -> str:
    """The page a scene's video is recorded on (stageclip.py): the Stage's own painter, three.js
    carried inside it, the scene, and `stageClip`, which builds it, tours it and leaves the
    recording on `window`. `narration` is a data: URL of the story read aloud, or nothing."""
    js, css, world = paint or painter()
    if sc.get("kind") != "map":
        world = "null"
    three = three or (_UI / "assets/three.module.min.js").read_text(encoding="utf-8")
    # outside the f-string: Python 3.10 refuses a backslash inside an f-string expression
    cut = lambda t: t.replace("</", "<\\/")
    three_in = three.replace("</script", "<\\/script")
    world_in, scene_in, narr_in = cut(world), cut(json.dumps(sc)), json.dumps(narration)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>clip</title>
<style>{REPORT_TOKENS}
{css}html,body{{margin:0;background:#111}}</style></head><body>
<script type="text/plain" id="three">{three_in}</script>
<script>window.STAGE_CLIP=true;
window.MDL_THREE=URL.createObjectURL(new Blob([document.getElementById('three').textContent],{{type:'text/javascript'}}));
{js}
(function(){{var W={world_in};if(W)stageWorldIndex(W);
  stageClip({scene_in},{{narr:{narr_in}}}).catch(function(){{window.STAGE_CLIP_DONE='none'}})}})();
</script></body></html>"""


def wants_shape(sc: dict) -> bool:
    """A blueprint of a thing (not a process) that came with no 3D form: bpfill asks for one."""
    return (sc.get("kind") == "blueprint" and sc.get("form") != "flow" and not has_model(sc)
            and bool(sc.get("parts")))


SHAPE_LINE = ("Give what the thing looks like in 3D as solids: each {shape, at: [x, y, z] (x right, z "
              "towards the viewer, y the height of its base, 0 on the ground), size: [width, height, "
              "depth], color, label, note, part}. Shapes: " + ", ".join(MODEL_PRIMS) + ". turn is "
              "degrees round the vertical, tilt lays it over (90 is on its side along x, so a pipe or "
              "a jet is a cylinder with tilt 90; y is still its lowest point); move is one of "
              + ", ".join(MODEL_MOVES) + " for what turns or goes round. color is one of "
              + ", ".join(MODEL_COLORS) + " or #rrggbb. Build its real shape and proportions from "
              "the simple shapes, about 20 units across, 8 to 30 solids, never a row of boxes with "
              "names on. part is the name of the blueprint part the solid draws; every top-level "
              "part should be drawn by at least one solid. Give label and note (one sentence: what "
              "it is and why it matters) to one solid of each part, five to eight in all. ground is "
              "space for a thing in space (a star, a planet, a black hole, a satellite): it then "
              "hangs among the stars with nothing under it, so build it round y 10; otherwise leave "
              "ground out and stand it on y 0.")


def shape_into(sc: dict, raw) -> list:
    """Lay the solids a brain answered with onto a blueprint as its model, through the model's
    own cleaner. Returns what was dropped; raises ValueError when nothing usable came."""
    dropped: list = []
    ids = {p["id"] for p, _ in bp_walk(sc.get("parts") or [])}
    ground = ""
    if isinstance(raw, dict):
        ground, raw = str(raw.get("ground") or "").strip().lower(), raw.get("solids") or raw.get("model")
    solids = _solids(raw, "model", dropped, ids)
    for so in solids:
        so.pop("look_for", None)
    if len(solids) < 3:
        raise ValueError("no 3D form came back")
    sc["model"] = solids
    if ground in MODEL_GROUND[1:]:
        sc["ground"] = ground
    return dropped


def walk_text(sc: dict, view) -> tuple[str, str]:
    """(heading, words) for one picture of a blueprint's walk-through video. The words are
    written under the picture and read over it, so they are the same: whole sentences, no
    symbols, no source line, cut at a sentence so a picture lasts about ten seconds."""
    lines = [x for x in still_caption_for(sc, view, 0, 1).split("\n") if x.strip()]
    first, rest = (lines[0] if lines else sc.get("title") or ""), lines[1:]
    mode, path = (view or {}).get("mode"), (view or {}).get("path")
    head = (first.split(" › ")[-1] if path else "How it works" if mode == "flows"
            else "Built in 3D" if mode == "model" else "The drawing" if mode == "look" else "The parts")
    keep = [re.sub(r"\s*\((?:%s)\)$" % "|".join(BP_FLOWS), "", x.removeprefix("≈ "))
            for x in rest if not x.startswith(("Source:", "Inside:")) and not re.match(r"^\d+\. ", x)]
    out = " ".join(x if x.endswith((".", "!", "?")) else x + "." for x in keep)
    out = out.replace("→", "to").replace("›", ",")
    if len(out) > WALK_SAY:
        cut = out[:WALK_SAY]
        out = cut[:cut.rfind(". ") + 1] or cut.rsplit(" ", 1)[0] + "…"
    return head, out.strip()


WALK_SAY = 230          # characters written under one picture, and read over it
WALK_SLIDES = 7


def walk_html(title: str, slides: list, paint: tuple | None = None) -> str:
    """The page a blueprint's walk-through video is recorded on (stageclip.walk): its pictures
    one after another on the sheet, their words under them and read aloud. `slides` is
    [{img, head, text, narr}], img and narr as data: URLs. Only the page's own recorder runs."""
    js, css, _world = paint or painter()
    data = json.dumps({"title": title, "slides": slides}).replace("</", "<\\/")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>clip</title>
<style>{REPORT_TOKENS}
{css}html,body{{margin:0;background:#111}}</style></head><body>
<script>window.STAGE_CLIP=true;
{js}
(function(){{var D={data};stageWalk(D.slides,{{title:D.title}}).catch(function(){{window.STAGE_CLIP_DONE='none'}})}})();
</script></body></html>"""


def painter() -> tuple[str, str, str]:
    """(js, css, world map json): the Stage's own painter, read from the UI sources."""
    js = "\n".join((_UI / f"src/js/{f}").read_text(encoding="utf-8") for f in PAINTER_JS)
    css = "\n".join((_UI / f"src/css/{f}").read_text(encoding="utf-8") for f in PAINTER_CSS)
    return js, css, (_UI / "assets/world-110m.json").read_text(encoding="utf-8")


def page_html(scenes: list, question: str, answer_html: str = "", agent: str = "",
              still: bool = False, paint: tuple | None = None, footer: str = "",
              three: str = "") -> str:
    """The page itself, with no store: cleaned scenes in, one self-contained HTML file out.
    report_html calls it for a chat's story, and the downloadable skills (skillpack.py) call
    it from their own render script with `paint` read from the files they carry, so a story
    drawn outside Bento is drawn by the same painter."""
    import html as _html
    js, css, world = paint or painter()
    if not any(s.get("kind") == "map" for s in scenes) or not world:
        world = "null"
    data = json.dumps({"scenes": scenes}).replace("</", "<\\/")
    world = world.replace("</", "<\\/")
    # A page that carries three.js builds its models, charts and maps live, as the Stage does
    # (24x-model.js reads MDL_THREE). The skills pass it; a picture for a phone never does.
    live = ""
    if three and not still and any(builds_3d(s) for s in scenes):
        live = ('<script type="text/plain" id="three">' + three.replace("</script", "<\\/script") + "</script>\n"
                "<script>window.MDL_THREE=URL.createObjectURL(new Blob([document.getElementById('three')"
                ".textContent],{type:'text/javascript'}));</script>\n")
    when = time.strftime("%d %b %Y, %H:%M")
    # outside the f-string: Python 3.10 refuses a backslash inside an f-string expression
    lt = "\\u003c"
    still_q = json.dumps(_s(question, 140)).replace("<", lt)
    still_f = json.dumps((agent or "Your agent") + " · Bento Box AI").replace("<", lt)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_html.escape(_s(question or 'The story', 70))}</title>
<style>{REPORT_TOKENS}
{css}{STILL_CSS if still else ''}</style></head><body class="{'still' if still else ''}"><div class="rp">
<div class="rp-h">{_html.escape(agent or 'Your agent')} · {when} · {len(scenes)} scene{'s' if len(scenes) != 1 else ''}</div>
<div class="rp-q">{_html.escape(question)}</div>
<div id="scenes"></div>
{f'<div class="rp-a">{answer_html}</div>' if answer_html else ''}
<div class="rp-f">{_html.escape(footer or 'Made by Bento Box AI. Numbers carry their source; scenes marked illustrative are examples, not data.')}</div>
</div>
{live}<script>window.STAGE_REPORT=true;window.STAGE_STILL={'true' if still else 'false'};
{js}
(function(){{
  var D={data}, W={world};
  if(W)stageWorldIndex(W);
  var host=document.getElementById('scenes');
  // each scene is a room of its own, lit by its kind, as on the Stage
  var cards=D.scenes.map(function(sc,i){{
    var card=sEl('section','stg rp-sc');card.style.setProperty('--hue',STAGE_HUE[sc.kind]||250);
    card.append(sEl('div','stg-bg'));
    if(window.STAGE_STILL){{var wrap=sEl('div','still-card');
      wrap.append(sEl('div','still-q',{still_q}));wrap.append(card);
      wrap.append(sEl('div','still-f',{still_f}));host.append(wrap)}}
    var box=sEl('div','stg-scene k-'+sc.kind);
    box.append(sEl('div','stg-kicker',(i+1)+' of '+D.scenes.length+' · '+(STAGE_KIND[sc.kind]||sc.kind)));
    box.append(sEl('div','stg-title',sc.title||''));
    var art=sEl('div','stg-art st-art');box.append(art);
    var foot=sEl('div','stg-foot');
    if(sc.caption)foot.append(sEl('div','stg-cap',sc.caption));
    if(sc.illustrative)foot.append(sEl('div','st-src st-illus','Illustrative, not data'));
    else if(sc.source)foot.append(stageSource(sc.source));
    box.append(foot);card.append(box);
    if(!window.STAGE_STILL)host.append(card);return [card,art,sc];
  }});
  // each scene draws as it scrolls into view, so its motion is seen
  var io=('IntersectionObserver' in window)?new IntersectionObserver(function(es){{es.forEach(function(e){{
    if(!e.isIntersecting)return;var c=cards.find(function(x){{return x[0]===e.target}});io.unobserve(e.target);
    c[0].classList.add('seen');try{{stageDraw(c[1],c[2])}}catch(err){{c[1].textContent='Could not draw this scene.'}}
  }})}},{{threshold:.25}}):null;
  if(window.STAGE_STILL){{cards.forEach(function(c){{c[0].classList.add('seen');
    try{{stageDraw(c[1],c[2])}}catch(err){{c[1].textContent='Could not draw this scene.'}}}});
    window.STAGE_STILL_DONE=true;return}}
  cards.forEach(function(c){{if(io)io.observe(c[0]);else{{c[0].classList.add('seen');stageDraw(c[1],c[2])}}}});
}})();
</script></body></html>"""


def write_report(store, folder, conversation_id: str, answer_to: str, answer: str = "",
                 agent: str = "") -> "Path | None":
    """The report on disk under the person's workspace (stage/), or None with no story."""
    from pathlib import Path
    if not story(store, conversation_id, answer_to):
        return None
    d = Path(folder) / "stage"
    d.mkdir(parents=True, exist_ok=True)
    name = (_s(_question(store.db.execute("SELECT content FROM messages WHERE id=?",
                                          (answer_to,)).fetchone()[0] if answer_to else ""), 40)
            or "story")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "story"
    p = d / f"{slug}-{(answer_to or conversation_id)[:6]}.html"
    p.write_text(report_html(store, conversation_id, answer_to, answer, agent), encoding="utf-8")
    return p


def question_of(store, answer_to: str) -> str:
    """The person's question a story answers, in their words (without channel notes)."""
    row = store.db.execute("SELECT content FROM messages WHERE id=?", (answer_to,)).fetchone() if answer_to else None
    return _s(_question(row[0] if row else ""), 200)


def last_question(store, conversation_id: str) -> str:
    row = store.db.execute("SELECT id FROM messages WHERE conversation_id=? AND role='user' "
                           "ORDER BY created_at DESC LIMIT 1", (conversation_id,)).fetchone()
    return row[0] if row else ""
