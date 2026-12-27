"""A reply's numbered points keep their numbers when something stands between them. Seen in a goal's chat: three questions,
each with its answers under it, read 1, 1 and 1."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

CORE = (Path(__file__).parent.parent / "agentos/ui/src/js/00-core.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_points_with_answers_under_them_keep_their_numbers():
    fn = re.search(r"^function md\(src\)\{.*?^\}", CORE, re.S | re.M).group(0)
    esc = "const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');"
    src = "1. First\n\n   - a\n   - b\n\n2. Second\n\n   - c\n\n3. Third\n4. Fourth"
    r = subprocess.run(["node", "-e", f"{esc}\n{fn}\nconsole.log(md({json.dumps(src)}))"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert re.findall(r"<ol[^>]*>", r.stdout) == ["<ol>", '<ol start="2">', '<ol start="3">']
