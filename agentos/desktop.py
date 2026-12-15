"""Native desktop integration: run AgentOS as an app window, install launcher + service.

Cross-platform:
  Linux   — .desktop launcher + systemd user service + XDG autostart
  macOS   — app bundle in ~/Applications + LaunchAgents (server at login, app at login)
  Windows — Start Menu shortcut + Startup-folder entries

`agentos app`      — open the UI in its own window (no browser chrome). Starts the
                     server in-process if one isn't already running.
`agentos install`  — launcher + background service so the server starts on boot/login.
`agentos uninstall`— remove both.
"""

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import brand
from . import config as cfgmod

APP_ID = "agentos"
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")

# --- Linux artifacts ---------------------------------------------------------------
DESKTOP_FILE = Path.home() / ".local/share/applications" / f"{APP_ID}.desktop"
ICON_FILE = Path.home() / ".local/share/icons/hicolor/scalable/apps" / f"{APP_ID}.svg"
SERVICE_FILE = Path.home() / ".config/systemd/user" / f"{APP_ID}.service"
AUTOSTART_FILE = Path.home() / ".config/autostart" / f"{APP_ID}-app.desktop"

# --- macOS artifacts ---------------------------------------------------------------
MAC_SERVER_LABEL = f"com.{APP_ID}.server"
MAC_APP_LABEL = f"com.{APP_ID}.app"
MAC_SERVER_PLIST = Path.home() / "Library/LaunchAgents" / f"{MAC_SERVER_LABEL}.plist"
MAC_APP_PLIST = Path.home() / "Library/LaunchAgents" / f"{MAC_APP_LABEL}.plist"
MAC_APP_BUNDLE = Path.home() / "Applications" / "AgentOS.app"

# --- Windows artifacts --------------------------------------------------------------
_WIN_APPDATA = Path(os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming")))
WIN_STARTUP_DIR = _WIN_APPDATA / "Microsoft/Windows/Start Menu/Programs/Startup"
WIN_STARTMENU_DIR = _WIN_APPDATA / "Microsoft/Windows/Start Menu/Programs"
WIN_SERVER_VBS = WIN_STARTUP_DIR / f"{APP_ID}-server.vbs"
WIN_APP_VBS = WIN_STARTUP_DIR / f"{APP_ID}-app.vbs"
WIN_SHORTCUT = WIN_STARTMENU_DIR / "AgentOS.lnk"

ICON_SVG = brand.icon(128)   # the launcher icon on Linux: Bento's mark (agentos/brand.py)

BROWSERS = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
            "brave-browser", "microsoft-edge", "vivaldi"]

MAC_BROWSER_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
]

WIN_BROWSER_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
]


def find_browser() -> str | None:
    """Path to a chromium-based browser for app-window mode, or None."""
    candidates: list[str] = []
    if IS_MAC:
        home_apps = [str(Path.home() / p.lstrip("/")) for p in MAC_BROWSER_PATHS]
        candidates += MAC_BROWSER_PATHS + home_apps
    if IS_WIN:
        candidates += WIN_BROWSER_PATHS
    for c in candidates:
        if Path(c).exists():
            return c
    return next((shutil.which(b) for b in BROWSERS if shutil.which(b)), None)


def _port() -> int:
    return cfgmod.load_config().get("port", 8321)


def where_it_answers(port: int) -> list[str]:
    """Every address this machine really answers on, as lines to print.

    `http://127.0.0.1:{port}` was hardcoded into the install and status output. On a
    box configured for `bind: 0.0.0.0` that is not wrong — loopback does answer — but
    it is the whole truth only on a loopback-only machine, and somebody who has just
    set up a server to be reachable reads it as "my bind setting was ignored". It is
    the one line they check to find out whether the thing they configured took effect.

    Loopback comes first regardless, because it is the address that always works and
    the one to click on the machine itself.
    """
    from . import config as cfgmod
    from . import remote as remotemod

    lines = [f"http://127.0.0.1:{port}"]
    try:
        cfg = cfgmod.load_config()
        host = remotemod.bind_host(cfg)          # loopback unless remote is really on
        if not remotemod.is_loopback(host):
            lines.append(f"bound to {host} — also reachable at:")
            lines += [f"  {a}" for a in remotemod.lan_addresses(port)]
        elif not remotemod.is_loopback((cfg.get("remote") or {}).get("bind") or ""):
            # A `bind` is configured and is NOT being used, because remote access is
            # off. That is the correct, deliberate behaviour — `bind_host()` refuses
            # to leave loopback without a lock — but the setting sitting in
            # config.json says otherwise, and the only way to discover which one won
            # was to compare `cat config.json` against this line and guess. Say it.
            lines.append(f"loopback only — remote.bind is "
                         f"{(cfg.get('remote') or {}).get('bind')}, but remote access "
                         f"is off, so it is not in use")
            lines.append("  turn it on:  bento remote --on --passphrase '<something long>'")
    except Exception:
        pass                                      # a display nicety must never break a start
    return lines


def _server_up(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6):
            return True
    except OSError:
        return False


def _start_server_thread(port: int):
    import uvicorn
    # proxy_headers off for the reason given in __main__.serve
    config = uvicorn.Config("agentos.server:app", host="127.0.0.1", port=port, log_level="warning",
                            proxy_headers=False, forwarded_allow_ips="")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(60):
        if _server_up(port):
            return
        time.sleep(0.25)
    print("warning: server did not come up within 15s", file=sys.stderr)


