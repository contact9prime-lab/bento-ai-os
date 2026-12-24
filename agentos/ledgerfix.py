"""When the ledger's check fails: say what changed, and put it back where that can be proved.

Asked for as "the ledger needs to tell more what has been changed and an option to restore". The check
(`memory.verify_chain`) said "row was altered after it was recorded at row 1" and nothing else. On the
machine that reported it, nothing had been altered: the database had been started again a day after its
key was made, so the key's record still described the old ledger (303 rows) while the new one (11 rows,
every one intact under the key) was walked by the old ledger's rules.

Two kinds of break, and two ways back:

- **Started again** (`kind: "restarted"`): row 1 is signed with this key, so it was written after the key
  existed, and the key's record names an older ledger that is gone. Nothing in the new rows changed. The
  way back is a record that the new ledger starts at row 1 (`ledger.restart.json`, signed with the key,
  tracked by the watcher). The key file itself is never rewritten: it is one of the watcher's fixed files.
- **A row changed** (`kind: "altered"`): the hash proves it changed and can't say what it said. A copy
  can: a snapshot or a restore's aside whose row at that place is signed with this key and fits between
  the rows around it. Then the page shows each field as it reads now and as it was recorded, and Restore
  writes the recorded values back. The values replaced are kept in `ledger-restored/` first.

A deleted row or a lost key has no way back here, and `diagnose` says so in words.

Only a person does any of it: an admin, on the page, the terminal or `bento ledger`, never an agent tool.
Every repair is a `ledger.repair` row in the ledger it repaired. Kept free of HTTP and asyncio.
"""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

from . import constcmp

RESTART_NAME = "ledger.restart.json"
RESTORED_DIR = "ledger-restored"
HASHED = ("seq", "ts", "uid", "principal_kind", "principal_id", "surface", "space_id",
          "conversation_id", "run_id", "action", "resource", "effect", "rule", "risk", "reason")
OUTCOME = ("outcome", "detail", "duration_ms")
WORDS = {"ts": "when", "uid": "account", "principal_kind": "who (kind)", "principal_id": "who",
         "surface": "way in", "space_id": "space", "conversation_id": "chat", "run_id": "run",
         "action": "action", "resource": "on", "effect": "decision", "rule": "rule",
         "risk": "risk", "reason": "reason", "outcome": "what happened", "detail": "detail",
         "duration_ms": "took (ms)"}


def restart_file(db_path) -> Path:
    p = Path(db_path)
    return p.parent / (RESTART_NAME if p.stem == "agentos" else f"ledger-{p.stem}.restart.json")


def _mac(key: bytes, rec: dict) -> str:
    body = json.dumps({k: v for k, v in rec.items() if k != "mac"}, sort_keys=True, separators=(",", ":"))
    return hmac.new(key, ("restart:" + body).encode(), hashlib.sha256).hexdigest()


def read_restart(db_path, led: dict) -> dict | None:
    """The record that this ledger was started again, when it is signed with this key and names the
    ledger the key's record describes. Anything else is no record at all."""
    try:
        rec = json.loads(restart_file(db_path).read_text())
    except (OSError, ValueError):
        return None
    key = (led or {}).get("k")
    if not key or not isinstance(rec, dict) or not constcmp.same(_mac(key, rec), str(rec.get("mac") or "")):
        return None
    old = rec.get("replaced") or {}
    if int(old.get("boundary_seq") or 0) != int(led.get("boundary_seq") or 0) \
            or str(old.get("boundary_hash") or "") != str(led.get("boundary_hash") or ""):
        return None
    return rec


def fresh_start(db, key: bytes) -> dict | None:
    """Row 1 as the first row of a chain signed with this key, or None. A row signed with the key was
    written after the key existed, so a ledger that starts this way was started after it."""
    from . import memory
    r = db.execute("SELECT * FROM audit WHERE seq=1").fetchone()
    if not r or (r["prev_hash"] or "") != "" or not key:
        return None
    if not constcmp.same(memory.ledger_mac(key, "", memory._old_fields(r)), r["row_hash"] or ""):
        return None
    return {"first_hash": r["row_hash"] or "", "first_ts": float(r["ts"] or 0)}


def _when(ts) -> str:
    try:
        return datetime.datetime.fromtimestamp(float(ts)).strftime("%b %-d %Y, %H:%M")
    except (TypeError, ValueError, OSError):
        return ""


def row_words(r) -> dict:
    """One row as a person reads it: when, who, what, on what, and how it ended."""
    if r is None:
        return {}
    who = r["principal_id"] or ("your agent" if r["principal_kind"] == "user" else r["principal_kind"] or "")
    return {"seq": r["seq"], "when": _when(r["ts"]), "who": who, "kind": r["principal_kind"] or "",
            "action": r["action"] or "", "resource": r["resource"] or "", "effect": r["effect"] or "",
            "rule": r["rule"] or "", "outcome": r["outcome"] or "", "detail": (r["detail"] or "")[:300]}


