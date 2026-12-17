"""An app's own team: agents that travel with an app and arrive as a company of their own.

Asked for as "an app can have its own agent as well, because when you're shipping that app it may
require that set of agents to be imported … they must be given a brain … they cannot mix with your
existing company, so they have to be imported as an app company" (docs/design/blocks.md).

Nothing new is stored and nothing is a second company format:

- **The team is a company package** (companypack.py, `bento-company/1`), exported with the app and
  read on arrival by the same reader, so its souls, tools and looks are checked field by field and
  nothing of yours is touched (memories, models, folders and grants never travel).
- **It lands as a company of its own**, named for the app, and the person's open company stays open:
  installing parks the new company at once (`company.switch` back). Its agents work for the app
  through the app's own executor and are never on your company's floor.
- **A brain is picked for each person at import** (`fabric.set_agent_model`, the one door that
  refuses a brain this machine can't run). A person left without one is on the machine's brain,
  and the answer says so.
- **The team has a checksum of its own** beside the app's, so a team edited on the way is refused.

Stdlib only, no HTTP: the server's import routes call it.
"""
from __future__ import annotations

import hashlib
import json

FORMAT = "bento-company/1"
MAX_PEOPLE = 24


def checksum(team: dict) -> str:
    """sha256 over the team package, canonical JSON (sorted keys, no spaces)."""
    raw = json.dumps(team, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def export(cfg: dict, store, cid: str) -> dict:
    """The company `cid` as the team that travels with an app: (team, checksum)."""
    from . import companypack
    team = companypack.export(cfg, store, cid)
    return {"team": team, "team_checksum": checksum(team)}


def team_of(pkg: dict) -> tuple[dict | None, str]:
    """The team inside an app package, or (None, why not). None and '' when it brings none."""
    team = (pkg or {}).get("team")
    if not team:
        return None, ""
    if not isinstance(team, dict) or team.get("format") != FORMAT:
        return None, "the team in this app package isn't a company package"
    if (pkg.get("team_checksum") or "") != checksum(team):
        return None, "the team in this app package was changed after it was packed"
    people = sum(len(d.get("people") or []) for d in team.get("departments") or [] if isinstance(d, dict))
    if not people:
        return None, "the team in this app package has nobody in it"
    if people > MAX_PEOPLE:
        return None, f"an app's team keeps {MAX_PEOPLE} people at most"
    return team, ""


def named(team: dict, app_name: str) -> dict:
    """The team named for its app: “<App> app”, so it can't be mistaken for one of yours."""
    nm = " ".join(str(app_name or "App").split())[:40] + " app"
    return {**team, "name": nm, "company": {**(team.get("company") or {}), "name": nm}}


def preview(cfg: dict, store, team: dict, app_name: str) -> dict:
    """What installing the app's team would make: companypack's own preview, named for the app."""
    from . import companypack
    return companypack.preview(cfg, store, named(team, app_name))


def install(cfg: dict, store, team: dict, app_name: str, brains: dict | None = None,
            surface: str = "gui") -> dict:
    """Make the team, park it so the open company stays open, and give each person the brain
    picked for them. Returns {"company", "people", "brains": {name: model or ''}, "notes"}."""
    from . import company as companymod
    from . import companypack
    from . import fabric
    companymod._ensure_identity(cfg, store)        # your company gets its id, so it can be opened again
    was = str(((cfg.get("company") or {}).get("id")) or "")
    rep = companypack.install(cfg, store, named(team, app_name), surface=surface,
                              origin={"ref": f"app:{app_name}", "source": "app"})
    made = rep.get("company") or {}
    new_id = str(((cfg.get("company") or {}).get("id")) or "")
    # who it made: every agent now in the new company's departments
    people = []
    for d in companymod.departments(cfg, store):
        for m in d.get("members") or []:
            nm = m.get("name") if isinstance(m, dict) else str(m)
            if nm and nm not in people:
                people.append(nm)
    picked, notes = {}, []
    for name in people:
        want = str((brains or {}).get(name) or (brains or {}).get("*") or "")
        if not want:
            picked[name] = ""
            continue
        try:
            fabric.set_agent_model(store, cfg, name, want)
            picked[name] = want
        except Exception as e:                                  # noqa: BLE001
            picked[name] = ""
            notes.append(f"{name} is on this machine's brain: {str(e) or 'that brain was refused'}")
    if [n for n in people if not picked.get(n)]:
        notes.append("Anyone without a brain picked runs on this machine's brain until you choose one "
                     "(Settings → Agents).")
    if was and was != new_id:
        companymod.switch(cfg, store, was, surface=surface)     # your company stays the open one
    return {"company": {**made, "id": new_id}, "people": people, "brains": picked, "notes": notes}
