"""Registries a person adds beside the Bento Registry: a GitHub repository, or any address.

Asked for as "an option to get GitHub into the registry of the tools, so they can add their own
repo as a registry, or other registries, and give a warning". The Bento Registry is curated: a
person signs in, a registered machine signs every file, and the leak rules run at its door.
A registry somebody adds has none of that, so this module does what can still be done on this
machine, and says plainly what it can't:

- **Adding one is the person's, with the warning in front of them** (`add(understood=True)`),
  and every add and remove is a `registry.source` ledger row. No agent tool reaches it: a model
  that could add a registry could be talked into it by a page.
- **What a source lists is read field by field** (`_item`): a kind from the registry's own
  KINDS, a slug, a version, a file path inside the source (never `..`, never an address), a
  sha256. Anything else is dropped. A source is at most `MAX_ITEMS` long and its index at most
  `INDEX_MAX` bytes.
- **A GitHub source is read at one commit.** The branch or tag is turned into its commit hash
  first (`_commit`), and the index and every file are read at that hash, so a listing can't
  change between reading the index and downloading the file. The hash is shown.
- **A file is checked here like a Bento Registry file**: its sha256 against the index, its size,
  its format, the leak and personal-details report (`registryhub.report`), and a signature when
  the index carries one (Ed25519 over "sha256:<hex>", as the Bento Registry signs). Signed or
  not, the publisher is pinned on first install (`appregistry.tofu_check`, source `src:<id>`), so
  a key that changes later, or the same name arriving from another registry, is the loud alarm.
- **Then it goes through the same doors**: an app to the Import consent screen, an agent to the
  fork preview, a skill, soul or tool to `registryhub.install_checked`. Nothing here installs.

The format a source publishes is `bento-registry/1`, a file called `bento-registry.json` at the
top of the repository (or at the address given):

    {"format": "bento-registry/1", "name": "Ada's tools",
     "items": [{"kind": "skill", "slug": "pdf-tables", "name": "PDF tables", "summary": "...",
                "version": "1.1.0", "file": "skills/pdf-tables-1.1.0.json", "sha256": "<hex>",
                "publisher": "ada", "notes": "...",
                "public_key": "<base64, optional>", "signature": "<base64, optional>"}]}

Sources are personal (under the `registry` USER_KEY, like the pins): whom I trust is mine.
Stdlib and `cryptography` only, no asyncio, so `bento registry sources|add-source` work with the
server down.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import time
from urllib.parse import urljoin, urlsplit

from . import registryhub as hub

FORMAT = "bento-registry/1"
INDEX = "bento-registry.json"
MAX_SOURCES = 12
MAX_ITEMS = 500
INDEX_MAX = 1024 * 1024
CACHE_S = 600                      # an index is read again after this, or on Look now
TIMEOUT = 20
SOURCES_KEY = "sources"

WARNING = ("Bento doesn't check what's listed in a registry you add. Whoever controls it decides "
           "what it lists and can change it at any time. Bento still checks every file here for "
           "secrets and personal details, scans an app's code, and shows what anything may do before "
           "it's installed. Only add a registry you trust.")
UNSIGNED = ("Not signed. Anyone who can change this registry can change what you get; Bento will "
            "tell you if it changes after you install it.")

_GH = re.compile(r"(?:https?://github\.com/)?([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100}?)(?:\.git)?"
                 r"(?:(?:@|/tree/)([\w./-]{1,100}))?/?")
_HEX = re.compile(r"[0-9a-f]{64}")
_FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,199}\.json")
_CTL = re.compile(r"[\u0000-\u001f\u007f-\u009f‪-‮⁦-⁩]")

_CACHE: dict = {}                  # (account, source id) -> (time, index)


class SourceError(hub.HubError):
    pass


# ---------------------------------------------------------------------------
# Naming a source
# ---------------------------------------------------------------------------

def parse_where(where: str) -> dict:
    """`owner/repo`, `owner/repo@ref`, a github.com address, or an https address of an index
    (or of the folder holding one) → what to read."""
    w = (where or "").strip()
    if not w:
        raise SourceError("name a GitHub repository (owner/repo) or the https address of a bento-registry.json")
    if w.startswith("http://"):
        raise SourceError("only https addresses: a registry read over plain http could be changed on the way")
    if not w.startswith("https://") or urlsplit(w).hostname in ("github.com", "www.github.com"):
        m = _GH.fullmatch(re.sub(r"^(?:https://)?(?:www\.)?github\.com/", "https://github.com/", w))
        if not m:
            raise SourceError("that isn't a GitHub repository: write it as owner/repo, or owner/repo@branch")
        return {"type": "github", "owner": m.group(1), "repo": m.group(2), "ref": m.group(3) or "",
                "where": f"{m.group(1)}/{m.group(2)}" + (f"@{m.group(3)}" if m.group(3) else "")}
    p = urlsplit(w)
    if not p.hostname or p.username or p.password:
        raise SourceError("that address can't be read")
    url = w if w.endswith(".json") else w.rstrip("/") + "/" + INDEX
    return {"type": "url", "url": url, "where": url}


def source_id(where: str) -> str:
    return hashlib.sha256(where.lower().encode()).hexdigest()[:10]


def sources(cfg: dict) -> list[dict]:
    rows = ((cfg.get("registry") or {}).get(SOURCES_KEY)) or []
    return [r for r in rows if isinstance(r, dict) and r.get("id")]


def get_source(cfg: dict, sid: str) -> dict:
    s = next((r for r in sources(cfg) if r["id"] == sid), None)
    if not s:
        raise SourceError("that registry isn't one you added", 404)
    return s


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

# A private registry: the sign-in is a token kept in the vault and sent ONLY to the registry's own
# host (for a GitHub source, GitHub's API and its file host), never followed through a redirect.
# One on the company's own network (`network: private`) may be reached at a private address, never
# this machine itself and never a cloud's metadata address. Asked for as "in an enterprise setup
# there could be private registries people connect to".
GH_HOSTS = ("api.github.com", "raw.githubusercontent.com")


def _hosts(src: dict) -> tuple:
    if not src:
        return ()
    if src.get("type") == "github":
        return GH_HOSTS
    return ((urlsplit(src.get("url") or "").hostname or "").lower(),)


def _token(src: dict) -> str:
    ref = (src or {}).get("token") or ""
    if not ref:
        return ""
    from . import vault
    return vault.get(ref, actor=f"registry source {src.get('name') or src.get('id')}") or ""


def _private_ok(url: str) -> None:
    """A source on our own network: a private address is fine, this machine and metadata are not."""
    from . import netguard
    host, port = netguard.host_port(url)
    try:
        addrs = netguard._resolve(host, port)
    except (OSError, UnicodeError) as e:
        raise SourceError(f"couldn't find {host} ({type(e).__name__})") from None
    for a in addrs:
        k = netguard.kind_of(a)
        if k in ("loopback", "metadata"):
            raise SourceError(f"{host} is {'this machine' if k == 'loopback' else 'a metadata address'}; "
                              "a registry is never read from there")


def _get(url: str, limit: int, accept: str = "", src: dict | None = None) -> bytes:
    """One https GET through netguard (never this machine or a private address, unless the source
    is on our own network), no redirects followed, cut at `limit` bytes. A source's token goes only
    to its own hosts."""
    import httpx

    from . import netguard
    host = (urlsplit(url).hostname or "").lower()
    mine = bool(src) and host in _hosts(src)
    try:
        if mine and src.get("network") == "private":
            _private_ok(url)
        else:
            netguard.check_url_sync(url)
    except netguard.Refused as e:
        raise SourceError(f"that address can't be read from here: {e}") from None
    except httpx.HTTPError as e:
        raise SourceError(f"couldn't reach it ({e})") from None
    headers = {"User-Agent": "bento-registry-source/1"}
    if accept:
        headers["Accept"] = accept
    tok = _token(src) if mine else ""
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False, headers=headers) as c:
            with c.stream("GET", url) as r:
                if r.status_code in (401, 403):
                    raise SourceError("it wants a sign-in: add the registry's token" if not tok else
                                      "it refused the token: check it, or ask for a new one", r.status_code)
                if r.status_code == 404:
                    raise SourceError("nothing is there (404)", 404)
                if r.status_code != 200:
                    raise SourceError(f"it answered {r.status_code}")
                out = b""
                for chunk in r.iter_bytes():
                    out += chunk
                    if len(out) > limit:
                        raise SourceError(f"it's over {limit // 1024} KB")
                return out
    except httpx.HTTPError as e:
        raise SourceError(f"couldn't reach it ({type(e).__name__})") from None


def _commit(src: dict) -> str:
    """A GitHub branch or tag (or the default branch) as its commit hash."""
    ref = src.get("ref") or "HEAD"
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return ref
    raw = _get(f"https://api.github.com/repos/{src['owner']}/{src['repo']}/commits/{ref}", 200,
               accept="application/vnd.github.sha", src=src).decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", raw):
        raise SourceError("GitHub didn't say which commit that is")
    return raw


def _base(src: dict, commit: str = "") -> str:
    if src["type"] == "github":
        return f"https://raw.githubusercontent.com/{src['owner']}/{src['repo']}/{commit}/"
    return src["url"].rsplit("/", 1)[0] + "/"


def _text(v, n: int) -> str:
    return _CTL.sub("", str(v or "")).strip()[:n]


def _item(raw) -> dict | None:
    """One listing, read field by field. None when it can't be offered."""
    if not isinstance(raw, dict):
        return None
    kind, slug, ver = str(raw.get("kind") or ""), str(raw.get("slug") or ""), str(raw.get("version") or "")
    f, sha = str(raw.get("file") or ""), str(raw.get("sha256") or "").lower()
    if kind not in hub.KINDS or not hub.SLUG.fullmatch(slug) or not hub.VERSION.fullmatch(ver):
        return None
    if not _FILE.fullmatch(f) or ".." in f.split("/") or not _HEX.fullmatch(sha):
        return None
    out = {"kind": kind, "slug": slug, "version": ver, "file": f, "sha256": sha,
           "name": _text(raw.get("name"), 80) or slug, "summary": _text(raw.get("summary"), 280),
           "publisher": _text(raw.get("publisher"), 40), "notes": _text(raw.get("notes"), 2000),
           "icon": _text(raw.get("icon"), 4)}
    pk, sig = str(raw.get("public_key") or ""), str(raw.get("signature") or "")
    if pk and sig and len(pk) < 100 and len(sig) < 200:
        out["public_key"], out["signature"] = pk, sig
    return out


