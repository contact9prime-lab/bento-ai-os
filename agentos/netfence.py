"""A network fence for an agent CLI that keeps a shell of its own: Codex.

A mission promises what every step can reach. Claude Code and Antigravity CLI can switch every
tool of their own off, so all they reach is Bento's tools over the bridge. Codex can't: its
`unified_exec` shell stays on whatever flag it is given (measured on 0.157 and 0.178). So for a
mission Codex runs inside a jail that holds nothing to read and nowhere to send it:

- the strict jail (only the system's own folders), an empty working folder, no home;
- its own network namespace, where the only ways out are two loopback ports opened by a small
  relay (`RELAY`, run inside the jail with the system's python): one is an HTTP CONNECT proxy
  that lets through its own API hosts and nothing else (`hosts_for`), the other is Bento's
  bridge (and a gateway on this machine named for it, `loopback_ports`). Every end is a unix
  socket this process serves (`Fence`), so the allow-list is ours.

Measured on codex-cli 0.178.0: it honours HTTPS_PROXY for its API and its websocket, and with an
API key it called only api.openai.com and chatgpt.com (plus github.com and api.github.com for an
update check, which the fence refuses). It does not read OPENAI_BASE_URL. What stays possible is said, never hidden: its shell can read the
system's own folders and its own sign-in, and talk to OpenAI's hosts.
"""
from __future__ import annotations

import asyncio
import base64
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

#: Where each fenced CLI's own model lives. A host is matched whole; nothing else gets out.
HOSTS = {
    "codex": ("api.openai.com", "chatgpt.com", "auth.openai.com"),
}
#: The relay's proxy port inside the jail's own network (nothing else listens there).
PROXY_PORT = 18080
#: The CLIs that need the fence to run a mission (the rest switch their own tools off).
FENCED_BY_JAIL = tuple(HOSTS)

#: Runs inside the jail as the CLI's parent: opens the two loopback ports, then runs the CLI with
#: the same stdin, stdout and stderr, and ends with its exit code. Stdlib only, run with -I.
RELAY = r'''
import os, signal, socket, subprocess, sys, threading
i = sys.argv.index("--")
pairs, cmd = sys.argv[1:i], sys.argv[i + 1:]

def pipe(a, b):
    try:
        while True:
            d = a.recv(65536)
            if not d:
                break
            b.sendall(d)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

def serve(srv, path):
    while True:
        try:
            c, _ = srv.accept()
        except OSError:
            return
        u = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            u.connect(path)
        except OSError:
            c.close()
            continue
        threading.Thread(target=pipe, args=(c, u), daemon=True).start()
        threading.Thread(target=pipe, args=(u, c), daemon=True).start()

for j in range(0, len(pairs), 2):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", int(pairs[j])))
    srv.listen(64)
    threading.Thread(target=serve, args=(srv, pairs[j + 1]), daemon=True).start()
p = subprocess.Popen(cmd)
for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, lambda s, f: p.send_signal(s))
sys.exit(p.wait())
'''

_PROBE: dict = {}


def python_inside() -> str:
    """A python the strict jail can run: one under the system's own folders."""
    from .tools import STRICT_SYSTEM
    for cand in ("/usr/bin/python3", "/usr/local/bin/python3", shutil.which("python3") or ""):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            real = os.path.realpath(cand)
            if any(real == p or real.startswith(p + "/") for p in STRICT_SYSTEM):
                return cand
    return ""


def ready(refresh: bool = False) -> bool:
    """Can this machine fence a CLI's network? Asked of bwrap once: a jail with its own network,
    the system's python inside, a loopback port. No jail, or no python, is no."""
    if "ok" in _PROBE and not refresh:
        return _PROBE["ok"]
    ok = False
    bw = shutil.which("bwrap") if sys.platform.startswith("linux") else None
    py = python_inside()
    if os.environ.get("AGENTOS_NET_FENCE") in ("0", "1"):
        ok = os.environ["AGENTOS_NET_FENCE"] == "1"
    elif bw and py:
        from .tools import jail_base
        probe = [bw, *jail_base(True), "--dev", "/dev", "--proc", "/proc", "--unshare-net",
                 "--unshare-pid", "--die-with-parent", py, "-I", "-c",
                 "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print('ok')"]
        try:
            r = subprocess.run(probe, capture_output=True, text=True, timeout=10)
            ok = r.returncode == 0 and "ok" in r.stdout
        except (OSError, subprocess.SubprocessError):
            ok = False
    _PROBE["ok"] = ok
    return ok


def why_not() -> str:
    """The sentence for a machine that can't fence a CLI's network."""
    if not sys.platform.startswith("linux"):
        return "only Linux can wall it off from the network for a mission"
    if not shutil.which("bwrap"):
        return "this machine has no bubblewrap to wall it off (install the bubblewrap package)"
    if not python_inside():
        return "this machine's system has no python3 for the jail's network relay"
    return "this machine refused to give it a network of its own (no user namespaces)"


#: An OpenAI-compatible Responses server Codex is pointed at instead of OpenAI's (a company's
#: gateway, or a stand-in for testing): `executors.build_bridge_run` adds it as Codex's provider.
CODEX_BASE = "AGENTOS_CODEX_BASE"


def codex_base() -> str:
    return (os.environ.get(CODEX_BASE) or "").strip()


def _loopback(host: str) -> bool:
    return host in ("127.0.0.1", "localhost", "::1")


def hosts_for(engine: str) -> tuple[str, ...]:
    """The hosts a fenced CLI may reach: its own model's, plus a gateway named for it."""
    hosts = list(HOSTS.get(engine, ()))
    base = codex_base() if engine == "codex" else ""
    h = (urlparse(base).hostname or "").lower() if base else ""
    if h and not _loopback(h) and h not in hosts:
        hosts.append(h)
    return tuple(hosts)