def _copies(db_path) -> list[Path]:
    """Other copies of this database the OS itself made: snapshots and a restore's asides."""
    home, name = Path(db_path).parent, Path(db_path).name
    found = sorted(home.glob(f"snapshots/*/{name}"), reverse=True)
    found += sorted(home.glob(f".before-restore-*/{name}"), reverse=True)
    return [p for p in found if p.resolve() != Path(db_path).resolve()]


def _read_row(path: Path, seq: int, db_path):
    """Row `seq` of a copy. A snapshot is a file copy, still locked with the home it came from, so
    its own folder's key is tried first and then this database's home's."""
    from . import dbcrypt
    keys = [""]
    try:
        keys.append(dbcrypt.key_hex(create=False, home=dbcrypt.home_of(db_path)) or "")
    except Exception:  # noqa: BLE001
        pass
    for k in dict.fromkeys(keys):
        try:
            con = dbcrypt.connect(f"file:{path}?mode=ro", uri=True, timeout=5, key=k)
        except dbcrypt.Error:
            continue
        try:
            con.row_factory = dbcrypt.Row
            return con.execute("SELECT * FROM audit WHERE seq=?", (seq,)).fetchone()
        except dbcrypt.Error:
            continue
        finally:
            con.close()
    return None


def _original(db, db_path, key: bytes, seq: int) -> dict | None:
    """The row at `seq` as a copy recorded it, when that copy's row is signed with this key and fits
    between the rows around it here. Only then is it provably the row that was written."""
    from . import dbcrypt, memory
    prev = db.execute("SELECT row_hash FROM audit WHERE seq=?", (seq - 1,)).fetchone() if seq > 1 else None
    prev_hash = (prev["row_hash"] or "") if prev else ""
    nxt = db.execute("SELECT prev_hash FROM audit WHERE seq=?", (seq + 1,)).fetchone()
    for path in _copies(db_path):
        r = _read_row(path, seq, db_path)
        if not r or (r["prev_hash"] or "") != prev_hash:
            continue
        if not constcmp.same(memory.ledger_mac(key, prev_hash, memory._old_fields(r)), r["row_hash"] or ""):
            continue
        if nxt and (nxt["prev_hash"] or "") != (r["row_hash"] or ""):
            continue
        out_ok = constcmp.same(memory.outcome_mac(key, r["row_hash"] or "", r["outcome"] or "",
                                                  r["detail"] or "", int(r["duration_ms"] or 0)),
                               r["out_mac"] or "")
        return {"copy": str(path), "row": dict(r), "outcome_ok": out_ok}
    return None


def diagnose(db, db_path) -> dict:
    """The check, and what it means: which kind of break, the row as it reads now, what it said when
    a copy proves it, and which repair (if any) can put it back."""
    from . import memory
    v = memory.verify_chain(db, db_path)
    out = {"check": v, "ok": bool(v.get("ok")), "repair": "", "why_not": ""}
    if v.get("ok"):
        out["words"] = f"Intact: {v.get('checked', 0)} rows, each chained to the one before."
        if v.get("note"):
            out["words"] += " " + v["note"]
        return out
    seq = int(v.get("at_seq") or 0)
    now = db.execute("SELECT * FROM audit WHERE seq=?", (seq,)).fetchone() if seq else None
    out["row"] = row_words(now)
    led = memory.load_ledger_key(db_path) or {}
    key = led.get("k") or b""
    if v.get("kind") == "restarted":
        head = db.execute("SELECT count(*) n FROM audit WHERE seq>0").fetchone()["n"]
        out.update(kind="restarted", repair="restart",
                   words=(f"Nothing here was changed. This ledger was started again on {_when(v.get('since'))}, "
                          f"after its key was made, and the key's record still describes the ledger before it "
                          f"({v.get('old_rows')} rows, which are not on this machine any more). All {head} rows "
                          f"since then check out under the key."),
                   fix_words=f"Check this ledger from its first row ({_when(v.get('since'))}) from now on. "
                             f"The record of the old ledger stays, and this choice is written in the ledger.")
        return out
    reason = str(v.get("reason") or "")
    if "altered" in reason and key and seq:
        orig = _original(db, db_path, key, seq)
        if orig:
            was = orig["row"]
            fields = list(HASHED) + (list(OUTCOME) if orig["outcome_ok"] else [])
            diff = [{"field": f, "label": WORDS.get(f, f), "now": now[f], "was": was[f]}
                    for f in fields if f != "seq" and str(now[f] if now[f] is not None else "")
                    != str(was[f] if was[f] is not None else "")]
            out.update(kind="altered", repair="row", changes=diff, source=orig["copy"],
                       was=row_words(_Row(was)),
                       words=f"Row {seq} was changed after it was recorded. A copy kept on this machine "
                             f"still has it as it was written, and that copy proves itself under the key.",
                       fix_words=f"Put row {seq} back as it was recorded. What it says now is kept in "
                                 f"{RESTORED_DIR}/ first.")
            return out
        out.update(kind="altered",
                   words=f"Row {seq} was changed after it was recorded. The chain proves it changed but can't "
                         f"say what it said, and no copy on this machine has it.",
                   why_not="Restore a backup from before the change (Settings → System → Backup) to get it back.")
        return out
    if "deleted" in reason or "gap" in reason or "missing" in reason or "anchor" in reason:
        out.update(kind="deleted", words=f"{reason[:1].upper()}{reason[1:]} (row {seq}).",
                   why_not="A deleted row can't be written back from here: its words are gone. "
                           "A backup from before it holds it.")
        return out
    out.update(kind="key" if "key" in reason else "other", words=reason[:1].upper() + reason[1:],
               why_not="This can't be repaired from here.")
    return out


