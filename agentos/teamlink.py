"""Linked teams: your agents and somebody else's, across machines or accounts.

A link is two teams agreeing to reach each other. It comes in two kinds, and both end
in the same place — a message from THEIR agent to one of YOURS, decided by YOUR gate:

- **machine** — another Bento, anywhere the network reaches. The link is mutual TLS
  (mTLS): each install has its own certificate authority (``~/.agentos/pki``, created on
  first use, never leaves) and a host certificate it issued itself. Pairing exchanges
  the two CAs over a one-time code, and from then on each side accepts ONLY a
  certificate issued by a CA it paired with, and then checks the exact certificate
  against the fingerprint recorded at pairing (pinning). No shared password, no
  certificate authority either side does not control.
- **account** — another account on this same machine. No network and no certificate:
  the server already knows who each account is (the signed cookie), so the handshake is
  a one-time code created by one person and redeemed by the other while signed in.

**The pairing is a handshake, not a password.** The inviter makes a single-use code
(ten minutes, stored hashed) and hands over an invite that also carries the inviter's
host-certificate fingerprint. The joiner connects, checks the certificate it is shown
against that fingerprint BEFORE sending anything (so a machine in the middle cannot
pose as the inviter), then presents the code and its own CA; the inviter checks the
code and answers with its CA. Both sides record the other. A wrong code is refused and
counted: a source that keeps guessing is refused outright for a while, the webhook
ceiling's argument.

**A link grants NOTHING.** It says who the other side is; what their agents may ask
yours is the permission matrix, as grants on a ``team`` principal named
``<link>/<their agent>`` — refused by default, never asked (there is nobody at the other
end of a network call to wait for), never opened by swarm. Every answer that comes
back from a linked team is marked untrusted: it was not written on this machine.

Kept free of FastAPI. The listener is plain asyncio with an SSL context, because the
one thing a web server here would not give us is the peer's certificate, and the
certificate IS the identity. The wire is one JSON line each way.

Faces: Settings → Team & Communications → Linked teams (GUI/SUI), ``bento link`` (TUI/CLI).
"""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import datetime
import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import _ssl
import time
from pathlib import Path

from . import config as cfgmod
from . import constcmp

SNI = "bento-team"              # a fixed name, so SNI is sent even when dialling an IP
INVITE_TTL = 600                # seconds a pairing code lives
MAX_LINE = 256 * 1024           # one request or answer, in bytes
GUESS_LIMIT = 10                # wrong codes from one address before it is refused
GUESS_WINDOW = 600
ASK_TIMEOUT = 900               # how long an asker waits for the other team's answer
# With progress (an asker that sends "progress": 1, and an answerer new enough to send it),
# the wait is for SILENCE, not for the whole job: the answering side says where it is
# ("asking the person here", "deck-builder is working") and beats every PROGRESS_EVERY
# seconds while it works, so a deck that takes twenty minutes is never cut off, and a
# machine that went away is noticed in ASK_IDLE. Reported as "the permission was given on
# the other machine and the first machine is still waiting": it was working, and nothing
# said so. ASK_MAX is the outer bound either way.
PROGRESS_EVERY = 15
ASK_IDLE = 120
ASK_MAX = 4 * 3600
_REPORT: contextvars.ContextVar = contextvars.ContextVar("teamlink_report", default=None)


def report(text: str) -> None:
    """Tell the machine that asked where its question is. Does nothing unless this task is
    answering a linked request that asked for progress (see Listener._handle)."""
    q = _REPORT.get()
    if q is not None:
        with contextlib.suppress(Exception):
            text = plain(text, 300, newlines=False)
            q(text) if callable(q) else q.put_nowait(text)
REQUEST_TTL = 600               # seconds a link request waits for somebody to answer it
REQUEST_LIMIT = 5               # link requests one address may make per GUESS_WINDOW
MAX_PENDING = 8                 # requests waiting on this machine at once
PENDING_PER_ADDR = 2            # of those, from one address
REQUEST_SKEW = 900              # seconds a request's signature may be off this machine's clock
POLL_EVERY = 2.0                # seconds between the requester's "decided yet?"
MAX_OPEN = 64                   # connections handled at once; more are closed at the door
FIRST_LINE = 10.0               # seconds a connection has to say what it wants
PEER_CALLS = 240                # calls a minute from one linked machine, of every kind
# A community (pool.py) rides these links. Its ops are answered by the server's pool
# callback, and a model call carries a whole conversation and its tools, which can pass
# MAX_LINE; so a peer whose certificate is already pinned here may send up to POOL_LINE.
# A stranger's first line stays at MAX_LINE: the bigger buffer is for people we know.
POOL_OPS = ("pool_join", "pool_beat", "pool_llm", "pool_work", "pool_who", "pool_claim",
            "pool_elect", "pool_leave")
POOL_LINE = 4 * 1024 * 1024


_ROOT: "contextvars.ContextVar[Path | None]" = contextvars.ContextVar("teamlink_root", default=None)


def home() -> Path:
    """Where this machine's PKI and links live. A context variable can point it
    elsewhere — which is how the tests stand two machines up in one process — and the
    listener pins the one it was started with into every connection it handles."""
    return _ROOT.get() or Path(cfgmod.AGENTOS_HOME)


class at:
    """`with teamlink.at(path):` — act as the machine whose home is `path`."""
    def __init__(self, root):
        self.root = Path(root)

    def __enter__(self):
        self.tok = _ROOT.set(self.root)
        return self

    def __exit__(self, *a):
        _ROOT.reset(self.tok)


def pki_dir() -> Path:
    return home() / "pki"


def links_path() -> Path:
    return home() / "links.json"


# ---- the certificates ------------------------------------------------------------------

