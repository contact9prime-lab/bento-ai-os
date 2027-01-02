"""Setup's first question on a brand new machine, walked in the page and photographed.

    .venv/bin/python packaging/dev/intents/onboard.py OUT_DIR

A real `bento serve` on a throwaway home that has a brain and nothing else. The sentence is typed,
the ready setup lights up, Start shows the questions and the card, and Set it up makes it. With SAID, KIND and TAG in
the environment it walks a sentence no ready setup fits: setup asks which kind of work, then what to make first. At
1440x900 and on a 390px phone, each on a fresh home. Nothing here touches this machine's own Bento.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run as R                                                       # noqa: E402


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for name in (sys.argv[2:] or ["desk", "phone"]):
        home = Path(tempfile.mkdtemp(prefix="bento-onboard-")) / "home"
        R.seed(home)
        cfg = json.loads((home / "config.json").read_text())
        cfg.pop("setup_complete")
        (home / "config.json").write_text(json.dumps(cfg))
        procs, base = R.up(home)
        try:
            r = subprocess.run(["node", str(Path(__file__).with_name("onboard.js")), base, str(out), name],
                               capture_output=True, text=True, timeout=300)
            print(r.stdout.strip(), r.stderr.strip()[-1200:])
        finally:
            R.down(procs)
    print("wrote", len(list(out.glob("*.png"))), "pictures in", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "intent-shots"))