def _uid() -> str:
    return hub._uid()


def index(src: dict, fresh: bool = False) -> dict:
    """The source's listings, read at one commit for GitHub. Cached per account for CACHE_S."""
    key = (_uid(), src.get("id") or source_id(src["where"]))
    hit = _CACHE.get(key)
    if hit and not fresh and time.time() - hit[0] < CACHE_S:
        return hit[1]
    commit = _commit(src) if src["type"] == "github" else ""
    url = _base(src, commit) + INDEX if src["type"] == "github" else src["url"]
    try:
        raw = json.loads(_get(url, INDEX_MAX, src=src))
    except SourceError as e:
        if e.status == 404:
            raise SourceError(f"there's no {INDEX} there. A registry lists what it offers in that file "
                              "at the top of the repository", 404) from None
        raise
    except ValueError:
        raise SourceError(f"its {INDEX} isn't JSON") from None
    if not isinstance(raw, dict) or raw.get("format") != FORMAT:
        raise SourceError(f"its {INDEX} isn't a {FORMAT} file")
    items, dropped = [], 0
    for r in (raw.get("items") or [])[:MAX_ITEMS]:
        it = _item(r)
        if it:
            items.append(it)
        else:
            dropped += 1
    out = {"name": _text(raw.get("name"), 60), "items": items, "dropped": dropped,
           "commit": commit, "base": _base(src, commit), "at": time.time()}
    _CACHE[key] = (time.time(), out)
    return out


