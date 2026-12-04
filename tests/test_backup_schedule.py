"""Backups on a schedule, in a process of their own, kept by a rolling policy, and every one logged
(backupsched.py, backup.note/history). Asked for as "any backup taken by the machine should be logged;
the backups should have a process of their own to take it on a regular basis, and a rolling policy".
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from agentos import backup as bk, backupsched, config as cfgmod, memory


@pytest.fixture()
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", h)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", h / "config.json")
    monkeypatch.setenv("AGENTOS_VAULT_KEYRING", "0")
    (h / "workspace").mkdir()
    memory.Store(h / "agentos.db").audit_add(action="x")
    return h


def _cfg(home, folder, **b):
    return {"workspace": str(home.parent / "ws"), "backups": {"folder": str(folder), **b}}


def test_every_backup_is_written_down_and_the_record_never_travels(home, tmp_path):
    m = bk.create(tmp_path / "one.bento", "a long passphrase", why="terminal")
    h = bk.history()
    assert h[0]["why"] == "terminal" and h[0]["words"] == "made in a terminal"
    assert h[0]["size"] == m["size"] and h[0]["kept"]
    # the history and the schedule's state are this machine's own, never inside a backup
    (home / "backups-state.json").write_text("{}")
    names = bk.inspect(bk.create(tmp_path / "two.bento", "a long passphrase")["path"], "a long passphrase")
    assert not any("backups" in str(n) for n in json.dumps(names).split('"') if n.startswith("backups"))
    assert bk._private("backups.jsonl") and bk._private("backups-state.json")


def test_the_rolling_policy_keeps_newest_then_one_per_day_week_and_month():
    day = 86400
    now = time.mktime((2026, 12, 4, 3, 0, 0, 0, 0, -1))
    files = [{"path": Path(f"/b/{i}"), "at": now - i * day / 2} for i in range(200)]   # two a day, 100 days
    keep = backupsched.keep_set(files, {"last": 3, "daily": 7, "weekly": 4, "monthly": 3})
    assert "/b/0" in keep and "/b/1" in keep and "/b/2" in keep
    days = {time.strftime("%Y-%m-%d", time.localtime(f["at"])) for f in files if str(f["path"]) in keep}
    assert len(days) >= 7
    assert len(keep) < 20
    # nothing else on: still the newest one
    assert backupsched.keep_set(files, {"last": 1, "daily": 0, "weekly": 0, "monthly": 0}) == {"/b/0"}


def test_prune_removes_only_what_the_schedule_made(home, tmp_path):
    folder = tmp_path / "Backups"
    folder.mkdir()
    mine = []
    for i in range(4):
        p = folder / f"auto-{i}.bento"
        p.write_text("x")
        bk.note(home, {"path": str(p), "size": 1}, "scheduled")
        mine.append(p)
        time.sleep(0.01)
    hand = folder / "my-own.bento"
    hand.write_text("x")
    bk.note(home, {"path": str(hand), "size": 1}, "terminal")
    stranger = folder / "photo.jpg"
    stranger.write_text("x")
    gone = backupsched.prune(folder, {"last": 1, "daily": 0, "weekly": 0, "monthly": 0})
    assert sorted(gone) == ["auto-0.bento", "auto-1.bento", "auto-2.bento"]
    assert mine[3].exists() and hand.exists() and stranger.exists()


def test_a_folder_inside_what_is_backed_up_is_refused(home, tmp_path):
    cfg = _cfg(home, tmp_path / "x")
    assert "Bento's own folder" in backupsched.folder_refusal(str(home / "b"), cfg)
    assert "workspace" in backupsched.folder_refusal(str(home.parent / "ws" / "b"), cfg)
    assert "whole path" in backupsched.folder_refusal("Backups", cfg)
    assert backupsched.folder_refusal(str(tmp_path / "Backups"), cfg) == ""


def test_when_the_next_one_is_due(home, tmp_path):
    cfg = _cfg(home, tmp_path / "b", on=True, every="daily", at="03:00", passphrase="vault:x")
    st = {"since": time.mktime((2026, 12, 4, 10, 0, 0, 0, 0, -1))}
    (home / backupsched.STATE).write_text(json.dumps(st))
    n = backupsched.next_at(cfg)
    assert time.localtime(n)[:5] == (2026, 12, 5, 3, 0)
    # a moment missed while the machine was off is due at once
    assert backupsched.due(cfg, now=n + 5 * 3600)
    assert not backupsched.due(cfg, now=n - 60)
    cfg["backups"]["every"] = "6h"
    assert backupsched.next_at(cfg) == st["since"]
    cfg["backups"]["on"] = False
    assert backupsched.next_at(cfg) == 0


def test_on_needs_a_passphrase_which_goes_to_the_vault_and_never_back(home, tmp_path):
    cfg = _cfg(home, tmp_path / "b")
    with pytest.raises(ValueError, match="passphrase"):
        backupsched.save(cfg, {"on": True})
    backupsched.save(cfg, {"on": True, "passphrase_new": "a long passphrase"})
    assert cfg["backups"]["passphrase"].startswith("vault:")
    v = backupsched.view(cfg)
    assert v["has_passphrase"] and "passphrase" not in v["policy"]
    assert "a long passphrase" not in json.dumps(v)


def test_a_scheduled_run_makes_logs_and_rolls(home, tmp_path):
    folder = tmp_path / "Backups"
    cfg = _cfg(home, folder, last=1, daily=0, weekly=0, monthly=0)
    backupsched.save(cfg, {"on": True, "passphrase_new": "a long passphrase"})
    first = backupsched.run(cfg)
    assert first["ok"], first
    time.sleep(1.1)
    second = backupsched.run(cfg)
    assert second["ok"] and first["path"] != second["path"]      # two runs never share a file
    assert Path(first["path"]).name in second["pruned"]
    assert Path(second["path"]).exists() and not Path(first["path"]).exists()
    st = backupsched.read_state()
    assert st["last_ok"] and not st["running"]
    rows = memory.Store(home / "agentos.db").audit_list(limit=20)
    acts = [r["action"] for r in rows]
    assert "backup.create" in acts
    assert bk.history()[0]["why"] == "scheduled"


def test_a_failed_run_is_said_and_logged(home, tmp_path):
    cfg = _cfg(home, tmp_path / "b", on=True)     # no passphrase
    out = backupsched.run(cfg)
    assert not out["ok"] and "passphrase" in out["error"]
    assert backupsched.read_state()["last_ok"] is False
    rows = memory.Store(home / "agentos.db").audit_list(limit=5, action="backup.create")
    assert rows and rows[0]["outcome"] == "error"


def test_the_routes_are_an_admins_and_hide_the_passphrase():
    from agentos import machineroutes
    assert any(p == "/api/backup/schedule/*" for _, p in machineroutes.MACHINE_ONLY)
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app, base_url="http://localhost") as c:
        r = c.put("/api/backup/schedule", json={"folder": str(cfgmod.AGENTOS_HOME / "inside")})
        assert r.status_code == 400 and "inside" in r.json()["error"]
        v = c.get("/api/backup/schedule").json()
        assert "passphrase" not in v["policy"] and "history" in v
