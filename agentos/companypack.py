"""A whole company as one package: its departments, its people, their looks and licences.

Asked for as "allow the exports of the companies itself, so companies agents … all these
agents and companies have to have their own set of licenses, and the look and feel of it".
The Bento Registry already carried apps, agents, skills, souls, tools and datasets; this is
the seventh kind, `bento-company/1`.

What goes in is the company plan `company.normalize` already reads (name, line, objective,
departments with their people, souls, tools, looks, kits and reporting lines, the missions and
to-dos its objective made), plus the office's look (style, 3D or flat, the town and its setting,
decor, pet) and a licence for the company and one for each person in it. Nothing else: no
memories, no chats, no models, no folders, no hands, no grants, no skills but the kit's own
(which are written out in `company.KIT_SKILLS`, so their text never travels).

Four rules, the agent-sharing rules again:

- **Read through the closed sets that already exist.** A package is a plan: `company.normalize`
  reads every department and person field by field, `office.clean` reads the look, and
  `licences.of` reads each licence (one off the list is shown as unknown, never as the name it
  claims). What is dropped is named on the consent screen.
- **Preview and install are one computation** (`_plan`). The person sees the company that will
  be made, under the names it will have, before anything is written.
- **It is a new company, and nothing of yours is touched.** Installing parks the company you have
  open and makes this one beside it (`company.create`). A person whose name is already taken here
  gets the company's name on theirs (`maya` → `maya-acme`), so no agent of yours ever joins
  someone else's company as it is.
- **It lands holding nothing.** Desks and missions are switched off, as every company's are until
  somebody switches them on, and who may ask whom is not written: it is your choice afterwards
  (Company → Who may ask whom). A kit's MCP servers are remembered, never installed.

Kept free of HTTP and asyncio: `bento registry push company` and `get` use it with the server down.
"""

from __future__ import annotations

import json
import time

from . import company as companymod
from . import licences as licmod
from . import office as officemod

FORMAT = "bento-company/1"
#: What of the office travels: how it looks, never who sits where (that is the plan's).
LOOK_FIELDS = ("style", "look", "island", "decor", "pet", "meeting", "lounge")
#: Said on the consent screen and in the terminal, whatever the package says about itself.
LANDS = ("Its desks and missions arrive switched off and hold no permissions until you switch "
         "them on. Who may ask whom is left to you (Company → Who may ask whom). Your own agents, "
         "companies and settings aren't changed.")


def _who(name: str) -> str:
    return companymod._slug(name)


# ---------------------------------------------------------------------------
# Out: the company you have, as a package
# ---------------------------------------------------------------------------

def _what_of(flow: dict | None) -> str:
    """A mission's own words, out of the flow its objective made (company._mission_def puts
    the title line, then these words, then the objective, each a paragraph)."""
    text = str((flow or {}).get("mission") or "")
    parts = [p.strip() for p in text.split("\n\n") if p.strip()]
    if len(parts) >= 2:
        return parts[1]
    return str((flow or {}).get("description") or "").split(": ", 1)[-1]


def _when_of(store, flow_name: str) -> dict:
    for t in store.flow_triggers(flow_name, kind="cron"):
        c = t.get("config") or {}
        if c.get("type") == "daily":
            return {"every": "daily", "at": c.get("at") or "08:00"}
        if c.get("type") == "weekly":
            return {"every": "weekly", "at": c.get("at") or "08:00", "day": c.get("day", 4)}
    return {"every": ""}


