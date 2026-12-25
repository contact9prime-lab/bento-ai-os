"""Pictures of the small starter apps (server.STORE_TEMPLATES) for the Store, and Bento's own apps' first pictures.

    .venv/bin/python packaging/dev/sample-apps-pictures/starters.py

Photographs each template as its own window shows it and writes agentos/ui/assets/apps/starter-<id>.webp; copies
registry/apps/<slug>/media/shot-1.webp beside them. Run it after changing one of either."""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ["AGENTOS_HOME"] = tempfile.mkdtemp(prefix="starters-")
from agentos import apppic, server                                 # noqa: E402

OUT = ROOT / "agentos/ui/assets/apps"
OUT.mkdir(exist_ok=True)
T = server.STORE_TEMPLATES
# an app that opens empty is photographed with something in it, and a timer part-way
WITH = {"notes": "<script>document.getElementById('n').value='Saturday market\\n\\nAsk Bo about the van. Two tables, not three.\\nBring the small cards, the big ones didn\\u2019t sell.\\n\\nPrice the blue notebook at 240 and see.'</script>",
        "pomodoro": "<script>left=1094;draw()</script>", "calc": "<script>'48×12.5='.split('').forEach(press)</script>",
        "sysmon": "<script>tick=()=>{};setTimeout(()=>{g[0](23,'8 cores');g[1](61,'9.8 GB of 16.0 GB');g[2](44,'221 GB of 500 GB')},700)</script>"}
got = asyncio.run(apppic.take([server._compose_app_page(t["html"] + WITH.get(t["id"], ""), server.APP_RUNTIME % ("0" * 12, "none", "desktop", "m")) for t in T], "http://127.0.0.1:9"))
for t, data in zip(T, got):
    if data:
        (OUT / f"starter-{t['id']}.webp").write_bytes(data)
    print(t["id"], len(data))
for d in (ROOT / "registry/apps").iterdir():
    if (d / "media/shot-1.webp").is_file():
        # the registry's picture is the app in a window on a backdrop with a caption; a card shows the app itself
        subprocess.run(["convert", str(d / "media/shot-1.webp"), "-crop", "1120x700+240+262", "+repage", "-quality", "84", str(OUT / f"{d.name}.webp")], check=True)
shutil.rmtree(os.environ["AGENTOS_HOME"], ignore_errors=True)
