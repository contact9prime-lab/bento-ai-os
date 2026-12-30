"""MCP client: connects AgentOS to Model Context Protocol servers (stdio or HTTP).

Each configured server gets an owner asyncio task that holds the connection
context for its whole life (the MCP SDK's cancel scopes must be entered and
exited in the same task). Tool calls from the agent hop through the session,
which is safe cross-task.

Tools are exposed to the agent as `mcp_<server>_<tool>`.
"""

import asyncio
import ipaddress
import json
import logging
import contextlib
import os
import re
import shlex
import shutil
import socket
import time
from urllib.parse import urlsplit

from . import config as cfgmod
from . import users as usersmod

# mcp 2.x renamed the HTTP transport and takes the HTTP client itself (an httpx2 one); 1.x
# took a factory. Both are understood, so a machine whose environment hasn't re-synced after an
# update keeps its servers. Before this, 2.x failed the import here and MCP quietly read as
# "not installed" on every machine that had it.
try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    MCP_AVAILABLE = True
except ImportError:  # pragma: no cover
    MCP_AVAILABLE = False
try:
    from mcp.client.streamable_http import streamable_http_client      # mcp 2.x, and late 1.x
    MCP_V2 = True                     # meaning: the transport takes the HTTP client itself
except ImportError:
    MCP_V2 = False
    try:
        from mcp.client.streamable_http import streamablehttp_client   # mcp 1.x
    except ImportError:  # pragma: no cover
        MCP_AVAILABLE = False

CALL_TIMEOUT = 60
CONNECT_TIMEOUT = 30
WATCH_S = 2.0          # how often a connected program is checked against the connection watcher


def _resolves_public(url: str) -> None:
    """Raise when a name resolves to an address only this machine can reach. A name that does
    not resolve is left for the connection to report. This narrows DNS rebinding and does not
    close it: the SDK resolves again when it connects."""
    host = urlsplit(url).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return
    for info in infos:
        if (why := _address_refused(str(info[4][0]).split("%")[0])):
            raise RuntimeError(why)


class _NonJsonStdoutFilter(logging.Filter):
    """Some community MCP servers print banners / console.table boxes to STDOUT,
    corrupting their own JSON-RPC stream. The SDK skips those lines but logs a full
    traceback PER LINE ("Failed to parse JSONRPC message") — a table dump becomes a
    wall of scary errors. The stream self-recovers, so drop that specific noise and
    keep everything else the SDK logs."""
    dropped = 0

    def filter(self, record: logging.LogRecord) -> bool:
        if "Failed to parse JSONRPC message" in record.getMessage():
            _NonJsonStdoutFilter.dropped += 1
            return False
        return True


logging.getLogger("mcp.client.stdio").addFilter(_NonJsonStdoutFilter())

_name_rx = re.compile(r"[^a-zA-Z0-9_-]+")


def _safe(name: str) -> str:
    return _name_rx.sub("_", name)[:24].strip("_") or "srv"


def _extended_path() -> str:
    """PATH for spawning MCP servers. A GUI-launched AgentOS (macOS LaunchAgent,
    Linux systemd) inherits a minimal PATH where npx/uvx don't exist — extend it
    with the places node/uv actually live."""
    import glob
    home = os.path.expanduser("~")
    extra = [
        f"{home}/.local/bin",            # uv / uvx / pipx
        "/opt/homebrew/bin",             # Homebrew (Apple Silicon)
        "/usr/local/bin",                # Homebrew (Intel) / system node
        f"{home}/.cargo/bin",
        f"{home}/Library/pnpm",
        f"{home}/.bun/bin",
        "/snap/bin",
    ]
    # nvm installs node under versioned dirs — take the newest
    nvm = sorted(glob.glob(f"{home}/.nvm/versions/node/*/bin"), reverse=True)
    extra += nvm[:1]
    cur = os.environ.get("PATH", "")
    parts = [p for p in cur.split(os.pathsep) if p]
    for p in extra:
        if p not in parts and os.path.isdir(p):
            parts.append(p)
    return os.pathsep.join(parts)


#: a header that stands for "whatever GitHub sign-in this account has now" (gitlink.token)
GITHUB_SIGNIN = "github:sign-in"