def search(cfg: dict, sid: str, q: str = "", kind: str = "") -> dict:
    src = get_source(cfg, sid)
    idx = index(src)
    words = re.sub(r"[^\w\s-]", " ", q or "").lower().split()
    rows = []
    for it in idx["items"]:
        if kind and it["kind"] != kind:
            continue
        hay = f"{it['name']} {it['summary']} {it['slug']}".lower()
        if words and not all(w in hay for w in words):
            continue
        rows.append({"kind": it["kind"], "slug": it["slug"], "name": it["name"], "summary": it["summary"],
                     "icon": it["icon"], "publisher": it["publisher"], "latest": it["version"],
                     "signed": "signature" in it, "source": sid, "version_count": 1, "downloads": 0})
    return {"items": rows, "source": {**src, "listed": idx["name"], "commit": idx["commit"],
                                      "dropped": idx["dropped"]}, "warning": WARNING}


def fetch(cfg: dict, sid: str, kind: str, slug: str, version: str = "") -> dict:
    """Download one listing from a source and check it here, in the shape `registryhub.fetch`
    returns, so the same install doors take it."""
    from . import appregistry
    src = get_source(cfg, sid)
    idx = index(src)
    it = next((x for x in idx["items"] if x["kind"] == kind and x["slug"] == slug), None)
    if not it:
        raise SourceError(f"{src['name']} doesn't list {kind}/{slug}", 404)
    if version and version != it["version"]:
        raise SourceError(f"{src['name']} lists only version {it['version']} of {kind}/{slug}")
    url = urljoin(idx["base"], it["file"])
    if not url.startswith(idx["base"]):
        raise SourceError("that listing's file is outside the registry")
    data = _get(url, hub.MAX_BYTES, src=src)
    digest = hashlib.sha256(data).hexdigest()
    if digest != it["sha256"]:
        raise SourceError("the file doesn't match the registry's own record of it; it wasn't installed")
    key_id, signed = "", False
    if it.get("public_key"):
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            pub = base64.b64decode(it["public_key"])
            Ed25519PublicKey.from_public_bytes(pub).verify(base64.b64decode(it["signature"]),
                                                           ("sha256:" + digest).encode())
        except (InvalidSignature, ValueError):
            raise SourceError("the publisher's signature doesn't match the file; it wasn't installed") from None
        key_id, signed = hub.key_id_of(pub), True
    try:
        text = data.decode()
        pkg = json.loads(text)
    except (UnicodeDecodeError, ValueError):
        raise SourceError("the file isn't a package") from None
    if not isinstance(pkg, dict) or pkg.get("format") != hub.KINDS[kind]:
        raise SourceError(f"the file isn't a {kind} package")
    pins = ((cfg.get("registry") or {}).get(hub.PINS_KEY)) or {}
    pin_status, pin_note = appregistry.tofu_check(pins, f"{kind}/{slug}", "src:" + sid, key_id)
    out = {"kind": kind, "slug": slug, "version": it["version"], "name": it["name"],
           "publisher": it["publisher"] or src["name"], "revoked": False, "key_id": key_id,
           "sha256": digest, "notes": it["notes"], "report": {}, "permissions": [],
           "pin_status": pin_status, "pin_note": pin_note, "package": pkg, "text": text,
           "local": hub.report(kind, text, pkg), "source": sid, "source_name": src["name"],
           "commit": idx["commit"], "signed": signed, "signed_words": "" if signed else UNSIGNED,
           "warning": WARNING}
    try:
        from . import licences
        out["licence"] = licences.of(pkg)
    except ImportError:                              # before licences.py
        pass
    return out


