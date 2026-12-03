"""A stand-in Bento Registry on loopback (also used by the registry tools' live run, run.py): enough of Supabase's auth, REST and the two
functions for a throwaway Bento to sign in, publish, browse, download and look for updates.
Seeds a listing by another publisher ("bob") with two versions, signed with bob's own key."""
import base64
import hashlib
import json
import re
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from agentos import appregistry, registryhub as hub

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8485
BASE = f"http://127.0.0.1:{PORT}"
LISTINGS = {}     # (kind, slug) -> {id, name, summary, icon, publisher, versions: [..]}
MACHINES = {}
PROFILES = {}
FILES = {}

bob = Ed25519PrivateKey.generate()
bob_pub = bob.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
bob_kid = hub.key_id_of(bob_pub)
MACHINES[bob_kid] = {"key_id": bob_kid, "public_key": base64.b64encode(bob_pub).decode(), "revoked_at": None,
                     "handle": "bob"}


def vk(v):
    return tuple(int(x) for x in v.split("."))


def add_version(kind, slug, name, summary, icon, version, text, notes, report, key_id, sig, when):
    L = LISTINGS.setdefault((kind, slug), {"id": f"L-{kind}-{slug}", "kind": kind, "slug": slug, "name": name,
                                           "summary": summary, "icon": icon, "publisher": MACHINES[key_id]["handle"],
                                           "versions": [], "downloads": 0})
    L["name"], L["summary"] = name, summary or L["summary"]
    data = text.encode()
    path = f"{kind}/{slug}/{version}.json"
    FILES[path] = data
    L["versions"].append({"version": version, "notes": notes, "path": path, "sha256": hashlib.sha256(data).hexdigest(),
                          "key_id": key_id, "signature": sig, "report": report, "permissions": [],
                          "downloads": 0, "yanked": False, "created_at": when})


def bob_app(version, html, notes, needs_words, when):
    man = {"name": "Pomodoro Plus", "icon": "🍅", "description": "A focus timer with a log of your sessions.",
           "permissions": [], "author": {"kind": "hybrid"}}
    pkg = {"format": "agentos-app/1", "manifest": man, "html": html,
           "checksum": appregistry.package_checksum(man, html), "signature": None}
    text = hub.text_of(pkg)
    sig = base64.b64encode(bob.sign(("sha256:" + hashlib.sha256(text.encode()).hexdigest()).encode())).decode()
    add_version("app", "pomodoro-plus", "Pomodoro Plus", "A focus timer with a log of your sessions.", "🍅",
                version, text, notes, {"verdict": "pass", "needs_words": needs_words}, bob_kid, sig, when)


POMO = """<!doctype html><html><head><title>Pomodoro Plus</title><style>
body{font-family:system-ui;background:#101522;color:#e8ecf5;display:grid;place-items:center;height:100vh;margin:0}
.t{font-size:64px;font-weight:700}</style></head><body><div><div class="t" id="t">25:00</div>
<button onclick="go()">Start</button></div><script>
let s=1500,h=0;function go(){clearInterval(h);h=setInterval(()=>{s--;t.textContent=String(s/60|0).padStart(2,'0')+':'+String(s%60).padStart(2,'0')},1000)}
appData && appData().then(d=>{});
</script>@@</body></html>"""
bob_app("1.0.0", POMO.replace("@@", ""), "First version: a 25 minute timer.", ["keeps its own data on that machine"],
        "2026-10-02T09:00:00Z")
bob_app("1.1.0", POMO.replace("@@", "<p>Sessions you finished today are listed under the timer.</p>"),
        "- A list of the sessions you finished today\n- The timer keeps going when the window is hidden\n- Tells you on Telegram when a session ends",
        ["keeps its own data on that machine", "sends messages to Telegram"], "2026-11-10T09:00:00Z")

def bob_simple_app(slug, name, icon, summary, body, when):
    """One more app by bob: a page of its own, so the Studio's list has something to show."""
    html = f"<!doctype html><html><head><title>{name}</title></head><body>{body}</body></html>"
    man = {"name": name, "icon": icon, "description": summary, "permissions": [], "author": {"kind": "human"}}
    pkg = {"format": "agentos-app/1", "manifest": man, "html": html,
           "checksum": appregistry.package_checksum(man, html), "signature": None}
    text = hub.text_of(pkg)
    sig = base64.b64encode(bob.sign(("sha256:" + hashlib.sha256(text.encode()).hexdigest()).encode())).decode()
    add_version("app", slug, name, summary, icon, "1.0.0", text, "First version.",
                {"verdict": "pass", "needs_words": ["keeps its own data on that machine"]}, bob_kid, sig, when)


