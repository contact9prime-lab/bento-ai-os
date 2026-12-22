"""Bento's own browser: a Chromium that Bento fetches, keeps and uses, whatever the machine has.

Asked for as "we would need chromium inside the bento". Until this, Bento drove whichever
Chromium-family browser it happened to find. A fresh server has none. The cloud image has
none. Ubuntu's `chromium` is a snap, which may not keep its profile in a hidden folder,
and Bento's home is one. On each of those the Web window, recordings, Stage pictures, app
screenshots and printed pages all said "no browser" (cdpbrowser.status).

So Bento can have a browser of its own: one build, in Bento's own folder, no root, fetched
on a person's yes and used ahead of whatever else is installed (`cdpbrowser.binary`: a
setting, then this, then the system's).

Seven rules:
- **It ships with Bento, fetched and never carried in the repository** (the owner's call,
  2026-12: "the browser in the bento must be chromium and should be shipped with it"). The
  installer gets it as one of its steps (`--no-browser` leaves it out), the cloud image is
  built with it (`BROWSER=0` leaves it out), and a machine that has none fetches it once
  at a start (`auto_due`; `browser.auto: false` or `bento browser auto off` stops that).
  The first cut asked before every download. The build is Google's
  Chrome for Testing (Chromium's source: BSD-3-Clause and others; the build itself comes
  under Google's terms, and every face says so), fetched by this machine from Google.
  The image built from this repository holds Google's build, which is whoever publishes
  that image passing it on: said in the Dockerfile and the docs.
- **Two hosts, named here** (`HOSTS`): the list of builds and the files. A download
  address read from the list is taken only when it is https on one of them and ends in
  `.zip`; a version is digits and dots. Never an address a caller, a page or a model gave.
- **Unpacked as an archive from elsewhere**: no absolute path, no `..`, a link only when
  it stays inside the folder, a ceiling on size and on files. Into `<version>.new`, tried
  there (`--version`), and only then made current: a build that will not start never takes
  the place of the one that works.
- **A build that will not start says which libraries are missing** (`missing_libs`, read
  from the loader's own answer) and the command that installs them. A bare server lacks
  what a desktop has, and "the browser did not start" tells nobody that.
- **It ages, and says so** (`STALE_DAYS`). A browser that holds signed-in sessions has to
  be current; `status()` says when to update, and `bento doctor` repeats it.
- **The machine's, admin only.** One copy per OS user, in `~/.local/share/bento/browser`,
  shared by every account here (each account's PROFILE is still its own, sealed as before).
  No agent tool installs, updates or removes it.
- **Honest about where it can't**: Linux on ARM (a Raspberry Pi) has no such build, so
  there the answer is the system's own `chromium` package, and Windows is not driven at all
  yet. `plan()` says which in a sentence.

Stdlib only, no HTTP server and no asyncio: `bento browser` works with Bento stopped.
"""
from __future__ import annotations

import contextlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlparse

INDEX = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json"
HOSTS = ("googlechromelabs.github.io", "storage.googleapis.com", "edgedl.me.gvt1.com")
CHANNEL = "Stable"
MAX_ZIP = 500 * 1024 * 1024         # a build is about 170 MB zipped
MAX_UNPACKED = 1500 * 1024 * 1024
MAX_FILES = 6000
STALE_DAYS = 45
SIZE_WORDS = "about 170 MB"
LICENCE = "Chromium's source is open (BSD-3-Clause and others). The build is Google's and comes under Google's terms"
_VERSION = re.compile(r"^\d{2,4}(\.\d{1,6}){3}$")

