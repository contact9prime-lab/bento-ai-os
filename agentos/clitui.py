"""AgentOS CLI UI — a terminal client for the AgentOS agent, for use over SSH.

It connects to the running AgentOS server (starting one if needed) and gives you the same
agent — streaming replies, tool activity, approvals — plus quick views of the system, apps,
and models, all in a styled text interface.

    bento tui
"""

import asyncio
import json
import os
import sys
import time

from . import config as cfgmod

C = {
    "acc": "\033[38;5;80m", "acc2": "\033[38;5;44m", "dim": "\033[90m", "teal": "\033[36m",
    "b": "\033[1m", "r": "\033[0m", "warn": "\033[33m", "err": "\033[31m", "ok": "\033[32m",
    "inv": "\033[7m",
}


def _w() -> int:
    try:
        return min(os.get_terminal_size().columns, 96)
    except OSError:
        return 80


def _rule(ch="─"):
    print(C["dim"] + ch * _w() + C["r"])


def _banner(sysinfo: dict, model: str, name: str):
    if sys.stdout.isatty():
        sys.stdout.write("\033[H\033[2J")   # clear only on a real terminal
    line = f"{C['acc']}{C['b']}▲ Bento{C['r']}  {C['dim']}· {name} · {model or 'no model'}{C['r']}"
    print(line)
    if sysinfo:
        mem = sysinfo.get("mem", {})
        used = mem.get("used_kb", 0) / 1e6
        tot = mem.get("total_kb", 1) / 1e6
        du = sysinfo.get("disk", {})
        print(f"{C['dim']}{sysinfo.get('cores','?')} cores · "
              f"cpu {sysinfo.get('cpu',0):.0f}% · mem {used:.1f}/{tot:.0f}GB · "
              f"disk {du.get('used',0)/1e9:.0f}/{du.get('total',0)/1e9:.0f}GB{C['r']}")
    _rule()
    print(f"{C['dim']}Type a message, or /help for commands. Ctrl-D to quit.{C['r']}\n")


async def _ainput(prompt: str) -> str:
    return await asyncio.to_thread(input, prompt)


HELP = f"""{C['b']}Commands{C['r']}
  {C['acc']}/sys{C['r']}          system snapshot (CPU, memory, disk, top processes)
  {C['acc']}/apps{C['r']}         list installed apps
  {C['acc']}/models{C['r']}       list models · {C['acc']}/model <id>{C['r']} to switch
  {C['acc']}/tasks{C['r']}        scheduled jobs
  {C['acc']}/goals{C['r']} {C['acc']}/missions{C['r']} {C['acc']}/projects{C['r']}   what you have going; a number opens one
  {C['acc']}/clear{C['r']}        start a fresh conversation
  {C['acc']}/incognito{C['r']}    a fresh one that ignores what Bento knows about you
  {C['acc']}/help{C['r']}         this help
  {C['acc']}/quit{C['r']}         exit
Anything else is sent to the agent, which can act on this machine (with your approval).
"""


