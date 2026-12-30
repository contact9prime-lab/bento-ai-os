"""A look of the person's own: one of the nine with their colours, letters, cuts, light, frame, music and name.

Asked for as "the user should also be able to ask bento to customize and create library of the reels that can be put to the
registry". A style is data over closed sets the engine already draws (ui/assets/reel/reel.js), so nothing in one runs, and
nothing in one is drawn by anything but Bento.

  * **One reader** (`clean`): the AI's answer, the page's edit and a package from a registry all go through it. A field off
    the lists is dropped and named.
  * **Kept as files** in `<home>/reels/styles/<id>.json`, and used wherever a look's name is (`of`). An id is ours.
  * **Asked for in words** (`prompt`): the brain picks from the lists. With no brain answering, `from_words` matches.
  * **A package carries the style and, when wanted, the lines of one reel to start from** (`export`). Never a photograph, a
    clip, a song or a name it was signed with: those are the person's, or somebody else's.

No HTTP and no asyncio here.
"""
from __future__ import annotations

import json
import re
import secrets
import time
from pathlib import Path

from . import reel as rm

FORMAT = "bento-reel/1"
MAX = 40
ID = re.compile(r"^my[0-9a-f]{8}$")
TRACKS = {"lofi": "Lo-fi", "uplift": "Uplift", "house": "House", "cinema": "Cinematic", "funk": "Funk", "acoustic": "Acoustic", "trap": "Trap", "jazz": "Jazz"}
TRACK_WORDS = {"lofi": "soft keys, brushed drums, late at night", "uplift": "piano, claps and strings that keep climbing", "house": "four to the floor, bright chords",
               "cinema": "strings and timpani, a big build", "funk": "scratchy guitar, a talking bass, brass", "acoustic": "picked guitar, finger snaps",
               "trap": "deep 808s, fast hats, bells", "jazz": "walking bass, a ride cymbal, a flute"}
FACES = {"tall": "tall and heavy", "italic": "a soft bookish italic", "hand": "brush handwriting", "plain": "clean and modern"}
CUTS = {"cut": "a hard cut", "left": "pushed left", "right": "pushed right", "up": "pushed up", "whip": "a fast whip", "zoom": "through the picture", "focus": "out of focus and back",
        "iris": "a circle opening", "blinds": "strips", "slash": "a diagonal", "drop": "paper falling", "spin": "a spin"}
MARKS = {"": "none", "brush": "a brush line under it", "bar": "a straight bar under it", "burst": "a burst of confetti", "ring": "a ring drawn round it", "stars": "twinkles",
         "box": "a selection box round it", "sweep": "a glint of light"}
GRADES = {"": "as it is", "warm": "warm", "cool": "cool", "mono": "black and white", "sepia": "old photograph", "fade": "faded film", "vivid": "strong colour", "duo": "all in the main colour"}
FRAMES = {"": "none", "white": "a white border", "round": "a rounded border in the main colour", "film": "a strip of film", "corners": "camera corners"}
MOTION = {"calm": "calm", "lively": "lively", "wild": "wild"}
GROUNDED = ("poster", "cutout", "scrap", "loud", "screen")            # the looks that take a colour for their paper
FIELDS = ("name", "line", "base", "accent", "ground", "faces", "cuts", "mark", "grade", "frame", "motion", "track", "sign")
_HEX = re.compile(r"#[0-9a-f]{6}")