# What a build needs that a bare Linux server may not have: the loader's name for a
# library, and the Debian/Ubuntu package that brings it. Ubuntu 24.04 and Debian 13 renamed
# some of these with a t64 suffix (`T64`), and apt does not find `libasound2` by its old
# name there, so the name is chosen from the release this machine runs (`_pkg`).
LIBS = {
    "libnss3.so": "libnss3", "libnssutil3.so": "libnss3", "libsmime3.so": "libnss3", "libnspr4.so": "libnspr4",
    "libatk-1.0.so.0": "libatk1.0-0", "libatk-bridge-2.0.so.0": "libatk-bridge2.0-0",
    "libcups.so.2": "libcups2", "libdrm.so.2": "libdrm2", "libxkbcommon.so.0": "libxkbcommon0",
    "libXcomposite.so.1": "libxcomposite1", "libXdamage.so.1": "libxdamage1", "libXfixes.so.3": "libxfixes3",
    "libXrandr.so.2": "libxrandr2", "libgbm.so.1": "libgbm1", "libpango-1.0.so.0": "libpango-1.0-0",
    "libcairo.so.2": "libcairo2", "libasound.so.2": "libasound2", "libatspi.so.0": "libatspi2.0-0",
    "libX11.so.6": "libx11-6", "libxcb.so.1": "libxcb1", "libXext.so.6": "libxext6",
    "libdbus-1.so.3": "libdbus-1-3", "libglib-2.0.so.0": "libglib2.0-0", "libgobject-2.0.so.0": "libglib2.0-0",
    "libgio-2.0.so.0": "libglib2.0-0", "libexpat.so.1": "libexpat1", "libudev.so.1": "libudev1",
}
T64 = {"libasound2", "libatk1.0-0", "libatk-bridge2.0-0", "libcups2", "libglib2.0-0", "libatspi2.0-0"}


def _t64(release: dict | None = None) -> bool:
    """Does this release use the t64 names? Ubuntu from 24.04, Debian from 13."""
    if release is None:
        release = {}
        with contextlib.suppress(OSError):
            for ln in Path("/etc/os-release").read_text("utf-8", "replace").splitlines():
                k, _, v = ln.partition("=")
                release[k.strip()] = v.strip().strip('"')
    try:
        ver = float(re.match(r"\d+(\.\d+)?", release.get("VERSION_ID", "0")).group(0))
    except (AttributeError, ValueError):
        ver = 0.0
    who = release.get("ID", "")
    return (who == "ubuntu" and ver >= 24.04) or (who == "debian" and ver >= 13) or \
        (who not in ("ubuntu", "debian") and "ubuntu" in release.get("ID_LIKE", "") and ver >= 24.04)


def _pkg(name: str, t64: bool) -> str:
    return name + "t64" if t64 and name in T64 else name


def deps(release: dict | None = None) -> list[str]:
    """Every package a build needs, by this release's names: for an image or a server being
    prepared ahead (the Dockerfile asks for exactly this)."""
    t = _t64(release)
    return sorted({_pkg(p, t) for p in LIBS.values()} | {"fonts-liberation", "ca-certificates"})


def home() -> Path:
    """Where Bento's own browser lives: the OS user's data folder, never Bento's home (a
    backup would carry 400 MB of browser, and a restore would bring back an old one)."""
    over = os.environ.get("AGENTOS_BROWSER_DIR")
    if over:
        return Path(over)
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "bento" / "browser"


def index_url() -> str:
    return os.environ.get("AGENTOS_BROWSER_INDEX") or INDEX     # a stand-in, for tests


def _hosts() -> tuple:
    extra = os.environ.get("AGENTOS_BROWSER_HOSTS") or ""        # a stand-in's host, for tests
    return HOSTS + tuple(h.strip() for h in extra.split(",") if h.strip())


def platform_key() -> tuple[str, str]:
    """(the build's platform name, '') or ('', why there is none for this machine)."""
    mach = platform.machine().lower()
    if sys.platform.startswith("linux"):
        if mach in ("x86_64", "amd64"):
            return "linux64", ""
        return "", ("There is no such build for Linux on this kind of processor (a Raspberry Pi is one). "
                    "Install the system's own: sudo apt install chromium")
    if sys.platform == "darwin":
        return ("mac-arm64" if mach in ("arm64", "aarch64") else "mac-x64"), ""
    return "", "Bento doesn't drive a browser on Windows yet."


