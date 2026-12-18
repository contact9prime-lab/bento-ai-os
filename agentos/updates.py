"""Staying current: is there a new version, and may I install it?

The shape of the problem is unusual. AgentOS is not an app somebody quits and
reopens — it is a service holding conversations, a desktop drawn as a page, and
possibly the user's whole session. So "update" is three things that must all
happen, in order, or the machine ends up in a state nobody chose:

    the code on disk  ->  the running service  ->  the page on screen

Miss the second and the new code is on disk but not answering. Miss the third
and the user is looking at the old shell talking to the new server, which is the
worst of the three because it looks like it worked.

Four rules this module keeps:

- **Never without being asked.** A check is automatic; an install never is. An
  agentic OS that could silently replace its own code is a different product
  from the one somebody agreed to run, and the user's own consent model
  (`policy.py`) would be pointless if the code implementing it could rewrite
  itself overnight.
- **Refuse rather than guess.** A checkout with local edits, a detached HEAD, no
  git, no network: each gets a sentence naming what is wrong instead of a
  half-applied update. Somebody developing against their own install must not
  lose work to a version check.
- **A failed update rolls back.** The commit before the pull is recorded, and if
  the test suite does not pass against the new code the checkout goes back to
  it. A machine that cannot answer is worse than a machine one version behind.
- **The version is read, never inferred.** Local and remote are the same file at
  the same path, so comparing them cannot drift with packaging.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import subprocess
import time
from pathlib import Path

import httpx

from . import __version__

#: Where the published version lives. The repo is public, so this needs no
#: credentials — an updater that required a token would be one most installs
#: could not use.
DEFAULT_REPO = "contact9prime-lab/bento-ai-os"
RAW = f"https://raw.githubusercontent.com/{DEFAULT_REPO}"
DEFAULT_BRANCH = "master"          # HEAD on this remote; `main` is stale (see install.sh)
#: Keys a release is signed with: key id -> base64 Ed25519 public key. Deliberately EMPTY until the
#: owner mints theirs (`bento integrity keygen`, docs/security.md has the steps). A key whose
#: private half ever sat on a build machine would make "verified" mean nothing. A person may add
#: their own with `bento integrity trust`; nothing else adds one.
SIGNING_KEYS: dict[str, str] = {}

#: Files this OS rewrites on its own, which a checkout therefore "changes" without
#: anybody having edited them: `uv sync` re-resolves the lockfile on a machine whose
#: uv or platform differs from the one that wrote it, and the UI bundle is rebuilt
#: by `python -m agentos.ui.build`. Counting those as the user's work made
#: `bento update` ask to stash on EVERY run — the update's own `uv sync` dirtied
#: `uv.lock`, the next check found it, and the loop never ended. They are restored
#: from git before an update, never stashed, and never a reason to refuse.
DERIVED = ("uv.lock", "agentos/ui/index.html")

CHECK_TIMEOUT = 10.0
#: How long an install may take before we stop waiting on it. A dependency sync
#: over a slow link is the long pole; the test run after it is seconds.
APPLY_TIMEOUT = 900


def _run(args: list[str], cwd: Path | None = None, timeout: int = 60,
         env: dict | None = None) -> tuple[bool, str]:
    try:
        full_env = {**os.environ, **env} if env else None
        if args[:1] == ["git"] and cwd:
            from . import integrity
            if integrity.is_locked(cwd):   # root owns a locked checkout, and git refuses that otherwise
                args = ["git", "-c", f"safe.directory={Path(cwd).resolve()}", *args[1:]]
        p = subprocess.run(args, cwd=str(cwd) if cwd else None, capture_output=True,
                           text=True, timeout=timeout, env=full_env)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def _fresh_pyc_env() -> dict:
    """A private bytecode-cache directory for one pytest run.

    The regression gate runs the suite on the new code, then `git reset --hard`
    to the old code and runs it again. Those two checkouts can land in the SAME
    second, and git stamps the restored file with the checkout time — so Python,
    which decides a `.pyc` is fresh by comparing that mtime, happily reuses the
    bytecode it just compiled from the NEW source while running the OLD source.
    The old code then "fails" a test it actually passes, and the gate mistakes a
    real regression for a pre-existing failure. A fresh `PYTHONPYCACHEPREFIX` per
    run points each invocation at an empty cache, so every import compiles from
    the source actually on disk. Found the hard way, in exactly this file's tests.
    """
    import tempfile
    return {"PYTHONPYCACHEPREFIX": tempfile.mkdtemp(prefix="agentos-pyc-")}


def current() -> str:
    return __version__


def parse(v: str) -> tuple:
    """'0.2.10-rc1' -> (0, 2, 10). Trailing labels are ignored for ordering: a
    release and its candidate are the same version as far as "is there something
    newer" is concerned, and pretending to a total order over arbitrary suffixes
    is how a machine decides a release is older than itself."""
    nums = re.findall(r"\d+", (v or "").split("-")[0].split("+")[0])
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote: str, local: str) -> bool:
    return parse(remote) > parse(local)


def conf(cfg: dict) -> dict:
    # `cfg or {}` threw an EMPTY dict away: an empty config is falsy, so every
    # setting written through conf() landed in a copy nobody kept.
    if cfg is None:
        cfg = {}
    c = cfg.setdefault("updates", {})
    c.setdefault("enabled", True)          # checking is on; installing still asks
    c.setdefault("repo", DEFAULT_REPO)     # owner/name on GitHub — a fork, to test one
    c.setdefault("branch", DEFAULT_BRANCH)
    c.setdefault("check_interval_hours", 24)
    c.setdefault("last_check", 0.0)
    c.setdefault("last_seen", "")          # the newest version we have told them about
    c.setdefault("last_mark", "")          # version + newest waiting commit, told once
    c.setdefault("last_behind", 0)         # commits waiting at the last check
    c.setdefault("last_on_branch", "")     # the branch the checkout was on then
    c.setdefault("skipped", "")            # a version the user said no to
    return c


# ------------------------------------------------------------------ the source

def parse_repo(text: str) -> str:
    """`owner/name` from anything somebody would paste: the bare pair, a GitHub
    URL with or without `.git`, or an SSH remote. Empty when it is none of those,
    so a typo is refused rather than fetched from."""
    t = (text or "").strip()
    m = (re.match(r"^(?:https?://)?(?:www\.)?github\.com[/:]([^/\s]+)/([^/\s#?]+?)(?:\.git)?/?$", t)
         or re.match(r"^git@github\.com:([^/\s]+)/([^/\s]+?)(?:\.git)?$", t)
         or re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$", t))
    if not m:
        return ""
    owner, name = m.group(1), m.group(2)
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner) or not re.match(r"^[A-Za-z0-9_.-]+$", name):
        return ""
    return f"{owner}/{name}"


def repo_of(cfg: dict) -> str:
    return parse_repo(conf(cfg).get("repo") or "") or DEFAULT_REPO


def raw_base(cfg: dict) -> str:
    return f"https://raw.githubusercontent.com/{repo_of(cfg)}"


def remote_url(cfg: dict) -> str:
    return f"https://github.com/{repo_of(cfg)}.git"


def remote_name(cfg: dict) -> str:
    """The git remote updates pull from. `origin` for the repository this was
    installed from; a fork gets its own, named after its owner, so switching back
    is one setting and the checkout keeps both."""
    repo = repo_of(cfg)
    if repo == DEFAULT_REPO:
        return "origin"
    owner = repo.split("/", 1)[0]
    return "fork-" + re.sub(r"[^A-Za-z0-9_.-]", "-", owner).lower()


def ensure_remote(cfg: dict, root: Path | None = None) -> tuple[bool, str]:
    """Make the fork's remote exist and point at the fork. `origin` is never
    touched: it is what the install came from, and rewriting it would turn
    "test a fork" into "silently move this machine onto a fork"."""
    root = root or install_dir()
    name = remote_name(cfg)
    if name == "origin" or not root:
        return True, ""
    url = remote_url(cfg)
    ok, have = _run(["git", "remote", "get-url", name], cwd=root)
    if not ok:
        ok, out = _run(["git", "remote", "add", name, url], cwd=root)
        return (True, f"added remote {name} → {url}") if ok else (False, out[:200])
    if have.strip() != url:
        ok, out = _run(["git", "remote", "set-url", name, url], cwd=root)
        return (True, f"remote {name} now → {url}") if ok else (False, out[:200])
    return True, ""


def set_source(cfg: dict, repo: str | None = None, branch: str | None = None) -> dict:
    """Point updates at a repository and/or branch. Persisted in config, so the
    watcher, Settings and `bento update` all follow the same fork; `bento update
    --official` puts it back. Returns what is now tracked."""
    c = conf(cfg)
    if repo is not None:
        got = parse_repo(repo)
        if not got:
            raise ValueError(f"'{repo}' is not a GitHub repository — use owner/name or a github.com URL")
        c["repo"] = got
    if branch is not None:
        b = branch.strip()
        if not b or not re.match(r"^[A-Za-z0-9_./-]+$", b) or b.startswith("-"):
            raise ValueError(f"'{branch}' is not a branch name")
        c["branch"] = b
    # a new source is a new question — forget what the old one was told
    c["last_mark"] = ""
    c["last_behind"] = 0
    return {"repo": repo_of(cfg), "branch": c.get("branch") or DEFAULT_BRANCH,
            "remote": remote_name(cfg)}


# ---------------------------------------------------------------- fetching

# The same repository over HTTPS, for a fetch whose SSH key is the problem. Handed to git as
# configuration in the environment (git 2.31+), so nothing in the checkout is rewritten and
# `origin` stays what the install came from. A test points HTTPS_BASE at a folder.
SSH_PREFIXES = ("git@github.com:", "ssh://git@github.com/")
HTTPS_BASE = "https://github.com/"
_REASON = re.compile(r"denied|not found|no such|could not resolve|timed out|refused|unable to access", re.I)


def https_env() -> dict:
    """Added after whatever settings the environment already hands git this way, never over them."""
    try:
        base = max(0, int(os.environ.get("GIT_CONFIG_COUNT") or 0))
    except ValueError:
        base = 0
    env = {"GIT_CONFIG_COUNT": str(base + len(SSH_PREFIXES)), "GIT_TERMINAL_PROMPT": "0"}
    for i, pre in enumerate(SSH_PREFIXES):
        env[f"GIT_CONFIG_KEY_{base + i}"] = f"url.{HTTPS_BASE}.insteadOf"
        env[f"GIT_CONFIG_VALUE_{base + i}"] = pre
    return env


def git_reason(out: str) -> str:
    """The line of git's answer that says why: the refusal when there is one, else its
    `fatal:` line, else the last line. "no network, or the branch is gone" was said for a
    key file that did not exist."""
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    for want in (lambda ln: _REASON.search(ln) and not ln.lower().startswith("please"),
                 lambda ln: ln.lower().startswith(("fatal:", "error:"))):
        for ln in lines:
            if want(ln):
                return ln[:200]
    return (lines[-1] if lines else "git gave no reason")[:200]


def _same_repo_over_ssh(cfg: dict, root: Path, remote: str) -> bool:
    """Is this remote the repository updates track, reached over SSH? Only then is HTTPS
    the same source by another road. A remote that names anything else is left alone."""
    ok, url = _run(["git", "remote", "get-url", remote], cwd=root)
    url = url.strip() if ok else ""
    for pre in SSH_PREFIXES:
        if url.startswith(pre):
            name = url[len(pre):].strip("/")
            name = name[:-4] if name.endswith(".git") else name
            return name.lower() == repo_of(cfg).lower()
    return False


def fetch_env(cfg: dict, root: Path, remote: str, what: str, timeout: int = 120) -> tuple[bool, str, dict]:
    """`git fetch remote what`, and once more over HTTPS when SSH is what failed.

    Reported with a server stuck four versions back: its checkout fetched over SSH with a
    key file that did not exist, so every update stopped at the download while a second
    copy on the same machine kept updating. A public repository needs no key to read.
    Returns (worked, words, env): `words` is how it was fetched or git's reason, `env` is
    what a child updater of that checkout needs to fetch the same way."""
    ok, out = _run(["git", "fetch", remote, what], cwd=root, timeout=timeout)
    if ok:
        return True, "", {}
    why = git_reason(out)
    if not _same_repo_over_ssh(cfg, root, remote):
        return False, why, {}
    env = https_env()
    ok, out2 = _run(["git", "fetch", remote, what], cwd=root, timeout=timeout, env=env)
    if ok:
        return True, f"fetched over HTTPS, because SSH was refused ({why})", env
    return False, f"{why}; over HTTPS: {git_reason(out2)}", {}


def fetch(cfg: dict, root: Path, remote: str, what: str, timeout: int = 120) -> tuple[bool, str]:
    ok, words, _ = fetch_env(cfg, root, remote, what, timeout)
    return ok, words


# ---------------------------------------------------------------- where we live

def install_dir() -> Path | None:
    """The git checkout this code is running from, if it is one.

    A pip/wheel install has no checkout and cannot be updated this way; it says
    so rather than pretending, because `git pull` in a site-packages directory
    is the kind of thing that half-works and then cannot be explained.
    """
    root = Path(__file__).resolve().parent.parent
    return root if (root / ".git").exists() else None


def local_changes(root: Path | None = None) -> list[dict]:
    """The tracked files this checkout has changed, as `[{code, path}]`.

    `can_apply` already knows they exist — it counts them to refuse. What it could
    not say is WHICH, and "1 uncommitted change(s)" is not something anyone can act
    on without leaving the command and running git themselves. That gap is the
    whole reason the refusal read as a dead end rather than a decision.

    Tracked files only, for the same reason the gate counts only those: an
    untracked file is not work a fast-forward can clobber.
    """
    root = root or install_dir()
    if not root:
        return []
    ok, out = _run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root)
    if not ok:
        return []
    changed = []
    for line in out.splitlines():
        # Split on whitespace rather than at a fixed column: `_run` strips its
        # output, so the FIRST line has lost the leading space of a ` M` code and
        # the rest have not — a column offset gets one of the two wrong, and the
        # one it gets wrong is the file the user is being asked about.
        parts = line.strip().split(None, 1)
        if len(parts) != 2:
            continue
        code, path = parts
        # `R old -> new` names two paths; the new one is the file as it stands.
        changed.append({"code": code, "path": path.split(" -> ")[-1].strip()})
    return changed


def derived_changes(root: Path | None = None) -> list[str]:
    """Which of the changed tracked files are ones this OS rewrites itself."""
    return [c["path"] for c in local_changes(root) if c["path"] in DERIVED]


def own_changes(root: Path | None = None) -> list[dict]:
    """The changed tracked files that ARE somebody's work — everything that is
    not in `DERIVED`. This is the list an update may refuse over."""
    return [c for c in local_changes(root) if c["path"] not in DERIVED]


def restore_derived(root: Path | None = None) -> list[str]:
    """Put the derived files back to what git has. Nothing of the user's is in
    them — the lockfile is re-resolved by `uv sync` and the bundle by the build —
    so this is the one `checkout --` the updater is allowed to do."""
    root = root or install_dir()
    if not root:
        return []
    done = []
    for path in derived_changes(root):
        if _run(["git", "checkout", "--", path], cwd=root)[0]:
            done.append(path)
    return done


def stash_local(root: Path | None = None, message: str = "") -> tuple[bool, str]:
    """Park the local work so an update can land on a clean tree. Never discards.

    A stash is the one answer to "update on top of my edits" that loses nothing:
    the work is still in the repository, `git stash pop` brings it back, and if it
    conflicts with what was pulled, git says so at pop time rather than silently
    merging. Discarding is deliberately not offered here — refusing is recoverable,
    a `checkout --` is not.
    """
    root = root or install_dir()
    if not root:
        return False, "this copy is not a git checkout, so there is nothing to stash"
    if not local_changes(root):
        # `git stash push` exits 0 on a clean tree having stashed nothing, and
        # saying "get them back with stash pop" after that sends the user to
        # somebody else's stash — or to an empty list, wondering what was lost.
        return True, "nothing of yours to stash — the checkout is already clean"
    msg = message or f"agentos: parked by `bento update` at {time.strftime('%Y-%m-%d %H:%M')}"
    ok, out = _run(["git", "stash", "push", "-m", msg], cwd=root)
    if not ok:
        return False, f"could not stash your changes: {out[:200]}"
    # Trust the tree, not the exit code: `git stash push` exits 0 having stashed
    # nothing when there was nothing to stash, and an update that proceeds on that
    # answer is the pull-over-your-work this exists to prevent.
    left = local_changes(root)
    if left:
        return False, (f"{len(left)} change(s) are still uncommitted after stashing — "
                       f"nothing was updated")
    return True, f"stashed your changes — get them back with: git -C {root} stash pop"


def can_apply(cfg: dict, switch: bool = False) -> tuple[bool, str]:
    """May an update be installed right now? Returns (ok, why not).

    `switch` is the `--switch` flag: the caller is willing to have the checkout
    moved onto the tracked branch, so being on another one is not a refusal."""
    root = install_dir()
    if not root:
        return False, ("This copy was not installed from git, so it cannot update itself. "
                       "Reinstall with the installer, or update however you installed it.")
    from . import integrity, oldpi
    old = oldpi.state()
    if old["too_old"]:
        # a newer version's dependencies have no wheel here; say it before pulling anything
        return False, old["line"]
    if integrity.is_locked(root):
        return False, ("The code is locked, so this user can't change it. Run bento integrity unlock, "
                       "update, then bento integrity lock.")
    ok, _ = _run(["git", "--version"])
    if not ok:
        return False, "git is not available on this machine."
    # `--untracked-files=no` matters more than it looks. An UNTRACKED file is not
    # work a fast-forward can clobber — git will not touch it — but almost every
    # real checkout has some: __pycache__, an editor backup, a stray log, a tool's
    # dotfolder. Counting those as "uncommitted changes" made the machine this was
    # written on permanently un-updatable, and it would have done the same to most
    # installs. If an incoming commit does add a file at that path the merge fails
    # on its own, cleanly, having changed nothing — which is the honest place for
    # that collision to be reported.
    ok, out = _run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root)
    if not ok:
        return False, f"could not read the checkout: {out[:200]}"
    # Only the user's OWN edits refuse. A rewritten lockfile or a rebuilt bundle
    # (DERIVED) is restored by `apply`, not stashed, and not a reason to stop.
    own = own_changes(root)
    if own:
        n = len(own)
        return False, (f"There are {n} uncommitted change(s) to tracked files in {root}. "
                       f"Updating would pull on top of your own work, so it is refused — "
                       f"commit or stash them first. `bento update` names them and offers "
                       f"to stash them for you.")
    ok, branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    want = conf(cfg).get("branch") or DEFAULT_BRANCH
    if not ok:
        return False, "could not read which branch the checkout is on"
    if branch.strip() != want and not switch:
        return False, (f"The checkout is on '{branch.strip() or 'an unknown ref'}', not "
                       f"'{want}'. `bento update --apply --switch` checks it out for you, "
                       f"or change the update branch (`bento update --branch …`).")
    return True, ""


# ------------------------------------------------------------------- the check

def git_state(cfg: dict, limit: int = 20) -> dict:
    """What the CHECKOUT knows: which branch it is on, which one updates track,
    and exactly how many commits are waiting on it.

    This exists because the version file lied by omission. `agentos/VERSION` is
    written by hand at a release; between releases it does not move, so a machine
    could be twenty commits behind the branch it tracks and be told, truthfully
    about the file and uselessly about the code, that it was up to date. Git
    already knows the answer — this asks it.

    Blocking: it fetches. Callers on the event loop must use a thread.
    """
    remote = remote_name(cfg)
    out = {"root": "", "on_branch": "", "tracks": conf(cfg).get("branch") or DEFAULT_BRANCH,
           "repo": repo_of(cfg), "remote": remote,
           "behind": 0, "ahead": 0, "commits": [], "error": ""}
    root = install_dir()
    if not root:
        # Not a git install. Not an error — it simply has no second source of
        # truth, and the version comparison is all it can do.
        return out
    out["root"] = str(root)
    ok, branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    out["on_branch"] = branch.strip() if ok else ""
    want = out["tracks"]
    ok, why = ensure_remote(cfg, root)
    if not ok:
        out["error"] = f"could not set up the remote for {out['repo']}: {why}"
        return out
    got, why = fetch(cfg, root, remote, want)
    if not got:
        out["error"] = f"could not fetch {remote}/{want} ({out['repo']}): {why}"
        return out
    def count(rng: str) -> int:
        # Counted the way `commits()` LISTS: non-merges, falling back to the full
        # count when merges are all there is. A number that does not match the
        # list under it is how "2 changes waiting" appeared above nothing.
        for args in (["--count", "--no-merges", rng], ["--count", rng]):
            ok, n = _run(["git", "rev-list", *args], cwd=root)
            try:
                got = int(n.strip()) if ok else 0
            except ValueError:
                got = 0
            if got:
                return got
        return 0

    out["behind"] = count(f"HEAD..{remote}/{want}")
    out["ahead"] = count(f"{remote}/{want}..HEAD")
    if out["behind"]:
        out["commits"] = commits("HEAD", f"{remote}/{want}", limit=limit, root=root)
    return out


async def check(cfg: dict, force: bool = False) -> dict:
    """Is there anything newer? Never raises: a machine with no network must not
    have a broken Settings page.

    TWO sources, because they answer for different installs. The published
    `VERSION` file is the only thing a pip/wheel install can compare against; the
    checkout's own git is the only thing that knows about commits between
    releases. An update is available if EITHER says so — reporting only the file
    is how "up to date" survived twenty pushed commits.
    """
    c = conf(cfg)
    now = time.time()
    state = {"current": current(), "latest": "", "update_available": False,
             "notes": "", "checked_at": c.get("last_check") or 0.0, "error": "",
             # git's half, always present so no caller has to branch on its absence
             "on_branch": "", "tracks": c.get("branch") or DEFAULT_BRANCH,
             "repo": repo_of(cfg), "remote": remote_name(cfg),
             "behind": 0, "ahead": 0, "commits": [], "mismatch": False, "mark": ""}
    if not force and not c.get("enabled", True):
        state["error"] = "update checks are switched off"
        return state
    branch = c.get("branch") or DEFAULT_BRANCH
    # The checkout first, in a thread: `git fetch` is a blocking subprocess and
    # awaiting it on the loop stalls every request and every turn.
    g = await asyncio.to_thread(git_state, cfg, 20)
    state.update({k: g[k] for k in ("on_branch", "tracks", "behind", "ahead", "commits")})
    # On another branch, the version file at the tip of the tracked one is not a
    # statement about this code. Say which branch we are on rather than comparing
    # against something the checkout is not following — that mismatch is itself
    # the answer to "why does it say up to date after I pushed".
    state["mismatch"] = bool(g["root"] and g["on_branch"] and g["on_branch"] != branch)
    git_error = g["error"]
    try:
        async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
            r = await client.get(f"{raw_base(cfg)}/{branch}/agentos/VERSION")
            r.raise_for_status()
            latest = r.text.strip().splitlines()[0].strip()
    except httpx.HTTPStatusError as e:
        latest = ""
        state["error"] = (f"the '{branch}' branch does not publish a version file "
                          f"(HTTP {e.response.status_code}) — nothing to compare against")
    except Exception as e:
        latest = ""
        state["error"] = f"could not reach the update server ({type(e).__name__})"
    if latest and not re.match(r"^\d+(\.\d+)*", latest or ""):
        latest = ""
        state["error"] = "the update server returned something that is not a version"
    c["last_check"] = now
    # Remembered so the instant path (`GET /api/update` with no check) can still
    # say "8 changes waiting, as of the last look" instead of "up to date" —
    # answering from a cache that only held a version number was the same lie in
    # a cheaper place.
    c["last_behind"] = state["behind"]
    c["last_on_branch"] = state["on_branch"]
    state["checked_at"] = now
    state["latest"] = latest
    # EITHER source may say yes. A version bump is the release; commits waiting on
    # the tracked branch are the code — and between releases only the second one
    # moves, which is most of the time.
    # ...but never backwards. A tracked branch whose version is OLDER than this copy (a test
    # branch followed once, while master moved on) has commits this copy lacks, and taking
    # them is a downgrade: reported on 0.100.96 as "0.100.77 available".
    state["older"] = bool(latest and is_newer(current(), latest))
    c["last_older"] = state["older"]
    state["update_available"] = bool((latest and is_newer(latest, current()))
                                     or (state["behind"] and not state["older"]))
    # Two half-failures, reported rather than blended: the version file could not
    # be read, or the checkout could not be fetched. Either alone still leaves a
    # usable answer, so the check does not bail on the first one.
    if git_error and not state["error"]:
        state["error"] = git_error
    elif git_error:
        state["error"] += f"; {git_error}"
    # Release notes only when there IS a release. The published changelog's top
    # entry describes the version at the branch tip — which, when the version has
    # not moved, is the one already installed: notes for what you are running,
    # printed as if they were arriving.
    if latest and is_newer(latest, current()):
        base = raw_base(cfg)
        state["notes"] = await (_notes(branch) if base == RAW else _notes(branch, base))
    # What "we already told them about this" means. The version alone was the key,
    # so once a version had been announced no amount of new commits under it could
    # ever be announced again — which is the same bug as "up to date", wearing the
    # watcher's clothes.
    state["mark"] = f"{latest or current()}@{(state['commits'] or [{}])[0].get('hash', '')}"
    return state


def entries(text: str, limit: int = 3) -> list[dict]:
    """Split a changelog into its most recent entries.

    Shared by the update card (which reads the PUBLISHED changelog to say what a
    new version would bring) and the About tab (which reads the LOCAL one to say
    what this build already has). Same parser, so the two can never describe the
    same release differently.
    """
    head = re.compile(r"^#{2,}\s+(.*)$")
    out: list[dict] = []
    cur: dict | None = None
    for ln in (text or "").splitlines():
        m = head.match(ln)
        if m:
            if cur:
                out.append(cur)
                if len(out) >= limit:
                    break
            cur = {"title": m.group(1).strip(), "body": []}
            continue
        if cur is not None:
            cur["body"].append(ln)
    if cur and len(out) < limit:
        out.append(cur)
    # One exit, so a truncated list is finished the same way a complete one is —
    # the early return left `body` as a list of lines for every caller that
    # asked for fewer entries than the file has.
    for e in out:
        e["body"] = "\n".join(e["body"]).strip()
    return out


def local_notes(limit: int = 3) -> list[dict]:
    """What this build contains, from the changelog on disk."""
    root = install_dir() or Path(__file__).resolve().parent.parent
    try:
        return entries((root / "CHANGELOG.md").read_text(), limit)
    except OSError:
        return []


async def _notes(branch: str, base: str = RAW) -> str:
    """The top of the changelog — what this version actually changes.

    "A new version is available" is not a reason to restart the machine you are
    working on; what changed is. Best-effort: no changelog, no card copy, and
    the update still offers itself.
    """
    try:
        async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
            r = await client.get(f"{base}/{branch}/CHANGELOG.md")
            r.raise_for_status()
    except Exception:
        return ""
    # The first heading BELOW the title is the newest entry; everything until the
    # next one is what changed. Matched by depth rather than by "## " exactly,
    # because this project's changelog uses "### " and a literal prefix check
    # silently returned the title and nothing else.
    head = re.compile(r"^#{2,}\s")
    out, started = [], False
    for ln in r.text.splitlines():
        if head.match(ln):
            if started:
                break
            started = True
        if started:
            out.append(ln)
            if len(out) > 40:
                break
    return "\n".join(out).strip()[:1500]


# ------------------------------------------------------------------- the install

def commits(a: str, b: str, limit: int = 20, root: Path | None = None) -> list[dict]:
    """The commits between two revisions, newest first.

    The changelog nobody has to remember to write. CHANGELOG.md is still read for
    the published release notes, but it is a file somebody maintains by hand, so
    on any branch that is not a tagged release it says nothing about what is
    actually arriving. Git already knows.

    Merges are skipped: a merge commit's subject is "Merge pull request #11",
    which is true and tells you nothing about what changed. The commits it brought
    in are in the range anyway.
    """
    root = root or install_dir()
    if not root or not a or not b or a == b:
        return []
    sep, rec = "\x1f", "\x1e"
    fmt = f"--pretty=format:%h{sep}%s{sep}%an{sep}%ct{rec}"
    n = f"-{max(1, int(limit))}"
    ok, out = _run(["git", "log", "--no-merges", n, fmt, f"{a}..{b}"], cwd=root)
    if not ok:
        return []
    # Nothing but merges separates the two? Then show the merges. Dropping them
    # unconditionally is right when they sit alongside the commits they brought —
    # "Merge pull request #14" tells you nothing the real commits do not — but a
    # checkout that is two merge commits behind was then told "2 changes waiting"
    # above an empty list, which reads as the update system being broken. Between
    # a useless subject and no answer at all, the subject wins.
    if not out.strip():
        ok, out = _run(["git", "log", n, fmt, f"{a}..{b}"], cwd=root)
        if not ok:
            return []
    rows = []
    for chunk in out.split(rec):
        parts = chunk.strip().strip("\n").split(sep)
        if len(parts) < 4 or not parts[0]:
            continue
        try:
            when = int(parts[3])
        except ValueError:
            when = 0
        # The subject only. A body in this repo runs to forty lines of reasoning,
        # which is right in `git log` and wrong in a list of what an update brings.
        rows.append({"hash": parts[0], "title": parts[1][:160],
                     "author": parts[2][:60], "at": when})
    return rows


async def pending(cfg: dict, limit: int = 20) -> list[dict]:
    """What an update WOULD bring, straight from the branch it would pull.

    Fetches, because "what is waiting for me" cannot be answered from a checkout
    that has not looked. It never merges — this is the read half, and it stays
    safe to call from a status route.
    """
    root = install_dir()
    if not root:
        return []
    branch = conf(cfg).get("branch") or DEFAULT_BRANCH
    remote = remote_name(cfg)
    ensure_remote(cfg, root)
    if not fetch(cfg, root, remote, branch)[0]:
        return []
    return commits("HEAD", f"{remote}/{branch}", limit=limit, root=root)


def tip_release(cfg: dict) -> dict:
    """Is what an update would install a signed release? Fetches and says, moving nothing."""
    from . import integrity
    root = install_dir()
    if not root:
        return {"state": "unsigned"}
    branch = conf(cfg).get("branch") or DEFAULT_BRANCH
    remote = remote_name(cfg)
    ensure_remote(cfg, root)
    if not fetch(cfg, root, remote, branch)[0]:
        return {"state": "unsigned", "error": "could not fetch"}
    fetch(cfg, root, remote, integrity.TAG_REFSPEC)
    return integrity.release_state(root, _run(["git", "rev-parse", f"{remote}/{branch}"], cwd=root)[1].strip())



def in_the_way(root: Path, ref: str) -> dict:
    """Untracked files at paths the update would add, split into those identical to
    what arrives (`same`, safe to clear) and those that differ (`differ`, a person's).
    Paths come from git and are relative to the checkout."""
    same, differ = [], []
    ok, out = _run(["git", "diff", "--name-only", "--diff-filter=A", "HEAD", ref], cwd=root, timeout=60)
    if not ok:
        return {"same": same, "differ": differ}
    for rel in out.splitlines():
        rel = rel.strip()
        p = root / rel
        if not rel or not p.is_file() or p.is_symlink():
            continue
        if _run(["git", "ls-files", "--error-unmatch", "--", rel], cwd=root)[0]:
            continue                                  # tracked here: not this case
        mine = _run(["git", "hash-object", "--", rel], cwd=root)[1].strip()
        theirs = _run(["git", "rev-parse", f"{ref}:{rel}"], cwd=root)[1].strip()
        (same if mine and mine == theirs else differ).append(rel)
    return {"same": same, "differ": differ}

def security_words(waiting: list[str], during: list[str]) -> dict:
    """What an update says about the security watcher: a hold already in place, locked files that
    changed before it, and any its own migration changed without telling the watcher. Bento's own
    migrations note what they change (integrity.noted), so `during` is a bug in a migration and is
    said as one, with the way out. Lines are empty when there is nothing to say."""
    from . import holdclear, integrity
    held = integrity.held()
    lines = []
    if held:
        lines.append("Security: agents are stopped (" + str(held.get("reason") or "a locked file changed")[:120]
                     + "). Settings → Permissions → Security, or bento integrity accept.")
    if waiting:
        lines.append("Security: changed before this update and not yet looked at: " + ", ".join(waiting[:5]))
    if during:
        lines.append("Security: this update changed " + ", ".join(during[:5]) + " without telling the "
                     "watcher. That's a bug in the update; accept it in Settings → Permissions → Security.")
    retired = [f for f in list(waiting) + list(during) + list((held or {}).get("files") or [])
               if integrity.retired_key(f)]
    if retired:
        lines.append("  " + ", ".join(dict.fromkeys(retired)) + ": Bento's own upgrade retired "
                     "this key, so accepting it is one tap and needs no code.")
    with contextlib.suppress(Exception):
        if held and holdclear.picture().get("kind") == holdclear.SETTLED and not retired:
            lines.append("  The files are back to normal, so accepting is one tap.")
    return {"held": bool(held), "waiting": waiting, "during": during, "lines": lines}


# How much an update checks before it stands. "quick" is the default everywhere: the new code
# starts and a few fast tests pass. "full" is the whole suite (minutes, and long on a Pi), "none"
# only the start-up and migration every update does anyway.
TEST_LEVELS = ("none", "quick", "full")
QUICK_TESTS = ("tests/test_ui_build.py", "tests/test_gate_hardening.py", "tests/test_suite_home.py")


def tests_level(run_tests) -> str:
    """`run_tests` as a level: a level's name, or the old True (full) and False (none)."""
    if isinstance(run_tests, str):
        return run_tests if run_tests in TEST_LEVELS else "quick"
    return "full" if run_tests else "none"


async def apply(cfg: dict, run_tests: bool | str = "quick", log=None, switch: bool = False,
                need_verified: bool = False, allow_unsigned: bool = False) -> dict:
    """`_apply` on a worker thread. Every step is a blocking subprocess (git, uv, the
    whole test suite for minutes), and run on the server's loop they froze it: the
    page sat on "Updating…", nothing answered, and the suite's own CLI tests timed out
    against the frozen server, which the gate then read as the update's fault. `log`
    is called from that thread, so a caller on a loop must hop back with
    `call_soon_threadsafe`."""
    import asyncio

    from . import integrity

    def marked():
        # The watcher waits while the code moves, then checks what `rebaseline` recorded.
        with integrity.updating():
            return _apply(cfg, run_tests, log, switch, need_verified, allow_unsigned)
    return await asyncio.to_thread(marked)


def _apply(cfg: dict, run_tests: bool | str = "quick", log=None, switch: bool = False,
           need_verified: bool = False, allow_unsigned: bool = False) -> dict:
    """Pull, sync dependencies, verify, and report what to do next.

    Restarting is deliberately NOT done here. This function's caller owns the
    order — the HTTP response has to reach the browser before the service that
    is sending it goes away, or the page never learns the update succeeded and
    shows a network error for something that worked.
    """
    def say(msg):
        if log:
            log(msg)

    ok, why = can_apply(cfg, switch=switch)
    if not ok:
        return {"ok": False, "error": why}
    root = install_dir()
    branch = conf(cfg).get("branch") or DEFAULT_BRANCH
    remote = remote_name(cfg)
    ref = f"{remote}/{branch}"

    # A rewritten lockfile or a rebuilt bundle is not the user's work: put it
    # back rather than pulling over it or asking anybody to stash it.
    restored = restore_derived(root)
    if restored:
        say("restored " + ", ".join(restored) + " (rewritten by this machine, not your edits)")

    got, before = _run(["git", "rev-parse", "HEAD"], cwd=root)
    if not got:
        return {"ok": False, "error": f"could not read the current commit: {before[:200]}"}
    before = before.strip()

    ok, why = ensure_remote(cfg, root)
    if not ok:
        return {"ok": False, "error": f"could not set up the remote for {repo_of(cfg)}: {why}"}
    say(f"fetching {ref}…")
    ok, how = fetch(cfg, root, remote, branch, timeout=180)
    if not ok:
        return {"ok": False, "error": f"fetch failed: {how}"}
    if how:
        say(how)

    # Is what arrived signed? Asked here, before anything moves. A signature that fails is
    # refused whoever asks. Unsigned is a person's call and never an automatic update's.
    from . import integrity
    fetch(cfg, root, remote, integrity.TAG_REFSPEC)
    tip = _run(["git", "rev-parse", ref], cwd=root)[1].strip()
    release = integrity.release_state(root, tip)
    if release["state"] == "bad-signature":
        integrity.secevents.flag("integrity.unsigned", f"{ref} {tip[:12]}: its signature does not check",
                                 source=repo_of(cfg))
        return {"ok": False, "release": release, "error": (
            f"The update from {repo_of(cfg)} carries a signature that does not check, "
            "so it was not installed. Nothing changed.")}
    if release["state"] != "verified":
        if need_verified:
            return {"ok": False, "needs_person": True, "release": release, "error": (
                "This update is not signed, so it waits for a person to ask for it.")}
        if release.get("pinned") and not allow_unsigned:
            return {"ok": False, "release": release, "error": (
                "This update is not signed by a key this machine trusts, so it was not installed. "
                "Wait for a signed release, or run bento update --apply --allow-unsigned yourself.")}
        say("this update is not signed" + ("" if release.get("pinned") else
                                           ": no release key is pinned on this machine yet"))
    else:
        say(f"signed by {release.get('key_id')} ({release.get('tag')})")

    switched = ""
    ok, on = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    if ok and on.strip() != branch:
        # Only with `switch`: can_apply refused otherwise. `-B` creates or resets
        # the LOCAL branch of that name to the remote's tip — on a clean tree,
        # which can_apply has already required.
        say(f"switching from '{on.strip()}' to '{branch}'…")
        ok, out = _run(["git", "checkout", "-B", branch, ref], cwd=root, timeout=120)
        if not ok:
            return {"ok": False, "error": f"could not check out {ref}: {out[-400:]}"}
        switched = on.strip()

    # A file the update adds may already sit here untracked: copied in by hand to try
    # a change early, or left by an earlier attempt. git refuses the fast-forward
    # over it ("untracked working tree files would be overwritten"), and the page
    # showed that refusal raw. One that is byte for byte what arrives is no loss, so
    # it goes; one that differs is somebody's, so it stops the update in a sentence.
    clash = in_the_way(root, ref)
    if clash["differ"]:
        names = ", ".join(clash["differ"][:6]) + (" and more" if len(clash["differ"]) > 6 else "")
        return {"ok": False, "in_the_way": clash["differ"], "error": (
            f"Some files in {root} are not part of this copy, and the update brings files with the "
            f"same names but different content: {names}. Move or delete them, then try again. "
            "Nothing changed.")}
    for rel in clash["same"]:
        with contextlib.suppress(OSError):
            (root / rel).unlink()
    if clash["same"]:
        say(f"cleared {len(clash['same'])} untracked file(s) identical to what the update brings")

    say("applying…")
    # --ff-only: an update is meant to be what upstream published, not a merge
    # somebody has to resolve on a machine they are not sitting at.
    ok, out = _run(["git", "merge", "--ff-only", ref], cwd=root, timeout=120)
    if not ok:
        return {"ok": False, "error": (f"could not fast-forward to {ref}: "
                                       f"{out[-400:]}")}

    def rollback(reason: str) -> dict:
        _run(["git", "reset", "--hard", before], cwd=root, timeout=120)
        return {"ok": False, "rolled_back": True, "from": before[:8],
                "error": f"{reason} — rolled back to {before[:8]}, nothing changed."}

    if release["state"] == "verified" and integrity.digest_of(integrity.hash_tree(root)) != release.get("digest"):
        return rollback("the code that arrived does not match its signature")

    changed = _run(["git", "diff", "--name-only", before, "HEAD"], cwd=root)[1].splitlines()
    if any(f in ("pyproject.toml", "uv.lock") for f in changed):
        say("updating dependencies…")
        # --frozen: install exactly what the lockfile says and do NOT rewrite it.
        # A plain `uv sync` re-resolves on a machine whose uv differs from the one
        # that wrote the lock, leaves uv.lock modified, and the next `bento
        # update` finds "1 uncommitted change" and asks to stash — every time.
        ok, tried = install_deps(root)
        if not ok:
            return rollback("dependencies could not be installed — " + "; ".join(tried))
        restore_derived(root)          # whatever the sync rewrote is not the user's

    # Every home on the machine — the machine's and each account's — brought up to the
    # new code NOW, in a fresh process: this one imported the old code, and the new
    # migrations are only in the files just pulled (agentos/migrate.py says why this
    # cannot be left to whichever request touches a person's database first).
    # The security watcher, asked at the moment of updating rather than discovered afterwards as
    # a stopped machine. What was already waiting is said; what the migration itself changed
    # without telling the watcher is said too, and is not adopted: a window in which any locked
    # file change is taken as the update's would be a window anybody could use.
    waiting = integrity.pending_home()
    say("bringing every account up to date…")
    ok, out = _run([_python(root), "-m", "agentos", "migrate"], cwd=root, timeout=APPLY_TIMEOUT)
    for line in (out or "").strip().splitlines()[-12:]:
        if line.strip():
            say("  " + line.strip())
    if not ok:
        return rollback(f"the new version could not update every account: {out[-300:]}")
    security = security_words(waiting, [f for f in integrity.pending_home() if f not in waiting])
    for line in security["lines"]:
        say(line)

    level = tests_level(run_tests)
    if level != "none":
        say("checking the new version starts…")
        ok, out = _run([_python(root), "-c", "import agentos.server"], cwd=root, timeout=APPLY_TIMEOUT,
                       env=_fresh_pyc_env())
        if not ok:
            return rollback(f"the new version doesn't start: {out[-300:]}")
    if level == "quick":
        # The few tests that say the new code can serve this machine: the page it will send
        # parses and matches its sources, the permission gate decides as it should, and the
        # tests run in a home of their own. Seconds, where the whole suite took minutes on a
        # laptop and much longer on a Pi (reported as "update with the tests takes a long time").
        here = [t for t in QUICK_TESTS if (Path(root) / t).exists()]
        if not here:
            say("this copy has no tests to run, so the check was that it starts")
            ok, out = True, ""
        else:
            say("a quick check…")
            ok, out = _run([_python(root), "-m", "pytest", *here, "-q", "--tb=line",
                            "-p", "no:cacheprovider"], cwd=root, timeout=APPLY_TIMEOUT,
                           env=_fresh_pyc_env())
        if not ok:
            failed = _failed_nodes(out)
            if not failed:
                return rollback(f"the new version could not run its quick check: {out[-300:]}")
            regressions = _regressions_only(root, before, ref, failed, say)
            if regressions is None:
                return rollback("could not verify the update against the previous "
                                "version (git state) — nothing changed")
            if regressions:
                return rollback("the update fails its quick check: " + ", ".join(sorted(regressions)[:8]))
    if level == "full":
        # Code that cannot pass its own tests must not become the code answering
        # turns — but "its own tests" has to mean the tests the UPDATE affected,
        # not every test in a developer suite that also runs on this machine.
        # A test can fail here for reasons the update never touched: pytest's
        # temp dir resolves under a system directory on a Mac, a cloud-provider
        # test needs an API this box cannot reach, a browser test needs a
        # browser. Rolling the update back for those strands the machine on old
        # code forever, for something the update did not cause. `bento update`
        # rolling back on a Mac with "fails its own tests" pointing at a folder
        # nobody would share is exactly how this was reported.
        #
        # So the gate is REGRESSION-only: run the suite, and if anything fails,
        # ask whether it also failed BEFORE the update. A test that was already
        # red on this machine is not the update's fault; only a test the update
        # turned from green to red is.
        say("verifying…")
        ok, out = _run([_python(root), "-m", "pytest", "tests/", "-q", "--tb=line",
                        "-p", "no:cacheprovider"], cwd=root, timeout=APPLY_TIMEOUT,
                       env=_fresh_pyc_env())
        if not ok:
            failed = _failed_nodes(out)
            if not failed:
                # non-zero with nothing parseable is a crash or a collection error
                # in the new code itself — that IS the update's fault.
                return rollback(f"the new version could not run its tests: {out[-300:]}")
            say(f"{len(failed)} test(s) failed — checking whether the update caused them…")
            regressions = _regressions_only(root, before, ref, failed, say)
            if regressions is None:
                return rollback("could not verify the update against the previous "
                                "version (git state) — nothing changed")
            if regressions:
                return rollback("the update turns passing tests red: "
                                + ", ".join(sorted(regressions)[:8])
                                + (f" (+{len(regressions) - 8} more)" if len(regressions) > 8 else ""))
            say(f"all {len(failed)} failing test(s) failed on the previous version "
                f"too — the update did not cause them, so it stands")

    after = _run(["git", "rev-parse", "HEAD"], cwd=root)[1].strip()
    if after != before:
        # Kept so this update can be taken back later (`rollback`): where it came
        # from, including the branch when it switched one, and what it arrived at.
        _record({"at": time.time(), "from": before, "to": after,
                 "from_branch": switched or branch, "to_branch": branch,
                 "from_version": current(), "to_version": _version_on_disk(root) or "",
                 "source": f"{repo_of(cfg)} @ {branch}"})
    if after != before or switched:
        # The one path that moves the watcher's baseline: the update that just finished.
        integrity.rebaseline(root, by="update", update={
            **{k: release.get(k) for k in ("state", "key_id", "tag", "sig", "digest") if release.get(k)},
            "commit": after, "version": _version_on_disk(root) or ""})
    # What was actually pulled, from git rather than from a file somebody has to
    # remember to write. Computed AFTER the merge, so it describes what landed
    # rather than what was expected to.
    return {"ok": True, "from": before[:8], "to": after[:8],
            "changes": commits(before, after, limit=20, root=root),
            "version": _version_on_disk(root) or current(),
            "unchanged": after == before and not switched,
            "files": len(changed), "restored": restored, "switched": switched,
            "release": release["state"], "security": security,
            "source": f"{repo_of(cfg)} @ {branch}"}


# ------------------------------------------------------------------- rollback
#
# A successful update used to be one-way: the automatic rollback above only fires when
# the new code fails its own tests, and a person who updated, tried it and did not like
# it had to find the old commit in git by hand. Reported as "there is no option to
# update and roll back here". Each installed update is now recorded, and the newest one
# can be taken back while it is still what the checkout holds.

HISTORY_KEEP = 10


def _history_path() -> Path:
    from . import config as _cfg              # read at call time: tests move the home
    return Path(_cfg.AGENTOS_HOME) / "update-history.json"


def history() -> list[dict]:
    import json
    try:
        got = json.loads(_history_path().read_text())
        return [e for e in got if isinstance(e, dict) and e.get("from") and e.get("to")]
    except Exception:
        return []


def _record(entry: dict) -> None:
    import json
    h = (history() + [entry])[-HISTORY_KEEP:]
    try:
        p = _history_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(h, indent=1))
    except OSError:
        pass                                 # an unwritable home never fails an update


