"""The lead's other self, live: a real server on a throwaway home, a stand-in lead, and the twin
on the agent CLI installed here (Claude Code). Settings → Agents shows the Other self row; the
twin is set from it; "@both …" hands the question to the twin and shows both answers.

    .venv/bin/python packaging/dev/twin/run.py OUT_DIR
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18891, 18892
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/twin")
OUT.mkdir(parents=True, exist_ok=True)


def up(home: Path):
    import shutil
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "autonomy": "full",
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{S.BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    (home / "soul.md").write_text("Calm and careful. Plain about risk, and never promises a return.")
    env = S.env_for(home)
    (home / "logs").mkdir()
    procs = [subprocess.Popen([S.PY, str(Path(__file__).parent / "brain.py"), str(S.BRAIN)], env=env,
                              stdout=open(home / "logs/brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([S.PY, "-m", "agentos", "serve", "--port", str(S.PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=ROOT,
                              stdout=open(home / "logs/server.log", "w"), stderr=subprocess.STDOUT)]
    S.wait_up(f"http://127.0.0.1:{S.PORT}/api/platform")
    return procs, f"http://127.0.0.1:{S.PORT}"


async def run(base):
    from playwright.async_api import async_playwright
    seen = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            await S.boot(p, base)
            await p.evaluate("()=>placeSettings('agent','Lead agent')()")
            await p.locator("#s-twin select#twin-engine").wait_for(timeout=20000)
            if name == "desk":
                await p.select_option("#s-twin #twin-engine", "claude-code")
                await p.locator("#s-twin #twin-opinion").wait_for(timeout=20000)
            await p.wait_for_timeout(900)
            seen[name + "_words"] = await p.locator("#s-twin .twin-words").text_content()
            await S.shot(p, OUT / f"twin-settings-{name}.png", "#s-twin")
            if name == "desk":
                await p.evaluate("()=>{[...WM.wins.values()].forEach(w=>{try{closeWin(w)}catch(e){}});openApp('chat');setTimeout(()=>{try{newChat()}catch(e){}},500)}")
                await p.wait_for_timeout(1800)
                await p.evaluate("t=>{input.value=t;send()}", "@both Should I size up the momentum strategy now?")
                await p.wait_for_timeout(90000 if False else 1000)
                for _ in range(120):
                    done = await p.evaluate("()=>!running")
                    if done:
                        break
                    await p.wait_for_timeout(1000)
                await p.wait_for_timeout(1500)
                seen["feed"] = (await p.locator("#feed").inner_text())[-1500:]
                await S.shot(p, OUT / f"twin-both-{name}.png")
            await ctx.close()
        await b.close()
    return seen


procs, base = up(OUT / "home")
try:
    res = asyncio.run(run(base))
    res["cli"] = subprocess.run([S.PY, "-m", "agentos", "twin"], env=S.env_for(OUT / "home"), cwd=ROOT,
                                capture_output=True, text=True).stdout
    print(json.dumps(res, indent=1))
finally:
    S.down(procs)
