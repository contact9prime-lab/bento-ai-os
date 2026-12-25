"""Scripts your agents keep: code saved once, under a heading, run again with other inputs.

Asked for as "agents are running the python code directly and asking the users to accept again and
again … parameterize, put them in the file and store them under proper head and know what script is
where in the memory and take approval from the user on the script unless the script is changed".
Every `run_python` was a new piece of code, so every one was a new question, and on a machine whose
sandbox can't start nothing could even be remembered. Here the code is a file, its values are inputs,
and the person's yes is for the file.

Six rules:
- **The approval is for the exact bytes** (`sha`), a `script.run` grant on `script:<name>@<sha>`. The
  loop reads the file when it asks the gate and the tool runs only bytes with that hash, so a script
  changed by anybody, in any way, isn't the one that was approved and is asked about again.
- **Inputs are data.** They are declared, typed, and handed over as `--name value`. The run is isolated
  (`python -I`), so a file lying beside the script can't change what it does.
- **A script that deletes, installs, runs other programs or touches keys is approved for the inputs on
  the card** (`BOUND`): with those, another value can be another act.
- **The approval is the script's**, for your agent, your specialists and your missions alike. It is an
  ordinary grant, so Permissions lists it and can take it back. No agent tool approves one.
- **Same code, other values, is sent back to be saved** (`shape`) before a person is asked a second time.
- The library is a folder of real files, `<workspace>/scripts/<heading>/<name>.py`; the table only knows
  what each is for and where it is, and every agent hears it (`note`).

No HTTP and no asyncio: `bento scripts` works with the server down.
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import os
import re
import shlex
import time
from pathlib import Path

ACTION = "script.run"
FOLDER = "scripts"
NAME_MAX, HEAD_MAX, ABOUT_MAX, CODE_MAX = 60, 40, 200, 100_000
INPUTS_MAX, VALUE_MAX = 12, 4000
KINDS = ("text", "number", "whole number", "yes or no", "file")
# With these, a value can be a different act: what a yes covers is the script AND the inputs on the card
BOUND = ("deletes files", "installs software", "needs administrator rights", "runs other programs",
         "touches passwords, keys or tokens", "reaches Bento's own data")
NOTE_MAX = 1400
SHAPE_S = 7 * 86400
_FLAG = re.compile(r"^[a-z][a-z0-9_]{0,30}$")


# ---- names and files --------------------------------------------------------------------------------
def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:NAME_MAX].strip("-")


def heading(text: str) -> str:
    t = " ".join(re.sub(r"[^\w &+'.-]+", " ", str(text or "")).split()).strip(" .-")[:HEAD_MAX].strip()
    return (t[:1].upper() + t[1:]) if t else "General"


def root(cfg: dict) -> Path:
    return Path(os.path.expanduser((cfg or {}).get("workspace") or "~")) / FOLDER


def path_of(cfg: dict, row: dict) -> Path:
    return root(cfg) / (slug(row["heading"]) or "general") / f"{row['name']}.py"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(cfg: dict, row: dict) -> bytes | None:
    """The script's bytes as they are now: a regular file where it belongs, reached through no link."""
    p = path_of(cfg, row)
    try:
        top = os.path.realpath(root(cfg))
        if os.path.realpath(p) != os.path.join(top, *p.parts[-2:]) or p.is_symlink() or not p.is_file() \
                or p.stat().st_size > CODE_MAX:
            return None
        return p.read_bytes()
    except OSError:
        return None


# ---- what is kept -----------------------------------------------------------------------------------
def rows(store) -> list[dict]:
    out = [dict(r) for r in store.db.execute("SELECT * FROM scripts ORDER BY heading COLLATE NOCASE, name")]
    for r in out:
        try:
            r["inputs"] = clean_inputs(json.loads(r.get("inputs") or "[]"))[0]
        except ValueError:
            r["inputs"] = []
    return out


def get(store, name: str) -> dict | None:
    n = slug(re.sub(r"\.py$", "", str(name or "").strip().rsplit("/", 1)[-1]))
    return next((r for r in rows(store) if r["name"] == n), None) if n else None


