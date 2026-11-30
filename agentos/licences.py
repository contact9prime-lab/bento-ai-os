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

#: What a licence lets people do, asks of them, or doesn't give, in a closed set of plain words.
#: The same terms the open-source world uses (choosealicense.com's permissions, conditions and
#: limitations), said for somebody who has never read a licence.
TERMS: dict[str, str] = {
    # what anyone may do
    "use": "use it",
    "commercial": "use it to make money",
    "modify": "change it",
    "share": "share copies, changed or not",
    "private": "use and change it privately without sharing anything",
    "patent": "use the publisher's patents that cover it",
    # what they must do in return
    "notice": "keep the licence and copyright notice with every copy",
    "credit": "credit the publisher",
    "changes": "say what they changed",
    "source": "share the source of what they change when they share it",
    "same": "share what they build from it under this same licence",
    "files": "share their changes to its own files under this licence (their own files can be anything)",
    "library": "share their changes to the library itself under this licence (what uses it can be anything)",
    "network": "share the source with people who use a changed copy over a network",
    "ask": "ask the publisher before copying, changing or sharing it",
    # what it doesn't give
    "liability": "hold the publisher responsible if it breaks something",
    "warranty": "expect any promise that it works",
    "trademark": "use the publisher's name or marks",
    "endorse": "use the publisher's name to promote what they made",
    "money": "use it to make money",
    "redistribute": "share copies of it",
}

#: Per licence: what people may do, what they must do, what it doesn't give, and when to pick it.
DETAIL: dict[str, dict] = {
    "MIT": {"can": ["use", "commercial", "modify", "share", "private"], "must": ["notice"],
            "cannot": ["liability", "warranty"],
            "pick": "You want as many people as possible to use it, with the fewest strings."},
    "Apache-2.0": {"can": ["use", "commercial", "modify", "share", "private", "patent"],
                   "must": ["notice", "changes"], "cannot": ["liability", "warranty", "trademark"],
                   "pick": "Like MIT, with a patent grant and a rule against using your marks."},
    "BSD-3-Clause": {"can": ["use", "commercial", "modify", "share", "private"], "must": ["notice"],
                     "cannot": ["liability", "warranty", "endorse"],
                     "pick": "Like MIT, and nobody may use your name to promote theirs."},
    "ISC": {"can": ["use", "commercial", "modify", "share", "private"], "must": ["notice"],
            "cannot": ["liability", "warranty"],
            "pick": "The same freedom as MIT in fewer words."},
    "Unlicense": {"can": ["use", "commercial", "modify", "share", "private"], "must": [],
                  "cannot": ["liability", "warranty"],
                  "pick": "You give it away completely and want nothing back, not even credit."},
    "CC0-1.0": {"can": ["use", "commercial", "modify", "share", "private"], "must": [],
                "cannot": ["liability", "warranty", "trademark", "patent"],
                "pick": "Giving away writing, a soul, a skill's text or data, with no strings at all."},
    "CC-BY-4.0": {"can": ["use", "commercial", "modify", "share", "private"], "must": ["credit", "changes"],
                  "cannot": ["liability", "warranty", "trademark", "patent"],
                  "pick": "Writing, pictures or data you want shared freely, as long as you're credited."},
    "MPL-2.0": {"can": ["use", "commercial", "modify", "share", "private", "patent"],
                "must": ["notice", "files"], "cannot": ["liability", "warranty", "trademark"],
                "pick": "Your own files stay open while people can build closed things around them."},
    "LGPL-3.0": {"can": ["use", "commercial", "modify", "share", "private", "patent"],
                 "must": ["notice", "changes", "source", "library"], "cannot": ["liability", "warranty"],
                 "pick": "A library others may use in anything, as long as changes to the library stay open."},
    "GPL-3.0": {"can": ["use", "commercial", "modify", "share", "private", "patent"],
                "must": ["notice", "changes", "source", "same"], "cannot": ["liability", "warranty"],
                "pick": "Everything built from it must stay open too."},
    "AGPL-3.0": {"can": ["use", "commercial", "modify", "share", "private", "patent"],
                 "must": ["notice", "changes", "source", "same", "network"], "cannot": ["liability", "warranty"],
                 "pick": "Like the GPL, and it also covers people who only use it over a network."},
    "CC-BY-SA-4.0": {"can": ["use", "commercial", "modify", "share", "private"],
                     "must": ["credit", "changes", "same"],
                     "cannot": ["liability", "warranty", "trademark", "patent"],
                     "pick": "Writing or data that must stay open whoever changes it."},
    "CC-BY-NC-4.0": {"can": ["use", "modify", "share", "private"], "must": ["credit", "changes"],
                     "cannot": ["money", "liability", "warranty", "trademark", "patent"],
                     "pick": "Free for people and hobbies, and a business has to ask you first."},
    "Proprietary": {"can": ["use", "private"], "must": ["ask"],
                    "cannot": ["redistribute", "liability", "warranty"],
                    "pick": "You keep every right, and people may only install it and use it."},
}

