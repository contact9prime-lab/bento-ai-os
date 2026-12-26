"""Install Bento on another machine on this network, over SSH, with a person's yes.

The second half of "discover the devices in the network and ask if you would like to install
on it": netscan.py finds a machine that answers SSH (a Raspberry Pi, any Linux box); this
logs in, checks what it is, and runs the real installer there with the community's
enrolment key. The new machine then comes up waiting with that key, the leader hears it
(provision.py) and sets it up as a member with an agent, without a code. One road, end to
end: plugged in → seen → asked → installed → enabled.

Four rules:

  * IT IS A PERSON'S ACT. Logging into another machine and running an installer there is
    the largest thing this OS does to anything it does not own, so it is admin only, there
    is no agent tool, and every step is a ledger row. What will be run is shown before it
    runs (`plan()`), and the check (`check()`) says what the machine is first.
  * THE PASSWORD IS KEPT ONLY WHEN THE PERSON TICKS REMEMBER, in the vault, tied to that
    machine's key (the server's `_saved_pw`). It is handed to the system's own `ssh` through
    SSH_ASKPASS from an environment variable of that one child process. Nothing writes it to
    a log or the ledger. With "let this machine in from now on", the leader's own key
    (`ensure_key`) is added to the account, and later visits need no password.
  * THE OTHER MACHINE'S KEY IS PINNED, AND A PERSON SAW IT FIRST. Bento keeps its own
    known_hosts and never logs in to a machine it has no key for (`require_pin`): anybody on
    the network can answer on a new address, and accepting whatever key it shows would hand
    it the password. So the first visit is `NewKey`, carrying the key the machine shows, and
    `pin_host` keeps it once the person said yes. A key already trusted at another address
    needs no second yes, because DHCP moves machines and the key is what they are. A
    reformatted Pi has a new key, so that refusal is `KeyChanged`, carrying both fingerprints,
    and forgetting the old key (`forget_host`) is the person's act after they compared them.
  * IT USES THE SYSTEM'S `ssh`. Python's SSH libraries are LGPL or EPL, and this project
    ships only permissive code (CLAUDE.md, Licensing); OpenSSH is on every Pi and nearly
    every Linux and Mac already. With no `ssh` here, the card says which package adds it.
"""
from __future__ import annotations

import asyncio
import os
import re
import shlex
import time
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

INSTALL_URL = "https://raw.githubusercontent.com/{repo}/master/install.sh"
CHECK_TIMEOUT = 25
INSTALL_TIMEOUT = 45 * 60          # a Pi Zero building the environment takes a while
USER_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")

# What the check runs on the other machine: read-only, one line per fact.
CHECK_SCRIPT = (
    "echo arch=$(uname -m); "
    "echo board=$(tr -d '\\0' </proc/device-tree/model 2>/dev/null); "
    "echo os=$(. /etc/os-release 2>/dev/null && echo \"$PRETTY_NAME\"); "
    "echo curl=$(command -v curl >/dev/null && echo yes || echo no); "
    "echo bento=$(test -x \"$HOME/.local/bin/bento\" -o -n \"$(command -v bento)\" && echo yes || echo no); "
    "echo free_kb=$(df -Pk \"$HOME\" | awk 'NR==2{print $4}'); "
    "echo ram_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo 2>/dev/null)"
)


class InstallError(Exception):
    """A sentence for the person."""


KEY_CHANGED = ("that machine's key is not the one seen last time, so it was refused. If it was "
               "reformatted or reinstalled, forget the old key and check it again")


class KeyChanged(InstallError):
    """ssh refused a machine whose host key is not the pinned one. Raised from `_run`, so every
    login (check, install, Secure it) says it the same way, with what is needed to decide."""

    def __init__(self, host: str, port: int = 22):
        self.host, self.port = host, int(port or 22)
        super().__init__(KEY_CHANGED)

    def facts(self) -> dict:
        return {"host": self.host, "port": self.port, "old": fingerprint(self.host, self.port),
                "new": seen_key(self.host, self.port)}