def _exe_in(root: Path, key: str) -> Path | None:
    """The program inside an unpacked build."""
    if key.startswith("mac"):
        for app in sorted(root.glob("*/*.app/Contents/MacOS/*")):
            if app.is_file():
                return app
        return None
    for name in ("chrome", "chrome-headless-shell"):
        for p in sorted(root.glob(f"*/{name}")):
            if p.is_file():
                return p
    return None


def _current() -> dict:
    try:
        d = json.loads((home() / "current.json").read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def installed() -> dict | None:
    """Bento's own browser as it stands: {"version", "path", "at"} or None."""
    cur = _current()
    ver = str(cur.get("version") or "")
    if not _VERSION.match(ver):
        return None
    root = home() / ver
    exe = root / str(cur.get("exe") or "")
    try:
        exe.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    if not exe.is_file() or not os.access(exe, os.X_OK):
        return None
    return {"version": ver, "path": str(exe), "at": float(cur.get("at") or 0),
            "missing": [str(x) for x in (cur.get("missing") or [])][:40]}


def binary() -> str:
    """The path to drive, '' when there is none or it cannot start here yet."""
    got = installed()
    return got["path"] if got and not got["missing"] else ""


def _fetch(url: str, dest: Path | None = None, cap: int = 2 * 1024 * 1024, progress=None) -> bytes:
    """One https GET to a host on the list, no redirects off it, under a ceiling. Returns
    the body, or writes it to `dest` and returns b''."""
    u = urlparse(url)
    local = os.environ.get("AGENTOS_BROWSER_HOSTS") and u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")
    if (u.scheme != "https" and not local) or (u.hostname or "") not in _hosts():
        raise ValueError(f"that address is not one Bento fetches its browser from ({u.hostname or url[:40]})")

    class _Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            n = urlparse(newurl)
            if n.scheme != "https" or (n.hostname or "") not in _hosts():
                raise ValueError("the download was sent somewhere else, so it was stopped")
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(_Stay)
    req = urllib.request.Request(url, headers={"User-Agent": "bento-browser-fetch"})
    try:
        r = opener.open(req, timeout=60)
    except urllib.error.HTTPError as e:
        raise ValueError(f"Bento's own browser couldn't be fetched: {u.hostname} answered {e.code}") from None
    except OSError:         # URLError is one: no network, a proxy's no, a name that doesn't resolve
        raise ValueError(f"Bento's own browser couldn't be fetched: {u.hostname} couldn't be reached") from None
    with r:
        total = int(r.headers.get("Content-Length") or 0)
        if total > cap:
            raise ValueError("the download is larger than a browser build should be")
        got, chunks = 0, []
        out = open(dest, "wb") if dest else None
        try:
            while True:
                block = r.read(1024 * 256)
                if not block:
                    break
                got += len(block)
                if got > cap:
                    raise ValueError("the download is larger than a browser build should be")
                (out.write(block) if out else chunks.append(block))
                if progress:
                    progress(got, total)
        finally:
            if out:
                out.close()
    return b"" if dest else b"".join(chunks)


def latest() -> dict:
    """The newest stable build for this machine: {"version", "url"}. Raises ValueError with
    a sentence when there is none or the list reads wrong."""
    key, why = platform_key()
    if not key:
        raise ValueError(why)
    try:
        data = json.loads(_fetch(index_url()).decode("utf-8"))
        ch = data["channels"][CHANNEL]
        ver = str(ch["version"])
        url = next(str(d["url"]) for d in ch["downloads"]["chrome"] if d.get("platform") == key)
    except (KeyError, TypeError, StopIteration, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("the list of browser builds did not read as expected") from None
    u = urlparse(url)
    local = os.environ.get("AGENTOS_BROWSER_HOSTS") and u.scheme == "http"
    if not _VERSION.match(ver) or (u.scheme != "https" and not local) or (u.hostname or "") not in _hosts() \
            or not u.path.endswith(".zip"):
        raise ValueError("the list of browser builds named a version or an address that isn't right")
    return {"version": ver, "url": url, "platform": key}


def _unpack(zpath: Path, root: Path) -> None:
    """An archive from elsewhere, unpacked inside `root` and nowhere else."""
    root.mkdir(parents=True, exist_ok=True)
    base = root.resolve()
    with zipfile.ZipFile(zpath) as z:
        infos = z.infolist()
        if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNPACKED:
            raise ValueError("the archive is larger than a browser build should be")
        for i in infos:
            name = i.filename
            if name.startswith(("/", "\\")) or ".." in Path(name).parts or ":" in name.split("/")[0]:
                raise ValueError("the archive names a file outside its own folder")
            dest = (root / name)
            try:
                dest.parent.resolve().relative_to(base)
            except ValueError:
                raise ValueError("the archive names a file outside its own folder") from None
            mode = (i.external_attr >> 16) & 0xFFFF
            if name.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if stat.S_ISLNK(mode):
                target = z.read(i).decode("utf-8", "replace")
                try:
                    (dest.parent / target).resolve().relative_to(base)
                except ValueError:
                    raise ValueError("the archive holds a link that leads outside its own folder") from None
                if os.path.isabs(target):
                    raise ValueError("the archive holds a link that leads outside its own folder")
                with contextlib.suppress(FileNotFoundError):
                    dest.unlink()
                os.symlink(target, dest)
                continue
            with z.open(i) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 256)
            os.chmod(dest, 0o755 if mode & 0o111 else 0o644)


def missing_libs(exe: str) -> list[str]:
    """The shared libraries this build asks for and the machine lacks, by the loader's own
    account. [] when it has them all, or when that can't be told (macOS, no `ldd`)."""
    if not sys.platform.startswith("linux") or not shutil.which("ldd"):
        return []
    try:
        out = subprocess.run(["ldd", exe], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return sorted({ln.split()[0] for ln in out.splitlines() if "not found" in ln and ln.split()})


def packages_for(libs: list[str], release: dict | None = None) -> list[str]:
    t = _t64(release)
    return sorted({_pkg(LIBS[x], t) for x in libs if x in LIBS})


def deps_words(libs: list[str]) -> str:
    """What to run so the build can start, as one sentence. '' when nothing is missing."""
    if not libs:
        return ""
    pk = packages_for(libs)
    names = ", ".join(libs[:6]) + (" and more" if len(libs) > 6 else "")
    if pk:
        return (f"It is here but can't start: this machine lacks {names}. "
                f"Install them with: sudo apt-get install -y {' '.join(pk)}")
    return f"It is here but can't start: this machine lacks {names}."


def _runs(exe: str) -> tuple[bool, str]:
    """Does it start? (yes, its version line) or (no, what it said)."""
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30,
                           env={**os.environ, "DBUS_SESSION_BUS_ADDRESS": "disabled:"})
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)[:200]
    return r.returncode == 0, (r.stdout or r.stderr).strip()[:200]