def _opened(values, name: str = "") -> dict:
    """A server's env or headers as the server gets them: a key kept in the vault (vault.adopt
    moves any value whose name reads as a secret) is opened here, in this account, for this one
    start. A key that can't be opened right now (set to work only while you're signed in, with
    nobody signed in) is left out, and the server says what it lacks."""
    from . import vault
    out = {}
    for k, v in (values or {}).items():
        if vault.is_ref(v):
            try:
                v = vault.get(v, f"MCP server {name}".strip())
            except Exception:
                v = ""
            if not v:
                continue
        if str(v) == GITHUB_SIGNIN:          # GitHub's own server uses the account's sign-in, which is renewed every few hours
            from . import gitlink
            t = gitlink.token()
            if not t:
                continue
            v = f"Bearer {t}"
        out[k] = str(v)
    return out


def opened_url(conf: dict, name: str = "") -> str:
    """A server's address as it connects: an address that carried a private token is kept in
    the vault (claudeconn.conf_for) and opened here, for this one start. '' when it can't be."""
    url = str((conf or {}).get("url") or "")
    from . import vault
    if vault.is_ref(url):
        try:
            return vault.get(url, f"MCP server {name}".strip()) or ""
        except Exception:
            return ""
    return url


def _resolve_command(cmd: str) -> str:
    """Absolute path for an MCP server command, searched over the extended PATH."""
    import shutil
    if os.path.sep in cmd:
        return cmd
    return shutil.which(cmd, path=_extended_path()) or cmd


# What a tool server is never handed from this server's own environment. Provider keys and
# the home's storage key sit there (cloud hosts put them there), and a stranger's package
# has no use for them. An admin's server keeps the rest, because npx and uvx read proxies,
# caches and NODE_* settings. Anything it really needs goes in the server's own `env`.
_ENV_SECRET = re.compile(r"(KEY|TOKEN|SECRET|PASS|AUTH|CRED|COOKIE|SESSION|PRIVATE)", re.I)
_ENV_KEEP = {"XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_SESSION_TYPE", "SSH_AUTH_SOCK"}
_ENV_OURS = ("AGENTOS_", "BENTO_", "CLAUDE", "ANTHROPIC_", "OPENAI_", "GEMINI_", "GOOGLE_")
# Set on the jail program itself, so they'd run before it has jailed anything: the account
# chooses `env`, and LD_PRELOAD from there would be its code outside the jail.
_ENV_LOADER = re.compile(r"^(LD_|DYLD_|GCONV_PATH$|GETCONF_DIR$|LOCPATH$|NLSPATH$|MALLOC_|GLIBC_TUNABLES$|"
                         r"HOSTALIASES$|RESOLV_HOST_CONF$|TMPDIR$|BASH_ENV$|ENV$)")


def _restricted() -> bool:
    """Is this server being started for an account that is not an admin? '' is the machine."""
    uid = usersmod.current() or ""
    return bool(uid) and usersmod.enabled() and not usersmod.is_admin(uid)


def _address_refused(host: str) -> str:
    """Why an account may not point a server at this host, or ''. The connection is made from
    this machine, so an address only it can reach would be read on the account's behalf."""
    h = (host or "").strip().strip("[]").rstrip(".").lower()
    if not h:
        return "That server has no address."
    bad = "A tool server has to be on the public internet. Ask an admin to add one on this network."
    if h == "localhost" or h.endswith((".localhost", ".local", ".lan", ".internal")):
        return bad
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return ""
    # an IPv4 address written as IPv6 is the same machine
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return "" if ip.is_global else bad


def refusal(conf: dict) -> str:
    """Why this account may not have this server, in a sentence, or ''. An admin may have any.
    Checked when it is saved, for the sentence, and again when it starts, because the agent's
    tools, the Store and an app import all write this list."""
    if not _restricted():
        return ""
    if (conf.get("transport") or "stdio") == "http":
        u = urlsplit(opened_url(conf))
        if u.scheme not in ("http", "https"):
            return "A tool server's address has to start with http or https."
        return _address_refused(u.hostname or "")
    from .tools import sandbox_mechanism
    if not sandbox_mechanism():
        return ("A program as a tool server needs bubblewrap on this machine, so it can run "
                "inside your account. Ask an admin to install it, or use a server with a URL.")
    return ""


