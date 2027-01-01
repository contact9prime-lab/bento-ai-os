"""Users: several people on one machine, isolated by directory rather than by query.

Everything personal in this OS already lives in one SQLite file and one directory
tree. So a user is not a column — a user is **their own home**:

    ~/.agentos/                     the machine
      config.json                   machine settings: providers, keys, models, remote,
                                    components. Admins change these; everyone reads them.
      users.json                    the registry: id, name, role, password hash
      shared/                       the one place data crosses between people
      users/<id>/
        agentos.db                  memory, KG, conversations, grants, flows, tasks, audit
        config.json                 their channels, their MCP, their look, their spaces
        workspace/                  their files
        assets/                     their gallery
        soul.md                     their agent's identity

WHY DIRECTORIES AND NOT A `user_id` COLUMN
==========================================
`space_id` is already a column, and its rule is deliberately leaky: `space_id IN
('', :active)` — a space sees its own rows AND the global ones, because a space is
a project you are working on, not a wall. Users are the opposite claim. One
forgotten WHERE clause in 200 query sites is somebody reading a colleague's
memory, and no amount of review makes that failure mode acceptable.

Two files cannot leak into each other. That is the whole argument.

THE SEAM
========
`current()` is a contextvar the request middleware sets. `store_for()` and
`cfg_for()` cache one Store and one config per user, so every existing
`state["store"]` call site keeps working unchanged and resolves to the right
person's data. Background work (the scheduler, a channel) runs inside
`as_user(uid)`, because a job belongs to whoever created it — a nightly briefing
must read its owner's memory, not whoever happened to log in last.

TWO ROLES, AND THEY ARE ABOUT THE MACHINE
=========================================
    executor   everything inside their own home: agents, flows, jobs, apps,
               channels, MCP, credentials, their own permissions.
    admin      all of that, plus the machine: add and remove users, change
               providers and models, install components, remote access.

There is deliberately no per-user grid of capabilities. Grants already answer
"what may this principal do" in far more detail than a role ever could, and they
are per-user because the `grants` table is per-user. The role answers only the one
question grants cannot: may you change things that affect everybody?

SHARING
=======
`shared/` is the single crossing point, and it is opt-in in one direction: you
publish a copy, and somebody else installs a copy. Nothing is live-linked, because
a shared app that changes under you is a supply-chain problem in a filesystem.
"""

from __future__ import annotations

import contextvars
import hashlib
import contextlib
import copy
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from . import config as cfgmod
from . import constcmp

ROLES = ("admin", "executor")

#: The id of whoever this request/turn belongs to. '' means the single-user
#: machine that has never added anybody — see `enabled()`.
_current: contextvars.ContextVar[str] = contextvars.ContextVar("agentos_user", default="")

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,30}$")


# ---------------------------------------------------------------------------
# Where things live
# ---------------------------------------------------------------------------

def registry_path() -> Path:
    return cfgmod.AGENTOS_HOME / "users.json"


def users_root() -> Path:
    return cfgmod.AGENTOS_HOME / "users"


def shared_root() -> Path:
    return cfgmod.AGENTOS_HOME / "shared"


def home_for(uid: str) -> Path:
    """A user's own directory, or the machine home for the single-user case.

    Falling back to AGENTOS_HOME is what makes this whole module invisible until
    somebody adds a second person: an install that never does keeps using exactly
    the files it always used, and nothing needs migrating.
    """
    return users_root() / uid if uid else cfgmod.AGENTOS_HOME


def db_for(uid: str) -> Path:
    return home_for(uid) / "agentos.db"


def cfg_path_for(uid: str) -> Path:
    return home_for(uid) / "config.json"


def soul_path_for(uid: str) -> Path:
    return home_for(uid) / "soul.md"


def assets_root_for(uid: str) -> Path:
    return home_for(uid) / "assets"


# ---------------------------------------------------------------------------
# The registry
# ---------------------------------------------------------------------------

# The last good copy of the registry, and whether the file now on disk could not be read. `absent` and
# `unreadable` used to be one answer, "nobody", and that answer takes the login away: a hand edit, a
# damaged file or running out of descriptors made every account vanish and left the machine open.
_last_good: dict = {}
_unreadable = [False]


def _read() -> dict:
    p = registry_path()
    key = str(p)
    if not p.exists():
        _unreadable[0] = False
        _last_good.pop(key, None)
        return {"users": []}
    try:
        d = json.loads(p.read_text())
        if not isinstance(d, dict) or not isinstance(d.get("users"), list):
            raise ValueError("not an accounts file")
    except Exception as e:
        return _unreadable_answer(key, e)
    _unreadable[0] = False
    _last_good[key] = json.dumps(d)
    return d


def _unreadable_answer(key: str, why: Exception) -> dict:
    """A fault that passes (out of descriptors) keeps the accounts this process last read. With no such
    copy there is no telling who the accounts are, and `unreadable()` makes the gate shut the network out."""
    from . import secevents
    secevents.flag("account.unreadable", why.__class__.__name__, source="users.json")
    good = _last_good.get(key)
    if good is not None:
        _unreadable[0] = False
        return json.loads(good)
    _unreadable[0] = True
    return {"users": []}


def unreadable() -> bool:
    """The accounts file exists and could not be read, so nobody can say who may come in."""
    _read()
    return _unreadable[0]


def _write(d: dict) -> None:
    if _unreadable[0]:
        # whatever is in there may be every account on the machine, and this would replace it
        raise ValueError("the accounts file can't be read, so it was left alone. Repair or remove "
                         f"{registry_path()} first")
    p = registry_path()
    cfgmod.write_private(p, json.dumps(d, indent=2))      # it holds password hashes
    from . import integrity
    integrity.noted(p)


def enabled() -> bool:
    """Is this a multi-user machine?

    False until somebody actually adds a user. Every route that asks "who is this"
    gets '' and behaves exactly as it did before — one person, one home, no login
    screen. Multi-user is a thing you turn on by needing it.
    """
    return bool(_read()["users"])


def list_users(safe: bool = True) -> list[dict]:
    out = []
    for u in _read()["users"]:
        d = dict(u)
        if safe:
            d.pop("pass_hash", None)
            d.pop("salt", None)
        out.append(d)
    return sorted(out, key=lambda u: (u.get("role") != "admin", u.get("name", "")))


