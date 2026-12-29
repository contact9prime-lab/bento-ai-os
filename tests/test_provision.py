"""New machines on the network: heard, asked about, and set up from the one that leads.

Asked for as "the system should be able to provision multiple pi agents … more like POAP:
identify and discover pi(s) and ask for it to be enabled with agent", and "whenever a new
machine is turned on and discovered on the network, we should be able to check if we need
to provision it". A leader and stand-in Raspberry Pis stand up in this process, each with
its own home; discovery is real UDP broadcast on loopback and the claim is real TLS.
"""
import asyncio
import socket
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from agentos import executors, pool, provision, teamlink              # noqa: E402
from agentos.memory import Store                                    # noqa: E402
from agentos.policy import PDP                                      # noqa: E402


def _free(kind=socket.SOCK_STREAM) -> int:
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _machine(home: Path, name: str, brain=True, pi=False):
    home.mkdir(parents=True, exist_ok=True)
    cfg = {"agent_name": "Aria", "default_model": "openai/gpt-4o" if brain else "",
           "providers": {"openai": {"enabled": True, "api_key": "k" if brain else ""}},
           "team": {"machine_name": name}, "provision": {"port": _free()}}
    store = Store(home / "agentos.db")
    pdp = PDP(cfg, store)
    p = pool.Pool(cfg=lambda: cfg, store=lambda: store, pdp=lambda: pdp)
    return {"home": home, "name": name, "cfg": cfg, "store": store, "pool": p, "pi": pi}


def _at(m):
    return teamlink.at(m["home"])


@pytest.fixture()
def lan(tmp_path, monkeypatch):
    """A leader and two waiting Pis. Broadcasts go to 127.255.255.255, which every socket
    on this host bound to the discovery port receives, as a LAN's broadcast would."""
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg, requested="": "aria")
    monkeypatch.setenv("AGENTOS_DISCOVER_UDP", str(_free(socket.SOCK_DGRAM)))
    monkeypatch.setenv("AGENTOS_DISCOVER_TARGETS", "127.255.255.255")
    monkeypatch.setenv("AGENTOS_PI_MODEL", "Raspberry Pi 5 Model B Rev 1.0")
    L = _machine(tmp_path / "lead", "big-box")
    A = _machine(tmp_path / "pi-a", "pi-kitchen", brain=False, pi=True)
    B = _machine(tmp_path / "pi-b", "pi-garage", brain=False, pi=True)
    loop = asyncio.new_event_loop()
    heard = []

    async def setup():
        async def on_pool(lk, req):
            with _at(L):
                return await L["pool"].on_op(lk, req)
        with _at(L):
            L["lst"] = teamlink.Listener(L["cfg"], on_pool=on_pool)
            L["port"] = await L["lst"].start("127.0.0.1", 0)
            L["cfg"]["team"]["link_port"] = L["port"]
            pool.create(L["cfg"], "Home")

            async def on_new(b):
                heard.append(b)
            L["watch"] = await provision.Watch(on_new=on_new).start()
        for m in (A, B):
            with _at(m):
                for left in range(4, -1, -1):
                    # its port was free when _machine chose it, and something else may have taken it since: on a
                    # build machine one run in a few hundred stopped here with "address already in use"
                    try:
                        m["door"] = await provision.Door(lambda m=m: m["cfg"]).start()
                        break
                    except OSError:
                        if not left:
                            raise
                        m["cfg"]["provision"]["port"] = _free()
    loop.run_until_complete(setup())
    yield L, A, B, loop, heard
    for m in (L, A, B):
        for k in ("door", "watch", "lst"):
            if m.get(k):
                loop.run_until_complete(m[k].stop())
    loop.close()


