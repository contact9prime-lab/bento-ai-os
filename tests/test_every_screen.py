"""Every screen shows the thing it is about (design guidelines): an app's own picture, what is inside a file, a
theme as a small desktop, a project's page, who works on a mission. Asked for as "everything else is looking bland,
we need to step up the game", then "Fix everything"."""
import asyncio
import re
from pathlib import Path

from agentos import apppic, appservices, backup, jobs, memory, starters

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def _js(n):
    return (JS / n).read_text()


class Cdp:
    """The two commands a paused request can end in, written down."""
    def __init__(self):
        self.sent, self.fn = [], None

    def on(self, name, fn):
        self.fn = fn

    async def send(self, method, params=None, session=None, timeout=None):
        self.sent.append((method, params or {}))


def test_an_app_being_photographed_reads_and_never_acts(monkeypatch):
    """A picture is taken of the real app with its real data, with nobody asking for it. So nothing it does may leave
    the page: a POST is refused, a read goes through."""
    monkeypatch.setattr(appservices, "may_fetch", lambda url, base: True)
    cdp = Cdp()

    async def go():
        await appservices.open_app_page(cdp, "s", "<h1>x</h1>", "http://127.0.0.1:1", methods=apppic.LOOK)
        for i, m in enumerate(("GET", "POST", "PUT", "DELETE", "OPTIONS")):
            await cdp.fn({"requestId": m, "request": {"url": "http://127.0.0.1:1/api/apps/a/data", "method": m}}, "s")
    asyncio.run(go())
    how = {p["requestId"]: m for m, p in cdp.sent if "requestId" in p}
    assert how == {"GET": "Fetch.continueRequest", "OPTIONS": "Fetch.continueRequest", "POST": "Fetch.failRequest",
                   "PUT": "Fetch.failRequest", "DELETE": "Fetch.failRequest"}


def test_a_picture_belongs_to_one_version_of_an_app(tmp_path):
    a = apppic.keep(tmp_path, "abc", "<p>one</p>", b"1")
    b = apppic.keep(tmp_path, "abc", "<p>two</p>", b"2")
    other = apppic.keep(tmp_path, "abd", "<p>one</p>", b"3")
    assert not a.exists() and b.read_bytes() == b"2" and other.exists()
    assert apppic.path(tmp_path, "../../x", "<p>").parent == tmp_path / apppic.DIR      # an id never leaves the folder
    apppic.forget(tmp_path, "abc")
    assert not b.exists() and other.exists()
    assert apppic.DIR in backup.SKIP_NAMES, "they are taken again, so a backup and a standby don't carry them"


def test_the_starter_apps_follow_the_theme_and_ship_with_a_picture():
    """They were dark boxes with their colours written in, unreadable on the theme every new machine opens with."""
    for a in starters.APPS:
        style = "".join(re.findall(r"<style>(.*?)</style>", a["html"], re.S))
        assert "var(--" in style, a["id"]
        # World Clock draws each city's sky and brings the ink that reads on it, as a pair
        assert a["id"] == "worldclock" or not re.search(r"#[0-9a-fA-F]{6}", style), a["id"]
        assert (ROOT / f"agentos/ui/assets/apps/starter-{a['id']}.webp").is_file(), a["id"]


def test_missions_say_who_works_on_them(tmp_path):
    s = memory.Store(str(tmp_path / "a.db"))
    s.save_subagent({"name": "ivy", "soul": "Watches."})
    s.save_flow({"name": "watch", "description": "Watch the shelf", "mission": "Look.", "roster": [{"subagent": "ivy"}], "enabled": 0})
    row = next(j for j in jobs.installed(s, every=True, cfg={}) if j["name"] == "watch")
    assert row["people"] == ["ivy"]
    page = _js("14a-jobs.js")
    assert "function jobListHead(" in page and "kRooms(rooms)" in page and "kStat(s.enabled" not in page


def test_a_project_opens_on_what_was_made():
    page = _js("27e-projects.js")
    assert "kPeek({page:p.site_url})" in page and "function projStands(" in page
    assert 'r["site_url"] = f"/api/site/{_site_ticket(request, r[\'name\'])}/"' in (ROOT / "agentos/server.py").read_text()


def test_what_a_file_holds_is_shown_in_a_locked_frame():
    kit = _js("00l-kit.js")
    peek = kit[kit.index("function kPeek("):kit.index("function kPlayer(")]
    assert "setAttribute('sandbox','')" in peek and "allow-same-origin" not in peek
    files = _js("25e-files.js")
    assert "fileOpen(" in files and "openFile(" in files, "a file opens through the doors it always had"


def test_everything_the_folded_apps_did_is_still_reachable():
    """MCP Servers, Skills and Model Manager were apps. What each one managed has to be where it went."""
    mine, store, models, acts = _js("25f-store-mine.js"), _js("25d-store.js"), _js("11s-localmodels.js"), _js("16-mcp-telegram-logs.js")
    conn = _js("25h-connectors.js")
    for fn in ("mcpSignIn(", "connSignOut(", "connSwitch(", "mcpDel(", "mcpReadsPick(", "mcpClaudeLook", "mcpClaudeBring(", "ovGo('oversight:connections')", "docsCur=doc"):
        assert fn in mine + conn, fn
        name = re.match(r"mcp\w+", fn)
        assert not name or f"function {name[0]}(" in acts, fn
    assert "extensions:storeConnectors" in store and "mcpConnectCurated(e.registry_name)" in conn and "connYours(d)" in conn
    assert "/api/skills/" in mine and "method:'DELETE'" in mine and "skillSheet(" in store
    assert "/api/models/manage" in models and "/api/models/pull" in models and "method:'DELETE'" in models
    assert "localPullEvent(ev)" in _js("09-websocket.js") and "setTimeout(localModels,0)" in _js("11-settings.js")