def _light(h: str) -> float:
    def lin(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (lin(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    return .2126 * r + .7152 * g + .0722 * b


def clean(raw: dict) -> tuple[dict, list[str]]:
    """The style that will be used, and what was left out of it, in words. ValueError when it isn't one."""
    if not isinstance(raw, dict):
        raise ValueError("a style is an object")
    said: list[str] = []

    def one(key, among, name, none=""):
        v = str(raw.get(key) if raw.get(key) is not None else "").strip().lower()
        if v in among:
            return v
        if v and v != "none":
            said.append(f"there is no {name} called “{rm._s(v, 24)}”")
        return none
    b = str(raw.get("base") or "").strip().lower()
    base = next((k for k, v in rm.LOOK_WORDS.items() if b in (k, v.lower())), "") or one("base", rm.LOOKS, "look") or "cutout"
    out: dict = {"name": rm._s(raw.get("name"), 32) or "My style", "line": rm._s(raw.get("line"), 90), "base": base}
    for k in ("accent", "ground"):
        v = str(raw.get(k) or "").strip().lower()
        if v and not _HEX.fullmatch(v):
            said.append(f"“{rm._s(v, 20)}” isn't a colour like #e4581b")
            v = ""
        out[k] = v
    if out["ground"] and base not in GROUNDED:
        said.append(f"{rm.LOOK_WORDS[base]} has no paper to colour, so the background colour was left out")
        out["ground"] = ""
    if out["ground"] and _light(out["ground"]) < .42:
        said.append("the background has to be a light colour, or the words can't be read on it")
        out["ground"] = ""
    F = raw.get("faces") if isinstance(raw.get("faces"), dict) else {}
    out["faces"] = {k: str(F.get(k)).lower() for k in ("key", "text") if str(F.get(k) or "").lower() in FACES}
    cuts = [str(c).strip().lower() for c in (raw.get("cuts") if isinstance(raw.get("cuts"), list) else [])[:8]]
    out["cuts"] = [c for c in cuts if c in CUTS]
    if len(out["cuts"]) < len(cuts):
        said.append("a cut that isn't on the list was left out")
    out["mark"] = one("mark", MARKS, "mark") if raw.get("mark") is not None else None
    out["grade"], out["frame"] = one("grade", GRADES, "light"), one("frame", FRAMES, "frame")
    out["motion"] = one("motion", MOTION, "movement", "lively")
    out["track"] = one("track", TRACKS, "music")
    out["sign"] = rm._s(raw.get("sign"), 28)
    said += [f"a style has no “{rm._s(k, 24)}”" for k in raw if k not in FIELDS and k not in ("id", "made", "updated", "from")][:4]
    return out, said


def colour(h: str) -> str:
    """An everyday name for a colour."""
    import colorsys
    hue, light, sat = colorsys.rgb_to_hls(*(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    hue *= 360
    if light < .1:
        return "black"
    if light > .95 or sat < .10:
        return "white" if light > .9 else "grey"
    name = next(n for top, n in ((14, "red"), (42, "orange"), (68, "yellow"), (160, "green"), (195, "teal"), (250, "blue"), (290, "purple"), (342, "pink"), (361, "red")) if hue < top)
    if name in ("orange", "red") and light < .4 and sat < .7:
        return "brown"
    if name in ("orange", "yellow") and light > .82:
        return "cream"
    return ("dark " if light < .26 else "pale " if light > .8 else "soft " if sat < .3 else "") + name


def words(s: dict) -> list[str]:
    """What it is like, in sentences."""
    out = [f"Built on {rm.LOOK_WORDS[s['base']]}" + (f", in {colour(s['accent'])}" if s["accent"] else "") + (f" on {colour(s['ground'])} paper" if s["ground"] else "") + "."]
    if s["faces"].get("key"):
        out.append(f"The big words are {FACES[s['faces']['key']]}.")
    if s["cuts"]:
        out.append("How it cuts: " + ", ".join(dict.fromkeys(CUTS[c] for c in s["cuts"])) + ".")
    if s.get("mark"):
        out.append(f"The word that matters gets {MARKS[s['mark']]}.")
    more = [GRADES[s["grade"]] if s["grade"] else "", FRAMES[s["frame"]] if s["frame"] else "", f"{MOTION[s['motion']]} movement"]
    out.append("Light, frame and movement: " + ", ".join(x for x in more if x) + ".")
    if s["track"]:
        out.append(f"{TRACKS[s['track']]} music: {TRACK_WORDS[s['track']]}.")
    if s["sign"]:
        out.append(f"Signed {s['sign']}.")
    return out


# ---- kept ----

def root(store) -> Path:
    return rm.root(store) / "styles"


def load(store, sid: str) -> dict | None:
    if not ID.match(str(sid or "")):
        return None
    try:
        d = json.loads((root(store) / f"{sid}.json").read_text(encoding="utf-8"))
        return {**clean(d)[0], "id": sid, "made": d.get("made") or 0, "from": d.get("from") or ""}
    except (OSError, ValueError):
        return None


def listing(store) -> list[dict]:
    try:
        rows = [load(store, p.stem) for p in root(store).glob("my*.json")]
    except OSError:
        return []
    return sorted((r for r in rows if r), key=lambda r: -r["made"])


def save(store, raw: dict, sid: str = "", frm: str = "") -> tuple[dict, list[str]]:
    d, said = clean(raw)
    had = load(store, sid) if sid else None
    if sid and not had:
        raise ValueError("that style isn't here any more")
    rows = listing(store)
    if not had and len(rows) >= MAX:
        raise ValueError(f"You already have {MAX} styles. Delete one first.")
    taken, name, n = {r["name"].lower() for r in rows if r["id"] != sid}, d["name"], 2
    while d["name"].lower() in taken:
        d["name"], n = f"{name[:28]} {n}", n + 1
    row = {**d, "made": had["made"] if had else time.time(), "updated": time.time(), "from": had["from"] if had else frm}
    sid = sid or "my" + secrets.token_hex(4)
    at = root(store)
    at.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = at / f"{sid}.tmp"
    tmp.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
    tmp.replace(at / f"{sid}.json")
    return {**row, "id": sid}, said


def drop(store, sid: str) -> bool:
    if not load(store, sid):
        return False
    (root(store) / f"{sid}.json").unlink(missing_ok=True)
    return True


def find(store, ref: str) -> dict | None:
    ref = str(ref or "").strip()
    return load(store, ref) or next((r for r in listing(store) if r["name"].lower() == ref.lower()), None) if ref else None


def of(store, look: str) -> tuple[str, dict | None]:
    """(the look's id, its style) for a look named by id or by the person's own name for it; ('', None) when there is none."""
    low = str(look or "").strip().lower()
    hit = next((k for k, v in rm.LOOK_WORDS.items() if low in (k, v.lower())), "")
    if hit:
        return hit, None
    s = find(store, look)
    return (s["id"], s) if s else ("", None)


def name_of(store, look: str) -> str:
    if look in rm.LOOK_WORDS:
        return rm.LOOK_WORDS[look]
    s = load(store, look)
    return s["name"] if s else "a style that was deleted"


# ---- asked for in words ----

def prompt(ask: str, now: dict | None = None) -> list[dict]:
    lists = "\n".join(f"{k}: " + "; ".join(f"{a or 'empty'} ({b})" for a, b in t.items()) for k, t in (
        ("base", {k: rm.FITS[k] for k in rm.LOOKS}), ("faces.key and faces.text", FACES), ("cuts", CUTS), ("mark", MARKS), ("grade", GRADES), ("frame", FRAMES), ("motion", MOTION),
        ("track", TRACK_WORDS)))
    sys_ = ("You design the look of short vertical videos for one person. Answer with ONE JSON object and nothing else:\n"
            '{"name": "two or three words", "line": "one short sentence saying what it is like", "base": "...", "accent": "#rrggbb", "ground": "#rrggbb or empty", '
            '"faces": {"key": "...", "text": "..."}, "cuts": ["...", three to six], "mark": "...", "grade": "...", "frame": "...", "motion": "...", "track": "...", "sign": "their name or handle, only if they gave one"}\n'
            f"Every value comes from these lists:\n{lists}\n"
            f"ground is the paper's colour, must be light, and only {', '.join(GROUNDED)} have paper. faces.text is best left out unless they ask. "
            "Make choices that belong together and are clearly theirs: a colour with a reason, one frame or one light and not every effect at once. "
            "Names of real brands, films, artists or shows describe a feeling to aim at. Never use them as the name.")
    user = "WHAT THEY WANT: " + rm._s(ask, 700)
    if now:
        user += "\n\nTHE STYLE AS IT IS, change only what they ask for:\n" + json.dumps({k: now[k] for k in FIELDS if now.get(k) not in (None, "")}, ensure_ascii=False)
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]


_COLOURS = {"red": "#d8262c", "orange": "#ef6c1a", "yellow": "#f2b705", "green": "#149a4b", "teal": "#0f8f86", "blue": "#2456e6", "navy": "#1d2f6f", "purple": "#6b3fd4", "pink": "#e8447f",
            "gold": "#c8963c", "brown": "#8a5a34", "black": "#15120f"}


def from_words(ask: str, now: dict | None = None) -> dict:
    """The closest style to the words, when no AI answers."""
    t = " " + re.sub(r"[^a-z0-9# ]+", " ", str(ask or "").lower()) + " "

    def has(*w):
        return any(f" {x} " in t for x in w)
    d = dict(now or {"name": " ".join(str(ask or "").split()[:3]).strip(" .,").capitalize() or "My style", "base": rm.look_for([], t), "motion": "lively"})
    d["base"] = next((k for k, v in rm.LOOK_WORDS.items() if has(k, v.lower())), d["base"])
    d["accent"] = next((c for w, c in _COLOURS.items() if has(w)), "") or next(iter(_HEX.findall(t)), "") or d.get("accent") or ""
    for key, table in (("grade", {"warm": ("warm", "sunny"), "cool": ("cool", "cold", "icy"), "mono": ("mono", "white"), "sepia": ("old", "vintage", "sepia"), "fade": ("faded", "retro", "nostalgic"), "vivid": ("vivid", "bold", "bright")}),
                       ("frame", {"film": ("film", "cinema"), "white": ("polaroid", "border"), "round": ("rounded",), "corners": ("camera", "documentary")}),
                       ("motion", {"calm": ("calm", "quiet", "slow", "gentle"), "wild": ("wild", "fast", "crazy", "energetic")}),
                       ("track", {"lofi": ("lofi", "chill"), "uplift": ("uplifting", "happy", "inspiring"), "house": ("house", "dance"), "cinema": ("epic", "cinematic", "dramatic"), "funk": ("funk", "funky"),
                                  "acoustic": ("acoustic", "guitar"), "trap": ("trap", "808"), "jazz": ("jazz", "smoky")})):
        d[key] = next((k for k, w in table.items() if has(*w)), d.get(key) or "")
    return d


# ---- carried by a registry ----

def publishable(store) -> list[dict]:
    """The styles this person could publish: the ones made here, not one somebody else published."""
    return [{"id": s["id"], "name": s["name"], "line": s["line"] or words(s)[0]} for s in listing(store) if not s["from"]]


def example_for(store, sid: str) -> str:
    """The newest reel told in this style, whose lines go along as something to start from; '' when there is none."""
    return next((r["id"] for r in rm.listing(store) if r["reel"]["look"] == sid and len(r["reel"]["shots"]) > 1 and r.get("basis") != "goal"), "")


def export(store, ref: str, rid: str = "") -> dict:
    """The package: the style, and the lines of one reel as an example when a reel is named."""
    s = find(store, ref)
    if not s:
        raise ValueError(f"there is no style called “{rm._s(ref, 40)}” here" if ref else "name the style to publish")
    body = {k: s[k] for k in FIELDS if k not in ("sign",) and s.get(k) not in (None, "", {}, [])}
    out = {"format": FORMAT, "name": s["name"], "description": s["line"] or words(s)[0], "style": body}
    r = rm.load(store, rid) if rid else None
    if rid and not r:
        raise ValueError("that reel isn't here any more")
    if r:
        x = r["reel"]
        out["example"] = {"title": x["title"], "tag": x["tag"], "source": x["source"], **({"turn": x["turn"]} if "turn" in x else {}),
                          "shots": [{k: v for k, v in sh.items() if k not in ("pic", "clip", "credit", "look_for", "voice")} for sh in x["shots"]]}
    return out


def read(pkg: dict) -> tuple[dict, dict | None, list[str]]:
    """(the style, its example reel or None, what was left out) of a package."""
    if not isinstance(pkg, dict) or pkg.get("format") != FORMAT or not isinstance(pkg.get("style"), dict):
        raise ValueError("that isn't a reel style")
    s, said = clean({**pkg["style"], "sign": ""})
    ex = None
    if isinstance(pkg.get("example"), dict):
        raw = {**pkg["example"], "look": s["base"], "shots": [{k: v for k, v in sh.items() if k not in ("pic", "clip", "look_for", "voice")}
                                                              for sh in (pkg["example"].get("shots") or []) if isinstance(sh, dict)]}
        ex, more = rm.clean(raw)
        said += more
    return s, ex, said


def preview(store, pkg: dict) -> dict:
    """What getting it would make here. Writes nothing."""
    s, ex, said = read(pkg)
    rows = listing(store)
    taken, name, n = {r["name"].lower() for r in rows}, s["name"], 2
    while s["name"].lower() in taken:
        s["name"], n = f"{name[:28]} {n}", n + 1
    full = len(rows) >= MAX
    return {"name": s["name"], "renamed": s["name"] != name, "style": s, "words": words(s), "example": ex, "dropped": said, "fits": not full,
            "why_not": f"You already have {MAX} styles. Delete one first." if full else ""}


def install(store, pkg: dict, into: str = "") -> dict:
    """Make it here, or bring the one its listing made up to date (`into`, the pin's own row)."""
    s, ex, said = read(pkg)
    mine = load(store, into) if into else None
    if into and not mine:
        raise ValueError("that style isn't here any more")
    row, _ = save(store, {**s, "name": mine["name"], "sign": mine["sign"]} if mine else s, mine["id"] if mine else "", frm=rm._s(pkg.get("slug") or pkg.get("name"), 60))
    made = {"style": row, "dropped": said}
    if ex and not mine:
        made["reel"] = rm.new(store, {**ex, "look": row["id"]}, basis="style", directed=True, **{"from": f"{row['name']}, from the registry"})
    return made


def text(pv: dict) -> str:
    out = [f"{pv['name']}: {pv['style']['line']}".rstrip(": ")] + ["  " + w for w in pv["words"]]
    if pv["example"]:
        out.append(f"  Comes with a reel to start from: {pv['example']['title']} ({len(pv['example']['shots'])} lines).")
    return "\n".join(out + ["  Left out: " + d for d in pv["dropped"]] + (["  " + pv["why_not"]] if pv["why_not"] else []))