def loopback_ports(engine: str, bridge_url: str) -> list[int]:
    """The ports on this machine the CLI may reach from inside its own network: Bento's bridge,
    and a gateway on this machine named for it. Each is relayed to the same port here."""
    ports = [urlparse(bridge_url).port or 80]
    base = codex_base() if engine == "codex" else ""
    u = urlparse(base) if base else None
    if u and u.hostname and _loopback(u.hostname.lower()):
        p = u.port or (443 if u.scheme == "https" else 80)
        if p not in ports:
            ports.append(p)
    return ports


def _upstream() -> tuple[str, int, str] | None:
    """This process's own HTTPS proxy, if it has one: the fence goes out through it too."""
    raw = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or ""
    if not raw:
        return None
    u = urlparse(raw if "://" in raw else "http://" + raw)
    if not u.hostname:
        return None
    auth = ""
    if u.username:
        auth = base64.b64encode(f"{unquote(u.username)}:{unquote(u.password or '')}".encode()).decode()
    return u.hostname, int(u.port or 80), auth


def _no_proxy(host: str) -> bool:
    np_ = os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or ""
    for part in (p.strip().lower().lstrip(".") for p in np_.split(",")):
        if part and (host == part or host.endswith("." + part) or part == "*"):
            return True
    return False


class Fence:
    """The outside end of one run's fence: a CONNECT proxy and a bridge relay on unix sockets."""

    def __init__(self, hosts: tuple[str, ...], ports: list[int]):
        # A short folder of its own: a unix socket's path is at most 107 bytes, and a run's
        # scratch folder under a deep home is longer (found by the live run: "AF_UNIX path too
        # long"). 0700, bound into the jail read-only, removed at close.
        import tempfile
        self.folder = Path(tempfile.mkdtemp(prefix="bento-net-", dir="/tmp" if os.path.isdir("/tmp") else None))
        self.hosts = {h.lower() for h in hosts}
        self.ports = [int(p) for p in ports if int(p) != PROXY_PORT]
        self.proxy_sock = str(self.folder / "net.sock")
        self.refused: list[str] = []
        self.let: list[str] = []
        self._servers: list = []
        self._tasks: set = set()

    async def open(self) -> "Fence":
        self._servers.append(await asyncio.start_unix_server(self._proxy, self.proxy_sock))
        for port in self.ports:
            self._servers.append(await asyncio.start_unix_server(
                lambda r, w, port=port: self._relay(r, w, port), self._sock(port)))
        return self

    def _sock(self, port: int) -> str:
        return str(self.folder / f"port-{port}.sock")

    async def close(self) -> None:
        for s in self._servers:
            s.close()
        for t in list(self._tasks):
            t.cancel()
        shutil.rmtree(self.folder, ignore_errors=True)

    def argv(self, inner: list[str], python: str) -> list[str]:
        """The command the jail runs: the relay, then the CLI."""
        relay = self.folder / "relay.py"
        relay.write_text(RELAY)
        pairs = [str(PROXY_PORT), self.proxy_sock]
        for port in self.ports:
            pairs += [str(port), self._sock(port)]
        return [python, "-I", str(relay), *pairs, "--", *inner]

    @staticmethod
    def env() -> dict:
        """What the CLI is told about the network inside the jail."""
        p = f"http://127.0.0.1:{PROXY_PORT}"
        return {"HTTPS_PROXY": p, "HTTP_PROXY": p, "ALL_PROXY": p, "https_proxy": p,
                "http_proxy": p, "all_proxy": p, "NO_PROXY": "127.0.0.1,localhost",
                "no_proxy": "127.0.0.1,localhost"}

    def _keep(self, coro):
        t = asyncio.ensure_future(coro)
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def _pipe(self, r, w):
        try:
            while True:
                d = await r.read(65536)
                if not d:
                    break
                w.write(d)
                await w.drain()
        except (OSError, asyncio.CancelledError):
            pass
        finally:
            try:
                w.close()
            except Exception:
                pass

    async def _relay(self, r, w, port: int):
        try:
            br, bw = await asyncio.open_connection("127.0.0.1", port)
        except OSError:
            w.close()
            return
        self._keep(self._pipe(r, bw))
        await self._pipe(br, w)

    async def _proxy(self, r, w):
        try:
            head = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 20)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, OSError):
            w.close()
            return
        first = head.split(b"\r\n", 1)[0].decode("latin-1", "replace").split()
        target = first[1] if len(first) >= 2 and first[0].upper() == "CONNECT" else ""
        host, _, port = target.rpartition(":")
        host = host.strip("[]").lower()
        if not target or port != "443" or host not in self.hosts:
            self.refused.append(target or (first[1] if len(first) > 1 else "?"))
            w.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            try:
                await w.drain()
            finally:
                w.close()
            return
        try:
            up = None if _no_proxy(host) else _upstream()
            if up:
                ur, uw = await asyncio.wait_for(asyncio.open_connection(up[0], up[1]), 20)
                req = f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n"
                if up[2]:
                    req += f"Proxy-Authorization: Basic {up[2]}\r\n"
                uw.write((req + "\r\n").encode())
                await uw.drain()
                got = await asyncio.wait_for(ur.readuntil(b"\r\n\r\n"), 20)
                if b" 200" not in got.split(b"\r\n", 1)[0]:
                    raise OSError("the machine's proxy refused it")
            else:
                ur, uw = await asyncio.wait_for(asyncio.open_connection(host, 443), 20)
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            w.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            try:
                await w.drain()
            finally:
                w.close()
            return
        self.let.append(host)
        w.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
        await w.drain()
        self._keep(self._pipe(r, uw))
        await self._pipe(ur, w)
