"""The Store's small starter apps: one HTML file each in this folder, written to the app design kit's tokens so each
follows the person's theme. They were five strings in server.py with dark colours written in, and on the light theme
every new machine opens with (Porcelain) they were black boxes with unreadable words. Their pictures in the Store are
taken by packaging/dev/sample-apps-pictures/starters.py; run it after changing one."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPS = [{"id": i, "name": n, "icon": "", "desc": d, "html": (HERE / f"{i}.html").read_text(encoding="utf-8")} for i, n, d in (
    ("pomodoro", "Focus Timer", "Twenty-five minutes on, five off"),
    ("notes", "Quick Notes", "A page that saves itself, and sums itself up"),
    ("calc", "Calculator", "Sums, with the keyboard too"),
    ("worldclock", "World Clock", "What time it is there, and whether it's dark"),
    ("sysmon", "System Monitor", "How busy this computer is right now"))]
