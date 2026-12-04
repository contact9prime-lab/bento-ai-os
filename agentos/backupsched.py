"""Backups on a schedule, in a process of their own, kept by a rolling policy, and every one logged.

Asked for as "any backup taken by the machine should be logged; the backups should have a process of their
own to take it on a regular basis, and a rolling policy". Before this a backup happened only when somebody
pressed Download or typed `bento backup`, and only the page's left a ledger row.

- **Every backup is written down** by `backup.create` itself (`backup.note`, `backups.jsonl` in the home):
  when, why (download, terminal, scheduled, standby, cloud, setup), size, accounts, where it went. The page's
  Recent backups and `bento backup history` read that. A backup a person makes or the schedule makes is a
  `backup.create` ledger row too, and a pruned file a `backup.prune` row.
- **A process of its own.** The server checks once a minute (`due`) and, when one is due, starts
  `bento backup --scheduled` as a child at low priority: sealing a whole home is scrypt and AES over every
  file, and a turn must not wait behind it. The same command runs from cron or a systemd timer with the
  server down. One at a time (`LOCK`, an flock the child holds).
- **A rolling policy** (`prune`): the newest `last` copies, then one a day for `daily` days, one a week for
  `weekly` weeks and one a month for `monthly` months. Only files this schedule made and recorded are ever
  deleted, the newest is always kept, and each deletion is named.
- **The passphrase is in the machine's vault** (`backup.passphrase`), because nobody types it at 3 a.m. No
  route, verb or tool returns it. Without one the schedule is off with that sentence.
- **The folder is outside the home and the workspace**: a backup inside what it backs up grows by itself.

The machine's setting (`backups` in the machine config), admin only, never an agent's (not in
CONFIG_SAFE_KEYS). Kept free of HTTP and asyncio, so the CLI and the child run it with the server down.
"""
from __future__ import annotations

import contextlib
import json
import os
import time
from pathlib import Path

EVERY = {"6h": 6 * 3600, "12h": 12 * 3600, "daily": 86400, "weekly": 7 * 86400}
DEFAULT = {"on": False, "every": "daily", "at": "03:00", "day": 6, "folder": "", "workspace": True,
           "last": 3, "daily": 7, "weekly": 4, "monthly": 6, "passphrase": ""}
LIMITS = {"last": (1, 50), "daily": (0, 60), "weekly": (0, 52), "monthly": (0, 36)}
STATE = "backups-state.json"
LOCK = "backups.lock"
VAULT_NAME = "backup.passphrase"
WHY = "scheduled"


def _home() -> Path:
    from . import config as cfgmod
    return Path(cfgmod.AGENTOS_HOME)


def default_folder() -> str:
    return str(Path.home() / "Backups" / "Bento")


def policy(cfg: dict) -> dict:
    """The schedule as saved, read field by field: anything unknown or out of range takes the default."""
    raw = (cfg or {}).get("backups") or {}
    out = dict(DEFAULT)
    out["on"] = bool(raw.get("on"))
    if raw.get("every") in EVERY:
        out["every"] = raw["every"]
    at = str(raw.get("at") or "")
    try:
        h, m = at.split(":")
        if 0 <= int(h) < 24 and 0 <= int(m) < 60:
            out["at"] = f"{int(h):02d}:{int(m):02d}"
    except ValueError:
        pass
    with contextlib.suppress(TypeError, ValueError):
        if 0 <= int(raw.get("day")) <= 6:
            out["day"] = int(raw["day"])
    out["folder"] = str(raw.get("folder") or "")
    out["workspace"] = raw.get("workspace", True) is not False
    for k, (lo, hi) in LIMITS.items():
        with contextlib.suppress(TypeError, ValueError):
            if raw.get(k) is not None:
                out[k] = max(lo, min(hi, int(raw[k])))
    out["passphrase"] = str(raw.get("passphrase") or "")
    return out


