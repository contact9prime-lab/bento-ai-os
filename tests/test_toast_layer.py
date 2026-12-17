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


def test_toasts_and_a_floating_approval_sit_above_a_dialogs_backdrop():
    motion = (CSS / "13-motion.css").read_text()
    chat = (CSS / "09-chat-team-docs.css").read_text()
    panels = (CSS / "10-panels.css").read_text()
    scrim = _z(motion, ".dlg-scrim")
    assert _z(motion, "#toasts") > scrim
    assert _z(chat, ".approval.ap-float") > scrim
    assert _z(chat, ".approval.ap-float") > _z(motion, "#toasts")      # above the toast stack
    assert _z(motion, "#toasts") > _z(panels, ".wiz")                   # and the setup wizard