def stdio_launch(conf: dict, name: str = "") -> tuple[str, list[str], dict]:
    """(program, arguments, environment) for a stdio server, jailed for an account.

    An account's program runs in the same jail as its Terminal: its own home, everyone
    else's hidden, nothing of the machine's secrets, no fallback to running it bare. It
    used to run as the server's user with the whole environment, and read every home.
    """
    cmd = shlex.split(conf.get("command", ""))
    args = shlex.split(conf.get("args", "") or "")
    if not cmd:
        raise ValueError("no command configured")
    exe = _resolve_command(cmd[0])
    if os.path.sep not in exe:
        raise FileNotFoundError(
            f"'{cmd[0]}' not found — install it (node/npm for npx, uv for uvx) "
            f"or use an absolute path in the server's command")
    own = _opened(conf.get("env"), name)
    if not _restricted():
        # An allow-list: this process holds provider keys, and a server gets what its own settings
        # name and nothing else of ours. npx -> node -> the server must inherit the SAME extended
        # PATH, or they fail even when npx itself resolved.
        from . import executors
        env = {**{k: v for k, v in os.environ.items() if k in executors.ENV_KEEP or k.startswith("LC_")},
               "PATH": _extended_path(), **own}
        argv = [exe, *cmd[1:], *args]
        # a server from the public registry is somebody else's program: jailed where a jail can start
        if conf.get("jail") and executors.JAIL_ENFORCED and executors.jail_ready():
            argv = executors.jail_server(argv, name or "server")
        return argv[0], argv[1:], env
    if (why := refusal(conf)):
        raise RuntimeError(why)
    from .tools import bwrap_argv, folder_binds, sandbox_exec_argv, sandbox_mechanism
    uid = usersmod.current() or ""
    home = os.path.realpath(str(usersmod.home_for(uid)))
    os.makedirs(home, exist_ok=True)
    real_exe = os.path.realpath(exe)
    host_home = os.path.realpath(os.path.expanduser("~"))
    if real_exe.startswith(host_home + os.sep):
        raise RuntimeError(f"{cmd[0]} is installed in a home folder, so it can't run inside your "
                           "account. Ask an admin to install it for everyone.")
    ro, rw = folder_binds(usersmod.cfg_for(uid), uid)
    if sandbox_mechanism() == "bwrap":
        from .tools import jail_hides, jail_root as _jail_root
        if jail_hides(real_exe, [_jail_root(home), *rw, *ro], [os.path.realpath(str(cfgmod.AGENTOS_HOME))]):
            raise RuntimeError(f"{cmd[0]} is in {os.path.dirname(real_exe)}, which your account can't see, "
                               "so it can't run inside your account. Ask an admin to install it for everyone.")
        # the whole machine home is blanked, not only users/: where it sits outside /home
        # (a container's /data) its session key would otherwise be readable from here
        # own_env: a server's own settings often hold its API key, which --setenv would put on a
        # command line. The environment below is the program's whole environment.
        argv = bwrap_argv(home, [exe, *cmd[1:], *args], chdir=home, extra=rw, ro_extra=ro,
                          hide=[os.path.realpath(str(cfgmod.AGENTOS_HOME))], own_env=True)
    else:
        argv = sandbox_exec_argv(home, shlex.join([exe, *cmd[1:], *args]), chdir=home, extra=rw, ro_extra=ro,
                                 hide=[os.path.realpath(str(cfgmod.AGENTOS_HOME))])
    argv[0] = shutil.which(argv[0]) or argv[0]
    from .tools import jail_env, jail_root
    env = {**jail_env(jail_root(home)), "PATH": _extended_path(),
           **{k: v for k, v in own.items() if not _ENV_LOADER.match(k)}}
    return argv[0], argv[1:], env


def _tell() -> None:
    """A server's state changed: every open window of this account that shows tool servers hears it
    (livetopics). Found by the live run: an open MCP Servers window went on reading "connecting…"
    after its server was ended, because only a save ever told it to look again."""
    with contextlib.suppress(Exception):
        from . import livetopics
        livetopics.changed(("mcp",), usersmod.current() or "")


def _snap(conf: dict) -> str:
    try:
        return json.dumps(conf, sort_keys=True, default=str)
    except Exception:  # noqa: BLE001
        return repr(conf)


def _plain_error(e: BaseException, conf: dict) -> str:
    """Why a server didn't start, for the person who added it. A program that isn't here read as
    "FileNotFoundError: [Errno 2] No such file or directory: 'npx'"."""
    from . import mcp_oauth
    leaf = mcp_oauth._leaf(e)[:300]
    if leaf.startswith("FileNotFoundError") and (conf or {}).get("transport") != "http":
        name = os.path.basename(str((conf or {}).get("command") or "").split(" ")[0]) or "its program"
        return f"It needs {name}, which isn't on this computer."
    return leaf