def folder_refusal(folder: str, cfg: dict) -> str:
    """Why a backup can't go there, or ''. A folder inside the home or the workspace would hold
    every earlier backup in each new one."""
    if not folder:
        return ""
    p = Path(folder).expanduser()
    if not p.is_absolute():
        return "Give the whole path of the folder, starting with /."
    rp = p.resolve()
    ws = str(((cfg or {}).get("workspace")) or "")
    for inside, words in ((_home(), "Bento's own folder"), (Path(ws).expanduser() if ws else None, "your workspace")):
        if inside is None:
            continue
        with contextlib.suppress(OSError, ValueError):
            if rp == inside.resolve() or rp.is_relative_to(inside.resolve()):
                return f"That folder is inside {words}, which every backup holds, so each backup would carry the last."
    return ""


def where(cfg: dict) -> Path:
    return Path(policy(cfg)["folder"] or default_folder()).expanduser()


def read_state() -> dict:
    try:
        d = json.loads((_home() / STATE).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(d: dict) -> None:
    p = _home() / STATE
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, indent=1))
    os.replace(tmp, p)


def next_at(cfg: dict, now: float | None = None) -> float:
    """When the next scheduled backup is due: 0 when the schedule is off. A moment missed while the
    machine was off is due at once, once."""
    pol = policy(cfg)
    if not pol["on"]:
        return 0.0
    now = time.time() if now is None else now
    st = read_state()
    last = float(st.get("last_at") or 0)
    since = float(st.get("since") or 0)
    every = pol["every"]
    if every in ("6h", "12h"):
        return (last or since or now) + EVERY[every] if last else (since or now)
    h, m = (int(x) for x in pol["at"].split(":"))
    base = max(last, since) or now
    t = time.localtime(base)
    cand = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, h, m, 0, 0, 0, -1))
    step = 86400
    if every == "weekly":
        cand += ((pol["day"] - time.localtime(cand).tm_wday) % 7) * 86400
        step = 7 * 86400
    while cand <= base:
        cand += step
    return cand


def due(cfg: dict, now: float | None = None) -> bool:
    n = next_at(cfg, now)
    return bool(n) and n <= (time.time() if now is None else now)


def set_passphrase(pw: str) -> str:
    """Keep the schedule's passphrase in the machine's vault; returns the reference config holds."""
    from . import backup as bk, users as usersmod, vault
    bk.check_passphrase(pw)
    with usersmod.as_user(""):
        return vault.put(VAULT_NAME, pw)


def _passphrase(pol: dict) -> str:
    from . import users as usersmod, vault
    ref = pol.get("passphrase") or ""
    if not ref:
        return ""
    with usersmod.as_user(""):
        try:
            return vault.get(ref, "scheduled backup") or ""
        except Exception:  # noqa: BLE001
            return ""


def mine(folder: Path, home: Path | None = None) -> list[dict]:
    """The files this schedule made in that folder and recorded, newest first, that are still there."""
    from . import backup as bk
    seen, out = set(), []
    for e in bk.history(home, limit=5000):
        p = Path(e.get("path") or "")
        if e.get("why") != WHY or not e.get("ok") or p.parent != folder or str(p) in seen:
            continue
        seen.add(str(p))
        if p.is_file():
            out.append({"path": p, "at": float(e.get("at") or 0)})
    out.sort(key=lambda x: x["at"], reverse=True)
    return out


def keep_set(files: list[dict], pol: dict) -> set[str]:
    """Which of these (newest first) the rolling policy keeps: the newest `last`, then the newest of
    each of the last `daily` days, `weekly` weeks and `monthly` months that have one."""
    keep = {str(f["path"]) for f in files[:max(1, pol["last"])]}
    for n, fmt in ((pol["daily"], "%Y-%m-%d"), (pol["weekly"], "%G-W%V"), (pol["monthly"], "%Y-%m")):
        buckets: list[str] = []
        for f in files:
            b = time.strftime(fmt, time.localtime(f["at"]))
            if b in buckets:
                continue
            if len(buckets) >= n:
                break
            buckets.append(b)
            keep.add(str(f["path"]))
    return keep


def prune(folder: Path, pol: dict, home: Path | None = None) -> list[str]:
    """Delete what the policy doesn't keep, among this schedule's own files only. Returns their names."""
    files = mine(folder, home)
    keep = keep_set(files, pol)
    gone = []
    for f in files:
        if str(f["path"]) in keep:
            continue
        with contextlib.suppress(OSError):
            f["path"].unlink()
            gone.append(f["path"].name)
    return gone