class _Row(dict):
    def __getitem__(self, k):
        return self.get(k)


def repair(store, how: str, by: str = "a person") -> dict:
    """Put it back: `restart` records that the ledger starts at row 1; `row` writes a proven original
    back. Re-checks after, and writes a `ledger.repair` row. Refuses anything diagnose did not offer."""
    from . import integrity, memory
    db, path = store.db, Path(store.path)
    d = diagnose(db, path)
    if d["ok"]:
        return {"ok": True, "words": "Nothing to repair: the ledger is intact."}
    if how != d.get("repair"):
        return {"ok": False, "error": d.get("why_not") or "That repair doesn't fit this break."}
    led = memory.load_ledger_key(path) or {}
    key = led.get("k") or b""
    if how == "restart":
        first = fresh_start(db, key)
        rec = {"start_seq": 1, "first_hash": first["first_hash"], "first_ts": first["first_ts"],
               "replaced": {"boundary_seq": int(led.get("boundary_seq") or 0),
                            "boundary_hash": str(led.get("boundary_hash") or "")},
               "at": time.time(), "by": by}
        rec["mac"] = _mac(key, rec)
        f = restart_file(path)
        tmp = f.with_name(f.name + f".{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(json.dumps(rec, indent=1))
        os.replace(tmp, f)
        integrity.noted(f)
        detail = f"the ledger is checked from row 1; the old ledger had {rec['replaced']['boundary_seq']} rows"
    else:
        seq = int(d["check"]["at_seq"])
        orig = _original(db, path, key, seq)
        if not orig:
            return {"ok": False, "error": "The copy that proved the original is gone."}
        now = dict(db.execute("SELECT * FROM audit WHERE seq=?", (seq,)).fetchone())
        keep = path.parent / RESTORED_DIR
        keep.mkdir(mode=0o700, exist_ok=True)
        out = keep / f"row-{seq}-{int(time.time())}.json"
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(json.dumps({"seq": seq, "as_it_read": now, "put_back_from": orig["copy"],
                                 "at": time.time(), "by": by}, indent=1, default=str))
        cols = [c for c in HASHED if c != "seq"] + ["row_hash"]
        if orig["outcome_ok"]:
            cols += list(OUTCOME) + ["out_mac"]
        was = orig["row"]
        db.execute(f"UPDATE audit SET {', '.join(c + '=?' for c in cols)} WHERE seq=?",
                   (*[was[c] for c in cols], seq))
        db.commit()
        detail = f"row {seq} put back from {Path(orig['copy']).parent.name}"
    after = memory.verify_chain(db, path)
    store.audit_add(principal_kind="user", surface="gui", action="ledger.repair",
                    resource=f"ledger:{how}", effect="allow", rule="person",
                    reason=f"by {by}: {detail}", outcome="ok" if after.get("ok") else "partial",
                    detail="" if after.get("ok") else str(after.get("reason") or ""))
    left = diagnose(db, path)
    return {"ok": bool(left["ok"]), "did": detail, "now": left}


def moved_to_account(db, db_path, accounts) -> str:
    """The machine's ledger says its newest rows are gone, and they are in an account's ledger: the
    first account took the database over and, before 0.114, left this marker behind. Only that exact
    row, with that exact hash, in an account of this machine proves it; then the marker is dropped and
    written again at the next row. '' when that isn't what happened, and the alarm stands."""
    from . import dbcrypt
    from .memory import forget_ledger_anchor, read_anchor, verify_chain
    got = verify_chain(db, db_path)
    a = read_anchor(db_path) or {}
    if got.get("ok") or got.get("reason") != "the newest rows were deleted" or not a.get("hash"):
        return ""
    for uid, path in accounts:
        if not Path(path).exists():
            continue
        try:
            other = dbcrypt.connect(str(path))
            other.row_factory = dbcrypt.Row
            row = other.execute("SELECT row_hash FROM audit WHERE seq=?", (int(a.get("seq") or 0),)).fetchone()
            whole = bool(row) and verify_chain(other, path).get("ok")
            other.close()
        except Exception:                                            # noqa: BLE001
            continue
        if whole and constcmp.same(str(row["row_hash"] or ""), str(a["hash"])):
            forget_ledger_anchor(db_path)
            return uid
    return ""