class MCPServer:
    def __init__(self, name: str, conf: dict):
        self.name = name
        self.conf = conf
        self.session = None
        self.tools: list[dict] = []       # raw MCP tool defs
        self.instructions = ""            # server-provided usage guidance (from initialize)
        self.status = "connecting"        # connecting | connected | error | disabled
        self.error = ""
        self._closed = asyncio.Event()
        self.task: asyncio.Task | None = None
        self.wants_signin = False         # diagnose found a sign-in it can do: the manager switches it
        self.snap = _snap(conf)           # what it was started with, so a reload leaves it alone if unchanged
        self.net = ""                     # its program's mark for the connection watcher (netwatch.py)
        self.held = False                 # ended by the watcher: started again only when somebody says so

    async def _run(self, on_change):
        transport, url = self.conf.get("transport", "stdio"), ""
        try:
            if (why := await asyncio.to_thread(refusal, self.conf)):   # may open the vault
                raise RuntimeError(why)
            if transport == "http":
                headers = await asyncio.to_thread(_opened, self.conf.get("headers"), self.name)
                url = await asyncio.to_thread(opened_url, self.conf, self.name)
                if not url:
                    raise RuntimeError("its address is in the vault and can't be opened right now")
                if _restricted():
                    # the name's answer, right before connecting: the save only saw the name
                    await asyncio.to_thread(_resolves_public, url)
                # `auth: "oauth"` is the whole configuration for a first-party remote
                # server — no key to paste, because the token is obtained by asking
                # the user once and then refreshed. Without this the connection gets
                # a 401 it cannot answer; see mcp_oauth.py.
                auth = None
                if (self.conf.get("auth") or "") == "oauth":
                    from . import mcp_oauth
                    auth = mcp_oauth.provider_for(
                        self.name, url, scope=self.conf.get("scope", "") or "")
                    if auth is None:
                        raise RuntimeError(
                            "this server needs OAuth, which this MCP SDK is too old "
                            "to do — upgrade the 'mcp' package")
                    # a sign-in that is kept and can't be opened yet is waited for, never started over
                    await asyncio.to_thread(mcp_oauth.check_open, self.name, url)
                    self.status = "authorizing" if not mcp_oauth.has_tokens(self.name, url) \
                        else self.status
                async with _http_streams(url, headers or None, auth) as (read, write):
                    await self._serve(read, write, on_change)
            else:
                exe, argv, env = stdio_launch(self.conf, self.name)
                # the program's own connections are watched and asked about (netwatch.py); the mark
                # is how its process is known, since the SDK starts it
                from . import netwatch
                # the names it is expected to reach, read from how it is started (npx fetches from
                # the npm registry at every start): the watcher's question can then say the name,
                # and a remembered yes covers the name's other addresses too
                o = netwatch.origin("mcp", self.name, hosts=netwatch.hosts_for(
                    [exe, *argv], {k: v for k, v in (self.conf.get("env") or {}).items()
                                   if not str(v).startswith("vault:")}))
                self.net = o["token"]
                env = netwatch.tag_env(env, o)
                params = StdioServerParameters(command=exe, args=argv, env=env)
                async with stdio_client(params) as (read, write):
                    await self._serve(read, write, on_change)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # anyio may raise ExceptionGroup
            self.status = "error"
            from . import mcp_oauth
            self.error = _plain_error(e, self.conf)
            self.session = None
            if self.net:
                from . import netwatch
                why = netwatch.ended(self.net)
                if why:
                    # the watcher ended it over a connection: said as that, and not started again by
                    # somebody else's change (each start asked again and raised the alert again)
                    self.error, self.held = why, True
            locked = isinstance(e, mcp_oauth.Locked)
            if locked:
                self.error = str(e) + "."
            if transport == "http" and url and not locked:
                # said as the step that failed, found by asking the server (mcp_oauth.diagnose),
                # never "ExceptionGroup"; one that only wants a sign-in is switched to one
                try:
                    d = await asyncio.wait_for(mcp_oauth.diagnose(url), timeout=30)
                except Exception:                                              # noqa: BLE001
                    d = {}
                keyed = any(str(k).lower() == "authorization" for k in (self.conf.get("headers") or {}))
                if d.get("step") == "needs_key" and keyed:
                    d["words"] = d["words"].split(" wants a key")[0] + " refused the key it was given. Check it in the Store, under Connectors."
                if d.get("step") == "needs_signin" and (self.conf.get("auth") or "") == "oauth":
                    # it does sign in this way: what went wrong is the sign-in itself, said as it was
                    d["words"] = f"Signing in didn't work ({self.error}). Press Sign in to try again."
                if d.get("words") and d.get("step") != "answers":
                    self.error = d["words"]
                self.wants_signin = bool(d.get("signin")) and (self.conf.get("auth") or "") != "oauth" and not keyed
            await on_change(self)

    async def _serve(self, read, write, on_change):
        async with ClientSession(read, write) as session:
            init = await self._patient(session.initialize())
            self.instructions = (getattr(init, "instructions", "") or "").strip()
            resp = await asyncio.wait_for(session.list_tools(), timeout=CONNECT_TIMEOUT)
            self.tools = [
                {"name": t.name, "description": t.description or "",
                 "parameters": _field(t, "input_schema", "inputSchema") or {"type": "object", "properties": {}},
                 "hint_reads": _reads_hint(t)}
                for t in resp.tools
            ]
            self.session = session
            self.status = "connected"
            self.error = ""
            await on_change(self)
            await self._watch()
        self.session = None

    async def _watch(self):
        """Connected, until it is closed. The connection watcher may stop its program to ask a
        person, or end it: found on a live run, a program ended after its first answer went on
        reading "connected" for good, and every call to it hung."""
        while not self._closed.is_set():
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._closed.wait(), WATCH_S)
            if not self.net or self._closed.is_set():
                continue
            from . import netwatch
            why = netwatch.ended(self.net)
            if why:
                raise RuntimeError(why)
            c = netwatch.asking(self.net)
            if c is not None:
                if self.status != "asking":
                    _tell()
                self.status = "asking"
                self.error = f"Waiting for your answer: it wants to connect to {c.get('name') or c.get('ip') or 'an address'}."
            elif self.status == "asking":
                self.status, self.error = "connected", ""
                _tell()

    async def _patient(self, coro):
        """Wait for the first answer, and keep waiting while a person is being asked where the
        program may connect: it is stopped until they answer, so "timed out after 30 s" was the
        server giving up on a program somebody was about to allow."""
        task = asyncio.ensure_future(coro)
        deadline = time.monotonic() + CONNECT_TIMEOUT
        try:
            while True:
                done, _ = await asyncio.wait({task}, timeout=1.0)
                if done:
                    return task.result()
                c = None
                if self.net:
                    from . import netwatch
                    c = netwatch.asking(self.net)
                if c is not None:
                    if self.status != "asking":
                        _tell()
                    self.status = "asking"
                    to = c.get("name") or c.get("ip") or "an address"
                    self.error = f"Waiting for your answer: it wants to connect to {to}."
                    deadline = time.monotonic() + CONNECT_TIMEOUT
                    continue
                if self.status == "asking":
                    self.status, self.error = "connecting", ""
                    _tell()
                if time.monotonic() > deadline:
                    raise asyncio.TimeoutError(f"no answer from it in {CONNECT_TIMEOUT} seconds")
        finally:
            if not task.done():
                task.cancel()

    def close(self):
        self._closed.set()
        if self.task and not self.task.done():
            self.task.cancel()


