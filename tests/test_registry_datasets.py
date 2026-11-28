"""Datasets in the Bento Registry: rows, tags and the publisher's claims, asked and signed
(asked for as "post datasets with tags like stages and reports … very important to ask and say
the claims of the data and the data licence, also disclaimer")."""

import json
from pathlib import Path

from agentos import datapublish as dp
from agentos import registryhub as hub
from agentos import slm

SRC = Path(__file__).resolve().parent.parent / "agentos" / "ui" / "src" / "js"
GOOD = {"origin": "made-by-me", "personal": "none", "checked": "spot-checked", "licence": "CC-BY-4.0",
        "intended_use": "Teach a small model to sort support mail.", "rights": True}


def _dataset(tmp_path, rows=None, source="file", ref="mail.csv"):
    base, home = tmp_path / "train", tmp_path / "home"
    base.mkdir(); home.mkdir()
    meta = slm.add_dataset(base, "Support mail", rows or [{"prompt": "Refund please", "response": "billing"}], source, ref,
                           system="Sort each message into billing, bug or other.")
    return base, home, meta


def test_every_claim_is_asked_before_it_can_go(tmp_path):
    assert dp.problems(dp.clean_claims({})) == [
        "say where the data came from", "say whether it holds personal data", "say how it was checked",
        "choose the licence it's shared under", "say in a sentence what it's for",
        "confirm you have the right to share it under that licence"]
    assert dp.problems(dp.clean_claims(GOOD)) == []
    assert "name the AI model that wrote it" in dp.problems(dp.clean_claims({**GOOD, "origin": "ai-generated"}))


def test_a_licence_must_fit_its_source():
    src = {**GOOD, "origin": "public-source", "source": "https://huggingface.co/datasets/x/y"}
    assert any("share-alike" in p for p in dp.problems(dp.clean_claims({**src, "source_licence": "CC-BY-SA-4.0"})))
    assert dp.problems(dp.clean_claims({**src, "source_licence": "CC-BY-SA-4.0", "licence": "CC-BY-SA-4.0"})) == []
    assert any("non-commercial" in p for p in dp.problems(dp.clean_claims({**src, "source_licence": "cc-by-nc-4.0"})))
    assert any("isn't one Bento knows" in p for p in dp.problems(dp.clean_claims({**src, "source_licence": "other"})))
    assert dp.problems(dp.clean_claims({**src, "source_licence": "CC0-1.0", "licence": "CC-BY-4.0"})) == []


def test_no_personal_data_is_checked_against_the_rows():
    rows = [{"prompt": "Mail ada@acme.io about the refund", "response": "billing"}]
    assert any("row 1 has an email address" in p for p in dp.problems(dp.clean_claims(GOOD), rows))
    assert dp.problems(dp.clean_claims({**GOOD, "personal": "consented"}), rows) == []


def test_tags_are_a_closed_shape():
    tags, dropped = dp.clean_tags("Stage, reports, #training, no spaces allowed!, " + ",".join(f"t{i}" for i in range(9)))
    assert tags[:3] == ["stage", "reports", "training"] and len(tags) == dp.MAX_TAGS
    assert dropped


def test_the_package_carries_claims_disclaimer_and_bentos_terms(tmp_path):
    base, home, meta = _dataset(tmp_path)
    dp.keep(home, meta["id"], {"claims": GOOD, "tags": "training, reports"})
    pkg = dp.package(base, home, meta["id"])
    assert pkg["format"] == hub.KINDS["dataset"] and pkg["count"] == 1 and pkg["tags"] == ["training", "reports"]
    assert pkg["claims"]["licence"] == "CC-BY-4.0" and "as is" in pkg["disclaimer"]
    from agentos.apppublish import BENTO_CLAUSE
    assert pkg["bento_terms"] == BENTO_CLAUSE
    rep = hub.report("dataset", hub.text_of(pkg), pkg)
    assert rep["ok"], rep["blocking"]
    assert any(w.startswith("Licence: Creative Commons Attribution 4.0") for w in rep["claims_words"])


def test_missing_claims_block_the_publish(tmp_path):
    base, home, meta = _dataset(tmp_path)
    pkg = dp.package(base, home, meta["id"])
    rep = hub.report("dataset", hub.text_of(pkg), pkg)
    assert not rep["ok"] and all(b["what"].startswith("the claims aren't complete") for b in rep["blocking"])


def test_a_synthetic_dataset_suggests_its_model_and_a_hub_one_its_source(tmp_path):
    assert dp.suggest({"source": "synthetic", "ref": "claude-code/claude-fable-5-2"})["model"] == "claude-code/claude-fable-5-2"
    s = dp.suggest({"source": "hub", "ref": "org/data"})
    assert s["origin"] == "public-source" and s["source"].endswith("/datasets/org/data")


def test_an_installed_dataset_is_read_field_by_field():
    rows, why = dp.read_package({"format": dp.FORMAT, "rows": [{"prompt": "a", "response": "b"}, {"prompt": 3}, "x"]})
    assert rows == [{"prompt": "a", "response": "b"}] and not why
    assert dp.read_package({"format": "nope"})[1]


def test_the_card_asks_and_the_install_asks_for_the_licence():
    js = (SRC / "25b-registry.js").read_text()
    assert "function regClaimsPaint" in js and "dc-rights" in js and "reg-acc" in js and "'dataset'" in js
    assert hub.parse_ref("dataset/support-mail@1.0.0") == ("dataset", "support-mail", "1.0.0")
