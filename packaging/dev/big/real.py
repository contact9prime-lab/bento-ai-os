"""One question, all the way to a BIG picture, with real Claude Code.

    DOES_PORT=8701 .venv/bin/python packaging/dev/big/real.py --out DIR --say "How deep is the ocean, really?"
    DOES_PORT=8702 .venv/bin/python packaging/dev/big/real.py --out DIR --mission [class|photos]   # a mission four weeks in, or one near its end

Run it from a frozen copy of the tree. It asks in chat, reads whether Bento answered in words first and
offered, says yes, and follows the making line by line. What came out (every try, the scene's code and the
finished pictures) is in DIR/home/stage-big/<id>. The last line is the time, the tries and the tokens.
"""
import asyncio
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
import run as does  # noqa: E402

SAY = sys.argv[sys.argv.index("--say") + 1] if "--say" in sys.argv else ""


def mission() -> dict:
    """The pottery class mission missions-alone lives on a turned clock, then its “See it BIG”."""
    import re
    import subprocess
    seed = re.search(r"SEED = r'''(.*?)'''", (ROOT / "packaging/dev/missions-alone/run.py").read_text(encoding="utf-8"), re.S).group(1)
    out = subprocess.run([sys.executable, "-c", seed], cwd=ROOT, env={**os.environ, "AGENTOS_HOME": str(does.HOME), "PYTHONPATH": str(ROOT)}, capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(out.stderr[-1500:])
    return does.api("/api/stage/big", {"mission": json.loads(out.stdout.strip().splitlines()[-1])[sys.argv[sys.argv.index("--mission") + 1] if sys.argv[-1] != "--mission" else "class"]})["big"]


async def main():
    import websockets
    srv = does.up()
    t0 = time.time()
    try:
        if not SAY:
            p = mission()
        else:
            async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
                cid = does.api("/api/conversations", {"title": "New chat"})["id"]
                r = await does.turn(ws, cid, SAY, limit=300)
                print(f"chat {r['seconds']} s, first sign {r['first_s']} s, tools {r['tools']}, errors {r['errors']}\n  > " + r["said"].replace("\n", "\n  > "), flush=True)
                pics = does.api(f"/api/stage/big?conversation={cid}")["pictures"]
                if not pics:
                    print("NOTHING WAS OFFERED")
                    return
                p = pics[-1]
        print(f"{p['id']} {p['state']}: {p['question']}\n  facts: " + "; ".join(f"{f['label']}={f['value']}" for f in p.get("facts") or []), flush=True)
        if p["state"] == "offered":
            does.api(f"/api/stage/big/{p['id']}/start", {})
        seen = 0
        while True:
            p = does.api(f"/api/stage/big/{p['id']}")["big"]
            for x in (p.get("lines") or [])[seen:]:
                print(f"  {x['at'] - t0:6.0f} s  {x['text']}", flush=True)
            seen = len(p.get("lines") or [])
            if not p["busy"]:
                break
            await asyncio.sleep(2)
        print(json.dumps({k: p.get(k) for k in ("state", "point", "world", "error", "seconds", "tries", "tokens", "cost_usd", "shots", "missed")}, indent=1), flush=True)
    finally:
        srv.terminate()
        srv.wait(20)


asyncio.run(main())