def export(cfg: dict, store, cid: str = "") -> dict:
    """The company `cid` (the open one when empty) as a package. Raises ValueError when there
    is no such company or it has nobody in it."""
    c = companymod.cfg_of(cfg, cid)
    if c is None:
        raise ValueError("there is no company by that id here")
    prof = companymod.profile(c)
    depts = []
    for d in companymod.departments(c, store):
        people = []
        for m in d["members"]:
            s = store.get_subagent(m) or {}
            if not s or m.lower() == companymod.AUDITOR:
                continue
            look = {}
            try:
                from . import avatars
                look = dict(avatars.recipe_for(store, m))
            except Exception:                                        # noqa: BLE001
                look = {}
            if look.get("outfit") == "blazer":
                look.pop("outfit")                  # the blazer is the lead's, never a specialist's
            people.append({"name": m, "title": (d.get("titles") or {}).get(m) or m.replace("-", " "),
                           "lead": m == d.get("lead"), "soul": str(s.get("soul") or ""),
                           "tools": [t for t in (s.get("tools") or []) if t in companymod.ALLOWED_TOOLS],
                           "look": look})
        if not people:
            continue
        row = {"name": d["name"], "color": d.get("color") or "", "about": d.get("about") or "",
               "people": people}
        for k in ("reports_to", "kit"):
            if d.get(k):
                row[k] = d[k]
        depts.append(row)
    if not depts:
        raise ValueError("this company has nobody in it yet, so there is nothing to share")
    co = c.get("company") or {}
    missions = []
    for w in co.get("work") or []:
        if not isinstance(w, dict) or not w.get("flow"):
            continue
        flow = store.get_flow(w["flow"])
        if not flow:
            continue
        missions.append({"name": companymod._mission_slug(w.get("title") or w["flow"]),
                         "title": w.get("title") or w["flow"], "department": w.get("department") or "",
                         "what": _what_of(flow), **_when_of(store, w["flow"])})
    tasks = [{"department": t.get("department") or "", "text": t.get("text") or ""}
             for t in co.get("todo") or [] if isinstance(t, dict) and not t.get("run_id")]
    office = officemod.current(c)
    look = {k: office[k] for k in LOOK_FIELDS if k in office}
    return {"format": FORMAT, "name": prof["name"] or office.get("name") or "My company",
            "about": prof["about"], "objective": prof["objective"], "departments": depts,
            "work": {"missions": missions, "tasks": tasks}, "look": look}


def from_plan(plan: dict, look: dict | None = None) -> dict:
    """A package straight from a company plan (company.normalize's shape) and an office look,
    with no machine behind it: the stand-in registry's sample and the tests use it."""
    co = plan.get("company") or {}
    depts = []
    for d in plan.get("departments") or []:
        row = {"name": d["name"], "color": d.get("color") or "", "about": d.get("about") or "",
               "people": [{k: p[k] for k in ("name", "title", "lead", "soul", "tools", "look") if k in p}
                          for p in d.get("people") or []]}
        for k in ("reports_to", "kit"):
            if d.get(k):
                row[k] = d[k]
        depts.append(row)
    return {"format": FORMAT, "name": co.get("name") or "Company", "about": co.get("about") or "",
            "objective": co.get("objective") or "", "departments": depts,
            "work": plan.get("work") or {"missions": [], "tasks": []},
            "look": {k: v for k, v in (look or {}).items() if k in LOOK_FIELDS}}


def people_of(pkg: dict) -> list[dict]:
    """Every person in a package: name, title, department, and the licence they carry."""
    out = []
    for d in (pkg or {}).get("departments") or []:
        if not isinstance(d, dict):
            continue
        for p in d.get("people") or []:
            if isinstance(p, dict) and p.get("name"):
                out.append({"name": str(p["name"])[:40], "title": str(p.get("title") or "")[:40],
                            "department": str(d.get("name") or "")[:24], "lead": bool(p.get("lead")),
                            "licence": licmod.of(p)})
    return out


def with_licences(pkg: dict, company_lid: str, people: dict | None = None) -> dict:
    """The package with the company's licence and one for every person in it, inside the
    bytes that are signed. A person not named in `people` takes the company's. Raises
    ValueError for a licence off the list."""
    co = licmod.stamp(company_lid)
    by = {str(k).lower(): v for k, v in (people or {}).items() if v}
    out = json.loads(json.dumps(pkg))
    for d in out.get("departments") or []:
        for p in d.get("people") or []:
            lid = by.get(str(p.get("name") or "").lower())
            p["licence"] = licmod.stamp(lid) if lid else dict(co)
    out["licence"] = co
    return out


