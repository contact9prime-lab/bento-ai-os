"""What a goal has so far, in one place, and who is working on it.

Reported from a goal three days old, with a workbook, four scripts and twenty-one answered questions behind it: "it is not
giving any easier way to identify what were the findings what were artifacts what are built and what are the memories built",
then "it can show with a certain place on the goal. I mean its irritating I cant find things". They were on four pages, under
the names of the missions that made them.

So this is one answer with four groups, always the same four, always in the same order:

- **files**: what somebody opens. A sheet, a document or a picture first, then what missions handed back, then data. Read from
  the goal's own folder, from the ledger's writes of its runs, and from what its chat made.
- **built**: what runs. Apps, projects, missions and schedules made for it (together.py), and the scripts its agents wrote,
  each with what it says it is for.
- **findings**: what it found out, each with where that came from.
- **remembered**: what was kept in memory while working on it.

`people` is who is on it: everyone on its missions, what each does this minute or did last, and the lead who decides.

Nothing here is a second list: each row is read from where the thing lives, so a file that is gone isn't shown. Stdlib only,
no HTTP and no asyncio, so `bento goals show` says the same."""
from __future__ import annotations

import contextlib
import os
import time
from pathlib import Path

from . import pursuit as pm

KINDS = ("files", "built", "findings", "remembered")
MAX_FILES, MAX_ROWS = 60, 30
_TYPES = {"sheet": ("xlsx", "xls", "ods", "numbers"), "doc": ("docx", "doc", "odt", "pdf", "rtf"), "deck": ("pptx", "ppt", "key"),
          "picture": ("png", "jpg", "jpeg", "gif", "webp", "svg"), "video": ("mp4", "webm", "mov"), "sound": ("mp3", "wav", "ogg"), "page": ("html", "htm"),
          "note": ("md", "txt"), "data": ("csv", "tsv", "json", "jsonl", "parquet", "db", "sqlite", "log", "yaml", "yml")}
_TYPE_OF = {e: k for k, es in _TYPES.items() for e in es}
_WORDS = {"sheet": "A spreadsheet", "doc": "A document", "deck": "Slides", "picture": "A picture", "video": "A video", "sound": "A sound", "page": "A web page",
          "note": "Notes", "data": "Data", "report": "What the mission handed back", "study": "Its research, with what it found for each question"}
#: Folders that hold other people's code or a program's leavings, never something made for the goal.
_NOT = {"node_modules", "__pycache__", "venv", ".venv", "site-packages", "dist-info"}


def _group(kind: str) -> int:
    return 0 if kind in ("sheet", "doc", "deck", "picture", "video", "sound", "page") else 1 if kind in ("report", "study") else 2


def runs_of(store, p: dict | None) -> dict[str, dict]:
    """Every run of this goal's missions, with the runs inside them: {run id: the mission}."""
    if not p:
        return {}
    by = {s["run_id"]: s for s in pm.steps(store, p["id"], 200) if s.get("run_id")}
    out = dict(by)
    for _ in range(2):                                            # a mission's people, and whoever they asked
        ids = [r for r in out]
        for i in range(0, len(ids), 300):
            part = ids[i:i + 300]
            for r in store.db.execute(f"SELECT id, parent_run FROM fabric_runs WHERE parent_run IN ({','.join('?' * len(part))})", part).fetchall():
                out.setdefault(r["id"], out[r["parent_run"]])
    return out


def _wrote(store, runs: dict, cid: str) -> list[tuple[str, dict | None, float]]:
    """(path, the mission or None for its chat, when) of every file these wrote, from the ledger."""
    from .chatmade import RAN
    out, ids = [], list(runs)
    q = "SELECT resource, run_id, ts FROM audit WHERE action='fs.write' AND resource LIKE 'fs:/%' AND " + RAN
    for i in range(0, len(ids), 300):
        part = ids[i:i + 300]
        out += [(r["resource"][3:], runs.get(r["run_id"]), r["ts"]) for r in store.db.execute(q + f" AND run_id IN ({','.join('?' * len(part))})", part).fetchall()]
    if cid:
        out += [(r["resource"][3:], None, r["ts"]) for r in store.db.execute(q + " AND conversation_id=?", (cid,)).fetchall()]
    return out


