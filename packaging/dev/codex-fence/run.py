"""A mission on Codex CLI, walled off (agentos/netfence.py), live.

    .venv/bin/python packaging/dev/codex-fence/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home whose brain is Codex CLI (the real CLI, from npm), with
a stand-in Responses server as its model (fake_responses.py, through AGENTOS_CODEX_BASE). The
stand-in drives one mission turn: Codex's own shell tries to read a file in the person's
workspace and to reach a site on the internet, then Bento's own `save_report` runs through the
bridge, then `finish`. The run checks what the shell saw, that the gate wrote the step, that the
mission finished on Codex, and takes the Missions tab at 1440x900 and on a 390px phone.
TREE is the code to run (this checkout by default; run it from a frozen copy)."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/codex-fence")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, MPORT = 18894, 18895
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
SECRET = "the-quiet-plan-for-tuesday"

SEED = r'''
import json
from agentos import config as cfgmod, flows
from agentos.memory import Store
cfg = cfgmod.load_config()
store = Store()
flows.save(store, {"name": "fence-check", "description": "Writes a short report",
                   "mission": "Write a one-line report called fence and finish.",
                   "roster": [], "sinks": [],
                   "permissions": {"tools": [], "memory": "read-space",
                                   "own": {"tools": ["save_report"], "runs_per_day": 5}}})
store.db.execute("UPDATE flows SET job='custom' WHERE name='fence-check'")
store.db.commit()
print(json.dumps({"ok": True}))
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=60.0, every=0.5):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    work = home / "work"
    work.mkdir(parents=True)
    (work / "notes.txt").write_text(SECRET + "\n")
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(work), "engine": "codex",
        "default_model": "ollama/qwen3.5:9b", "providers": {"ollama": {"enabled": True}},
        "executors": {"claude_code": {"workspace": str(work)}, "codex": {"model": "gpt-5.1-codex"}},
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    steps = [["exec", {"cmd": f"cat {work}/notes.txt; echo HOME:; ls -a ~; "
                               "curl -s -m 5 -o /dev/null -w 'web=%{http_code}' https://example.com/; echo rc=$?"}],
             ["save_report", {"title": "fence", "content": "Codex ran this mission inside the fence."}],
             ["finish", {"summary": "Saved the report called fence."}]]
    (OUT / "steps.json").write_text(json.dumps(steps))
    log = OUT / "responses.log"
    log.unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               AGENTOS_CODEX_BASE=f"http://127.0.0.1:{MPORT}/v1", CODEX_API_KEY="stand-in",
               NO_PROXY="127.0.0.1,localhost", AGENTOS_CHROMIUM="/opt/pw-browsers/chromium-1243/chrome-linux64/chrome")
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    assert seeded.returncode == 0, seeded.stderr[-1500:]
    model = subprocess.Popen([PY, str(Path(__file__).parent / "fake_responses.py"), str(MPORT), str(log),
                              str(OUT / "steps.json")], env=env)
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        jobs = call("GET", "/api/jobs")
        note = (jobs.get("ready") or {}).get("note", "")
        print("  readiness:", note)
        check("Codex" in note and "qwen" not in note, "Missions say they run on Codex, not the old model")
        started = time.time()
        call("POST", "/api/flows/fence-check/run", {"surface": "gui"})
        run = wait(lambda: next((r for r in call("GET", "/api/fabric/runs?limit=20").get("runs", [])
                                 if r.get("flow") == "fence-check" and r.get("status") not in ("running", "")),
                                None), 150)
        print("  run:", json.dumps({k: (run or {}).get(k) for k in ("status", "output", "model")})[:400])
        check(bool(run) and run.get("status") == "ok", "the mission finished on Codex")
        lines = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        tools = lines[0]["tools"] if lines else []
        print("  Codex was offered:", tools)
        shell = lines[1]["outputs"][0] if len(lines) > 1 and lines[1]["outputs"] else ""
        print("  asking for a shell got:", shell[:300].replace("\n", " | "))
        check(not any(("exec" in t or "shell" in t or "web_search" in t or "view_image" in t
                       or "spawn_agent" in t) for t in tools),
              "Codex had no shell, web search, image reader or helpers of its own")
        check(SECRET not in shell, "nothing of the person's workspace came back")
        check(any("save_report" in t for t in tools) and any("finish" in t for t in tools),
              "it was offered Bento's tools over the bridge")
        audit = call("GET", f"/api/audit?since={started - 5}&limit=200").get("entries", [])
        saved = [a for a in audit if "save_report" in (a.get("resource") or "") and a.get("effect") == "allow"]
        print("  ledger:", [(a.get("principal_kind"), a.get("principal_name") or a.get("principal"), a.get("action"), a.get("effect"))
                            for a in audit if "save_report" in (a.get("resource") or "")][:3])
        check(bool(saved), "the gate decided its save_report and wrote it in the ledger")
        shots(note)
    finally:
        srv.terminate()
        model.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


def shots(note):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, vp, mob in (("desk", {"width": 1440, "height": 900}, False),
                              ("phone", {"width": 390, "height": 844}, True)):
            ctx = b.new_context(viewport=vp, device_scale_factor=2, is_mobile=mob, has_touch=mob,
                                reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
            pg.evaluate("() => openApp('jobs')")
            pg.wait_for_timeout(3000)
            got = pg.evaluate("() => { const w=[...document.querySelectorAll('.win')].pop(); return w ? w.innerText : '' }")
            got = next((ln for ln in got.splitlines() if "Missions run on" in ln), "")
            print(f"  {name} banner:", got[:200])
            pg.screenshot(path=str(OUT / f"codex-missions-{name}.png"))
            ctx.close()
        b.close()


if __name__ == "__main__":
    main()