def install(progress=None, force: bool = False) -> dict:
    """Fetch the newest build and make it Bento's browser. Returns {"ok", "version", "path",
    "words", "missing"}. Raises ValueError with a sentence when it cannot."""
    want = latest()
    have = installed()
    if have and have["version"] == want["version"] and not force and not have["missing"]:
        return {"ok": True, "version": have["version"], "path": have["path"], "missing": [],
                "words": f"Bento's browser is already the newest ({have['version']})."}
    d = home()
    d.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(d, 0o755)
    part, new, final = d / "download.part", d / (want["version"] + ".new"), d / want["version"]
    for stale_ in (part, new):
        if stale_.is_dir():
            shutil.rmtree(stale_, ignore_errors=True)
        else:
            with contextlib.suppress(OSError):
                stale_.unlink()
    try:
        _fetch(want["url"], dest=part, cap=MAX_ZIP, progress=progress)
        _unpack(part, new)
    except zipfile.BadZipFile:
        raise ValueError("what came down was not a whole archive; try again") from None
    finally:
        with contextlib.suppress(OSError):
            part.unlink()
    exe = _exe_in(new, want["platform"])
    if not exe:
        shutil.rmtree(new, ignore_errors=True)
        raise ValueError("the archive held no browser")
    rel = str(exe.relative_to(new))
    # tried where it was unpacked, BEFORE it takes the place of the one that works
    lacks = missing_libs(str(exe))
    ok, said = (False, "") if lacks else _runs(str(exe))
    if not lacks and not ok:
        # it has its libraries and still won't start: not made current, the one before stays
        shutil.rmtree(new, ignore_errors=True)
        raise ValueError(f"the new build would not start ({said or 'no answer'}), so nothing was changed")
    if final.exists():
        shutil.rmtree(final, ignore_errors=True)
    os.replace(new, final)
    path = str(final / rel)
    before = _current().get("version")
    tmp = d / "current.json.tmp"
    tmp.write_text(json.dumps({"version": want["version"], "exe": rel, "at": time.time(),
                               "missing": lacks, "from": want["url"]}), "utf-8")
    os.replace(tmp, d / "current.json")
    for old in d.iterdir():                         # one build kept besides the current
        if old.is_dir() and _VERSION.match(old.name) and old.name not in (want["version"], before):
            shutil.rmtree(old, ignore_errors=True)
    if lacks:
        return {"ok": False, "version": want["version"], "path": path, "missing": lacks, "words": deps_words(lacks)}
    return {"ok": True, "version": want["version"], "path": path, "missing": [],
            "words": f"Bento has its own browser now ({said or want['version']})."}


