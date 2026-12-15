"""An app's own database: a SQLite file of its own, away from Bento's.

Asked for as "if an app needs to query or save, or start a database table, it should be in
the app's permissions … a safe space of the application, away from Bento's own database …
an app from the registry gets a separate space, sandboxed, so only that app can use it".

The shape, and why:

- **Declared in the source, shown before it exists.** An app declares its tables in one
  JSON block (`<script type="application/json" id="bento-db">`). `declared()` reads it field
  by field into a closed set (names, six column types, caps); what it drops is named. The
  manifest carries it, the consent screen lists every table and column, and the file is made
  only when a person approves (`ensure`). A registry package gets the same: re-read from its
  html on this machine, never from what its manifest says.
- **Its own file.** `<account home>/appdb/<app id>/app.db`, encrypted with the machine's key
  like every Bento database. Nothing of Bento's is in it and it is never ATTACHed to Bento's.
- **Only that app, and only rows.** The app runs SQL through two doors (`query` reads,
  `run` writes) under an authorizer that allows reading and writing the declared tables and
  nothing else: no schema change at run time (the schema changes only by a new approval,
  and only by adding), no ATTACH, no PRAGMA, no transaction held across calls, no extension.
  One statement a call, a time limit, a size limit, a row limit.

No HTTP and no asyncio here, so `bento studio db` reads the same files with the server down.
"""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from . import dbcrypt

FOLDER = "appdb"
FILE = "app.db"
TYPES = {"text": "TEXT", "integer": "INTEGER", "real": "REAL",
         "boolean": "INTEGER", "date": "TEXT", "json": "TEXT"}
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
MAX_TABLES = 20
MAX_COLUMNS = 40
MAX_BYTES = 50 * 1024 * 1024        # what one app's database may hold
MAX_ROWS = 1000                     # rows one query hands back
MAX_SQL = 20_000
MAX_PARAMS = 200
MAX_PARAM = 100_000                 # characters in one text parameter
TIME_S = 3.0                        # how long one statement may run
_BLOCK = re.compile(r"<script\b[^>]*\bid\s*=\s*['\"]bento-db['\"][^>]*>(.*?)</script\s*>",
                    re.S | re.I)
_SCHEMA_TABLE = "_bento_schema"      # what was approved, kept in the app's own file
RESERVED = ("_bento", "sqlite_")
_AID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class DBError(Exception):
    """A refusal or a failure, said in a sentence the app (and its author) can act on."""


# ---- what the app declares ------------------------------------------------------------

def declared(html: str) -> tuple[dict, list[str]]:
    """({"tables": {name: {column: type}}}, what was dropped and why). Empty tables when the
    app declares no database. Read field by field: a name that isn't a plain lower-case word,
    a type off the list, `id` (every table has one) and anything past the caps are dropped
    and named, never guessed at."""
    m = _BLOCK.search(html or "")
    if not m:
        return {"tables": {}}, []
    try:
        raw = json.loads(m.group(1))
    except ValueError as e:
        return {"tables": {}}, [f"the bento-db block isn't JSON ({e.msg} at line {e.lineno})"]
    return clean(raw)


def clean(raw) -> tuple[dict, list[str]]:
    dropped: list[str] = []
    tables_in = raw.get("tables") if isinstance(raw, dict) else None
    if not isinstance(tables_in, dict):
        return {"tables": {}}, (["the bento-db block has no \"tables\""] if raw else [])
    tables: dict = {}
    for tname, cols in tables_in.items():
        if not isinstance(tname, str) or not NAME.fullmatch(tname) or tname.startswith(RESERVED):
            dropped.append(f"table '{str(tname)[:40]}': a name is a lower-case word (a-z, 0-9, _)")
            continue
        if len(tables) >= MAX_TABLES:
            dropped.append(f"table '{tname}': at most {MAX_TABLES} tables")
            continue
        if not isinstance(cols, dict):
            dropped.append(f"table '{tname}': its columns are an object of name: type")
            continue
        out: dict = {}
        for cname, ctype in cols.items():
            where = f"{tname}.{str(cname)[:40]}"
            if not isinstance(cname, str) or not NAME.fullmatch(cname):
                dropped.append(f"column '{where}': a name is a lower-case word (a-z, 0-9, _)")
            elif cname == "id":
                dropped.append(f"column '{where}': every table has an id already")
            elif not isinstance(ctype, str) or ctype.lower() not in TYPES:
                dropped.append(f"column '{where}': the type is one of {', '.join(TYPES)}")
            elif len(out) >= MAX_COLUMNS:
                dropped.append(f"column '{where}': at most {MAX_COLUMNS} columns a table")
            else:
                out[cname] = ctype.lower()
        tables[tname] = out
    return {"tables": tables}, dropped