class NewKey(InstallError):
    """Bento has never seen this machine's key, and logs in to nothing until a person has."""

    def __init__(self, host: str, port: int, seen: str):
        self.host, self.port, self.seen = host, int(port or 22), seen
        super().__init__(f"Bento has not met this machine before. Its key is {seen}. "
                         f"Trust it, then try again")

    def facts(self) -> dict:
        return {"host": self.host, "port": self.port, "fingerprint": self.seen}


def _home() -> Path:
    from . import teamlink
    return teamlink.home()


def ssh_bin() -> str:
    return shutil.which("ssh") or ""


def missing() -> str:
    """'' when this machine can log into another, else what to install."""
    if not ssh_bin():
        return ("This machine has no ssh client. Install OpenSSH (on Debian or Raspberry Pi OS: "
                "sudo apt install openssh-client).")
    return ""


def key_path() -> Path:
    return _home() / "pki" / "ssh_ed25519"


def ensure_key(name: str = "") -> str:
    """This machine's own SSH key (made once, 0600) and its public half, which is what a
    person puts into Raspberry Pi Imager so the leader can reach a new Pi with no password."""
    p = key_path()
    if not p.exists():
        if not shutil.which("ssh-keygen"):
            raise InstallError(missing() or "There is no ssh-keygen here.")
        p.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(p.parent, 0o700)
        r = subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C",
                            f"bento@{name or socket.gethostname()}", "-f", str(p)],
                           capture_output=True, text=True, timeout=30)
        if r.returncode:
            raise InstallError(f"could not make this machine's SSH key: {r.stderr.strip()[:200]}")
    return Path(str(p) + ".pub").read_text().strip()


def public_key() -> str:
    try:
        return Path(str(key_path()) + ".pub").read_text().strip()
    except OSError:
        return ""


def known_hosts() -> Path:
    return _home() / "pki" / "known_hosts"


def install_url(cfg: dict | None = None) -> str:
    """Where the installer comes from: this machine's own update source, so a fork installs
    itself. `AGENTOS_INSTALL_URL` points it elsewhere (a test, a mirror)."""
    env = os.environ.get("AGENTOS_INSTALL_URL")
    if env:
        return env
    try:
        from . import updates
        repo = updates.repo_of(cfg or {})
    except Exception:
        repo = ""
    return INSTALL_URL.format(repo=repo or "contact9prime-lab/bento-ai-os")


def valid_target(host: str, user: str) -> str:
    from . import netscan
    if not USER_RE.fullmatch(str(user or "")):
        return "that is not a user name (lower-case letters, digits, - and _)"
    if not netscan.allowed(str(host or "")):
        return "Bento installs only on a machine on this network (a private address)"
    return ""