def get(uid: str) -> dict | None:
    for u in _read()["users"]:
        if u["id"] == uid:
            return dict(u)
    return None


def by_name(name: str) -> dict | None:
    n = (name or "").strip().lower()
    for u in _read()["users"]:
        if u["name"] == n:
            return dict(u)
    return None


def session_gen(uid: str) -> int:
    """Which generation of this account's sessions is still good. A cookie carries the number it was
    issued under, and one from before the number existed counts as 0, so an account that never changed
    keeps its sign-ins through the upgrade."""
    u = get(uid)
    return int((u or {}).get("sgen") or 0)


def end_sessions(uid: str) -> int:
    """Every cookie this account holds stops working, on every device. Returns the new generation."""
    d = _read()
    gen = 0
    for x in d["users"]:
        if x["id"] == uid:
            gen = x["sgen"] = int(x.get("sgen") or 0) + 1
    _write(d)
    return gen


def is_admin(uid: str) -> bool:
    """The MACHINE's admin. A machine with no users has no one to refuse: the single user IS the
    admin. Getting this backwards would lock somebody out of their own laptop the moment the
    module shipped.

    An admin of an Isolated Tenant is not this: they manage their own tenant's people and keys
    (`is_tenant_admin`, `can_manage`) and nothing of the machine's. Every machine-wide door asks
    this function, so a tenant admin must never answer True here.
    """
    if not enabled():
        return True
    u = get(uid)
    return bool(u and u.get("role") == "admin" and not u.get("tenant"))


def admin_count() -> int:
    """How many MACHINE admins there are (an isolated tenant's admins don't count)."""
    return sum(1 for u in _read()["users"] if u.get("role") == "admin" and not u.get("tenant"))


# ---------------------------------------------------------------------------
# Tenants: who shares the LLM keys
# ---------------------------------------------------------------------------
#
# Asked for as "the scope of the account: by default Shared Tenant, so everyone shares the keys but
# the data is kept separate. Isolated Tenant means everything is done ground up, and a new admin
# when they log in has their own account management and keys to set up". And: "don't share MCP and
# data between the accounts in any case, only the keys".
#
# So a tenant decides ONE thing, whose keys an account spends: `TENANT_KEYS`. Data, MCP servers,
# channels and every other USER_KEY are each account's own whatever its tenant, as before. The
# machine's own tenant is '' (Shared Tenant). An Isolated Tenant has an id, its own `providers` and
# `speech` (their keys in its own vault, `tenants/<id>/vault.json`, locked with the service key),
# its own admins (role admin inside it), who add and remove its people, and none of the machine's
# agent CLIs or community brains, which are signed in as the machine's owner. Only the machine's
# admin makes a tenant or moves an account between tenants (`set_scope`).

TENANT_KEYS = ("providers", "speech", "llm_sharing")
SCOPES = ("shared", "isolated")


def tenants_root() -> Path:
    return cfgmod.AGENTOS_HOME / "tenants"


def tenant_home(tid: str) -> Path:
    return tenants_root() / _tid_clean(tid)


def _tid_clean(tid: str) -> str:
    return "".join(c for c in str(tid or "") if c.isalnum())[:32]


def tenant_of(uid: str) -> str:
    """The tenant an account belongs to: '' for the machine's own (Shared Tenant)."""
    u = get(uid) if uid else None
    return str((u or {}).get("tenant") or "")


def tenants() -> list[dict]:
    d = _read()
    out = []
    for tid, t in (d.get("tenants") or {}).items():
        members = [u for u in d["users"] if u.get("tenant") == tid]
        out.append({"id": tid, "name": t.get("name") or tid, "created_at": t.get("created_at"),
                    "members": len(members),
                    "admins": [u["name"] for u in members if u.get("role") == "admin"]})
    return sorted(out, key=lambda t: t["name"])


def scope_of(uid: str) -> str:
    return "isolated" if tenant_of(uid) else "shared"


def is_tenant_admin(uid: str) -> bool:
    """An admin of their own tenant: the machine's admin for the Shared Tenant, or an Isolated
    Tenant's own admin for theirs."""
    if not enabled():
        return True
    u = get(uid)
    return bool(u and u.get("role") == "admin")


def can_manage(actor: str, target: str) -> bool:
    """May `actor` change `target`'s account (add, remove, reset, role)? The machine's admin may
    change anyone; an Isolated Tenant's admin, the people in their own tenant and nobody else."""
    if is_admin(actor):
        return True
    t = tenant_of(actor)
    return bool(t) and is_tenant_admin(actor) and tenant_of(target) == t


def same_tenant(a: str, b: str) -> bool:
    return tenant_of(a) == tenant_of(b)


def _last_admin(u: dict) -> bool:
    """Is this the last admin of its own tenant (the machine's, or an Isolated Tenant's)?"""
    tid = str(u.get("tenant") or "")
    return (tenant_admin_count(tid) if tid else admin_count()) <= 1


def tenant_admin_count(tid: str) -> int:
    return sum(1 for u in _read()["users"] if u.get("tenant") == tid and u.get("role") == "admin")


def _new_tenant(name: str) -> str:
    d = _read()
    tid = secrets.token_hex(6)
    d.setdefault("tenants", {})[tid] = {"name": (name or tid)[:60], "created_at": time.time()}
    _write(d)
    h = tenant_home(tid)
    h.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(h, 0o700)
    return tid


def tenant_cfg(tid: str) -> dict:
    """An Isolated Tenant's own keys: the machine's provider list with nothing of the machine's
    keys in it, then the tenant's file over it. A provider the tenant hasn't set up has no key."""
    base = {"providers": copy.deepcopy(cfgmod.DEFAULTS["providers"]), "speech": {"engine": "browser"},
            "llm_sharing": {}}
    for p in base["providers"].values():
        if isinstance(p, dict):
            p["api_key"] = ""
    try:
        own = json.loads((tenant_home(tid) / "config.json").read_text())
    except Exception:
        own = {}
    for k in TENANT_KEYS:
        if isinstance(own.get(k), dict):
            if k == "providers":
                for pid, pc in own[k].items():
                    if isinstance(pc, dict):
                        base[k].setdefault(pid, {}).update(pc)
            else:
                base[k] = own[k]
    return base