def asks(html: str) -> set[str]:
    """What the database declaration asks for, as words `appsource.asks` can compare: a
    changed table or column puts the app's permissions back up for review."""
    schema, _ = declared(html)
    return {f"db:{t}.{c}:{ty}" for t, cols in schema["tables"].items() for c, ty in cols.items()} | \
        {f"db:{t}" for t in schema["tables"]}


def words(schema: dict) -> str:
    """The one line a consent screen, the CLI and the registry say about it."""
    t = sorted((schema or {}).get("tables") or {})
    if not t:
        return ""
    return ("keeps its own database, apart from Bento's, with "
            + ("table " if len(t) == 1 else "tables ") + ", ".join(t))


def permission(schema: dict) -> dict | None:
    """The manifest permission for it: required, because an app that declares tables
    can't work without them."""
    w = words(schema)
    if not w:
        return None
    return {"action": "app.db.*", "resource": "app:self/db", "reason": w, "required": True}


# ---- where it lives -------------------------------------------------------------------

def home_of_store(store) -> Path:
    """The account home a store belongs to: the folder its database file is in."""
    return Path(store.path).parent


def path(home, aid: str) -> Path:
    if not _AID.fullmatch(str(aid or "")):
        raise DBError("that isn't an app id")
    return Path(home) / FOLDER / aid / FILE


def exists(home, aid: str) -> bool:
    try:
        return path(home, aid).is_file()
    except DBError:
        return False


def _open(home, aid: str, create: bool = False):
    p = path(home, aid)
    if not p.is_file() and not create:
        raise DBError("this app's database isn't set up yet: approve its permissions "
                      "(App Studio → Permissions, or the install screen)")
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # The key is the MACHINE home's, named outright: dbcrypt.home_of would take the app's own
    # folder for a home and make a key there.
    machine = dbcrypt.home_of(Path(home) / "agentos.db")
    fresh = not p.is_file()
    plain = dbcrypt.is_plain(p) is True or not dbcrypt.AVAILABLE
    key = "" if plain else dbcrypt.key_hex(create=fresh, home=machine)
    con = dbcrypt.connect(str(p), plain=True) if plain or not key else dbcrypt.connect(str(p), key=key)
    con.execute("PRAGMA busy_timeout = 2000")
    page = con.execute("PRAGMA page_size").fetchone()[0] or 4096
    con.execute(f"PRAGMA max_page_count = {max(16, MAX_BYTES // int(page))}")
    try:
        p.chmod(0o600)
    except OSError:
        pass
    return con


def applied(home, aid: str) -> dict:
    """The schema the person approved, read from the app's own file; empty with none."""
    if not exists(home, aid):
        return {"tables": {}}
    con = _open(home, aid)
    try:
        row = con.execute(f"SELECT json FROM {_SCHEMA_TABLE} LIMIT 1").fetchone()
        return json.loads(row[0]) if row else {"tables": {}}
    except (dbcrypt.Error, ValueError, TypeError):
        return {"tables": {}}
    finally:
        con.close()