def last_update(root: Path | None = None) -> dict | None:
    """The update this checkout can take back: the newest recorded one that has not
    been rolled back and whose result is still what HEAD is. Anything else (a pull by
    hand, a commit on top) is not ours to undo, and saying so beats resetting it."""
    root = root or install_dir()
    h = [e for e in history() if not e.get("rolled_back")]
    if not root or not h:
        return None
    ok, head = _run(["git", "rev-parse", "HEAD"], cwd=root)
    e = h[-1]
    return e if ok and head.strip() == e["to"] else None


async def rollback(cfg: dict, log=None) -> dict:
    """Take the last update back: the checkout returns to the commit (and branch) it
    was on before, dependencies follow the lockfile there, and updates track that
    branch again. The data stays as it is: migrations only ever add, so the older code
    reads a database the newer one touched. Restarting is the caller's, as in apply."""
    from . import integrity
    with integrity.updating():
        return _rollback(cfg, log)


def _rollback(cfg: dict, log=None) -> dict:
    from . import integrity

    def say(msg):
        if log:
            log(msg)
    root = install_dir()
    if not root:
        return {"ok": False, "error": "This copy was not installed from git, so it cannot roll back."}
    if integrity.is_locked(root):
        return {"ok": False, "error": "The code is locked. Run bento integrity unlock first."}
    e = last_update(root)
    if not e:
        return {"ok": False, "error": "There is no update to roll back. The code here is not "
                                      "the result of the last update this machine installed."}
    if own_changes(root):
        return {"ok": False, "error": "There are uncommitted changes of your own in the checkout. "
                                      "Commit or stash them first, then roll back."}
    restore_derived(root)
    head = _run(["git", "rev-parse", "HEAD"], cwd=root)[1].strip()
    ok, on = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    back = e.get("from_branch") or on.strip()
    say(f"going back to {e['from'][:8]}" + (f" on '{back}'" if back != on.strip() else "") + "…")
    if back != on.strip():
        ok, out = _run(["git", "checkout", "-B", back, e["from"]], cwd=root, timeout=120)
    else:
        # the branch itself moves back: the update was a fast-forward of it
        ok, out = _run(["git", "reset", "--hard", e["from"]], cwd=root, timeout=120)
    if not ok:
        return {"ok": False, "error": f"could not go back to {e['from'][:8]}: {out[-300:]}"}
    changed = _run(["git", "diff", "--name-only", head, "HEAD"], cwd=root)[1].splitlines()
    if any(f in ("pyproject.toml", "uv.lock") for f in changed):
        say("putting the dependencies back…")
        ok, tried = install_deps(root)
        if not ok:
            say("the dependencies could not be put back: " + "; ".join(tried))
        restore_derived(root)
    if back != (conf(cfg).get("branch") or DEFAULT_BRANCH):
        conf(cfg)["branch"] = back           # the panel should agree with the checkout
    h = history()
    for x in h:
        if x.get("to") == e["to"] and x.get("from") == e["from"]:
            x["rolled_back"] = time.time()
    try:
        import json
        _history_path().write_text(json.dumps(h, indent=1))
    except OSError:
        pass
    integrity.rebaseline(root, by="rollback", update={"state": "unsigned", "commit": e["from"]})
    return {"ok": True, "from": head[:8], "to": e["from"][:8], "branch": back,
            "version": _version_on_disk(root) or "", "was": e.get("to_version") or "",
            "files": len(changed)}


