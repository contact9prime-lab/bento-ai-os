"""A free Groq key, added under Settings → Voice → Listening, hears. Live, on a throwaway home.

    .venv/bin/python packaging/dev/hear-free/run.py OUT_DIR [TREE]

A real `bento serve` whose brain is an agent app (Claude Code), with nothing that can hear, and
the brain-setup stand-in (packaging/dev/brain-setup/fake_ai.py) as Groq: it checks keys on the real
paths (AGENTOS_KEYCHECK_BASE) and answers /openai/v1/audio/transcriptions. Through the page: the
deaf sentence (with the agent app named), the key typed into the one key box, Use it; then the line
says Groq, the brain is the same, and a recording sent to /api/speech/hear comes back as words.
Screenshots at 1440x900 and 390px. Prints FINDINGS (empty when it works).
"""
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

OUT = Path(sys.argv[1])
TREE = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[3]
OUT.mkdir(parents=True, exist_ok=True)
PORT, AI = 18931, 18932
BASE = f"http://127.0.0.1:{PORT}"
PY = sys.executable
STANDIN = "good" + "-standin" * 5            # long enough to be taken as a key, shaped like none
FINDINGS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FINDINGS.append(what)


def wait(url):
    for _ in range(300):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:                                               # noqa: BLE001
            time.sleep(0.3)
    raise SystemExit(f"{url} never answered")


def get(path):
    return json.loads(urllib.request.urlopen(BASE + path, timeout=10).read())


def wav_bytes(seconds=1.0):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x01" * int(16000 * seconds))
    return b.getvalue()


# The voice panel with Chromium's fake microphone (a beep each second): a stand-in for the browser's
# recogniser decides what the browser's service does. `mode` "quiet" never answers, so the wave is
# all there is; "refuse" fails with service-not-allowed, as Safari does with Dictation off.
SR_STUB = """
(() => { const mode = %s;
  class SR { constructor(){ this.lang=''; } start(){ window.__srStarts=(window.__srStarts||0)+1;
      if (mode === 'refuse') setTimeout(() => { this.onerror && this.onerror({error:'service-not-allowed'});
                                              this.onend && this.onend(); }, 150);
      if (mode === 'blocked') setTimeout(() => { this.onerror && this.onerror({error:'not-allowed'});
                                               this.onend && this.onend(); }, 150); }
    stop(){ this.onend && this.onend(); } abort(){} }
  window.SpeechRecognition = SR; window.webkitSpeechRecognition = SR; })();
"""


def voice_panel(p):
    b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
    for mode in ("quiet", "blocked", "refuse"):
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                            reduced_motion="reduce", permissions=["microphone"])
        ctx.add_init_script(SR_STUB % json.dumps(mode))
        pg = ctx.new_page()
        pg.goto(BASE + "/")
        pg.wait_for_function("() => typeof jarvisMode === 'function'", timeout=30000)
        pg.wait_for_timeout(2500)
        pg.evaluate("() => { const o=document.getElementById('ob-wiz'); if(o) o.remove() }")
        pg.evaluate("() => jarvisMode(true)")
        if mode == "quiet":
            pg.wait_for_timeout(2600)
            top = pg.evaluate("() => Math.max(...JWAVE.levels)")
            check(top > 0.05, f"the wave rises with the fake microphone's beep (loudest {top:.2f})")
            check(pg.evaluate("() => getComputedStyle(document.getElementById('j-wave')).display") == "block",
                  "the wave is shown while listening")
            pg.screenshot(path=str(OUT / "voice-wave-desk.png"))
        elif mode == "blocked":
            pg.wait_for_timeout(1500)
            said = pg.inner_text("#j-reply")
            check("microphone is blocked" in said, f"a blocked microphone is said ({said[:60]!r})")
            check(pg.evaluate("() => JARVIS.phase") == "idle", "and it stops listening instead of looping")
            starts = pg.evaluate("() => window.__srStarts")
            check(starts == 1, f"the recogniser isn't restarted in silence ({starts} starts)")
            pg.screenshot(path=str(OUT / "voice-blocked-desk.png"))
        else:
            pg.wait_for_function("() => document.getElementById('j-transcript').textContent.length > 0",
                                 timeout=30000)
            said = pg.inner_text("#j-transcript")
            check(said == "Bento, what time is it", f"Groq takes over when the browser's service is off ({said!r})")
        ctx.close()
    b.close()