def clean_inputs(raw) -> tuple[list[dict], list[str]]:
    """Declared inputs, field by field, and what was left out and why."""
    out, left = [], []
    for x in (raw if isinstance(raw, list) else [])[:INPUTS_MAX]:
        x = {"name": x} if isinstance(x, str) else x
        if not isinstance(x, dict):
            continue
        n = re.sub(r"[^a-z0-9]+", "_", str(x.get("name") or "").lower().lstrip("-")).strip("_")
        if not _FLAG.match(n) or any(o["name"] == n for o in out):
            left.append(str(x.get("name") or "an input with no name")[:40])
            continue
        kind = str(x.get("kind") or x.get("type") or "text").lower()
        kind = {"str": "text", "string": "text", "float": "number", "int": "whole number", "integer": "whole number",
                "bool": "yes or no", "boolean": "yes or no", "path": "file"}.get(kind, kind)
        o = {"name": n, "about": " ".join(str(x.get("about") or x.get("description") or "").split())[:120],
             "kind": kind if kind in KINDS else "text"}
        if x.get("default") not in (None, ""):
            o["default"] = str(x["default"])[:200]
        out.append(o)
    return out, left


def check_code(code: str, inputs: list[dict]) -> str:
    """Why this can't be kept ('' when it can), in a sentence the agent can act on."""
    if not (code or "").strip():
        return "there is no code to save"
    if len(code.encode()) > CODE_MAX:
        return f"it is over {CODE_MAX // 1000} KB; split it"
    try:
        ast.parse(code)
    except (SyntaxError, ValueError) as e:
        return f"it doesn't parse as Python: {e}"
    from .agentbundle import leak_scan
    keys = leak_scan(code)
    if keys:
        return (f"line {keys[0]['line']} has {keys[0]['looks_like']} written in it. A script is kept as a plain file, so read the key where it is "
                "used from the vault or a connected service, and leave it out of the code")
    missing = [i["name"] for i in inputs if not re.search(r"['\"]--" + i["name"].replace("_", "[-_]") + r"['\"]", code)]
    if missing:
        return ("it never reads " + ", ".join("--" + m for m in missing) + ". Inputs arrive on the command line: read "
                "them with argparse, e.g. p.add_argument('--" + missing[0] + "')")
    return ""


