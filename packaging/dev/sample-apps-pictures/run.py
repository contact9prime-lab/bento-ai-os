"""The registry pictures of Bento's own apps: an icon each and photographs of each app running.

    .venv/bin/python packaging/dev/sample-apps-pictures/run.py [SLUG ...]

A real server on a throwaway home installs each app from its package and photographs it with the
Store's own photographer (POST /api/store/registry/media/<id>/shots: the example pressed, its views,
the widget, each framed in Porcelain). The icon is icons/<slug>.svg drawn at 512px. Both land in
registry/apps/<slug>/media, and the packages are rebuilt so their manifests name the new pictures by
hash. Then `bento registry push app registry/apps/<slug>/<slug>.agentapp.json --version X` sends
them with the app. Pictures are WebP when Pillow is here, else PNG.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from agentos import apppublish, brand, sampleapps  # noqa: E402

PORT = int(os.environ.get("PORT", 8641))
BASE = f"http://127.0.0.1:{PORT}"


def call(method, path, body=None, timeout=600):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def icon(slug: str, dest: Path):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "i.html"
        page.write_text('<html><body style="margin:0;background:transparent">'
                        + (sampleapps.HERE / "icons" / f"{slug}.svg").read_text() + "</body></html>")
        subprocess.run([brand._chrome(), "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--default-background-color=00000000",
                        "--window-size=512,512", f"--screenshot={dest}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)


def smaller(png: bytes, dest: Path) -> Path:
    try:
        from io import BytesIO
        from PIL import Image
        out = dest.with_suffix(".webp")
        Image.open(BytesIO(png)).convert("RGB").save(out, "WEBP", quality=86, method=6)
        return out
    except ImportError:
        dest.with_suffix(".png").write_bytes(png)
        return dest.with_suffix(".png")


def main(slugs):
    home = Path(tempfile.mkdtemp(prefix="bento-pictures-"))
    (home / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True,
                                                  "permissions_migrated": True}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost")
    py = str(ROOT / ".venv/bin/python") if (ROOT / ".venv/bin/python").exists() else sys.executable
    srv = subprocess.Popen([py, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                            "--if-running", "fail"], env=env, cwd=str(ROOT),
                           stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/login", timeout=2)
                break
            except Exception:                                     # noqa: BLE001
                time.sleep(0.5)
        for slug in slugs:
            pkg = sampleapps.package(slug)
            st = call("POST", "/api/apps/import", {"package": pkg})
            granted = [f"{p['action']}|{p['resource']}" for p in pkg["manifest"]["permissions"]]
            aid = call("POST", f"/api/apps/import/{st['install_id']}/confirm", {"granted": granted})["id"]
            got = call("POST", f"/api/store/registry/media/{aid}/shots")
            if not got.get("ok"):
                print(f"✗ {slug}: {got.get('error') or got.get('why')}")
                continue
            dest = sampleapps.media_dir(slug)
            shutil.rmtree(dest, ignore_errors=True)
            dest.mkdir(parents=True)
            icon(slug, dest / "icon.png")
            kept = apppublish.media_dir(home, aid)
            for m in apppublish.listed_in(kept):
                if m["role"] == "shot":
                    smaller((kept / m["name"]).read_bytes(), dest / Path(m["name"]).stem)
            names = [p.name for p in sorted(dest.iterdir())]
            print(f"✓ {slug}: {', '.join(names)}")
    finally:
        srv.terminate()
        srv.wait(timeout=20)
        shutil.rmtree(home, ignore_errors=True)
    for p in sampleapps.build(slugs):
        print(f"✓ rebuilt {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:] or list(sampleapps.BY_SLUG))