bob_simple_app("water-log", "Water Log", "💧", "Track how much water you drink each day, with a daily goal and reminders.",
               "<h1>Water Log</h1><p>0 of 8 glasses today</p>", "2026-11-01T09:00:00Z")
bob_simple_app("habit-streaks", "Habit Streaks", "🔥", "Tick off your habits each day and keep your streaks going.",
               "<h1>Habit Streaks</h1>", "2026-11-05T09:00:00Z")
bob_simple_app("news-brief", "News Brief", "📰", "The day's headlines from the feeds you pick, in one short list.",
               "<h1>News Brief</h1>", "2026-11-12T09:00:00Z")


def bob_pkg(kind, slug, name, summary, version, pkg, notes, when):
    text = hub.text_of(pkg)
    sig = base64.b64encode(bob.sign(("sha256:" + hashlib.sha256(text.encode()).hexdigest()).encode())).decode()
    add_version(kind, slug, name, summary, "", version, text, notes, {"verdict": "pass"}, bob_kid, sig, when)


SK1 = "# Tables from PDFs\n\nRead every table in the PDF and give it back as CSV."
bob_pkg("skill", "pdf-tables", "PDF tables", "Pull the tables out of a PDF as CSV.", "1.0.0",
        {"format": "bento-skill/1", "name": "PDF tables", "description": "Tables from PDFs as CSV", "content": SK1},
        "First version.", "2026-10-05T09:00:00Z")
bob_pkg("skill", "pdf-tables", "PDF tables", "Pull the tables out of a PDF as CSV.", "1.1.0",
        {"format": "bento-skill/1", "name": "PDF tables", "description": "Tables from PDFs as CSV",
         "licence": {"id": "CC-BY-4.0", "name": "Creative Commons Attribution 4.0"},
         "content": SK1 + "\n\nKeep merged header cells: repeat the header over each column it spans.\nSay which page each table came from."},
        "- Merged header cells are kept\n- Each table says which page it came from", "2026-11-21T09:00:00Z")
TOOL = {"transport": "stdio", "command": "uvx", "args": ["weather-mcp==0.3.0"], "env_template": ["WEATHER_KEY"]}
bob_pkg("tool", "weather", "Weather", "Forecasts for any city.", "1.0.0",
        {"format": "bento-tool/1", "name": "weather", "mcp": TOOL}, "First version.", "2026-10-07T09:00:00Z")
bob_pkg("tool", "weather", "Weather", "Forecasts for any city.", "1.2.0",
        {"format": "bento-tool/1", "name": "weather", "mcp": {**TOOL, "args": ["weather-mcp==0.5.1"],
                                                              "env_template": ["WEATHER_KEY", "UNITS"]}},
        "- Hourly forecasts\n- Choose metric or imperial units", "2026-11-25T09:00:00Z")

if len(sys.argv) > 2:
    bob_app("1.2.0", POMO.replace("@@", "<p>Sessions you finished today are listed under the timer.</p><p>Weekly totals.</p>"),
            "- A weekly total under the list\n- Long breaks every fourth session",
            ["keeps its own data on that machine", "sends messages to Telegram"], "2026-11-28T09:00:00Z")