def _failed_nodes(pytest_out: str) -> set[str]:
    """The test node ids pytest reported as FAILED or ERROR, from `-q` output.

    Parsed from the short summary lines (`FAILED tests/x.py::name - reason`)
    rather than an exit code, because the gate needs to know WHICH tests failed,
    not merely that some did.
    """
    nodes: set[str] = set()
    for line in (pytest_out or "").splitlines():
        m = re.match(r"^(?:FAILED|ERROR)\s+(\S+)", line.strip())
        if m and "::" in m.group(1):
            nodes.add(m.group(1))
    return nodes


def _blob_exists(root: Path, rev: str, path: str) -> bool:
    """Did this file exist at that revision? A test whose FILE is new cannot have
    passed before the update, so it is not a regression — it is new behaviour the
    dev CI already vetted, and blocking on it here would strand the machine."""
    return _run(["git", "cat-file", "-e", f"{rev}:{path}"], cwd=root)[0]


def _regressions_only(root: Path, before: str, ref: str,
                      failed: set[str], say) -> set[str] | None:
    """Of the tests that failed on the NEW code, which passed on the OLD code.

    Those — and only those — are the update's fault. Leaves the checkout back on
    the new code when it returns (so `apply` can continue), or on the old code
    only if it could not re-apply, in which case it returns None to signal that
    the caller must roll back and refuse. Returns a (possibly empty) set of
    regressed node ids otherwise.
    """
    # A test whose file is new to this update never passed before it: not a
    # regression. Only the ones in files that already existed can be compared.
    comparable = {n for n in failed if _blob_exists(root, before, n.split("::")[0])}
    new_only = failed - comparable

    if comparable:
        say("running the previous version to compare…")
        if not _run(["git", "reset", "--hard", before], cwd=root, timeout=120)[0]:
            return None
        # Run EXACTLY the failed nodes on the old code. Anything that also fails
        # here was already broken on this machine.
        _ok, old_out = _run([_python(root), "-m", "pytest", *sorted(comparable),
                             "-q", "--tb=no", "-p", "no:cacheprovider"],
                            cwd=root, timeout=APPLY_TIMEOUT, env=_fresh_pyc_env())
        old_failed = _failed_nodes(old_out)
        # back to the new code so the update can proceed
        if not _run(["git", "merge", "--ff-only", ref], cwd=root, timeout=120)[0]:
            return None
        regressions = comparable - old_failed
    else:
        regressions = set()

    if new_only:
        # Said, never silent: a new test failing on this machine is tolerated, but
        # the operator should be able to see it happened.
        say(f"note: {len(new_only)} newly added test(s) fail here and are new to this "
            f"update, so they are not treated as regressions")
    return regressions