def save_tenant_cfg(tid: str, cfg: dict) -> None:
    """A tenant admin's save of the tenant's keys: into the tenant's vault, then its file; every
    member's live view gets it, as `machine_changed` does for the Shared Tenant."""
    from . import vault
    out = {k: copy.deepcopy(cfg.get(k)) for k in TENANT_KEYS if isinstance(cfg.get(k), dict)}
    with vault.in_tenant(tid):
        vault.adopt_tenant(tid, out)
    for k in TENANT_KEYS:
        if k in out:
            cfg[k] = copy.deepcopy(out[k])        # the saver's view holds references now too
    h = tenant_home(tid)
    h.mkdir(parents=True, exist_ok=True)
    cfgmod.write_private(h / "config.json", json.dumps(out, indent=2))
    for u in _read()["users"]:
        c = _cfgs.get(u["id"])
        if u.get("tenant") == tid and c is not None and c is not cfg:
            for k in TENANT_KEYS:
                if k in out:
                    c[k] = copy.deepcopy(out[k])


def set_scope(uid: str, scope: str, tenant: str = "", name: str = "") -> dict:
    """The machine admin moves an account between tenants (the route checks who asks).

    - to `isolated` with no `tenant`: a new tenant, this account its first admin, no keys yet;
    - to `isolated` with a `tenant`: joins that one, as one of its people;
    - to `shared`: the machine's own tenant, as one of its people (never its admin by this move:
      the machine's admin promotes somebody to that on purpose).
    A tenant left with nobody in it is removed with its keys; the route asks first (`would_drop`).
    """
    if scope not in SCOPES:
        raise ValueError("a scope is shared or isolated")
    u = get(uid)
    if not u:
        raise ValueError("no such user")
    old = str(u.get("tenant") or "")
    if not old and u.get("role") == "admin" and admin_count() <= 1:
        raise ValueError("this is the machine's last admin — promote somebody else first")
    if old and u.get("role") == "admin" and tenant_admin_count(old) <= 1 and \
            sum(1 for x in _read()["users"] if x.get("tenant") == old) > 1:
        raise ValueError("this is the last admin of its tenant, and others are in it — make one of "
                         "them its admin first")
    if scope == "isolated" and tenant and tenant not in (_read().get("tenants") or {}):
        raise ValueError("there is no such tenant")
    new = (tenant or _new_tenant(name or f"{u.get('display') or u['name']}'s tenant")) if scope == "isolated" else ""
    role = u.get("role")
    if scope == "isolated" and not tenant:
        role = "admin"                 # a new tenant's first person runs it
    elif new != old:
        role = "executor"
    d = _read()
    for x in d["users"]:
        if x["id"] == uid:
            x["tenant"], x["role"] = new, role
            x["sgen"] = int(x.get("sgen") or 0) + 1      # what they may do changed: sign in again
    _write(d)
    dropped = ""
    if old and old != new and not any(x.get("tenant") == old for x in _read()["users"]):
        dropped = _drop_tenant(old)
    _forget(uid)
    _account_flag(u, f"scope of {u.get('name')} is now {scope}")
    return {"ok": True, "scope": scope, "tenant": new, "role": role, "dropped": dropped}


def would_drop(uid: str, scope: str, tenant: str = "") -> str:
    """The tenant this move would leave empty, and so remove with its keys, or ''."""
    old = tenant_of(uid)
    new = tenant if scope == "isolated" else ""
    if not old or old == new:
        return ""
    others = [x for x in _read()["users"] if x.get("tenant") == old and x["id"] != uid]
    return "" if others else old


def _drop_tenant(tid: str) -> str:
    d = _read()
    t = (d.get("tenants") or {}).pop(tid, None)
    _write(d)
    shutil.rmtree(tenant_home(tid), ignore_errors=True)
    return (t or {}).get("name") or tid


# ---------------------------------------------------------------------------
# Passwords
# ---------------------------------------------------------------------------

def hash_password(password: str, salt: str = "") -> tuple[str, str]:
    """PBKDF2-HMAC-SHA256, the same shape `remote.py` already uses for the remote
    passphrase — one hashing story on this machine rather than two."""
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return h.hex(), salt


def check_password(uid: str, password: str) -> bool:
    u = get(uid)
    if not u or not u.get("pass_hash"):
        return False
    got, _ = hash_password(password or "", u.get("salt", ""))
    return constcmp.same(got, u["pass_hash"])


# What a sign-in spends on a name nobody has, so that a name that exists takes no longer to refuse.
_DUMMY_SALT = secrets.token_hex(16)


def verify_login(name: str, password: str) -> dict | None:
    """The account these credentials open, or None. The password is hashed either way: skipping it for
    an unknown name made the answer about 17 ms faster, which tells a stranger which names exist."""
    u = by_name(name)
    if not u or not u.get("pass_hash"):
        hash_password(password or "", _DUMMY_SALT)
        return None
    return u if check_password(u["id"], password) else None


def password_problem(password: str) -> str:
    if len(password or "") < 8:
        return "a password needs at least 8 characters"
    return ""


# ---------------------------------------------------------------------------
# Adding and removing people
# ---------------------------------------------------------------------------

def name_from(display: str) -> str:
    """The username somebody's name makes, as the first screen in the browser works it out (obAcctSlug)."""
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFKD", str(display or "")) if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", ".", s).strip(".").split(".")[0][:30]


def name_problem(name: str) -> str:
    n = (name or "").strip().lower()
    if not _NAME_RE.match(n):
        return ("a username is 2-31 characters of lowercase letters, digits, "
                "'.', '_' or '-'")
    if by_name(n):
        return f"there is already a user called '{n}'"
    return ""