def licence_mix(pkg: dict) -> dict:
    """How the people's licences sit beside the company's, in words: the four questions people
    ask first, answered for the strictest licence in the package."""
    co = licmod.of(pkg)
    ppl = people_of(pkg)
    differ = [p for p in ppl if p["licence"]["id"] != co["id"]]
    none = [p["name"] for p in ppl if not p["licence"]["id"]]
    order = ("permissive", "weak-copyleft", "copyleft", "non-commercial", "proprietary")
    kinds = [co.get("kind") or ""] + [p["licence"].get("kind") or "" for p in ppl]
    strictest = max((k for k in kinds if k in order), key=order.index, default="")
    words = []
    if differ:
        words.append(f"{len(differ)} of {len(ppl)} people are shared under a licence of their own; "
                     "each one's is the licence for that person.")
    if none:
        words.append("No licence was given for " + ", ".join(none[:6])
                     + ": nobody but the publisher has the right to copy, change or share them.")
    if strictest in ("non-commercial", "proprietary", "copyleft") and strictest != co.get("kind"):
        words.append("Some people here are under stricter terms than the company "
                     f"({licmod.KIND_WORDS[strictest]}). Read each one before you use them for work.")
    return {"company": co, "people": [{"name": p["name"], "licence": p["licence"]} for p in ppl],
            "differ": len(differ), "strictest": strictest,
            "strictest_words": licmod.KIND_WORDS.get(strictest, ""), "words": words}


# ---------------------------------------------------------------------------
# In: a package read, previewed and installed as a new company
# ---------------------------------------------------------------------------

def _look(raw) -> tuple[dict, list[str]]:
    """The office's look, each field on its own through office.clean; a wrong one is named."""
    out, dropped = {}, []
    if not isinstance(raw, dict):
        return out, dropped
    for k in LOOK_FIELDS:
        if k not in raw:
            continue
        try:
            got, _ = officemod.clean({k: raw[k]}, known=None)
            out.update(got)
        except (ValueError, TypeError) as e:
            dropped.append(f"the office's {k} ({e})")
    return out, dropped


def _unique(cfg: dict, name: str) -> str:
    have = {c["name"].lower() for c in companymod.companies(cfg)}
    base = officemod._plain(name, 44) or "Company"
    if base.lower() not in have:
        return base
    for i in range(2, 20):
        n = f"{base} {i}"
        if n.lower() not in have:
            return n
    return f"{base} {int(time.time()) % 1000}"


def _plan(cfg: dict, store, pkg: dict, tools: list[str] | None = None) -> dict:
    """The one reading of a package that preview and install share."""
    if not isinstance(pkg, dict) or pkg.get("format") != FORMAT:
        raise ValueError("this isn't a company package")
    lic_by = {}
    for d in pkg.get("departments") or []:
        for p in (d.get("people") or []) if isinstance(d, dict) else []:
            if isinstance(p, dict):
                lic_by[_who(p.get("name"))] = licmod.of(p)
    plan, dropped = companymod.normalize(
        {"company": {"name": pkg.get("name"), "about": pkg.get("about"), "objective": pkg.get("objective")},
         "departments": pkg.get("departments") or [], "work": pkg.get("work") or {}}, tools)
    for d in plan["departments"]:
        d["id"] = "custom"           # a stranger's department is never a catalogue one
    look, ld = _look(pkg.get("look"))
    dropped += ld
    name = _unique(cfg, plan["company"]["name"] or "Company")
    plan["company"]["name"] = name
    # nobody here joins a stranger's company: a name in use gets the company's on it
    taken = ({s["name"].lower() for s in store.list_subagents()} | companymod.members_elsewhere(cfg)
             | {m.lower() for d in officemod.current(cfg)["departments"] for m in d["members"]}
             | {companymod.AUDITOR})
    tag = _tag(name)
    renamed = []
    lics = {}
    for d in plan["departments"]:
        for p in d["people"]:
            old = p["name"]
            lic = lic_by.get(old) or licmod.of({})
            p["look"] = _face(p.get("look") or {}, old, d["color"])
            if old.lower() in taken:
                new, i = f"{old}-{tag}"[:40].strip("-"), 2
                while new.lower() in taken:
                    new, i = f"{old}-{tag}{i}"[:40], i + 1
                renamed.append({"from": old, "to": new})
                p["name"] = new
            taken.add(p["name"].lower())
            lics[p["name"]] = lic
    co_lic = licmod.of(pkg)
    return {"plan": plan, "look": look, "dropped": dropped, "name": name, "renamed": renamed,
            "licences": lics, "licence": co_lic}


def _tag(name: str) -> str:
    """What goes on a renamed person: the company's name, cut at a word (maya-sunrise, not
    maya-sunrise-bake)."""
    slug = companymod._slug(name)
    tag = slug[:12]
    if len(slug) > 12 and "-" in tag:
        tag = tag.rsplit("-", 1)[0]
    return tag.strip("-") or "co"


