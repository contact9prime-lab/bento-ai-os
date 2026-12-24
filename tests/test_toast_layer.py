"""A toast is read above a dialog.

Reported as "toasts do not appear on top when adding the agent to a company": the people
dialog's backdrop (.dlg-scrim) sat on layer 12000 and the toasts on 11000, so the "✓ is in
Sales" said while that dialog was open landed under its blur. A floating approval card is
the same kind of thing and went under it too.
"""
import re
from pathlib import Path

CSS = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "css"


def _z(text, selector):
    m = re.search(re.escape(selector) + r"\{[^}]*?z-index:(\d+)", text)
    assert m, selector
    return int(m.group(1))


def test_what_pops_up_sits_above_a_dialogs_backdrop():
    motion = (CSS / "13-motion.css").read_text()
    panels = (CSS / "10-panels.css").read_text()
    # toasts, a floating approval and Bento's cards are one column now (#pops), with one layer
    assert _z(motion, "#pops") > _z(motion, ".dlg-scrim")
    assert _z(motion, "#pops") > _z(panels, ".wiz")                   # and the setup wizard
    assert "#pops>.ap-float{order:1}" in motion                       # the question on top