# ---------------------------------------------------------------------------
# Adding and removing (the caller saves cfg and writes the ledger row)
# ---------------------------------------------------------------------------

def add(cfg: dict, where: str, name: str = "", understood: bool = False, token: str = "",
        private: bool = False) -> dict:
    """Add a registry. `token` is its sign-in (put in the vault, sent only to its own host);
    `private` says it is on our own network (the caller has checked the person may say that)."""
    if not understood:
        raise SourceError("read what adding a registry means, and tick that you understand", 400,
                          extra={"warning": WARNING})
    src = parse_where(where)
    sid = source_id(src["where"])
    have = sources(cfg)
    if any(r["id"] == sid for r in have):
        raise SourceError("you've added that registry already", 409)
    if len(have) >= MAX_SOURCES:
        raise SourceError(f"you can add up to {MAX_SOURCES} registries; remove one first")
    src = {**src, "id": sid, "added_at": time.time()}
    if private:
        if src["type"] == "github":
            raise SourceError("a GitHub repository isn't on your own network; add its token instead")
        src["network"] = "private"
    token = (token or "").strip()
    if token:
        if len(token) > 4000 or any(c in token for c in "\r\n"):
            raise SourceError("that doesn't look like a token")
        from . import vault
        try:
            src["token"] = vault.put(f"registry.src.{sid}", token)
        except Exception as e:  # noqa: BLE001
            raise SourceError(f"the vault couldn't keep the token ({e})") from None
    try:
        idx = index(src, fresh=True)                 # refuses one that can't be read, before it's kept
    except SourceError:
        if src.get("token"):
            _forget_token(sid)
        raise
    src["name"] = _text(name, 60) or idx["name"] or src["where"]
    reg = cfg.setdefault("registry", {})
    reg[SOURCES_KEY] = have + [src]
    return {"ok": True, "source": src, "count": len(idx["items"]), "dropped": idx["dropped"],
            "commit": idx["commit"], "warning": WARNING}