home = OUT / "home"
shutil.rmtree(home, ignore_errors=True)
(home / "work").mkdir(parents=True)
(home / "config.json").write_text(json.dumps({
    "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
    "engine": "claude-code", "default_model": "ollama/none", "workspace": str(home / "work"),
    "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
    "providers": {"groq": {"enabled": False, "api_key": "", "base_url": f"http://127.0.0.1:{AI}/openai/v1"}}}))
env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
           NO_PROXY="127.0.0.1,localhost", AGENTOS_NO_ACCOUNT_STEP="1",
           AGENTOS_KEYCHECK_BASE=f"http://127.0.0.1:{AI}")
procs = [subprocess.Popen([PY, "-c", f"import sys,uvicorn;sys.path.insert(0,{str(TREE / 'packaging/dev/brain-setup')!r});"
                           f"import fake_ai;uvicorn.run(fake_ai.make_app(),port={AI},log_level='error')"], env=env)]
procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                              stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT))
try:
    wait(BASE + "/api/platform")
    before = get("/api/face")["hear"]
    check(before["engine"] == "", "nothing hears before the key")
    check("free Groq or Gemini key" in before["line"], "the deaf sentence offers a free key")
    check("Claude Code can't turn speech into words" in before["line"], "it says the agent app can't hear")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()

        def open_listening(pg):
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(2500)
            pg.evaluate("() => { const o=document.getElementById('ob-wiz'); if(o) o.remove() }")
            pg.evaluate("() => placeSettings('voice','Listening')()")
            pg.wait_for_selector("#s-hear-keng", timeout=15000)
            pg.evaluate("() => document.getElementById('s-hear').scrollIntoView({block:'start'})")
            pg.wait_for_timeout(800)

        # the phone first: once the desk saves the key, nothing needs fixing and the form goes
        for name, args in (("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                          is_mobile=True, has_touch=True)),
                           ("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2))):
            ctx = b.new_context(reduced_motion="reduce", **args)
            pg = ctx.new_page()
            open_listening(pg)
            opts = pg.eval_on_selector_all("#s-hear-keng option", "els => els.map(e => e.textContent)")
            check(opts[:2] == ["Groq (free)", "Gemini (free)"], f"{name}: Groq and Gemini come first ({opts[:2]})")
            pg.screenshot(path=str(OUT / f"hear-free-key-before-{name}.png"))
            if name == "desk":
                pg.fill("#s-hear-key", STANDIN)
                t0 = time.time()
                pg.click("#s-hear-keygo")
                pg.wait_for_function("() => (document.getElementById('toasts')||{}).innerText", timeout=15000)
                print("  toast:", pg.evaluate("() => document.getElementById('toasts').innerText").strip())
                try:
                    pg.wait_for_function("() => !document.getElementById('s-hear-keng')", timeout=20000)
                except Exception:                                       # noqa: BLE001
                    print("  page said:", pg.evaluate("() => (document.getElementById('toasts')||{}).innerText"))
                    raise
                print(f"  checked and saved in {time.time() - t0:.1f}s")
                pg.wait_for_timeout(800)
                pg.evaluate("() => document.getElementById('s-hear').scrollIntoView({block:'start'})")
                pg.wait_for_timeout(500)
                pg.screenshot(path=str(OUT / "hear-free-key-after-desk.png"))
                line = pg.inner_text("#s-hear")
                check("Speech is understood by Groq" in line, "Settings says Groq hears now")
            ctx.close()
        b.close()
        voice_panel(p)

    after = get("/api/face")["hear"]
    check(after["engine"] == "groq", f"the machine hears with Groq ({after['engine']!r})")
    cfg = json.loads((home / "config.json").read_text())
    check(cfg.get("default_model") == "ollama/none" and cfg.get("engine") == "claude-code",
          "the brain is the same as before")
    check(STANDIN not in (home / "config.json").read_text(), "the key isn't in config.json in clear")
    t0 = time.time()
    req = urllib.request.Request(BASE + "/api/speech/hear?lang=en-GB", data=wav_bytes(), method="POST",
                                 headers={"Content-Type": "audio/wav"})
    heard = json.loads(urllib.request.urlopen(req, timeout=30).read())
    print(f"  heard in {(time.time() - t0) * 1000:.0f} ms: {heard}")
    check(heard.get("text") == "Bento, what time is it", "a recording comes back as words")
finally:
    for pr in procs:
        pr.terminate()
    for pr in procs:
        try:
            pr.wait(20)
        except Exception:                                               # noqa: BLE001
            pr.kill()
print("FINDINGS", FINDINGS)