UV_HOMES = ("~/.local/bin", "~/.cargo/bin", "/opt/homebrew/bin", "/usr/local/bin")


def _uv() -> str:
    """uv, found where it installs itself — not only on this process's PATH.

    The desktop's Update button runs inside the server, and a server started at login
    (a LaunchAgent, a systemd unit) has a PATH without ~/.local/bin, which is where
    uv's own installer puts it. `uv` by bare name was "not found" there, on a machine
    that had it — the first of the three failures behind "No module named pip"."""
    import shutil
    from .mcp_client import _extended_path
    return shutil.which("uv", path=_extended_path()) or ""


def _last_line(out: str) -> str:
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    return (lines[-1] if lines else "no output")[:200]


def install_deps(root: Path) -> tuple[bool, list[str]]:
    """Install exactly what the new code needs, into the checkout's own venv.
    (ok, [what each attempt said]).

    Every attempt's reason is kept, because the one that matters is rarely the last:
    shown only the last, a machine whose uv could not be found reported the pip
    fallback's "No module named pip" — true, and no help at all. The venv is uv's, and
    uv does not put pip in a venv, so pip is tried only after `ensurepip` gives it one.
    """
    tried: list[str] = []
    uv = _uv()
    if uv:
        # a 32-bit Pi has no SQLCipher wheel and its Python may report aarch64, so the marker in
        # pyproject alone doesn't skip it: its databases stay plain and say so (dbcrypt.py)
        skip: list[str] = []
        try:
            from . import oldpi
            if oldpi.facts()["arm32"]:
                skip = ["--no-install-package", "sqlcipher3"]
        except Exception:
            pass
        # --frozen: install exactly what the lockfile says and do NOT rewrite it.
        # A plain `uv sync` re-resolves on a machine whose uv differs from the one
        # that wrote the lock, leaves uv.lock modified, and the next `bento
        # update` finds "1 uncommitted change" and asks to stash — every time.
        ok, out = _run([uv, "sync", "--frozen", *skip], cwd=root, timeout=APPLY_TIMEOUT)
        if ok:
            return True, []
        tried.append(f"uv sync --frozen: {_last_line(out)}")
        ok, out = _run([uv, "sync", *skip], cwd=root, timeout=APPLY_TIMEOUT)
        if ok:
            return True, tried
        tried.append(f"uv sync: {_last_line(out)}")
    else:
        tried.append("uv was not found (looked on PATH and in " + ", ".join(UV_HOMES) +
                     ") — install it with `curl -LsSf https://astral.sh/uv/install.sh | sh`, "
                     "or run `bento update` from a terminal where `uv` works")
    py = _python(root)
    has_pip, _ = _run([py, "-m", "pip", "--version"], cwd=root)
    if not has_pip:
        # a uv venv: give it pip from the interpreter's own bundle (no network)
        ok, out = _run([py, "-m", "ensurepip", "--upgrade"], cwd=root, timeout=APPLY_TIMEOUT)
        if not ok:
            tried.append(f"pip: this venv has none, and ensurepip could not add it ({_last_line(out)})")
            return False, tried
    ok, out = _run([py, "-m", "pip", "install", "-e", "."], cwd=root, timeout=APPLY_TIMEOUT)
    if ok:
        return True, tried
    tried.append(f"pip install: {_last_line(out)}")
    return False, tried