def app_mode():
    """Open AgentOS as its own desktop window."""
    port = _port()
    started_here = False
    if not _server_up(port):
        print("▲ starting AgentOS server…")
        _start_server_thread(port)
        started_here = True
    url = f"http://127.0.0.1:{port}"
    # With the server in this process the window is its child, which peercheck refuses: it comes with a
    # ticket for a session cookie instead. Harmless when the server is somebody else's.
    from . import remote as remotemod
    url = remotemod.ticket_url(url)

    browser = find_browser()
    if browser:
        profile = cfgmod.AGENTOS_HOME / "appwindow"
        profile.mkdir(parents=True, exist_ok=True)
        # true fullscreen (hides the host top bar / taskbar). --start-maximized would keep them,
        # so it must NOT be combined with --start-fullscreen.
        args = [browser, f"--app={url}", f"--user-data-dir={profile}",
                "--start-fullscreen", f"--class={APP_ID}", "--no-first-run",
                "--no-default-browser-check"]
        if os.environ.get("AGENTOS_KIOSK") == "1":
            args = [browser, f"--app={url}", f"--user-data-dir={profile}",
                    "--kiosk", f"--class={APP_ID}", "--no-first-run"]
        proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()   # keep the in-process server alive while the window is open
        return

    try:
        import webview  # pywebview, optional
        window_kwargs = dict(width=1500, height=900, background_color="#0b0d10")
        webview.create_window("AgentOS", url, **window_kwargs)
        webview.start()
        return
    except ImportError:
        pass

    print(f"No chromium-based browser or pywebview found — opening {url} in the default browser.")
    import webbrowser
    webbrowser.open(url)
    if started_here:
        print("Server keeps running; Ctrl-C to stop.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass


def _run(cmd: list[str], timeout: float = 30) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except Exception as e:
        return False, str(e)


# --- cross-platform host helpers -----------------------------------------------------

# What a program needs to know to draw on the person's desktop.
SESSION_KEYS = ("DISPLAY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE",
                "XDG_SESSION_DESKTOP", "DBUS_SESSION_BUS_ADDRESS", "XAUTHORITY")


def session_env(environ: dict | None = None, systemd_env: str | None = None) -> dict | None:
    """The environment a desktop program should start with, or None when there is no screen.

    A server started by systemd at boot, before anybody logged in, has no DISPLAY or
    WAYLAND_DISPLAY: the desktop session imports them into the user manager later
    (`systemctl --user import-environment`), and a running service never sees that. So
    xdg-open handed the URL to a Chrome with nowhere to draw. It kept running without a
    window, held the profile, and every later open went into it too. Found on the owner's
    machine: "Open the floor" said "opened in your browser" and nothing appeared."""
    env = dict(os.environ if environ is None else environ)
    if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return env
    text = systemd_env
    if text is None:
        try:
            text = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True,
                                  text=True, timeout=3).stdout
        except Exception:
            text = ""
    for line in (text or "").splitlines():
        k, _, v = line.partition("=")
        if k in SESSION_KEYS and v and not env.get(k):
            env[k] = v
    if not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        run = env.get("XDG_RUNTIME_DIR") or (f"/run/user/{os.getuid()}" if hasattr(os, "getuid") else "")
        socks = sorted(Path(run).glob("wayland-[0-9]")) if run else []
        if socks:
            env["WAYLAND_DISPLAY"] = socks[0].name
    return env if (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")) else None


def open_path(target: str) -> str | None:
    """Open a file/URL with the host OS default handler. Returns an error string or None."""
    try:
        if IS_WIN:
            os.startfile(target)  # noqa: S606 — the whole point is host handoff
            return None
        env = None
        if IS_MAC:
            opener, cmd = "open", ["open", target]
        else:
            opener = shutil.which("xdg-open") or shutil.which("gio")
            if not opener:
                return "no host opener (xdg-open/gio) available"
            cmd = [opener, "open", target] if opener.endswith("gio") else [opener, target]
            env = session_env()
            if env is None:
                return "this computer has no desktop open to show it on"
        subprocess.Popen(cmd, start_new_session=True, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None
    except Exception as e:
        return str(e)


def send_notification(title: str, message: str = "") -> bool:
    """Show a native desktop notification. Best-effort; False when no mechanism exists."""
    try:
        if IS_MAC:
            def q(s: str) -> str:
                return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
            subprocess.Popen(["osascript", "-e",
                              f"display notification {q(message)} with title {q(title)}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if IS_WIN:
            def pq(s: str) -> str:
                return "'" + s.replace("'", "''") + "'"
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
                "ContentType = WindowsRuntime] > $null;"
                "$t=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                f"$t.GetElementsByTagName('text').Item(0).AppendChild($t.CreateTextNode({pq(title)}))>$null;"
                f"$t.GetElementsByTagName('text').Item(1).AppendChild($t.CreateTextNode({pq(message)}))>$null;"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('AgentOS')"
                ".Show([Windows.UI.Notifications.ToastNotification]::new($t))"
            )
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if shutil.which("notify-send"):
            subprocess.Popen(["notify-send", title, message],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:
        pass
    return False


def restart_method() -> str:
    """Which mechanism `restart_service()` would use: 'launchagent', 'systemd' or
    'process'. Split out so a caller can SAY which before it happens — the three are
    different answers to "will it come back on its own?", and a restart that silently
    re-execs a hand-started process looks identical to one a supervisor owns until
    the next reboot proves otherwise."""
    if IS_MAC and MAC_SERVER_PLIST.exists():
        return "launchagent"
    if not IS_MAC and not IS_WIN and SERVICE_FILE.exists():
        active, _ = _run(["systemctl", "--user", "is-active", f"{APP_ID}.service"])
        if active:
            return "systemd"
    return "process"


def restart_service() -> str:
    """Restart the AgentOS server: via the platform service manager when installed and
    running, otherwise by re-exec'ing this process. Returns a short description."""
    how = restart_method()
    if how == "launchagent":
        ok, _ = _run(["launchctl", "kickstart", "-k",
                      f"gui/{os.getuid()}/{MAC_SERVER_LABEL}"])
        if ok:
            return "restarting the AgentOS LaunchAgent"
    elif how == "systemd":
        _run(["systemctl", "--user", "restart", f"{APP_ID}.service"])
        return "restarting the AgentOS systemd service"
    # not running under a service manager (dev run, `bento serve` in a terminal,
    # Windows) — re-exec this process after the HTTP response has flushed.
    #
    # Carry the address forward. This used to re-exec a bare `serve`, which reads the
    # CONFIGURED port — so a server started with `--port 8402` came back on 8321,
    # collided with whatever already held it, and exited 3. The restart looked
    # successful from the outside (the request returned, the old process went away)
    # and left nothing listening. `serve` publishes what it really bound, because the
    # command line is the one thing an exec cannot recover on its own.
    # `--if-running=fail` explicitly, never left to the tty default. This is an
    # os.execv, so the replacement inherits THIS process's stdin — and a server
    # started from a terminal has a real tty on it. Without the flag, a restart that
    # raced the old socket's release would stop at an interactive "it is already
    # running, what would you like to do?" prompt that nobody is watching, with the
    # machine's only server gone. Failing there is right: the supervisor retries.
    argv = [sys.executable, "-m", "agentos", "serve", "--no-browser",
            "--if-running=fail"]
    if (port := os.environ.get("AGENTOS_BOUND_PORT")):
        argv += ["--port", port]
    if (host := os.environ.get("AGENTOS_BOUND_HOST")):
        argv += ["--host", host]

    def _reexec():
        time.sleep(1.0)
        os.execv(sys.executable, argv)
    threading.Thread(target=_reexec, daemon=True).start()
    return "restarting the AgentOS process"


# --- service control ------------------------------------------------------------------
#
# start / stop / restart / status / logs for the background server, on whichever
# supervisor this machine actually has. There was no way to do any of it without
# knowing that AgentOS is a systemd --user unit here and a LaunchAgent there — which
# is exactly the knowledge a user should not need, and which the answers to
# "how do I stop it?" were made of.
#
# Every function returns (ok, sentence). The sentence is the whole point: on a
# machine with no supervisor these fall back to plain process control, and saying
# which of the two just happened is the difference between "it will come back after
# a reboot" and "it will not".

def server_log() -> Path:
    """Where the server's stdout/stderr goes when nothing else captures it.

    Under AGENTOS_HOME, and resolved on every CALL rather than at import. That is
    the same rule tests/conftest.py was written to enforce: `agentos.config`
    resolves AGENTOS_HOME at import time, so a module-level `LOG_DIR = ... / "logs"`
    is frozen against the real home and keeps writing there no matter what a test
    or a packaged installer redirects afterwards.

    Machine-level on purpose — this is the SERVER's output, which exists before any
    account does and is shared by all of them.
    """
    return cfgmod.AGENTOS_HOME / "logs" / "server.log"


def _systemd_ok() -> bool:
    """Is there a systemd --user instance to talk to at all?

    Over SSH without lingering, inside a container, or on a non-systemd distro
    (Alpine, Void, Devuan) `systemctl --user` fails with "Failed to connect to bus".
    That is not the service being stopped, and reporting it as such sends people
    to restart a thing that was never installed.
    """
    if IS_MAC or IS_WIN or not shutil.which("systemctl"):
        return False
    ok, _ = _run(["systemctl", "--user", "is-system-running"])
    if ok:
        return True
    # is-system-running exits non-zero for 'degraded' and 'starting', which are both
    # working buses. Only a failure to reach the bus at all disqualifies it.
    ok2, out = _run(["systemctl", "--user", "show", "--property=Version"])
    return ok2 and "Version=" in out


def service_manager() -> str:
    """Which supervisor owns (or would own) the server here: 'systemd',
    'launchagent', 'startup' (Windows Startup folder), or 'none'."""
    if IS_MAC:
        return "launchagent" if MAC_SERVER_PLIST.exists() else "none"
    if IS_WIN:
        return "startup" if WIN_SERVER_VBS.exists() else "none"
    if SERVICE_FILE.exists() and _systemd_ok():
        return "systemd"
    return "none"


def service_status() -> dict:
    """Everything `bento service status` prints, gathered once.

    `running` is what the supervisor believes; `answering` is what the port says.
    They are deliberately separate — a unit that is 'active' while nothing answers
    on the port is a real and common state (a crash loop inside RestartSec, a server
    wedged during startup), and collapsing the two into one boolean is how that
    state gets reported as healthy.
    """
    port = _port()
    mgr = service_manager()
    st = {"manager": mgr, "installed": autostart_installed(), "port": port,
          "running": False, "enabled": None, "answering": _server_up(port),
          "detail": "", "pid": ""}

    if mgr == "systemd":
        act, act_out = _run(["systemctl", "--user", "is-active", f"{APP_ID}.service"])
        st["running"] = act
        en, _ = _run(["systemctl", "--user", "is-enabled", f"{APP_ID}.service"])
        st["enabled"] = en
        st["detail"] = act_out or "inactive"
        ok, out = _run(["systemctl", "--user", "show", f"{APP_ID}.service",
                        "--property=MainPID", "--value"])
        if ok and out.strip() not in ("", "0"):
            st["pid"] = out.strip()
    elif mgr == "launchagent":
        ok, out = _run(["launchctl", "print", f"gui/{os.getuid()}/{MAC_SERVER_LABEL}"])
        st["running"] = ok
        st["enabled"] = MAC_SERVER_PLIST.exists()
        for line in out.splitlines():
            if line.strip().startswith("pid ="):
                st["pid"] = line.split("=", 1)[1].strip()
                st["running"] = True
                break
        st["detail"] = "loaded" if ok else "not loaded"
    elif mgr == "startup":
        st["enabled"] = True
        st["running"] = st["answering"]
        st["detail"] = "Startup-folder entry (starts at login; not supervised)"
    else:
        # No supervisor. The port is then the only evidence there is, and a server
        # started by hand is a perfectly normal way to run AgentOS — say so rather
        # than calling it "not installed".
        st["running"] = st["answering"]
        st["detail"] = ("running, but started by hand — nothing will restart it"
                        if st["answering"] else "no service installed")
    return st


def _spawn_server(port: int) -> tuple[bool, str]:
    """Start a detached `serve` when there is no supervisor to ask.

    `start_new_session=True` is load-bearing: without it the server is in this
    CLI's process group and dies with the terminal that ran `bento service start`,
    which looks exactly like a server that crashed on startup.
    """
    log_path = server_log()
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log = open(log_path, "ab")
        subprocess.Popen([sys.executable, "-m", "agentos", "serve",
                          "--no-browser", "--if-running=fail", "--port", str(port)],
                         stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                         start_new_session=True)
    except Exception as e:
        return False, f"could not start the server: {e}"
    for _ in range(60):
        if _server_up(port):
            return True, (f"started (unsupervised — it will not come back after a "
                          f"reboot; `bento service install` fixes that)\n"
                          f"  log: {log_path}")
        time.sleep(0.5)
    return False, (f"started it, but nothing answered on port {port} within 30s.\n"
                   f"  its output: {log_path}")


def _start_wait() -> float:
    """How long a server may take to answer after a restart. A Pi 3 took two and a half
    minutes after an update (measured), so a restart that read as failed had worked."""
    try:
        with open("/proc/meminfo") as f:
            kb = int(f.readline().split()[1])
        return 240.0 if kb < 2_000_000 else 20.0
    except (OSError, ValueError, IndexError):
        return 20.0


def _wait_for(pred, seconds: float = 20.0) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if pred():
            return True
        time.sleep(0.4)
    return pred()


#: How long a stop may take before systemd kills the old server (the unit's TimeoutStopSec, and
#: an old unit's 90 s default), plus a little: a start or restart waits that long, never 30 s.
STOP_WAIT_S = 100


def _not_up(port: int, did: str) -> str:
    """Why nothing answers yet, in words: still stopping the old server, failed, or unknown."""
    ok, st = _run(["systemctl", "--user", "is-active", f"{APP_ID}.service"])
    st = (st or "").strip()
    if st in ("deactivating", "activating"):
        return (f"the service is still {st}. It can take up to {STOP_WAIT_S} s to stop an old server.\n"
                f"  wait, then:  bento service status\n"
                f"  or end it now:  systemctl --user kill {APP_ID}.service && bento service start")
    return (f"systemd {did} the unit but nothing answers on port {port} ({st or 'unknown'}).\n"
            f"  see why:  bento service logs")


def service_start() -> tuple[bool, str]:
    port = _port()
    if _server_up(port):
        return True, f"already running — http://127.0.0.1:{port}"
    mgr = service_manager()
    if mgr == "systemd":
        # A start queued behind a stop still running waits inside systemctl for that stop, which
        # took 90 s on an old server: with our 30 s limit it read as "systemd refused".
        ok, out = _run(["systemctl", "--user", "start", f"{APP_ID}.service"], STOP_WAIT_S + 30)
        if not ok:
            return False, (_not_up(port, "was asked to start") if "timed out" in out
                           else f"systemd refused: {out}")
        if _wait_for(lambda: _server_up(port), _start_wait()):
            return True, f"started — http://127.0.0.1:{port}"
        return False, _not_up(port, "started")
    if mgr == "launchagent":
        ok, out = _mac_load_agent(MAC_SERVER_PLIST)
        if not ok:
            _run(["launchctl", "kickstart", f"gui/{os.getuid()}/{MAC_SERVER_LABEL}"])
        if _wait_for(lambda: _server_up(port)):
            return True, f"started — http://127.0.0.1:{port}"
        return False, (f"launchd loaded the agent but nothing answers on port {port}.\n"
                       f"  see why:  bento service logs")
    return _spawn_server(port)


def service_stop() -> tuple[bool, str]:
    """Stop the server, whoever started it.

    The port is checked AFTER the supervisor has been asked, because the two can
    disagree: a hand-started server on a machine that also has a unit installed is
    not stopped by `systemctl stop`, and reporting success there leaves the thing
    the user wanted stopped still listening.
    """
    port = _port()
    mgr = service_manager()
    said = ""

    # Nothing to stop is not a failure, and it must not read as one — but on a
    # machine with a unit installed the unit is still asked, because "not currently
    # listening" and "will not come up at the next login" are different states and
    # `stop` is a request for the second.
    if not _server_up(port) and mgr == "none":
        return True, f"nothing is running on port {port}"

    if mgr == "systemd":
        ok, out = _run(["systemctl", "--user", "stop", f"{APP_ID}.service"])
        said = "stopped the systemd service" if ok else f"systemd refused: {out}"
    elif mgr == "launchagent":
        # bootout, not `kickstart -k`: KeepAlive means launchd restarts it the
        # instant it is merely killed, so a "stop" that only kills the process is
        # a restart with extra steps.
        _run(["launchctl", "bootout", f"gui/{os.getuid()}", str(MAC_SERVER_PLIST)])
        said = "unloaded the LaunchAgent"
    elif mgr == "startup":
        said = "no supervisor on Windows — stopping the process directly"
    else:
        said = "no service installed — stopping the process directly"

    if _wait_for(lambda: not _server_up(port), 15):
        return True, said + f"; nothing is listening on {port} any more"

    # Still up. Something owns the port that the supervisor does not.
    pid = _listening_pid(port)
    if not pid:
        return False, (f"{said}, but port {port} is still held and no pid could be "
                       f"found for it.\n  look:  bento doctor")
    try:
        os.kill(int(pid), 15)                       # SIGTERM — let it close its DB
    except Exception as e:
        return False, f"{said}, but could not signal pid {pid}: {e}"
    if _wait_for(lambda: not _server_up(port), 15):
        return True, f"{said}; stopped the process holding port {port} (pid {pid})"
    return False, (f"{said}, but pid {pid} still holds port {port} after SIGTERM.\n"
                   f"  force it:  kill -9 {pid}")


def service_restart() -> tuple[bool, str]:
    port = _port()
    mgr = service_manager()
    if mgr == "systemd":
        was = _listening_pid(port)
        ok, out = _run(["systemctl", "--user", "restart", f"{APP_ID}.service"], STOP_WAIT_S + 30)
        if not ok:
            return False, (_not_up(port, "was asked to restart") if "timed out" in out
                           else f"systemd refused: {out}")
        if _wait_for(lambda: _server_up(port), _start_wait()):
            # the same process still holding the port was never the service's: it was
            # started by hand, the unit could not take the port, and the old code answers
            if was and _listening_pid(port) == was:
                return False, (f"the service restarted, but port {port} is still held by the server that "
                               f"was there before (pid {was}), which the service did not start. "
                               f"Stop that one (kill {was}), then: bento restart")
            return True, f"restarted — http://127.0.0.1:{port}"
        return False, _not_up(port, "restarted")
    if mgr == "launchagent":
        ok, out = _run(["launchctl", "kickstart", "-k",
                        f"gui/{os.getuid()}/{MAC_SERVER_LABEL}"])
        if not ok:
            return False, f"launchctl refused: {out}"
        if _wait_for(lambda: _server_up(port)):
            return True, f"restarted — http://127.0.0.1:{port}"
        return False, f"launchd restarted the agent but nothing answers on port {port}"
    # Unsupervised: stop then start, in that order and checked in between. Not
    # `restart_service()` — its fallback re-execs the CALLING process, which is
    # correct inside the server and would here replace the CLI with a server.
    stopped, why = service_stop()
    if not stopped and _server_up(port):
        return False, why
    return _spawn_server(port)


# ── which copy the service runs ──────────────────────────────────────────────
# Reported as "the CLI is updating, but the port of the service is another Bento": the
# `bento` on the PATH ran from one checkout and updated it, while the service (through a
# drop-in, or a server started by hand) ran a second checkout. Both were right about
# themselves, and nothing could say which one the port belonged to or make it this one.

#: Keys in a drop-in that decide which code the service runs.
STEERING_KEYS = ("ExecStart", "WorkingDirectory", "Environment", "EnvironmentFile")


def _code_root_of(python: str, cwd: str = "") -> "Path | None":
    """The checkout `python -m agentos` would import from, when it can be told. `-m` puts
    the working folder first, so a drop-in's WorkingDirectory wins over the venv."""
    from pathlib import Path
    for cand in ([Path(cwd)] if cwd else []) + (
            [Path(python).parent.parent.parent] if python and "/bin/" in python else []):
        try:
            cand = cand.resolve()
        except OSError:
            continue
        if (cand / "agentos" / "__init__.py").exists():
            return cand
    return None


def service_runs() -> dict:
    """What the installed service would run: its Python, the folder the code comes from,
    and the drop-ins that steer it. {} where there is no systemd service."""
    from pathlib import Path
    import re
    if service_manager() != "systemd":
        return {}
    ok, out = _run(["systemctl", "--user", "show", f"{APP_ID}.service", "-p", "ExecStart",
                    "-p", "WorkingDirectory", "-p", "DropInPaths", "-p", "MainPID"])
    if not ok:
        return {}
    props = dict(ln.split("=", 1) for ln in out.splitlines() if "=" in ln)
    m = re.search(r"path=([^ ;]+)", props.get("ExecStart", ""))
    python = m.group(1) if m else ""
    cwd = props.get("WorkingDirectory", "").lstrip("!-")
    if cwd in ("~", "%h"):
        cwd = ""
    steering = []
    for p in (props.get("DropInPaths") or "").split():
        try:
            keys = sorted({ln.split("=", 1)[0].strip() for ln in Path(p).read_text().splitlines()
                           if "=" in ln and ln.split("=", 1)[0].strip() in STEERING_KEYS})
        except OSError:
            continue
        if keys:
            steering.append({"path": p, "keys": keys})
    pid = props.get("MainPID", "0").strip()
    return {"python": python, "cwd": cwd, "root": _code_root_of(python, cwd),
            "dropins": steering, "pid": "" if pid in ("", "0") else pid}


def _write_unit(python: str, port: int) -> None:
    SERVICE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SERVICE_FILE.write_text(f"""[Unit]
Description=AgentOS server (your machine, with a brain)
After=network-online.target
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
ExecStart={python} -m agentos serve --no-browser --port {port}
Restart=on-failure
RestartSec=10
TimeoutStopSec=45

[Install]
WantedBy=default.target
""")


def here_plan() -> dict:
    """What `bento service here` would do to make the port run THIS copy, in words, and
    the facts it decided on. `steps` is empty when this copy is already the one served."""
    from pathlib import Path
    from . import versioning
    mine = Path(__file__).resolve().parent.parent
    port = _port()
    mgr = service_manager()
    runs = service_runs()
    proc = server_process(port)
    out = {"mine": mine, "port": port, "manager": mgr, "runs": runs, "proc": proc,
           "steps": [], "refused": ""}
    if IS_WIN or IS_MAC:
        out["refused"] = ("this works on Linux only. On this machine, run "
                          "`bento service install` from the copy you want served.")
        return out
    if mgr == "systemd":
        for d in runs.get("dropins", []):
            out["steps"].append(("aside", d["path"],
                                 f"move aside {d['path']} (it sets {', '.join(d['keys'])})"))
        # The unit file's own lines, as they stand once the drop-ins are moved aside.
        try:
            own = dict(ln.split("=", 1) for ln in SERVICE_FILE.read_text().splitlines() if "=" in ln)
        except OSError:
            own = {}
        own_py = (own.get("ExecStart") or "").split(" ")[0]
        own_root = _code_root_of(own_py, (own.get("WorkingDirectory") or "").lstrip("!-"))
        if own_py != sys.executable or (own_root and own_root != mine):
            out["steps"].append(("unit", sys.executable,
                                 f"point the service at this copy ({mine}, {versioning.label(mine)})"))
    else:
        out["steps"].append(("install", sys.executable,
                             f"install the service for this copy ({mine}, {versioning.label(mine)})"))
    if proc and (mgr != "systemd" or proc["pid"] != runs.get("pid")):
        out["steps"].append(("stop", proc["pid"],
                             f"stop the server on port {port} (pid {proc['pid']}, from {proc['root']}), "
                             "which the service did not start"))
    served_here = proc and proc["root"] == mine
    if out["steps"] or not served_here:
        out["steps"].append(("start", "", f"start the service, so port {port} runs this copy"))
    if served_here and all(k == "start" for k, *_ in out["steps"]):
        out["steps"] = []
    return out


def serve_here(plan: dict | None = None, say=print) -> tuple[bool, str]:
    """Make the port run THIS copy: move aside the drop-ins that point elsewhere, point
    the unit at this copy's Python, stop a server nobody supervises, start the service,
    and check from the port that it worked. Every drop-in is renamed, never deleted."""
    import os as _os
    from pathlib import Path
    plan = plan or here_plan()
    if plan["refused"]:
        return False, plan["refused"]
    if not plan["steps"]:
        return True, f"port {plan['port']} already runs this copy ({plan['mine']})"
    port, stamp = plan["port"], time.strftime("%Y%m%d-%H%M%S")
    for kind, what, words in plan["steps"]:
        if kind == "aside":
            to = f"{what}.off-{stamp}"
            try:
                Path(what).rename(to)
            except OSError as e:
                return False, f"could not move {what} aside: {e}"
            say(f"✓ moved aside {what} → {to}")
        elif kind in ("unit", "install"):
            _write_unit(what, port)
            _run(["systemctl", "--user", "daemon-reload"])
            _run(["systemctl", "--user", "enable", f"{APP_ID}.service"])
            say(f"✓ the service runs {what}")
        elif kind == "stop":
            try:
                _os.kill(int(what), 15)
            except Exception as e:
                return False, f"could not stop pid {what}: {e}"
            if not _wait_for(lambda: _listening_pid(port) != what, 15):
                return False, f"pid {what} still holds port {port}. Stop it: kill {what}"
            say(f"✓ stopped pid {what}")
        elif kind == "start":
            _run(["systemctl", "--user", "daemon-reload"])
            ok, out = _run(["systemctl", "--user", "restart", f"{APP_ID}.service"])
            if not ok:
                return False, f"systemd refused: {out}"
    if not _wait_for(lambda: server_process(port).get("root") == plan["mine"], _start_wait()):
        now = server_process(port)
        if now:
            return False, f"port {port} still runs {now['root']}. Look: bento service status"
        if _server_up(port):
            # something answers, but which copy could not be read from its process
            return False, (f"port {port} answers, but which copy it runs could not be read. "
                           "Look: bento service status")
        return False, f"nothing answers on port {port} yet. Why: bento service logs"
    return True, f"port {port} runs this copy ({plan['mine']}) — http://127.0.0.1:{port}"


def served_home_matches(port: int | None = None) -> bool:
    """A server answers on the port and says it serves this home."""
    import urllib.error
    import urllib.request
    from . import config as _c
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port or _port()}/api/platform", timeout=2) as r:
            theirs = r.headers.get("X-Bento-Home") or ""
    except urllib.error.HTTPError as e:
        theirs = e.headers.get("X-Bento-Home") or ""
    except Exception:
        return False
    return bool(theirs) and theirs == _c.home_id()


def server_process(port: int | None = None) -> dict:
    """The server answering for THIS home: its pid, the checkout its code comes from and
    when it started. {} when nothing answers, it serves another home, or it cannot be told.

    Read from the process that holds the port, so it is right whatever started it."""
    from pathlib import Path
    port = port or _port()
    # Only a server that says it serves THIS home: the test suite runs with a temporary
    # home beside the person's live server, and updated the live machine's checkout
    # (found by the suite). An older server, with no header, cannot say, so it is left.
    import urllib.error
    import urllib.request
    from . import config as _c
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/platform", timeout=2) as r:
            theirs = r.headers.get("X-Bento-Home") or ""
    except urllib.error.HTTPError as e:
        theirs = e.headers.get("X-Bento-Home") or ""
    except Exception:
        return {}
    if not theirs or theirs != _c.home_id():
        return {}
    pid = _listening_pid(port)
    if not pid or IS_WIN:
        return {}
    try:
        cwd = Path(os.readlink(f"/proc/{pid}/cwd")).resolve()
        argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return {}
    # The interpreter's venv says where the code is when the cwd is elsewhere (a unit with
    # no WorkingDirectory starts in the home folder). Never resolve the interpreter itself:
    # .venv/bin/python is a link to /usr/bin/python3, and following it lost the checkout,
    # so `bento service here` read a server it had just started as "nothing answers".
    for cand in [cwd] + [Path(os.path.abspath(a.decode(errors="ignore"))).parent.parent.parent.resolve()
                         for a in argv[:1] if b"/.venv/bin/" in a]:
        if (cand / ".git").exists() and (cand / "agentos" / "__init__.py").exists():
            return {"pid": pid, "root": cand, "port": port, "started": _started_at(pid)}
    return {}


def served_root(port: int | None = None) -> "Path | None":
    """The checkout the RUNNING server's code comes from, when it is one and is not
    the one this process runs from.

    Reported as "my Bento has been updated and restarted, but it shows the old one":
    `bento` on the PATH ran from the installed clone and pulled THAT, while the service
    started from a development tree (a systemd drop-in). None when it cannot be told.
    """
    from pathlib import Path
    root = server_process(port).get("root")
    mine = Path(__file__).resolve().parent.parent
    return None if not root or root == mine else root


def _started_at(pid) -> float:
    """When a process started, as a clock time, or 0. Linux only: field 22 of its stat is
    the start in clock ticks since boot (the folder's own times are when it was first read)."""
    from pathlib import Path
    try:
        ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        boot = next(int(ln.split()[1]) for ln in Path("/proc/stat").read_text().splitlines()
                    if ln.startswith("btime "))
        return boot + ticks / os.sysconf("SC_CLK_TCK")
    except Exception:
        return 0.0


def _code_moved_at(root) -> float:
    """When this checkout last moved to another commit (a pull, a switch, a commit), or 0.
    The reflog's own time, so it is right however the code got there."""
    import re
    ok, out = _run(["git", "-C", str(root), "reflog", "-1", "--date=unix", "--format=%gd"])
    m = re.search(r"\{(\d+)\}", out) if ok else None
    return float(m.group(1)) if m else 0.0


def running_state(port: int | None = None) -> dict:
    """What the running server is on, beside what this command is on. {} when it can't be told.

    Reported with `bento version` saying 0.100.71 while a phone still got the page from before:
    the version command reads the copy it runs from, and said nothing about the server.
    `stale` is a server that started before its own checkout last moved, so it still runs
    the code from before. `other` is a server that runs from another checkout than this one.
    Read from the process and git, so a server of any age can be asked."""
    from pathlib import Path
    from . import versioning
    proc = server_process(port)
    if not proc:
        return {}
    root, started = proc["root"], proc["started"]
    moved = _code_moved_at(root)
    return {**proc, "other": root != Path(__file__).resolve().parent.parent, "moved": moved,
            "stale": bool(started and moved and moved > started + 2),
            "label": versioning.label(root)}


def running_words(st: dict) -> list:
    """`running_state` as the lines the terminal prints; a line starting "!" needs the person."""
    if not st:
        return []
    when = lambda t: time.strftime("%d %b %H:%M", time.localtime(t)) if t else "an unknown time"
    port, out = st["port"], []
    if st["other"]:
        out.append(f"! The server on port {port} runs from {st['root']}, which is on {st['label']}.")
        out.append("  serve this copy instead:  bento service here")
    if st["stale"]:
        out.append(f"! The server on port {port} started {when(st['started'])}, and "
                   + ("that copy's" if st["other"] else "this") + f" code changed {when(st['moved'])}. "
                   "It still runs the code from before.")
        out.append("  load the new code:  bento restart")
    elif not st["other"]:
        out.append(f"  The server on port {port} runs this version (started {when(st['started'])}).")
    return out


def _listening_pid(port: int) -> str:
    """Pid listening on `port`, or ''. Used to stop a server no supervisor owns."""
    if IS_WIN:
        ok, out = _run(["netstat", "-ano", "-p", "TCP"])
        if ok:
            for line in out.splitlines():
                f = line.split()
                if len(f) >= 5 and f[0] == "TCP" and f[1].endswith(f":{port}") \
                        and f[3].upper() == "LISTENING":
                    return f[4]
        return ""
    if (lsof := shutil.which("lsof")):
        ok, out = _run([lsof, "-ti", f":{port}", "-sTCP:LISTEN"])
        if ok and out.strip():
            return out.split()[0]
    if (ss := shutil.which("ss")):
        ok, out = _run([ss, "-lptnH", f"sport = :{port}"])
        if ok and "pid=" in out:
            return out.split("pid=", 1)[1].split(",", 1)[0]
    return ""


def _is_the_service() -> bool:
    """Is this process the one systemd runs? A server started by hand beside an installed
    service would otherwise show the service's journal as its own output."""
    try:
        out = subprocess.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", f"{APP_ID}.service"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        return int(out or 0) == os.getpid()
    except Exception:
        return False


def service_lines(lines: int = 200) -> tuple[list[tuple[float, str]], str]:
    """The server's own output as (time, line), newest last, and where it came from: the
    journal under systemd, else server.log (whose lines carry no time of their own, so they
    are given the file's). The Logs app's "Server output"; `service_logs` streams the same."""
    import re as _re
    lines = max(1, min(int(lines or 200), 2000))
    if service_manager() == "systemd" and shutil.which("journalctl") and _is_the_service():
        try:
            out = subprocess.run(["journalctl", "--user", "-u", f"{APP_ID}.service", "-n", str(lines),
                                  "-o", "short-unix", "--no-pager"], capture_output=True, text=True,
                                 timeout=10).stdout
        except Exception:
            out = ""
        got = []
        for ln in out.splitlines():
            m = _re.match(r"^(\d+\.\d+)\s+\S+\s+[^:]+:\s?(.*)$", ln)
            if m:
                got.append((float(m.group(1)), m.group(2)))
        if got:
            return got, "the service's journal"
    p = server_log()
    try:
        t = p.stat().st_mtime
        return [(t, ln) for ln in p.read_text(errors="replace").splitlines()[-lines:]], str(p)
    except OSError:
        return [], ""


def service_logs(lines: int = 60, follow: bool = False) -> tuple[bool, str]:
    """Hand the caller the right log command for this machine, and run it.

    Returns (ok, message) when there is nothing to show; on success it has already
    streamed to stdout, because following a log is not something to buffer.
    """
    mgr = service_manager()
    if mgr == "systemd":
        # --no-pager: journalctl's own pager cut every line at the screen's edge, so the
        # log read "python[11282]: Secu>" and nothing after it.
        cmd = ["journalctl", "--user", "-u", f"{APP_ID}.service", "-n", str(lines), "--no-pager"]
        if follow:
            cmd.append("-f")
        try:
            subprocess.run(cmd, check=False)
            return True, ""
        except KeyboardInterrupt:
            return True, ""
        except Exception as e:
            return False, f"could not read the journal: {e}"

    # launchd and the unsupervised path both write to the same file.
    log_path = server_log()
    if not log_path.exists():
        hint = ""
        if mgr == "launchagent":
            hint = ("\n  This LaunchAgent predates AgentOS logging to a file. "
                    "Re-run `bento service install` to add it,\n"
                    "  or read the system log:  log show --predicate "
                    f"'process == \"python\"' --last 10m")
        return False, f"no log at {log_path}{hint}"
    try:
        if follow and shutil.which("tail"):
            subprocess.run(["tail", "-n", str(lines), "-f", str(log_path)], check=False)
            return True, ""
        # Read it here rather than shelling out: Windows has no `tail`, and this is
        # the one log path Windows actually uses.
        tail = log_path.read_text(errors="replace").splitlines()[-lines:]
        print("\n".join(tail))
        if follow:
            return True, f"\n(-f needs `tail`; showing the last {lines} lines instead)"
        return True, ""
    except KeyboardInterrupt:
        return True, ""
    except Exception as e:
        return False, f"could not read {log_path}: {e}"


def service_uninstall() -> tuple[bool, str]:
    """Remove ONLY the background service, keeping the launcher, the icon and
    everything in ~/.agentos.

    Deliberately narrower than `bento uninstall`. "Stop this machine answering on
    its own" and "remove AgentOS" are different requests, and the only way to make
    the first one out of the second was to uninstall everything and reinstall the
    half you wanted back.
    """
    port = _port()
    removed = []
    if IS_MAC:
        if MAC_SERVER_PLIST.exists():
            _run(["launchctl", "bootout", f"gui/{os.getuid()}", str(MAC_SERVER_PLIST)])
            MAC_SERVER_PLIST.unlink()
            removed.append(str(MAC_SERVER_PLIST))
    elif IS_WIN:
        if WIN_SERVER_VBS.exists():
            WIN_SERVER_VBS.unlink()
            removed.append(str(WIN_SERVER_VBS))
    else:
        if SERVICE_FILE.exists():
            _run(["systemctl", "--user", "disable", "--now", f"{APP_ID}.service"])
            SERVICE_FILE.unlink()
            removed.append(str(SERVICE_FILE))
            _run(["systemctl", "--user", "daemon-reload"])

    if not removed:
        return False, "no background service was installed"

    # Disabling the unit does not always take the process with it (a hand-started
    # server, or a launchd job whose bootout raced the unlink). Uninstalled but
    # still listening is the worst of the three states, so close it out.
    if _server_up(port):
        service_stop()
    return True, ("removed:\n    " + "\n    ".join(removed) +
                  "\n  The launcher and ~/.agentos are untouched. "
                  "Put it back with:  bento service install")


# --- install / autostart --------------------------------------------------------------

def _mac_load_agent(plist: Path):
    uid = os.getuid()
    _run(["launchctl", "bootout", f"gui/{uid}", str(plist)])          # ignore failures
    ok, out = _run(["launchctl", "bootstrap", f"gui/{uid}", str(plist)])
    if not ok:                                                        # older macOS
        ok, out = _run(["launchctl", "load", "-w", str(plist)])
    return ok, out


def _install_mac(autostart: bool, open_at_login: bool):
    python = sys.executable
    port = _port()

    # minimal app bundle so AgentOS shows up in Launchpad / Spotlight
    macos_dir = MAC_APP_BUNDLE / "Contents/MacOS"
    macos_dir.mkdir(parents=True, exist_ok=True)
    (MAC_APP_BUNDLE / "Contents/Info.plist").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>AgentOS</string>
  <key>CFBundleIdentifier</key><string>com.{APP_ID}.app</string>
  <key>CFBundleExecutable</key><string>AgentOS</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSUIElement</key><false/>
</dict></plist>
""")
    launcher = macos_dir / "AgentOS"
    launcher.write_text(f"""#!/bin/sh
exec "{python}" -m agentos app
""")
    launcher.chmod(0o755)
    print(f"✓ app bundle     {MAC_APP_BUNDLE}")

    if autostart:
        MAC_SERVER_PLIST.parent.mkdir(parents=True, exist_ok=True)
        # StandardOutPath/StandardErrorPath, because launchd otherwise sends both to
        # /dev/null and a server that dies at startup leaves no evidence anywhere.
        # This is what `bento service logs` reads on macOS; systemd gets the same
        # thing free from the journal.
        SERVER_LOG = server_log()
        SERVER_LOG.parent.mkdir(parents=True, exist_ok=True)
        MAC_SERVER_PLIST.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{MAC_SERVER_LABEL}</string>
  <key>ProgramArguments</key><array>
    <string>{python}</string><string>-m</string><string>agentos</string>
    <string>serve</string><string>--no-browser</string><string>--port</string><string>{port}</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>{SERVER_LOG}</string>
  <key>StandardErrorPath</key><string>{SERVER_LOG}</string>
</dict></plist>
""")
        ok, out = _mac_load_agent(MAC_SERVER_PLIST)
        if not ok:
            print(f"! LaunchAgent written but not loaded: {out}")
        elif _wait_for(lambda: _server_up(port), 20):
            print(f"✓ LaunchAgent    {MAC_SERVER_PLIST} — server starts at login")
        else:
            # Same trap as the systemd branch: `launchctl bootstrap` returning 0
            # means launchd took the job, not that the server bound the port.
            print(f"! LaunchAgent    loaded, but nothing is answering on port {port}")
            print(f"      why:  bento service logs")

    if open_at_login:
        enable_login_app(True)

    print("\n▲ AgentOS installed. It will start automatically at login, or run `agentos app`.")


def _install_windows(autostart: bool, open_at_login: bool):
    python = sys.executable
    port = _port()

    # Start Menu shortcut
    WIN_STARTMENU_DIR.mkdir(parents=True, exist_ok=True)
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{WIN_SHORTCUT}');"
          f"$s.TargetPath='{python}';$s.Arguments='-m agentos app';"
          f"$s.Description='AgentOS — your machine, with a brain';$s.Save()")
    ok, out = _run(["powershell", "-NoProfile", "-Command", ps])
    print(f"✓ start menu     {WIN_SHORTCUT}" if ok else f"! shortcut failed: {out}")

    if autostart:
        WIN_STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        WIN_SERVER_VBS.write_text(
            f'CreateObject("WScript.Shell").Run """{python}"" -m agentos serve '
            f'--no-browser --port {port}", 0, False\n')
        print(f"✓ startup entry  {WIN_SERVER_VBS} — server starts at login")

    if open_at_login:
        enable_login_app(True)

    print("\n▲ AgentOS installed. It will start automatically at login, or run `agentos app`.")


def _install_linux(autostart: bool, open_at_login: bool):
    python = sys.executable
    port = _port()

    ICON_FILE.parent.mkdir(parents=True, exist_ok=True)
    ICON_FILE.write_text(ICON_SVG)

    DESKTOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_FILE.write_text(f"""[Desktop Entry]
Type=Application
Name=AgentOS
GenericName=Agentic OS
Comment=Your machine, with a brain
Exec={python} -m agentos app
Icon={APP_ID}
Terminal=false
Categories=Utility;System;
StartupWMClass={APP_ID}
Keywords=agent;ai;assistant;
""")
    print(f"✓ app launcher   {DESKTOP_FILE}")

    if autostart:
        was_active, _ = _run(["systemctl", "--user", "is-active", f"{APP_ID}.service"])
        _write_unit(python, port)
        print(f"✓ systemd unit   {SERVICE_FILE}")
        ok, out = _run(["systemctl", "--user", "daemon-reload"])
        ok2, out2 = _run(["systemctl", "--user", "enable", "--now", f"{APP_ID}.service"])
        # `enable --now` leaves a unit that is already running alone, so a reinstall from
        # another copy kept serving the old one until the next reboot.
        if ok and ok2 and was_active:
            ok2, out2 = _run(["systemctl", "--user", "restart", f"{APP_ID}.service"])
        if not (ok and ok2):
            print(f"! service setup incomplete: {out or out2}")
        else:
            # `systemctl enable --now` exiting 0 means systemd ACCEPTED the job, not
            # that the server came up. A unit whose ExecStart cannot bind — port 80
            # without privilege is the everyday case — leaves systemctl returning 0
            # while the service dies, retries on RestartSec, and dies again. This
            # printed "✓ service enabled + started (http://127.0.0.1:80)" on a
            # machine where nothing would ever answer, and the next thing the user
            # saw was `bento` refusing to bind the very same port.
            if _wait_for(lambda: _server_up(port), 20):
                where = where_it_answers(port)
                print(f"✓ service        enabled + started ({where[0]})")
                for extra in where[1:]:
                    print(f"                 {extra}")
            else:
                active, _ = _run(["systemctl", "--user", "is-active",
                                  f"{APP_ID}.service"])
                print(f"! service        enabled, but nothing is answering on port "
                      f"{port}{' (the unit is not active)' if not active else ''}")
                _, journal = _run(["journalctl", "--user", "-u", f"{APP_ID}.service",
                                   "-n", "6", "--no-pager", "-o", "cat"])
                for line in (journal or "").splitlines()[-6:]:
                    print(f"      {line}")
                print(f"      why:  bento service logs")
        # user services normally start at login; linger makes them start at boot
        lok, _ = _run(["loginctl", "enable-linger", os.environ.get("USER", "")])
        print("✓ boot start     linger enabled — server starts at boot, even before login"
              if lok else "· starts at login (run `loginctl enable-linger $USER` for boot-time start)")

    if open_at_login:
        enable_login_app(True)

    for cmd in (["update-desktop-database", str(DESKTOP_FILE.parent)],
                ["gtk-update-icon-cache", str(Path.home() / ".local/share/icons/hicolor")]):
        if shutil.which(cmd[0]):
            _run(cmd)

    print("\n▲ AgentOS installed. It will open automatically at login, or run `agentos app`.")


def install(autostart: bool = True, open_at_login: bool = True):
    if IS_MAC:
        _install_mac(autostart, open_at_login)
    elif IS_WIN:
        _install_windows(autostart, open_at_login)
    else:
        _install_linux(autostart, open_at_login)


def enable_login_app(on: bool = True):
    """Open the AgentOS window automatically at every login."""
    python = sys.executable
    if IS_MAC:
        if on:
            MAC_APP_PLIST.parent.mkdir(parents=True, exist_ok=True)
            MAC_APP_PLIST.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{MAC_APP_LABEL}</string>
  <key>ProgramArguments</key><array>
    <string>{python}</string><string>-m</string><string>agentos</string><string>app</string>
  </array>
  <key>RunAtLoad</key><true/>
</dict></plist>
""")
            _mac_load_agent(MAC_APP_PLIST)
            print(f"✓ autostart      {MAC_APP_PLIST} — AgentOS opens at login")
        else:
            if MAC_APP_PLIST.exists():
                _run(["launchctl", "bootout", f"gui/{os.getuid()}", str(MAC_APP_PLIST)])
                MAC_APP_PLIST.unlink()
                print("✓ autostart disabled")
            else:
                print("· autostart was not enabled")
        return

    if IS_WIN:
        if on:
            WIN_STARTUP_DIR.mkdir(parents=True, exist_ok=True)
            WIN_APP_VBS.write_text(
                f'CreateObject("WScript.Shell").Run """{python}"" -m agentos app", 0, False\n')
            print(f"✓ autostart      {WIN_APP_VBS} — AgentOS opens at login")
        else:
            if WIN_APP_VBS.exists():
                WIN_APP_VBS.unlink()
                print("✓ autostart disabled")
            else:
                print("· autostart was not enabled")
        return

    if on:
        AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART_FILE.write_text(f"""[Desktop Entry]
Type=Application
Name=AgentOS
Comment=Open AgentOS at login
Exec={python} -m agentos app
Icon={APP_ID}
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=2
""")
        print(f"✓ autostart      {AUTOSTART_FILE} — AgentOS opens at login")
    else:
        if AUTOSTART_FILE.exists():
            AUTOSTART_FILE.unlink()
            print("✓ autostart disabled")
        else:
            print("· autostart was not enabled")


def autostart_installed() -> bool:
    """Is the boot/login server service installed on this platform?"""
    if IS_MAC:
        return MAC_SERVER_PLIST.exists()
    if IS_WIN:
        return WIN_SERVER_VBS.exists()
    return SERVICE_FILE.exists()


def autostart_report() -> tuple[str | None, str | None]:
    """(autostart status line, boot status line) for the setup wizard, per platform."""
    if IS_MAC:
        if not MAC_SERVER_PLIST.exists():
            return "LaunchAgent not installed", None
        ok, _ = _run(["launchctl", "print", f"gui/{os.getuid()}/{MAC_SERVER_LABEL}"])
        return ("LaunchAgent loaded — starts automatically" if ok
                else "LaunchAgent written; loads at next login"), "starts at login"
    if IS_WIN:
        return (("startup entry installed — starts at login" if WIN_SERVER_VBS.exists()
                 else "startup entry not installed"), "starts at login")
    ok, _ = _run(["systemctl", "--user", "is-enabled", f"{APP_ID}.service"])
    auto = ("service enabled — starts automatically" if ok
            else "service written; enable failed (see server log)")
    lok, lout = _run(["loginctl", "show-user", os.environ.get("USER", ""),
                      "--property=Linger"])
    boot = ("starts at boot (linger on)" if lok and "yes" in lout
            else "starts at login (boot-time start needs `loginctl enable-linger $USER`)")
    return auto, boot


def install_session():
    """Superseded by agentos/session.py (which adds the Wayland/sway session and
    keeps this X11 one as the kiosk fallback). Kept as a delegate so old callers
    keep working."""
    from . import session
    session.install(wayland=False)


def uninstall_session():
    from . import session
    session.remove()


def uninstall():
    if IS_MAC:
        uid = os.getuid()
        for plist in (MAC_SERVER_PLIST, MAC_APP_PLIST):
            if plist.exists():
                _run(["launchctl", "bootout", f"gui/{uid}", str(plist)])
                plist.unlink()
                print(f"✓ removed {plist}")
        if MAC_APP_BUNDLE.exists():
            shutil.rmtree(MAC_APP_BUNDLE)
            print(f"✓ removed {MAC_APP_BUNDLE}")
    elif IS_WIN:
        for f in (WIN_SERVER_VBS, WIN_APP_VBS, WIN_SHORTCUT):
            if f.exists():
                f.unlink()
                print(f"✓ removed {f}")
    else:
        _run(["systemctl", "--user", "disable", "--now", f"{APP_ID}.service"])
        for f in (SERVICE_FILE, DESKTOP_FILE, ICON_FILE, AUTOSTART_FILE):
            if f.exists():
                f.unlink()
                print(f"✓ removed {f}")
        _run(["systemctl", "--user", "daemon-reload"])
    print("▲ AgentOS uninstalled (config and data in ~/.agentos are untouched).")