#: What Bento suggests for something that has never had a licence: the most open one people
#: know. The person can choose another; a suggestion is never a choice made for them silently.
DEFAULT = "MIT"
DEFAULT_WORDS = "Suggested: MIT, the most widely used permissive licence. Choose another if you'd rather."

#: Said once, beside the list, on every face.
NOT_ADVICE = ("These are short summaries to help you choose, not legal advice. "
              "The licence text, linked beside each one, is what counts.")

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
    return {**explain(lid), "given": True}


def url(lid: str) -> str:
    return "" if lid == "Proprietary" else f"https://spdx.org/licenses/{lid}.html"


def explain(lid: str) -> dict:
    """Everything one licence means, in words: its sentence, what people may do, what they must
    do, what it doesn't give, and when to pick it. '' for a licence off the list."""
    k = find(lid)
    if not k:
        return {}
    lic, d = LICENCES[k], DETAIL[k]
    return {"id": k, "name": lic["name"], "kind": lic["kind"], "kind_words": KIND_WORDS[lic["kind"]],
            "words": lic["words"], "url": url(k), "pick": d["pick"],
            "can": [TERMS[x] for x in d["can"]], "must": [TERMS[x] for x in d["must"]],
            "cannot": [TERMS[x] for x in d["cannot"]],
            # the four questions people ask first, for the side-by-side table
            "at_a_glance": {"money": "commercial" in d["can"],
                            "credit": bool({"notice", "credit"} & set(d["must"])),
                            "alike": bool({"same", "files", "library", "network"} & set(d["must"])),
                            "patent": "patent" in d["can"]}}


def choices() -> list[dict]:
    return [explain(k) for k in ORDER]


def cautions(lid: str, deps: list[dict] | None) -> list[str]:
    """What the licences of an app's dependencies mean for the licence chosen for the app.

    Read from the classes `ocplugins.classify_licence` gives (`license_class` on each dependency,
    as `apppublish.freeze` writes them). Cautions, never a verdict: whether a library's licence
    reaches an app that loads it depends on how it is used, and the words say so."""
    k = find(lid)
    kind = LICENCES[k]["kind"] if k else ""
    out: list[str] = []
    for d in deps or []:
        name = str(d.get("name") or "")[:60]
        if not name:
            continue
        lic = str(d.get("license") or "")[:60]
        klass = str(d.get("license_class") or "unknown")
        if klass == "copyleft" and kind != "copyleft":
            out.append(f"{name} is under {lic}. If your app includes it or is built from it, that licence may ask "
                       f"you to share your app under the same terms, which {LICENCES[k]['name'] if k else 'your choice'} "
                       f"doesn't do on its own.")
        elif klass == "weak-copyleft":
            out.append(f"{name} is under {lic}. Using it unchanged is fine; changes to {name} itself have to stay "
                       f"under {lic}.")
        elif klass == "proprietary":
            out.append(f"{name} isn't open source ({lic or 'all rights reserved'}). Check its terms let you share "
                       f"an app that uses it.")
        elif klass == "unknown":
            out.append(f"{name}'s licence couldn't be found" + (f" ({lic})" if lic else "")
                       + ". Without one, only its author may share it; check before relying on it.")
    return out