def _scan(L, loop, expect=2):
    """Every waiting machine that answers. A busy runner can answer after the first 0.6 s
    (CI once heard pi-garage and not pi-kitchen), so when fewer than `expect` answered it
    listens twice more and keeps what each round heard."""
    async def go(wait):
        with _at(L):
            return await provision.scan(wait)
    found = {}
    for wait in (0.6, 1.0, 1.0):
        found.update({b["name"]: b for b in loop.run_until_complete(go(wait))})
        if len(found) >= expect:
            break
    return found


def _enable(L, target, loop, code="", profile=None, raw=False):
    async def go():
        with _at(L):
            t = target if raw else provision.find_seen(target["fp"])
            return await provision.enable(L["cfg"], t, profile or {},
                                          code=code, pool_info={"id": "x", "name": "Home"})
    return loop.run_until_complete(go())


def _code(m):
    with _at(m):
        return provision.pin()


# ---- who waits ------------------------------------------------------------------------------

def test_a_fresh_pi_waits_and_a_set_up_or_ordinary_machine_does_not(tmp_path, monkeypatch):
    with teamlink.at(tmp_path):
        monkeypatch.setenv("AGENTOS_PI_MODEL", "Raspberry Pi 4 Model B")
        assert provision.waiting({})[0]
        assert not provision.waiting({"setup_complete": True})[0], "a Pi somebody set up is left alone"
        monkeypatch.setenv("AGENTOS_PI_MODEL", "")
        assert not provision.waiting({})[0], "a laptop never opens the door by itself"
        provision.set_wait(True)
        assert provision.waiting({"setup_complete": True}) == (True, "asked to wait")
        provision.set_wait(False)
        assert not provision.waiting({})[0]


def test_a_new_machine_is_heard_once_and_scanned_with_its_board(lan):
    L, A, B, loop, heard = lan

    async def announce():
        for m in (A, B):
            with _at(m):
                m["door"].announce()
        await asyncio.sleep(0.4)
        with _at(A):
            A["door"].announce()           # heard again: not new again
        await asyncio.sleep(0.4)
    loop.run_until_complete(announce())
    assert sorted(b["name"] for b in heard) == ["pi-garage", "pi-kitchen"]
    got = _scan(L, loop)
    assert set(got) == {"pi-kitchen", "pi-garage"}
    assert got["pi-kitchen"]["hw"]["board"].startswith("Raspberry Pi 5")
    assert got["pi-kitchen"]["id"] == provision.id_code(got["pi-kitchen"]["fp"])
    with _at(L):
        names = [e["name"] for e in provision.seen_list()]
    assert set(names) == {"pi-kitchen", "pi-garage"}


def test_enabling_with_the_code_sets_the_pi_up_and_it_joins_at_once(lan):
    L, A, B, loop, heard = lan
    t = _scan(L, loop)["pi-kitchen"]
    with pytest.raises(ValueError, match="six-digit code"):
        _enable(L, t, loop)
    with pytest.raises(ValueError, match="not the one on this machine's screen"):
        _enable(L, t, loop, code="000000" if _code(A) != "000000" else "111111")
    r = _enable(L, t, loop, code=_code(A),
                profile={"name": "kitchen", "agent_name": "Pip", "kiosk": True, "buddy": "on",
                         "lite": True, "shell": "rm -rf /"})
    assert r["ok"] and r["how"] == "code" and "shell" not in r["profile"]
    c = A["cfg"]
    assert c["setup_complete"] and c["agent_name"] == "Pip" and c["profile"] == "lite"
    assert c["face"]["kiosk"] is True and c["face"]["buddy"] == "on"
    assert c["team"]["listen"] and c["team"]["machine_name"] == "kitchen"
    with _at(A):
        assert not provision.waiting(c)[0], "a claim closes the door for good"
        lk = next(x for x in teamlink._load()["links"] if x["kind"] == "machine")
        assert lk["url"].endswith(f":{L['port']}")
    # a second claim is refused: the door answers nothing once it was set up
    with pytest.raises(ValueError, match="not waiting"):
        _enable(L, t, loop, code="123456")

    # the Pi joins over the link the claim wrote, and is let in without asking anybody
    async def join():
        with _at(A):
            return await pool.join(c, lk["label"])
    v = loop.run_until_complete(join())
    assert v["role"] == "member"
    grants = [g for g in L["store"].list_grants() if g["principal_kind"] == "pool"]
    assert len(grants) == 1 and grants[0]["action"] == "model.use"
    actions = [r["action"] for r in L["store"].audit_list(limit=50)]
    assert "pool.approve" in actions


