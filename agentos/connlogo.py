"""The picture a connector is known by: the service's own icon, taken from the service's own site.

Asked for as "the connectors look very simple, it needs to look professional with their logos". Nothing of anybody's brand is
shipped with Bento: half of these services are in no open icon set, and the other half carry terms of their own. So the machine
asks the service's site for the icon it shows on a phone's home screen, keeps it, and draws it only beside that service. Until it
is here, or when a site has none, the page draws a lettered tile.

Which site is asked is worked out HERE, from the catalogue or from the server's own address, never from what a page sends. Bytes
from outside are read as a picture or not at all, and an SVG that could do anything is refused."""

from __future__ import annotations

import asyncio
import json
import os
import re
import struct
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

FOLDER = "connector-logos"            # in the machine's home, never backed up (backup.SKIP_TOP)
KEEP_S, AGAIN_S = 30 * 86400, 6 * 3600
PAGE_CAP, ICON_CAP, ASK_S, LEAST = 1_500_000, 400_000, 8.0, 48
KINDS = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "ico": "image/x-icon", "svg": "image/svg+xml"}

#: the site of a connector whose own address isn't one: a program, or a catalogue entry whose page is on GitHub
SITES = {
    "zerodha-kite": "zerodha.com", "runway": "runwayml.com", "playwright": "playwright.dev", "duckduckgo": "duckduckgo.com", "brave-search": "brave.com", "tavily": "tavily.com",
    "exa": "exa.ai", "perplexity": "perplexity.ai", "firecrawl": "firecrawl.dev", "context7": "context7.com", "deepwiki": "deepwiki.com", "microsoft-learn": "learn.microsoft.com",
    "huggingface": "huggingface.co", "github": "github.com", "postgres": "postgresql.org", "mongodb": "mongodb.com", "supabase": "supabase.com", "sentry": "sentry.io",
    "kubernetes": "kubernetes.io", "aws-docs": "aws.amazon.com", "cloudflare-docs": "cloudflare.com", "vercel": "vercel.com", "notion": "notion.com", "linear": "linear.app",
    "atlassian": "atlassian.com", "slack": "slack.com", "airtable": "airtable.com", "stripe": "stripe.com", "figma": "figma.com", "google-maps": "maps.google.com", "zapier": "zapier.com",
    "elevenlabs": "elevenlabs.io", "sqlite": "sqlite.org", "git": "git-scm.com",
}
_SECOND = {"co", "com", "org", "net", "gov", "ac", "edu"}
_LOCKS: dict[str, asyncio.Lock] = {}
_BUSY = None


def site_of(key: str, conf: dict | None = None) -> str:
    """The site whose icon stands for this connector, or ''. A private address (its host can carry a token) says nothing."""
    from . import mcp_catalog
    conf = conf or {}
    c = next((e for e in mcp_catalog.CATALOG if e["key"] == key or conf.get("url") == e["remote_url"]), None)
    if c:
        return SITES.get(c["key"]) or _site(urlsplit(c["remote_url"]).hostname or "")
    if key in SITES:
        return SITES[key]
    url = str(conf.get("url") or "")
    if not url.startswith("https://"):
        return ""
    return _site(urlsplit(url).hostname or "")


def catalogue() -> set[str]:
    """The sites of everything Bento offers, to everybody."""
    from . import mcp_catalog
    return set(SITES.values()) | {_site(urlsplit(e["remote_url"]).hostname or "") for e in mcp_catalog.CATALOG if e["key"] not in SITES}


def _site(host: str) -> str:
    """`mcp.eu.example.co.uk` is example.co.uk: the name somebody bought, where its own page is."""
    p = host.lower().strip(".").split(".")
    if len(p) < 2 or not re.fullmatch(r"[a-z0-9.-]+", host.lower()) or p[-1].isdigit():
        return ""
    return ".".join(p[-(3 if len(p) > 2 and p[-2] in _SECOND and len(p[-1]) == 2 else 2):])


class _Icons(HTMLParser):
    """Every icon a page names: (how good it is for a tile, address)."""

    def __init__(self):
        super().__init__()
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        rel = a.get("rel", "").lower().split()
        if tag != "link" or not a.get("href") or a["href"].startswith("data:"):
            return
        size = max([int(x) for x in re.findall(r"(\d+)x\d+", a.get("sizes", ""))] or [0])
        if "apple-touch-icon" in rel or "apple-touch-icon-precomposed" in rel:
            self.found.append((1000 + min(size or 180, 512), a["href"]))
        elif "icon" in rel:
            svg = "svg" in a.get("type", "") or urlsplit(a["href"]).path.endswith(".svg")
            self.found.append((600 if svg else min(size, 512), a["href"]))