def _face(look: dict, name: str, color: str) -> dict:
    """The face a person will have here, so the preview shows the one that is made: their own
    recipe with the shirt by name (company.apply would otherwise paint the department's over it),
    or, for a package that carries none, the face the name is generated with and the department's
    shirt, which is what a new specialist gets."""
    from . import avatars
    out = dict(look)
    if not out:
        out = {k: v for k, v in avatars.generate(name).items() if k != "hue"}
        if out.get("outfit") == "blazer":
            out.pop("outfit")
        out["shirt"] = companymod._SHIRT.get(color, "sky")
    elif "hue" in out and "shirt" not in out:
        hue = out.pop("hue")
        out["shirt"] = next((n for n, h in avatars.HUES if h == hue), companymod._SHIRT.get(color, "sky"))
    return out


def _recipe(look: dict) -> dict:
    """A face as the painter reads it (the shirt as a hue), for the page's one door."""
    from . import avatars
    try:
        return avatars.clean(avatars.validate(look) if look else {})
    except ValueError:
        return avatars.clean({})


def _sim(cfg: dict, name: str, about: str, objective: str) -> dict:
    """The settings as they will be once the new company is open, written nowhere: the open
    one parked, the new one open with an empty office. company.preview reads this."""
    sim = json.loads(json.dumps(cfg))
    cur = dict(sim.get("company") or {})
    parked = dict(companymod._parked(sim))
    if companymod._has_company(cur, sim.get("office") or {}):
        cid = cur.get("id") if companymod._CID.match(str(cur.get("id") or "")) else "0" * 8
        parked[cid] = {"company": {**cur, "id": cid}, "office": dict(sim.get("office") or {})}
    sim["companies"] = parked
    sim["company"] = {"id": "f" * 8, "name": name, "about": about, "objective": objective,
                      "space_id": "", "set_up_at": 0}
    sim["office"] = {**officemod.DEFAULT, "name": name[:officemod.NAME_MAX]}
    return sim


def _look_words(look: dict) -> dict:
    office = {**officemod.DEFAULT, **look}
    isl = office.get("island") or {}
    st = officemod.STYLES.get(office["style"]) or {}
    return {"style": office["style"], "style_label": st.get("label") or office["style"],
            "style_blurb": st.get("blurb") or "", "floor": st.get("floor") or [], "wall": st.get("wall") or "",
            "accent": st.get("accent") or "", "look": office["look"],
            "look_label": officemod.LOOKS.get(office["look"], office["look"]),
            "setting": isl.get("setting") if office["look"] == "island" else "",
            "setting_label": officemod.SETTINGS.get(isl.get("setting") or "", "") if office["look"] == "island" else "",
            "decor": list(office.get("decor") or []), "pet": office.get("pet") or "none"}


def preview(cfg: dict, store, pkg: dict, accounts: dict | None = None,
            tools: list[str] | None = None) -> dict:
    """Exactly what installing this package would make, before anything is written."""
    got = _plan(cfg, store, pkg, tools)
    plan = got["plan"]
    co = plan["company"]
    pv = companymod.preview(_sim(cfg, got["name"], co.get("about") or "", co.get("objective") or ""),
                            store, plan, accounts, talk=False)
    depts = []
    for d in pv["departments"]:
        depts.append({"name": d["name"], "color": d["color"], "hex": officemod.COLORS.get(d["color"], "#64748b"),
                      "about": d.get("about") or "", "reports_to": d.get("reports_to") or "",
                      "desk": d["desk"], "grants_when_on": d.get("grants_when_on") or 0,
                      "kit": d.get("kit") or {},
                      "people": [{"name": p["name"], "title": p["title"], "lead": p["lead"], "tools": p["tools"],
                                  "look": p.get("look") or {}, "face": _recipe(p.get("look") or {}),
                                  "soul": p["soul"][:600],
                                  "licence": got["licences"].get(p["name"]) or licmod.of({})}
                                 for p in d["people"]]})
    too_many = len(companymod.companies(cfg)) >= companymod.MAX_COMPANIES
    notes = list(pv["notes"])
    notes += [f"{r['from']} is a name already used here, so this company's is {r['to']}." for r in got["renamed"]]
    if too_many:
        notes.append(f"You keep {companymod.MAX_COMPANIES} companies already; remove one before adding this.")
    mix = licence_mix(pkg)
    return {"company": {"name": got["name"], "asked": officemod._plain(pkg.get("name"), 48),
                        "about": co.get("about") or "", "objective": co.get("objective") or ""},
            "departments": depts, "work": pv.get("work"), "look": _look_words(got["look"]),
            "people": sum(len(d["people"]) for d in depts), "desks": len(depts),
            "missions": len(((pv.get("work") or {}).get("missions")) or []),
            "kit": pv.get("kit") or {}, "renamed": got["renamed"], "dropped": got["dropped"],
            "notes": notes, "lands": LANDS, "licence": got["licence"], "licences": mix,
            "fits": bool(pv.get("fits", True)) and not too_many and bool(depts)}