def _reads_hint(t) -> bool:
    """The server says this tool only reads: MCP's readOnlyHint, and not destructiveHint.
    It is the server's word, and a server the person connected already acts on its own
    side whatever we call; what it changes here is only whether Bento treats the call as a
    read (asked like fetching a page) or as an action (held after outside content)."""
    ann = _field(t, "annotations", "annotations")
    if ann is None:
        return False
    ro = _field(ann, "read_only_hint", "readOnlyHint")
    if ro is None and isinstance(ann, dict):
        ro = ann.get("readOnlyHint")
    de = _field(ann, "destructive_hint", "destructiveHint")
    if de is None and isinstance(ann, dict):
        de = ann.get("destructiveHint")
    return ro is True and de is not True


def reads(cfg: dict, server: str, tool: str, hint: bool) -> tuple[bool, str]:
    """Does this MCP tool only read? (answer, whose word). A person's mark in Settings wins over
    the server's readOnlyHint; with neither it is an action. Asked by Toolbox.risk_of."""
    mine = ((cfg or {}).get("mcp_reads") or {}).get(server) or {}
    if isinstance(mine, dict) and tool in mine and isinstance(mine[tool], bool):
        return mine[tool], "you"
    return bool(hint), "server" if hint else ""


def _field(obj, snake: str, camel: str, default=None):
    """A field of an SDK object by its 2.x name or its 1.x one. mcp 2.x renamed them to snake_case,
    and a getattr of the old name answers None quietly: tool errors read as results."""
    v = getattr(obj, snake, None)
    return v if v is not None else getattr(obj, camel, default)


