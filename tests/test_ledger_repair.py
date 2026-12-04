"""The ledger's check says what changed, and puts it back where that can be proved (ledgerfix.py).

Asked for as "the ledger needs to tell more what has been changed and an option to restore", over an alert
"row was altered after it was recorded at row 1". On that machine nothing had been altered: the database
had been started again after its key was made, and the key's record still described the old ledger.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from agentos import config as cfgmod, ledgerfix, memory


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    return tmp_path


def _store(home: Path) -> memory.Store:
    return memory.Store(home / "agentos.db")


def _fill(st, n=4):
    for i in range(n):
        aid = st.audit_add(principal_kind="user", surface="gui", action="grant.write",
                           resource=f"tool:thing{i}", effect="allow", rule="person")
        st.audit_finish(aid, "ok", "", 5)


def _restarted(home):
    """A ledger started again after its key was made: the key's record names an older ledger."""
    st = _store(home)
    _fill(st)
    kf = home / "ledger.key"
    rec = json.loads(kf.read_text())
    rec.update(boundary_seq=303, boundary_hash="4dc029e4" * 8, legacy_break=None)
    kf.write_text(json.dumps(rec))
    st._ledger_state = None
    return st


def test_a_ledger_started_again_is_said_as_that_never_as_an_edit(home):
    st = _restarted(home)
    v = st.audit_verify()
    assert not v["ok"] and v["kind"] == "restarted" and v["old_rows"] == 303
    d = ledgerfix.diagnose(st.db, st.path)
    assert d["kind"] == "restarted" and d["repair"] == "restart"
    assert "Nothing here was changed" in d["words"] and "303 rows" in d["words"]
    assert d["row"]["action"] == "grant.write"


def test_checking_from_row_1_is_a_signed_record_and_the_key_file_never_changes(home):
    st = _restarted(home)
    key_before = (home / "ledger.key").read_bytes()
    out = ledgerfix.repair(st, "restart", by="ada")
    assert out["ok"], out
    assert (home / "ledger.key").read_bytes() == key_before
    assert (home / ledgerfix.RESTART_NAME).exists()
    # the repair is a row in the ledger it repaired, and new rows (finished too) keep checking out
    rows = st.audit_list(limit=50, action="ledger.repair")
    assert rows and "ada" in rows[0]["reason"]
    _fill(st, 3)
    v = st.audit_verify()
    assert v["ok"] and "303 rows before were not kept" in v.get("note", "")


def test_a_forged_restart_record_is_no_record(home):
    st = _restarted(home)
    ledgerfix.repair(st, "restart")
    f = home / ledgerfix.RESTART_NAME
    rec = json.loads(f.read_text())
    rec["first_hash"] = "0" * 64
    f.write_text(json.dumps(rec))
    assert not st.audit_verify()["ok"]


def test_an_edited_row_shows_what_it_said_and_is_put_back_from_a_copy(home):
    st = _store(home)
    _fill(st, 5)
    snap = home / "snapshots" / "1"
    snap.mkdir(parents=True)
    st.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    shutil.copy2(home / "agentos.db", snap / "agentos.db")
    st.db.execute("UPDATE audit SET resource='tool:nothing', effect='deny' WHERE seq=3")
    st.db.commit()
    d = ledgerfix.diagnose(st.db, st.path)
    assert d["kind"] == "altered" and d["repair"] == "row"
    ch = {c["field"]: (c["now"], c["was"]) for c in d["changes"]}
    assert ch == {"resource": ("tool:nothing", "tool:thing2"), "effect": ("deny", "allow")}
    out = ledgerfix.repair(st, "row", by="ada")
    assert out["ok"], out
    row = st.db.execute("SELECT resource, effect FROM audit WHERE seq=3").fetchone()
    assert (row["resource"], row["effect"]) == ("tool:thing2", "allow")
    kept = list((home / ledgerfix.RESTORED_DIR).glob("row-3-*.json"))
    assert kept and json.loads(kept[0].read_text())["as_it_read"]["resource"] == "tool:nothing"


def test_an_edited_row_with_no_copy_is_said_and_not_offered_a_repair(home):
    st = _store(home)
    _fill(st, 4)
    st.db.execute("UPDATE audit SET reason='nothing to see' WHERE seq=2")
    st.db.commit()
    d = ledgerfix.diagnose(st.db, st.path)
    assert d["kind"] == "altered" and not d["repair"] and "Backup" in d["why_not"]
    assert ledgerfix.repair(st, "row").get("error")
    assert ledgerfix.repair(st, "restart").get("error")


def test_a_copy_that_does_not_prove_itself_is_never_used(home):
    st = _store(home)
    _fill(st, 4)
    snap = home / "snapshots" / "1"
    snap.mkdir(parents=True)
    st.db.execute("UPDATE audit SET resource='tool:nothing' WHERE seq=2")
    st.db.commit()
    st.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    shutil.copy2(home / "agentos.db", snap / "agentos.db")   # the copy holds the edit too
    assert not ledgerfix.diagnose(st.db, st.path)["repair"]


def test_the_routes_are_typed_and_the_files_are_closed_to_agents():
    from agentos import integrity, machineroutes, protected
    assert any(p == "/api/audit/repair" for _, p in machineroutes.MACHINE_ONLY)
    assert "ledger.restart.json" in protected.SECRET_FILES and "ledger-restored" in protected.SECRET_DIRS
    assert "ledger.restart.json" in integrity.HOME_TRACKED
    assert "agentos/ledgerfix.py" in protected.SECURITY_MODULES
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app, base_url="http://localhost") as c:
        r = c.post("/api/audit/repair", json={"how": "restart", "confirm": "yes"})
        assert r.status_code == 400
        assert c.get("/api/audit/diagnose").json()["ok"] in (True, False)


def test_permission_screens_use_the_themes_own_surfaces():
    """Flow and Map cards fell back to a near-black --card that no theme defines: ink on black."""
    css = "".join(p.read_text() for p in Path("agentos/ui/src/css").glob("*.css"))
    assert "var(--card" not in css


def test_a_repair_is_the_os_s_own_write_and_a_hand_written_record_is_not(home):
    from agentos import integrity
    st = _restarted(home)
    integrity.rebaseline_home()
    ledgerfix.repair(st, "restart")
    assert not any("ledger.restart" in c for c in integrity.check_home())
    f = home / ledgerfix.RESTART_NAME
    f.write_text(f.read_text() + " ")
    assert any("ledger.restart" in c for c in integrity.check_home())
