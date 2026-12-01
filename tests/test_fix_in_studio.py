"""What the registry's check found in an app, fixed in App Studio.

Asked for with a screenshot of the Store's publish report ("The app scan has notes", "AI security
review: Has concerns"): "we should get an option to fix these and see these in App Studio itself".
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_reports_findings_become_problems_rows():
    src = (JS / "26d-studio-regcheck.js").read_text()
    fn = src[src.index("function regFindings("):src.index("/* The Store's button")]
    rep = {"blocking": [], "warnings": [{"what": "a phone number", "line": 4, "excerpt": "360…80"}],
           "security": {"findings": [{"line": 1601, "note": "fetches web pages through the agent"}],
                        "ai": {"model": "claude-code/claude-opus-5-5", "findings": [
                            {"severity": "high", "line": 156, "note": "code packed into an unreadable block"},
                            {"severity": "medium", "line": 156, "note": "asks to fetch from any address"}]}}}
    out = subprocess.run(["node", "-e", fn + f"\nconsole.log(JSON.stringify(regFindings({json.dumps(rep)})))"],
                         capture_output=True, text=True, check=True).stdout
    rows = json.loads(out)
    assert [r["severity"] for r in rows] == ["contract", "polish", "broken", "contract"]
    assert rows[0]["line"] == 4 and "360…80" in rows[0]["message"]
    assert rows[2]["from"].startswith("AI review (claude-code/claude-opus-5-5)")
    assert json.loads(subprocess.run(["node", "-e", fn + "\nconsole.log(JSON.stringify(regFindings({})))"],
                                     capture_output=True, text=True, check=True).stdout) == []


def test_the_store_offers_it_and_app_studio_shows_them_in_problems():
    reg = (JS / "25b-registry.js").read_text()
    check = reg[reg.index("async function regCheck()"):]
    assert "regFindings(r).length" in check and "Fix these in App Studio" in check
    assert "fx.onclick = ()=>regFixInStudio(item, r)" in check
    assert "!String(item).startsWith('sample:')" in check, "Bento's own samples are not edited here"
    studio = (JS / "26-studio.js").read_text()
    probs = studio[studio.index("function studioProblemsPaint()"):][:1400]
    assert "studioRegProbsHTML()" in probs and "probs.length+reg" in probs, "listed and counted with the rest"
    src = (JS / "26d-studio-regcheck.js").read_text()
    assert "STUDIO.sel = aid; STUDIO.tab = 'problems'" in src
    fix_all = src[src.index("function studioRegFixAll()"):][:400]
    assert "studioRegAsk(got.items)" in fix_all and "studioBuild()" in fix_all, "Fix all of these asks the builder"
    assert "Keep everything else the same" in src
