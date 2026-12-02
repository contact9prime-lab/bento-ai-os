"""An app installed from the registry and changed here is offered as a new version.

Reported as "I should be able to update the existing app in the registry; that option is not
coming if I have downloaded it or put it to the registry and changed it with my fixes". The
offer only knew apps published from this machine after the publish record was kept. Now an
install records its listing and publisher (`appupdates.record_installed`, `pin` keeps the
publisher), and an older install is read from its pin. A change to your own listing is offered
as its next version; a change to somebody else's is offered as a listing of your own, because
only its publisher signs theirs.
"""

from pathlib import Path

from agentos import appupdates, registryhub as hub

from test_registry_cloud import _signed_in
from test_registry_updates import HTML, Store, cat  # noqa: F401  (the fixture)

ROOT = Path(__file__).resolve().parent.parent


def _changed(st, aid, name):
    st.save(aid, name, HTML.replace("line 3<", "line three<"), "my fix to line 3")


def test_my_own_app_installed_on_another_machine_is_offered_its_next_version(cat):
    _signed_in(cat)                                   # publishes as "ada"
    st = Store()
    st.save("a1", "Moon Diary", HTML, "installed from the Bento Registry")
    appupdates.record_installed(st, "a1", "moon-diary", "1.2.0", "ada")
    assert appupdates.outdated(st) == [], "just installed: nothing to offer"
    _changed(st, "a1", "Moon Diary")
    o = appupdates.outdated(st)[0]
    assert o["slug"] == "moon-diary" and o["published"] == "1.2.0" and o["suggest"] == "1.2.1"
    assert o["installed"] and not o["fork"] and o["since"] == ["my fix to line 3"]


def test_somebody_elses_app_is_offered_as_a_listing_of_my_own(cat):
    _signed_in(cat)
    st = Store()
    st.save("a2", "Vedic Kundali", HTML, "installed")
    appupdates.record_installed(st, "a2", "vedic-kundali", "2.0.0", "bob")
    _changed(st, "a2", "Vedic Kundali")
    o = appupdates.offer_for(st, "a2")
    assert o["fork"] and o["from"] == "bob" and o["from_slug"] == "vedic-kundali"
    assert o["slug"] == "vedic-kundali-ada" and o["suggest"] == "1.0.0"
    assert "only they can update" in o["why"]


def test_an_install_from_before_the_record_is_read_from_its_pin(cat):
    _signed_in(cat)
    st = Store()
    st.save("a3", "Break Kart", HTML, "installed")
    cfg = {"registry": {hub.PINS_KEY: {"app/break-kart": {"version": "1.0.0", "app_id": "a3", "publisher": "ada"}}}}
    assert appupdates.outdated(st, cfg) == []
    _changed(st, "a3", "Break Kart")
    o = appupdates.outdated(st, cfg)[0]
    assert o["slug"] == "break-kart" and o["suggest"] == "1.0.1" and o["installed"]
    # publishing it makes the publish record the one that counts
    appupdates.record_published(st, "a3", "break-kart", "1.0.1")
    assert appupdates.outdated(st, cfg) == []


def test_a_pin_keeps_who_published_it():
    cfg = {}
    hub.pin(cfg, {"kind": "app", "slug": "x-app", "key_id": "k1", "sha256": "ab" * 32, "version": "1.0.0",
                  "name": "X", "publisher": "bob"}, app_id="a9")
    p = cfg["registry"][hub.PINS_KEY]["app/x-app"]
    assert p["publisher"] == "bob" and p["app_id"] == "a9"


def test_the_pin_route_records_the_install_and_the_studio_and_store_say_whose_it_is():
    src = (ROOT / "agentos/server.py").read_text()
    pin = src[src.index("async def api_hub_pin"):src.index("# ---- registries the person adds")]
    assert "appupdates.record_installed(" in pin
    ui = (ROOT / "agentos/ui/src/js/25c-regupdates.js").read_text()
    assert "Publish your version" in ui and "o.fork" in ui
    card = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert "rep.offer&&rep.offer.fork" in card
