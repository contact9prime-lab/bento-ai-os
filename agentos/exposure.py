"""What this machine shows the network, and what Bento's agents can reach on its disk.

Asked for as "show the ports Bento is listening on, the folders it has access to and deny to all".
Three readings, each MEASURED rather than taken from settings, because a setting says what was
meant and the kernel says what is true:

- **Ports** are read from this process's own sockets: the socket inodes in `/proc/self/fd`
  matched against `/proc/net/{tcp,tcp6,udp,udp6}`. A listener a feature opened and forgot to
  mention is still listed. macOS asks `lsof` for the same thing. Anything else says it can't tell.
- **The firewall** is read without root: ufw's own config file, firewalld and nftables through
  systemctl, the macOS application firewall through `socketfilterfw`. Rules can't be read without
  root, so the answer is on, off or unknown, never "these ports are open".
- **Reach** is what the jail and the file tools allow, from the same functions they use
  (`tools.sandbox_conf`, `shares_for`, `_jail_hidden`), so this list can't drift from the walls.

Stdlib only and free of HTTP and asyncio, so `bento oversight` reads the same answers.
"""
from __future__ import annotations

import ipaddress
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

# What a jail always blanks, whatever the mode (bwrap_argv and jail_cli).
ALWAYS_BLANK = ("/home", "/tmp", "/run")


# ---------------------------------------------------------------------------- ports

def _hex_addr(h: str) -> str:
    """`/proc/net` writes addresses as little-endian hex words."""
    if len(h) == 8:
        return socket.inet_ntop(socket.AF_INET, bytes.fromhex(h)[::-1])
    raw = bytes.fromhex(h)
    words = b"".join(raw[i:i + 4][::-1] for i in range(0, 16, 4))
    return socket.inet_ntop(socket.AF_INET6, words)


def _my_inodes(pid: int) -> set[str]:
    out: set[str] = set()
    base = f"/proc/{pid}/fd"
    try:
        names = os.listdir(base)
    except OSError:
        return out
    for n in names:
        try:
            t = os.readlink(os.path.join(base, n))
        except OSError:
            continue
        if t.startswith("socket:["):
            out.add(t[8:-1])
    return out


def _proc_listeners(pid: int) -> list[dict] | None:
    if not os.path.isdir("/proc/net"):
        return None
    mine = _my_inodes(pid)
    out = []
    for proto in ("tcp", "tcp6", "udp", "udp6"):
        try:
            lines = Path(f"/proc/{pid}/net/{proto}").read_text().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            f = line.split()
            if len(f) < 10 or f[9] not in mine:
                continue
            local, remote, st = f[1], f[2], f[3]
            if proto.startswith("tcp") and st != "0A":        # LISTEN
                continue
            if proto.startswith("udp") and not remote.endswith(":0000"):
                continue                                        # a connected UDP socket is a client
            ah, ph = local.rsplit(":", 1)
            try:
                addr = _hex_addr(ah)
            except (ValueError, OSError):
                continue
            out.append({"proto": "tcp" if proto.startswith("tcp") else "udp",
                        "addr": addr, "port": int(ph, 16)})
    return out


def _lsof_listeners(pid: int) -> list[dict] | None:
    if not shutil.which("lsof"):
        return None
    out = []
    for flag in ("-iTCP", "-iUDP"):
        args = ["lsof", "-nP", "-a", "-p", str(pid), flag]
        if flag == "-iTCP":
            args.append("-sTCP:LISTEN")
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        for line in r.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) < 9 or "->" in parts[8]:
                continue
            host, _, port = parts[8].rpartition(":")
            if not port.isdigit():
                continue
            host = host.strip("[]")
            out.append({"proto": "tcp" if flag == "-iTCP" else "udp",
                        "addr": "0.0.0.0" if host == "*" else host, "port": int(port)})
    return out


def scope_of(addr: str) -> str:
    """'this computer' for loopback, 'network' for an address anything else can reach."""
    try:
        ip = ipaddress.ip_address(addr.split("%")[0])
    except ValueError:
        return "network"
    if ip.is_loopback:
        return "this computer"
    return "network"


