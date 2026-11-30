"""The licence a person shares their work under, chosen from one closed list.

Asked for as "the tools, apps and data and everything else, the user should be able to define
licenses for the same". Whatever is published to the Bento Registry (an app, an agent, a skill,
a soul, a tool) carries the licence its publisher chose, inside the signed package, so it
can't be changed on the way and every installer sees it before installing.

A closed list, never free text: a licence somebody types ("MIT-ish", "free for friends") can't
be read by anyone, and the words a person agrees to have to be the same on every screen. The
SPDX id is what goes in the package; `words` is the one sentence every face shows.

`kind` sorts them the way `ocplugins.classify_licence` does (permissive, weak-copyleft,
copyleft, non-commercial, proprietary), and `test_licences.py` checks the two agree, so a
licence never reads as permissive on one screen and copyleft on another.

Stdlib only: `bento registry push --licence` reads it with the server down.
"""

from __future__ import annotations

#: id -> name, kind, the one sentence shown, and the licence text's address.
LICENCES: dict[str, dict] = {
    "MIT": {"name": "MIT License", "kind": "permissive",
            "words": "Anyone may use, copy, change and share it, even commercially, if they keep the notice."},
    "Apache-2.0": {"name": "Apache License 2.0", "kind": "permissive",
                   "words": "Anyone may use, copy, change and share it, even commercially, keeping the notice. "
                            "It also grants the publisher's patents."},
    "BSD-3-Clause": {"name": "BSD 3-Clause License", "kind": "permissive",
                     "words": "Anyone may use, copy, change and share it, keeping the notice, "
                              "and may not use the publisher's name to promote theirs."},
    "ISC": {"name": "ISC License", "kind": "permissive",
            "words": "Anyone may use, copy, change and share it, if they keep the notice."},
    "Unlicense": {"name": "The Unlicense", "kind": "permissive",
                  "words": "Given to the public domain: anyone may do anything with it."},
    "CC0-1.0": {"name": "CC0 1.0", "kind": "permissive",
                "words": "Given to the public domain: anyone may do anything with it, no credit needed."},
    "CC-BY-4.0": {"name": "Creative Commons Attribution 4.0", "kind": "permissive",
                  "words": "Anyone may use, change and share it, even commercially, if they credit the publisher."},
    "MPL-2.0": {"name": "Mozilla Public License 2.0", "kind": "weak-copyleft",
                "words": "Anyone may use and share it. Changes to its own files must be shared under the same licence."},
    "LGPL-3.0": {"name": "GNU Lesser GPL 3.0", "kind": "weak-copyleft",
                 "words": "Anyone may use it in their own work. Changes to it must be shared under the same licence."},
    "GPL-3.0": {"name": "GNU GPL 3.0", "kind": "copyleft",
                "words": "Anyone may use, change and share it. Anything built from it must be shared under the GPL too."},
    "AGPL-3.0": {"name": "GNU Affero GPL 3.0", "kind": "copyleft",
                 "words": "Like the GPL, and also anyone who runs a changed copy for others over a network must share it."},
    "CC-BY-SA-4.0": {"name": "Creative Commons Attribution-ShareAlike 4.0", "kind": "copyleft",
                     "words": "Anyone may use, change and share it with credit. Changed copies keep this licence."},
    "CC-BY-NC-4.0": {"name": "Creative Commons Attribution-NonCommercial 4.0", "kind": "non-commercial",
                     "words": "Anyone may use, change and share it with credit, but not to make money."},
    "Proprietary": {"name": "All rights reserved", "kind": "proprietary",
                    "words": "You may install and use it. Copying, changing or sharing it needs the publisher's permission."},
}

#: The order the list is offered in: the commonest first, then by how much they ask.
ORDER = ("MIT", "Apache-2.0", "BSD-3-Clause", "ISC", "Unlicense", "CC0-1.0", "CC-BY-4.0",
         "MPL-2.0", "LGPL-3.0", "GPL-3.0", "AGPL-3.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "Proprietary")

KIND_WORDS = {"permissive": "permissive", "weak-copyleft": "share changes", "copyleft": "share alike",
              "non-commercial": "not for profit", "proprietary": "all rights reserved"}

#: Said when a package carries no licence (one published before this list, or from elsewhere).
NONE_WORDS = ("No licence was given. Without one, nobody but the publisher has the right to copy, "
              "change or share it; installing and using it is up to you.")


def find(v: str) -> str:
    """The list's own spelling of a licence id, or '' when it isn't on the list."""
    s = str(v or "").strip().lower()
    return next((k for k in LICENCES if k.lower() == s), "")


def stamp(lid: str) -> dict:
    """What goes into a package: the id and its name. Raises ValueError off the list."""
    k = find(lid)
    if not k:
        raise ValueError("choose a licence from the list: " + ", ".join(ORDER))
    return {"id": k, "name": LICENCES[k]["name"]}


def of(pkg: dict) -> dict:
    """The licence a package says it is shared under, read strictly: an id off the list is
    shown as unknown, never as the name it claims."""
    raw = (pkg or {}).get("licence")
    lid = find((raw or {}).get("id") if isinstance(raw, dict) else raw)
    if not lid:
        return {"id": "", "name": "", "kind": "", "words": NONE_WORDS, "given": bool(raw)}
    lic = LICENCES[lid]
    return {"id": lid, "name": lic["name"], "kind": lic["kind"], "kind_words": KIND_WORDS[lic["kind"]],
            "words": lic["words"], "url": url(lid), "given": True}


def url(lid: str) -> str:
    return "" if lid == "Proprietary" else f"https://spdx.org/licenses/{lid}.html"


def choices() -> list[dict]:
    return [{"id": k, "name": LICENCES[k]["name"], "kind": LICENCES[k]["kind"],
             "kind_words": KIND_WORDS[LICENCES[k]["kind"]], "words": LICENCES[k]["words"], "url": url(k)}
            for k in ORDER]