def _base(host: str, user: str, port: int, password: str) -> tuple[list, dict, str]:
    """The ssh command line and environment for one call, and a scratch dir to remove."""
    kh = known_hosts()
    kh.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ssh_bin(), "-p", str(int(port or 22)), "-o", f"UserKnownHostsFile={kh}",
           "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10",
           "-o", "ServerAliveInterval=15", "-o", "LogLevel=ERROR"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("SSH_")}
    scratch = ""
    if password:
        # SSH_ASKPASS reads the password from this child's environment and nothing else;
        # it is never written to a file. The script itself holds no secret.
        scratch = tempfile.mkdtemp(prefix=".askpass-", dir=str(kh.parent))
        os.chmod(scratch, 0o700)
        ap = Path(scratch) / "askpass"
        ap.write_text('#!/bin/sh\nprintf "%s\\n" "$BENTO_SSH_PASSWORD"\n')
        os.chmod(ap, 0o700)
        env.update(SSH_ASKPASS=str(ap), SSH_ASKPASS_REQUIRE="force", DISPLAY=env.get("DISPLAY", ":0"),
                   BENTO_SSH_PASSWORD=password)
        cmd += ["-o", "PreferredAuthentications=password,keyboard-interactive",
                "-o", "PubkeyAuthentication=no", "-o", "NumberOfPasswordPrompts=1"]
    else:
        if not key_path().exists():
            raise InstallError("type the password for that machine: this machine has no SSH key yet, so it "
                               "has nothing else to log in with")
        cmd += ["-i", str(key_path()), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes"]
    cmd += ["-T", f"{user}@{host}"]
    return cmd, env, scratch


NEW_PI_USER = ("Raspberry Pi OS has had no ‘pi’ user since 2022: use the user name you set in "
               "Raspberry Pi Imager")


def _why(stderr: str, code: int, password: bool = True) -> str:
    """ssh's refusal as a sentence. "Permission denied (publickey,password)" lists the ways
    the other machine takes a login, which tells a wrong password from a Pi that takes keys
    only (Imager's "Allow public-key authentication only")."""
    s = (stderr or "").strip()
    low = s.lower()
    if "permission denied" in low:
        m = re.search(r"permission denied \(([^)]*)\)", low)
        ways = set((m.group(1) if m else "").replace(" ", "").split(",")) - {""}
        takes_pw = not ways or bool(ways & {"password", "keyboard-interactive"})
        if not password and not takes_pw:
            return ("that machine takes SSH keys only, and this machine's key is not on it. Add this "
                    "machine's key in Raspberry Pi Imager (Settings → Network → This machine’s SSH key), "
                    "or turn password logins on there")
        if not password:
            return ("this machine's key is not on that machine. Type the password, or add this "
                    "machine's key in Raspberry Pi Imager when you flash it")
        if not takes_pw:
            return ("that machine takes SSH keys only, so a password cannot log in (Raspberry Pi "
                    "Imager's “Allow public-key authentication only”). Add this machine's key there "
                    "(Settings → Network → This machine’s SSH key), or flash it with password "
                    "authentication on")
        return "the user name or password was refused. " + NEW_PI_USER
    if "host key verification failed" in low or "remote host identification has changed" in low:
        return KEY_CHANGED
    if "connection refused" in low:
        return "nothing answers SSH there (is SSH switched on for that machine?)"
    if "timed out" in low or "no route" in low:
        return "that machine did not answer"
    return (s.splitlines()[-1][:200] if s else f"ssh stopped with code {code}")


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")


def clean_line(ln: str) -> str:
    """One line of the other machine's output, as words: its colours dropped and any other
    control character removed, because it is shown in a toast and a terminal."""
    from . import teamlink
    # a progress bar redraws its line with \r: what is on screen is the last part
    ln = next((x for x in reversed((ln or "").split("\r")) if x.strip()), "")
    return teamlink.plain(ANSI.sub("", ln).rstrip(), 300, newlines=False).strip()


def _target(host: str, port: int = 22) -> str:
    return host if int(port or 22) == 22 else f"[{host}]:{port}"


def _changed(err: str) -> bool:
    low = (err or "").lower()
    return "host key verification failed" in low or "remote host identification has changed" in low


def seen_key(host: str, port: int = 22) -> str:
    """The SHA256 fingerprint the machine shows NOW, of the same kind as the pinned one
    (ed25519 when nothing is pinned). Read with ssh-keyscan; it trusts nothing and logs in to
    nothing, it only lets the person compare before forgetting the old key."""
    types = [ln.split()[1] for ln in _pinned(host, port).splitlines()
             if ln.strip() and not ln.startswith("#") and len(ln.split()) > 2]
    kinds = [k for k in ("ed25519", "ecdsa", "rsa") if any(k in t for t in types)][:1] or ["ed25519"]
    try:
        r = subprocess.run(["ssh-keyscan", "-T", "5", "-p", str(int(port or 22)), "-t", ",".join(kinds), host],
                           capture_output=True, text=True, timeout=12)
        f = subprocess.run(["ssh-keygen", "-l", "-f", "-"], input=r.stdout, capture_output=True,
                           text=True, timeout=10)
        m = re.search(r"(SHA256:[A-Za-z0-9+/=]+)", f.stdout)
        return m.group(1) if m else ""
    except Exception:
        return ""


def _scan(host: str, port: int = 22) -> list[tuple[str, str]]:
    """What the machine shows now, best kind first: [(fingerprint, known_hosts line)]."""
    try:
        r = subprocess.run(["ssh-keyscan", "-T", "5", "-p", str(int(port or 22)), "-t", "ed25519,ecdsa,rsa", host],
                           capture_output=True, text=True, timeout=12)
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for kind in ("ed25519", "ecdsa", "rsa"):
        for ln in r.stdout.splitlines():
            parts = ln.split()
            if ln.startswith("#") or len(parts) < 3 or kind not in parts[1]:
                continue
            try:
                f = subprocess.run(["ssh-keygen", "-l", "-f", "-"], input=ln + "\n", capture_output=True,
                                   text=True, timeout=10)
            except (OSError, subprocess.SubprocessError):
                continue
            m = re.search(r"(SHA256:[A-Za-z0-9+/=]+)", f.stdout)
            if m:
                out.append((m.group(1), ln))
    return out


def _trusted_keys() -> set[str]:
    """Every key a person has trusted, at any address."""
    try:
        r = subprocess.run(["ssh-keygen", "-l", "-f", str(known_hosts())], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(re.findall(r"SHA256:[A-Za-z0-9+/=]+", r.stdout))


def _keep_line(line: str) -> None:
    kh = known_hosts()
    kh.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(kh, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(line.rstrip("\n") + "\n")


def pin_host(host: str, port: int, want: str) -> bool:
    """Keep the key a person just saw, if it is still the one the machine shows."""
    from . import netscan
    if not netscan.allowed(str(host or "")):
        raise InstallError("Bento only keeps keys for machines on this network (a private address)")
    for fp, line in _scan(host, port):
        if fp == want:
            _keep_line(line)
            return True
    return False


def require_pin(host: str, port: int = 22) -> None:
    """Before any login, and so before any password leaves. A pin is kept already, or this is a
    key a person trusted at another address (a DHCP move), or a person has to look at it."""
    if fingerprint(host, port):
        return
    shown = _scan(host, port)
    if not shown:
        raise InstallError("nothing answers SSH there (is SSH switched on for that machine?)")
    known = _trusted_keys()
    for fp, line in shown:
        if fp in known:
            _keep_line(line)
            return
    raise NewKey(host, port, shown[0][0])


def _pinned(host: str, port: int = 22) -> str:
    try:
        return subprocess.run(["ssh-keygen", "-F", _target(host, port), "-f", str(known_hosts())],
                              capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""


def forget_host(host: str, port: int = 22) -> str:
    """Drop the pinned key for one machine from Bento's own known_hosts, so the next visit
    pins the key it shows then. Returns the fingerprint forgotten ('' when none was pinned).
    ssh-keygen keeps the file as it was in known_hosts.old."""
    from . import netscan
    if not netscan.allowed(str(host or "")):
        raise InstallError("Bento only keeps keys for machines on this network (a private address)")
    old = fingerprint(host, port)
    if not old:
        return ""
    r = subprocess.run(["ssh-keygen", "-R", _target(host, port), "-f", str(known_hosts())],
                       capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise InstallError("could not forget the old key: " + (r.stderr.strip().splitlines() or ["ssh-keygen failed"])[-1][:200])
    return old


def fingerprint(host: str, port: int = 22) -> str:
    """The pinned host key's SHA256 fingerprint, after a first visit."""
    target = _target(host, port)
    try:
        r = subprocess.run(["ssh-keygen", "-l", "-F", target, "-f", str(known_hosts())],
                           capture_output=True, text=True, timeout=10)
        m = re.search(r"(SHA256:[A-Za-z0-9+/=]+)", r.stdout)
        return m.group(1) if m else ""
    except Exception:
        return ""


async def _run(host, user, port, password, remote: str, timeout: float, on_line=None,
               stdin: str | None = None) -> tuple[int, str, str]:
    """One ssh call. `stdin` is written to the remote command and closed (harden.py hands
    sudo its password this way, so it is never on a command line either)."""
    await asyncio.to_thread(require_pin, host, port)
    cmd, env, scratch = _base(host, user, port, password)
    try:
        p = await asyncio.create_subprocess_exec(*cmd, remote, env=env,
                                                 stdin=asyncio.subprocess.PIPE if stdin is not None
                                                 else asyncio.subprocess.DEVNULL,
                                                 stdout=asyncio.subprocess.PIPE,
                                                 stderr=asyncio.subprocess.PIPE)
        if stdin is not None:
            p.stdin.write(stdin.encode())
            await p.stdin.drain()
            p.stdin.close()
        out_lines: list = []

        async def pump():
            async for raw in p.stdout:
                ln = clean_line(raw.decode(errors="replace"))
                out_lines.append(ln)
                if on_line:
                    await on_line(ln)
        try:
            await asyncio.wait_for(asyncio.gather(pump(), p.wait()), timeout)
        except asyncio.TimeoutError:
            p.kill()
            raise InstallError("it took too long; nothing more was run")
        err = (await p.stderr.read()).decode(errors="replace")
        if p.returncode == 255 and _changed(err):
            raise KeyChanged(host, port)    # ssh refused before logging in: nothing ran there
        return p.returncode, "\n".join(out_lines), err
    finally:
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)


def _refused(code: int, err: str) -> bool:
    return code == 255 and "permission denied" in (err or "").lower()


async def login_run(host, user, port, password, remote: str, timeout: float, on_line=None,
                    stdin: str | None = None) -> tuple[int, str, str, str]:
    """`_run`, and when the password is refused but this machine has its own key, once more
    with the key. After Secure it a Pi takes keys only, and a person who typed the password
    they always used was told "not authenticated" while Bento's key would have got in.
    Safe for an installer too: a refused login ran nothing. Returns (code, out, err, via)."""
    code, out, err = await _run(host, user, port, password, remote, timeout, on_line, stdin)
    if password and _refused(code, err) and key_path().exists():
        code2, out2, err2 = await _run(host, user, port, "", remote, timeout, on_line, stdin)
        if code2 == 0 or not _refused(code2, err2):
            return code2, out2, err2, "key"
    return code, out, err, "password" if password else "key"


async def check(host: str, user: str, password: str = "", port: int = 22) -> dict:
    """Log in and read what the machine is. Changes nothing there."""
    if missing():
        raise InstallError(missing())
    bad = valid_target(host, user)
    if bad:
        raise InstallError(bad)
    code, out, err, via = await login_run(host, user, port, password, CHECK_SCRIPT, CHECK_TIMEOUT)
    if code != 0:
        raise InstallError(_why(err, code, bool(password)))
    facts = dict(ln.split("=", 1) for ln in out.splitlines() if "=" in ln)
    from . import teamlink

    def num(k):
        try:
            return int(facts.get(k) or 0)
        except ValueError:
            return 0
    return {"host": host, "user": user, "arch": teamlink.plain(facts.get("arch"), 20, newlines=False),
            "board": teamlink.plain(facts.get("board"), 60, newlines=False),
            "os": teamlink.plain(facts.get("os"), 60, newlines=False),
            "curl": facts.get("curl") == "yes", "bento": facts.get("bento") == "yes",
            "free_mb": num("free_kb") // 1024, "ram_mb": num("ram_kb") // 1024, "login": via,
            "host_key": fingerprint(host, port),
            "problems": problems({"curl": facts.get("curl") == "yes", "free_mb": num("free_kb") // 1024,
                                  "arch": facts.get("arch") or ""})}


def stopped_because(lines: list[str]) -> str:
    """The installer's last words, and the line that says WHY when a tool said it first: a
    git or apt "fatal:"/"error:"/"E:" line just before the installer's own ✗ line."""
    last = (lines or [""])[-1].lstrip("✗ ").strip()
    cause = next((ln.strip() for ln in reversed(lines[:-1])
                  if re.match(r"^(fatal|error|E):", ln.strip(), re.I)), "")
    out = last if not cause or cause in last else f"{last} ({cause})"
    return out[:300]


def problems(c: dict) -> list[str]:
    """What would stop the install, in sentences, before anything is run."""
    out = []
    if not c.get("curl"):
        out.append("curl is not installed there (sudo apt install curl)")
    if c.get("free_mb", 0) and c["free_mb"] < 1500:
        out.append(f"only {c['free_mb']} MB free there; Bento needs about 1.5 GB")
    if c.get("arch") and c["arch"] not in ("aarch64", "arm64", "x86_64", "amd64", "armv7l"):
        out.append(f"{c['arch']} is not a processor Bento runs on")
    return out


# The installer's own "▲ …" lines (install.sh `say`), grouped into the steps a person is
# shown while it runs. Read from what the installer printed, never guessed from the time
# taken; a line no step names leaves the step where it was. tests/test_device_install.py
# checks that every `say` in install.sh lands in one of these.
STAGES = (
    ("network", "Checking its network", ("checking the network",)),
    ("get", "Getting Bento", ("getting uv", "installing uv", "cloning Bento", "updating Bento", "reset ",
                            "a macOS window asks")),
    ("deps", "Installing what it needs", ("installing the build tools", "installing dependencies")),
    ("setup", "Setting it up", ("this machine", "checking what this machine needs", "run 'bento installer'",
                                "installed the 'bento' command", "added ", "turning on remote access",
                                "setting the port", "setting the footprint", "joining your tailnet",
                                "carrying your community", "getting Bento a browser",
                                "one thing worth adding", "adding Bento to your apps", "installing launcher", "skipping the launcher")),
    ("screen", "Getting its screen ready", ("opening Bento on this machine's screen",)),
    ("check", "Checking it starts", ("starting it once",)),
    ("start", "Starting Bento", ("starting the service", "not started", "environment check")),
)


def stages(screen: bool = False) -> list[dict]:
    """The steps shown for one install: the screen step only when it was asked for."""
    return [{"id": i, "words": w} for i, w, _ in STAGES if screen or i != "screen"]


def stage_of(line: str) -> str:
    """Which step an installer line starts, or '' for any other line."""
    t = (line or "").strip()
    if not t.startswith("▲"):
        return ""
    t = t.lstrip("▲ ").strip()
    for sid, _words, starts in STAGES:
        if any(t.startswith(x) for x in starts):
            return sid
    return ""


# The enrolment key is a credential: on a command line it can be read by any process here for the
# length of the install (`ps` is safe, and a reader can race to enrol a machine as the admin), and on
# the other machine too. So it travels on ssh's stdin into a 0600 file the installer reads and
# deletes. This line is part of the plan: what was shown is what runs, and only the key is not in it.
KEY_FILE = '"$HOME/.cache/bento-install/enroll.key"'
KEY_STAGE = f'mkdir -p "$HOME/.cache/bento-install"; (umask 077; cat > {KEY_FILE}); '


def plan(cfg: dict | None, key_text: str, authorize: bool = False, screen: bool = False) -> str:
    """The exact command that will run on the other machine: shown before it runs. `screen`
    adds --screen: Bento opens on that machine's own screen when it starts (screen.py)."""
    # No --yes: that answers yes to every OPTIONAL extra (Claude Code, Codex, a boot
    # splash…), which nobody agreed to on this consent screen. With no terminal the
    # installer installs Bento itself and only reports the extras. Found by the live run.
    flags = ["--lite", f"--enroll-file={KEY_FILE}" if key_text else "--wait"] + (["--screen"] if screen else [])
    cmd = f"curl -fsSL {shlex.quote(install_url(cfg))} | sh -s -- " + " ".join(flags)
    if authorize and not public_key():
        try:
            ensure_key()                # "let this machine in" needs this machine's key
        except InstallError:
            pass
    if authorize and public_key():
        pk = public_key()
        cmd = ("umask 077; mkdir -p ~/.ssh; grep -qxF " + shlex.quote(pk) + " ~/.ssh/authorized_keys 2>/dev/null"
               " || echo " + shlex.quote(pk) + " >> ~/.ssh/authorized_keys; " + cmd)
    repo = os.environ.get("AGENTOS_REPO")
    if repo:                      # a test or a mirror: the installer clones from here
        cmd = cmd.replace("| sh -s", f"| AGENTOS_REPO={shlex.quote(repo)} sh -s")
    return (KEY_STAGE + cmd) if key_text else cmd


def remote_command(shown: str) -> str:
    """The plan as ssh sends it: the key's file is written in the ssh session, where stdin is the
    key, and the rest runs detached from it."""
    if shown.startswith(KEY_STAGE):
        return KEY_STAGE + detached(shown[len(KEY_STAGE):])
    return detached(shown)


# The installer runs on its own there, writing to a log, and this machine follows the log.
# It ran inside the ssh session, so a dropped connection killed it: found on the owner's
# Pi 3, where starting Bento twice (the service and the installer's check) with Chromium
# showing the steps left ssh's keep-alives unanswered for 45 s, and the install died
# half-way while Bento was already running there. Now a drop is followed again from the
# line it stopped at. The plan (what the person agreed to) is unchanged inside it.
INSTALL_DIR = '"$HOME/.cache/bento-install"'
END = "== bento install ended:"
END_RE = re.compile(r"^== bento install ended: (\d+)$")
RECONNECTS = 20
RECONNECT_WAIT = 6


def follow(skip: int = 0) -> str:
    """Print the install's log from line `skip`+1 until it ends (or the installer is gone)."""
    return (f'D={INSTALL_DIR}; L="$D/install.log"; i=0; '
            'while [ ! -s "$D/install.pid" ] && [ $i -lt 40 ]; do sleep 0.5; i=$((i+1)); done; '
            f'tail -n +{int(skip) + 1} -f "$L" & T=$!; '
            f'while kill -0 "$(cat "$D/install.pid" 2>/dev/null)" 2>/dev/null && ! grep -q "^{END}" "$L"; do sleep 2; done; '
            'sleep 2; kill $T 2>/dev/null; wait $T 2>/dev/null; true')


def detached(cmd: str) -> str:
    """`cmd` run on its own there (setsid and nohup, its own pid file and log), then followed."""
    inner = f'echo $$ > {INSTALL_DIR}/install.pid; {cmd}; R=$?; rm -f {KEY_FILE}; echo "{END} $R"'
    # an earlier install still running there (pressed twice) is stopped first: two writing one
    # log garbled it. setsid made it the leader of its own group, so the group goes with it.
    return (f'D={INSTALL_DIR}; mkdir -p "$D"; O=$(cat "$D/install.pid" 2>/dev/null); '
            '[ -n "$O" ] && kill -0 "$O" 2>/dev/null && { kill -TERM -- "-$O" 2>/dev/null || kill "$O"; sleep 1; }; '
            'rm -f "$D/install.pid"; : > "$D/install.log"; '
            f'S=$(command -v setsid || true); $S nohup sh -c {shlex.quote(inner)} > "$D/install.log" 2>&1 < /dev/null & '
            + follow(0))


async def install(cfg: dict, host: str, user: str, password: str, key_text: str,
                  authorize: bool = False, port: int = 22,
                  on_line=None, screen: bool = False) -> dict:
    """Run the installer there, streaming its lines to `on_line`. Raises InstallError."""
    if missing():
        raise InstallError(missing())
    bad = valid_target(host, user)
    if bad:
        raise InstallError(bad)
    deadline = time.monotonic() + INSTALL_TIMEOUT
    seen, end, lines = [0], [None], []

    async def take(ln):
        seen[0] += 1
        m = END_RE.match(ln)
        if m:
            end[0] = int(m.group(1))
            return
        if ln:
            lines.append(ln)
        if on_line:
            await on_line(ln)
    remote = remote_command(plan(cfg, key_text, authorize, screen))
    code, out, err, via = await login_run(host, user, port, password, remote, INSTALL_TIMEOUT, take,
                                          stdin=key_text if key_text else None)
    drops = 0
    while end[0] is None and code == 255 and seen[0] and drops < RECONNECTS:
        left = deadline - time.monotonic()
        if left < RECONNECT_WAIT * 2:
            break
        drops += 1
        if on_line:
            await on_line("… the connection dropped; it carries on there, following it again")
        await asyncio.sleep(RECONNECT_WAIT)
        code, out, err, via2 = await login_run(host, user, port, "" if via == "key" else password,
                                               follow(seen[0]), left, take)
    if end[0] is not None:
        code = end[0]
    elif code == 255 and seen[0]:
        raise InstallError("the connection to it dropped and could not be made again; the install "
                           "may still be running there. Read its switches in a few minutes")
    if code != 0:
        said = [clean_line(ln) for ln in (err or "").splitlines() if clean_line(ln)]
        tail = [ln for ln in lines if ln.strip()]
        if code == 255 or not (said or tail):
            raise InstallError(_why(err, code, bool(password)))     # ssh itself failed: it never ran
        raise InstallError(f"the installer stopped: {stopped_because(said or tail)}")
    return {"ok": True, "host": host, "host_key": fingerprint(host, port),
            "authorized": bool(authorize and public_key())}