def _files(cfg: dict, store, g: dict, p: dict | None, runs: dict, roots: list, now: float) -> tuple[list[dict], list[dict]]:
    """(files, scripts): what is there now, each once, with which mission it came from."""
    from . import goals, outputs, scriptwords
    found: dict[str, dict] = {}
    at = Path(os.path.expanduser(str((cfg or {}).get("workspace") or "~"))) / "missions" / p["flow"] if p else None

    def add(path, step=None, chat=False, ts: float = 0.0, name: str = "", kind: str = ""):
        real = outputs.reachable(str(path), roots)
        if not real or any(x.startswith(".") or x in _NOT for x in (real.relative_to(at.resolve()).parts if at and at.resolve() in real.parents else (real.name,))):
            return
        key, old = str(real), found.get(str(real))
        if old:                                                   # the same file from two places: whichever knows whose it is
            old["step"] = old["step"] or step
            old["chat"] = old["chat"] or chat
            old["name"], old["kind"] = name or old["name"], kind or old["kind"]
            return
        ext = real.suffix.lstrip(".").lower()
        found[key] = {"path": key, "file": real.name, "name": name, "ext": ext, "kind": kind or _TYPE_OF.get(ext, "data"), "step": step, "chat": chat}
    if p:
        for s in pm.steps(store, p["id"], 200):                   # what each mission handed back, under the mission's own name
            if s["file"]:
                add(pm.file_of(cfg, s["file"]), s, name=s["title"], kind="report")
        study = pm.file_of(cfg, f"missions/{p['flow']}/00-what-is-known.md")
        if study:
            add(study, name="Everything it looked into", kind="study")
    for path, step, ts in _wrote(store, runs, g.get("conversation_id") or ""):
        add(path, step, chat=step is None)
    for it in goals.made(store, g):
        if it.get("kind") == "file":
            add(it["path"], chat=True)
    with contextlib.suppress(Exception):                          # a document, a deck, a sheet: kept with the chat it was asked in, or the run that made it
        from . import maker
        for conv, f in maker.kept_for(Path(store.path).parent, {g.get("conversation_id") or "", *(f"run:{r}" for r in runs)} - {""}):
            add(f, runs.get(conv[4:]) if conv.startswith("run:") else None, chat=not conv.startswith("run:"))
    if at and at.is_dir():
        n = 0
        for d, dirs, names in os.walk(at):
            dirs[:] = [x for x in dirs if not x.startswith(".") and x not in _NOT]
            for x in names:
                n += 1
                if n <= 600:
                    add(Path(d) / x)
    files, scripts = [], []
    for f in found.values():
        try:
            st = os.stat(f["path"])
        except OSError:
            continue
        s = f.pop("step")
        row = {**f, "name": f["name"] or f["file"], "size": st.st_size, "at": st.st_mtime, "ago": pm.ago_words(st.st_mtime, now),
               "from": s["title"] if s else "Its chat" if f["chat"] else "", "mission": s["id"] if s else ""}
        row.pop("chat")
        if scriptwords.is_script(f["path"]):
            about = ""
            with contextlib.suppress(OSError):
                if st.st_size < 200_000:
                    r = scriptwords.read(Path(f["path"]).read_text(encoding="utf-8", errors="replace"), f["path"])
                    about = r["about"] or "; ".join(r["steps"][:2])
            scripts.append({**row, "kind": "script", "about": about})
        else:
            files.append({**row, "group": _group(f["kind"]), "words": _WORDS.get(f["kind"], "A file")})
    files.sort(key=lambda x: (x["group"], -x["at"]))
    scripts.sort(key=lambda x: -x["at"])
    return files, scripts


def made_by(cfg: dict, store, p: dict, s: dict) -> list[dict]:
    """The files one mission left behind, what somebody opens first. For the goal's chat."""
    from . import goals, outputs
    out = []
    with contextlib.suppress(Exception):
        files, scripts = _files(cfg, store, {**(goals.get(store, p["goal_id"]) or {}), "conversation_id": ""}, p, runs_of(store, p), outputs.roots(cfg), time.time())
        out = [f for f in files + scripts if f["mission"] == s["id"] and f["kind"] != "study"]
    return out