def picture(raw: bytes) -> str:
    """What these bytes are (a key of KINDS), or '' when they aren't a picture big enough to be shown."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) > 24:
        w, h = struct.unpack(">II", raw[16:24])
        return "png" if LEAST <= min(w, h) and max(w, h) <= 4096 else ""
    if raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if raw[:4] == b"\0\0\1\0" and len(raw) >= 22:
        n = min(struct.unpack("<H", raw[4:6])[0], 40)
        return "ico" if any((raw[6 + 16 * i] or 256) >= LEAST for i in range(n) if 22 + 16 * i <= len(raw)) else ""
    head = raw[:400].lstrip(b"\xef\xbb\xbf \r\n\t")
    if head[:5] in (b"<?xml", b"<svg ", b"<!DOC") or head[:4] == b"<!--":
        t = raw.decode("utf-8", "replace")
        if "<svg" in t and not re.search(r"<\s*(script|foreignObject|iframe|image|use\s[^>]*href\s*=\s*[\"'](?!#))|\son\w+\s*=|<!ENTITY|javascript:|@import|url\(\s*[\"']?(?!#)", t, re.I):
            return "svg"
    return ""


async def _ask(site: str, public: bool = False) -> tuple[str, bytes]:
    """(kind, bytes) from the site itself; ('', b'') when it has nothing to show."""
    from . import mcp_client, netguard
    stand = os.environ.get("AGENTOS_LOGO_BASE", "").rstrip("/")       # a test's own server, with a folder per site
    base = f"{stand}/{site}/" if stand else f"https://{site}/"
    async with netguard.client(timeout=ASK_S, follow_redirects=True, local_ok=bool(stand) or mcp_client._local_ok(), headers={"User-Agent": "Mozilla/5.0 (compatible; connector icon)", "Accept": "*/*"}) as c:
        p, at = _Icons(), base
        try:
            got = await netguard.get_capped(c, base, PAGE_CAP)
            if got.status_code == 200:
                at = str(got.url or base)
                p.feed(got.text[:PAGE_CAP])
        except Exception:                                             # noqa: BLE001
            pass                                                      # a page that won't open may still have the usual files
        tries = [urljoin(at, h) for _g, h in sorted(p.found, key=lambda x: -x[0])[:4]]
        # some sites answer only a person's browser. For the catalogue, which is the same list for everybody, the search
        # engine that keeps sites' icons is asked last. Never for one you added: that would say what you use
        last = [f"https://icons.duckduckgo.com/ip3/{site}.ico"] if public and not stand else []
        for u in [*tries, base + "apple-touch-icon.png", base + "favicon.ico", *last]:
            if not u.startswith(stand or "https://"):
                continue
            try:
                got = await netguard.get_capped(c, u, ICON_CAP)
            except Exception:                                         # noqa: BLE001
                continue
            if got.status_code == 200 and (kind := picture(got.content)):
                return kind, got.content
    return "", b""


def _folder(home: Path) -> Path:
    d = Path(home) / FOLDER
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


def kept(home: Path, site: str) -> tuple[Path | None, bool]:
    """(the icon kept for this site or None, whether that is still a good answer)."""
    d, name = Path(home) / FOLDER, re.sub(r"[^a-z0-9.-]", "", site)
    try:
        m = json.loads((d / f"{name}.json").read_text())
    except (OSError, ValueError):
        return None, False
    f = d / f"{name}.{m.get('kind')}" if m.get("kind") in KINDS else None
    ok = bool(f and f.is_file() and not f.is_symlink())
    return (f if ok else None), 0 <= time.time() - float(m.get("at") or 0) < (KEEP_S if ok else AGAIN_S)


async def get(home: Path, site: str) -> Path | None:
    """The icon for a site: the kept one, else asked for once (four sites at a time). None says draw the tile."""
    global _BUSY
    if not site:
        return None
    f, fresh = kept(home, site)
    if fresh:
        return f
    lock = _LOCKS.setdefault(site, asyncio.Lock())
    async with lock:
        f, fresh = kept(home, site)
        if fresh:
            return f
        if _BUSY is None or _BUSY[0] is not asyncio.get_running_loop():
            _BUSY = (asyncio.get_running_loop(), asyncio.Semaphore(4))
        async with _BUSY[1]:
            try:
                kind, raw = await asyncio.wait_for(_ask(site, site in catalogue()), ASK_S * 3)
            except Exception:                                         # noqa: BLE001
                kind, raw = "", b""
        return await asyncio.to_thread(_keep, home, site, kind, raw, f)


def _keep(home: Path, site: str, kind: str, raw: bytes, old: Path | None) -> Path | None:
    d, name = _folder(home), re.sub(r"[^a-z0-9.-]", "", site)
    if not kind and old:                                              # it didn't answer today: the one we have is still theirs
        kind, raw = old.suffix[1:], b""
    if raw:
        t = d / f".{name}.{os.getpid()}"
        t.write_bytes(raw)
        os.replace(t, d / f"{name}.{kind}")
    t = d / f".{name}.json.{os.getpid()}"
    t.write_text(json.dumps({"kind": kind, "at": time.time(), "site": site}))
    os.replace(t, d / f"{name}.json")
    return d / f"{name}.{kind}" if kind else None