def test_wrong_codes_change_the_code_and_then_shut_the_door(lan):
    L, A, B, loop, heard = lan
    t = _scan(L, loop)["pi-garage"]
    first = _code(B)
    wrong = "999999" if first != "999999" else "888888"
    for _ in range(provision.PIN_TRIES):
        with pytest.raises(ValueError):
            _enable(L, t, loop, code=wrong)
    assert _code(B) != first, "five wrong codes and the code changes"
    with _at(B):
        d = provision.load()
        d["pin_rounds"] = provision.PIN_ROUNDS - 1
        provision.save(d)
    for _ in range(provision.PIN_TRIES):
        with pytest.raises(ValueError):
            _enable(L, t, loop, code=wrong)
    with pytest.raises(ValueError, match="too many wrong codes"):
        _enable(L, t, loop, code=_code(B))


def test_an_enrolment_key_sets_a_pi_up_with_no_code(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("kitchen Pis", auto=True, profile={"kiosk": True})
    assert k["text"].startswith("bento-enroll-1.") and "secret" not in k
    with _at(A):
        provision.adopt_key(k["text"])
        assert provision.status(A["cfg"])["pin"] == "", "a keyed machine shows no code"
    t = _scan(L, loop)["pi-kitchen"]
    assert t["key_id"] == k["id"]
    with _at(L):
        assert provision.seen_list()[0]["our_key"] or any(e["our_key"] for e in provision.seen_list())
    r = _enable(L, t, loop)
    assert r["how"] == "key" and A["cfg"]["face"]["kiosk"] is True


def test_a_key_made_for_one_machine_is_spent_on_it(lan):
    """An SSH install and an SD card each get a key of their own, and it does nothing after."""
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("install on 10.0.0.5", auto=True, single=True)
    with _at(A):
        provision.adopt_key(k["text"])
    r = _enable(L, _scan(L, loop)["pi-kitchen"], loop)
    assert r["how"] == "key"
    with _at(L):
        assert all(x["id"] != k["id"] for x in provision.keys()), "spent"


def test_a_key_from_another_community_is_refused(lan, tmp_path):
    L, A, B, loop, heard = lan
    with teamlink.at(tmp_path / "other"):
        other = provision.make_key("theirs")
    with _at(L):
        mine = provision.make_key("mine")
    with _at(A):
        provision.adopt_key(other["text"])
    t = _scan(L, loop)["pi-kitchen"]
    assert t["key_id"] == other["id"] != mine["id"]
    with pytest.raises(ValueError, match="six-digit code"):
        _enable(L, t, loop)            # not our key, so it is a code machine to this leader


def test_a_device_that_only_copied_a_key_id_is_not_enabled(lan, monkeypatch):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("auto", auto=True)
    with _at(A):
        provision.adopt_key(k["text"])
    t = _scan(L, loop)["pi-kitchen"]
    # a device that says yes to any claim, without holding the secret
    monkeypatch.setattr(provision, "check_claim", lambda req, nonce: (True, "", "not-the-secret"))
    with pytest.raises(ValueError, match="does not really hold the enrolment key"):
        _enable(L, t, loop)
    with _at(L):
        assert not provision.was_enabled_here(t["fp"]), "nothing is recorded for it"


def test_a_different_machine_at_that_address_is_refused(lan):
    L, A, B, loop, heard = lan
    got = _scan(L, loop)
    t = dict(got["pi-kitchen"])
    t["port"] = got["pi-garage"]["port"]           # B answers where A was heard
    with pytest.raises(ValueError, match="different machine answered"):
        _enable(L, t, loop, code=_code(A), raw=True)


# ---- what a stranger's beacon may carry ---------------------------------------------------

def test_a_beacon_is_cleaned_and_a_bad_one_dropped():
    assert provision.clean_beacon({"m": "nope"}) is None
    assert provision.clean_beacon({"m": provision.MAGIC, "fp": "short"}) is None
    b = provision.clean_beacon({"m": provision.MAGIC, "fp": "a" * 64, "name": "Pi\x1b]52;evil",
                                "hw": {"board": "Raspberry‮Pi", "ram_mb": "9" * 30},
                                "key_id": "not-hex", "port": 99999, "extra": "x"}, "10.0.0.5")
    assert b["name"] == "pi-52-evil" and "‮" not in b["hw"]["board"]
    assert b["hw"]["ram_mb"] <= 1 << 22 and b["key_id"] == "" and b["port"] == 0 and "extra" not in b


def test_the_profile_is_a_closed_set():
    p = provision.clean_profile({"name": "Kitchen Pi!", "agent_name": "x" * 99, "kiosk": 1,
                                 "buddy": "sometimes", "wake_word": "1234", "default_model": "evil/x"})
    assert p == {"name": "kitchen-pi", "agent_name": "x" * 32, "kiosk": True}


def test_keys_parse_strictly():
    assert provision.parse_key("bento-enroll-1.0a1b2c3d." + "s" * 32 + "." + "f" * 16)
    for bad in ("", "bento-enroll-1.zz.s.f", "bento-enroll-2.0a1b2c3d." + "s" * 32 + "." + "f" * 16):
        assert provision.parse_key(bad) is None


def test_there_is_no_agent_tool_for_enabling_a_machine():
    from agentos import tools
    names = {t["function"]["name"] if "function" in t else t.get("name") for t in tools.TOOL_SCHEMAS}
    assert not any("provision" in (n or "") for n in names), \
        "enabling a machine spends this machine's budget on it: a person's act"


def test_a_machine_heard_again_unchanged_is_not_written_again(tmp_path, monkeypatch):
    """An SD card wears out: a Pi left waiting announces every minute, and the leader's
    file of heard machines is not rewritten for each of those."""
    b = provision.clean_beacon({"m": provision.MAGIC, "fp": "b" * 64, "name": "pi", "waiting": True,
                                "port": 8620, "hw": {}}, "10.0.0.9")
    with teamlink.at(tmp_path):
        assert provision.note_seen(b) is True
        mtime = provision.path().stat().st_mtime_ns
        assert provision.note_seen(b) is False
        assert provision.path().stat().st_mtime_ns == mtime, "nothing changed, nothing written"
        moved = dict(b, addr="10.0.0.10")
        provision.note_seen(moved)
        assert provision.find_seen("pi")["addr"] == "10.0.0.10", "a machine that moved is written down"


def test_a_waiting_machine_answers_a_question_sent_to_its_address(lan):
    """A hub's firewall can drop the broadcast; the hub then asks the address itself."""
    L, A, B, loop, heard = lan

    async def go():
        # the leader's own ear shares the port, and a datagram to one address reaches one socket
        await L["watch"].stop()
        L["watch"] = None
        with _at(L):
            return await provision.scan(0.6, targets=["127.0.0.1"])
    got = loop.run_until_complete(go())
    assert got and {b["name"] for b in got} <= {"pi-kitchen", "pi-garage"} and all(b["waiting"] for b in got)


def test_a_pi_installed_from_a_hub_asks_nothing_on_its_own_screen(lan):
    """Asked for as "everything should be done in the hub, the Pi may be remote". A machine
    carrying a hub's key skips the setup questions, and its screen says who is setting it up."""
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("install on the kitchen Pi", auto=True, single=True)
    with _at(A):
        provision.adopt_key(k["text"])
        assert provision.from_hub(A["cfg"])
    with _at(B):
        assert provision.status(B["cfg"])["pin"] and not provision.from_hub(B["cfg"]), \
            "a Pi waiting with a code is set up by a person reading it, so it still shows the code"

    async def go():
        with _at(L):
            return await provision.scan(0.6, by="big-box")
    loop.run_until_complete(go())
    with _at(A):
        st = provision.status(A["cfg"])
    assert st["from_hub"] and st["asked_by"]["name"] == "big-box"
    provision.ASKED.clear()


def test_the_setup_wizard_and_the_terminal_defer_to_the_hub():
    root = Path(__file__).parent.parent
    src = (root / "agentos/server.py").read_text()
    route = src[src.index('@app.get("/api/setup")'):src.index('@app.post("/api/setup")')]
    assert '"first_run": (cfgmod.is_first_run() or acct) and not hub' in route
    page = (root / "agentos/ui/src/js/24j-provision.js").read_text()
    hub = page[page.index("function provHubWaitHTML"):page.index("function provHubWire")]
    assert "<input" not in hub and "pin" not in hub, "nothing to answer on the Pi"
    cli = (root / "agentos/__main__.py").read_text()
    assert "_prov.from_hub(cfg) and not getattr(args, \"again\", False)" in cli


# ---- S-75, S-79, S-91, S-93: what a key is good for, and what a stranger's word costs --------

def _beacon(fp, addr="10.0.0.9", key_id=""):
    return provision.clean_beacon({"m": provision.MAGIC, "fp": fp, "name": "pi", "waiting": True,
                                   "port": 8620, "hw": {}, "key_id": key_id}, addr)


def test_an_automatic_key_sets_up_one_machine_and_the_second_asks_a_person(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.zero_key("")
    with _at(A):
        provision.adopt_key(k["text"])
    with _at(B):
        provision.adopt_key(k["text"])      # the same line, pasted on a second machine
    got = _scan(L, loop)
    assert _enable(L, got["pi-kitchen"], loop)["how"] == "key", "an unclaimed line still works once"
    with _at(L):
        auto = {x["id"] for x in provision.load()["keys"] if x.get("auto")}
        assert k["id"] not in auto, "spent: the automatic road no longer takes it"
        fresh = provision.zero_key("")
        assert fresh["id"] != k["id"] and fresh["auto"], "the next line carries a new key"
    # a person pressing Enable is still a way in, with the same proof both ways
    assert _enable(L, got["pi-garage"], loop)["how"] == "key"


def test_a_machine_set_up_keeps_no_secret_that_sets_up_others(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.zero_key("")
    with _at(A):
        provision.adopt_key(k["text"])
    _enable(L, _scan(L, loop)["pi-kitchen"], loop)
    with _at(A):
        assert provision.load()["key"] == "", "a lost Zero must not hold a key"


def test_a_machine_from_before_keys_were_cleared_forgets_its_copy_at_start(lan):
    L, A, B, loop, heard = lan
    with _at(A):
        d = provision.load()
        d.update(claimed={"by": "hub", "leader_fp": "f" * 64}, key="bento-enroll-1.0a1b2c3d." + "s" * 32 + "." + "f" * 16)
        provision.save(d)
        provision.adopt_boot_key()
        assert provision.load()["key"] == ""


def test_a_reusable_key_is_asked_for_by_name_and_keeps_going(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("a batch of cards", auto=True, reusable=True)
    with _at(A):
        provision.adopt_key(k["text"])
    _enable(L, _scan(L, loop)["pi-kitchen"], loop)
    with _at(L):
        assert next(x for x in provision.keys() if x["id"] == k["id"])["auto"]


def test_removing_a_machine_ends_the_key_it_carried_and_its_set_up_status(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.zero_key("")
    with _at(A):
        provision.adopt_key(k["text"])
    t = _scan(L, loop)["pi-kitchen"]
    r = _enable(L, t, loop)
    with _at(L):
        assert provision.was_enabled_here(t["fp"])
        assert teamlink.remove("", r["label"])
        assert not provision.was_enabled_here(t["fp"]), "coming back needs a person"
        assert all(x["id"] != k["id"] for x in provision.keys()), "the key it carried is gone"


def test_a_reusable_key_stops_being_automatic_when_a_machine_it_set_up_is_removed(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("cards", auto=True, reusable=True)
    with _at(A):
        provision.adopt_key(k["text"])
    r = _enable(L, _scan(L, loop)["pi-kitchen"], loop)
    with _at(L):
        teamlink.remove("", r["label"])
        assert not next(x for x in provision.keys() if x["id"] == k["id"])["auto"]


def test_a_keyed_machine_takes_no_code_and_codes_do_not_lock_out_its_key(lan):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.zero_key("")
        ca = teamlink.ensure_pki()["ca"]
        lfp = teamlink.ensure_pki()["host_fp"]
    with _at(A):
        provision.adopt_key(k["text"])
        kk, mine = provision.parse_key(k["text"]), provision._my_fp()
        code = provision.pin()
        ok, err, _ = provision.check_claim({"how": "code", "leader": {"host_fp": lfp},
                                            "proof": provision.proof(code, lfp, mine, "n")}, "n")
        assert not ok and "takes no code" in err, "the right code is refused too: nobody can read it"
        d = provision.load()
        d["locked_until"] = time.time() + 600
        provision.save(d)
        ok, err, _ = provision.check_claim({"how": "key", "key_id": kk["id"], "leader": {"host_fp": lfp, "ca": ca},
                                            "proof": provision.proof(kk["secret"], lfp, mine, "n")}, "n")
        assert ok, err


def test_wrong_codes_still_lock_a_machine_with_no_key(lan):
    L, A, B, loop, heard = lan
    with _at(A):
        for _ in range(provision.PIN_TRIES * provision.PIN_ROUNDS):
            provision.check_claim({"how": "code", "leader": {"host_fp": "c" * 64}, "proof": "x"}, "n")
        assert provision.locked() > 0
        ok, err, _ = provision.check_claim({"how": "code", "leader": {"host_fp": "c" * 64}, "proof": "x"}, "n")
        assert not ok and "too many wrong codes" in err


def test_a_flood_of_beacons_writes_a_handful_and_says_so_once(tmp_path, monkeypatch):
    from agentos import secevents, config as cfgmod
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    flagged = []
    monkeypatch.setattr(secevents, "flag", lambda kind, *a, **k: flagged.append(kind))
    saves = []
    with teamlink.at(tmp_path):
        real = provision.save
        monkeypatch.setattr(provision, "save", lambda d: (saves.append(1), real(d)))
        new = sum(provision.note_seen(_beacon(f"{i:064x}")) for i in range(300))
        assert new == provision.NEW_PER_ADDR, "one address introduces a few machines a minute"
        assert len(saves) == provision.NEW_PER_ADDR, "and a refused one costs no write"
        spread = sum(provision.note_seen(_beacon(f"{1000 + i:064x}", f"10.0.1.{i % 250}")) for i in range(300))
        assert spread + new == provision.NEW_PER_ALL, "spoofed addresses share one budget"
    assert flagged and set(flagged) == {"beacon.flood"}


def test_a_budget_spent_on_strangers_never_hides_a_machine_already_known(tmp_path, monkeypatch):
    with teamlink.at(tmp_path):
        assert provision.note_seen(_beacon("a" * 64, "10.0.0.5"))
        for i in range(100):
            provision.note_seen(_beacon(f"{i + 1:064x}"))
        b = _beacon("a" * 64, "10.0.0.6")
        provision.note_seen(b)
        assert provision.load()["seen"]["a" * 64]["addr"] == "10.0.0.6"


def test_a_stranger_never_pushes_out_a_machine_a_person_acted_on(tmp_path, monkeypatch):
    monkeypatch.setattr(provision, "NEW_PER_ADDR", 10 ** 6)
    monkeypatch.setattr(provision, "NEW_PER_ALL", 10 ** 6)
    with teamlink.at(tmp_path):
        d = provision.load()
        d["seen"]["e" * 64] = {"first": 1, "last": 1, "state": "enabled", "name": "mine"}
        d["seen"]["d" * 64] = {"first": 1, "last": 1, "state": "ignored", "name": "hidden"}
        provision.save(d)
        for i in range(provision.MAX_SEEN + 20):
            provision.note_seen(_beacon(f"{i + 1:064x}"))
        seen = provision.load()["seen"]
        assert "e" * 64 in seen and "d" * 64 in seen and len(seen) <= provision.MAX_SEEN


# ---- the member proves itself before it hears the profile (audit followup 6) ----------------

def _record_claims(monkeypatch):
    seen = []
    real = provision.apply_claim

    def spy(cfg, req, addr):
        seen.append(req)
        return real(cfg, req, addr)
    monkeypatch.setattr(provision, "apply_claim", spy)
    return seen


def test_a_device_that_copied_a_key_id_never_receives_the_profile(lan, monkeypatch):
    L, A, B, loop, heard = lan
    with _at(L):
        k = provision.make_key("auto", auto=True, profile={"agent_name": "Secretname"})
    with _at(A):
        provision.adopt_key(k["text"])
    t = _scan(L, loop)["pi-kitchen"]
    seen = _record_claims(monkeypatch)
    monkeypatch.setattr(provision, "check_claim", lambda req, nonce: (True, "", "not-the-secret"))
    with pytest.raises(ValueError, match="does not really hold the enrolment key"):
        _enable(L, t, loop, profile={"agent_name": "Secretname"})
    assert not seen, "nothing was applied on the device"
    assert A["cfg"]["agent_name"] == "Aria" and not A["cfg"].get("setup_complete")


def test_a_code_machine_proves_it_knows_its_code_too(lan, monkeypatch):
    L, A, B, loop, heard = lan
    t = _scan(L, loop)["pi-kitchen"]
    seen = _record_claims(monkeypatch)
    monkeypatch.setattr(provision, "check_claim", lambda req, nonce: (True, "", "999999"))
    with pytest.raises(ValueError, match="could not prove it knows the code"):
        _enable(L, t, loop, code="123456" if _code(A) != "123456" else "654321")
    assert not seen
    with _at(L):
        assert not provision.was_enabled_here(t["fp"])


def test_the_real_claim_still_carries_the_profile_after_the_proof(lan):
    L, A, B, loop, heard = lan
    t = _scan(L, loop)["pi-kitchen"]
    r = _enable(L, t, loop, code=_code(A), profile={"agent_name": "Juniper"})
    assert r["ok"] and A["cfg"]["agent_name"] == "Juniper" and A["cfg"]["setup_complete"]


def test_a_machine_on_older_code_gets_a_sentence_not_a_hang(lan, monkeypatch):
    L, A, B, loop, heard = lan
    t = _scan(L, loop)["pi-kitchen"]
    real = provision.Door._dispatch

    async def old(self, req, addr, conn=None):     # an older Door: no steps in its hello
        out = await real(self, req, addr, conn)
        out.pop("steps", None)
        return out
    monkeypatch.setattr(provision.Door, "_dispatch", old)
    seen = _record_claims(monkeypatch)
    t0 = time.time()
    with pytest.raises(ValueError, match="runs an older Bento"):
        _enable(L, t, loop, code=_code(A))
    assert time.time() - t0 < 5 and not seen