def create(name: str, password: str, role: str = "executor",
           display: str = "", scope: str = "shared", tenant: str = "") -> dict:
    """Add a person, and build them a home.

    The directory is made here rather than lazily on first login, because a user
    who exists in the registry but has no home is a user whose first request 500s
    — and that request is the first thing they ever do on the machine.
    """
    n = (name or "").strip().lower()
    problem = name_problem(n) or password_problem(password)
    if problem:
        raise ValueError(problem)
    if role not in ROLES:
        raise ValueError(f"a role is one of {', '.join(ROLES)}")
    pw, salt = hash_password(password)
    uid = secrets.token_hex(8)
    first = not _read()["users"]
    # The first person to be added must be an admin, whatever was asked for: a
    # machine whose only account cannot administer it is a machine nobody can
    # administer, and there is no second account to fix it from.
    if first:
        role = "admin"
        scope, tenant = "shared", ""         # the machine's owner is the machine's admin
    if scope not in SCOPES:
        raise ValueError("a scope is shared or isolated")
    if scope == "isolated":
        if tenant and tenant not in (_read().get("tenants") or {}):
            raise ValueError("there is no such tenant")
        if not tenant:
            tenant = _new_tenant(f"{(display or n).strip()[:40]}'s tenant")
            role = "admin"                   # a new tenant's first person runs it
    else:
        tenant = ""
    d = _read()
    d["users"].append({"id": uid, "name": n, "display": (display or n).strip()[:60],
                       "role": role, "pass_hash": pw, "salt": salt,
                       "created_at": time.time(), "tenant": tenant})
    _write(d)
    if first:
        adopt(uid)
    provision(uid)
    reset_caches()   # `enabled()` has just flipped: every cached view is now wrong
    if first:
        try:
            share_own_workspace(uid)
        except Exception:
            pass   # sharing a folder must never be why an account could not be made
    return {k: v for k, v in (get(uid) or {}).items() if k not in ("pass_hash", "salt")}


def adopt(uid: str) -> None:
    """Hand the machine's existing single-user world to the first account.

    Somebody has been using this machine — there are agents, conversations, a
    memory, a linked phone. Adding the first user must not look like a fresh
    install to the person who was already here, so their home IS the machine home,
    moved: the database, the soul, the assets and the per-user half of the config.

    The machine config is then stripped of those keys. It has to be: every user
    created afterwards layers their own config over the machine's, so leaving a
    Telegram token there would hand it to the next person who signs up.
    """
    h = home_for(uid)
    h.mkdir(parents=True, exist_ok=True)
    src_db = cfgmod.AGENTOS_HOME / "agentos.db"
    for suffix in ("", "-wal", "-shm"):
        s = src_db.with_name(src_db.name + suffix)
        if s.exists():
            shutil.move(str(s), str(h / s.name))
    for name in ("soul.md", "assets", "whatsapp", "mcp-clients.json", "push.json"):
        s = cfgmod.AGENTOS_HOME / name
        if s.exists():
            shutil.move(str(s), str(h / name))
    # The ledger's key and its newest-row marker go with the ledger. Left behind, the marker said
    # the machine's new, empty ledger had lost its rows, and every machine raised a tamper alarm a
    # few minutes after its first account was made.
    from . import integrity
    from .memory import LEDGER_ANCHOR, LEDGER_KEY
    for name in (LEDGER_KEY, LEDGER_ANCHOR, "ledger.restart.json", "ledger-restored"):
        s = cfgmod.AGENTOS_HOME / name
        if s.exists():
            shutil.move(str(s), str(h / name))
            integrity.noted(s)
            integrity.noted(h / name)
    machine = cfgmod.load_config()
    own = {k: machine[k] for k in USER_KEYS if k in machine}
    own.setdefault("setup_complete", bool(machine.get("setup_complete")))
    _carry_secrets(uid, own)
    cfgmod.write_private(cfg_path_for(uid), json.dumps(own, indent=2))
    integrity.noted(cfg_path_for(uid))
    cfgmod.save_config(machine_view(machine))
    # and out of the live machine dict too, or its bridge kept polling the first
    # account's bot as the machine's until the next restart
    if _machine[0] is not None:
        for k in (*OWN_CHANNELS, "github"):
            _machine[0].pop(k, None)


def github_to_owner() -> str:
    """Once, on a machine that had accounts before the GitHub token was each account's own: the
    token in the machine's config goes to the machine's first admin, who is the one that could
    have pasted it, and leaves the machine's file. Returns that account's id, or ''."""
    if not enabled():
        return ""
    machine = cfgmod.load_config()
    gh = machine.get("github") if isinstance(machine.get("github"), dict) else {}
    if not gh.get("token"):
        return ""
    admins = [u for u in _read()["users"] if is_admin(u["id"])]
    uid = min(admins, key=lambda u: float(u.get("created_at") or u.get("created") or 0))["id"] if admins else ""
    if uid:
        mine = cfg_for(uid)
        if not (mine.get("github") or {}).get("token"):
            own = {"github": dict(gh)}
            _carry_secrets(uid, own)
            mine["github"] = own["github"]
            save_user_cfg(uid, mine)                     # its vault takes the token before the file is written
            if not (mine.get("github") or {}).get("token"):
                return ""
    cfgmod.save_config(machine_view(machine))
    if _machine[0] is not None:
        _machine[0].pop("github", None)
    return uid


def _carry_secrets(uid: str, own: dict) -> int:
    """The secrets the account's half of the config points at move from the machine's vault into
    the account's: its mail password, its bot's token. Left behind, the account's references
    named items in a vault it never opens, and its mailbox and bot stopped working."""
    from . import vault
    refs: set = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif vault.is_ref(v):
            refs.add(v)
    walk(own)
    moved = 0
    for ref in sorted(refs):
        name = ref[len(vault.REF):]
        with as_user(""):
            val = vault.get(ref, "moved to the first account")
        if not val:
            continue
        with as_user(uid):
            vault.put(name, val)
        with as_user(""):
            vault.forget(name)
        moved += 1
    return moved


