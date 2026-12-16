"""Pull a newer registry version into an app the person has changed: a three-way merge.

Asked for as "if a new version is available in the registry, ask for pulling and merging;
the merging is taken care of by AI itself. Or an option of rolling back."

The three sides are all on this machine:

- **base**: the app as it was installed from the registry (`appupdates._record_of`: the
  saved version the install became),
- **yours**: the app as it is now,
- **theirs**: the new version, downloaded and checked through the registry's own door and
  accepted on the Import consent screen like any update.

The update saves theirs as a version first, so the next update's base is the registry's
file and never the merged one. Then:

- nothing changed here since the install: theirs is the app (a plain update),
- the two sets of changes touch different lines: `git merge-file` merges them and the
  merged app is saved at once,
- they touch the same lines: your version is saved back so the app keeps working, and the
  merge waits here (`<registry>/merges/<app id>/`) for the app's side panel. The person's
  "merge it" turn is the app's own panel turn: the agent gets the file with the conflicts
  marked and both originals beside it, and what it saves is the next version. A file that
  still has conflict markers is never saved as an app.

Rolling back is the app's version history: every step above is a saved version.

Stdlib only; `git` is used when it is there (it is for every install made by the
installer). Without it every merge with changes on both sides goes to the agent.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from . import registryhub as hub

DIR = "merges"
KEEP_S = 14 * 24 * 3600          # a merge nobody asked for again is forgotten after this
LABEL_YOURS = "your version"
LABEL_BASE = "as installed"


def has_markers(html: str) -> bool:
    """Does this text still hold a conflict from a merge? Every one of the three lines."""
    t = html or ""
    return bool(re.search(r"^<{7} ", t, re.M) and re.search(r"^={7}$", t, re.M)
                and re.search(r"^>{7} ", t, re.M))


def three_way(base: str, yours: str, theirs: str, theirs_label: str = "registry") -> tuple[str | None, int]:
    """(merged text, conflicts). Conflicts 0 is a clean merge; above 0 the text carries git's
    markers; (None, -1) when there is no git here to merge with."""
    if yours == base:
        return theirs, 0
    if theirs == base or theirs == yours:
        return yours, 0
    git = shutil.which("git")
    if not git:
        return None, -1
    with tempfile.TemporaryDirectory(prefix="bento-merge-") as d:
        paths = {}
        for k, text in (("yours", yours), ("base", base), ("theirs", theirs)):
            p = os.path.join(d, k + ".html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            paths[k] = p
        try:
            r = subprocess.run([git, "merge-file", "-p", "-L", LABEL_YOURS, "-L", LABEL_BASE,
                                "-L", theirs_label[:60], paths["yours"], paths["base"], paths["theirs"]],
                               capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None, -1
        if r.returncode < 0 or r.returncode > 127:
            return None, -1
        return r.stdout.decode("utf-8", errors="replace"), int(r.returncode)


# ---------------------------------------------------------------------------
# A merge that waits for the side panel
# ---------------------------------------------------------------------------

def _dir(aid: str, create: bool = True):
    safe = re.sub(r"[^A-Za-z0-9_-]", "", aid or "")[:40]
    if not safe:
        raise ValueError("no app")
    p = hub._dir(create) / DIR / safe
    if create:
        p.mkdir(parents=True, exist_ok=True)
        os.chmod(p, 0o700)
    return p


def keep(aid: str, *, base: str, yours: str, theirs: str, merged: str | None, version: str,
         publisher: str = "", theirs_v: int = 0, yours_v: int = 0) -> dict:
    """Write a merge the agent finishes. `merged` is git's text with markers, or None when
    there was no git (the agent then starts from your version)."""
    d = _dir(aid)
    for name, text in (("base.html", base), ("yours.html", yours), ("theirs.html", theirs),
                       ("merged.html", merged if merged is not None else yours)):
        p = d / name
        p.write_text(text, encoding="utf-8")
        os.chmod(p, 0o600)
    meta = {"version": str(version)[:20], "publisher": str(publisher)[:40], "theirs_v": int(theirs_v),
            "yours_v": int(yours_v), "marked": merged is not None, "at": time.time()}
    (d / "meta.json").write_text(json.dumps(meta))
    return meta


def pending(aid: str) -> dict | None:
    """The merge waiting for this app, or None. Older than KEEP_S is dropped."""
    try:
        d = _dir(aid, create=False)
        meta = json.loads((d / "meta.json").read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict):
        return None
    if time.time() - float(meta.get("at") or 0) > KEEP_S:
        drop(aid)
        return None
    return meta


def read(aid: str, name: str) -> str:
    if name not in ("base.html", "yours.html", "theirs.html", "merged.html"):
        raise ValueError(name)
    return (_dir(aid, create=False) / name).read_text(encoding="utf-8", errors="replace")


def drop(aid: str) -> None:
    try:
        shutil.rmtree(_dir(aid, create=False))
    except (OSError, ValueError):
        pass


def prompt(name: str, version: str) -> str:
    """What the page sends into the app's side panel: the person's own request, in words."""
    return (f"Merge {name} {version} from the registry with my changes. Keep what I changed and "
            f"bring in what's new, then save the app.")


def into_checkout(aid: str, co: dict) -> str:
    """Put a waiting merge into an executor's checkout: the app file becomes the merge with
    its conflicts marked, and the three originals sit beside it. Returns the note for the
    agent ('' when nothing waits). `co["before"]` becomes the marked text, so a turn that
    changes nothing saves nothing."""
    meta = pending(aid)
    if not meta:
        return ""
    from pathlib import Path
    folder = Path(co["dir"])
    merged = read(aid, "merged.html")
    Path(co["path"]).write_text(merged, encoding="utf-8")
    co["before"] = merged
    co["merging"] = aid
    for nm in ("base.html", "yours.html", "theirs.html"):
        (folder / ("merge-" + nm)).write_text(read(aid, nm), encoding="utf-8")
    return note(co["path"], meta, folder=str(folder))


def note(path: str, meta: dict, folder: str = "") -> str:
    """The agent's instructions for a waiting merge."""
    v = meta.get("version") or "the new version"
    start = ("The app file holds git's merge with the conflicts marked (<<<<<<< your version, "
             "=======, >>>>>>> registry). Resolve every conflict." if meta.get("marked") else
             "There is no git here, so the app file is the person's version: bring the registry's "
             "changes into it.")
    beside = (f" Beside it in {folder}: merge-base.html (the app as installed), merge-yours.html (the "
              f"person's version) and merge-theirs.html (registry {v})." if folder else "")
    return (f"\n\nA merge is waiting for this app: registry version {v} and the person's own changes "
            f"since they installed it. {start}{beside} Keep every change the person made and bring in "
            f"everything new from the registry; where both changed the same thing, keep the person's "
            f"intent and add the registry's improvement. Edit {path} in place and keep it one whole, "
            f"working HTML document with no conflict markers left; it is saved as the app's next version "
            f"(the earlier versions stay, so the person can roll back). Then say in two or three lines "
            f"what you kept from each side.")


def builtin_note(aid: str, limit: int = 60000) -> str:
    """The same for the built-in loop, which edits an app through create_app."""
    meta = pending(aid)
    if not meta:
        return ""
    src = read(aid, "merged.html")
    if len(src) > limit:
        src = src[:limit] + "\n<!-- truncated: keep the app COMPLETE when you save it -->"
    return (note("the app", meta) + "\n\nThe merge to finish (save it with create_app under the app's "
            "exact name, with the COMPLETE resolved HTML):\n<merge>\n" + src + "\n</merge>")
