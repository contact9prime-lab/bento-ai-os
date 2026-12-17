"""A scene as a package: one World, carried by a registry.

Asked for as "I should be able to create scenes and publish the scenes to registry". A scene a
person creates is a World (world.py): a setting, how it looks (the hour, the weather, the
colours, the props, what the team wears), the feelings it has names for, how agents grow in it
and the question it asks. Every one of those is a choice from a closed set the page already
draws, so a scene package is data: nothing in it runs, and nothing in it is drawn by anything
but Bento's own painter.

Rules, pinned by tests/test_scenepack.py:

- **One reader.** `read` is `world.validate`, the reader a world designed here goes through.
  A field off the lists is dropped and named, on the publisher's machine and again on the
  machine that gets it. Never a second reader for a world.
- **Only the definition travels.** Never the state: no feelings, no growth, no check-in
  answers, no names of the publisher's agents.
- **Preview and install are one computation** (`_plan`): the name and id the screen shows are
  the ones made.
- **A new world, nothing of yours touched.** A taken name gets a number; an install never
  replaces a world, and never opens it for you. An update replaces only the world its own
  listing made here (the pin's `local`), and keeps what happened in it.
- **A built-in world is Bento's.** It is published only when the person redesigned its look,
  and then as a world of its own under another name.

No HTTP and no asyncio, so `bento registry push scene` and `get scene/…` work with the
server down.
"""
from __future__ import annotations

from . import world as worldmod

FORMAT = "bento-scene/1"
#: What a world carries. `id` and `builtin` are this machine's own and never travel.
FIELDS = ("name", "kit", "scene", "blurb", "voice", "rest", "emotions", "growth", "checkin")

_KIT_NAME = {"canal": "Canal town", "orbit": "Moon base", "garden": "Wild garden", "izakaya": "Small restaurant"}
_TIME = {"live": "follows the real hour", "dawn": "dawn", "day": "day", "dusk": "dusk", "night": "night"}
_WEAR = {"setting": "", "own": "their own clothes", "yukata": "yukata", "spacesuit": "spacesuits",
         "overalls": "overalls", "chef": "chef's whites"}


def kit_name(kit: str) -> str:
    return _KIT_NAME.get(kit, kit)


def find(store, ref: str) -> dict | None:
    """A world of this person's by id or by the name on screen."""
    ref = str(ref or "").strip()
    rows = worldmod.worlds(store)
    return next((w for w in rows if w["id"] == ref), None) or \
        next((w for w in rows if w["name"].lower() == ref.lower()), None)


def publishable(store) -> list[dict]:
    """The worlds this person could publish: their own, and a built-in one they redesigned."""
    out = []
    for w in worldmod.worlds(store):
        if w.get("builtin") and not w.get("scene_custom"):
            continue
        out.append({"id": w["id"], "name": _own_name(w), "kit": w["kit"], "kit_name": kit_name(w["kit"])})
    return out


def _own_name(w: dict) -> str:
    return (w["name"] + ", redesigned")[:40] if w.get("builtin") else w["name"]


def export(store, ref: str, name: str = "") -> dict:
    """The package for one world. ValueError in a sentence when there is nothing to publish."""
    w = find(store, ref)
    if not w:
        raise ValueError(f"there is no world called '{ref}' here" if ref else "name the world to publish")
    if w.get("builtin") and not w.get("scene_custom"):
        raise ValueError(f"{w['name']} ships with Bento as it is. Design its scene first, or build a world "
                         "of your own, and publish that")
    d, _dropped = worldmod.validate({k: w.get(k) for k in FIELDS})
    d["name"] = worldmod._clean(name, 40) or _own_name(w)
    return {"format": FORMAT, "name": d["name"], "description": d.get("blurb") or "",
            "world": {k: d[k] for k in FIELDS}}


def read(pkg: dict) -> tuple[dict, list[str]]:
    """The world inside a package, held to the closed sets. What was left out is named."""
    if not isinstance(pkg, dict) or pkg.get("format") != FORMAT:
        raise ValueError("that isn't a scene package")
    raw = pkg.get("world")
    if not isinstance(raw, dict):
        raise ValueError("the scene package has no world in it")
    dropped = [f"field {k!r} (a scene has {', '.join(FIELDS)})" for k in raw if k not in FIELDS]
    d, more = worldmod.validate({k: raw.get(k) for k in FIELDS})
    return d, dropped + more