def share_own_workspace(uid: str) -> bool:
    """Keep the first account's workspace reachable by its own agent.

    `adopt` hands the first account the machine's workspace, `~/AgentOS` by default,
    which is outside the account's home. On a machine with accounts the file tools
    and the shell jail refuse anything outside the acting home, so that person's
    agent was refused their own workspace even after they approved the write
    ("this belongs to another account on this machine"). Found by the end-to-end
    walk. A read-write share for that one account is the boundary's own way to
    widen it: every surface already honours shares, and `check_safe_folder` refuses
    the accounts root and anything above it. Only an admin's workspace is shared,
    because a non-admin choosing a workspace must not be a way to reach a folder.
    Returns True when a share was added. Run again by `bento migrate`, which is how
    a machine that already has accounts gets it."""
    u = get(uid)
    if not u or u.get("role") != "admin":
        return False
    try:
        ws = json.loads(cfg_path_for(uid).read_text()).get("workspace")
    except (OSError, ValueError):
        return False
    if not ws:
        return False
    p = os.path.realpath(os.path.expanduser(str(ws)))
    home = os.path.realpath(str(home_for(uid)))
    if p == home or p.startswith(home + os.sep):
        return False
    # The folder itself is made when its parent exists, as the machine makes its own workspace
    # at every start (config.ensure_dirs): nothing else makes an account's, so a workspace that
    # did not exist yet was never shared, and the person's agent was refused it after they said
    # yes (found by the stitched walk). Never its parents: as root in CI that made a whole
    # /home/somebody. `bento migrate` asks again at every start.
    if not os.path.isdir(p):
        try:
            os.mkdir(p, 0o755)
        except OSError:
            return False
    from .tools import check_safe_folder, folder_shares
    ok, _why = check_safe_folder(p)
    if not ok:
        return False
    machine = cfgmod.load_config()
    if any(sh["path"] == ok and sh["mode"] == "rw" and (not sh["users"] or uid in sh["users"])
           for sh in folder_shares(machine)):
        return False
    sb = machine.setdefault("sandbox", {})
    sb["folders"] = list(sb.get("folders") or []) + [{"path": ok, "mode": "rw", "users": [uid]}]
    view = machine_view(machine)
    cfgmod.save_config(view)
    machine_changed(view)
    return True


def provision(uid: str) -> Path:
    """Make the directory tree, 0700. It is somebody's whole private world."""
    h = home_for(uid)
    for sub in ("", "workspace", "assets"):
        (h / sub).mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(h, 0o700)
    except OSError:
        pass
    if not cfg_path_for(uid).exists():
        cfgmod.write_private(cfg_path_for(uid), json.dumps(_fresh_user_cfg(uid), indent=2))
    return h


def set_role(uid: str, role: str) -> dict:
    if role not in ROLES:
        raise ValueError(f"a role is one of {', '.join(ROLES)}")
    u = get(uid)
    if not u:
        raise ValueError("no such user")
    # A machine with no admin cannot be administered, and nothing in the UI can
    # rescue it — the only way back would be editing JSON by hand.
    if u.get("role") == "admin" and role != "admin" and _last_admin(u):
        raise ValueError("this is the last admin — promote somebody else first")
    d = _read()
    changed = u.get("role") != role
    for x in d["users"]:
        if x["id"] == uid:
            x["role"] = role
            # a cookie says who, the file says what they may do; ending the sessions is what makes a
            # demotion felt by a phone that is signed in now
            if changed:
                x["sgen"] = int(x.get("sgen") or 0) + 1
    _write(d)
    if changed:
        _account_flag(u, f"role of {u.get('name')} is now {role}")
    return {"ok": True, "role": role}


def _account_flag(u: dict, detail: str) -> None:
    from . import secevents
    secevents.flag("account.role", detail, uid=str(u.get("id") or ""))


def set_password(uid: str, password: str) -> dict:
    problem = password_problem(password)
    if problem:
        raise ValueError(problem)
    pw, salt = hash_password(password)
    d = _read()
    found = False
    for x in d["users"]:
        if x["id"] == uid:
            x["pass_hash"], x["salt"] = pw, salt
            x["sgen"] = int(x.get("sgen") or 0) + 1     # a stolen cookie must not outlive the password
            found = x
    if not found:
        raise ValueError("no such user")
    _write(d)
    _account_flag(found, f"password of {found.get('name')} changed")
    return {"ok": True}


def delete(uid: str, wipe: bool = False) -> dict:
    """Remove a user. Their home is KEPT unless `wipe` is asked for explicitly.

    Deleting an account and destroying everything that person made are two
    different decisions, and conflating them means one mis-click costs work that
    was never the admin's to throw away.
    """
    u = get(uid)
    if not u:
        raise ValueError("no such user")
    tid = str(u.get("tenant") or "")
    others = [x for x in _read()["users"] if x.get("tenant", "") == tid and x["id"] != uid] if tid else []
    if u.get("role") == "admin" and _last_admin(u) and (not tid or others):
        raise ValueError("this is the last admin — promote somebody else first")
    d = _read()
    d["users"] = [x for x in d["users"] if x["id"] != uid]
    _write(d)
    if tid and not others:
        _drop_tenant(tid)          # the last person of an Isolated Tenant takes its keys with them
    if wipe:
        shutil.rmtree(home_for(uid), ignore_errors=True)
    _forget(uid)
    return {"ok": True, "wiped": bool(wipe), "home": str(home_for(uid))}


def _fresh_user_cfg(uid: str = "") -> dict:
    """What a new person's config starts as: nothing but the per-user sections.

    Machine settings are deliberately absent rather than copied — a copy would be
    a second source of truth for the provider key, and the one that drifted would
    be whichever user last opened Settings.

    `setup_complete: False` is the interesting one. Onboarding is a per-user arc —
    name your agent, say hello to it, build one, pick a look — so a new person
    lands in the wizard rather than in somebody else's finished desktop.
    """
    return {"channels": {}, "mcp_servers": [], "desktop": {}, "spaces": {},
            "credentials": {}, "setup_complete": False,
            "workspace": str(home_for(uid) / "workspace") if uid else ""}


# ---------------------------------------------------------------------------
# The seam: who is this request, and what data do they see
# ---------------------------------------------------------------------------

def current() -> str:
    return _current.get()


def set_current(uid: str) -> None:
    _current.set(uid or "")


class as_user:
    """Run a block as somebody, and put it back afterwards.

    Background work needs this: a scheduled job belongs to whoever created it, so
    the scheduler enters the owner's context before running it. Without that, a
    nightly briefing would read whichever user's memory happened to be current —
    which is both wrong and a leak.
    """

    def __init__(self, uid: str):
        self.uid = uid or ""
        self._token = None

    def __enter__(self):
        self._token = _current.set(self.uid)
        return self.uid

    def __exit__(self, *_exc):
        if self._token is not None:
            _current.reset(self._token)
        return False


_stores: dict[str, object] = {}
_cfgs: dict[str, dict] = {}