def _findings(store, p: dict | None, now: float) -> list[dict]:
    """What it found out: what the thinking kept, then what each mission's result showed."""
    if not p:
        return []
    out = [{"text": x["text"], "from": x.get("from") or "", "hit": "", "mission": ""} for x in p["learned"]]
    seen = {x["text"].lower() for x in out}
    for s in pm.steps(store, p["id"], 60):
        w = (s["verdict"] or {}).get("words") or ""
        if s["state"] == "judged" and w and w.lower() not in seen:
            seen.add(w.lower())
            out.append({"text": pm.plain(w, 300), "from": s["title"], "hit": s["verdict"].get("hit") or "", "mission": s["id"]})
    return out[:MAX_ROWS]


def _remembered(store, g: dict, p: dict | None, runs: dict, now: float) -> list[dict]:
    """Memories written while working on it: matched to the ledger's rows of its missions and its chat, because a
    memory records its space and a company's space holds everybody's."""
    from .chatmade import RAN
    rows, ids = [], list(runs)
    q = "SELECT ts, run_id FROM audit WHERE action='memory.write' AND " + RAN
    for i in range(0, len(ids), 300):
        part = ids[i:i + 300]
        rows += [(r["ts"], runs.get(r["run_id"])) for r in store.db.execute(q + f" AND run_id IN ({','.join('?' * len(part))})", part).fetchall()]
    rows += [(r["ts"], {"title": "", "id": ""}) for r in store.db.execute("SELECT ts FROM audit WHERE action='memory.write' AND resource=?", ("memory:goal/" + g["id"],)).fetchall()]
    if g.get("conversation_id"):
        rows += [(r["ts"], None) for r in store.db.execute(q + " AND conversation_id=?", (g["conversation_id"],)).fetchall()]
    out, seen = [], set()
    for ts, s in sorted(rows, key=lambda x: -x[0]):
        for m in store.db.execute("SELECT id, content, created_at FROM memories WHERE created_at BETWEEN ? AND ? AND scope='user'", (ts - 1, ts + 6)).fetchall():
            if m["id"] not in seen:
                seen.add(m["id"])
                out.append({"id": m["id"], "text": pm.plain(m["content"], 300), "at": m["created_at"], "ago": pm.ago_words(m["created_at"], now),
                            "from": s["title"] if s else "Its chat", "mission": s["id"] if s else ""})
    return out[:MAX_ROWS]


def view(cfg: dict, store, g: dict, roots: list, belongs: dict | None = None, now: float | None = None) -> dict:
    """{files, built, findings, remembered, counts, looked, study}."""
    from . import goalwork
    now = time.time() if now is None else now
    p = goalwork.mission(store, g["id"]) or goalwork.last(store, g["id"])
    runs = runs_of(store, p)
    files, scripts = _files(cfg, store, g, p, runs, [Path(r).resolve() for r in roots], now)
    n = store.db.execute("SELECT COUNT(*) c FROM pursuit_study WHERE pid=? AND state='done'", (p["id"],)).fetchone()["c"] if p else 0
    b = belongs or {}
    things = sum(len(b.get(k) or []) for k in ("projects", "apps", "missions", "schedules"))
    finds, mem = _findings(store, p, now), _remembered(store, g, p, runs, now)
    kept = {x["text"].lower() for x in mem}
    for x in finds:
        x["kept"] = any(k.startswith(x["text"].lower()) for k in kept)              # it is kept with where it came from after it
    return {"files": files[:MAX_FILES], "scripts": scripts[:MAX_ROWS], "findings": finds, "remembered": mem, "looked": n,
            "study": next((f["path"] for f in files if f["kind"] == "study"), ""),
            "counts": {"files": len(files), "built": len(scripts) + things, "findings": len(finds), "remembered": len(mem)}}