def recheck() -> dict | None:
    """After libraries were installed: does it start now? Updates what is recorded."""
    cur = _current()
    got = installed()
    if not got:
        return None
    lacks = missing_libs(got["path"])
    if not lacks and not _runs(got["path"])[0]:
        lacks = got["missing"] or ["(it will not start)"]
    cur["missing"] = lacks
    tmp = home() / "current.json.tmp"
    tmp.write_text(json.dumps(cur), "utf-8")
    os.replace(tmp, home() / "current.json")
    return installed()


def remove() -> bool:
    d = home()
    if not d.is_dir():
        return False
    had = bool(installed())
    for p in d.iterdir():
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            with contextlib.suppress(OSError):
                p.unlink()
    return had


AUTO_EVERY = 6 * 3600        # how often a machine with no browser of its own tries to get one


def auto_wanted(cfg: dict | None = None) -> bool:
    """May this machine fetch its browser without being asked? Yes unless an admin said no
    (`browser.auto: false`, `bento browser auto off`). The owner's call (2026-12): Chromium
    ships with Bento, so a machine that updated into this, or whose installer could not
    reach the network, gets it at a start."""
    return ((cfg or {}).get("browser") or {}).get("auto") is not False


def auto_due(cfg: dict | None = None) -> bool:
    """Should a start fetch it now? Only when Bento has none, a build exists for this
    machine, nobody switched it off, and the last try is older than AUTO_EVERY (a machine
    with no network must not try at every start)."""
    if not auto_wanted(cfg) or installed() or not platform_key()[0]:
        return False
    mark = home() / "last-try"
    with contextlib.suppress(OSError, ValueError):
        if time.time() - float(mark.read_text().strip() or 0) < AUTO_EVERY:
            return False
    return True


def note_try() -> None:
    with contextlib.suppress(OSError):
        home().mkdir(parents=True, exist_ok=True)
        (home() / "last-try").write_text(str(time.time()))


def stale(got: dict | None = None) -> bool:
    got = got if got is not None else installed()
    return bool(got and got.get("at") and time.time() - got["at"] > STALE_DAYS * 86400)


