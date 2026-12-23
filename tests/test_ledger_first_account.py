"""The first account takes the machine's ledger with it, key and marker included.

Seen in the timed first run: a brand-new home said "The ledger's chain does not verify" minutes after
setup. `users.adopt` moved the database and left `ledger.anchor` behind, still naming row 10 of a ledger
that was now empty: "the newest rows were deleted". Every machine whose first account was made in setup
raised it."""
import shutil

import pytest

from agentos import config as cfgmod
from agentos import integrity, ledgerfix
from agentos import users as usersmod
from agentos.memory import Store, read_anchor

PW = "river stone lamp 9"


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    yield tmp_path
    usersmod.reset_caches()
    usersmod.set_current("")


def _rows(st, n):
    for i in range(n):
        st.audit_add(principal_kind="user", principal_id="main", action="tool.use", resource=f"tool:t{i}", effect="allow")


def test_both_ledgers_check_out_after_the_first_account(home):
    machine = Store(home / "agentos.db")
    _rows(machine, 5)
    assert machine.audit_verify()["ok"]
    u = usersmod.create("ada", PW, role="admin")
    mine = usersmod.store_for(u["id"])
    got = mine.audit_verify()
    assert got["ok"] and got["head_seq"] >= 5 and "break" not in got.get("note", ""), "its rows are still signed with their own key"
    machine.reopen()                                    # what the server does with the object its loops hold
    _rows(machine, 2)
    assert machine.audit_verify()["ok"] and machine.audit_verify()["head_seq"] == 2
    assert mine.audit_verify()["head_seq"] == got["head_seq"], "the machine's rows no longer land in the account's ledger"
    assert integrity.check_home() == [], "and moving a key file is not a changed security file"


def _as_before(home):
    """A machine that made its first account before the fix: the marker stayed."""
    machine = Store(home / "agentos.db")
    _rows(machine, 5)
    shutil.copy(home / "ledger.anchor", home / "kept.anchor")
    shutil.copy(home / "ledger.key", home / "kept.key")
    u = usersmod.create("ada", PW, role="admin")
    shutil.move(home / "kept.anchor", home / "ledger.anchor")
    shutil.move(home / "kept.key", home / "ledger.key")
    return u, Store(home / "agentos.db")


def test_an_older_machine_is_put_right_when_the_rows_are_found_in_the_account(home):
    u, fresh = _as_before(home)
    assert fresh.audit_verify()["reason"] == "the newest rows were deleted"
    assert ledgerfix.moved_to_account(fresh.db, fresh.path, [(u["id"], usersmod.db_for(u["id"]))]) == u["id"]
    _rows(fresh, 1)
    assert fresh.audit_verify()["ok"]


def test_rows_that_really_went_missing_still_raise_the_alarm(home):
    u, _ = _as_before(home)
    acct = [(u["id"], usersmod.db_for(u["id"]))]
    machine = Store(home / "agentos.db")
    (home / "ledger.anchor").unlink()
    _rows(machine, 3)
    marker = read_anchor(machine.path)
    machine.db.execute("DELETE FROM audit WHERE seq>1")
    machine.db.commit()
    assert machine.audit_verify()["reason"] == "the newest rows were deleted"
    assert ledgerfix.moved_to_account(machine.db, machine.path, acct) == ""
    assert read_anchor(machine.path) == marker and not machine.audit_verify()["ok"]