def keep(store, g: dict, text: str, now: float | None = None) -> str:
    """The person keeps one of its findings in memory, in the space the goal is worked on in. Only a finding: the
    words come from the goal, never from the caller."""
    from . import goalwork
    p = goalwork.mission(store, g["id"]) or goalwork.last(store, g["id"])
    x = next((x for x in _findings(store, p, now or time.time()) if x["text"] == text), None)
    if not x:
        raise pm.PursuitError("that finding is no longer there")
    space = (p or {}).get("space_id") or g.get("space_id") or ""
    return store.add_memory(x["text"] + (f" (from {x['from']})" if x["from"] else ""), scope="user", source="ui", space_id=space)


# ---- who is on it ----------------------------------------------------------------------------------

def people(cfg: dict, store, p: dict | None, now: float, lead: str = "Bento") -> list[dict]:
    """The lead first, then everyone on its missions: what each does this minute, or did last. Somebody on the team who
    hasn't been needed yet is there too, said as that."""
    if not p:
        return []
    from . import company, pursuitmind
    fl = store.get_flow(p["flow"]) or {}
    of = {}
    with contextlib.suppress(Exception):
        of = company.membership(company.cfg_for(cfg, p["flow"], p["space_id"]), store)["of"]
    rows: dict[str, dict] = {n: {"name": n, "missions": 0, "now": None, "last": None} for n in (r.get("subagent") or r.get("name") if isinstance(r, dict) else r for r in fl.get("roster") or []) if n and "@" not in n}
    for s in pm.steps(store, p["id"], 30)[::-1]:                  # oldest first, so the newest wins
        if not s["run_id"]:
            continue
        mine: dict[str, dict] = {}
        for x in pursuitmind.rows_of(store, s, now, 150):
            if x["who"] != "Bento":
                mine[x["who"]] = x
        for who, x in mine.items():
            r = rows.setdefault(who, {"name": who, "missions": 0, "now": None, "last": None})
            r["missions"] += 1
            did = {"what": x["what"], "detail": pm.plain(x["detail"], 120), "mission": s["title"], "id": s["id"], "at": x["at"], "when": x["when"], "asks": bool(x["asks"] and x["going"])}
            r["last"] = did
            if s["state"] == "doing":
                r["now"] = {**did, "since": s["started_at"]}
    out = []
    for r in rows.values():
        m = of.get(r["name"]) or {}
        sub = store.get_subagent(r["name"]) or {}
        out.append({**r, "department": m.get("dept") or "", "title": m.get("title") or "", "head": bool(m.get("head")), "does": pm.plain(sub.get("description") or "", 140)})
    out.sort(key=lambda r: (not r["now"], -((r["last"] or {}).get("at") or 0), r["name"]))
    busy = sum(1 for r in out if r["now"])
    return [{"name": lead, "lead": True, "department": "", "title": "Decides what comes next", "missions": len([s for s in pm.steps(store, p["id"], 200) if s["run_id"]]), "now": None, "last": None,
             "does": "", "busy": busy}] + out


# ---- in words --------------------------------------------------------------------------------------

def text(v: dict, who: list[dict] | None = None, few: int = 6) -> str:
    """The same four groups for a terminal, a phone and the lead."""
    out = []
    for r in (who or [])[1:]:
        d = r["now"] or r["last"]
        out.append(f"  {r['name']}" + (f" ({r['department']})" if r["department"] else "") + ": " + (("now: " if r["now"] else "last: ") + d["what"] + (f", {d['detail']}" if d["detail"] else "") + f", for “{d['mission']}”" if d else "not needed yet"))
    if out:
        out.insert(0, "WHO IS ON IT")
    heads = {"files": "FILES", "built": "BUILT", "findings": "WHAT IT FOUND OUT", "remembered": "KEPT IN MEMORY"}
    for k in KINDS:
        rows = v["scripts"] if k == "built" else v[k]
        if not v["counts"][k]:
            continue
        out.append(f"{heads[k]} ({v['counts'][k]})")
        for x in rows[:few]:
            out.append("  - " + (f"{x['name']}: {x['path']}" if k == "files" else f"{x['file']}: {x['about'] or 'a script'}" if k == "built" else x["text"]) + (f" (from {x['from']})" if x.get("from") else ""))
        if len(rows) > few:
            out.append(f"  and {len(rows) - few} more")
    return "\n".join(out) or "Nothing has been made for it yet."