def ensure(home, aid: str, schema: dict) -> dict:
    """Make the database the approved schema asks for, by ADDING only: a new table, a new
    column. Nothing is dropped or changed, so a re-approval never loses an app's rows; a
    column whose type changed keeps its old type and is said. Returns what it did."""
    schema, dropped = clean(schema)
    if not schema["tables"]:
        return {"made": [], "added": [], "kept": [], "dropped": dropped}
    con = _open(home, aid, create=True)
    made, added, kept = [], [], []
    try:
        con.execute(f"CREATE TABLE IF NOT EXISTS {_SCHEMA_TABLE} (json TEXT)")
        old = {"tables": {}}
        row = con.execute(f"SELECT json FROM {_SCHEMA_TABLE} LIMIT 1").fetchone()
        if row:
            try:
                old = json.loads(row[0])
            except ValueError:
                pass
        for t, cols in schema["tables"].items():
            have = {r[1]: r[2] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()}
            if not have:
                body = ", ".join(['"id" INTEGER PRIMARY KEY AUTOINCREMENT']
                                 + [f'"{c}" {TYPES[ty]}' for c, ty in cols.items()])
                con.execute(f'CREATE TABLE "{t}" ({body})')
                made.append(t)
                continue
            for c, ty in cols.items():
                if c not in have:
                    con.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}" {TYPES[ty]}')
                    added.append(f"{t}.{c}")
                elif have[c].upper() != TYPES[ty]:
                    kept.append(f"{t}.{c} stays {have[c].lower()}")
        # what is recorded is everything there now: the old schema plus this one
        merged = {"tables": {**(old.get("tables") or {})}}
        for t, cols in schema["tables"].items():
            merged["tables"][t] = {**(merged["tables"].get(t) or {}), **cols}
        con.execute(f"DELETE FROM {_SCHEMA_TABLE}")
        con.execute(f"INSERT INTO {_SCHEMA_TABLE} (json) VALUES (?)", (json.dumps(merged),))
        con.commit()
    finally:
        con.close()
    return {"made": made, "added": added, "kept": kept, "dropped": dropped}


def drop(home, aid: str) -> bool:
    """Remove an app's database with the app. True when there was one."""
    try:
        folder = path(home, aid).parent
    except DBError:
        return False
    if not folder.exists():
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return True


# ---- the app's two doors --------------------------------------------------------------

_READ = {21: "select", 33: "recursive"}     # SQLITE_SELECT, SQLITE_RECURSIVE
_ON_TABLE = {20: "read", 18: "insert", 23: "update", 9: "delete"}
_NO_FUNCTIONS = {"load_extension", "fts3_tokenizer", "readfile", "writefile", "edit",
                 "sqlite_dbpage", "zipfile"}


def _authorizer(tables: set[str], write: bool, real: set[str] = frozenset()):
    deny, ok = dbcrypt.sql.SQLITE_DENY, dbcrypt.sql.SQLITE_OK
    said: list[str] = []

    def check(code, a1, a2, dbname, trigger):
        if trigger:
            # inside a trigger, which only Bento makes (the app can't create one): the standby
            # journal's (standbysync.py), recording a row the app just changed
            return ok
        if dbname not in (None, "main"):
            said.append("only this app's own database")
            return deny
        if code in _READ:
            return ok
        if code == 31:                       # SQLITE_FUNCTION: a2 is its name
            if (a2 or "").lower() in _NO_FUNCTIONS:
                said.append(f"{a2}() isn't available")
                return deny
            return ok
        kind = _ON_TABLE.get(code)
        if kind:
            t = (a1 or "")
            if kind == "read" and t not in real and not t.startswith(RESERVED):
                return ok                    # a WITH name or a subquery's: SQLite has no table by it
            if t not in tables and kind != "read" and t.startswith("sqlite_"):
                said.append("an app's database changes only by a new approval of its tables")
                return deny
            if t not in tables:
                said.append(f"there is no table '{t}' in this app's database" if not t.startswith(RESERVED)
                            else f"'{t}' isn't the app's")
                return deny
            if kind != "read" and not write:
                said.append("query() only reads: use run() to change rows")
                return deny
            return ok
        said.append("an app's database changes only by a new approval of its tables"
                    if code in (2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17, 26, 27, 29, 30)
                    else "that isn't something an app's database does")
        return deny
    return check, said