def _forget_token(sid: str) -> None:
    from . import vault
    try:
        vault.forget(f"registry.src.{sid}")
    except Exception:  # noqa: BLE001
        pass


def remove(cfg: dict, sid: str) -> dict:
    src = get_source(cfg, sid)
    if src.get("token"):
        _forget_token(sid)
    reg = cfg.setdefault("registry", {})
    reg[SOURCES_KEY] = [r for r in sources(cfg) if r["id"] != sid]
    _CACHE.pop((_uid(), sid), None)
    return {"ok": True, "removed": src}


# ---------------------------------------------------------------------------
# Updates (appupdates.check asks this for pins that came from a source)
# ---------------------------------------------------------------------------

def latest(cfg: dict, sid: str, kind: str, slug: str, fresh: bool = False) -> dict | None:
    """The source's current listing of kind/slug, or None (the source or the listing is gone)."""
    try:
        src = get_source(cfg, sid)
        idx = index(src, fresh=fresh)
    except SourceError:
        return None
    return next((x for x in idx["items"] if x["kind"] == kind and x["slug"] == slug), None)


def build_index(folder, name: str, sign: bool = False) -> dict:
    """A `bento-registry.json` for the package files under `folder`, for someone making a registry
    of their own (`bento registry index`). Each file is read for its kind and name; `sign` signs
    each with this machine's registry key, as the Bento Registry does. Every file still has to
    pass the leak report: a credential refuses the whole index."""
    from pathlib import Path
    folder = Path(folder)
    kinds = {v: k for k, v in hub.KINDS.items()}
    items, skipped = [], []
    pub = ""
    if sign:
        _kid, pub = hub._ensure_key()
    for f in sorted(folder.rglob("*.json")):
        rel = f.relative_to(folder).as_posix()
        if rel == INDEX or not _FILE.fullmatch(rel):
            continue
        data = f.read_bytes()
        try:
            pkg = json.loads(data)
        except ValueError:
            skipped.append(f"{rel}: not JSON")
            continue
        kind = kinds.get((pkg or {}).get("format") if isinstance(pkg, dict) else "")
        if not kind:
            skipped.append(f"{rel}: not a Bento package")
            continue
        rep = hub.report(kind, data.decode(), pkg)
        if not rep["ok"]:
            raise SourceError(f"{rel} won't be listed: " + "; ".join(b["what"] for b in rep["blocking"]))
        nm = ((pkg.get("manifest") or {}).get("name") if kind == "app" else pkg.get("name")) or f.stem
        ver = str(pkg.get("version") or (pkg.get("manifest") or {}).get("version") or "1.0.0")
        m = re.search(r"-(\d+(?:\.\d+){0,2})\.json$", rel)
        if m:
            ver = m.group(1)
        man = pkg.get("manifest") or {}
        about = pkg.get("description") or man.get("description") or pkg.get("summary") or ""
        e = {"kind": kind, "slug": hub.slug_of(nm), "name": str(nm)[:80], "version": ver, "file": rel,
             "sha256": hashlib.sha256(data).hexdigest()}
        if about:
            e["summary"] = _text(about, 280)
        if pkg.get("notes"):
            e["notes"] = _text(pkg["notes"], 2000)
        if sign:
            e["public_key"], e["signature"] = pub, hub._sign(data)
        items.append(e)
    latest: dict = {}
    from .appupdates import vkey
    for e in items:                                 # one listing per thing: its newest file
        k = (e["kind"], e["slug"])
        if k not in latest or vkey(e["version"]) > vkey(latest[k]["version"]):
            latest[k] = e
    return {"index": {"format": FORMAT, "name": _text(name, 60) or folder.name, "items": list(latest.values())},
            "skipped": skipped}