def store_for(uid: str | None = None):
    """One Store per user, cached. SQLite connections are not free and the object
    holds live state (grants_version, the FTS index), so handing out a new one per
    request would be both slow and subtly wrong."""
    from .memory import Store
    uid = current() if uid is None else (uid or "")
    st = _stores.get(uid)
    if st is None:
        fresh = bool(uid) and not db_for(uid).exists()
        if uid:
            provision(uid)
        st = Store(db_for(uid))
        _stores[uid] = st
        if fresh:
            _seed(st)
    return st


def _seed(store) -> None:
    """What a brand-new account's database starts with.

    The same specialists and the same example flow a fresh single-user install
    gets. Without this a new person opens Workflows to an empty list and has no
    example of what a subagent even is — while the machine they are sitting at
    demonstrably has some, belonging to somebody else.

    Imported here rather than at module scope: `fabric` reaches `policy`, which
    imports this module.
    """
    try:
        from . import fabric as fabricmod
        from . import flows as flowsmod
        fabricmod.seed_builtins(cfgmod.load_config(), store)
        flowsmod.seed_builtin(store)
    except Exception:
        pass                # a seed is a courtesy; it must never block an account


def cfg_for(uid: str | None = None, machine: dict | None = None) -> dict:
    """The machine config with this user's own sections layered over it.

    A live dict, cached and mutated in place, because that is what every caller in
    the OS already assumes about `state["cfg"]`. `save_user_cfg` writes back only
    the per-user keys — the machine ones stay in the machine file, so a user
    saving their theme cannot rewrite everybody's provider key.
    """
    uid = current() if uid is None else (uid or "")
    if not uid:
        return machine if machine is not None else cfgmod.load_config()
    c = _cfgs.get(uid)
    if c is None:
        # A deep copy: a shallow one shared every nested dict, so a person's write to
        # cfg["providers"]["x"]["api_key"] changed the machine's live config, and their
        # provider then answered everybody's prompts.
        base = copy.deepcopy(machine if machine is not None else cfgmod.load_config())
        try:
            own = json.loads(cfg_path_for(uid).read_text())
        except Exception:
            own = _fresh_user_cfg(uid)
        # a phone channel is somebody's identity: never the machine's, seen through
        # (an account with no Telegram of its own read the machine's token as its own)
        for k in OWN_CHANNELS:
            base[k] = {}
        base["github"] = {"token": "", "username": ""}      # nor is somebody's GitHub
        for k, v in own.items():
            base[k] = v
        tid = tenant_of(uid)
        if tid:
            # an Isolated Tenant spends its own keys: the machine's are not even in the view
            base.update(tenant_cfg(tid))
        base["_tenant"] = tid
        base["_uid"] = uid
        base["workspace"] = workspace_of(base)
        _cfgs[uid] = c = base
        # secrets this person's file still holds in clear go into THEIR vault
        from . import vault
        try:
            with as_user(uid):
                if vault.adopt(c):
                    save_user_cfg(uid, c)
        except Exception:
            pass
    return c


def workspace_problem(uid: str | None, path) -> str:
    """Why this folder cannot be this account's workspace, or ''.

    A workspace is what the Files app, a forwarded CLI's --add-dir and the agent's jail
    all start from, so choosing one must never be a way to reach a folder. An admin chooses
    freely: they can reach the machine anyway. '' is the machine itself, with no account.
    The shared-folder rules are the way to give someone a folder outside their home.
    """
    if not uid or not enabled() or is_admin(uid):
        return ""
    bad = "A workspace has to be a folder inside your own home on this machine."
    raw = str(path or "").strip()
    if not raw or "\x00" in raw:
        return bad
    real = os.path.realpath(os.path.expanduser(raw))
    home = os.path.realpath(str(home_for(uid)))
    if not real.startswith(home + os.sep):
        return bad
    from . import protected
    return bad if protected.secret(real) else ""


def workspace_of(cfg: dict) -> str:
    """The workspace this config may really use, read from the account it belongs to. A value
    somebody stored before this check, or that an admin kept when they stopped being one,
    falls back to the account's own folder rather than reaching anything."""
    cfg = cfg or {}
    uid = cfg.get("_uid") or ""
    ws = cfg.get("workspace") or ""
    return str(home_for(uid) / "workspace") if workspace_problem(uid, ws) else ws


def confine_folder(cfg: dict, path) -> str:
    """`path`, or this account's own workspace when it may not work there. Settings →
    Executors is the machine's, so its folder is not somebody else's to be handed."""
    return workspace_of(cfg) if workspace_problem((cfg or {}).get("_uid"), path) else str(path or "")


