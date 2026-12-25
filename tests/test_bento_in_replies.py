"""A model reads "Bento", never "AgentOS", and a security notice stays out of unrelated answers.
Reported with a reply that named "AgentOS" to somebody who had only seen Bento, and a weather answer
that ended on a security alert about something else."""
from pathlib import Path

from agentos import brand, secevents


def test_the_old_name_is_translated_where_text_leaves_for_a_model(tmp_path):
    assert brand.words("You are answering inside AgentOS.") == "You are answering inside Bento."
    assert brand.words("") == "" and brand.words("agentos/tools.py") == "agentos/tools.py"
    from agentos import executors
    path = executors._private_file(str(tmp_path), "context.md", "AgentOS owns the screen.")
    assert Path(path).read_text() == "Bento owns the screen."
    # a settings file keeps its bytes: only prompts are translated
    path = executors._private_file(str(tmp_path), "x.json", '{"a": "AgentOS"}')
    assert "AgentOS" in Path(path).read_text()
    env = executors.Envelope(workspace=str(tmp_path), engine="codex", context="AgentOS has a team.")
    prompt = executors._prompt_for("hello AgentOS", env)
    assert "Bento has a team." in prompt and "from Bento" in prompt
    assert prompt.endswith("hello AgentOS")          # the person's own words are left alone


def test_a_folder_that_is_really_called_that_keeps_its_name():
    from agentos import brand
    said = brand.words("an AgentOS app in ~/AgentOS and /home/ada/AgentOS/x, AgentOS.app. AgentOS is")
    assert said == "a Bento app in ~/AgentOS and /home/ada/AgentOS/x, AgentOS.app. Bento is"


def test_the_lead_and_its_tools_read_bento():
    src = (Path(__file__).resolve().parents[1] / "agentos" / "agent.py").read_text()
    assert "return brand.words((base" in src
    assert "def _tools_offered(self)" in src and "brand.words(t[\"description\"])" in src


def test_a_security_notice_is_not_added_to_an_answer_about_something_else():
    secevents.forget_for_tests()
    try:
        secevents.flag("integrity.changed", "x", source="test")
    except Exception:
        pass
    note = secevents.agent_note()
    if note:
        assert "Do not add it to an answer about something else" in note
        assert "Mention it to the person." not in note
    src = (Path(__file__).resolve().parents[1] / "agentos" / "secevents.py").read_text()
    assert "Mention it to the person." not in src
    secevents.forget_for_tests()


def test_the_connections_tab_says_an_agent_app_is_shown_not_paused():
    from agentos import netwatch
    assert "shown, not paused" in netwatch.MODE_WORDS["ask"]
    js = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/27d-netwatch.js").read_text()
    assert "Shown, not paused" in js and "function nwShownWhy" in js


def test_the_old_name_is_on_no_screen():
    """"AgentOS" was still the title of the manual, a line in Logs and Model Manager, and most of the terminal's
    sentences. It stays only where it is part of an address: a folder, a header, a file that exists on people's machines."""
    import ast
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    word = re.compile(r"(?<![\w/~\-.\"'])AgentOS(?!\w|/|\.(?:app|lnk|desktop|py|md)\b)")
    quiet = {"brand.py", "compositor.py", "shellhost.py", "session.py", "notifications.py", "linux_hosted.py"}      # names the machine matches on, or files they write
    bad = []
    for p in sorted((root / "agentos").rglob("*.py")):
        if p.name in quiet:
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and n.body and isinstance(n.body[0], ast.Expr)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and n.value != "AgentOS":
                bad += [f"{p.name}:{n.lineno} {ln.strip()[:80]}" for ln in n.value.split("\n") if word.search(ln) and "=====" not in ln and "/*" not in ln and "CFBundle" not in ln]
    for p in (root / "docs").glob("*.md"):
        bad += [f"{p.name} {ln[:80]}" for ln in p.read_text(encoding="utf-8").splitlines() if word.search(ln.replace("`", ""))]
    assert not bad, bad[:10]