def status(system: str = "", setting: str = "") -> dict:
    """What every face says: which browser Bento uses, whether it has its own, whether one
    could be fetched here, and the one sentence that goes with it. `system` is the browser
    found on the machine, `setting` one the person named."""
    got = installed()
    key, why_not = platform_key()
    using = "setting" if setting else "own" if got and not got["missing"] else "system" if system else "none"
    days = int((time.time() - got["at"]) / 86400) if got and got.get("at") else 0
    if got and got["missing"]:
        line = deps_words(got["missing"])
    elif using == "own":
        line = (f"Bento uses its own browser, Chromium {got['version']}"
                + (f", fetched {days} days ago. An update is due: a browser that holds your sign-ins should be current."
                   if stale(got) else "."))
    elif using == "setting":
        line = "Bento uses the browser named in its settings."
    elif using == "system":
        line = ("Bento uses the browser installed on this machine." +
                (" It can keep one of its own instead, the same on every machine." if key else ""))
    else:
        line = ("There is no browser for Bento to use, so the Web window, recordings and pictures of pages "
                "don't work yet. " + ("Bento can fetch its own." if key else why_not))
    return {"using": using, "own": got, "system": system, "can_install": bool(key), "why_not": why_not,
            "stale": stale(got), "line": line, "size": SIZE_WORDS, "licence": LICENCE,
            "source": "It is Google's Chrome for Testing build of Chromium, downloaded by this machine from Google",
            # Ubuntu's AppArmor and Chromium's sandbox: only Bento's own browser needs the rule
            "sandbox": sandbox_state((got or {}).get("exe", "")) if using == "own" else {}}


# ---- Ubuntu's AppArmor and Chromium's own sandbox ------------------------------------------
# Ubuntu 23.10 and newer refuse unprivileged user namespaces to any program without an AppArmor
# rule that allows them, and Chromium's sandbox is built on them: Bento's own browser (not the
# distribution's, which ships its rule) stops as it starts. The fix is the same kind of rule
# Ubuntu ships for Chrome, written once with the person's password. Nothing else is changed.

#: The switch Ubuntu added; "1" means programs need a rule.
USERNS_KNOB = "/proc/sys/kernel/apparmor_restrict_unprivileged_userns"
#: Where the rule goes.
APPARMOR_FILE = "/etc/apparmor.d/bento-browser"
#: Said wherever the fix is offered.
SANDBOX_FIX = "Settings → System → Browser → Let Bento's browser run, or bento browser allow"


def userns_restricted() -> bool:
    try:
        return Path(USERNS_KNOB).read_text().strip() == "1"
    except OSError:
        return False


def apparmor_rule(exe: str = "") -> str:
    """The rule: Bento's own browser (any version under its folder) may make the namespaces its
    sandbox needs, and is otherwise unconfined, as Ubuntu's own rule for Chrome is."""
    target = f"{home()}/**/chrome" if not exe or str(Path(exe).resolve()).startswith(str(home())) else str(Path(exe).resolve())
    return ("abi <abi/4.0>,\ninclude <tunables/global>\n\n"
            f"profile bento-browser {target} flags=(unconfined) {{\n  userns,\n\n"
            "  include if exists <local/bento-browser>\n}\n")


def sandbox_state(exe: str = "") -> dict:
    """Whether this machine blocks Chromium's sandbox, and whether the rule is in place."""
    restricted = userns_restricted()
    have = Path(APPARMOR_FILE).exists()
    return {"restricted": restricted, "allowed": have, "needed": restricted and not have,
            "file": APPARMOR_FILE, "rule": apparmor_rule(exe),
            "line": ("" if not restricted else
                     "AppArmor allows Bento's browser its sandbox." if have else
                     "This machine's AppArmor blocks Chromium's sandbox for Bento's browser until it has a rule.")}


def sandbox_allow(exe: str, run_root) -> tuple[bool, str]:
    """Write the rule and load it, as root, through the privilege ladder the caller hands in
    (`session._run_root`: passwordless sudo, a password prompt, then the exact commands handed
    back). Taken as an argument so this module stays free of the rest of Bento."""
    import shlex
    rule = apparmor_rule(exe)
    cmd = (f"printf '%s' {shlex.quote(rule)} > {APPARMOR_FILE} && "
           f"apparmor_parser -r {APPARMOR_FILE}")
    ok, why = run_root(["sh", "-c", cmd], "Bento's browser needs an AppArmor rule to start its sandbox")
    if ok:
        return True, "Done. Bento's browser may start its sandbox now."
    return False, (f"It needs root, and this couldn't ask for it ({why}). Run these in a terminal:\n"
                   f"  sudo tee {APPARMOR_FILE} <<'EOF'\n{rule}EOF\n  sudo apparmor_parser -r {APPARMOR_FILE}")
