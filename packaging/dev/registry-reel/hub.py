"""A stand-in Bento Registry on this machine, for the registry reel and walk-throughs.

    .venv/bin/python packaging/dev/registry-reel/hub.py PORT

Answers the same paths the real registry does (registryhub.py's `_call` and `_fetch_bytes`):
the catalogue, listings and versions, the download function and the package storage, a
sign-in by code, profiles, machines and the publish function. Point a Bento at it with
AGENTOS_REGISTRY_BASE=http://127.0.0.1:PORT.

What it lists is real: the five sample apps from registry/apps, a few of Bento's own kit
skills (company.KIT_SKILLS), Bento's default soul and two official MCP servers' shapes from
mcp_catalog, all signed here with a "bentoboxos" key made for this run. Downloads start at
zero. Publishing checks the signature against the machine's registered key, as the real
function does, and lists the new version under the publisher's own name.

Memory only: nothing is written, and it never reaches the network.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat  # noqa: E402

from agentos import company, config, mcp_catalog, registryhub as hub, sampleapps  # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9471
BASE = f"http://127.0.0.1:{PORT}"
LOCK = threading.Lock()

LISTINGS: dict[tuple[str, str], dict] = {}     # (kind, slug) -> listing with its versions
FILES: dict[str, bytes] = {}                   # storage path -> bytes
MACHINES: dict[str, dict] = {}                 # key_id -> {owner, public_key, revoked_at}
PROFILES: dict[str, str] = {}                  # user id -> handle
USERS: dict[str, str] = {}                     # email -> user id


def _key_id(pub: bytes) -> str:
    return hub.key_id_of(pub)


def _store(kind, slug, version, data: bytes, *, key_id, signature, publisher, name, summary, icon="",
           notes="", permissions=None, report=None):
    path = f"/storage/v1/object/public/packages/{kind}/{slug}/{version}.json"
    FILES[path] = data
    ls = LISTINGS.setdefault((kind, slug), {
        "id": hashlib.sha1(f"{kind}/{slug}".encode()).hexdigest()[:12], "kind": kind, "slug": slug,
        "name": name, "summary": summary, "icon": icon, "publisher": publisher, "downloads": 0,
        "versions": []})
    ls.update(name=name, summary=summary or ls["summary"], updated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ"))
    ls["versions"].insert(0, {
        "version": version, "url": BASE + path, "sha256": hashlib.sha256(data).hexdigest(),
        "key_id": key_id, "signature": signature, "notes": notes, "downloads": 0,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"), "yanked": False,
        "permissions": permissions or [], "report": report or {"verdict": "pass"}})


def seed():
    """Bento's own listings, signed with a key made for this run and published as bentoboxos."""
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    kid = _key_id(pub)
    MACHINES[kid] = {"owner": "bentoboxos", "public_key": base64.b64encode(pub).decode(), "revoked_at": None}

    def put(kind, slug, pkg, name, summary, icon="", permissions=None):
        data = hub.text_of(pkg).encode()
        sig = base64.b64encode(priv.sign(("sha256:" + hashlib.sha256(data).hexdigest()).encode())).decode()
        _store(kind, slug, "1.0.0", data, key_id=kid, signature=sig, publisher=hub.OFFICIAL, name=name,
               summary=summary, icon=icon, permissions=permissions,
               report={"verdict": "pass", "warnings": 0, "checked_by": "bento"})

    icons = {"focus-sessions": "⏱", "habit-tracker": "✅", "kanban-board": "🗂", "meeting-notes": "📝",
             "daily-planner": "📅"}
    for a in sampleapps.APPS:
        pkg = json.loads(sampleapps.path_of(a["slug"]).read_text())
        put("app", a["slug"], pkg, a["name"], a["summary"], icons.get(a["slug"], ""),
            [f"{p['action']} {p['resource']}" for p in a["permissions"]])
    for key in ("weekly-summary", "meeting-notes", "first-email", "invoice-check", "code-review", "contract-review"):
        s = company.KIT_SKILLS[key]
        put("skill", key, {"format": hub.KINDS["skill"], "name": s["name"], "description": s["description"],
                           "content": s["content"]}, s["name"].replace("-", " ").capitalize(), s["description"])
    put("soul", "bento-default", {"format": hub.KINDS["soul"], "name": "bento-default", "content": config.DEFAULT_SOUL},
        "Bento's own soul", "The soul every new Bento starts with: who it is, how it works, and when it asks you")
    # a whole company (companypack.py): its departments, people, look, and a licence for each person
    from agentos import companypack, tools as _tools
    plan = company.template_plan(["sales", "marketing", "finance"], "Sunrise Bakery",
                                 "A neighbourhood bakery that takes orders online")
    plan["company"]["objective"] = "Double weekday pre-orders by spring"
    plan["work"] = {"missions": [
        {"title": "Weekly orders review", "department": "Sales", "every": "weekly", "at": "08:30", "day": "monday",
         "what": "Read last week's orders, list the regulars who stopped ordering and draft a note to each."},
        {"title": "Weekend specials post", "department": "Marketing", "every": "weekly", "at": "16:00", "day": "thursday",
         "what": "Draft the weekend specials post and a photo brief for it."}], "tasks": [
        {"department": "Finance", "text": "List what flour, butter and boxes cost us each month"}]}
    plan, _ = company.normalize(plan, [t["name"] for t in _tools.TOOL_SCHEMAS])
    pkg = companypack.from_plan(plan, {"style": "cozy", "look": "island", "pet": "cat",
                                       "island": {"setting": "canals", "trees": "lots"},
                                       "decor": ["plants", "coffee", "bookshelf"]})
    heads = {d["name"]: d["people"][0]["name"] for d in pkg["departments"]}
    pkg = companypack.with_licences(pkg, "MIT", {heads["Marketing"]: "CC-BY-4.0", heads["Finance"]: "CC-BY-NC-4.0"})
    put("company", "sunrise-bakery", pkg, "Sunrise Bakery",
        "A bakery run by ten agents in sales, marketing and finance, with its cosy canal-town office")
    # a scene (scenepack.py): one World, as data. The canal town on a snowy night, lit in blue.
    from agentos import licences, scenepack, world as worldmod
    base = next(w for w in worldmod.BUILTIN if w["kit"] == "canal")
    d, _ = worldmod.validate({**{k: base[k] for k in scenepack.FIELDS}, "name": "Snow Lanterns",
                              "blurb": "The canal town on a snowy night, lit in blue.",
                              "scene": {"time": "night", "weather": "snow", "sky": "violet", "water": "ink",
                                        "accent": "blue", "props": ["houses", "bridge", "lanterns", "trees"]}})
    put("scene", "snow-lanterns", {"format": hub.KINDS["scene"], "name": d["name"], "description": d["blurb"],
                                   "world": {k: d[k] for k in scenepack.FIELDS}, "licence": licences.stamp("MIT")},
        "Snow Lanterns", "A canal town on a snowy night with blue lanterns, for the World scene")
    # a town and a look (townkit.py)
    from agentos import townkit
    base = townkit.starters()["rosewall"]
    put("town", "rose-garden", {**base, "name": "Rose Garden", "description": base["blurb"], "licence": licences.stamp("MIT")},
        "Rose Garden", "A walled town of pink stone, for the Town")
    put("town", "mint-harbour", {"format": hub.KINDS["town"], "name": "Mint Harbour", "blurb": "Mint roofs and a lighthouse.",
                                 "description": "Mint roofs and a lighthouse.", "town": {},
                                 "place": {"setting": "islands", "trees": "some", "train": False,
                                           "look": {"house": "cottage", "mark": "lighthouse", "roof": "#4fb79a", "wall": "#fbf6ea"}},
                                 "licence": licences.stamp("MIT")},
        "Mint Harbour", "A look for your town: mint roofs and a lighthouse")
    # a look for reels (reelstyle.py), with the lines of one to start from
    from agentos import reel, reelstyle
    st, _ = reelstyle.clean({"name": "Seaside Postcard", "line": "Sunny, a little faded, with a white border.", "base": "scrap", "accent": "#e4581b", "ground": "#fbeed3", "faces": {"key": "hand"},
                             "cuts": ["up", "iris", "whip"], "grade": "fade", "frame": "white", "motion": "lively", "track": "acoustic"})
    ex, _ = reel.clean({"title": "Three things to pack", "look": "scrap", "shots": [{"say": "You always forget one thing.", "key": "one thing", "thing": "suitcase"},
                        {"say": "It is never the big stuff.", "key": "big stuff", "things": ["hat", "camera"]}, {"say": "Pack these three first.", "key": "these three", "list": ["A hat", "A book", "A charger"]}]})
    put("reel", "seaside-postcard", {"format": hub.KINDS["reel"], "name": st["name"], "description": st["line"], "style": {k: v for k, v in st.items() if v not in ("", None, {}, [])},
                                     "example": {k: ex[k] for k in ("title", "tag", "source", "shots")}, "licence": licences.stamp("MIT")},
        "Seaside Postcard", "A sunny, faded look for reels with a white border")
    for e in mcp_catalog.CATALOG:
        if e["key"] in ("notion", "linear"):
            conf = {"transport": "http", "url": e["remote_url"]}
            put("tool", e["key"], {"format": hub.KINDS["tool"], "name": e["key"], "mcp": {"name": e["key"], **conf}},
                e["title"], e["description"] + " Its own sign-in, through the vendor's official server.")