def _ledger(action: str, reason: str, outcome: str = "ok", detail: str = "") -> None:
    from . import memory
    with contextlib.suppress(Exception):
        st = memory.Store(_home() / "agentos.db")
        st.audit_add(principal_kind="system", principal_id="backup-schedule", surface="task",
                     action=action, resource="machine", effect="allow", rule="schedule",
                     reason=reason[:500], outcome=outcome, detail=detail[:900])
        st.log("system", reason[:300])


def run(cfg: dict, *, version: str = "") -> dict:
    """One scheduled backup now, then the rolling policy. Holds the lock, so two never overlap.
    Returns {ok, path, size, pruned} or {ok: False, error}."""
    import fcntl
    from . import backup as bk
    pol = policy(cfg)
    home = _home()
    lock = open(home / LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        return {"ok": False, "error": "A scheduled backup is already running."}
    st = read_state()
    st.update(running=True, started_at=time.time())
    _write_state(st)
    try:
        folder = where(cfg)
        why = folder_refusal(str(folder), cfg)
        pw = _passphrase(pol)
        if why:
            raise bk.BackupError(why)
        if not pw:
            raise bk.BackupError("The schedule has no passphrase. Set one in Settings → System → Backup.")
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / (bk.default_name()[: -len(bk.SUFFIX)] + time.strftime("-%H%M%S") + bk.SUFFIX)
        m = bk.create(dest, pw, workspace=pol["workspace"], version=version, why=WHY)
        with contextlib.suppress(Exception):
            from . import offsite
            offsite.note_made(m["size"], str(m["path"]))
        gone = prune(folder, pol)
        _ledger("backup.create", f"scheduled backup made: {Path(m['path']).name}, {m['size']} bytes, "
                                 f"{m['files']} files", detail=str(m["path"]))
        if gone:
            _ledger("backup.prune", f"rolling policy removed {len(gone)} old backup(s) from {folder}",
                    detail=", ".join(gone))
        st.update(last_at=time.time(), last_ok=True, last_error="", last_path=str(m["path"]),
                  last_size=m["size"], last_pruned=gone)
        return {"ok": True, "path": m["path"], "size": m["size"], "pruned": gone}
    except Exception as e:  # noqa: BLE001
        err = str(e) or type(e).__name__
        st.update(last_at=time.time(), last_ok=False, last_error=err[:300])
        _ledger("backup.create", f"scheduled backup failed: {err[:200]}", outcome="error", detail=err)
        return {"ok": False, "error": err}
    finally:
        st["running"] = False
        _write_state(st)
        with contextlib.suppress(OSError):
            fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def save(cfg: dict, patch: dict) -> dict:
    """Write a patch onto the machine's `backups` (the caller saves the config). Returns the policy,
    or raises ValueError with the sentence. Turning it on needs a passphrase and a folder that works."""
    cur = dict((cfg or {}).get("backups") or {})
    for k in ("on", "every", "at", "day", "folder", "workspace", *LIMITS):
        if k in patch:
            cur[k] = patch[k]
    if patch.get("passphrase_new"):
        cur["passphrase"] = set_passphrase(str(patch["passphrase_new"]))
    if cur.get("folder"):
        cur["folder"] = str(Path(str(cur["folder"])).expanduser())
    trial = {**(cfg or {}), "backups": cur}
    why = folder_refusal(str(where(trial)), trial)
    if why:
        raise ValueError(why)
    pol = policy(trial)
    if pol["on"] and not pol["passphrase"]:
        raise ValueError("Choose the passphrase scheduled backups are sealed with first.")
    was_on = policy(cfg)["on"]
    cfg["backups"] = cur
    if pol["on"] and not was_on:
        st = read_state()
        st["since"] = time.time()
        _write_state(st)
    return policy(cfg)


def view(cfg: dict) -> dict:
    """What the page and `bento backup schedule` show. Never the passphrase."""
    from . import backup as bk
    pol = policy(cfg)
    st = read_state()
    return {"policy": {k: v for k, v in pol.items() if k != "passphrase"},
            "has_passphrase": bool(pol["passphrase"]), "folder": str(where(cfg)),
            "default_folder": default_folder(), "next_at": next_at(cfg), "state": st,
            "kept": [{"name": f["path"].name, "at": f["at"]} for f in mine(where(cfg))],
            "history": bk.history(limit=30), "every": list(EVERY)}
