"""The same with real Claude Code: does it forget the way that was left?

    python packaging/dev/chat-paths/real.py --out DIR        (about four minutes)

A CLI keeps a conversation of its own, so going back has to end that session too. A small app is built and given a name that only that
way knows; the chat goes back to the first answer; another way is asked for; and it is asked what the name was. Then the first way is
taken up again, and the two are compared by the AI and brought together. The app is read from the server after every step."""
import asyncio
import importlib.util
import json
import pathlib
import sys
import time

spec = importlib.util.spec_from_file_location("does", pathlib.Path(__file__).resolve().parents[1] / "chat-does" / "run.py")
does = importlib.util.module_from_spec(spec)
spec.loader.exec_module(does)
bad = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        bad.append(what)


async def main():
    import websockets
    srv = does.up()
    try:
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            cid = does.api("/api/conversations", {"title": "Tea timer"})["id"]
            P = f"/api/conversations/{cid}/paths"

            async def say(text):
                t0 = time.time()
                r = await does.turn(ws, cid, text)
                r = r if isinstance(r, dict) else {"r": r}
                last = [m for m in does.api(f"/api/conversations/{cid}")["messages"] if m["role"] == "assistant"][-1]["content"]
                print(f"  {time.time() - t0:5.0f} s  {text[:60]}  ->  {last[-150:]!r}", flush=True)
                return last

            def app():
                a = does.api("/api/apps?html=1")["apps"]
                return a[0] if a else {}
            await say("Build me a tiny app called Tea timer: a big 3:00 countdown with a Start button. Keep it very small and plain, no AI in it.")
            aid, one = app()["id"], app()["html"]
            await say("Give it a green background (#1f6f4a) and put the words Oolong Club at the top.")
            two = app()["html"]
            check("Oolong Club" in two and "Oolong Club" not in one, "the first way: two versions of the app")
            v = does.api(P)
            got = does.api(P, {"do": "go", "turn": v["turns"][0]["id"]})
            check(app()["html"] == one, f"back at the first answer, the app is as it was there: {got.get('app')}")
            name = await say("Without looking anything up: what words did I ask you to put at the top of the app? If I haven't asked for any, say NONE.")
            check("NONE" in name and "Oolong" not in name, "it doesn't know the way that was left")
            await say("Add a second button that says 5:00 and starts a five minute countdown.")
            three = app()["html"]
            check("5:00" in three and "Oolong" not in three and len(does.api("/api/apps")["apps"]) == 1, "another way, on the same app from where it was")
            v = does.api(P)
            first, second = v["paths"][0], v["paths"][1]
            t0 = time.time()
            said = does.api(P + "/say", {"a": first["end"], "b": second["end"]})
            print(f"  {time.time() - t0:5.0f} s  what sets them apart  ->  {said['text']!r}", flush=True)
            t0 = time.time()
            j = does.api(P, {"do": "combine", "turn": first["end"]})
            print("  combine:", {k: v for k, v in j.items() if k in ("version", "clashes")})
            if j.get("clashes"):
                await ws.send(json.dumps({"type": "noop"}))
                r = await does.turn(ws, cid, j["ask"], files=[j["file"]])
                print(f"  {time.time() - t0:5.0f} s  combined by the agent")
            both = app()["html"]
            check("Oolong Club" in both and "5:00" in both and "1f6f4a" in both.lower(), "one app with what both added")
            does.api(P, {"do": "switch", "turn": first["end"]})
            check(app()["html"] == two, "and the first way is as it was left")
            name = await say("Without looking anything up: what words are at the top of the app?")
            check("Oolong Club" in name, "where it knows them again")
            print(json.dumps([(x["name"], x["turns"], (x["app"] or {}).get("version")) for x in does.api(P)["paths"]]), "versions:", len(does.api(f"/api/apps/{aid}/versions")["versions"]))
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS:", bad or "none")


if __name__ == "__main__":
    asyncio.run(main())
    sys.exit(1 if bad else 0)