def words(d: dict) -> list[str]:
    """What the scene is, in sentences, for the card, the terminal and the report."""
    sc = d.get("scene") or {}
    look = [_TIME.get(sc.get("time"), ""), sc.get("weather") if sc.get("weather") != "clear" else "clear weather",
            (sc.get("sky") + " sky") if sc.get("sky") not in ("", None, "natural") else "",
            (sc.get("accent") + " lights") if sc.get("accent") else ""]
    out = [f"Setting: {kit_name(d.get('kit'))}.",
           "Look: " + ", ".join(x for x in look if x) + "."]
    if sc.get("props"):
        out.append("Shows: " + ", ".join(sc["props"]) + ".")
    wear = _WEAR.get(sc.get("costume") or "setting", "")
    if (sc.get("costume") or "setting") == "setting":
        wear = _WEAR.get(worldmod.KIT_COSTUME.get(d.get("kit"), ""), "")
    if wear:
        out.append(f"Your team wears {wear} here.")
    out.append("Feelings: " + ", ".join(f"{e['emoji']} {e['name']}" for e in d.get("emotions") or []) + ".")
    out.append("Growth: " + " → ".join(s["name"] for s in (d.get("growth") or {}).get("ladder") or []) + ".")
    return out


def _plan(store, pkg: dict) -> dict:
    d, dropped = read(pkg)
    rows = worldmod.worlds(store)
    names = {w["name"].lower() for w in rows}
    ids = {w["id"] for w in rows}
    name, n = d["name"], 2
    while name.lower() in names:
        name = f"{d['name'][:36]} {n}"
        n += 1
    wid, n = worldmod._slug(name) or "world", 2
    base = wid
    while wid in ids:
        wid = f"{base}-{n}"
        n += 1
    d["name"], d["id"] = name, wid
    own = len([w for w in rows if not w.get("builtin")])
    full = own >= worldmod.MAX_WORLDS
    return {"world": d, "dropped": dropped, "renamed": name != (pkg.get("world") or {}).get("name"),
            "fits": not full,
            "why_not": (f"You already have {worldmod.MAX_WORLDS} worlds of your own. Delete one first."
                        if full else "")}


def preview(store, pkg: dict) -> dict:
    """What getting this scene would make here. Writes nothing."""
    p = _plan(store, pkg)
    d = p["world"]
    return {"name": d["name"], "id": d["id"], "kit": d["kit"], "kit_name": kit_name(d["kit"]),
            "blurb": d.get("blurb") or "", "scene": d["scene"], "words": words(d),
            "emotions": [{"name": e["name"], "emoji": e["emoji"], "hue": e["hue"]} for e in d["emotions"]],
            "ladder": [s["name"] for s in d["growth"]["ladder"]], "question": d["checkin"]["question"],
            "dropped": p["dropped"], "renamed": p["renamed"], "fits": p["fits"], "why_not": p["why_not"]}


def install(store, pkg: dict) -> dict:
    """Make the world here, as a new one. Returns {"world", "dropped"}."""
    p = _plan(store, pkg)
    if not p["fits"]:
        raise ValueError(p["why_not"])
    saved, more = worldmod.save_custom(store, {k: v for k, v in p["world"].items()})
    return {"world": saved, "dropped": p["dropped"] + more}


def update(store, wid: str, pkg: dict) -> dict:
    """A newer version of a scene installed here: the same world, its id and what happened in
    it kept. Only a world of the person's own is ever replaced."""
    import json
    w = worldmod.world(store, wid)
    if not w or w.get("builtin"):
        raise ValueError("the world this listing made here is gone, so there is nothing to update")
    d, dropped = read(pkg)
    d["id"], d["name"] = w["id"], w["name"]         # the name the person sees stays theirs
    store.world_put(w["id"], defn=json.dumps(d, sort_keys=True))
    return {"world": {**d, "builtin": False}, "dropped": dropped}


def text(pv: dict) -> str:
    """The preview for a terminal."""
    lines = [f"{pv['name']}  ({pv['kit_name']})"]
    if pv.get("blurb"):
        lines.append("  " + pv["blurb"])
    lines += ["  " + w for w in pv["words"]]
    lines.append(f"  It asks: {pv['question']}")
    if pv.get("renamed"):
        lines.append(f"  You have a world by its name already, so it arrives as {pv['name']}.")
    if pv.get("dropped"):
        lines.append("  Left out: " + "; ".join(pv["dropped"]) + ".")
    if not pv.get("fits"):
        lines.append("  ✗ " + pv["why_not"])
    return "\n".join(lines)