def _q(path):
    u = urllib.parse.urlsplit(path)
    return u.path, dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))


def _eq(v):
    return v[3:] if v and v.startswith("eq.") else v


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200, raw: bytes | None = None, ctype="application/json"):
        body = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, msg, code=400):
        self._send({"message": msg}, code)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"null") if n else None

    def _user(self):
        tok = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        return tok.removeprefix("acc-") if tok.startswith("acc-") else ""

    def do_GET(self):
        path, q = _q(self.path)
        with LOCK:
            if path.startswith("/storage/v1/object/public/packages/"):
                data = FILES.get(path)
                return self._send(None, 200, data, "application/json") if data else self._err("not found", 404)
            if path == "/rest/v1/catalog":
                rows = []
                kind = _eq(q.get("kind", ""))
                words = ""
                if q.get("or"):
                    words = q["or"].split("ilike.*", 1)[1].split("*", 1)[0].lower()
                # slug=eq.x (whose address is it) and slug=in.(a,b) (is there a newer version)
                want = q.get("slug", "")
                slugs = ({want[3:]} if want.startswith("eq.") else
                         set(want[4:-1].split(",")) if want.startswith("in.(") else None)
                for ls in LISTINGS.values():
                    if kind and ls["kind"] != kind:
                        continue
                    if slugs is not None and ls["slug"] not in slugs:
                        continue
                    if words and words not in (ls["name"] + " " + ls["summary"] + " " + ls["slug"]).lower():
                        continue
                    rows.append({k: ls[k] for k in ("kind", "slug", "name", "summary", "icon", "downloads",
                                                     "publisher", "updated_at")}
                                | {"latest": ls["versions"][0]["version"], "verdict": "pass",
                                   "version_count": len(ls["versions"])})
                order = {"app": 0, "company": 1, "scene": 2, "town": 2, "reel": 2, "skill": 3, "tool": 4, "soul": 5, "agent": 6}
                rows.sort(key=lambda r: (-r["downloads"], order.get(r["kind"], 9)))
                return self._send(rows[: int(q.get("limit") or 50)])
            if path == "/rest/v1/listings":
                ls = LISTINGS.get((_eq(q.get("kind")), _eq(q.get("slug"))))
                return self._send([{"id": ls["id"]}] if ls else [])
            if path == "/rest/v1/versions":
                lid = _eq(q.get("listing_id"))
                ls = next((x for x in LISTINGS.values() if x["id"] == lid), None)
                keep = ("version", "notes", "downloads", "created_at", "yanked", "permissions", "report")
                return self._send([{k: v[k] for k in keep} for v in (ls or {}).get("versions", [])])
            if path == "/functions/v1/download":
                ls = LISTINGS.get((q.get("kind"), q.get("slug")))
                if not ls:
                    return self._err("there is no such listing", 404)
                v = next((x for x in ls["versions"] if x["version"] == q.get("version")), None) \
                    if q.get("version") else ls["versions"][0]
                if not v:
                    return self._err("there is no such version", 404)
                m = MACHINES[v["key_id"]]
                ls["downloads"] += 1
                v["downloads"] += 1
                return self._send({"url": v["url"], "sha256": v["sha256"], "key_id": v["key_id"],
                                   "signature": v["signature"], "publisher_key": m["public_key"],
                                   "publisher": ls["publisher"], "version": v["version"], "name": ls["name"],
                                   "revoked": bool(m.get("revoked_at")), "notes": v["notes"],
                                   "report": v["report"], "permissions": v["permissions"]})
            if path == "/rest/v1/profiles":
                uid = _eq(q.get("id", ""))
                return self._send([{"handle": PROFILES[uid]}] if uid in PROFILES else [])
            if path == "/rest/v1/machines":
                kid = _eq(q.get("key_id", ""))
                m = MACHINES.get(kid)
                return self._send([{"key_id": kid, "revoked_at": m["revoked_at"]}] if m else [])
        return self._err("unknown path " + path, 404)

    def do_PATCH(self):
        path, q = _q(self.path)
        body = self._body() or {}
        with LOCK:
            if path == "/rest/v1/profiles":
                uid = _eq(q.get("id", ""))
                if body.get("handle") in hub.RESERVED:
                    return self._err(f"the publisher name {body['handle']} is kept for Bento")
                PROFILES[uid] = body["handle"]
                return self._send(None, 204, b"")
            if path == "/rest/v1/machines":
                m = MACHINES.get(_eq(q.get("key_id", "")))
                if m:
                    m["revoked_at"] = body.get("revoked_at")
                return self._send(None, 204, b"")
        return self._err("unknown path " + path, 404)

    def do_POST(self):
        path, q = _q(self.path)
        body = self._body() or {}
        with LOCK:
            if path == "/auth/v1/otp":
                USERS.setdefault(body["email"], "u-" + hashlib.sha1(body["email"].encode()).hexdigest()[:10])
                return self._send({})
            if path in ("/auth/v1/verify", "/auth/v1/token"):
                uid = USERS.get(body.get("email", "")) or (body.get("refresh_token") or "").removeprefix("ref-")
                if not uid:
                    return self._err("sign in again", 401)
                return self._send({"access_token": "acc-" + uid, "refresh_token": "ref-" + uid,
                                   "expires_in": 3600, "user": {"id": uid}})
            if path == "/auth/v1/logout":
                return self._send({})
            if path == "/rest/v1/profiles":
                if body.get("handle") in hub.RESERVED:
                    return self._err(f"the publisher name {body['handle']} is kept for Bento")
                if body.get("handle") in PROFILES.values():
                    return self._err("duplicate key", 409)
                PROFILES[body["id"]] = body["handle"]
                return self._send(None, 201, b"")
            if path == "/rest/v1/machines":
                MACHINES[body["key_id"]] = {"owner": body.get("owner"), "public_key": body["public_key"],
                                            "revoked_at": None}
                return self._send(None, 201, b"")
            if path == "/functions/v1/publish":
                uid = self._user()
                handle = PROFILES.get(uid)
                m = MACHINES.get(body.get("key_id", ""))
                if not uid or not handle:
                    return self._send({"error": "sign in and choose a publisher name first"}, 401)
                if not m or m["owner"] != uid or m["revoked_at"]:
                    return self._send({"error": "this machine can't publish for you"}, 403)
                data = body["package"].encode()
                try:
                    Ed25519PublicKey.from_public_bytes(base64.b64decode(m["public_key"])).verify(
                        base64.b64decode(body["signature"]),
                        ("sha256:" + hashlib.sha256(data).hexdigest()).encode())
                except Exception:                                     # noqa: BLE001
                    return self._send({"error": "the signature doesn't match the file"}, 400)
                ls = LISTINGS.get((body["kind"], body["slug"]))
                if ls and ls["publisher"] != handle:
                    return self._send({"error": "that name belongs to another publisher"}, 409)
                _store(body["kind"], body["slug"], body["version"], data, key_id=body["key_id"],
                       signature=body["signature"], publisher=handle, name=body.get("name") or body["slug"],
                       summary=body.get("summary") or "", icon=body.get("icon") or "",
                       notes=body.get("notes") or "", permissions=body.get("permissions") or [],
                       report=body.get("report") or {})
                return self._send({"ok": True, "kind": body["kind"], "slug": body["slug"],
                                   "version": body["version"], "publisher": handle,
                                   "page": f"https://bentoboxos.com/registry/{body['kind']}/{body['slug']}"})
        return self._err("unknown path " + path, 404)


if __name__ == "__main__":
    seed()
    print(f"stand-in registry on {BASE}: {len(LISTINGS)} listings", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