async def run_tui():
    try:
        import httpx
        import websockets
    except ImportError:
        print("The TUI needs httpx and websockets (already Bento deps).", file=sys.stderr)
        return

    if not sys.stdin.isatty():
        print("The Bento TUI needs an interactive terminal (a real shell or an SSH session).\n"
              "It looks like input isn't a TTY here. Try running it directly in your terminal:\n"
              "  bento tui", file=sys.stderr)
        return

    cfg = cfgmod.load_config()
    port = cfg.get("port", 8321)
    base = f"http://127.0.0.1:{port}"
    ws_url = f"ws://127.0.0.1:{port}/ws"

    # start the server in-process if it isn't already up
    import socket
    def up():
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            return False
    if not up():
        print(f"{C['dim']}starting Bento server…{C['r']}")
        from . import desktop
        desktop._start_server_thread(port)

    # A machine with accounts refuses every call and socket without a signed cookie,
    # loopback included (server._authed). Ask who this is first — the fallback REPL
    # is a door like the full TUI, and an empty one reads as broken.
    from .remote import COOKIE
    token = seal_k = ""
    async with httpx.AsyncClient(timeout=8) as http:
        try:
            who = (await http.get(base + "/api/users/who")).json()
        except Exception:
            who = {}
        while who.get("any") and not token:
            import getpass
            try:
                uname = input("  name: ").strip()
                pw = getpass.getpass("  password: ")
            except (EOFError, KeyboardInterrupt):
                return
            r = await http.post(base + "/api/users/login", json={"name": uname, "password": pw})
            token = r.cookies.get(COOKIE) or "" if r.status_code == 200 else ""
            seal_k = r.cookies.get("bento_k") or "" if token else ""
            said = (r.json() if token and r.content else {}) or {}
            if said.get("recovery_code"):
                print(f"\n  Save your recovery code: {said['recovery_code']}\n  Your saved passwords and "
                      "website sign-ins are now locked with your password. Bento won't show it again.\n")
            elif said.get("needs_recovery"):
                print("\n  Your password was reset by an admin. Sign in once in a browser to enter your "
                      "recovery code.\n")
            if not token:
                print(f"{C['err']}{(r.json() if r.content else {}).get('error', 'that did not work')}{C['r']}")
    jar = {COOKIE: token} if token else {}
    if token and seal_k:
        jar["bento_k"] = seal_k       # this terminal's half of the sealed key (seal.py)
    hdrs = {"Cookie": "; ".join(f"{k}={v}" for k, v in jar.items())} if jar else None

    async with httpx.AsyncClient(timeout=8, cookies=jar) as http:
        async def get(path):
            try:
                return (await http.get(base + path)).json()
            except Exception:
                return {}
        sysinfo = await get("/api/system")
        models = (await get("/api/models"))
        mine = await get("/api/config")        # THIS person's agent, not the machine's
        model = (mine.get("default_model") or cfg.get("default_model", "")
                 or (models.get("models", [{}])[0] or {}).get("id", ""))
        name = mine.get("agent_name") or cfg.get("agent_name", "Bento")
        _banner(sysinfo, model, name)

        cid = None
        try:
            async with websockets.connect(ws_url, max_size=None, additional_headers=hdrs) as ws:
                pending = {}
                _tool_t0: dict[str, float] = {}   # call_id -> when, for step durations

                async def drain_turn():
                    nonlocal cid
                    while True:
                        ev = json.loads(await ws.recv())
                        t = ev.get("type")
                        if t == "conversation":
                            cid = ev["id"]
                        elif t == "text_delta":
                            sys.stdout.write(ev["text"]); sys.stdout.flush()
                        elif t == "thinking_delta":
                            pass
                        elif t == "status":
                            # The one line that explains a silent gap ("starting
                            # Claude Code", "waiting for the model — 30s"). It was
                            # being dropped here, so the CLI showed a blank prompt
                            # for the whole of it.
                            if ev.get("message"):
                                print(f"{C['dim']}  {ev['message']}{C['r']}")
                        elif t == "tool_start":
                            from .executors import tool_detail
                            arg = ev.get("detail") or tool_detail(ev["name"], ev.get("args") or {}) \
                                or json.dumps(ev.get("args") or {})
                            _tool_t0[ev.get("call_id", "")] = time.monotonic()
                            print(f"\n{C['dim']}▸ {ev['name']} {arg[:100]}{C['r']}")
                        elif t == "tool_end":
                            t0 = _tool_t0.pop(ev.get("call_id", ""), None)
                            if t0 and time.monotonic() - t0 >= 3:
                                print(f"{C['dim']}  ({time.monotonic() - t0:.0f}s){C['r']}")
                            out = (ev.get("output") or "").strip().splitlines()
                            for ln in out[:6]:
                                print(f"{C['dim']}  {ln[:_w()-2]}{C['r']}")
                            if len(out) > 6:
                                print(f"{C['dim']}  … (+{len(out)-6} lines){C['r']}")
                        elif t == "stage" and ev.get("conversation_id") == cid:
                            # a scene of the answer (stage.py), drawn as text; its words
                            # may be a web page's, so controls are stripped before printing
                            from . import stage as stagemod
                            from .teamlink import plain
                            for ln in stagemod.text(ev.get("scene") or {}).splitlines():
                                print(f"{C['acc'] if ln.startswith('▶') else C['dim']}{plain(ln)[:_w()-2]}{C['r']}")
                        elif t == "approval_request":
                            from . import approvalcard
                            card = ev.get("card") or approvalcard.card(ev["name"], ev.get("args") or {})
                            # what it is for, then the start of what it does and how much is left
                            pv = "\n".join("  " + ln[:_w() - 4] for ln in approvalcard.preview(card).splitlines())
                            means = " ".join(card.get("means") or [])
                            print(f"\n{C['warn']}⚠ approval: {approvalcard.headline(card)}{C['r']}\n"
                                  + (f"  {approvalcard.told(card)}\n" if approvalcard.told(card) else "")
                                  + (f"  {means}\n" if means else "")
                                  + f"{C['dim']}{pv}{C['r']}\n{C['warn']}  {ev.get('reason','')}{C['r']}")
                            ch = card.get("choices") or {}
                            if ch.get("allow"):
                                # this prompt offers yes or no only; say what each does
                                print(f"{C['dim']}  y: {ch['allow']}  N: {ch.get('deny', 'nothing runs.')}{C['r']}")
                            eth = ev.get("ethics")
                            if eth:
                                # an ethics caution (agentos/ethics.py): typed, never a y
                                print(f"{C['warn']}  ⚖ ethics check · it would affect {eth.get('harmed_words') or 'you'}{C['r']}")
                                for f in eth.get("facts") or []:
                                    print(f"{C['dim']}    • {f[:_w() - 8]}{C['r']}")
                                typed = (await _ainput(f"{C['warn']}  type “{eth.get('confirm')}” to go ahead, or Enter to refuse: {C['r']}")).strip()
                                await ws.send(json.dumps({"type": "approval", "id": ev["id"],
                                                          "approved": bool(typed), "typed": typed}))
                                continue
                            # a kept script (scripts.py): `a` is a yes to it until it changes
                            o = ev.get("offer") or {}
                            script = bool(o.get("script") or o.get("mission"))
                            wide = "a: this script from now on / " if o.get("script") else "a: don’t ask again in this mission / " if script else ""
                            ans = (await _ainput(f"{C['warn']}  allow? [{wide}y/N] {C['r']}")).strip().lower()
                            keep = script and ans in ("a", "always")
                            await ws.send(json.dumps({"type": "approval", "id": ev["id"], "approved": keep or ans in ("y", "yes"),
                                                      **({"remember": "always"} if keep else {})}))
                        elif t == "error":
                            print(f"\n{C['err']}error: {ev.get('message','')}{C['r']}")
                        elif t == "turn_end":
                            print("\n")
                            return

                menu: list = []
                plain = False                                           # the next chat is an incognito one (incognito.py)
                while True:
                    try:
                        text = (await _ainput(f"{C['acc']}{C['b']}❯ {C['r']}")).strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\n" + C["dim"] + "bye." + C["r"]); break
                    if not text:
                        continue
                    if text in ("/quit", "/exit", ":q"):
                        break
                    if text == "/help":
                        print(HELP); continue
                    from . import slash as _slash
                    if _slash.parse(text) or (text.isdigit() and menu and int(text) <= len(menu)):
                        # the same answers as on a phone: what you have, one of them, and what to do
                        b = menu[int(text) - 1] if text.isdigit() else {"cmd": text}
                        if b.get("brief"):
                            await http.post(f"{base}/api/brief/{b['brief'][0]}/act", json={"action": b["brief"][1], "choice": b["brief"][2]})
                            menu = []; print(f"{C['dim']}✓ {b['label']}{C['r']}\n"); continue
                        r = (await http.post(base + "/api/slash", json={"text": b["cmd"]})).json()
                        if r.get("error"):
                            print(f"{C['dim']}{r['error']}{C['r']}\n"); continue
                        if r.get("cid"):
                            cid = r["cid"]
                        if not r.get("say"):
                            menu = [x for x in r.get("buttons") or [] if not x.get("cmd", "").endswith(" show")]
                            print(_slash.as_text({**r, "text": (r["text"] or "Its picture is on the desktop.").replace("**", ""), "buttons": menu}) + "\n"); continue
                        text = r["say"]
                    menu = []
                    if text == "/incognito":
                        from .incognito import WORDS
                        cid, plain = None, True
                        print(f"{C['dim']}A new chat. {WORDS} /clear goes back to an ordinary one.{C['r']}\n"); continue
                    if text == "/clear":
                        cid, plain = None, False; _banner(await get("/api/system"), model, name); continue
                    if text == "/sys":
                        d = await get("/api/system"); _print_sys(d); continue
                    if text == "/apps":
                        d = await get("/api/native/apps")
                        names = [a["name"] for a in d.get("apps", [])]
                        print(f"{C['dim']}" + ", ".join(names[:60]) + C["r"] + "\n"); continue
                    if text == "/models" or text == "/model":
                        for m in models.get("models", []):
                            mk = C["ok"] if m["id"] == model else C["dim"]
                            print(f"  {mk}{m['id']}{C['r']}")
                        print(); continue
                    if text.startswith("/model "):
                        model = text.split(" ", 1)[1].strip(); print(f"{C['dim']}model → {model}{C['r']}\n"); continue
                    if text == "/tasks":
                        d = await get("/api/tasks")
                        for tk in d.get("tasks", []):
                            print(f"  {C['acc']}{tk.get('prompt','')[:70]}{C['r']} {C['dim']}· {tk.get('schedule_type')}{C['r']}")
                        print(); continue

                    print(f"{C['teal']}{C['b']}{name}{C['r']} ", end="")
                    await ws.send(json.dumps({"type": "chat", "text": text, "surface": "tui",
                                              "conversation_id": cid, "model": model, "incognito": plain and not cid}))
                    await drain_turn()
        except Exception as e:
            print(f"{C['err']}connection error: {e}{C['r']}")


def _print_sys(d: dict):
    if not d:
        print(f"{C['err']}no data{C['r']}\n"); return
    mem = d.get("mem", {}); du = d.get("disk", {})
    print(f"  {C['b']}CPU{C['r']} {d.get('cpu',0):.0f}%   "
          f"{C['b']}MEM{C['r']} {mem.get('used_kb',0)/1e6:.1f}/{mem.get('total_kb',1)/1e6:.0f}GB   "
          f"{C['b']}DISK{C['r']} {du.get('used',0)/1e9:.0f}/{du.get('total',0)/1e9:.0f}GB   "
          f"{C['b']}load{C['r']} {' '.join(f'{x:.2f}' for x in d.get('load',[]))}")
    for p in d.get("procs", [])[:8]:
        print(f"  {C['dim']}{p['pid']:>7} {p['name'][:26]:<26} {p['cpu']:>5.1f}% {p['mem']:>5.1f}%{C['r']}")
    print()