@contextlib.asynccontextmanager
async def _http_streams(url: str, headers, auth):
    """(read, write) for a streamable-HTTP server, through the guarded client, on either SDK."""
    if MCP_V2:
        from mcp.shared._httpx_utils import MCP_DEFAULT_SSE_READ_TIMEOUT, MCP_DEFAULT_TIMEOUT
        from . import netguard
        try:
            import httpx2 as lib                  # mcp 2.x takes only an httpx2 client
            make = netguard.client2
        except ImportError:
            import httpx as lib                   # late 1.x: the same call, on httpx
            make = netguard.client
        kw = {"timeout": lib.Timeout(MCP_DEFAULT_TIMEOUT, read=MCP_DEFAULT_SSE_READ_TIMEOUT)}
        if headers:
            kw["headers"] = headers
        if auth is not None:
            kw["auth"] = auth
        async with make(local_ok=_local_ok(), **kw) as hc:
            async with streamable_http_client(url, http_client=hc) as streams:
                yield streams[0], streams[1]
        return
    ctx = streamablehttp_client(url, headers=headers, auth=auth, **_guarded_for_account())
    async with ctx as (read, write, _):
        yield read, write


def _local_ok() -> bool:
    from . import users as usersmod
    return not usersmod.enabled() or usersmod.is_admin(usersmod.current() or "")


def _guarded_for_account() -> dict:
    """An account that isn't an admin chooses its own server address, and this machine connects
    to it: the guarded client, every hop. An admin's or a single user's local MCP server is theirs
    to run on this machine, so that path keeps working, minus the metadata addresses."""
    from . import netguard
    from . import users as usersmod

    local_ok = _local_ok()

    def factory(headers=None, timeout=None, auth=None):
        return netguard.client(local_ok=local_ok, follow_redirects=True, headers=headers, timeout=timeout, auth=auth)
    return {"httpx_client_factory": factory}