def save(cfg: dict, store, name: str, head: str, code: str, about: str = "", inputs=None, by: str = "",
         conversation_id: str = "", space_id: str = "", tainted: bool = False) -> dict:
    """Keep a script, or change one. {ok, row, new, changed, said}."""
    n = slug(name)
    if not n:
        return {"ok": False, "error": "give it a short name that says what it does, e.g. price-history"}
    ins, left = clean_inputs(inputs)
    code = code.replace("\r\n", "\n")
    why = check_code(code, ins)
    if why:
        return {"ok": False, "error": why}
    old = get(store, n)
    # a heading that is there already, however it was typed, so one subject keeps one place
    want = heading(head or (old or {}).get("heading") or "")
    h = next((r["heading"] for r in rows(store) if slug(r["heading"]) == slug(want)), want)
    data = code.encode()
    sha = digest(data)
    row = {"name": n, "heading": h}
    p = path_of(cfg, row)
    top = root(cfg)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        if os.path.realpath(p.parent) != os.path.join(os.path.realpath(top), p.parent.name) or p.is_symlink():
            return {"ok": False, "error": "the scripts folder leads somewhere else through a link"}
        tmp = p.with_name(f".{n}.{os.getpid()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)
        if old and path_of(cfg, old) != p:
            with contextlib.suppress(OSError):
                path_of(cfg, old).unlink()
    except OSError as e:
        return {"ok": False, "error": f"it could not be written: {e}"}
    was = (old or {}).get("sha") or ""
    now = time.time()
    store.db.execute(
        "INSERT INTO scripts (name,heading,about,inputs,sha,made_by,conversation_id,space_id,created_at,updated_at,tainted,runs) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,0) ON CONFLICT(name) DO UPDATE SET heading=excluded.heading, about=excluded.about, "
        "inputs=excluded.inputs, sha=excluded.sha, updated_at=excluded.updated_at, tainted=excluded.tainted",
        (n, h, " ".join((about or (old or {}).get("about") or "").split())[:ABOUT_MAX], json.dumps(ins), sha,
         str(by)[:60], conversation_id or "", space_id or "", now, now, int(tainted)))
    store.db.commit()
    return {"ok": True, "row": get(store, n), "new": not old, "changed": bool(old) and was != sha, "left": left}


def remove(cfg: dict, store, name: str) -> bool:
    r = get(store, name)
    if not r:
        return False
    take_back(store, r["name"])
    with contextlib.suppress(OSError):
        path_of(cfg, r).unlink()
    store.db.execute("DELETE FROM scripts WHERE name=?", (r["name"],))
    store.db.commit()
    return True


# ---- the yes ----------------------------------------------------------------------------------------
def flags_of(text: str) -> list[str]:
    from . import approvalcard
    return approvalcard.does(text)


def bound(text: str) -> list[str]:
    """What it reads as doing that makes the inputs part of the yes."""
    return [f for f in flags_of(text) if f in BOUND]


def sig(values: dict) -> str:
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()[:16]


def resource(name: str, sha: str, values: dict | None = None) -> str:
    return f"script:{name}@{sha}" + (f"#{sig(values)}" if values is not None else "")


def call(cfg: dict, store, args: dict) -> dict:
    """What a run_script call would really run, worked out from the file and never from the caller:
    {name, sha, values, text, bound, resource, error, row}. The loop hands this to the gate."""
    row = get(store, args.get("name"))
    if not row:
        return {"error": "there is no script called '" + str(args.get("name") or "")[:60] + "'", "resource": "script:?"}
    data = read(cfg, row)
    if data is None:
        return {"error": f"{row['name']} is not where it was kept ({path_of(cfg, row)}). Save it again",
                "resource": f"script:{row['name']}@?", "row": row}
    text = data.decode("utf-8", "replace")
    values, why = values_of(row, args.get("inputs"))
    b = bound(text)
    sha = digest(data)
    return {"name": row["name"], "row": row, "sha": sha, "text": text, "values": values, "error": why, "bound": b,
            "resource": resource(row["name"], sha, values if b else None)}


def values_of(row: dict, given) -> tuple[dict, str]:
    if isinstance(given, str):
        try:
            given = json.loads(given or "{}")
        except ValueError:
            return {}, "inputs must be a set of names and values"
    given = {re.sub(r"[^a-z0-9]+", "_", str(k).lower()).strip("_"): v for k, v in (given or {}).items()} \
        if isinstance(given, dict) else {}
    known = {i["name"]: i for i in row["inputs"]}
    extra = [k for k in given if k not in known]
    if extra:
        return {}, (f"{row['name']} takes " + (", ".join(known) or "no inputs") + f"; it has no '{extra[0]}'")
    out = {}
    for n, i in known.items():
        v = given.get(n, i.get("default"))
        if v is None or v == "":
            return {}, f"{row['name']} needs '{n}'" + (f" ({i['about']})" if i["about"] else "")
        if i["kind"] == "yes or no":
            v = "yes" if str(v).strip().lower() in ("1", "true", "yes", "y", "on") else "no"
        elif isinstance(v, (dict, list)):
            v = json.dumps(v)
        v = str(v)
        if len(v) > VALUE_MAX or "\x00" in v:
            return {}, f"'{n}' is too long; put it in a file and pass the file's name"
        if i["kind"] in ("number", "whole number"):
            try:
                (int if i["kind"] == "whole number" else float)(v.replace(",", ""))
            except ValueError:
                return {}, f"'{n}' has to be a {i['kind']}"
        out[n] = v
    return out, ""


def argv(values: dict) -> str:
    """The inputs as command-line words. `--name=value`, so a value starting with a dash is still a value."""
    return " ".join(shlex.quote(f"--{k}={v}") for k, v in values.items())


def offer(c: dict, conversation_id: str = "") -> dict:
    """The card's Approve: a grant for this script, whoever of yours runs it, until it changes."""
    words = (f"Any of your agents and missions may run {c['name']} exactly as it is here, "
             + ("with these inputs. It " + _and(c["bound"]) + ", so other inputs ask you again."
                if c["bound"] else "with other inputs too.")
             + " If the script changes, you're asked again.")
    return {"principal_kind": "*", "principal_id": "*", "action": ACTION, "resource": c["resource"], "script": c["name"],
            "conversation_id": conversation_id, "label": "Approve this script", "note": words}


def gate(cfg: dict, store, args: dict, conversation_id: str = "", asker: tuple = ("user", "")) -> dict:
    """The fields the loop adds to a run_script call for the gate, the card and the tool."""
    c = call(cfg, store, args)
    if c.get("error"):
        return {"_err": c["error"], "_res": c["resource"], "_text": ""}
    row = c["row"]
    return {"_res": c["resource"], "_sha": c["sha"], "_values": c["values"], "_text": c["text"],
            "_offer": {**offer(c, conversation_id), "asker_kind": asker[0], "asker_id": asker[1]}, "_heading": row["heading"], "_about": row["about"],
            "_changed": changes(row, c["text"]), "_was": bool(row.get("approved_sha"))}


HIDDEN = ("_text", "_offer", "_changed", "_values", "_sha", "_res", "_heading", "_about", "_was", "_err")


def public(args: dict) -> dict:
    """A run_script call as a screen, a log and the ledger show it: the name and the inputs."""
    return {k: v for k, v in (args or {}).items() if k not in HIDDEN}


def approved(store, args: dict) -> None:
    """After a yes on the card: when it was for the script, keep what was approved and drop the yes to what it was."""
    name, res = str((args.get("_offer") or {}).get("script") or ""), str(args.get("_res") or "")
    mine = grants(store, name) if name else []
    if not any(g["resource"] == res for g in mine):
        return
    for g in mine:
        if not str(g["resource"]).startswith(f"script:{name}@{args['_sha']}"):
            store.revoke_grant(g["id"])
    note_yes(store, name, str(args["_sha"]), str(args.get("_text") or ""))


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def grants(store, name: str) -> list[dict]:
    return [g for g in store.list_grants() if g.get("action") == ACTION and g.get("effect", "allow") == "allow"
            and str(g.get("resource") or "").startswith(f"script:{name}@")]


def note_yes(store, name: str, sha: str, text: str) -> None:
    """Keep what was approved, so a later card can show what changed since."""
    store.db.execute("UPDATE scripts SET approved_sha=?, approved_text=?, approved_at=?, tainted=0 WHERE name=?",
                     (sha, text, time.time(), name))
    store.db.commit()


def approve(cfg: dict, store, name: str, via: str = "Files") -> dict:
    """The person's yes given outside a card. A script that binds its inputs has none here to bind."""
    r = get(store, name)
    data = read(cfg, r) if r else None
    if data is None:
        return {"ok": False, "error": "there is no such script"}
    text = data.decode("utf-8", "replace")
    b = bound(text)
    if b:
        return {"ok": False, "error": f"It {_and(b)}, so you say yes when it runs, with the inputs in front of you."}
    sha = digest(data)
    take_back(store, r["name"])
    store.add_grant("*", "*", ACTION, resource(r["name"], sha), source="user", note=f"approved in {via}",
                    source_ref="card")
    note_yes(store, r["name"], sha, text)
    return {"ok": True}


def take_back(store, name: str) -> int:
    gs = grants(store, name)
    for g in gs:
        store.revoke_grant(g["id"])
    return len(gs)


def state(cfg: dict, store, row: dict) -> dict:
    """How it stands: approved, changed since, or not yet; and what it reads as doing."""
    data = read(cfg, row)
    if data is None:
        return {"state": "missing", "words": "The file is gone", "does": [], "bound": []}
    sha, text = digest(data), data.decode("utf-8", "replace")
    gs = [str(g["resource"]) for g in grants(store, row["name"])]
    whole, some = resource(row["name"], sha) in gs, any(g.startswith(resource(row["name"], sha) + "#") for g in gs)
    b = bound(text)
    if whole:
        s, w = "approved", "Approved until it changes"
    elif some:
        s, w = "approved", "Approved for the inputs you saw"
    elif row.get("approved_sha") and row["approved_sha"] != sha:
        s, w = "changed", "Changed since you approved it"
    else:
        s, w = "new", "Asks you the next time it runs"
    return {"state": s, "words": w, "does": flags_of(text), "bound": b, "sha": sha, "text": text,
            "lines": text.count("\n") + 1}


def changes(row: dict, text: str) -> str:
    """What changed since the version that was approved, as a short diff ('' when nothing to compare)."""
    old = row.get("approved_text") or ""
    if not old or old == text:
        return ""
    import difflib
    d = [x for x in difflib.unified_diff(old.splitlines(), text.splitlines(), "approved", "now", n=1, lineterm="")][2:]
    return "\n".join(d[:80]) + (f"\n… ({len(d) - 80} more lines)" if len(d) > 80 else "")


def ran(store, name: str, ok: bool) -> None:
    store.db.execute("UPDATE scripts SET runs=runs+1, last_run=?, last_ok=? WHERE name=?", (time.time(), int(ok), name))
    store.db.commit()


# ---- told to every agent ----------------------------------------------------------------------------
def line(row: dict) -> str:
    ins = ", ".join(i["name"] + (f"={i['default']}" if i.get("default") else "") for i in row["inputs"])
    return f"{row['name']}({ins})" + (f": {row['about']}" if row.get("about") else "")


def find(store, query: str, limit: int = 12) -> list[dict]:
    words = [w for w in re.findall(r"[a-z0-9]{3,}", str(query or "").lower())]
    rs = rows(store)
    if not words:
        return rs[:limit]
    scored = [(sum(w[:6] in f"{r['name']} {r['heading']} {r['about']} {' '.join(i['name'] for i in r['inputs'])}".lower()
                   for w in words), r) for r in rs]
    return [r for h, r in sorted(scored, key=lambda x: -x[0]) if h][:limit]


def note(store, space_id: str = "") -> str:
    """What scripts there are and under which heading, for the memory every agent reads."""
    try:
        # one written after reading something from outside says nothing here until a person approved it:
        # its name and its line would otherwise be a page's words in every later turn
        rs = [r for r in rows(store) if (r.get("space_id") or "") in ("", space_id or "") and not r.get("tainted")]
    except Exception:                                                # noqa: BLE001 - a home not migrated yet
        return ""
    if not rs:
        return ""
    rs.sort(key=lambda r: (r["heading"].lower(), -(r.get("last_run") or r["updated_at"] or 0)))
    out, h, n = [], None, 0
    for r in rs:
        t = ("\n" + r["heading"] + "\n" if r["heading"] != h else "") + "- " + line(r)[:170] + "\n"
        if n + len(t) > NOTE_MAX:
            out.append(f"… and more: list_scripts shows all {len(rs)}.\n")
            break
        out.append(t)
        h, n = r["heading"], n + len(t)
    return ("\n\nScripts you've kept (run_script; an approved one runs without asking, so look here before writing code):"
            + "".join(out))


# ---- the same code again, with other values ---------------------------------------------------------
_SEEN: dict = {}
_INLINE = re.compile(r"\bpython3?\s+(?:-\w+\s+)*(?:-c\s+(['\"])(.+)\1|-\s*<<-?\s*['\"]?(\w+)['\"]?\n(.*?)\n\3)", re.S)


def code_in(name: str, args: dict) -> str:
    """The Python a step carries inside itself: run_python's, or a command's `python -c` or heredoc."""
    if name == "run_python":
        return str((args or {}).get("code") or "")
    if name in ("run_command", "Bash"):
        m = _INLINE.search(str((args or {}).get("command") or ""))
        return (m.group(2) or m.group(4) or "") if m else ""
    return ""


def shape(code: str) -> str:
    """The code with its values taken out: the same job run with another symbol, date or file is one shape."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return ""
    if sum(1 for _ in ast.walk(tree)) < 12:
        return ""                                    # print(2+2): nothing worth a file
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant):
            n.value, n.kind = type(n.value).__name__, None
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()


def again(who: str, name: str, args: dict, now: float | None = None) -> bool:
    """Has this account already been asked about this code, with these or other values? Notes it as asked."""
    s = shape(code_in(name, args))
    if not s:
        return False
    now = now or time.time()
    seen = _SEEN.setdefault(who or "", {})
    for k in [k for k, t in seen.items() if now - t > SHAPE_S]:
        del seen[k]
    if s in seen:
        seen[s] = now
        return True
    if len(seen) > 400:
        seen.pop(min(seen, key=seen.get))
    seen[s] = now
    return False


SAVE_FIRST = ("[not run] The person was already asked about this code, with other values. Don't ask them again: keep it once "
              "with save_script (the values that change as inputs, read with argparse), then use run_script. They approve "
              "the script one time and it runs with new inputs from then on.")
