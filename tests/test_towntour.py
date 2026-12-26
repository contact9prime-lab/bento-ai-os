"""The tour of what is happening (towntour.py): told from the rows the board counts, never made up."""
import time

from agentos import office, towntour
from agentos.memory import Store


def _office(tmp_path):
    store, cfg = Store(tmp_path / "a.db"), {"agent_name": "Bento"}
    for n in ("mila", "otto", "bo", "loner"):
        store.save_subagent({"name": n, "soul": "helps"})
    office.save(cfg, store, {"departments": [{"name": "Design", "color": "violet", "members": ["mila"]},
                                             {"name": "Quiet", "color": "sky", "members": ["bo"]},
                                             {"name": "Sales", "color": "amber", "members": ["otto"], "lead": "otto"}]})
    return cfg, store


def _run(store, rid, who, task, status, at, end=None, out=""):
    store.db.execute("INSERT INTO fabric_runs (id, kind, ref, input, status, started_at, finished_at, output) "
                     "VALUES (?,?,?,?,?,?,?,?)", (rid, "delegate", who, task, status, at, end, out))
    store.db.commit()


def test_every_stop_says_what_the_rows_say(tmp_path):
    cfg, store = _office(tmp_path)
    now = time.time()
    _run(store, "r1", "otto", "Call back the\n<b>bakery</b> about flour", "running", now - 60)
    _run(store, "r2", "mila", "Draw the poster", "ok", now - 9000, now - 7300)
    _run(store, "r3", "loner", "Sort the inbox", "running", now - 30)
    st = towntour.stops(cfg, store, [], now)
    assert [s["kind"] for s in st[:2]] == ["town", "lead"]
    assert {s["room"] for s in st if s["running"] and s["room"]} == {"Sales", office.FLOOR} == {st[2]["room"], st[3]["room"]}
    by = {s["room"]: s for s in st}
    assert any(x.startswith("otto is working on: Call back the") and "\n" not in x for x in by["Sales"]["say"])
    assert any(x.startswith("loner is working on: Sort the inbox") for x in by[office.FLOOR]["say"])
    assert "Last finished, 2 hours ago: Draw the poster" in by["Design"]["say"]
    assert by["Quiet"]["say"][-1] == "Nothing is running here right now."
    assert "2 tasks are running." in st[0]["say"]
    # one that waits for the person is said as that, not as working
    st = towntour.stops(cfg, store, [{"id": "a1", "run_id": "r1", "flow": ""}], now)
    sales = next(s for s in st if s["room"] == "Sales")
    assert sales["waiting"] == 1 and not sales["running"] and any(x.startswith("Waiting for you: Call") for x in sales["say"])
    assert "1 thing waits for your answer." in st[1]["say"]
    assert "Sales" in towntour.text(st) and "Waiting for you" in towntour.text(st)


def test_an_empty_office_is_told_plainly(tmp_path):
    st = towntour.stops({"agent_name": "Bento"}, Store(tmp_path / "a.db"), None)
    assert st[0]["say"][0] == "Only Bento works here so far." and "Nothing waits for your answer." in st[1]["say"]


def test_ago():
    assert [towntour.ago(1e6, 1e6 + s) for s in (1, 60, 7200, 86400 * 3)] == ["just now", "1 minute ago", "2 hours ago", "3 days ago"]