def _params(params) -> list:
    if params is None:
        return []
    if not isinstance(params, (list, tuple)):
        raise DBError("params is a list, one value for each ?")
    if len(params) > MAX_PARAMS:
        raise DBError(f"at most {MAX_PARAMS} params")
    out = []
    for v in params:
        if isinstance(v, bool):
            out.append(int(v))
        elif v is None or isinstance(v, (int, float)):
            out.append(v)
        elif isinstance(v, str):
            if len(v) > MAX_PARAM:
                raise DBError(f"a text value is at most {MAX_PARAM:,} characters")
            out.append(v)
        elif isinstance(v, (dict, list)):
            out.append(json.dumps(v))        # a json column takes the object
        else:
            raise DBError("a value is text, a number, true/false, null, or an object for a json column")
    return out


def _sentence(e: Exception, said: list[str]) -> str:
    msg = str(e)
    if said:
        return said[0]           # the first refusal is the one about what was asked
    if "interrupted" in msg:
        return f"that took longer than {TIME_S:g} seconds and was stopped"
    if "full" in msg:
        return f"this app's database is full ({MAX_BYTES // (1024 * 1024)} MB)"
    if "one statement" in msg:
        return "one statement at a time"
    return msg[:300] or "the database refused that"


def _run(home, aid: str, sql: str, params, write: bool) -> dict:
    if not isinstance(sql, str) or not sql.strip():
        raise DBError("give it some SQL")
    if len(sql) > MAX_SQL:
        raise DBError(f"SQL is at most {MAX_SQL:,} characters")
    args = _params(params)
    con = _open(home, aid)
    # autocommit: the module's implicit BEGIN is a transaction statement, which the authorizer
    # refuses (an app never holds a transaction across calls), so each statement commits itself
    con.isolation_level = None
    try:
        try:
            row = con.execute(f"SELECT json FROM {_SCHEMA_TABLE} LIMIT 1").fetchone()
            tables = set(((json.loads(row[0]) if row else {}).get("tables") or {}).keys())
        except (dbcrypt.Error, ValueError):
            tables = set()
        real = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        check, said = _authorizer(tables, write, real)
        con.set_authorizer(check)
        start = time.monotonic()
        con.set_progress_handler(lambda: 1 if time.monotonic() - start > TIME_S else 0, 2000)
        try:
            cur = con.execute(sql, args)
            if write:
                got = cur.fetchmany(MAX_ROWS) if cur.description else []
                cols = [d[0] for d in cur.description or []]
                return {"changes": max(0, con.total_changes), "id": cur.lastrowid or None,
                        "rows": [_row(cols, r) for r in got]}
            cols = [d[0] for d in cur.description or []]
            got = cur.fetchmany(MAX_ROWS + 1)
            return {"rows": [_row(cols, r) for r in got[:MAX_ROWS]], "more": len(got) > MAX_ROWS}
        except (dbcrypt.Error, dbcrypt.sql.Warning) as e:
            raise DBError(_sentence(e, said)) from None
    finally:
        con.close()


def _row(cols, r) -> dict:
    return {c: (v.hex() if isinstance(v, (bytes, bytearray, memoryview)) else v) for c, v in zip(cols, r)}


def query(home, aid: str, sql: str, params=None) -> dict:
    """Read rows from the app's own tables: {rows: [...], more}."""
    return _run(home, aid, sql, params, write=False)


def run(home, aid: str, sql: str, params=None) -> dict:
    """Insert, change or delete rows in the app's own tables: {changes, id, rows (RETURNING)}."""
    return _run(home, aid, sql, params, write=True)


def info(home, aid: str) -> dict:
    """What a person may see of it without reading the rows: the tables, their columns, how
    many rows each holds and the file's size."""
    out = {"exists": exists(home, aid), "tables": {}, "rows": {}, "bytes": 0}
    if not out["exists"]:
        return out
    p = path(home, aid)
    out["bytes"] = sum(f.stat().st_size for f in p.parent.iterdir() if f.is_file())
    out["tables"] = applied(home, aid).get("tables") or {}
    con = _open(home, aid)
    try:
        for t in out["tables"]:
            try:
                out["rows"][t] = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            except dbcrypt.Error:
                out["rows"][t] = None
    finally:
        con.close()
    return out