#: The keys a user owns. Everything else in the config is the machine's, and only
#: an admin may change it. Kept as one list so "what is mine" is answerable in one
#: place rather than inferred from whichever route happened to write it.
#:
#: The line is drawn at cost and blast radius, not at how personal something feels.
#: Anything that spends money or reconfigures the machine — providers and their
#: keys, the image provider, executors, the sandbox, remote access, updates,
#: components, the taint policy — is the machine's. Everything that shapes one
#: person's own working day is theirs, INCLUDING `default_model`: which model you
#: talk to is a preference, while which providers exist and what their keys are is
#: not, and a user picking a different model reaches nothing they could not
#: already reach.
USER_KEYS = ("channels", "telegram", "whatsapp", "mcp_servers", "credentials", "signin",
             # which MCP tools this person says only read (mcp_client.reads): theirs, like the servers
             "mcp_reads",
             # where this person's approvals are asked besides their screens (server.
             # approval_channels): their phones, so theirs
             "approvals",
             # the private GitHub repository their files and memory are kept in (gitkeep.py): theirs
             "github_keep",
             # the GitHub token pasted in Settings: it opens that person's repositories. It was the
             # machine's, so every account's agent could clone the admin's private ones with it.
             "github",
             # what Bento tells them there, and what they muted (goalnews.py, notices.py)
             "phone_news",
             # the limits they chose for the goals they start from now on (pursuit.set_limits)
             "goal_limits",
             "desktop", "widgets", "shortcuts", "spaces",
             "agent_name", "soul", "onboarding", "setup_complete",
             "autonomy", "default_model", "brain_fallbacks", "max_steps", "workspace",
             # the lead's other self on another agent CLI (twin.py), beside the fallbacks it joins
             "twin",
             # the window a local model was found to need (providers.learn_window): learned
             # by this person's turns, so it saves with them, as their default model does
             "ollama_windows",
             "memory", "history", "tools", "steer_queued_messages",
             # whom I trust: added registry publisher keys and the first-install
             # pins of apps I installed. Personal by the USER_KEYS test — trusting
             # a publisher costs nothing machine-wide and reconfigures nothing;
             # it decides only what MY install screen alarms about.
             "registry",
             # whom I share MY agent with: the hosted-share toggle and its minted
             # peer keys. Personal by the same test — a share serves MY skills and
             # flows out of MY store, spends nothing and reconfigures nothing
             # machine-wide. The share route finds a key's owner by searching
             # accounts, the same way a flow webhook finds its trigger's.
             "agent_share",
             # when MY Brief comes and how (brief.py schedule): my times, my phone. It
             # spends nothing unless I ask for the AI summary, which is my own call.
             "brief",
             # when MY oversight report is kept and what I'm told about (oversight.py). Mine
             # by the same test: it reads my own records and spends nothing.
             "oversight",
             # when Bento checks itself and whether it suggests things to me (selfcheck.py,
             # suggest.py). Mine: they read my own chats and missions, and what they spend is
             # two short AI calls a night on whatever brain I already use.
             "selfcheck", "suggest", "next",
             # who I am, as the Missions catalogue asks it (founder / coder /
             # consultant). A filter over which standing jobs are offered first —
             # personal by the same test: it costs nothing and reconfigures nothing.
             "persona",
             # the mailbox and the calendar the agent may read for me. Personal by
             # the strongest version of the test: a mailbox is somebody's, full stop.
             "mail", "calendar",
             # which executor profile (hands) MY master agent works with. Personal:
             # the profiles themselves live in my own database, and choosing one
             # narrows what my agent reaches, never anybody else's.
             "agent_profile",
             # how MY office playground looks and who sits in which department. Personal
             # by the character editor's argument: it costs nothing and reaches nothing.
             "office",
             # what MY company is called and what it does (company.py). The departments
             # live in `office`; the agents in my own database.
             "company",
             # my OTHER companies, each parked whole with its own office (company.py)
             "companies",
             # how MY answers are shown (stage.py): Answer BIG, and which of my apps
             # draws them. It costs nothing and reaches nothing.
             "stage",
             # the alarms I watch my devices for (devboard.py): what I want to see is mine;
             # switching anything is still device_set, asked every time
             "device_alarms",
             # who MY phone calls about an alarm nobody acknowledged, and when (alarmcall.py):
             # my own chats and one chat of mine I picked; it switches nothing
             "device_escalation",
             # which of MY companies each of my machines is for (devboard.py). Companies are
             # mine, so the mapping is; it changes what a board shows and reaches nothing.
             "device_companies",
             # whether only MY voice wakes the screen (voiceprint.py). The print is a file
             # in my own home; this is the switch for it.
             "voiceprint",
             # MY ethics check (ethics.py): whether deleting a lot of my own things is typed,
             # and the sites I proved are mine. Harm to others has no switch anywhere.
             "ethics")


def machine_view(cfg: dict) -> dict:
    """What an admin's save is allowed to write to the MACHINE file.

    Their own channels and their own theme are theirs; if they went into the
    machine file, every user created afterwards would start life with the first
    admin's Telegram token layered under their config as a default.
    """
    return {k: v for k, v in cfg.items() if k not in USER_KEYS and k not in ("_uid", "_tenant")}


def save_user_cfg(uid: str, cfg: dict) -> None:
    if not uid:
        cfgmod.save_config(cfg)
        return
    # Every writer passes here, the agent's tools included, so a value the route would
    # have refused neither stays in the live view nor reaches the file.
    if "workspace" in cfg and workspace_problem(uid, cfg["workspace"]):
        cfg["workspace"] = str(home_for(uid) / "workspace")
    # a token typed into Settings goes into THEIR vault before the file is written (vault.adopt)
    from . import vault
    try:
        with as_user(uid):
            vault.adopt(cfg)
    except Exception:
        pass
    own = {k: cfg[k] for k in USER_KEYS if k in cfg}
    # it holds their channel tokens and credentials
    cfgmod.write_private(cfg_path_for(uid), json.dumps(own, indent=2))
    from . import integrity
    integrity.noted(cfg_path_for(uid))


#: The server's own machine config, the live dict `state.machine_cfg()` returns.
#: Registered at start by `bind_machine`, so an admin's save reaches it too.
_machine: list = [None]


OWN_CHANNELS = ("telegram", "whatsapp")


def bind_machine(cfg: dict) -> None:
    _machine[0] = cfg


def machine_changed(machine: dict) -> None:
    """An admin changed something machine-wide — push it into the live views.

    Every user's config is a cached dict that was built by layering their own keys
    over the machine's. Without this, an admin adding a provider key would reach
    nobody else until the next restart, and the bug would read as "the model does
    not work for me".

    The server's machine dict is one of the live views. It was missed for a long
    time: an admin shared a folder, the save worked, and `/api/folders` (which
    reads the machine's copy) listed nothing, so the Users app showed the folder
    gone and the Terminal's jail never bound it.
    """
    live = _machine[0]
    # Each view gets its own copy, or this would undo cfg_for's: one person's nested write
    # would reach everybody again. A section already the same object stays, because the code
    # that saved may still hold it and write to it next.
    if live is not None and live is not machine:
        for k, v in machine.items():
            if k not in USER_KEYS and k not in ("_uid", "_tenant") and live.get(k) is not v:
                live[k] = copy.deepcopy(v)
    for _uid, c in _cfgs.items():
        if c is machine:
            continue
        isolated = bool(c.get("_tenant"))
        for k, v in machine.items():
            if k in USER_KEYS or k in ("_uid", "_tenant") or (isolated and k in TENANT_KEYS):
                continue
            if c.get(k) is not v:
                c[k] = copy.deepcopy(v)


def _forget(uid: str) -> None:
    _stores.pop(uid, None)
    _cfgs.pop(uid, None)
    _services.pop(uid, None)


def reset_caches() -> None:
    """Tests and factory reset: drop every cached Store and config."""
    _stores.clear()
    _cfgs.clear()
    _services.clear()


