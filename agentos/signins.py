"""Where each account signs in from, so a sign-in from somewhere new is said out loud.

A password that leaked works silently: the sign-in looks like every other one. What does change
is WHERE it comes from. A place is the network (an IPv4 /24 or an IPv6 /48, so a phone that moves
between addresses on the same Wi-Fi is one place) and the kind of browser (its family and system,
never the full user-agent string, which changes with every update). A sign-in from a place this
account has not used before raises `login.new_place` and the server tells the account's own
screens and phone chats.

Three rules:
- **The first sign-in ever is not news.** Nothing is known yet, so it is only recorded.
- **Loopback is the machine.** Somebody at this computer is recorded and never alerted on.
- **Kept small and private.** One 0600 file in the account's own home (or the machine's), at
  most `KEEP` places, oldest dropped. The address is kept as its network, never the full address.

Stdlib only, no HTTP or asyncio: the server calls `note`, `bento oversight` reads `places`.
"""
from __future__ import annotations

import contextlib
import hashlib
import ipaddress
import json
import re
import time
from pathlib import Path

FILE = "signins.json"
KEEP = 40


def _path(uid: str = "") -> Path:
    from . import config as cfgmod
    from . import users as usersmod
    base = Path(usersmod.home_for(uid)) if uid else Path(cfgmod.AGENTOS_HOME)
    return base / FILE


def network(addr: str) -> str:
    """The network an address belongs to: a /24 for IPv4, a /48 for IPv6, 'this computer' for
    loopback. A name that is not an address is kept as it is."""
    try:
        ip = ipaddress.ip_address((addr or "").split("%")[0])
    except ValueError:
        return (addr or "unknown")[:64]
    if ip.is_loopback:
        return "this computer"
    if ip.version == 4:
        return str(ipaddress.ip_network(f"{ip}/24", strict=False))
    if ip.ipv4_mapped:
        return str(ipaddress.ip_network(f"{ip.ipv4_mapped}/24", strict=False))
    return str(ipaddress.ip_network(f"{ip}/48", strict=False))


_BROWSERS = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
             ("Safari/", "Safari"))
_SYSTEMS = (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
            ("Mac OS X", "Mac"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))


def device(user_agent: str) -> str:
    """'Chrome on Android'. Only the family and system: the version changes every few weeks and
    would make every update look like a new device."""
    ua = user_agent or ""
    b = next((name for key, name in _BROWSERS if key in ua), "")
    s = next((name for key, name in _SYSTEMS if key in ua), "")
    if not b and not s:
        # A program, not a browser: the terminal signs in with one HTTP library and opens its socket
        # with another, and a session must not read that as two devices.
        return "a program"
    return f"{b or 'a browser'} on {s or 'an unknown system'}"


def _key(net: str, dev: str) -> str:
    return hashlib.sha256(f"{net}|{dev}".encode()).hexdigest()[:16]


def _load(uid: str) -> dict:
    with contextlib.suppress(OSError, ValueError):
        d = json.loads(_path(uid).read_text())
        if isinstance(d, dict) and isinstance(d.get("places"), dict):
            return d
    return {"places": {}}


def _save(uid: str, d: dict) -> None:
    from . import config as cfgmod
    p = _path(uid)
    with contextlib.suppress(OSError):
        p.parent.mkdir(parents=True, exist_ok=True)
        cfgmod.write_private(p, json.dumps(d, indent=1))


def note(uid: str, addr: str, user_agent: str, now: float | None = None) -> dict:
    """Record a sign-in that worked. Returns {new, first, network, device, local}: `new` is True
    only when this account has signed in before and never from this place."""
    now = now or time.time()
    net, dev = network(addr), device(user_agent)
    local = net == "this computer"
    d = _load(uid)
    places = d["places"]
    k = _key(net, dev)
    first = not places
    new = k not in places and not first and not local
    row = places.get(k) or {"network": net, "device": dev, "first": now, "count": 0}
    row["last"] = now
    row["count"] = int(row.get("count") or 0) + 1
    places[k] = row
    if len(places) > KEEP:
        for old in sorted(places, key=lambda x: places[x].get("last") or 0)[:len(places) - KEEP]:
            places.pop(old, None)
    _save(uid, d)
    return {"new": new, "first": first, "network": net, "device": dev, "local": local}


def places(uid: str = "") -> list[dict]:
    """Every place this account signed in from, newest first."""
    rows = list(_load(uid)["places"].values())
    rows.sort(key=lambda r: -(r.get("last") or 0))
    return rows


def words(seen: dict, who: str = "") -> str:
    """The sentence a person reads, about a sign-in from a new place."""
    name = f"{who} signed in" if who else "Somebody signed in"
    return (f"{name} from a new place: {seen['device']}, network {seen['network']}. "
            "If that wasn't you, change the password and sign out everywhere.")