def _write_private(p: Path, data: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def fingerprint(pem_or_der) -> str:
    """sha256 of the certificate's DER bytes, hex — what a pin compares."""
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    if isinstance(pem_or_der, str):
        pem_or_der = pem_or_der.encode()
    if pem_or_der.startswith(b"-----"):
        cert = x509.load_pem_x509_certificate(pem_or_der)
        pem_or_der = cert.public_bytes(serialization.Encoding.DER)
    return hashlib.sha256(pem_or_der).hexdigest()


def ensure_pki() -> dict:
    """This install's CA and host certificate, created on first use. The CA key never
    leaves this directory; the host key is what this machine proves itself with."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    d = pki_dir()
    ca_crt, ca_key, host_crt, host_key = (d / "ca.crt", d / "ca.key", d / "host.crt", d / "host.key")
    if not (ca_crt.exists() and ca_key.exists() and host_crt.exists() and host_key.exists()):
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
        install = secrets.token_hex(6)
        now = datetime.datetime.now(datetime.timezone.utc)
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"Bento team CA {install}")])
        ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
              .public_key(key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - datetime.timedelta(minutes=5))
              .not_valid_after(now + datetime.timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True,
                                           content_commitment=False, key_encipherment=False,
                                           data_encipherment=False, key_agreement=False,
                                           encipher_only=False, decipher_only=False), critical=True)
              .sign(key, hashes.SHA256()))
        hkey = ec.generate_private_key(ec.SECP256R1())
        hname = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"bento host {install}")])
        host = (x509.CertificateBuilder().subject_name(hname).issuer_name(name)
                .public_key(hkey.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(minutes=5))
                .not_valid_after(now + datetime.timedelta(days=825))
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH,
                                                      ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
                .add_extension(x509.SubjectAlternativeName([x509.DNSName(SNI)]), critical=False)
                .sign(key, hashes.SHA256()))
        pem = serialization.Encoding.PEM
        raw = serialization.PrivateFormat.PKCS8
        nope = serialization.NoEncryption()
        _write_private(ca_key, key.private_bytes(pem, raw, nope))
        _write_private(host_key, hkey.private_bytes(pem, raw, nope))
        ca_crt.write_bytes(ca.public_bytes(pem))
        host_crt.write_bytes(host.public_bytes(pem))
    return {"ca": ca_crt.read_text(), "host": host_crt.read_text(),
            "host_fp": fingerprint(host_crt.read_text()), "ca_fp": fingerprint(ca_crt.read_text()),
            "host_crt": str(host_crt), "host_key": str(host_key)}


def machine_name(cfg: dict | None = None) -> str:
    n = str(((cfg or {}).get("team") or {}).get("machine_name") or socket.gethostname() or "bento")
    return _label(n)


def _label(s: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", str(s or "").lower()).strip("-")[:32]
    return s or "team"


# ---- text from elsewhere ------------------------------------------------------------------
#
# Anything another team wrote — a message, a name, a question, an answer — reaches a
# terminal (`bento link chat`, the chat TUI) as well as a page. A page escapes HTML; a
# terminal obeys escape sequences: ESC ] 52 writes the clipboard, ESC ] 0 retitles the
# window, and a bidi override (U+202E) makes a line display as something it is not. So
# every such string passes `plain()` on the way IN, once, where it is received — not at
# each place it is shown, which is how one of them gets forgotten.

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def plain(s, limit: int = 4000, newlines: bool = True) -> str:
    """Text safe to show anywhere: control characters, C1 codes and bidi overrides
    removed, newlines kept (or folded) and the length cut."""
    t = _CONTROL.sub("", str(s if s is not None else ""))
    if not newlines:
        t = " ".join(t.split())
    return t[:limit].strip()


# ---- identity: who the other team IS, as they present themselves ---------------------------
#
# A link is a certificate, which is proof and says nothing a person can recognise. So
# every answer also carries the answering side's IDENTITY: its agent's name and look,
# and the name and look of the person there. It is cosmetic by construction — a name
# cut to 40 characters and a recipe from the closed set avatars.clean() allows, painted
# here by the one painter — so what a remote can claim is a face and a name, never
# markup and never a file.

def clean_identity(x) -> dict:
    from . import avatars
    x = x if isinstance(x, dict) else {}
    out = {"agent_name": plain(x.get("agent_name"), 40, newlines=False),
           "person": plain(x.get("person"), 40, newlines=False)}
    for k in ("agent", "me"):
        if isinstance(x.get(k), dict):
            out[k] = avatars.clean(x[k])
    return out


VISIT_ROWS = 24          # people drawn from one visit; an office is not a census


def clean_office(got) -> dict:
    """A linked team's office, as it ARRIVES: the style, pet and colours held to this
    machine's closed sets, every name through `plain`, every look through
    `avatars.clean`, and `working` only ever True, False or None (not shared). What the
    other side claimed beyond that is dropped — it is their answer, drawn by OUR
    painter, so nothing in it may reach the page as anything but a value."""
    from . import avatars, office
    g = got if isinstance(got, dict) else {}
    o = g.get("office") if isinstance(g.get("office"), dict) else {}
    rows = []
    for r in (g.get("rows") if isinstance(g.get("rows"), list) else [])[:VISIT_ROWS * 4]:
        if len(rows) >= VISIT_ROWS:
            break
        if not isinstance(r, dict):
            continue
        key = "@agent" if r.get("key") == "@agent" else re.sub(r"[^A-Za-z0-9_.-]", "", str(r.get("key") or ""))[:40]
        if not key:
            continue
        w = r.get("working")
        rows.append({"room": plain(r.get("room"), 24, newlines=False) or "Office",
                     "color": r["color"] if r.get("color") in office.COLORS else "slate",
                     "key": key, "label": plain(r.get("label"), 40, newlines=False) or key,
                     "working": w if w is True or w is False else None,
                     "recipe": avatars.clean(r["recipe"] if isinstance(r.get("recipe"), dict) else {})})
    return {"office": {"style": o["style"] if o.get("style") in office.STYLES else office.DEFAULT_STYLE,
                       "name": plain(o.get("name"), 24, newlines=False) or "Their office",
                       "pet": o["pet"] if o.get("pet") in office.PETS else "none"},
            "rows": rows}


def visit_text(label: str, v: dict) -> str:
    """A visit in words — `bento office visit` and the Visit route's `text`."""
    lines, room = [f"{v['office']['name']} — {label}'s office"], None
    for r in v["rows"]:
        if r["room"] != room:
            room = r["room"]
            lines.append(room)
        state = "busy" if r["working"] else "not shared" if r["working"] is None else "free"
        lines.append(f"  {r['label']}: {state}")
    if len(v["rows"]) <= 1:
        lines.append("Only their lead is shown: none of their agents may be asked over this link yet.")
    return "\n".join(lines)


def note_identity(owner: str, label: str, ident) -> None:
    """Record what a linked team says it looks like, when it changed. Written only on a
    difference, so a chatty link does not rewrite links.json on every message."""
    if not isinstance(ident, dict):
        return
    ident = clean_identity(ident)
    d = _load()
    for lk in d["links"]:
        if (lk.get("owner") or "") == (owner or "") and lk.get("label") == label:
            if lk.get("peer_identity") != ident:
                lk["peer_identity"] = ident
                _save(d)
            return


# ---- the registry ------------------------------------------------------------------------
#
# One machine-level file, because the listener is machine-level: an incoming certificate
# has to be matched to a link before anybody's account is known. Each link records its
# OWNER (the account whose agents it reaches; '' on a machine without accounts), and
# every view filters to the caller's own — the webhook's _hook_owner shape.

def _load() -> dict:
    try:
        d = json.loads(links_path().read_text())
    except Exception:
        d = {}
    d.setdefault("links", [])
    d.setdefault("invites", [])
    d.setdefault("requests", [])
    return d


def _save(d: dict):
    now = time.time()
    d["invites"] = [i for i in d["invites"] if i.get("expires", 0) > now and not i.get("used")]
    d["requests"] = [r for r in d.get("requests", []) if r.get("expires", 0) > now]
    _write_private(links_path(), json.dumps(d, indent=1).encode())


def links(owner: str | None = None, pool: bool = False) -> list[dict]:
    """Links, the caller's only when `owner` is given. PEMs stay out of views.
    A `pool` link (two members of one community that can reach each other for a
    failover, pool.py) is plumbing, not a team somebody linked with: left out unless
    asked for."""
    out = []
    for lk in _load()["links"]:
        if owner is not None and (lk.get("owner") or "") != (owner or ""):
            continue
        if lk.get("kind") == "pool" and not pool:
            continue
        out.append({k: v for k, v in lk.items() if k not in ("peer_ca",)})
    return out


def find(owner: str, label: str) -> dict | None:
    for lk in _load()["links"]:
        if (lk.get("owner") or "") == (owner or "") and lk.get("label") == _label(label):
            return lk
    return None


def _by_fp(fp: str) -> dict | None:
    """The link pinned to this certificate: a linked team, or a community link (pool.py),
    which the door then holds to community requests only."""
    links_ = _load()["links"]
    for kind in ("machine", "pool"):
        for lk in links_:
            if lk.get("kind") == kind and lk.get("peer_host_fp") == fp:
                return lk
    return None


def _unique_label(d: dict, owner: str, want: str) -> str:
    base, n = _label(want), 1
    taken = {lk["label"] for lk in d["links"] if (lk.get("owner") or "") == (owner or "")}
    label = base
    while label in taken:
        n += 1
        label = f"{base}-{n}"
    return label


def _add_link(d: dict, **lk) -> dict:
    lk.setdefault("id", secrets.token_hex(6))
    lk.setdefault("created", time.time())
    lk["label"] = _unique_label(d, lk.get("owner") or "", lk.get("label") or "team")
    d["links"].append(lk)
    return lk


FLAGS = ("chat_muted",)


def set_flag(owner: str, label: str, key: str, value) -> dict | None:
    """A per-link switch this side owns (today: whether its person takes messages)."""
    if key not in FLAGS:
        raise ValueError(f"not a link setting: {key}")
    d = _load()
    for lk in d["links"]:
        if (lk.get("owner") or "") == (owner or "") and lk.get("label") == _label(label):
            lk[key] = bool(value)
            _save(d)
            return {k: v for k, v in lk.items() if k != "peer_ca"}
    return None


def remove(owner: str, label: str) -> bool:
    d = _load()
    keep = [lk for lk in d["links"]
            if not ((lk.get("owner") or "") == (owner or "") and lk.get("label") == _label(label))]
    if len(keep) == len(d["links"]):
        return False
    gone = [lk for lk in d["links"] if lk not in keep]
    d["links"] = keep
    # an account link is ONE agreement between two people: ending it ends both halves
    for lk in gone:
        if lk.get("kind") == "account":
            d["links"] = [x for x in d["links"] if not (
                x.get("kind") == "account" and x.get("pair_id") == lk.get("pair_id"))]
    _save(d)
    # "set up from here" is what lets a machine rejoin with nobody asked, and it was kept on a
    # record the link did not own. Ending the link ends it, so coming back needs a person.
    left = {x.get("peer_host_fp") for x in keep}
    for lk in gone:
        fp = lk.get("peer_host_fp")
        if lk.get("kind") == "machine" and fp and fp not in left:
            from . import provision
            with contextlib.suppress(Exception):
                provision.forget_machine(fp)
    return True


# ---- invites -------------------------------------------------------------------------------

def _port(v) -> int:
    """A port the other side SAYS it listens on: a number in range, or none."""
    try:
        p = int(v or 0)
    except (TypeError, ValueError):
        return 0
    return p if 0 < p < 65536 else 0


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


# ---- guest passes: one agent, lent for a few minutes ----------------------------------
#
# A pass is an invite that carries ONE agent and a number of minutes. Redeemed, it makes
# an ordinary link whose two halves both carry `pass`: the lender's says which agent was
# lent and until when, the guest's says the same. The lender's side writes ONE cell (that
# agent, expiring with the pass, source "pass"), answers a pass with NO tools at all (the
# agent's own knowledge, never this machine's files, keys or memory), and refuses once it
# is over; the server's 30 s sweep ends both halves when the time is up. Nothing about a
# pass is decided from what the other side claims: the minutes are the lender's.

PASS_MIN, PASS_DEFAULT, PASS_MAX = 1, 10, 60


def _look(rec) -> dict:
    """The lent agent's face, held to the painter's closed set (as identity is)."""
    if not isinstance(rec, dict) or not rec:
        return {}
    from . import avatars
    try:
        return avatars.clean(rec)
    except Exception:
        return {}


def clean_pass(p, role: str) -> dict | None:
    """A pass as the OTHER side described it: the agent's name and face, and an end no
    later than PASS_MAX from now, whatever it claimed."""
    if not isinstance(p, dict) or not p.get("agent"):
        return None
    try:
        until = float(p.get("until") or 0)
    except (TypeError, ValueError):
        return None
    until = min(until, time.time() + PASS_MAX * 60)
    return {"agent": plain(p["agent"], 40, newlines=False), "until": until, "role": role,
            "look": _look(p.get("look"))}


def pass_state(lk: dict, now: float | None = None) -> dict | None:
    p = (lk or {}).get("pass")
    if not p:
        return None
    left = float(p.get("until") or 0) - (now or time.time())
    return {**p, "left_s": max(0, int(left)), "over": left <= 0}


def ended_passes(now: float | None = None) -> list[dict]:
    """Every link whose pass is over, across owners: what the sweep ends."""
    now = now or time.time()
    return [lk for lk in _load()["links"] if (pass_state(lk, now) or {}).get("over")]


def invite(owner: str, kind: str = "machine", label: str = "", address: str = "",
           port: int = 0, cfg: dict | None = None, guest: dict | None = None) -> dict:
    """A single-use pairing code. For a machine link the invite also carries where to
    connect and the fingerprint of the certificate the joiner must be shown there.
    `guest` ({"agent", "minutes"}) makes it a guest pass: that agent, for that long."""
    if kind not in ("machine", "account"):
        raise ValueError("a link is to a machine or to an account")
    code = secrets.token_urlsafe(18)
    d = _load()
    row = {"hash": _hash(code), "owner": owner or "", "kind": kind,
           "label": _label(label) if label else "", "expires": time.time() + INVITE_TTL}
    if guest:
        mins = max(PASS_MIN, min(PASS_MAX, int(guest.get("minutes") or PASS_DEFAULT)))
        row["guest"] = {"agent": plain(guest.get("agent") or "", 40, newlines=False), "minutes": mins,
                        "look": _look(guest.get("look"))}
    d["invites"].append(row)
    _save(d)
    extra = {"guest": {k: row["guest"][k] for k in ("agent", "minutes")}} if guest else {}
    if kind == "account":
        return {"kind": "account", "code": code, "expires_in": INVITE_TTL, **extra}
    ident = ensure_pki()
    host = address or guess_address()
    port = 0 if _relayed(host) else int(port or team_port(cfg))
    return {"kind": "machine", "code": code, "expires_in": INVITE_TTL,
            "invite": f"bento://link/{host}:{port}/{code}#{ident['host_fp']}",
            "address": f"{host}:{port}", "fingerprint": ident["host_fp"],
            "via": "cloudflare" if _relayed(host) else "direct", **extra}


def parse_invite(s: str) -> dict:
    r = re.match(r"^bento://link/(cf:[A-Za-z0-9.\-]+(?::\d{1,5})?/[A-Za-z0-9_-]{16,64}):0/([A-Za-z0-9_-]{16,})#([0-9a-f]{64})$",
                 (s or "").strip())
    if r:                                        # an invite through the inviter's Cloudflare relay
        return {"host": r.group(1), "port": 0, "code": r.group(2), "fp": r.group(3)}
    m = re.match(r"^bento://link/(\[[^\]]+\]|[^:/]+):(\d+)/([A-Za-z0-9_-]{16,})#([0-9a-f]{64})$",
                 (s or "").strip())
    if not m:
        raise ValueError("that is not an invite — it looks like "
                         "bento://link/HOST:PORT/CODE#FINGERPRINT")
    return {"host": m.group(1).strip("[]"), "port": int(m.group(2)), "code": m.group(3),
            "fp": m.group(4)}


def _take_invite(d: dict, code: str, kind: str) -> dict | None:
    h, now = _hash(code or ""), time.time()
    for inv in d["invites"]:
        if (constcmp.same(inv["hash"], h) and inv["kind"] == kind
                and inv["expires"] > now and not inv.get("used")):
            inv["used"] = True
            return inv
    return None


def _lent(inv: dict) -> dict | None:
    """The pass an invite carried, with its clock started at the moment it is redeemed."""
    g = inv.get("guest")
    if not g:
        return None
    return {"agent": g["agent"], "until": time.time() + int(g.get("minutes") or PASS_DEFAULT) * 60,
            "look": g.get("look") or {}}


def redeem_account(code: str, redeemer: str, names: dict | None = None) -> dict:
    """The other half of an account link, redeemed while signed in. Both people get a
    link row; ending it from either side ends both."""
    d = _load()
    inv = _take_invite(d, code, "account")
    if not inv:
        _save(d)
        raise ValueError("that code is wrong, used or expired — ask for a new one")
    if (inv["owner"] or "") == (redeemer or ""):
        raise ValueError("that is your own code — the other account redeems it")
    _same_tenant_or_refuse(inv["owner"] or "", redeemer or "")
    names = names or {}
    pair = secrets.token_hex(6)
    lent = _lent(inv)
    a = _add_link(d, kind="account", owner=inv["owner"], peer=redeemer, pair_id=pair,
                  label=inv.get("label") or names.get(redeemer) or "account",
                  **({"pass": {**lent, "role": "lender"}} if lent else {}))
    b = _add_link(d, kind="account", owner=redeemer, peer=inv["owner"], pair_id=pair,
                  label=names.get(inv["owner"]) or "account",
                  **({"pass": {**lent, "role": "guest"}} if lent else {}))
    _save(d)
    return {"mine": b, "theirs": a}


# ---- requests: the one-tap way in -------------------------------------------------------
#
# The invite above is a string one person copies to another. A REQUEST is the OAuth
# device flow instead: the side that wants the link types an address (or picks an
# account) and presses Request; the other side gets an Approve / Deny card; both
# screens show the same six digits. Nothing is copied by hand.
#
# The digits are the security, not decoration. They are computed on EACH side from the
# two certificates that side actually saw (`sas`), never sent — so a machine in the
# middle, which has to show each side its own certificate, makes the two screens
# disagree. It is Bluetooth's numeric comparison, for the same reason: the first
# contact between two machines that share nothing has no other way to be checked.

def sas(fp_a: str, fp_b: str) -> str:
    """Six digits both sides compute alone from the two certificate fingerprints."""
    a, b = sorted([str(fp_a), str(fp_b)])
    n = int(hashlib.sha256(f"bento-link:{a}:{b}".encode()).hexdigest(), 16) % 1_000_000
    t = f"{n:06d}"
    return f"{t[:3]} {t[3:]}"


def parse_address(s: str, cfg: dict | None = None) -> tuple[str, int]:
    """`office.local`, `office.local:8322`, `192.168.1.20`, `[fe80::1]:8322`, or the
    address the other desktop is open at (`http://office.local:8321` — the link port is
    one above it unless that machine chose another)."""
    raw = (s or "").strip()
    from . import cfrelay
    if cfrelay.is_address(raw):                  # cf:<relay>/<door>: through that Bento's relay
        return raw, 0
    m = re.match(r"^https?://(\[[^\]]+\]|[^:/]+)(?::(\d+))?/?", raw)
    if m:
        web = int(m.group(2) or 8321)
        return m.group(1).strip("[]"), web + 1
    m = re.fullmatch(r"(\[[^\]]+\]|[A-Za-z0-9._-]+)(?::(\d{1,5}))?", raw)
    if not m:
        raise ValueError("type the other machine's name or address, e.g. office.local or "
                         "192.168.1.20 (add :PORT if it is not 8322)")
    return m.group(1).strip("[]"), int(m.group(2) or 8322)


def _chains(host_pem_or_der, ca_pem: str) -> bool:
    """Is this host certificate signed by this CA? Checked at the request so a
    mismatched pair is refused with a sentence, not at the first ask with a TLS error."""
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import ec
    try:
        raw = host_pem_or_der.encode() if isinstance(host_pem_or_der, str) else host_pem_or_der
        host = (x509.load_pem_x509_certificate(raw) if raw.startswith(b"-----")
                else x509.load_der_x509_certificate(raw))
        ca = x509.load_pem_x509_certificate(ca_pem.encode())
        ca.public_key().verify(host.signature, host.tbs_certificate_bytes,
                               ec.ECDSA(host.signature_hash_algorithm))
        return host.issuer == ca.subject
    except Exception:
        return False


def _request_words(server_fp: str, host_fp: str, name: str, to: str, port: int, ts: int) -> bytes:
    return f"bento-link-request|{server_fp}|{host_fp}|{name}|{to}|{port}|{ts}".encode()


def request_proof(ident: dict, server_fp: str, name: str, to: str, port: int, ts: int) -> str:
    """The asker's host key signing WHICH machine it is asking, as it saw that machine. The
    TLS door cannot ask for this: a client certificate here must chain to a CA already paired
    with, and the asker has none. A certificate is public, so without this anybody could send
    somebody else's, replacing that machine's card under digits that still match."""
    import base64
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = serialization.load_pem_private_key(Path(ident["host_key"]).read_bytes(), password=None)
    sig = key.sign(_request_words(server_fp, ident["host_fp"], name, to, port, ts), ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(sig).decode()


def _request_proved(host_pem: str, server_fp: str, req: dict) -> str:
    """'' when the request carries a good signature by the key of the certificate it sent,
    else why not. Also refuses one signed for another machine, so a machine in the middle
    cannot pass a request on, and one from long ago."""
    import base64
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    proof = str(req.get("proof") or "")
    if not proof:
        return "the asking machine did not prove it holds its certificate (it may need updating; an invite still works)"
    try:
        ts = int(req.get("ts") or 0)
        cert = x509.load_pem_x509_certificate(host_pem.encode())
        cert.public_key().verify(
            base64.b64decode(proof, validate=True),
            _request_words(server_fp, fingerprint(host_pem), str(req.get("name") or ""),
                           str(req.get("to") or ""), int(req.get("port") or 0), ts),
            ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError, TypeError):
        return "the asking machine could not prove it holds that certificate"
    if abs(time.time() - ts) > REQUEST_SKEW:
        return "that request is too old (check the clocks on both machines)"
    return ""


def _req_view(r: dict) -> dict:
    return {k: v for k, v in r.items() if k not in ("token_hash", "peer_ca", "peer_host")}


def may_answer(r: dict, owner: str, who: dict | None = None) -> bool:
    """Who may see and answer a MACHINE's request. On a machine without accounts, the
    one person there. With accounts: the account the asker named (`ada@office.local`),
    or — when nobody was named — an admin, whose machine it is. Shown to everybody, the
    first person to tap Approve owned a link the asker meant for somebody else, and saw
    an address they had no business seeing."""
    who = who or {}
    if not who.get("multi"):
        return True
    want = (r.get("to_account") or "").lower()
    if want:
        return want in {(owner or "").lower(), str(who.get("name") or "").lower()}
    return bool(who.get("admin"))


def requests(owner: str | None, who: dict | None = None) -> dict:
    """What is waiting: requests from other MACHINES this person may answer (see
    `may_answer`; the link lands in whoever answers), and requests between ACCOUNTS —
    the ones asking you, and the ones you sent."""
    out = {"incoming": [], "outgoing": []}
    me = owner or ""
    for r in _load()["requests"]:
        if r.get("state") != "pending":
            continue
        if r["kind"] == "machine":
            if may_answer(r, me, who):
                out["incoming"].append(_req_view(r))
        elif r.get("to") == me:
            out["incoming"].append(_req_view(r))
        elif r.get("from") == me:
            out["outgoing"].append(_req_view(r))
    return out


def _same_tenant_or_refuse(a: str, b: str) -> None:
    """Accounts in different tenants are separate from the ground up (users.py): no link between
    them, so nothing of one reaches the other. A machine link to another Bento is unaffected."""
    from . import users as usersmod
    if usersmod.enabled() and a and b and not usersmod.same_tenant(a, b):
        raise ValueError("that account is in another tenant, and tenants don't link with each other")


def request_account(frm: str, to: str, names: dict | None = None) -> dict:
    """Ask another account on this machine to link. No code: the server already knows
    who both of you are (the signed cookie), so the only question left is whether THEY
    agree — and only they, signed in, can answer it."""
    names = names or {}
    if not to or to not in names:
        raise ValueError("there is no account by that name here")
    if (frm or "") == to:
        raise ValueError("that is you — pick another account")
    _same_tenant_or_refuse(frm or "", to)
    d = _load()
    if any(lk.get("kind") == "account" and (lk.get("owner") or "") == (frm or "") and lk.get("peer") == to
           for lk in d["links"]):
        raise ValueError(f"you are already linked with {names.get(to, to)}")
    d["requests"] = [r for r in d["requests"] if not (
        r["kind"] == "account" and r.get("from") == (frm or "") and r.get("to") == to)]
    r = {"id": secrets.token_hex(4), "kind": "account", "from": frm or "", "to": to,
         "name": names.get(frm or "", "") or "account", "to_name": names.get(to, to),
         "state": "pending", "created": time.time(), "expires": time.time() + REQUEST_TTL}
    d["requests"].append(r)
    _save(d)
    return _req_view(r)


def _take_request(d: dict, rid: str, owner: str, who: dict | None = None) -> dict:
    for r in d["requests"]:
        if r.get("id") == rid and r.get("state") == "pending":
            if r["kind"] == "account" and r.get("to") != (owner or ""):
                break                      # only the person asked may answer
            if r["kind"] == "machine" and not may_answer(r, owner, who):
                break                      # nor a machine's, unless it is theirs to answer
            return r
    raise ValueError("that request has been answered, withdrawn or has expired")


def approve(rid: str, owner: str, label: str = "", names: dict | None = None,
            who: dict | None = None) -> dict:
    """Say yes. A machine request becomes a link owned by whoever approved it (their
    agents are the ones it reaches); an account request becomes both halves at once."""
    d = _load()
    r = _take_request(d, rid, owner, who)
    if r["kind"] == "account":
        names = names or {}
        pair = secrets.token_hex(6)
        mine = _add_link(d, kind="account", owner=owner or "", peer=r["from"], pair_id=pair,
                         label=label or names.get(r["from"]) or r.get("name") or "account")
        theirs = _add_link(d, kind="account", owner=r["from"], peer=owner or "", pair_id=pair,
                           label=names.get(owner or "") or "account")
        d["requests"].remove(r)
        _save(d)
        return {"mine": mine, "theirs": theirs}
    if any(lk.get("peer_host_fp") == r["peer_host_fp"] for lk in d["links"]):
        d["requests"].remove(r)
        _save(d)
        raise ValueError("that machine is already linked here")
    # The link is written when the asker COLLECTS this answer (Listener._poll), not now:
    # an asker that went away would otherwise leave a half-link here, and its retry would
    # be refused as "already linked". Both halves appear together, or neither does.
    r["state"] = "approved"
    r["owner"] = owner or ""
    r["label"] = _label(label) if label else ""
    _save(d)
    return {"mine": None, "theirs": None, "pending": _req_view(r)}


def deny(rid: str, owner: str, who: dict | None = None) -> dict:
    d = _load()
    r = _take_request(d, rid, owner, who)
    if r["kind"] == "account":
        d["requests"].remove(r)
    else:
        r["state"] = "denied"              # the requester is told, then it goes
    _save(d)
    return _req_view(r)


def withdraw(rid: str, owner: str) -> bool:
    """The asker changed their mind (an account request; a machine request is withdrawn
    over the wire, by its token — `cancel_link`)."""
    d = _load()
    n = len(d["requests"])
    d["requests"] = [r for r in d["requests"] if not (
        r.get("id") == rid and r["kind"] == "account" and r.get("from") == (owner or ""))]
    _save(d)
    return len(d["requests"]) < n


# ---- TLS contexts -----------------------------------------------------------------------

def _SSLContext(proto: int) -> ssl.SSLContext:
    """The STDLIB context class, whatever has been injected over it. `bento` injects
    truststore into `ssl.SSLContext` so provider calls read the OS store — and a context
    that verifies against the OS store is exactly wrong here: a link trusts one pinned
    private CA and nothing else, and truststore's chain check cannot even read a peer
    that offers no certificate (the pairing joiner). Found by the full test suite.

    ssl.py's own setters call `super(SSLContext, …)` through the MODULE GLOBAL, which
    recurses once it has been replaced — so the few fields set here go through `_set`."""
    cls = next((c for c in ssl.SSLContext.__mro__
                if c.__module__ == "ssl" and c.__name__ == "SSLContext"), ssl.SSLContext)
    return cls(proto)


def _set(ctx: ssl.SSLContext, name: str, value) -> None:
    getattr(_ssl._SSLContext, name).__set__(ctx, value)


def _client_ctx(peer_ca: str | None, ident: dict) -> ssl.SSLContext:
    ctx = _SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    _set(ctx, "minimum_version", ssl.TLSVersion.TLSv1_2)
    ctx.check_hostname = False          # identity is the pinned certificate, not a DNS name
    if peer_ca:
        _set(ctx, "verify_mode", ssl.CERT_REQUIRED)
        ctx.load_verify_locations(cadata=peer_ca)
        ctx.load_cert_chain(ident["host_crt"], ident["host_key"])
    else:                                # pairing: no CA yet, the fingerprint is checked by hand
        _set(ctx, "verify_mode", ssl.CERT_NONE)
    return ctx


_trust_cache: dict = {}


def _server_ctx(ident: dict) -> ssl.SSLContext:
    """The listener's context. Client certificates are OPTIONAL at the TLS layer — the
    joiner of a pairing has none yet — and whatever is presented must chain to a CA this
    machine paired with. The trust store is rebuilt per connection when links.json has
    changed (an SNI callback swaps the context), so a link made from the CLI while the
    server runs is honoured without a restart."""
    root = home()

    def build():
        tok = _ROOT.set(root)
        try:
            return _build()
        finally:
            _ROOT.reset(tok)

    def _build():
        ctx = _SSLContext(ssl.PROTOCOL_TLS_SERVER)
        _set(ctx, "minimum_version", ssl.TLSVersion.TLSv1_2)
        ctx.load_cert_chain(ident["host_crt"], ident["host_key"])
        _set(ctx, "verify_mode", ssl.CERT_OPTIONAL)
        # a community link (pool.py) is pinned the same way: its CA came from a roster the
        # leader sent over a link a person approved, and its fingerprint is still checked
        cas = [lk["peer_ca"] for lk in _load()["links"]
               if lk.get("kind") in ("machine", "pool") and lk.get("peer_ca")]
        if cas:
            ctx.load_verify_locations(cadata="\n".join(cas))
        return ctx

    def current():
        try:
            m = (root / "links.json").stat().st_mtime
        except OSError:
            m = 0
        key = str(root)
        hit = _trust_cache.get(key)
        if not hit or hit[0] != m:
            hit = _trust_cache[key] = (m, build())
        return hit[1]

    base = build()

    def swap(sslobj, _name, _ctx):
        sslobj.context = current()
    base.sni_callback = swap
    return base


# ---- the wire: one JSON line each way ----------------------------------------------------

async def _read_line(reader, limit=MAX_LINE, timeout=30.0) -> dict:
    raw = await asyncio.wait_for(reader.readline(), timeout)
    if len(raw) > limit or not raw.endswith(b"\n"):
        raise ValueError("request too large or cut off")
    return json.loads(raw)


def _peer_fp(writer) -> str:
    obj = writer.get_extra_info("ssl_object")
    der = obj.getpeercert(binary_form=True) if obj else None
    return hashlib.sha256(der).hexdigest() if der else ""


class Listener:
    """The mTLS door. Only two things arrive here: a pairing (no certificate, a code) and
    a request from a linked team (a certificate this machine paired with, pinned).
    `on_ask(link, payload)` answers an ask; it is the server's, so this module knows
    nothing of stores or users."""

    def __init__(self, cfg: dict, on_ask=None, on_event=None, identity=None, on_pool=None):
        self.cfg = cfg
        self.on_ask = on_ask
        self.on_pool = on_pool               # the community's ops (pool.py), or None
        self.on_event = on_event
        self.identity = identity             # owner -> who answers here (name, faces)
        self.server = None
        self.port = 0
        self._guess: dict = {}
        self._asks: dict = {}
        self._peer_calls: dict = {}
        self._open = 0
        self.root = home()

    async def start(self, host: str = "0.0.0.0", port: int | None = None):
        ident = ensure_pki()
        self.server = await asyncio.start_server(self._handle, host,
                                                 team_port(self.cfg) if port is None else port,
                                                 ssl=_server_ctx(ident), limit=MAX_LINE + 1)
        self.port = self.server.sockets[0].getsockname()[1]
        return self.port

    async def stop(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.server = None

    def _guessing(self, addr: str) -> bool:
        now = time.time()
        hits = [t for t in self._guess.get(addr, []) if t > now - GUESS_WINDOW]
        self._guess[addr] = hits
        return len(hits) >= GUESS_LIMIT

    def _asking_too_often(self, addr: str) -> bool:
        """A request puts a card on somebody's screen, so asking is metered apart from
        guessing: five an address per ten minutes is a person retrying, not a flood."""
        now = time.time()
        hits = [t for t in self._asks.get(addr, []) if t > now - GUESS_WINDOW]
        self._asks[addr] = hits
        if len(hits) >= REQUEST_LIMIT:
            return True
        hits.append(now)
        return False

    async def _request(self, req: dict, addr: str) -> dict:
        if self._asking_too_often(addr):
            return {"ok": False, "error": "too many link requests from this address — wait ten minutes"}
        ca, host = str(req.get("ca") or ""), str(req.get("host") or "")
        if not (ca.startswith("-----BEGIN CERTIFICATE") and host.startswith("-----BEGIN CERTIFICATE")):
            return {"ok": False, "error": "the asking machine sent no usable certificate"}
        fp = fingerprint(host)
        if not _chains(host, ca):
            return {"ok": False, "error": "the asking machine's certificate is not signed by its own CA"}
        why = _request_proved(host, ensure_pki()["host_fp"], req)
        if why:
            from . import secevents
            secevents.flag("link.guess", "a link request without proof of its certificate", source=addr)
            return {"ok": False, "error": why}
        d = _load()
        if any(lk.get("peer_host_fp") == fp for lk in d["links"]):
            return {"ok": False, "error": "that machine is already linked here"}
        # one waiting request per machine: asking again replaces the card, never stacks it
        d["requests"] = [r for r in d["requests"] if r.get("peer_host_fp") != fp]
        if sum(1 for r in d["requests"] if r["kind"] == "machine" and r.get("state") == "pending") >= MAX_PENDING:
            return {"ok": False, "error": "this machine has too many link requests waiting — try later"}
        if sum(1 for r in d["requests"] if r.get("addr") == addr and r.get("state") == "pending") >= PENDING_PER_ADDR:
            return {"ok": False, "error": "this address has too many link requests waiting — try later"}
        token = secrets.token_urlsafe(24)
        ident = ensure_pki()
        r = {"id": secrets.token_hex(4), "kind": "machine", "token_hash": _hash(token),
             "name": _label(req.get("name")), "peer_ca": ca, "peer_host": host, "peer_host_fp": fp,
             "addr": addr, "port": _port(req.get("port")), "relay": _relay_of(req), "sas": sas(ident["host_fp"], fp),
             "identity": clean_identity(req.get("identity")),
             "to_account": re.sub(r"[^a-z0-9._-]", "", str(req.get("to") or "").lower())[:32],
             "state": "pending", "created": time.time(), "expires": time.time() + REQUEST_TTL}
        d["requests"].append(r)
        _save(d)
        if self.on_event:
            await self.on_event("request", _req_view(r))
        return {"ok": True, "token": token, "name": machine_name(self.cfg), "expires_in": REQUEST_TTL}

    async def _poll(self, req: dict, addr: str, cancel: bool = False) -> dict:
        if self._guessing(addr):
            return {"ok": False, "error": "too many wrong requests from this address — wait"}
        h = _hash(str(req.get("token") or ""))
        d = _load()
        r = next((x for x in d["requests"] if x.get("kind") == "machine"
                  and constcmp.same(x.get("token_hash", ""), h)), None)
        if not r:
            self._guess.setdefault(addr, []).append(time.time())
            from . import secevents
            secevents.flag("link.guess", "a poll with an unknown token", source=addr)
            return {"ok": True, "state": "expired"}
        if cancel:
            d["requests"].remove(r)
            _save(d)
            return {"ok": True, "state": "withdrawn"}
        if r["state"] == "pending":
            return {"ok": True, "state": "pending", "expires_in": int(r["expires"] - time.time())}
        d["requests"].remove(r)            # an answer is collected once
        if r["state"] == "denied":
            _save(d)
            return {"ok": True, "state": "denied"}
        if any(lk.get("peer_host_fp") == r["peer_host_fp"] for lk in d["links"]):
            _save(d)
            return {"ok": False, "state": "error", "error": "that machine is already linked here"}
        lk = _add_link(d, kind="machine", owner=r.get("owner") or "",
                       label=r.get("label") or r.get("name") or "team", peer_ca=r["peer_ca"],
                       peer_host_fp=r["peer_host_fp"], peer_name=r.get("name") or "",
                       url=(f"{r['relay']}:0" if r.get("relay") else f"{r['addr']}:{r['port']}" if r.get("port")
                            and not _relayed(r.get("addr")) else ""), direction="they asked",
                       peer_identity=r.get("identity") or {})
        _save(d)
        if self.on_event:
            await self.on_event("approved", {k: v for k, v in lk.items() if k != "peer_ca"})
        ident = ensure_pki()
        return {"ok": True, "state": "approved", "ca": ident["ca"], "host_fp": ident["host_fp"],
                "name": machine_name(self.cfg), "label_here": lk["label"],
                "identity": self._ident(r.get("owner") or "")}

    def _ident(self, owner: str) -> dict:
        try:
            return self.identity(owner or "") if self.identity else {}
        except Exception:
            return {}

    def _peer_busy(self, fp: str) -> bool:
        """A linked peer's calls, all kinds, per minute. Asks are also held by the PDP's
        own ceiling; this one covers what the PDP never sees (hello, roster, a pull)."""
        now = time.time()
        hits = [t for t in self._peer_calls.get(fp, []) if t > now - 60]
        if len(hits) >= PEER_CALLS:
            self._peer_calls[fp] = hits
            return True
        hits.append(now)
        self._peer_calls[fp] = hits
        return False

    async def take_relayed(self, sock, peer: str = "") -> None:
        """A stream the Cloudflare relay carried here (cfrelay.Host): the same TLS and the same door
        as a direct connection. Where it came from is `cf:<their IP>` as the relay saw it."""
        ident = ensure_pki()
        loop = asyncio.get_running_loop()
        addr = "cf:" + (str(peer or "?")[:64])

        def proto():
            return asyncio.StreamReaderProtocol(asyncio.StreamReader(limit=MAX_LINE + 1),
                                                lambda r, w: self._handle(r, w, addr))
        await loop.connect_accepted_socket(proto, sock=sock, ssl=_server_ctx(ident))

    async def _handle(self, reader, writer, addr: str | None = None):
        _ROOT.set(self.root)             # this task is this machine, whatever started it
        addr = addr or (writer.get_extra_info("peername") or ("?",))[0]
        if self._open >= MAX_OPEN:
            # at the ceiling: close at once rather than queue — a pile of half-open
            # connections is exactly what a flood is trying to build
            writer.close()
            return
        self._open += 1
        try:
            fp = _peer_fp(writer)
            known = bool(fp and _by_fp(fp))
            if known:
                reader._limit = POOL_LINE + 1    # see POOL_LINE: only a pinned peer gets it
            req = await _read_line(reader, limit=POOL_LINE if known else MAX_LINE, timeout=FIRST_LINE)
            if fp and _by_fp(fp) and self._peer_busy(fp):
                out = {"ok": False, "error": "too many requests from your team — slow down"}
            elif req.get("op") in ("ask", "zero_chat") and req.get("progress") and fp and _by_fp(fp):
                out = await self._with_progress(writer, self._dispatch(req, fp, addr))
            else:
                out = await self._dispatch(req, fp, addr)
        except Exception as e:           # a malformed request gets a sentence, never a trace
            out = {"ok": False, "error": f"bad request: {type(e).__name__}"}
        if known and isinstance(out, dict) and (mine := _my_relay()) is not None:
            out.setdefault("relay", mine)    # where this machine's relay is now (note_relay)
        try:
            writer.write((json.dumps(out) + "\n").encode())
            await writer.drain()
        except Exception:
            pass
        finally:
            self._open -= 1
            writer.close()

    async def _with_progress(self, writer, work) -> dict:
        """Answer an ask while saying where it is: every report() from the work, and a beat
        every PROGRESS_EVERY seconds, go back as {"progress": …} lines before the answer."""
        q: asyncio.Queue = asyncio.Queue()
        tok = _REPORT.set(q)
        try:
            task = asyncio.ensure_future(work)     # copies the context, so report() reaches q
        finally:
            _REPORT.reset(tok)
        t0 = time.time()

        async def line(text: str):
            writer.write((json.dumps({"progress": text, "secs": int(time.time() - t0)}) + "\n").encode())
            await writer.drain()
        try:
            await line("received")
            while not task.done():
                getter = asyncio.ensure_future(q.get())
                done, _ = await asyncio.wait({task, getter}, timeout=PROGRESS_EVERY,
                                             return_when=asyncio.FIRST_COMPLETED)
                if getter in done:
                    await line(getter.result())
                else:
                    getter.cancel()
                    if task not in done:
                        await line("")             # a beat: still working
            while not q.empty():
                await line(q.get_nowait())
        except (OSError, ConnectionError):
            pass                                   # the asker went away; the work still ends
        return await task

    async def _dispatch(self, req: dict, fp: str, addr: str) -> dict:
        op = str(req.get("op") or "")
        if op == "request":
            return await self._request(req, addr)
        if op in ("poll", "cancel"):
            return await self._poll(req, addr, cancel=op == "cancel")
        if op == "pair":
            if self._guessing(addr):
                return {"ok": False, "error": "too many wrong codes from this address — wait and ask for a new one"}
            d = _load()
            inv = _take_invite(d, str(req.get("code") or ""), "machine")
            if not inv:
                self._guess.setdefault(addr, []).append(time.time())
                from . import secevents
                secevents.flag("link.guess", "a wrong pairing code", source=addr)
                return {"ok": False, "error": "that code is wrong, used or expired"}
            peer_ca, peer_fp = str(req.get("ca") or ""), str(req.get("host_fp") or "")
            if not peer_ca.startswith("-----BEGIN CERTIFICATE") or not re.fullmatch(r"[0-9a-f]{64}", peer_fp):
                _save(d)
                return {"ok": False, "error": "the joining machine sent no usable certificate"}
            if any(lk.get("peer_host_fp") == peer_fp for lk in d["links"]):
                _save(d)
                return {"ok": False, "error": "that machine is already linked here"}
            lent = _lent(inv)
            lk = _add_link(d, kind="machine", owner=inv["owner"],
                           label=inv.get("label") or str(req.get("name") or "team"),
                           peer_ca=peer_ca, peer_host_fp=peer_fp, peer_name=_label(req.get("name")),
                           url=(f"{_relay_of(req)}:0" if _relay_of(req) else
                                f"{addr}:{_port(req.get('port'))}" if _port(req.get("port")) and not _relayed(addr) else ""),
                           direction="they joined", peer_identity=clean_identity(req.get("identity")),
                           **({"pass": {**lent, "role": "lender"}} if lent else {}))
            _save(d)
            if self.on_event:
                await self.on_event("paired", lk)
            ident = ensure_pki()
            return {"ok": True, "name": machine_name(self.cfg), "ca": ident["ca"],
                    "host_fp": ident["host_fp"], "identity": self._ident(inv["owner"]),
                    **({"pass": lent} if lent else {})}
        lk = _by_fp(fp) if fp else None
        if not lk:
            return {"ok": False, "error": "this machine does not know your certificate — pair first"}
        if isinstance(req.get("identity"), dict):
            note_identity(lk.get("owner") or "", lk["label"], req["identity"])
        if lk.get("kind") == "machine":
            if "relay" in req:
                with contextlib.suppress(Exception):
                    note_relay(fp, req.get("relay"))
            with contextlib.suppress(Exception):
                moved = note_seen(fp, addr)
                if moved:
                    _told(moved, addr, "heard")
        if op in POOL_OPS:
            if not self.on_pool:
                return {"ok": False, "error": "this machine is not taking part in a community"}
            return await self.on_pool(lk, req)
        if lk.get("kind") == "pool":
            # two members of one community reach each other ONLY for the community:
            # this link was written from a roster, not by a person linking two teams
            return {"ok": False, "error": "a community link carries community requests only"}
        if op == "hello":
            # the version goes with it: a hub sees which of its Zeros are behind (ties.py)
            from . import __version__
            out = {"ok": True, "name": machine_name(self.cfg), "label_here": lk["label"],
                   "version": __version__, "identity": self._ident(lk.get("owner") or "")}
            # to its own hub, a hash of what is plugged in: a change is fetched within the minute
            with contextlib.suppress(Exception):
                from . import hardware, zero as zeromod
                if zeromod.is_my_hub(self.cfg, lk):
                    out["hw"] = hardware.quick()
                    # and what its sensors read since the hub last asked (telemetry.Buffer)
                    from . import telemetry
                    if telemetry.BUFFER.seq:
                        out["readings"] = telemetry.BUFFER.since(req.get("readings_since"))
            return out
        if op in ("ask", "roster", "mission", "chat", "chat_pull", "office", "zero_mind", "zero_chat", "zero_hardware",
                  "zero_update", "zero_say", "zero_face", "zero_refresh", "device_get", "device_set",
                  "device_permits", "device_events", "esp_nodes", "edge_run", "hear") and self.on_ask:
            out = await self.on_ask(lk, req)
            if isinstance(out, dict) and "identity" not in out:
                out["identity"] = self._ident(lk.get("owner") or "")
            return out
        return {"ok": False, "error": f"unknown request '{op}'"}


# ---- a machine whose address changed (DHCP) --------------------------------------------------
#
# A Pi on a home network gets its address from DHCP, and it changes: after a reboot, a router
# restart, a long time off. The link kept the address it was made with and dialled it forever
# ("could not reach pi at 192.168.29.246"). The certificate is what a link trusts, never the
# address, so an address is free to move as long as the certificate at the new one is the pinned
# one. Two ways it moves:
#
#   * HEARD: a pinned machine connected to us from another address (`note_seen`). Its own hello
#     every minute (server._ties_watch) is enough for its hub to follow it.
#   * FOUND: dialling the old address failed, so `relocate` tries where it might be now: the
#     address it last connected from, its MAC in the neighbour table, its name over mDNS, and
#     last, a knock on the link port across this machine's own networks. Each candidate is
#     dialled with the pinned certificate; one that presents another is never used.
#
# Only an address is ever rewritten, never a name (a name follows its machine through DNS),
# and every move is a `device.moved` ledger row and an event in Devices (server._tie_moved).

ON_MOVED = None                 # async (link view, old host, new host, how): set by the server
RELOCATE_EVERY = 60             # seconds between looks for one link that cannot be reached
RELOCATE_DIAL = 4.0             # seconds one candidate may take
SWEEP_TIMEOUT = 0.6
SWEEP_AT_ONCE = 64
SWEEP_EVERY = 900               # a knock across the network, for one link, at most this often
_SWEPT: dict[str, float] = {}
MOVES_KEPT = 10
_RELOCATING: dict[str, float] = {}


def _host_port(url: str) -> tuple[str, str]:
    host, _, port = str(url or "").rpartition(":")
    return host.strip("[]"), port


def _hostport(host: str, port) -> str:
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def _ip(h: str):
    try:
        return ipaddress.ip_address(str(h or "").strip("[]"))
    except ValueError:
        return None


def _move(lk_id: str, new_host: str, how: str) -> tuple[dict, str] | None:
    """Point the stored link at `new_host`, keeping its port. (view, old host), or None when
    nothing changed or the address is a name."""
    d = _load()
    for lk in d["links"]:
        if lk.get("id") != lk_id:
            continue
        old, port = _host_port(lk.get("url") or "")
        if not old or not port or old == new_host or _ip(old) is None:
            return None
        lk["url"] = _hostport(new_host, port)
        if lk.get("host"):
            lk["host"] = new_host           # ties.host_of reads it before the url
        lk["moved"] = (list(lk.get("moved") or []) + [{"from": old, "to": new_host, "at": time.time(),
                                                       "how": how}])[-MOVES_KEPT:]
        _save(d)
        return {k: v for k, v in lk.items() if k != "peer_ca"}, old
    return None


def _told(view_old, new_host: str, how: str) -> None:
    if not view_old or ON_MOVED is None:
        return
    with contextlib.suppress(RuntimeError):
        asyncio.get_running_loop().create_task(ON_MOVED(view_old[0], view_old[1], new_host, how))


def local_addr():
    """Where this machine's own connections leave from: None (the system decides), unless
    AGENTOS_LINK_FROM names a loopback address. A test stands several machines on one computer
    that way (127.0.0.2, 127.0.0.3…), so each one has its own address, as Pis on a network do."""
    a = os.environ.get("AGENTOS_LINK_FROM", "").strip()
    try:
        return (a, 0) if a and ipaddress.ip_address(a).is_loopback else None
    except ValueError:
        return None


def note_seen(fp: str, addr: str) -> tuple[dict, str] | None:
    """A pinned machine just connected from `addr`: remember it (and its MAC), and when the link
    dials another address, move the link there. A loopback address never replaces a real one."""
    from . import netscan
    if not fp or not addr or addr == "?" or _relayed(addr):
        return None                              # heard through a relay: not an address to dial or move to
    d = _load()
    lk = next((x for x in d["links"] if x.get("kind") == "machine" and x.get("peer_host_fp") == fp), None)
    if not lk:
        return None
    changed = False
    if lk.get("seen_from") != addr:
        lk["seen_from"] = addr
        changed = True
    mac = netscan.neighbours().get(addr)
    if mac and lk.get("mac") != mac:
        lk["mac"] = mac
        changed = True
    if changed:
        _save(d)
    old, port = _host_port(lk.get("url") or "")
    a, o = _ip(addr), _ip(old)
    if not port or o is None or a is None or old == addr or (a.is_loopback and not o.is_loopback):
        return None
    return _move(lk["id"], addr, "heard")


# The server registers, for its own home, a function giving this machine's relay address ('' when
# it has none or carries no links). Then every request and answer to a pinned machine says where
# this one can be reached through Cloudflare, so a new door code, a relay switched off or one set
# up after the link reaches the other side with the minute's hello (ties.probe). Keyed on the home
# because the tests stand several machines up in one process: a home nobody registered (the CLI,
# a test machine) says nothing, and the other side changes nothing.
MY_RELAY: dict = {}


def _my_relay() -> str | None:
    fn = MY_RELAY.get(str(home()))
    if fn is None:
        return None
    try:
        r = str(fn() or "")
    except Exception:                                    # noqa: BLE001
        return None
    from . import cfrelay
    return r if (not r or cfrelay.is_address(r)) else None


def note_relay(fp: str, said) -> bool:
    """A pinned machine said where its relay is: a `cf:` address, or '' for none now. It is the
    machine's own claim over its pinned certificate, as at pairing, never an address heard on the
    way in. A link that dials a relay follows it; a link that dials directly keeps it as the way
    to try when the direct address fails. Returns True when the link changed."""
    from . import cfrelay
    if said is None or not fp:
        return False
    said = str(said)
    if said and not cfrelay.is_address(said):
        return False
    d = _load()
    lk = next((x for x in d["links"] if x.get("kind") == "machine" and x.get("peer_host_fp") == fp), None)
    if not lk:
        return False
    url, before = str(lk.get("url") or ""), (lk.get("url"), lk.get("relay"))
    if said:
        lk["relay"] = said
        if not url or _relayed(url):
            lk["url"] = f"{said}:0"
    else:
        lk.pop("relay", None)
        if _relayed(url):
            lk["url"] = ""
    if (lk.get("url"), lk.get("relay")) == before:
        return False
    _save(d)
    return True


def _relay_of(req: dict) -> str:
    """The relay address a joining or asking Bento says it can be reached at, read strictly."""
    from . import cfrelay
    r = str((req or {}).get("relay") or "")
    return r if cfrelay.is_address(r) else ""


def _relayed(host: str) -> bool:
    """`cf:<relay host>/<door>`: a Bento reached through its Cloudflare relay (cfrelay.py)."""
    return str(host or "").startswith("cf:")


async def _connect(host: str, port, ctx, limit: int, wait: float = 15):
    """A TLS connection to a link door: directly, or through a relay when `host` is a relay address.
    Over a relay the bytes are carried by a WebSocket and the TLS is still ours, end to end, so every
    certificate check after this is the same either way."""
    if _relayed(host):
        from . import cfrelay
        sock = await asyncio.wait_for(cfrelay.dial(host), wait)
        return await asyncio.wait_for(asyncio.open_connection(
            sock=sock, ssl=ctx, server_hostname=SNI, limit=limit + 1), wait)
    return await asyncio.wait_for(asyncio.open_connection(
        str(host).strip("[]"), int(port), ssl=ctx, server_hostname=SNI, limit=limit + 1,
        local_addr=local_addr()), wait)


async def _dial(host: str, port: int, lk: dict, limit: int, wait: float):
    """A TLS connection to `host` that presents the pinned certificate, or None."""
    try:
        reader, writer = await _connect(host, port, _client_ctx(lk["peer_ca"], ensure_pki()), limit, wait)
    except (OSError, asyncio.TimeoutError, ssl.SSLError, ValueError):
        return None
    if _peer_fp(writer) != lk.get("peer_host_fp"):
        writer.close()
        return None
    return reader, writer


async def _open(host: str, port: int) -> bool:
    try:
        _r, w = await asyncio.wait_for(asyncio.open_connection(host, port), SWEEP_TIMEOUT)
    except (OSError, asyncio.TimeoutError):
        return False
    w.close()
    return True


async def candidates(lk: dict, old: str, port: int, sweep: bool = True) -> list[tuple[str, str]]:
    """Where a machine might be now, as (host, how), most likely first."""
    from . import netscan
    out: list[tuple[str, str]] = []

    def add(h, how):
        if h and h != old and all(h != x for x, _ in out):
            out.append((h, how))
    add(lk.get("seen_from"), "heard")
    o = _ip(old)
    if o is None or o.is_loopback:
        return out                  # the same machine: nothing on a network to look through
    if lk.get("mac"):
        for ip, mac in netscan.neighbours().items():
            if mac == lk["mac"]:
                add(ip, "MAC")
    for name in {lk.get("peer_name") or "", (lk.get("peer_identity") or {}).get("host") or ""} - {""}:
        with contextlib.suppress(Exception):
            for ip in await netscan.mdns_lookup(name):
                add(ip, "name")
    if sweep:
        nets = [n for n in netscan.local_networks() if o in n]
        hosts = [str(h) for n in nets for h in n.hosts()][:netscan.MAX_HOSTS]
        hosts = [h for h in hosts if h != old and all(h != x for x, _ in out)
                 and h not in netscan.my_addresses()]
        sem = asyncio.Semaphore(SWEEP_AT_ONCE)

        async def knock(h):
            async with sem:
                return h if await _open(h, port) else None
        for h in await asyncio.gather(*(knock(h) for h in hosts)):
            add(h, "search")
    return out


async def relocate(lk: dict, limit: int = MAX_LINE):
    """The old address failed: (reader, writer, new host) for the first candidate presenting the
    pinned certificate, the link already moved; None when it is nowhere, or was looked for in the
    last RELOCATE_EVERY seconds."""
    old, port = _host_port(lk.get("url") or "")
    key = lk.get("id") or ""
    if not port or _ip(old) is None or not lk.get("peer_ca"):
        return None
    if time.time() - _RELOCATING.get(key, 0) < RELOCATE_EVERY:
        return None
    _RELOCATING[key] = time.time()
    # the knock across the network is the costly part: a machine that is off would be swept for
    # every minute, so it waits SWEEP_EVERY between tries
    sweep = time.time() - _SWEPT.get(key, 0) >= SWEEP_EVERY
    if sweep:
        _SWEPT[key] = time.time()
    for host, how in await candidates(lk, old, int(port), sweep=sweep):
        got = await _dial(host, int(port), lk, limit, RELOCATE_DIAL)
        if got:
            _told(_move(key, host, how), host, how)
            _RELOCATING.pop(key, None)
            _SWEPT.pop(key, None)
            return got[0], got[1], host
    return None


async def call(lk: dict, req: dict, timeout: float = ASK_TIMEOUT, limit: int = MAX_LINE,
               on_progress=None) -> dict:
    """One request to a linked machine over mTLS, pinned to the certificate recorded at
    pairing. A certificate that chains to their CA but is not THE one paired with is
    refused before anything is sent.

    With `on_progress`, the request asks for progress and each {"progress": …} line is
    handed to it (text, seconds) until the answer. Before the first one the old `timeout`
    holds (an older machine sends none); after it, only silence of ASK_IDLE ends the wait."""
    if on_progress is not None:
        req = {**req, "progress": 1}
    if (mine := _my_relay()) is not None:
        req = {**req, "relay": mine}
    host, _, port = str(lk.get("url") or "").rpartition(":")
    if not host or not port:
        return {"ok": False, "error": f"no address for {lk.get('label')} — they can reach you, "
                                      f"you cannot reach them (re-pair from this side to add one)"}
    ident = ensure_pki()
    try:
        reader, writer = await _connect(host, port, _client_ctx(lk["peer_ca"], ident), limit, 15)
    except (OSError, asyncio.TimeoutError, ssl.SSLError, ValueError) as e:
        # the address may have moved (DHCP): look for the pinned certificate elsewhere. A relay
        # address doesn't move, and its refusal already says why in words.
        found = None
        if _relayed(host):
            return {"ok": False, "error": f"could not reach {lk.get('label')} through its relay ({e})"}
        if lk.get("relay"):                      # they said they have a relay: try it before looking
            with contextlib.suppress(OSError, asyncio.TimeoutError, ssl.SSLError, ValueError):
                r, w = await _connect(lk["relay"], 0, _client_ctx(lk["peer_ca"], ident), limit, 15)
                found = (r, w, lk["relay"])
        if not found:
            with contextlib.suppress(Exception):
                found = await relocate(lk, limit)
        if not found:
            return {"ok": False, "error": f"could not reach {lk.get('label')} at {host}:{port} ({type(e).__name__})"}
        reader, writer, host = found
    try:
        if _peer_fp(writer) != lk.get("peer_host_fp"):
            return {"ok": False, "error": f"{lk.get('label')} presented a different certificate "
                                          f"than the one paired with — refused"}
        writer.write((json.dumps(req) + "\n").encode())
        await writer.drain()
        got = await _read_line(reader, limit=limit, timeout=timeout)
        heard, end = False, time.time() + ASK_MAX
        while on_progress is not None and isinstance(got, dict) and "progress" in got \
                and "ok" not in got:
            heard = True
            with contextlib.suppress(Exception):
                await on_progress(plain(got.get("progress"), 300, newlines=False),
                                  int(got.get("secs") or 0))
            left = end - time.time()
            if left <= 0:
                raise asyncio.TimeoutError
            got = await _read_line(reader, limit=limit, timeout=min(ASK_IDLE, left))
        if heard and isinstance(got, dict) and "progress" in got and "ok" not in got:
            got = {"ok": False, "error": "no answer"}
        if isinstance(got, dict) and isinstance(got.get("identity"), dict):
            note_identity(lk.get("owner") or "", lk.get("label") or "", got["identity"])
        if isinstance(got, dict) and "relay" in got:
            with contextlib.suppress(Exception):
                note_relay(lk.get("peer_host_fp") or "", got.get("relay"))
            got = {k: v for k, v in got.items() if k != "relay"}
        return got
    except (OSError, asyncio.TimeoutError, ValueError) as e:
        return {"ok": False, "error": f"{lk.get('label')} did not answer ({type(e).__name__})"}
    finally:
        writer.close()


async def join(invite_str: str, owner: str, label: str = "", cfg: dict | None = None,
               my_port: int = 0, identity: dict | None = None, relay: str = "") -> dict:
    """Redeem a machine invite: connect, check the certificate against the invite's
    fingerprint BEFORE sending the code, trade CAs, record the link."""
    inv = parse_invite(invite_str)
    ident = ensure_pki()
    try:
        reader, writer = await _connect(inv["host"], inv["port"], _client_ctx(None, ident), MAX_LINE, 15)
    except (OSError, asyncio.TimeoutError, ssl.SSLError, ValueError) as e:
        if _relayed(inv["host"]):
            raise ValueError(f"could not reach the other Bento through its relay ({e})")
        raise ValueError(f"could not reach {inv['host']}:{inv['port']} ({type(e).__name__}) — "
                         f"is linking switched on there, and the port open?")
    try:
        if _peer_fp(writer) != inv["fp"]:
            raise ValueError("the machine at that address is not the one that made the invite "
                             "(its certificate does not match) — nothing was sent")
        writer.write((json.dumps({"op": "pair", "code": inv["code"], "name": machine_name(cfg),
                                  "ca": ident["ca"], "host_fp": ident["host_fp"],
                                  "port": int(my_port or 0), "identity": identity or {},
                                  **({"relay": relay} if relay else {})}) + "\n").encode())
        await writer.drain()
        got = await _read_line(reader)
    finally:
        writer.close()
    if not got.get("ok"):
        raise ValueError(got.get("error") or "the other machine refused")
    if got.get("host_fp") != inv["fp"]:
        raise ValueError("the other machine answered with a different certificate — refused")
    d = _load()
    lent = clean_pass(got.get("pass"), "guest")
    lk = _add_link(d, kind="machine", owner=owner or "", label=label or got.get("name") or "team",
                   peer_ca=got["ca"], peer_host_fp=got["host_fp"], peer_name=_label(got.get("name")),
                   url=f"{inv['host']}:{inv['port']}", direction="you joined",
                   peer_identity=clean_identity(got.get("identity")),
                   **({"pass": lent} if lent else {}))
    _save(d)
    return {k: v for k, v in lk.items() if k != "peer_ca"}


async def _tofu(host: str, port: int):
    """A first-contact connection: no CA yet, so the certificate is read, not trusted —
    the caller pins it, and the six digits are what a person checks it with."""
    ident = ensure_pki()
    try:
        reader, writer = await _connect(host, port, _client_ctx(None, ident), MAX_LINE, 15)
    except (OSError, asyncio.TimeoutError, ssl.SSLError, ValueError) as e:
        if _relayed(host):
            raise ConnectionError(f"could not reach the other Bento through its relay ({e})")
        raise ConnectionError(f"could not reach {host}:{port} ({type(e).__name__}) — is Bento "
                              f"running there with 'Accept linked teams' on, and the port open?")
    obj = writer.get_extra_info("ssl_object")
    der = obj.getpeercert(binary_form=True) if obj else b""
    return reader, writer, hashlib.sha256(der).hexdigest() if der else "", der


async def _once(host: str, port: int, payload, pin: str = "") -> tuple[dict, str, bytes]:
    """`payload` may be a function of the certificate seen: a request signs who it is asking."""
    reader, writer, fp, der = await _tofu(host, port)
    try:
        if pin and fp != pin:
            raise ValueError("a different machine answered at that address than the one "
                             "you asked (its certificate changed) — nothing was sent")
        if callable(payload):
            payload = payload(fp)
        writer.write((json.dumps(payload) + "\n").encode())
        await writer.drain()
        return await _read_line(reader), fp, der
    finally:
        writer.close()


async def request_link(address: str, owner: str, cfg: dict | None = None, my_port: int = 0,
                       label: str = "", identity: dict | None = None, relay: str = "") -> dict:
    """Ask the machine at `address` to link. `ada@office.local` addresses the request to
    Ada's account there (on a machine with accounts only she sees it; with no name, its
    admins do). Returns the pending request — including the six digits to compare — for
    `poll_link` / `wait_link` to follow."""
    rest, to = str(address or "").strip(), ""
    if "@" in rest and "://" not in rest:
        to, rest = rest.split("@", 1)
    host, port = parse_address(rest, cfg)
    ident = ensure_pki()
    name, whom, mine, ts = machine_name(cfg), to.strip().lower(), int(my_port or 0), int(time.time())
    got, fp, _ = await _once(host, port, lambda seen: {
        "op": "request", "name": name, "ca": ident["ca"], "host": ident["host"], "port": mine,
        "identity": identity or {}, "to": whom, "ts": ts, **({"relay": relay} if relay else {}),
        "proof": request_proof(ident, seen, name, whom, mine, ts)})
    if not got.get("ok"):
        raise ValueError(got.get("error") or "the other machine refused")
    if fp == ident["host_fp"]:
        raise ValueError("that address is this machine")
    return {"id": secrets.token_hex(4), "host": host, "port": port, "fp": fp,
            "token": got["token"], "name": _label(got.get("name")), "owner": owner or "",
            "label": label, "sas": sas(fp, ident["host_fp"]),
            "expires": time.time() + int(got.get("expires_in") or REQUEST_TTL)}


async def poll_link(p: dict) -> dict:
    """Has the other side answered? On yes, the link is recorded HERE, pinned to the
    certificate seen when the request was made — the one the digits were computed from."""
    try:
        got, fp, der = await _once(p["host"], p["port"], {"op": "poll", "token": p["token"]}, pin=p["fp"])
    except ConnectionError as e:
        return {"state": "pending", "note": str(e)}      # a blip is not an answer; keep asking
    except ValueError as e:
        return {"state": "error", "error": str(e)}
    st = got.get("state") or ("error" if not got.get("ok") else "pending")
    if st != "approved":
        return {"state": st, "error": got.get("error", "")}
    if got.get("host_fp") != p["fp"] or not _chains(der, str(got.get("ca") or "")):
        return {"state": "error", "error": "the other machine's answer does not match its certificate — refused"}
    d = _load()
    lk = _add_link(d, kind="machine", owner=p.get("owner") or "",
                   label=p.get("label") or got.get("name") or "team", peer_ca=got["ca"],
                   peer_host_fp=p["fp"], peer_name=_label(got.get("name")),
                   url=f"{p['host']}:{p['port']}", direction="you asked",
                   peer_identity=clean_identity(got.get("identity")))
    _save(d)
    return {"state": "approved", "link": {k: v for k, v in lk.items() if k != "peer_ca"}}


async def cancel_link(p: dict) -> None:
    try:
        await _once(p["host"], p["port"], {"op": "cancel", "token": p["token"]}, pin=p["fp"])
    except Exception:
        pass                                             # it expires on its own anyway


async def wait_link(p: dict, every: float = POLL_EVERY, on_tick=None) -> dict:
    """Poll until the other side answers or the request expires — the device flow's
    loop, shared by the server's background task and `bento link request`."""
    while True:
        got = await poll_link(p)
        if got["state"] != "pending":
            return got
        if time.time() > p["expires"]:
            await cancel_link(p)
            return {"state": "expired"}
        if on_tick:
            on_tick(got)
        await asyncio.sleep(every)


# ---- addresses ---------------------------------------------------------------------------

def team_port(cfg: dict | None) -> int:
    t = (cfg or {}).get("team") or {}
    return int(t.get("link_port") or (int((cfg or {}).get("port") or 8321) + 1))


def guess_address() -> str:
    """The address another machine would dial: the interface the default route leaves by
    (no packet is sent), else the host name. The invite says it, and a person can type a
    better one (a tailnet name) when the guess is wrong."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))
        ip = s.getsockname()[0]
        s.close()
        if not ipaddress.ip_address(ip).is_loopback:
            return ip
    except Exception:
        pass
    return socket.gethostname() or "127.0.0.1"
