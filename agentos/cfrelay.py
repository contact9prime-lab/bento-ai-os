"""The Cloudflare connection: a small relay in the person's OWN Cloudflare account carries
linked teams to machines that can't reach each other directly.

Asked for as "lets build the cloudflare connection … Tailscale is a local network connection
which Tailscale creates; the cloudflare will require special handling". Tailscale needs nothing
here (a link to a 100.x address is an ordinary link). Cloudflare does: neither side has to open a
port, because both keep an OUTBOUND WebSocket to the relay, and the relay pairs them.

Four rules:
- **The link's own mTLS runs inside, end to end.** The relay carries bytes. Bento opens a local
  socket pair, pumps one end through the WebSocket, and hands the other end to teamlink's own TLS,
  so the certificates are pinned exactly as on a LAN and the six digits are still computed from
  what each side saw. A relay that tried to stand in the middle makes the two screens disagree.
  Cloudflare sees who connects, when and how much, never what.
- **The relay is the person's, claimed once.** The Worker (`relay/cloudflare`) is deployed into their
  account from Cloudflare's own page. The first Bento to `claim` it becomes its owner: it sends the
  hash of an owner secret and of a door code, and the secret goes into the machine's vault. Nothing
  here signs in to Cloudflare, and no Cloudflare key is ever held.
- **The door code keeps strangers off the free tier, the link keeps them out.** A dial needs the door
  code (it is in the relay address a person shares); what it reaches is the link door, which still
  refuses anything without a pinned certificate or a valid pairing code.
- **Admin only, no agent tool, a ledger row per change.** It opens this machine to connections from
  the internet, through somebody else's network.

Kept free of the server: the server owns the task that keeps the host connection up.
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import ipaddress
import json
import re
import secrets
import os
import socket
import urllib.request
from urllib.parse import urlparse

PROTOCOL = 1
ADDR = re.compile(r"^cf:([A-Za-z0-9.\-]+(?::\d{1,5})?)/([A-Za-z0-9_-]{16,64})$")
FRAME = 64 * 1024               # bytes read from the local socket per WebSocket frame
OPEN_WAIT = 20.0                # seconds a dial waits for the far side to accept
RETRY = (2, 5, 10, 30, 60)      # seconds between attempts to keep the host connection up
REPO_PATH = "relay/cloudflare"


def _hash(s: str) -> str:
    return hashlib.sha256(str(s).encode()).hexdigest()


def _loopback(host: str) -> bool:
    h = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    if h in ("localhost",):
        return True
    with contextlib.suppress(ValueError):
        return ipaddress.ip_address(h.strip("[]")).is_loopback
    return False


def base_of(url: str) -> str:
    """A relay's address as Bento keeps it: https://host (http only on this machine, for tests)."""
    u = urlparse(str(url or "").strip())
    host = (u.netloc or "").lower()
    if not host or u.scheme not in ("https", "http") or (u.scheme == "http" and not _loopback(host)):
        raise ValueError("the relay's address starts with https:// (it is on workers.dev, or your own domain)")
    return f"{u.scheme}://{host}"


def conf(cfg: dict) -> dict:
    c = (cfg or {}).get("cloudflare") or {}
    return c if isinstance(c, dict) else {}


def ready(cfg: dict) -> bool:
    c = conf(cfg)
    return bool(c.get("url") and c.get("door") and c.get("owner"))


def is_address(s: str) -> bool:
    return bool(ADDR.match(str(s or "")))


def address(cfg: dict) -> str:
    """What another Bento dials to reach this one: `cf:<relay host>/<door code>`."""
    c = conf(cfg)
    if not ready(cfg):
        return ""
    return f"cf:{urlparse(c['url']).netloc}/{c['door']}"


def _ws_base(netloc: str) -> str:
    return ("ws://" if _loopback(netloc) else "wss://") + netloc


def deploy_url(cfg: dict | None = None) -> str:
    """Cloudflare's own deploy page for the relay, from this install's repository."""
    from . import updates
    repo = updates.repo_of(cfg or {}) or "contact9prime-lab/bento-ai-os"
    return ("https://deploy.workers.cloudflare.com/?url="
            f"https://github.com/{repo}/tree/master/{REPO_PATH}")