def listening(names: dict | None = None, pid: int | None = None) -> dict:
    """{known, ports: [{proto, addr, port, scope, name}], why}. `names` maps a port to what it is
    (the server knows which port is which). Two sockets on one port and family are one row."""
    pid = pid or os.getpid()
    got = _proc_listeners(pid)
    if got is None and sys.platform == "darwin":
        got = _lsof_listeners(pid)
    if got is None:
        return {"known": False, "ports": [],
                "why": "This system doesn't let Bento read its own sockets, so its ports can't be listed here."}
    names = names or {}
    rows, seen = [], set()
    for g in got:
        key = (g["proto"], g["addr"], g["port"])
        if key in seen:
            continue
        seen.add(key)
        g["scope"] = scope_of(g["addr"])
        g["name"] = names.get((g["proto"], g["port"])) or names.get(g["port"]) or "Another listener in Bento"
        rows.append(g)
    rows.sort(key=lambda r: (r["scope"] != "network", r["port"], r["proto"]))
    return {"known": True, "ports": rows, "why": ""}


def names_for(cfg: dict, web_port: int) -> dict:
    """What each of Bento's own ports is, for `listening`."""
    from . import provision, teamlink
    out = {("tcp", int(web_port)): "Bento's page and API"}
    try:
        out[("tcp", teamlink.team_port(cfg))] = "Linked teams and machines (mutual TLS)"
    except (TypeError, ValueError):
        pass
    out[("udp", provision.udp_port())] = "New machines announcing themselves"
    try:
        out[("tcp", provision.tcp_port(cfg))] = "This machine waiting to be set up"
    except (TypeError, ValueError):
        pass
    out[("udp", 5353)] = "Hearing device names on the network (mDNS)"
    return out


LOCAL = "127.0.0.1"


def kind_of(cfg: dict, p: dict, web_port: int) -> str:
    """Which of Bento's doors a listening row is: web, team, discovery, or '' for one this can't change."""
    from . import provision, teamlink
    port, proto = int(p.get("port") or 0), p.get("proto")
    if proto == "tcp" and port == int(web_port):
        return "web"
    try:
        if proto == "tcp" and port == teamlink.team_port(cfg):
            return "team"
    except (TypeError, ValueError):
        pass
    if proto == "udp" and port in (provision.udp_port(), 5353):
        return "discovery"
    return ""


def fix_for(cfg: dict, p: dict, web_port: int) -> dict | None:
    """What can be done about one listening row, in words, or None. Asked as "reinstall the services
    to bind to 127.0.0.1 … that option should be there to fix and use". The page's own port and the
    linked-teams port move to this computer only (and back); the two that listen for new machines
    can't usefully listen on this computer only, so the choice there is to stop listening."""
    k = kind_of(cfg, p, web_port)
    near = p.get("scope") == "this computer"
    if k == "web":
        r = (cfg or {}).get("remote") or {}
        if not near:
            return {"kind": k, "to": "local", "label": "This computer only",
                    "words": "Bento restarts and its page answers only on this computer. Remote access "
                             "keeps working through a tunnel (Tailscale Serve, Cloudflare)."}
        if r.get("bind") == LOCAL:
            return {"kind": k, "to": "network", "label": "Let the network reach it",
                    "words": "Bento restarts and its page answers on every network again, behind the sign-in."}
        return None
    if k == "team":
        t = (cfg or {}).get("team") or {}
        if not near:
            return {"kind": k, "to": "local", "label": "This computer only",
                    "words": "Machines that dial this one directly can't reach it. A Cloudflare relay still works."}
        if t.get("bind") == LOCAL:
            return {"kind": k, "to": "network", "label": "Let the network reach it",
                    "words": "Linked machines can dial this one again."}
        return None
    if k == "discovery" and not near:
        return {"kind": k, "to": "off", "label": "Stop listening",
                "words": "Bento stops hearing new machines and devices on the network. Settings → Network "
                         "turns it back on."}
    return None


def port_words(p: dict) -> str:
    where = ("only this computer can reach it" if p["scope"] == "this computer"
             else "every network this computer is on can reach it" if p["addr"] in ("0.0.0.0", "::")
             else f"reachable at {p['addr']}")
    return f"{p['proto'].upper()} {p['port']}: {p['name']}, {where}."


# ---------------------------------------------------------------------------- firewall

def _run(argv: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=5)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return -1, ""


def _have(name: str) -> str:
    """A program, found on PATH or in the system folders a service's PATH often leaves out (ufw and
    nft live in /usr/sbin)."""
    got = shutil.which(name)
    if got:
        return got
    for d in ("/usr/sbin", "/sbin", "/usr/local/sbin"):
        if os.access(os.path.join(d, name), os.X_OK):
            return os.path.join(d, name)
    return ""


def _active(unit: str) -> bool:
    if not shutil.which("systemctl"):
        return False
    return _run(["systemctl", "is-active", "--quiet", unit])[0] == 0


