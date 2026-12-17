"""The theme is each account's, not the browser's.

Reported as "if I change the theme of the user it changes for all the users": the theme lived in
the browser under one key, so every account signed in there got the last pick. It is kept with the
account now (`cfg.desktop.theme`, a USER_KEY) and under `theme:<uid>` in the browser, and the page
puts an account's own theme back when it learns whose page it is (`themeAccount`)."""
from pathlib import Path

from fastapi.testclient import TestClient

from agentos import users as usersmod
from agentos import server as servermod

ROOT = Path(__file__).resolve().parents[1]


def test_the_theme_is_kept_with_the_account():
    assert "desktop" in usersmod.USER_KEYS
    with TestClient(servermod.app) as cl:
        before = (cl.get("/api/config").json().get("desktop") or {}).get("theme")
        try:
            assert cl.put("/api/config", json={"desktop": {"theme": "dracula"}}).status_code == 200
            got = cl.get("/api/config").json()
            assert got["desktop"]["theme"] == "dracula" and "_uid" in got
            cl.put("/api/config", json={"desktop": {"theme": "<script>"}})
            assert cl.get("/api/config").json()["desktop"]["theme"] == "dracula", "a name, nothing else"
        finally:
            if before:
                cl.put("/api/config", json={"desktop": {"theme": before}})


def test_the_page_keys_the_theme_by_account():
    js = (ROOT / "agentos/ui/src/js/02-themes-shells.js").read_text()
    assert "function themeKey(){return 'theme'+(THEME_UID?':'+THEME_UID:'')}" in js
    assert "localStorage.setItem(themeKey(),name)" in js and "themeKeep(name)" in js
    assert "themeAccount(cfg)" in (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