def _http(method: str, url: str, body: dict | None = None, secret: str = "", timeout: float = 10.0) -> dict:
    req = urllib.request.Request(url, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "bento-relay-client",
                                          **({"Authorization": f"Bearer {secret}"} if secret else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        with contextlib.suppress(Exception):
            got = json.loads(e.read() or b"{}")
            if isinstance(got, dict):
                return {**got, "_status": e.code}
        return {"error": f"the relay answered {e.code}", "_status": e.code}
    except (OSError, ValueError) as e:
        return {"error": f"could not reach the relay ({type(e).__name__})", "_status": 0}


def probe(url: str) -> dict:
    """Is a Bento relay answering there, and is it claimed yet?"""
    got = _http("GET", base_of(url) + "/status")
    if got.get("bento_relay") != PROTOCOL:
        return {"ok": False, "error": got.get("error") or "that address answers, but it isn't a Bento relay"}
    return {"ok": True, "claimed": bool(got.get("claimed"))}


def claim(url: str) -> dict:
    """Become the owner of a freshly deployed relay. Returns {url, door, secret}: the caller puts the
    secret in the vault and the rest in config. A relay somebody already claimed is refused."""
    base = base_of(url)
    p = probe(base)
    if not p["ok"]:
        raise ValueError(p["error"])
    if p["claimed"]:
        raise ValueError("this relay is already claimed by another Bento. Deploy a fresh one, or delete "
                         "its Durable Object data in Cloudflare and try again.")
    secret, door = secrets.token_urlsafe(32), secrets.token_urlsafe(18)
    got = _http("POST", base + "/claim", {"owner": _hash(secret), "door": _hash(door), "protocol": PROTOCOL})
    if not got.get("ok"):
        raise ValueError(got.get("error") or "the relay refused the claim")
    return {"url": base, "door": door, "secret": secret}


def usage(url: str, secret: str) -> dict:
    """What the relay says about itself: is this machine connected, streams open, opened today."""
    got = _http("GET", base_of(url) + "/usage", secret=secret)
    if "error" in got:
        return {"ok": False, "error": got["error"]}
    return {"ok": True, **{k: got.get(k) for k in ("host", "streams", "opened_today", "day")}}


def new_door(url: str, secret: str) -> str:
    """A new door code: every address handed out before stops working."""
    door = secrets.token_urlsafe(18)
    got = _http("POST", base_of(url) + "/door", {"door": _hash(door)}, secret=secret)
    if not got.get("ok"):
        raise ValueError(got.get("error") or "the relay refused")
    return door


# ---------------------------------------------------------------------------
# Carrying bytes: a WebSocket on one side, a local socket on the other
# ---------------------------------------------------------------------------

async def _pump(ws, sock: socket.socket) -> None:
    """Copy bytes both ways between a WebSocket and one end of a local socket pair until either ends."""
    reader, writer = await asyncio.open_connection(sock=sock)

    async def up():
        while True:
            data = await reader.read(FRAME)
            if not data:
                break
            await ws.send(data)

    async def down():
        async for msg in ws:
            if isinstance(msg, str):
                continue                                  # control text never reaches the link
            writer.write(msg)
            await writer.drain()

    tasks = [asyncio.ensure_future(up()), asyncio.ensure_future(down())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            t.cancel()
        with contextlib.suppress(Exception):
            writer.close()
        with contextlib.suppress(Exception):
            await ws.close()


def _pair() -> tuple[socket.socket, socket.socket]:
    a, b = socket.socketpair()
    a.setblocking(False)
    b.setblocking(False)
    return a, b


def relay_refusal(netloc: str) -> str:
    """'' when a relay at this address may be dialled, or why not. A relay is a Worker on the
    public internet. The address a link dials can come from the OTHER machine (it says where
    its relay is, on every contact), so one that named `cf:127.0.0.1:<port>/…` or a private
    or cloud-metadata address made this machine open a connection there (2026-12 audit).
    Loopback is for the tests' stand-in only (AGENTOS_RELAY_LOCAL=1)."""
    if _loopback(netloc):
        return "" if os.environ.get("AGENTOS_RELAY_LOCAL") == "1" else \
            "a relay is never on this machine itself"
    from . import netguard
    try:
        netguard.check_url_sync(f"https://{netloc}")
    except Exception as e:                                    # noqa: BLE001
        return f"a relay has to be on the public internet ({str(e)[:120]})"
    return ""


async def dial(addr: str) -> socket.socket:
    """Open a stream to the Bento behind `addr` (cf:host/door). Returns the local socket to run TLS on."""
    from websockets.asyncio.client import connect

    class _Straight(connect):
        """No redirects: where the relay's host sends us next is not ours to follow."""

        def process_redirect(self, exc):
            return exc

    m = ADDR.match(str(addr or ""))
    if not m:
        raise ValueError("that is not a relay address (cf:HOST/CODE)")
    netloc, door = m.group(1), m.group(2)
    no = await asyncio.to_thread(relay_refusal, netloc)
    if no:
        raise ConnectionError(no)
    try:
        ws = await asyncio.wait_for(_Straight(f"{_ws_base(netloc)}/dial?door={door}", max_size=2 * FRAME,
                                              open_timeout=15, user_agent_header="bento-relay-client"), 20)
    except Exception as e:                                # noqa: BLE001
        raise ConnectionError(_refusal(e, netloc)) from None
    ours, theirs = _pair()
    asyncio.ensure_future(_pump(ws, ours))
    return theirs


def _refusal(e: Exception, netloc: str) -> str:
    code = getattr(getattr(e, "response", None), "status_code", 0)
    if code == 403:
        return f"the relay at {netloc} refused the code (it may have been changed)"
    if code == 503:
        return f"the Bento behind {netloc} isn't connected to its relay right now"
    if code == 429:
        return f"the relay at {netloc} is busy or over its free limit for today"
    return f"could not reach the relay at {netloc} ({type(e).__name__})"


class Host:
    """Keeps this machine reachable through its relay: one control WebSocket; for each dial the relay
    announces, a second WebSocket is opened and handed to `on_stream(sock, peer)`."""

    def __init__(self, url: str, secret: str, on_stream, on_state=None):
        self.url, self.secret = base_of(url), secret
        self.on_stream, self.on_state = on_stream, on_state
        self.task: asyncio.Task | None = None
        self.connected = False
        self.error = ""

    def start(self):
        if not self.task or self.task.done():
            self.task = asyncio.ensure_future(self._run())

    async def stop(self):
        if self.task:
            self.task.cancel()
            with contextlib.suppress(BaseException):
                await self.task
        self.task = None
        self.connected = False

    def _say(self, on: bool, why: str = ""):
        self.connected, self.error = on, why
        if self.on_state:
            with contextlib.suppress(Exception):
                self.on_state(on, why)

    async def _run(self):
        from websockets.asyncio.client import connect
        netloc = urlparse(self.url).netloc
        tries = 0
        while True:
            try:
                async with connect(f"{_ws_base(netloc)}/host", max_size=FRAME, open_timeout=15,
                                   additional_headers={"Authorization": f"Bearer {self.secret}"},
                                   user_agent_header="bento-relay-client", ping_interval=25) as ws:
                    tries = 0
                    self._say(True)
                    async for msg in ws:
                        try:
                            got = json.loads(msg) if isinstance(msg, str) else {}
                        except ValueError:
                            continue
                        sid = str(got.get("open") or "")
                        if re.fullmatch(r"[0-9a-f]{16,64}", sid):
                            asyncio.ensure_future(self._accept(netloc, sid, str(got.get("from") or "?")[:64]))
            except asyncio.CancelledError:
                raise
            except Exception as e:                        # noqa: BLE001
                self._say(False, _refusal(e, netloc))
            wait = RETRY[min(tries, len(RETRY) - 1)]
            tries += 1
            await asyncio.sleep(wait)

    async def _accept(self, netloc: str, sid: str, peer: str):
        from websockets.asyncio.client import connect
        try:
            ws = await connect(f"{_ws_base(netloc)}/accept?sid={sid}", max_size=2 * FRAME, open_timeout=15,
                               additional_headers={"Authorization": f"Bearer {self.secret}"},
                               user_agent_header="bento-relay-client")
        except Exception:                                 # noqa: BLE001
            return
        ours, theirs = _pair()
        asyncio.ensure_future(_pump(ws, ours))
        with contextlib.suppress(Exception):
            await self.on_stream(theirs, peer)