def firewall() -> dict:
    """{state: on|off|unknown, kind, words}. Read without root, so it says whether a firewall is
    switched on, never which ports its rules let through."""
    if sys.platform == "darwin":
        tool = "/usr/libexec/ApplicationFirewall/socketfilterfw"
        if os.path.exists(tool):
            code, out = _run([tool, "--getglobalstate"])
            if code == 0 and "enabled" in out.lower():
                return {"state": "on", "kind": "macOS firewall",
                        "words": "The macOS firewall is on. It decides per app which connections come in."}
            if code == 0 and "disabled" in out.lower():
                return {"state": "off", "kind": "macOS firewall",
                        "words": "The macOS firewall is off, so any program's open port takes connections."}
        return {"state": "unknown", "kind": "", "words": "Bento couldn't ask macOS whether its firewall is on."}
    if not sys.platform.startswith("linux"):
        return {"state": "unknown", "kind": "",
                "words": "Bento can't read this system's firewall. Check it in the system's own settings."}
    try:
        if _have("ufw") and "ENABLED=yes" in Path("/etc/ufw/ufw.conf").read_text():
            return {"state": "on", "kind": "ufw",
                    "words": "ufw is on. Its rules decide which of these ports other machines reach."}
    except OSError:
        pass
    if _have("firewall-cmd") and _active("firewalld"):
        return {"state": "on", "kind": "firewalld",
                "words": "firewalld is on. Its zones decide which of these ports other machines reach."}
    if _active("nftables"):
        return {"state": "on", "kind": "nftables",
                "words": "An nftables ruleset is loaded at boot. Its rules need root to read."}
    if any(_have(x) for x in ("ufw", "firewall-cmd", "nft", "iptables")):
        return {"state": "off", "kind": "",
                "words": "No firewall is switched on (ufw, firewalld and nftables are all off). "
                         "Rules added by hand with iptables can't be seen without root."}
    return {"state": "unknown", "kind": "",
            "words": "Bento found no firewall tool on this machine, so it can't say whether one is on."}


def firewall_commands(fw: dict) -> list[str]:
    """How to switch one on, said and never run: a firewall can lock the person out of an SSH
    session they are using."""
    if fw.get("state") != "off":
        return []
    if _have("ufw"):
        return ["sudo ufw allow OpenSSH", "sudo ufw enable"]
    if _have("firewall-cmd"):
        return ["sudo systemctl enable --now firewalld"]
    return []


# ---------------------------------------------------------------------------- reach

def reach(cfg: dict, uid: str | None = None) -> dict:
    """What an agent can reach on this disk, in the two places that decide it: the file tools and
    the jail commands run in. Read from the functions the walls use, so it can't drift from them."""
    from . import protected, tools
    on, root = tools.sandbox_conf(cfg)
    mech = tools.sandbox_mechanism()
    strict = tools.strict_jail(cfg)
    allowed = [{"path": root, "mode": "rw", "why": "The workspace"}]
    for s in tools.shares_for(cfg, uid):
        if s["path"] != root:
            allowed.append({"path": s["path"], "mode": s["mode"],
                            "why": "Shared with " + tools.share_label(s.get("users"))})
    hidden = [{"path": p, "why": "Blanked in every jail. Only an allowed folder inside it comes back."}
              for p in ALWAYS_BLANK]
    for p in tools._jail_hidden():
        if p not in ALWAYS_BLANK:
            hidden.append({"path": p, "why": "A home: Bento's data, or this computer user's own files"})
    system = []
    if strict:
        system = [p for p in tools.STRICT_SYSTEM if os.path.exists(p)]
    files = ("Only the folders above. A security file inside any of them is refused too."
             if on else "Anywhere this computer user can read and write, except Bento's own security files.")
    if not on:
        shell = "Not jailed: the folder sandbox is off."
    elif not mech:
        shell = "No jail can start here, so each command asks you first and runs with Bento's own access."
    elif strict and mech != "bwrap":
        shell = ("Strict is set, and this machine's jail ({}) has no strict mode, so a command can still read "
                 "the disk outside the homes.".format(mech))
    elif strict:
        shell = ("Strict: a command sees the folders above, the system's programs and settings ("
                 + ", ".join(system) + ") read-only, and nothing else on the disk.")
    else:
        shell = ("Open: a command can read the whole disk outside the homes (/opt, /srv, /var, /mnt, other "
                 "drives), and write only the folders above.")
    return {"enabled": on, "mechanism": mech, "strict": strict, "allowed": allowed, "hidden": hidden,
            "system": system, "files": files, "shell": shell,
            "never": sorted(protected.SECRET_FILES)[:8]}
