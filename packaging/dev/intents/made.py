"""A setup the AI works out, with a real AI, photographed.

    cd <a frozen copy of the tree> && .venv/bin/python packaging/dev/intents/made.py --out OUT

Real Claude Code is the brain of a throwaway home (chat-does' server). For each sentence no ready setup fits,
the two questions are asked of it over the routes the page uses: what it checks, then the setup it drafts. The
first sentence is also walked in the page, from the sentence to the goal's page, with a picture of each screen.
Prints what the AI asked, what it drafted, what code dropped and how long each took. Nothing touches this
machine's own Bento, and nothing is connected, sent or spent.
"""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "chat-does"))
import run as does                                                    # noqa: E402

SAID = ["Run everything and do the complete operations for my marketing consultancy",
        "I teach yoga at home and want to fill my weekend classes",
        "We import spices and sell them to restaurants, I want fewer late deliveries"]


def post(path, body, t=420):
    req = urllib.request.Request(does.BASE + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=t).read())


def main():
    srv = does.up()
    try:
        for text in SAID[1:]:
            t0 = time.time()
            c = post("/api/intents/check", {"text": text})
            t1 = time.time()
            print(f"\n== {text}\ncheck {t1 - t0:.0f}s: {c.get('kind')!r} | {c.get('understood')!r} | why={c.get('why')}")
            for q in c.get("questions") or []:
                print("   ?", q["ask"], [o[0] for o in q["options"]], "->", q["default"])
            d = post("/api/intents/draft", {"text": text, "check": c.get("check"), "answers": {}})
            p = d.get("plan")
            print(f"draft {time.time() - t1:.0f}s: fits={p and p['fits']} why={d.get('why')}")
            if p:
                print("   company:", p["company"]["name"], "|", [(x["name"], len(x["people"])) for x in p["departments"]])
                print("   goal:", p["goal"]["title"], "|", p["goal"]["target"])
                for s in p["goal"]["steps"]:
                    print("     -", s["by"], ":", s["title"])
                print("   missions:", [m["title"] for m in p["missions"]])
                print("   apps:", [a["name"] for a in p["apps"]], "| site:", bool(p["site"]), "| services:", [s["id"] for s in p["services"]])
                print("   rules:", p["rules"], "\n   first:", p["first"], "\n   notes:", p["notes"])
        r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("made.js")), does.BASE, str(does.OUT), SAID[0]],
                           capture_output=True, text=True, timeout=900)
        print(r.stdout.strip(), r.stderr.strip()[-1500:])
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
