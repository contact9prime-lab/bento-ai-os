"""A company is managed where it is seen: the Spaces app draws each company with its people, and an
agent's model is chosen on its card.

Asked for as "Spaces / Companies, we need to start thinking like it's one, I should be able to manage
agents from there", "I can't even understand it is a company … exporting the company and importing from
the registry should be possible from there", "for the agents why can't I change the model", and "when I
click the model on the top it opens the executor but it should open the main agent"."""
from pathlib import Path

from agentos import company, memory

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def _store(tmp_path):
    s = memory.Store(str(tmp_path / "a.db"))
    for n, soul in (("maya", "Leads research.\nMore"), ("omar", "Reads data."), ("quill", "Writes notes.")):
        s.save_subagent({"name": n, "soul": soul})
    return s


def test_people_view_puts_each_person_in_their_department(tmp_path):
    s = _store(tmp_path)
    cfg = {"company": {"id": "hc01", "name": "Commons", "about": "A council."},
           "office": {"style": "night", "departments": [
               {"name": "Research", "color": "sky", "lead": "maya", "members": ["maya", "omar"],
                "titles": {"omar": "Data analyst"}}]}}
    v = company.people_view(cfg, s)
    c = v["companies"][0]
    assert c["name"] == "Commons" and c["look"]["accent"]            # drawn in its office's colours
    d = c["departments_list"][0]
    assert [p["name"] for p in d["people"]] == ["maya", "omar"]
    assert d["people"][0]["head"] is True and d["people"][0]["about"] == "Leads research."
    assert d["people"][1]["title"] == "Data analyst"
    assert [f["name"] for f in v["free"]] == ["quill"]               # the rest are in no company
    assert company.detail(cfg, s)["look"]["accent"]                  # Settings draws the same band


def test_the_companies_app_manages_companies_and_their_people():
    page, js = (JS / "12c-companies.js").read_text(), (JS / "12a-spaces.js").read_text()
    assert "/api/companies/people" in page and "kRooms(" in page      # a company is its departments and the people in them
    assert "agentEdit(p.name)" in page                               # a tap on a person opens its editor
    assert "regPublishFrom('company'" in page and "REG.kind='company'" in js   # share and get
    assert "spcoNew()" in page and "COSET.adding=true" in js
    # placeSettings returns the door; a button must open it, not only make it
    assert "placeSettings('companies',sub)()" in page
    subs = (JS / "11l-setsubs.js").read_text()
    import re
    names = set(re.findall(r"\['([^']+)','", subs[subs.index("companies:["):subs.index("network:[")]))
    for want in re.findall(r"to\('([^']+)'\)", page):
        assert want in names, want
    settings = (JS / "11k-companies.js").read_text()
    assert "coSetBand(box,d)" in settings and "regPublishFrom('company'" in settings


def test_an_agents_brain_is_chosen_on_its_card():
    js = (JS / "11e-hands.js").read_text()
    assert "agBrainPick(a)" in js and "/brain',{method:'PUT'" in js
    assert '"pin": str(d.get("model") or "")' in (ROOT / "agentos/agentmap.py").read_text()


def test_the_brain_chip_opens_the_lead_agent():
    js = (JS / "10-chat.js").read_text()
    assert "function openModelSettings(){placeSettings('agent','Lead agent')()}" in js
