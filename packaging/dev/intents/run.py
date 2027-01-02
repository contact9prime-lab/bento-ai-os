"""One sentence to a working setup, run once from start to finish and photographed.

    .venv/bin/python packaging/dev/intents/run.py OUT_DIR

`bento intent` is typed into a real terminal (a pty) on a throwaway home: the questions are
answered, the plan is read, and a yes sets it up. Then a real `bento serve` on that same home shows
what was made (shots.js, with the session's own Playwright): the desktop, the goal, the company, its missions (all off) and the ledger, at
1440x900 and on a 390px phone. Nothing here touches this machine's own Bento.
"""
import html
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PY = sys.executable
PORT, BRAIN = 8781, 8782
SAID = "I'm a freelance marketer and I want more clients"
SIZES = (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True)))


def env_for(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1",
               NO_PROXY="127.0.0.1,localhost", COLUMNS="110", TERM="dumb")
    return env


def seed(home: Path):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "default_model": "custom/fake-1", "workspace": str(home / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))


def typed(home: Path, args, answers) -> str:
    """Run `bento <args>` in a pty, answering each prompt as a person would. Returns the screen."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(ROOT)
        os.execve(PY, [PY, "-m", "agentos", *args], env_for(home))
    out, left, end = b"", list(answers), time.time() + 180
    asked = 0
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.5)
        if r:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        else:
            tail = out[asked:].decode("utf-8", "replace").rstrip(" ")
            if left and re.search(r"(Enter for \d+\]|\[y/N\])$", tail):
                asked = len(out)
                os.write(fd, (left.pop(0) + "\n").encode())
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass
    return out.decode("utf-8", "replace").replace("\r\n", "\n")


def plain(home: Path, args) -> str:
    r = subprocess.run([PY, "-m", "agentos", *args], cwd=ROOT, env=env_for(home), capture_output=True,
                       text=True, timeout=180)
    return r.stdout + r.stderr


def terminal(home: Path, out: Path):
    parts = [("bento intent \"" + SAID + "\"", typed(home, ["intent", SAID], ["", "", "", "y"])),
             ("bento intent show", plain(home, ["intent", "show"])),
             ("bento goals", plain(home, ["goals"])),
             ("bento job list", plain(home, ["flow", "list"]))]
    pages = []
    for i, (cmd, text) in enumerate(parts, 1):
        text = "\n".join(x for x in text.split("\n") if "UV_NATIVE_TLS" not in x)
        (out / f"intent-e2e-terminal-{i}.txt").write_text(f"$ {cmd}\n{text}")
        page = ("<html><body style='margin:0;background:#0d1117'><pre style=\"margin:0;padding:22px 26px;"
                "font:13px/1.5 'DejaVu Sans Mono',monospace;color:#e6edf3;white-space:pre-wrap;width:1040px\">"
                "<span style='color:#7ee787'>$ " + html.escape(cmd) + "</span>\n" + html.escape(text)
                + "</pre></body></html>")
        f = out / f"intent-e2e-terminal-{i}.html"
        f.write_text(page)
        pages.append(f)
    return pages


def wait_up(url, t=90):
    end = time.time() + t
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:                                            # noqa: BLE001
            time.sleep(0.4)
    raise SystemExit(f"{url} never answered")


def up(home: Path):
    env = env_for(home)
    logs = home / "logs"
    logs.mkdir(exist_ok=True)
    procs = [subprocess.Popen([PY, str(ROOT / "packaging/dev/sample-apps-e2e/brain.py"), str(BRAIN)], env=env,
                              stdout=open(logs / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=ROOT,
                              stdout=open(logs / "server.log", "w"), stderr=subprocess.STDOUT)]
    wait_up(f"http://127.0.0.1:{PORT}/api/platform")
    return procs, f"http://127.0.0.1:{PORT}"


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


def get(base, path):
    return json.loads(urllib.request.urlopen(base + path, timeout=30).read())


def gid(base):
    return (get(base, "/api/goals").get("goals") or [{}])[0].get("id", "")


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="bento-intent-")) / "home"
    seed(home)
    pages = terminal(home, out)
    procs, base = up(home)
    try:
        grants = get(base, "/api/grants")
        print("grants written by a person or a definition:",
              len([g for g in (grants.get("grants") if isinstance(grants, dict) else grants) or []
                   if g.get("source") in ("user", "definition")]))
        flows = get(base, "/api/flows")
        flows = flows.get("flows") if isinstance(flows, dict) else flows
        print("missions:", len(flows), "switched on:", len([f for f in flows if f.get("enabled")]))
        r = subprocess.run(["node", str(Path(__file__).with_name("shots.js")), base, str(out), gid(base),
                            *[str(f) for f in pages]], capture_output=True, text=True, timeout=500)
        print(r.stdout.strip(), r.stderr.strip()[-800:])
    finally:
        down(procs)
    print("wrote", sorted(x.name for x in out.glob("intent-e2e-*.png")))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "intent-shots"))