def catalog_rows():
    out = []
    for (kind, slug), L in LISTINGS.items():
        live = [v for v in L["versions"] if not v["yanked"]]
        latest = max(live, key=lambda v: vk(v["version"])) if live else None
        out.append({"id": L["id"], "kind": kind, "slug": slug, "name": L["name"], "summary": L["summary"],
                    "icon": L["icon"], "icon_url": None, "downloads": L["downloads"], "publisher": L["publisher"],
                    "latest": latest["version"] if latest else None, "verdict": (latest or {}).get("report", {}).get("verdict"),
                    "version_count": len(live), "updated_at": (latest or {}).get("created_at")})
    return out


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        sys.stderr.write("standin: " + (a[0] % a[1:]) + "\n")

    def _send(self, code, obj=None, raw=None, ctype="application/json"):
        body = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"null") if n else None

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        one = {k: v[0] for k, v in q.items()}
        p = u.path
        if p.startswith("/storage/v1/object/public/packages/"):
            f = FILES.get(p.split("/packages/", 1)[1])
            return self._send(200 if f else 404, raw=f or b"{}")
        if p == "/rest/v1/catalog":
            rows = catalog_rows()
            if "kind" in one:
                rows = [r for r in rows if r["kind"] == one["kind"][3:]]
            if "slug" in one and one["slug"].startswith("in.("):
                want = one["slug"][4:-1].split(",")
                rows = [r for r in rows if r["slug"] in want]
            if "publisher" in one:
                rows = [r for r in rows if r["publisher"] == one["publisher"][3:]]
            if "or" in one:
                # every word the filter names, as PostgREST's or=(…ilike.*w*…) matches any of them
                ws = {w.lower() for w in re.findall(r"\*(.+?)\*", one["or"])}
                rows = [r for r in rows if any(w in (r["name"] + r["summary"] + r["slug"]).lower() for w in ws)]
            return self._send(200, rows)
        if p == "/rest/v1/listings":
            kind, slug = one.get("kind", "")[3:], one.get("slug", "")[3:]
            L = LISTINGS.get((kind, slug))
            return self._send(200, [{"id": L["id"]}] if L else [])
        if p == "/rest/v1/versions":
            lid = one.get("listing_id", "")[3:]
            L = next((x for x in LISTINGS.values() if x["id"] == lid), None)
            vs = sorted((L or {}).get("versions", []), key=lambda v: v["created_at"], reverse=True)
            return self._send(200, vs)
        if p == "/rest/v1/profiles":
            uid = one.get("id", "")[3:]
            return self._send(200, [PROFILES[uid]] if uid in PROFILES else [])
        if p == "/rest/v1/machines":
            kid = one.get("key_id", "")[3:]
            m = MACHINES.get(kid)
            return self._send(200, [{"key_id": kid, "revoked_at": None}] if m else [])
        if p == "/functions/v1/download":
            L = LISTINGS.get((one.get("kind"), one.get("slug")))
            if not L:
                return self._send(404, {"ok": False, "error": "nothing called that in the registry"})
            live = sorted([v for v in L["versions"] if not v["yanked"]], key=lambda v: vk(v["version"]), reverse=True)
            v = next((x for x in live if x["version"] == one.get("version")), None) if one.get("version") else live[0]
            m = MACHINES[v["key_id"]]
            L["downloads"] += 1
            return self._send(200, {"ok": True, "kind": L["kind"], "slug": L["slug"], "name": L["name"],
                                    "version": v["version"], "url": BASE + "/storage/v1/object/public/packages/" + v["path"],
                                    "sha256": v["sha256"], "key_id": v["key_id"], "signature": v["signature"],
                                    "publisher_key": m["public_key"], "publisher": m["handle"], "revoked": False,
                                    "report": v["report"], "permissions": [], "notes": v["notes"]})
        return self._send(404, {"error": "not here: " + p})

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        b = self._body() or {}
        p = u.path
        if p == "/auth/v1/otp":
            return self._send(200, {})
        if p in ("/auth/v1/verify", "/auth/v1/token"):
            return self._send(200, {"access_token": "acc", "refresh_token": "ref", "expires_in": 3600,
                                    "user": {"id": "11111111-2222-3333-4444-555555555555"}})
        if p == "/auth/v1/logout":
            return self._send(200, {})
        if p == "/rest/v1/profiles":
            PROFILES[b["id"]] = {"handle": b["handle"]}
            return self._send(201, raw=b"")
        if p == "/rest/v1/machines":
            MACHINES[b["key_id"]] = {"key_id": b["key_id"], "public_key": b["public_key"], "revoked_at": None,
                                     "handle": next(iter(PROFILES.values()), {}).get("handle", "ada")}
            return self._send(201, raw=b"")
        if p == "/functions/v1/publish":
            m = MACHINES[b["key_id"]]
            data = b["package"].encode()
            Ed25519PublicKey.from_public_bytes(base64.b64decode(m["public_key"])).verify(
                base64.b64decode(b["signature"]), ("sha256:" + hashlib.sha256(data).hexdigest()).encode())
            L = LISTINGS.get((b["kind"], b["slug"]))
            if L and L["publisher"] != m["handle"]:       # as the real publish function refuses it
                return self._send(409, {"ok": False, "error": f"{b['kind']}/{b['slug']} belongs to another publisher; choose another name"})
            if L and any(vk(v["version"]) >= vk(b["version"]) for v in L["versions"]):
                return self._send(409, {"ok": False, "error": f"version {b['version']} isn't newer than what's published"})
            add_version(b["kind"], b["slug"], b.get("name") or b["slug"], b.get("summary") or "", b.get("icon") or "",
                        b["version"], b["package"], b.get("notes") or "", b.get("report") or {}, b["key_id"],
                        b["signature"], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            return self._send(200, {"ok": True, "kind": b["kind"], "slug": b["slug"], "version": b["version"],
                                    "publisher": m["handle"], "page": "x"})
        return self._send(404, {"error": "not here: " + p})

    def do_PATCH(self):
        b = self._body() or {}
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/rest/v1/profiles":
            uid = urllib.parse.parse_qs(u.query)["id"][0][3:]
            PROFILES[uid] = {"handle": b["handle"]}
        return self._send(204, raw=b"")


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