def _python(root: Path) -> str:
    """The interpreter to run the checkout's tests with.

    Windows puts the venv's Python in `Scripts\\python.exe`, POSIX in
    `bin/python` — looking only under `bin/` meant every Windows update fell
    through to `python3`, which is not even a command on a default Windows box,
    so the verify gate could never launch pytest and the update rolled back with
    "could not run its tests". The fallback is `sys.executable` — the interpreter
    running THIS process, which by definition exists and carries AgentOS's own
    dependencies (pytest among them) — rather than a `python3` that may not.
    """
    import sys

    cand = (root / ".venv" / "Scripts" / "python.exe") if os.name == "nt" \
        else (root / ".venv" / "bin" / "python")
    if cand.exists():
        return str(cand)
    return sys.executable or "python3"


def _version_on_disk(root: Path) -> str:
    try:
        return (root / "agentos" / "VERSION").read_text().strip()
    except OSError:
        return ""


async def watch(cfg, store, broadcast, save_config) -> None:
    """Check on a schedule and tell the desktop when there is something new.

    Announced ONCE per version, not once per check: a card that reappears every
    day for a version somebody already declined is how people learn to dismiss
    cards without reading them.
    """
    await asyncio.sleep(90)                 # let the machine finish starting
    while True:
        try:
            c = conf(cfg)
            hours = max(1, int(c.get("check_interval_hours") or 24))
            due = time.time() - float(c.get("last_check") or 0) >= hours * 3600
            if c.get("enabled", True) and due:
                res = await check(cfg)
                # Keyed on the MARK (version + newest waiting commit), not on the
                # version: between releases the version does not move, so a
                # version key announced once and then never again.
                mark = res.get("mark") or res["latest"]
                if res["update_available"] and mark not in (c.get("skipped"),
                                                            c.get("last_mark")):
                    c["last_mark"] = mark
                    c["last_seen"] = res["latest"] or res["current"]
                    n = res.get("behind") or 0
                    store.log("system", f"update available: {res['latest'] or res['current']}"
                                        + (f", {n} commit(s) waiting" if n else "")
                                        + f" (running {res['current']})")
                    await broadcast({"type": "update", **res})
                save_config(cfg)
        except Exception as e:                 # never let the loop die
            with_store = getattr(store, "log", None)
            if with_store:
                store.log("error", f"update check: {type(e).__name__}: {e}")
        await asyncio.sleep(3600)