class MCPManager(usersmod.Scoped):
    def __init__(self, cfg: dict, store=None):
        self.cfg = cfg
        self.store = store
        self.servers: dict[str, MCPServer] = {}

    async def _on_change(self, srv: MCPServer):
        if srv.status == "error" and srv.wants_signin and self.servers.get(srv.name) is srv:
            # a server added by its address alone (the registry, a README, the agent) that turns out
            # to want a sign-in: saved as one and started again, so it asks the person instead of
            # sitting in error (the rule asks_sign_in applies at the MCP app's save)
            srv.wants_signin = False
            conf = (self.cfg.get("mcp_servers") or {}).get(srv.name)
            if isinstance(conf, dict) and (conf.get("auth") or "") != "oauth":
                conf["auth"] = "oauth"
                try:
                    from . import config as cfgmod
                    cfgmod.save_config(self.cfg)
                except Exception:                                              # noqa: BLE001
                    pass
                if self.store:
                    self.store.log("mcp", f"MCP '{srv.name}' asks for a sign-in: switched to signing in")
                fresh = MCPServer(srv.name, conf)
                self.servers[srv.name] = fresh
                fresh.task = asyncio.create_task(fresh._run(self._on_change))
                return
        _tell()
        if self.store:
            msg = (f"MCP '{srv.name}' connected ({len(srv.tools)} tools)"
                   if srv.status == "connected" else f"MCP '{srv.name}' failed: {srv.error}")
            self.store.log("mcp", msg)
            if srv.status == "connected":
                # a registered server's manual page learns its real tool list on connect
                try:
                    from . import mcp_store
                    mcp_store.refresh_doc(self.store, srv.name, conf=srv.conf,
                                          live={"status": "connected", "tools": srv.tools,
                                                "instructions": srv.instructions})
                except Exception:
                    pass

    async def start(self):
        await self.reload()

    async def reload(self, restart=(), force: bool = False):
        """Connect to match the current config. A server that is connected with the settings it was
        started with is left running: every change to ONE server used to stop and start all of
        them, which dropped sessions in the middle of a turn and made every program that fetches
        from a registry at start ask where it may connect again. `restart` names servers to start
        again whatever their settings say (a sign-in, a new key behind the same reference);
        `force` starts everything again."""
        want = self.cfg.get("mcp_servers") or {}
        keep: dict[str, MCPServer] = {}
        for name, srv in list(self.servers.items()):
            conf = want.get(name)
            same = isinstance(conf, dict) and _snap(conf) == srv.snap
            if (same and not force and name not in restart and MCP_AVAILABLE
                    and (srv.status in ("connected", "disabled") or srv.held)):
                keep[name] = srv
                continue
            srv.close()
        self.servers = {}
        if not MCP_AVAILABLE:
            return
        for name, conf in want.items():
            if name in keep:
                self.servers[name] = keep[name]
                continue
            if not conf.get("enabled", True) or conf.get("signed_out"):     # signed out rests until a person signs in
                srv = MCPServer(name, conf)
                srv.status = "disabled"
                self.servers[name] = srv
                continue
            srv = MCPServer(name, conf)
            self.servers[name] = srv
            srv.task = asyncio.create_task(srv._run(self._on_change))

    async def stop(self):
        for srv in self.servers.values():
            srv.close()

    # -- agent-facing surface -------------------------------------------------

    def tool_schemas(self) -> list[dict]:
        out = []
        seen: set[str] = set()
        for srv in self.servers.values():
            if srv.status != "connected":
                continue
            for t in srv.tools:
                name = f"mcp_{_safe(srv.name)}_{_safe(t['name'])}"[:64]
                if name in seen:  # truncation collision — disambiguate deterministically
                    import hashlib
                    suffix = hashlib.sha1(f"{srv.name}/{t['name']}".encode()).hexdigest()[:6]
                    name = f"{name[:57]}_{suffix}"
                seen.add(name)
                out.append({
                    "name": name,
                    "description": f"[MCP:{srv.name}] {t['description']}"[:2000],
                    "parameters": t["parameters"],
                    "_mcp": (srv.name, t["name"]),
                })
        return out

    def _cfg_now(self) -> dict:
        return getattr(self, "cfg", None) or {}

    def hint_reads(self, server: str, tool: str) -> bool:
        srv = self.servers.get(server)
        for t in (srv.tools if srv else []):
            if t["name"] == tool:
                return bool(t.get("hint_reads"))
        return False

    def resolve(self, tool_name: str):
        """Map an agent tool name back to (server, real_tool) or None."""
        for t in self.tool_schemas():
            if t["name"] == tool_name:
                return t["_mcp"]
        return None

    @staticmethod
    def _payload(block) -> tuple[str, str]:
        """(base64 data, mime) out of an MCP content block, or ('', '').

        Handles the three shapes servers actually send: ImageContent/AudioContent
        (`.data` + `.mimeType`), EmbeddedResource (`.resource.blob`), and a bare
        BlobResourceContents. Text resources are left to the text path.
        """
        data = getattr(block, "data", None)
        if isinstance(data, str) and data:
            return data, _field(block, "mime_type", "mimeType") or ""
        resource = getattr(block, "resource", None)
        if resource is not None:
            blob = getattr(resource, "blob", None)
            if isinstance(blob, str) and blob:
                return blob, _field(resource, "mime_type", "mimeType") or ""
        return "", ""

    async def call(self, server: str, tool: str, args: dict,
                   context: dict | None = None) -> str:
        """Call an MCP tool and keep everything it returns.

        This used to throw away every non-text block, rendering an image, a video
        or a voice clip as the literal string "[image]" — which made every media
        MCP (Higgsfield, Canva, ElevenLabs, anything that draws or speaks)
        useless: the agent would report success and hold nothing.

        Non-text blocks are now written into the asset store and reported in a
        JSON envelope:

            {"text": "...", "__media__": [{"asset_id", "kind", "mime", "title"}],
             "__image__": "<path>"}

        `__image__` is the shape agent.py has always understood for vision, and it
        is populated only for images, because no provider path accepts video or
        audio bytes — those travel as asset ids the agent can act on, which is
        true, rather than as an attachment that would silently not arrive.
        """
        srv = self.servers.get(server)
        if not srv or srv.status != "connected" or not srv.session:
            return f"[error] MCP server '{server}' is not connected"
        try:
            res = await asyncio.wait_for(srv.session.call_tool(tool, args or {}), timeout=CALL_TIMEOUT)
        except asyncio.TimeoutError:
            return f"[error] MCP call {server}/{tool} timed out after {CALL_TIMEOUT}s"
        except Exception as e:
            return f"[error] MCP call failed: {type(e).__name__}: {e}"

        ctx = context or {}
        parts: list[str] = []
        media: list[dict] = []
        first_image_path = ""
        if not hasattr(res, "content"):
            # mcp 2.x: a server may answer with a request for more input instead of a result.
            # Nothing here can answer it on a person's behalf, so it is said, never guessed.
            return (f"[error] {server}/{tool} asked for more input before it would answer, and "
                    "Bento can't answer that kind of question for you yet")
        for c in res.content or []:
            ctype = getattr(c, "type", "")
            if ctype == "text":
                parts.append(c.text)
                continue
            b64, mime = self._payload(c)
            if not b64:
                # a block with no payload at all — say what it was rather than
                # implying content arrived
                parts.append(f"[{ctype or 'content'} with no data]")
                continue
            if not self.store:
                parts.append(f"[{ctype or 'content'}: {mime or 'unknown type'}, "
                             f"not stored — no asset store on this instance]")
                continue
            try:
                from . import assets as assetmod
                row = await assetmod.put_base64(
                    self.store, b64, mime=mime,
                    name=f"{tool}{assetmod.ext_for(mime)}",
                    title=f"{tool} · {server}",
                    prompt=str(args.get("prompt") or "")[:1000],
                    source=f"mcp:{server}/{tool}",
                    conversation_id=str(ctx.get("conversation_id") or ""),
                    run_id=str(ctx.get("run_id") or ""),
                    space_id=str(ctx.get("space_id") or ""))
            except Exception as e:  # storing must never lose the whole tool result
                parts.append(f"[{ctype or 'content'} received but could not be stored: {e}]")
                continue
            if not row:
                parts.append(f"[{ctype or 'content'} received but was empty or too large to store]")
                continue
            media.append({"asset_id": row["id"], "kind": row["kind"], "mime": row["mime"],
                          "title": row.get("title", ""), "bytes": row.get("bytes", 0)})
            if row["kind"] == "image" and not first_image_path:
                first_image_path = row.get("path") or ""
            parts.append(f"[{row['kind']} saved as asset {row['id']}"
                         f"{' · ' + row['mime'] if row.get('mime') else ''}]")

        text = "\n".join(p for p in parts if p) or "(no content)"
        if _field(res, "is_error", "isError"):
            return f"[error] {text}"
        if not media:
            return text
        envelope = {"text": text, "__media__": media}
        if first_image_path:
            envelope["__image__"] = first_image_path
        return json.dumps(envelope)

    def status(self) -> list[dict]:
        from . import mcp_oauth
        waiting = {p["name"]: p for p in mcp_oauth.pending_status()}   # this account's
        out = []
        for name, srv in self.servers.items():
            auth = srv.conf.get("auth", "") or ""
            pend = waiting.get(name)
            out.append({
                "name": name,
                "transport": srv.conf.get("transport", "stdio"),
                "command": srv.conf.get("command", ""),
                "args": srv.conf.get("args", ""),
                "url": srv.conf.get("url", ""),
                "env": srv.conf.get("env") or {},
                "headers": srv.conf.get("headers") or {},
                "enabled": srv.conf.get("enabled", True),
                "signed_out": bool(srv.conf.get("signed_out")),
                # An OAuth server has three states a key-based one does not: never
                # signed in, waiting for the human, and signed in. The UI needs all
                # three to avoid calling "waiting for you" an error.
                "auth": auth,
                "authorized": mcp_oauth.has_tokens(name, srv.conf.get("url", "")) if auth == "oauth" else True,
                "auth_url": (pend or {}).get("url", ""),
                "status": "authorizing" if pend else srv.status,
                "error": srv.error,
                "held": bool(srv.held),
                "instructions": srv.instructions,
                "tools": [{"name": t["name"],
                           "description": t["description"],
                           "params": list((t.get("parameters") or {}).get("properties", {}).keys()),
                           # the server's own mark, and what counts (a person's word wins)
                           "hint_reads": bool(t.get("hint_reads")),
                           "reads": reads(self._cfg_now(), name, t["name"], bool(t.get("hint_reads")))[0]}
                          for t in srv.tools],
            })
        return out