def install(cfg: dict, store, pkg: dict, accounts: dict | None = None, surface: str = "gui",
            origin: dict | None = None, tools: list[str] | None = None) -> dict:
    """Make the company the preview showed, and open it. The caller saves cfg and says so.
    Re-derives `_plan`, so what was agreed to is what is made."""
    pv = preview(cfg, store, pkg, accounts, tools)
    if not pv["fits"]:
        raise ValueError(pv["notes"][-1] if pv["notes"] else "this company doesn't fit here")
    got = _plan(cfg, store, pkg, tools)
    plan = got["plan"]
    co = plan["company"]
    summary = companymod.create(cfg, store, got["name"], co.get("about") or "", co.get("objective") or "",
                                surface=surface)
    if got["look"]:
        officemod.save(cfg, store, got["look"])
    rep = companymod.apply(cfg, store, plan, accounts, talk=False)
    summary = companymod._summary(cfg["company"], cfg["office"], True)
    o = origin or {}
    cfg["company"]["origin"] = {
        "ref": str(o.get("ref") or "")[:120], "publisher": str(o.get("publisher") or "")[:40],
        "source": str(o.get("source") or "")[:40], "at": time.time(),
        "licence": got["licence"].get("id") or "",
        "people": {n: (l.get("id") or "") for n, l in got["licences"].items()}}
    return {**rep, "company": summary, "renamed": got["renamed"],
            "look": pv["look"], "licence": got["licence"], "lands": LANDS}


def origin_of(cfg: dict) -> dict | None:
    """Where the open company came from, with each licence in words, or None for your own."""
    o = ((cfg or {}).get("company") or {}).get("origin")
    if not isinstance(o, dict) or not o.get("ref"):
        return None
    return {**{k: o.get(k) for k in ("ref", "publisher", "source", "at")},
            "licence": licmod.of({"licence": o.get("licence")}),
            "people": {n: licmod.of({"licence": lid}) for n, lid in (o.get("people") or {}).items()}}


def text(pv: dict) -> str:
    """The preview in words, for `bento registry get company/…`."""
    out = [f"Company: {pv['company']['name']}" + (f" (asked for {pv['company']['asked']})"
                                                   if pv['company']['asked'] != pv['company']['name'] else "")]
    if pv["company"]["about"]:
        out.append("  " + pv["company"]["about"])
    if pv["company"]["objective"]:
        out.append("  Objective: " + pv["company"]["objective"])
    lk = pv["look"]
    out.append(f"  Look: {lk['style_label']} ({lk['style_blurb']}), {lk['look_label']}"
               + (f", {lk['setting_label']}" if lk.get("setting_label") else "") + f", pet {lk['pet']}")
    co = pv["licence"]
    out.append(f"  Licence: {co['name'] or 'none given'}. {co['words']}")
    for d in pv["departments"]:
        out.append(f"\n  {d['name']} [{d['color']}]" + (f" reports to {d['reports_to']}" if d["reports_to"] else "")
                   + (f": {d['about']}" if d["about"] else ""))
        for p in d["people"]:
            lic = p["licence"]
            out.append(f"    {'★' if p['lead'] else '·'} {p['name']}, {p['title']}"
                       f"  ({lic['id'] or 'no licence'})")
    w = pv.get("work") or {}
    for m in w.get("missions") or []:
        out.append(f"  Mission: {m['title']} ({m['department']}, {m['when']}), off")
    for line in pv["licences"]["words"] + pv["notes"] + [f"Left out: {x}" for x in pv["dropped"]]:
        out.append("  " + line)
    out.append("  " + pv["lands"])
    return "\n".join(out)