# ---------------------------------------------------------------------------
# Two descriptors, and they are what make this module small
# ---------------------------------------------------------------------------
#
# Every long-lived service in this OS — the scheduler, the toolbox, the PDP, the
# control plane, the bridges — is built once at startup and handed the machine's
# cfg and store. On a multi-user machine that pair is wrong for every request but
# one. Threading a user through every method would be a hundred signatures and one
# forgotten; so instead the ATTRIBUTE resolves, exactly as `state["store"]` does.
#
# `self.cfg = cfg` in an existing `__init__` keeps working unchanged — it goes
# through `__set__` and stores the machine's copy as the fallback.

class _ScopedCfg:
    def __get__(self, obj, cls=None):
        if obj is None:
            return self
        m = getattr(obj, "_machine_cfg", None)
        return cfg_for(machine=m) if enabled() else m

    def __set__(self, obj, value):
        obj._machine_cfg = value


class _ScopedStore:
    def __get__(self, obj, cls=None):
        if obj is None:
            return self
        return store_for() if enabled() else getattr(obj, "_machine_store", None)

    def __set__(self, obj, value):
        obj._machine_store = value


class Scoped:
    """Mix in to make `.cfg` and `.store` answer for whoever the turn belongs to."""

    cfg = _ScopedCfg()
    store = _ScopedStore()


def resolve(cfg: dict, store):
    """The (cfg, store) pair for whoever is current, given the machine's as a
    fallback. For the background loops, which take theirs as plain arguments and
    so cannot be helped by `Scoped`."""
    uid = current() if enabled() else ""
    if not uid:
        return cfg, store
    return cfg_for(uid, machine=cfg), store_for(uid)


def sweep() -> list[str]:
    """Every user id to visit in a background pass, or [''] for a single-user
    machine. One place, so a loop that forgets somebody forgets them everywhere
    rather than in one subsystem nobody thinks to check."""
    return [u["id"] for u in list_users()] if enabled() else [""]


# ---------------------------------------------------------------------------
# Services that genuinely cannot be shared
# ---------------------------------------------------------------------------
#
# Most services are stateless about WHO and only need the right cfg and store —
# `Scoped` is enough for them. Three are not: a Telegram bridge polls with one bot
# token, a WhatsApp bridge holds one linked device, an MCP manager owns live
# subprocesses. Those are one per person, built on demand.

_services: dict[str, dict] = {}
_factory = None


def set_service_factory(fn) -> None:
    """The server registers how to build a user's bridges. Kept as a callback so
    this module stays free of asyncio and HTTP — `bento job` and the TUI import it
    on a headless Pi."""
    global _factory
    _factory = fn


def services(uid: str | None = None) -> dict:
    uid = current() if uid is None else (uid or "")
    bag = _services.get(uid)
    if bag is None:
        _services[uid] = bag = (_factory(uid) if _factory else {})
    return bag


class PerUser:
    """An attribute that is this user's instance when there are users, and the one
    assigned at startup when there are not."""

    def __init__(self, name: str):
        self.name = name
        self.attr = "_" + name

    def __set_name__(self, owner, attr):
        self.attr = "_" + attr

    def __get__(self, obj, cls=None):
        if obj is None:
            return self
        if enabled():
            got = services().get(self.name)
            if got is not None:
                return got
        return getattr(obj, self.attr, None)

    def __set__(self, obj, value):
        setattr(obj, self.attr, value)


# ---------------------------------------------------------------------------
# Sharing
# ---------------------------------------------------------------------------

SHAREABLE = ("app", "agent")


def _share_dir(kind: str) -> Path:
    d = shared_root() / (kind + "s")
    d.mkdir(parents=True, exist_ok=True)
    return d


def publish(kind: str, name: str, payload: dict, by: str) -> dict:
    """Put a COPY in the shared library.

    A copy, never a link. A shared app that changes under the people using it is a
    supply-chain problem living in a filesystem — and the person who published it
    would have no idea they had shipped a change.
    """
    if kind not in SHAREABLE:
        raise ValueError(f"only {', '.join(SHAREABLE)} can be shared")
    if not (name or "").strip():
        raise ValueError("it needs a name")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")[:60] or "shared"
    rec = {"kind": kind, "name": name, "slug": slug, "by": by,
           "published_at": time.time(), "payload": payload}
    (_share_dir(kind) / f"{slug}.json").write_text(json.dumps(rec, indent=2))
    return {k: v for k, v in rec.items() if k != "payload"}


def _tenant_of_name(name: str) -> str:
    u = by_name(name or "")
    return str((u or {}).get("tenant") or "")


def _seen_here(rec: dict) -> bool:
    """Is a shared copy in the viewer's own tenant? Nothing crosses between tenants: an Isolated
    Tenant is separate from the ground up, and so is the machine's from it."""
    return _tenant_of_name(rec.get("by") or "") == tenant_of(current())


def shared(kind: str = "") -> list[dict]:
    out = []
    for k in ([kind] if kind else list(SHAREABLE)):
        for f in sorted(_share_dir(k).glob("*.json")):
            try:
                rec = json.loads(f.read_text())
            except Exception:
                continue
            if enabled() and not _seen_here(rec):
                continue
            out.append({x: rec[x] for x in ("kind", "name", "slug", "by",
                                            "published_at") if x in rec})
    return sorted(out, key=lambda r: -(r.get("published_at") or 0))


def take(kind: str, slug: str) -> dict:
    """The payload, for the caller to install into their own store."""
    f = _share_dir(kind) / f"{slug}.json"
    if not f.exists():
        raise ValueError(f"nothing shared called '{slug}'")
    rec = json.loads(f.read_text())
    if enabled() and not _seen_here(rec):
        raise ValueError(f"nothing shared called '{slug}'")
    return rec.get("payload") or {}


def unpublish(kind: str, slug: str, by: str, admin: bool = False) -> dict:
    """Only the person who shared it, or an admin, can take it back down."""
    f = _share_dir(kind) / f"{slug}.json"
    if not f.exists():
        return {"ok": False}
    try:
        rec = json.loads(f.read_text())
    except Exception:
        rec = {}
    if not admin and rec.get("by") and rec["by"] != by:
        raise ValueError("only whoever shared it, or an admin, can remove it")
    f.unlink()
    return {"ok": True}
