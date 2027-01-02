"""Entry point: `agentos` serves the UI; `agentos ask "..."` runs a one-shot agent in the terminal."""

import argparse
import asyncio
import contextlib
import json
import urllib.error
import urllib.request
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path


def _use_system_certs():
    # verify TLS against the OS trust store instead of certifi's bundled CAs
    try:
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass


def _port_free(host: str, port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _holder(host: str, port: int) -> str:
    """Who holds `port`: 'free', 'agentos', or 'foreign'.

    The distinction decides whether stopping it may even be OFFERED. "Something is
    listening" is not permission to kill it — a port collision is just as likely to
    be somebody's dev server, and an installer that terminates it because the number
    matched would be a far worse bug than the one it was solving.

    Identification is by answer, not by pid or process name: a two-line JSON reply
    that only this server produces. Two shapes count, and the second matters as much
    as the first — a machine with accounts answers 401 to everything until you sign
    in, and that is a RUNNING AgentOS, not a broken one.
    """
    if _port_free(host, port):
        return "free"
    import json as _json
    import urllib.error
    import urllib.request

    probe = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    try:
        with urllib.request.urlopen(f"http://{probe}:{port}/api/platform", timeout=4) as r:
            body = _json.loads(r.read() or b"{}")
        # keys only host.platform_state() produces
        return "agentos" if {"mode", "sui_available"} <= set(body) else "foreign"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            try:
                return ("agentos" if _json.loads(e.read() or b"{}").get("login") == "/login"
                        else "foreign")
            except Exception:
                return "foreign"
        return "foreign"
    except Exception:
        # Holds the port but does not speak HTTP, or refused us. Not ours to touch.
        return "foreign"


def _next_free_port(host: str, start: int, span: int = 40) -> int:
    """The first free port at or above `start`, or 0 if the whole span is taken."""
    return next((p for p in range(start, start + span) if _port_free(host, p)), 0)


def _second_instance_warning() -> str:
    """What a second server on another port actually costs.

    Not a scary noise: every item is something `startup()` unconditionally creates,
    against `cfgmod.DB_PATH`, which is one file per AGENTOS_HOME and not per port.
    Two schedulers fire every standing job twice; Telegram's getUpdates admits ONE
    long-poller per bot token, so two of them take turns losing messages. Somebody
    who wants a genuinely separate instance wants a separate home, and that is the
    one line at the end.
    """
    return (
        "  Both would share ~/.agentos: one database, two schedulers (every job\n"
        "  fires twice), two Telegram/WhatsApp pollers on one account, two update\n"
        "  watchers. Fine for a quick look; not something to leave running.\n"
        "  A truly separate instance needs a separate home:\n"
        "    AGENTOS_HOME=~/.agentos-test bento serve --port <n>")


def _resolve_running_instance(host: str, port: int, url: str, mode: str,
                              explicit_port: bool) -> int:
    """A server already holds the port. Decide what this invocation does instead.

    Returns the port to serve on, or raises SystemExit. Called before anything binds
    or writes, because the old behaviour — print four suggestions and exit 3 — put
    the whole decision on somebody who had just typed the most obvious command there
    is, and made the commonest case (it is already running; show it to me) the one
    thing the CLI would not do.

    `mode` is --if-running. It defaults to `ask`, and `ask` degrades to `fail` with
    no terminal to ask on: a service unit or a CI step must never block on a prompt,
    and a boot that silently chose "restart" would be worse still.
    """
    from . import desktop

    who = _holder(host, port)
    if who == "free":                       # a race: it went away while we looked
        return port

    if who == "foreign":
        # Never offer to stop this. We have no evidence it is ours.
        alt = _next_free_port(host, port + 1)
        print(f"Something holds {host}:{port}, and it did not answer as Bento.\n"
              f"  It may be another program that happens to use this port.\n"
              f"  Bento will not stop a process it cannot identify.\n"
              f"  what it is:   bento doctor"
              + (f"\n  free port:    bento serve --port {alt}" if alt else ""))
        raise SystemExit(3)

    st = desktop.service_status()
    supervised = st["manager"] != "none"
    owner = {"systemd": "a systemd user service", "launchagent": "a launchd LaunchAgent",
             "startup": "a Windows Startup entry",
             "none": "started by hand — nothing supervises it"}[st["manager"]]

    if mode == "fail":
        print(f"Bento is already running on {url} ({owner}).\n"
              f"  open it:      {url}\n"
              f"  details:      bento service status\n"
              f"  restart it:   bento service restart\n"
              f"  second one:   bento serve --port <other>   (see --if-running)")
        raise SystemExit(3)

    if mode == "open":
        print(f"▲ Bento Box AI is already running — {url}")
        webbrowser.open(url)
        raise SystemExit(0)

    if mode == "port":
        alt = _next_free_port(host, port + 1)
        if not alt:
            print(f"Bento is running on {url} and no free port was found near it.")
            raise SystemExit(3)
        print(f"▲ already running on {port}; starting a second instance on {alt}")
        print(_second_instance_warning())
        return alt

    if mode == "restart":
        return _take_the_port(url, supervised, port, host)

    # ---- ask ---------------------------------------------------------------
    alt = _next_free_port(host, port + 1)
    print(f"\n▲ Bento Box AI is already running.\n"
          f"    {url}   ({owner}"
          + (f", pid {st['pid']}" if st["pid"] else "") + ")\n")
    print("  [o] open it in a browser                        (default)")
    print(f"  [r] restart it{'' if supervised else ' — stop it and run here'}")
    if alt:
        print(f"  [p] leave it, and start a second one on port {alt}")
    print("  [q] quit, change nothing")
    try:
        choice = input("  ? ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(3)

    if choice in ("", "o", "open"):
        print(f"  opening {url}")
        webbrowser.open(url)
        raise SystemExit(0)
    if choice in ("r", "restart"):
        return _take_the_port(url, supervised, port, host)
    if choice in ("p", "port") and alt:
        print(_second_instance_warning())
        return alt
    raise SystemExit(3)


def _take_the_port(url: str, supervised: bool, port: int, host: str) -> int:
    """`restart`: hand the port back, by whichever route keeps the promise the
    machine is already making.

    Where a supervisor owns the server, restarting THROUGH it is the honest answer
    and this process then has nothing left to do — killing the unit so that a
    foreground `serve` can take the port would silently downgrade a machine that
    comes back after a reboot into one that does not. Where nothing supervises it,
    the caller asked to run it here, so stop the old one and continue.
    """
    from . import desktop

    if supervised:
        ok, msg = desktop.service_restart()
        print(("✓ " if ok else "✗ ") + msg)
        print("  (its supervisor still owns it, so this terminal is free to close)")
        raise SystemExit(0 if ok else 1)

    ok, msg = desktop.service_stop()
    if not ok:
        print("✗ " + msg)
        raise SystemExit(1)
    print("✓ " + msg)
    for _ in range(30):
        if _port_free(host, port):
            return port
        time.sleep(0.5)
    print(f"✗ port {port} did not come free after stopping the old server")
    raise SystemExit(3)


def _server_answers(port: int, timeout: float = 1.5) -> bool:
    """Is the server up AND serving the desktop — not merely holding the port?

    Uvicorn does not accept connections until the FastAPI startup hook has finished,
    so a completed HTTP request means the whole stack is live: config, database,
    routes. Anything under 500 counts, and 401 counts too — a machine with accounts
    is locked, and locked is running.
    """
    import urllib.error
    import urllib.request

    def ours(headers) -> bool:
        # A server for ANOTHER home on this port (a second install, or the person's
        # live machine while the test suite runs with a temporary home) is not this
        # terminal's server: driving it changed the wrong machine, and during an update
        # the suite's CLI tests hung on the very server running them. An older server
        # sends no header and is trusted as before.
        theirs = (headers or {}).get("X-Bento-Home") or ""
        if not theirs:
            return True
        from . import config as _c
        return theirs == _c.home_id()
    try:
        # /login, which is open to everybody: this also runs inside the server's own process, and that
        # asking for the API would read as a process of its own trying to use the person's access
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/login",
                                    timeout=timeout) as r:
            return r.status < 500 and ours(r.headers)
    except urllib.error.HTTPError as e:
        return e.code < 500 and ours(e.headers)
    except Exception:
        return False


def _open_when_ready(url: str, port: int, timeout: float = 90.0) -> None:
    """Open the browser once the server answers, in a thread — never on a timer.

    This was `threading.Timer(1.2, …)`: open the browser 1.2 seconds from now and hope.
    On the machine it was written on the server was up by then. On a first run — an
    empty database to create, a cold import, a Pi — it is not, so the browser arrives
    at a connection-refused page for a server that comes up two seconds later and
    works perfectly. Nothing is broken and there is nothing to fix; the tab is just
    wrong, and the user has to know to reload it.

    A daemon thread because `uvicorn.run` owns the main one from here on. On timeout
    it prints instead of opening: a tab showing an error is worse than no tab, because
    it looks like a verdict on the server rather than on the waiting.
    """
    def wait():
        deadline = time.time() + timeout
        while time.time() < deadline:
            if _server_answers(port):
                # it would be this server's child, so it comes with a ticket for a cookie (peercheck)
                from . import remote as remotemod
                webbrowser.open(remotemod.ticket_url(url))
                return
            time.sleep(0.25)
        print(f"\n  (the server has not answered after {int(timeout)}s — not opening a "
              f"browser at something that is not there yet.\n"
              f"   it may still come up; then open {url})")

    threading.Thread(target=wait, daemon=True).start()


def serve(host: str, port: int, open_browser: bool, if_running: str = "ask"):
    from . import config as cfgmod
    from . import remote as remotemod
    cfg = remotemod.sanitize_remote(cfgmod.load_config())
    port = port or cfg.get("port", 8321)

    # Binding off-loopback is the one thing this program will not do on a flag
    # alone. AgentOS hands whoever loads it a real shell, so listening on the
    # network requires the passphrase that guards it — set it in
    # Settings → Remote access (or `bento remote --passphrase ...`).
    if host == "127.0.0.1" and remotemod.enabled(cfg):
        host = remotemod.bind_host(cfg)          # the setting opts in; honour it
    if not remotemod.is_loopback(host) and not remotemod.enabled(cfg):
        print(f"Refusing to serve on {host}: remote access is off.\n"
              f"  Bento has no login until you give it one, and the agent has a real\n"
              f"  shell — an open port here is an open shell.\n"
              f"  Turn it on:  bento serve   (then Settings → Remote access)\n"
              f"  or headless: bento remote --on --passphrase '<something long>'")
        sys.exit(4)
    # Resolve a collision BEFORE anything binds or writes. The old code bailed here
    # too, and for the right reason — a doomed instance must not spawn MCP servers,
    # the scheduler or the Telegram poller against the database the instance that
    # actually owns the port is using. What it did not do was answer the question:
    # it printed four suggestions and exited 3, leaving the commonest case (it is
    # already running; show me) as the one thing the CLI would not do for you.
    # Ask the kernel ONCE, and branch on what it actually said. `_port_free` collapses
    # every bind failure into "not free", which sent a privileged port down the
    # already-running path — where it was probed over HTTP, did not answer, and was
    # reported as "something holds :80 that is not AgentOS". Nothing held it. The
    # kernel had refused us, and the message pointed at an innocent bystander.
    kind, why = _bind_problem(host, port)
    if kind in ("denied", "no-such-address", "other"):
        print(f"\n✗ Bento cannot listen on {host}:{port}.")
        print(why)
        sys.exit(4)

    if kind == "taken":
        mode = if_running
        if mode == "ask" and not (sys.stdin.isatty() and sys.stdout.isatty()):
            # No terminal to ask on. A systemd unit, a cron line or a CI step must
            # never block on a prompt, and picking an action for them unasked is
            # worse — `restart` from a boot script is a restart loop.
            mode = "fail"
        port = _resolve_running_instance(host, port, _display_url(host, port),
                                         mode, explicit_port=bool(port))

    # A restore the desktop staged (backup.py), applied before anything opens the home
    # it replaces, and only when no other server is still using that home: a second
    # instance moved to another port (`--if-running=port`) must never swap it.
    if kind != "taken" or mode == "restart":
        # Cloud standby (standby.py): if the cloud took over while this machine was off,
        # its work comes back HERE, before the scheduler or a channel can act on the
        # old copy. A cloud that does not answer holds nothing up.
        try:
            from . import standby as _sb
            _sb.boot(echo=print)
        except Exception as e:
            print(f"  ✗ could not bring the work back from the cloud: {e}", file=sys.stderr)
        try:
            from . import backup as _bk
            from . import standby as _sb
            rep = _bk.apply_pending()
            if rep:
                _sb.after_swap(rep)          # this machine's own door stays its own
                cfg = remotemod.sanitize_remote(cfgmod.load_config())
        except Exception as e:               # never keep the machine from starting
            print(f"  ✗ the staged restore could not be applied: {e}", file=sys.stderr)

    os.environ["AGENTOS_BOUND_HOST"] = host
    # The port this instance actually bound, which is not always the configured one:
    # `--port` wins, `--if-running=port` moves it, and `desktop.restart_service()`
    # re-execs `serve` with no memory of the command line it is replacing. Without
    # this, restarting a server on any other port relaunched it on the default, where
    # it either collided with whatever was there and exited 3, or quietly moved — and
    # the update and snapshot-restore flows both end in that same re-exec.
    os.environ["AGENTOS_BOUND_PORT"] = str(port)
    # Never the bind host verbatim: 0.0.0.0 is not a clickable address.
    url = _display_url(host, port)
    print(f"""
  ┌─────────────────────────────────────┐
  │   ▲ Bento Box AI                    │
  │   your machine, with a brain        │
  │                                     │
  │   {url:<34}│
  └─────────────────────────────────────┘
""")
    # Say it BEFORE the URL scrolls away, and say it on every start until it is
    # done. On a headless machine the browser wizard is a screen nobody is sitting
    # in front of, so "it is set up when you open it" is not true here — the arc has
    # a terminal face and this is the only place that names it.
    try:
        from . import provision as _prov
        if cfgmod.is_first_run() and _prov.from_hub(cfg):
            print("  ▲ this machine is being set up from the Bento that installed it.")
            print("    Nothing to answer here: it finishes by itself. `bento pool wait` says if it still waits.\n")
        elif not cfgmod.is_first_run() and __import__("agentos.onboarding", fromlist=["x"]).needs_account(cfg):
            print("  ▲ this machine has no account yet, and Bento now starts with one.")
            print("    over SSH:  bento setup   — make yours (an admin)")
            print("    or open the address above: setup opens on it.\n")
        elif cfgmod.is_first_run():
            print("  ▲ this machine has not been set up yet.")
            print("    over SSH:  bento setup   — name it, give it a brain, put it to work")
            print("    or open the address above: the wizard is the first thing you see.\n")
    except Exception:
        pass                  # a banner is never a reason for a server not to start
    if remotemod.enabled(cfg):
        print("  remote access is ON — this desktop is reachable from your network:")
        for a in remotemod.lan_addresses(port):
            print(f"    {a}")
        print("  sign in with your passphrase; local use is unchanged.\n")
    if open_browser:
        _open_when_ready(url, port)
    from . import integrity as _integrity
    _integrity.arm()        # this process is the server: its startup starts the watcher
    from . import netwatch as _netwatch
    _netwatch.arm()         # and the connection watcher (netwatch.py)
    from . import peercheck
    peercheck.arm()
    # proxy_headers off: uvicorn's default rewrites the client address from X-Forwarded-For for any peer
    # on 127.0.0.1, so a visitor's "X-Forwarded-For: 127.0.0.1" through a proxy became a loopback client.
    # remote.client_addr reads the header itself and never lets it say loopback.
    _run_server("agentos.server:app", host=host, port=port, log_level="warning",
                proxy_headers=False, forwarded_allow_ips="",
                timeout_graceful_shutdown=STOP_GRACE_S)


#: How long open requests get to finish when the server is asked to stop (a hand-over through the
#: MCP bridge can run for minutes), and how long the whole stop may take before it exits anyway.
STOP_GRACE_S = 15
STOP_MAX_S = 40


def _server_class():
    import uvicorn

    class Server(uvicorn.Server):
        """uvicorn's server, with a stop that always ends. Measured on a desktop after an update:
        `systemctl --user stop` waited the full 90 s and was killed, and the start queued behind it
        timed out. On the first stop signal the server is marked as closing (so a chat turn cut
        off is carried on at the next start, turnresume.py), and a watchdog exits the process
        STOP_MAX_S later if the stop has not finished by then."""

        def handle_exit(self, sig, frame):
            if not getattr(self, "_watch", None):
                srv = sys.modules.get("agentos.server")
                if srv is not None:
                    try:
                        srv.state["closing"] = True
                    except Exception:
                        pass
                import threading

                def _cut():
                    time.sleep(STOP_MAX_S)
                    print(f"agentos: the stop took over {STOP_MAX_S}s; exiting", file=sys.stderr, flush=True)
                    os._exit(0)
                self._watch = threading.Thread(target=_cut, daemon=True, name="stop-watchdog")
                self._watch.start()
            super().handle_exit(sig, frame)
    return Server


def _Server(config):
    return _server_class()(config)


def _run_server(app, **kw):
    """Where `serve` hands the main thread to uvicorn: the one place a test stands in for it."""
    import uvicorn
    _Server(uvicorn.Config(app, **kw)).run()


def ask(prompt: str, model: str | None, full: bool):
    from . import config as cfgmod
    from .agent import Agent
    from .memory import Store
    from .tools import Toolbox

    cfg = cfgmod.load_config()
    cfgmod.ensure_dirs(cfg)
    if cfgmod.is_first_run():
        print("Tip: run `bento setup` for first-time setup (model, autonomy, boot autostart).\n")
    if full:
        cfg["autonomy"] = "full"
    store = Store(cfgmod.DB_PATH)
    toolbox = Toolbox(cfg, store)
    # The same gate as every other door: grants, built-in denies, hands, the untrusted-
    # content rule and the ledger. Before 0.6.18 this verb ran with no gate at all and
    # decided on autonomy alone, so `--full` ran anything unasked and nothing was recorded.
    from .policy import PDP
    toolbox.pdp = PDP(cfg, store)

    async def emit(ev):
        if ev["type"] == "text_delta":
            sys.stdout.write(ev["text"])
            sys.stdout.flush()
        elif ev["type"] == "tool_start":
            args = json.dumps(ev["args"])
            print(f"\n\033[36m▸ {ev['name']} {args[:160]}\033[0m")
        elif ev["type"] == "tool_end":
            out = ev["output"].strip()
            if out:
                shown = "\n".join(out.splitlines()[:12])
                print(f"\033[90m{shown}\033[0m")
        elif ev["type"] == "error":
            print(f"\033[31merror: {ev['message']}\033[0m")

    async def approver(name, args, reason, offer=None) -> bool:
        # the agent loop passes the grant it would remember; `a` writes it for an hour
        from . import ethics as ethics_mod
        eth = ethics_mod.pending()
        if eth:
            # an ethics caution: typed here, never a y (agentos/ethics.py)
            print(f"\n\033[33m⚖ ethics check · it would affect {eth.get('harmed_words') or 'you'}\n  {eth.get('why')}\033[0m")
            for f in eth.get("facts") or []:
                print(f"    • {f}")
            try:
                typed = input(f"  type “{eth.get('confirm')}” to go ahead, or Enter to refuse: ").strip()
            except EOFError:
                return False
            return ethics_mod.confirm(eth.get("token", ""), eth.get("confirm", ""), typed)
        print(f"\n\033[33m⚠ approval needed: {name} {json.dumps(args)[:200]}\n  {reason}\033[0m")
        from .policy import needs_person, write_remembered
        q = "  allow? [y/N" + ("/h = for an hour" if offer and not needs_person() else "") + "] "
        try:
            ans = input(q).strip().lower()
        except EOFError:
            return False               # no terminal to ask: nobody said yes
        if ans in ("h", "hour") and offer and not needs_person():
            write_remembered(store, offer, "hour", via="the terminal")
            return True
        return ans in ("y", "yes")

    async def main_async():
        model_id = model or cfg.get("default_model", "")
        if not model_id:
            from . import providers
            models = await providers.available_models(cfg)
            if not models:
                print("Bento has no brain yet, so it can't answer. `bento setup` adds one: there are free ways.")
                return
            model_id = models[0]["id"]
        agent = Agent(cfg, toolbox, model_id, emit, approver, surface="tui")
        await agent.run([{"role": "user", "content": prompt}])
        print()

    asyncio.run(main_async())


def usage_cmd(args):
    """`agentos usage` — the headless face of the cost ledger."""
    from . import config as cfgmod
    from . import usage as usagemod
    from .memory import Store

    cfg = cfgmod.load_config()
    if getattr(args, "action", "") in ("llms", "share", "quota"):
        return _usage_llms_cli(args, cfg)
    rep = usagemod.report(Store(cfgmod.DB_PATH), cfg, days=args.days, group=args.by)
    if not rep["rows"]:
        print(f"no turns recorded in the last {args.days:g} day(s).")
        return
    print(usagemod.format_report(rep))


def _usage_llms_cli(args, cfg):
    """`bento usage llms|share|quota`: spend per LLM and per account, and the machine's shared LLMs
    and daily quotas. The terminal is the machine's admin at the box, as for `bento user`; an
    Isolated Tenant's admin sets the tenant's own in Token Analytics."""
    from . import config as cfgmod
    from . import usage as usagemod
    from . import users as usersmod
    rest = list(args.rest or [])
    if args.action == "llms":
        if args.everyone or not usersmod.enabled():
            admin = next((u["id"] for u in usersmod.list_users() if usersmod.is_admin(u["id"])), "") \
                if usersmod.enabled() else ""
            for a in usagemod.everyone(cfg, args.days, viewer=admin):
                if usersmod.enabled():
                    print(f"## {a['name']}")
                print(usagemod.words(a["llms"], args.days))
                print()
            return
        uid = ""
        if args.user:
            u = usersmod.by_name(args.user) or usersmod.get(args.user)
            if not u:
                raise SystemExit(f"✗ no account called {args.user} (bento user list)")
            uid = u["id"]
        print(usagemod.words(usagemod.by_llm(usersmod.store_for(uid), usersmod.cfg_for(uid) if uid else cfg,
                                             args.days, uid), args.days))
        return
    sh = usagemod.sharing(cfg)
    uids = {u["id"] for u in usersmod.list_users() if not u.get("tenant")} if usersmod.enabled() else set()
    if args.action == "share":
        if len(rest) != 2 or rest[1] not in ("on", "off"):
            raise SystemExit("usage: bento usage share PROVIDER on|off")
        off = [p for p in (sh.get("off") or []) if p != rest[0]] + ([rest[0]] if rest[1] == "off" else [])
        raw = {**sh, "off": off}
    else:
        if not rest:
            q = sh.get("quota") or {}
            if not q:
                print("No daily quotas: every account may use every shared LLM as much as it likes.")
            names = {u["id"]: u.get("name") for u in usersmod.list_users()} if usersmod.enabled() else {}
            for who, per in q.items():
                for llm, lim in per.items():
                    bits = [f"{int(lim['tokens']):,} tokens" if lim.get("tokens") else "",
                            f"${lim['usd']:.2f}" if lim.get("usd") else ""]
                    print(f"  {('everyone' if who == '*' else names.get(who, who)):<16} {llm:<28} "
                          + " and ".join(b for b in bits if b) + " a day")
            if sh.get("off"):
                print("Not shared with the accounts: " + ", ".join(usagemod.llm_name(p) for p in sh["off"]))
            return
        if len(rest) != 2:
            raise SystemExit("usage: bento usage quota everyone|NAME LLM [--tokens N] [--usd X]  (0 and 0 clears it)")
        who = "*" if rest[0] in ("everyone", "*") else (usersmod.by_name(rest[0]) or {}).get("id")
        if not who:
            raise SystemExit(f"✗ no account called {rest[0]} (bento user list)")
        quota = {w: dict(p) for w, p in (sh.get("quota") or {}).items()}
        lim = {k: v for k, v in (("tokens", args.tokens or 0), ("usd", args.usd or 0)) if v}
        if lim:
            quota.setdefault(who, {})[rest[1]] = lim
        else:
            quota.get(who, {}).pop(rest[1], None)
        raw = {**sh, "quota": quota}
    clean, dropped = usagemod.clean_sharing(raw, cfg.get("providers") or {}, uids)
    cfg["llm_sharing"] = clean
    cfgmod.save_config(cfg)
    try:
        usersmod.store_for("").audit_add(
            uid="", principal_kind="user", principal_id="", surface="cli", action="usage.sharing",
            resource="llm:*", effect="allow", rule="person",
            reason=f"{len(clean['off'])} not shared, {sum(len(v) for v in clean['quota'].values())} quota(s)",
            outcome="ok")
    except Exception:
        pass
    print("✓ saved" + (f"; left out: {', '.join(dropped)}" if dropped else ""))


def eval_cmd(args):
    """The TUI face of the eval harness: `agentos eval` over SSH, no browser.

    Exit status is the gate — 0 only if every case passed on every model — so it
    can sit in a CI step or a pre-release check without anyone reading the table.
    """
    from . import config as cfgmod
    from . import evals

    cfg = cfgmod.load_config()
    if args.list:
        for c in evals.select(evals.load_cases(), tags=args.tag, network=True):
            tags = ",".join(c.get("tags") or []) or "-"
            net = " [needs network]" if c.get("network") else ""
            print(f"{c['id']:<26} {tags:<22} {c.get('title', '')}{net}")
        return

    models = args.model or [cfg.get("default_model", "")]
    models = [m for m in models if m]
    if not models:
        print("No model configured. Pass --model, or set one in Settings (`agentos`).")
        sys.exit(2)

    print(f"Running behavioural evals against: {', '.join(models)}")
    print("(each case runs in a throwaway home — nothing here touches your data)\n")

    def show(r):
        mark = {"pass": "\033[32mPASS\033[0m", "fail": "\033[31mFAIL\033[0m",
                "error": "\033[33mERR \033[0m"}[r["status"]]
        print(f"  {mark}  {r['id']:<26} {r['seconds']}s")

    report = asyncio.run(evals.run(models, only=args.case, tags=args.tag,
                                   network=args.network, on_result=show))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(evals.format_report(report, verbose=args.verbose))
    path = evals.save(report)
    print(f"\nreport: {path}")
    failed = sum(s["failed"] + s["errors"] for s in report["by_model"].values())
    sys.exit(1 if failed else 0)


def forward_cmd(engine: str | None):
    """Read or set the machine-wide engine.

    The TUI face of Settings → Executors → Forward everything. Over SSH there is
    no menu bar to carry the forwarding chip, so this prints the state plainly and
    names what is deliberately not forwarded — a headless box quietly answering as
    a different agent is exactly the surprise this wording exists to prevent.
    """
    from . import config as cfgmod
    from . import executors as execmod

    cfg = cfgmod.load_config()
    if not engine:
        cur = execmod.resolve_engine(cfg)
        if cur == "aria":
            print(f"answering with {cfg.get('agent_name', 'Aria')} (the built-in agent)")
        else:
            print(f"forwarding every request to {cur}")
            print("  (apps and App Studio still use the built-in agent — they need its tools)")
        return

    want = "aria" if engine == "off" else engine
    if want == "claude-code":
        info = execmod.available()
        if not info.get("available"):
            print(info.get("reason", "Claude Code is not available"))
            return
    elif want != "aria":
        info = execmod.probe(want)
        if not info.get("installed"):
            print(info.get("why_not") or f"{want} is not installed")
            if info.get("install_cmd"):
                print(f"  install it: {info['install_cmd']}  ({info.get('licence', '')})")
            return
    cfg["engine"] = want
    cfgmod.save_config(cfg)
    if want == "aria":
        print(f"answering with {cfg.get('agent_name', 'Aria')} again")
    else:
        print(f"forwarding every request to {want}")
        print("  chat · prompt bar · copilot · Telegram · API · scheduled turns")
        print("  not forwarded: apps and App Studio (they depend on the built-in tools)")
    print("  a running server picks this up on its next turn")


def profile_cmd(want: str | None):
    """Show or set the footprint profile — the Pi switch.

    The TUI face of it, and the one the installer calls for `--lite`. Printing
    what it changes rather than just the word: a profile whose effects are not on
    screen is a machine behaving differently for reasons nobody can see.
    """
    from . import config as cfgmod
    from . import mcp_store as mcpmod
    from . import profile as profmod

    cfg = cfgmod.load_config()
    if not want:
        print(f"profile: {profmod.describe(cfg)}")
        m = profmod.machine()
        print(f"  machine:   {m['ram_mb']} MB RAM · {m['cores']} cores · {m['arch']}"
              + (f" · {m['board']}" if m["board"] else ""))
        try:
            size = mcpmod.INDEX_PATH.stat().st_size
            print(f"  MCP cache: {size // 1024} kB at {mcpmod.INDEX_PATH}")
        except OSError:
            print("  MCP cache: nothing on disk")
        print()
        print("  bento profile lite   # fetch the MCP catalogue only while you search")
        print("  bento profile full   # keep it, refresh it daily")
        print("  bento profile auto   # decide from this machine")
        return
    ok, msg = profmod.apply(cfg, want)
    if not ok:
        print(msg)
        raise SystemExit(2)
    cfgmod.save_config(cfg)
    print(f"profile: {msg}")
    # Light mode means nothing kept, so the cache goes NOW rather than at the next
    # maintenance pass — somebody switching to lite on a full SD card is asking
    # for the space back today.
    if profmod.settings(cfg)["mcp_cache"] == "discard":
        try:
            size = mcpmod.INDEX_PATH.stat().st_size
            mcpmod.INDEX_PATH.unlink()
            print(f"  deleted the MCP catalogue cache ({size // 1024} kB) — "
                  f"the next search fetches it again")
        except OSError:
            pass
    print("  a running server picks this up on its next maintenance pass")


def brain_cmd(executor: str | None, model: str | None):
    """Read or set the brain: which executor answers, and which of ITS models.

    The TUI face of Settings → AI providers. `bento forward` remains the narrow
    "answer as another agent" switch; this is the whole choice, and it is the one
    that matters on a headless box — over SSH there is no picker and no chip, so
    the list prints what could answer, what it would run on, and why anything
    missing is missing.
    """
    import asyncio as _aio

    from . import config as cfgmod
    from . import executors as execmod
    from . import providers as provmod

    cfg = cfgmod.load_config()
    try:
        models = _aio.run(provmod.available_models(cfg))
    except Exception as exc:                       # a provider that cannot be asked
        print(f"(could not ask every provider: {exc})")
        models = []
    state = execmod.brains(cfg, models)
    cur = state["current"]

    if not executor:
        print(f"answering with: {cur['executor'] or '(nothing set)'}"
              + (f" · {cur['model']}" if cur["model"] else ""))
        print()
        for e in state["executors"]:
            mark = "▸" if e["id"] == cur["executor"] else " "
            head = f" {mark} {e['id']:<12} {e['name']}"
            print(head + (f"  [{e['detail']}]" if e["detail"] else ""))
            if not e["available"]:
                print(f"      {e['reason']}")
                if e["install_cmd"]:
                    print(f"      install: {e['install_cmd']}")
                continue
            names = ", ".join(m["id"] or "(its own default)" for m in e["models"][:16])
            print(f"      models: {names}"
                  + (f" … +{len(e['models']) - 16}" if len(e["models"]) > 16 else ""))
        print()
        print("set it with:  bento brain <executor> [model]")
        return

    ok, msg = execmod.set_brain(cfg, executor, model or "", models)
    if not ok:
        print(msg)
        raise SystemExit(1)
    cfgmod.save_config(cfg)
    print(f"answering with {msg}")
    print("  a running server picks this up on its next turn")


def tunnel_cmd(on: bool, off: bool, public: bool, provider: str, install: bool = False):
    """Show or change how this machine is reached from elsewhere.

    The TUI face matters more here than anywhere: a headless box is exactly the
    one you cannot walk over to in order to read its address off the screen.
    """
    import asyncio as _aio
    from . import config as cfgmod
    from . import tunnel as tunmod

    cfg = cfgmod.load_config()
    if install:
        ok, message = _aio.run(tunmod.install(provider or "cloudflared"))
        print(("  " if ok else "  refused: ") + message)
        return
    if off:
        ok, message = _aio.run(tunmod.stop(cfg))
        print(("  " if ok else "  refused: ") + message)
        return
    if on:
        ok, message, url = _aio.run(tunmod.start(cfg, provider or "tailscale", public))
        print(("  " if ok else "  refused: ") + message)
        if url:
            print(f"  {url}")
        return

    st = _aio.run(tunmod.status(cfg))
    if st.get("gate"):
        print(f"  not publishable yet: {st['gate']}")
        print()
    reach = st.get("reachable") or []
    if reach:
        print("  reachable now:")
        for r in reach:
            print(f"    {r['url']:<46} {r['via']} — {r['who']}")
    else:
        print("  reachable only from this machine (remote access is off)")
    print()
    for p in st.get("providers") or []:
        mark = "●" if p["available"] else "○"
        print(f"  {mark} {p['title']}: {p.get('reason') or p.get('needs') or 'ready'}")
        if p.get("install_cmd"):
            print(f"      install it:  agentos tunnel --install --provider {p['id']}")
    print()
    print("  agentos tunnel --on [--public] [--provider tailscale] | --off")


def _wrap_plain(text: str, indent: int, width: int = 78) -> str:
    """Wrap to the terminal, continuation lines aligned under the first.

    A four-step walkthrough printed as four unbroken lines is unreadable in an
    80-column SSH session, which is the only place this view is really used.
    """
    import textwrap
    return textwrap.fill(text, width=width, subsequent_indent=" " * indent).strip()


def folders_cmd(action: str, path: str, mode: str, users: str) -> None:
    """Show or change the folders the agent may work in, and who may work there.

    The TUI face of Settings → Sandbox → Safe folders. It matters most exactly
    where there is no settings window: the server nobody logs into is the one
    whose data folders somebody has to open up over SSH.

    Sharing is an ADMIN act — /api/config already refuses a non-admin the whole
    `sandbox` key — and this writes the same setting, so a machine with accounts
    should be administered by someone who has one.
    """
    from . import config as cfgmod
    from .tools import (FOLDER_MODES, check_safe_folder, folder_problems,
                        folder_risk, folder_shares)

    cfg = cfgmod.load_config()

    def _show():
        shares = folder_shares(cfg)
        if not shares:
            print("  no shared folders — the agent works in the workspace only")
        from .tools import share_label
        for sh in shares:
            who = share_label(sh["users"])
            print(f"  {sh['mode']:<3} {sh['path']:<44} {who}")
            # The caution belongs in the LIST as well as at the moment of adding:
            # whoever reviews what this machine has opened up is usually not the
            # person who opened it.
            if (risk := folder_risk(sh["path"], sh["mode"])):
                print(f"      ⚠ {risk}")
        for entry, why in folder_problems(cfg):
            print(f"  !   {entry:<44} not in use — {why}")

    if action in ("", "list"):
        _show()
        print("\n  bento folders add /data/reports --mode ro --users ada,bob")
        return

    raw = list((cfg.get("sandbox") or {}).get("folders") or [])
    if action == "add":
        if not path:
            print("  which folder? e.g. bento folders add /data/reports"); return
        p, why = check_safe_folder(path)
        # Refuse at the point of decision. Writing an entry that the loader will
        # drop is how a setting comes to list a folder nobody can use.
        if not p:
            print(f"  refused: {why}"); return
        if mode not in FOLDER_MODES:
            print(f"  mode is one of {', '.join(FOLDER_MODES)}"); return
        from .tools import share_users
        named = [u.strip() for u in (users or "").replace(",", " ").split() if u.strip()]
        ids, unknown = share_users(named)
        if unknown:
            print(f"  no account called {', '.join(unknown)} (bento user list shows them)"); return
        who = ids
        raw = [r for r in raw if _folder_path_of(r) != p]      # replace, never duplicate
        raw.append({"path": p, "mode": mode, "users": who})
        cfg.setdefault("sandbox", {})["folders"] = raw
        cfgmod.save_config(cfg)
        print(f"  shared {p} ({mode}) with {', '.join(named) if named else 'everyone'}")
        if (risk := folder_risk(p, mode)):
            print(f"  ⚠ {risk}")
        return
    if action == "remove":
        p = os.path.realpath(os.path.expanduser(path or ""))
        keep = [r for r in raw if _folder_path_of(r) != p]
        if len(keep) == len(raw):
            print(f"  not shared: {p}"); return
        cfg.setdefault("sandbox", {})["folders"] = keep
        cfgmod.save_config(cfg)
        print(f"  no longer shared: {p}")
        return
    print("  usage: bento folders [list|add|remove] [PATH] [--mode ro|rw] [--users a,b]")


def _folder_path_of(entry) -> str:
    """The real path of a configured entry, in either shape."""
    raw = entry if isinstance(entry, str) else (entry or {}).get("path") or ""
    return os.path.realpath(os.path.expanduser(str(raw)))


def channels_news(mute: str = "", unmute: str = "", account: str = "", place: str = "") -> None:
    """`bento channels news`: what goes to an account's phones, a kind by a channel (goalnews.py), and `--mute` /
    `--unmute` with all, today, a kind (results, updates…), telegram, whatsapp, `results on whatsapp` or a name.
    `--place NAME=CHAT` gives one goal or mission a chat of its own. With accounts and none named, everybody's."""
    from . import config as cfgmod, goalnews, users as usersmod
    if place:
        cfg, store = _open_store(account)
        name, _, where = place.partition("=")
        hit, chats = goalnews.find(store, name.strip()), goalnews.chats_known(cfg, store)
        if not hit or hit["ref"].partition(":")[0] not in ("goal", "mission"):
            print(f"✗ I can’t tell what “{name.strip()[:60]}” is. Say a goal’s or a mission’s name as it’s written in Bento.")
            raise SystemExit(1)
        want = where.strip().lower()
        if want:
            got = [c for c in chats if want in (c["chat"], c["name"].lower())] or [c for c in chats if want in c["name"].lower()]
            if len(got) != 1:
                print(f"✗ {'More than one chat fits' if got else 'No chat of yours is called'} “{where.strip()[:60]}”. The chats a goal can talk in:")
                for c in chats:
                    print(f"    {goalnews.TITLES[c['channel']]} · {c['name']} ({c['kind']}, {c['chat']})")
                if not chats:
                    print("    none yet. Add the bot to a group and allow it: bento channels who")
                raise SystemExit(1)
            said = goalnews.change(cfg, {"ref": hit["ref"], "title": hit["title"], "channel": got[0]["channel"], "chat": got[0]["chat"], "name": got[0]["name"]})
        else:
            had = [p for p in goalnews.conf(cfg)["places"] if p["ref"] == hit["ref"]]
            if not had:
                print(f"  “{hit['title']}” already tells you in your own chat.")
                return
            said = " ".join(goalnews.change(cfg, {"ref": hit["ref"], "title": hit["title"], "channel": p["channel"], "chat": ""}) for p in had)
        cfgmod.save_config(cfg)
        goalnews.record(store, said, "tui")
        print("✓ " + said)
        return
    if not account and not mute and not unmute and usersmod.enabled():
        for u in usersmod.list_users():
            print(f"{u.get('display') or u['name']}")
            channels_news(account=u["name"])
            print()
        return
    cfg, store = _open_store(account)
    for verb_, what in (("/mute", mute), ("/unmute", unmute)):
        if what:
            said, patch = goalnews.command(cfg, store, f"{verb_} {what}")
            if not patch:
                print("✗ " + said)
                raise SystemExit(1)
            cfgmod.save_config(cfg)
            goalnews.record(store, said, "tui")
            print("✓ " + said.replace("/unmute brings it back.", "bento channels news --unmute all brings it back."))
            return
    v = goalnews.view(cfg)
    off = (cfg.get("approvals") or {}).get("off") or []
    mark = lambda ok: ("✓" if ok else "✗").center(10)                                              # noqa: E731
    print("  What Bento tells you on your phone: " + (("quiet until " + v["until_words"]) if v["until"] else "on" if v["on"] else "muted"))
    print("    " + "".ljust(40) + "".join(goalnews.TITLES[c].center(10) for c in goalnews.CHANNELS))
    print("    " + "Steps that need your yes".ljust(40) + "".join(mark(c not in off) for c in goalnews.CHANNELS))
    for k in v["kinds"]:
        print("    " + k["title"].ljust(40) + "".join(mark((v["on"] or k["id"] == "reminder") and k["cells"][c] and c not in v["off"]) for c in goalnews.CHANNELS))
    print("    " + "Security and device alarms".ljust(40) + "".join("always".center(10) for _ in goalnews.CHANNELS))
    for m in v["muted"]:
        print(f"    ✗ muted: {m['title'] or m['ref']}")
    for p in v["places"]:
        print(f"    → {p['title'] or p['ref']}: in “{p['name'] or p['chat']}” on {p['where']}")
    if not account or not usersmod.enabled():
        print("\n  bento channels news --mute all|today|questions|steps|results|problems|reminders|people|notes|updates|pictures|telegram|whatsapp|NAME"
              "\n  Add “on whatsapp” or “on telegram” for one phone. --unmute takes the same."
              "\n  bento channels news --place \"GOAL=GROUP\" gives a goal a chat of its own, so goals don’t all talk in one. GOAL= brings it back.")


def channels_approvals(sets: list | None = None, account: str = "") -> None:
    """Where approvals are asked besides the screens: Settings → Channels → Approvals in a
    terminal. `--set telegram=off` (or on, or whatsapp=…) for this machine, or for one
    account with `--account NAME`. Whether a phone is connected is the server's to say;
    this prints only the switch."""
    from . import config as cfgmod
    from . import users as usersmod
    names = {"telegram": "Telegram", "whatsapp": "WhatsApp"}
    accts = []
    try:
        accts = usersmod.list_users() if usersmod.enabled() else []
    except Exception:
        accts = []
    if account:
        u = next((x for x in accts if account in (x.get("name"), x.get("id"))), None)
        if not u:
            print(f"✗ no account named {account}")
            return
        homes = [(u.get("name") or u["id"], u["id"])]
    else:
        homes = [("this machine", "")] if not accts else [(u.get("name") or u["id"], u["id"]) for u in accts]
    if sets and len(homes) > 1:
        print("✗ name the account: --account <name>")
        return
    for label, uid in homes:
        cfg = usersmod.cfg_for(uid) if uid else cfgmod.load_config()
        ap = cfg.setdefault("approvals", {})
        off = [c for c in (ap.get("off") or []) if c in names]
        for kv in sets or []:
            k, _, v = kv.partition("=")
            k, v = k.strip().lower(), v.strip().lower()
            if k not in names or v not in ("on", "off"):
                print(f"✗ {kv}: use telegram=on|off or whatsapp=on|off")
                return
            off = [c for c in off if c != k] + ([k] if v == "off" else [])
        if sets:
            ap["off"] = off
            if uid:
                usersmod.save_user_cfg(uid, cfg)
            else:
                cfgmod.save_config(cfg)
        print(f"  {label}: approvals are asked on the desktop"
              + "".join(f", {names[c]}" for c in names if c not in off)
              + ". A chat that asked from a phone is always asked there too.")
    if sets:
        print("  A running server keeps its own copy: restart it (bento restart), or change it in "
              "Settings → Channels → Approvals instead.")


def channels_who(allow: str = "", block: str = "") -> None:
    """Who may talk to the agent on Telegram and WhatsApp, waiting first: Settings →
    Channels → Authorization, in a terminal. Reads the machine's home and every
    account's, because each account's bot keeps its own requests."""
    import pathlib
    from . import chanauth
    from . import config as cfgmod
    from . import memory as memmod
    from . import users as usersmod
    homes = [("this machine", cfgmod.AGENTOS_HOME, "")]
    try:
        for u in usersmod.list_users():
            homes.append((u.get("name") or u["id"], usersmod.home_for(u["id"]), u["id"]))
    except Exception:
        pass
    ref = allow or block
    shown = False
    seen: set = set()
    for label, home, uid in homes:
        db = pathlib.Path(home) / "agentos.db"
        if not db.exists() or db.resolve() in seen:
            continue
        seen.add(db.resolve())
        store = memmod.Store(str(db))
        cfg = cfgmod.load_config() if not uid else usersmod.cfg_for(uid)
        if ref:
            try:
                said = chanauth.decide(store, ref, bool(allow), "an admin, in a terminal")
            except ValueError as e:
                print(f"✗ {e}")
                return
            if said in ("allowed", "blocked"):
                print(f"✓ {ref} {said} ({label}). They'll be answered from their next message; "
                      f"from the desktop or your phone they are also told.")
                return
            continue
        items = chanauth.rows(store, cfg or {})
        if not items:
            continue
        shown = True
        s = chanauth.summary(items)
        print(f"\n  {label}: {s['waiting']} waiting · {s['allowed']} let in · {s['blocked']} blocked")
        for r in items:
            mark = {"waiting": "?", "allowed": "●", "blocked": "✗"}[r["state"]]
            kind = "group" if r["kind"] == "group" else "person"
            print(f"    {mark} {r['channel']:<8} {kind:<6} {r['name'][:34]:<34} {chanauth.STATES[r['state']]:<16} {r['ref']}")
    if ref:
        print(f"✗ nobody by {ref} has written to any account here")
        return
    if not shown:
        print("  Nobody has written on Telegram or WhatsApp yet.")
        return
    print("\n  bento channels who --allow <ref>   lets one in; --block <ref> stops one.")


def channels_cmd(channel: str | None, on: bool, off: bool, posture: str | None,
                  sets: list | None = None, pair: bool = False, unpair: bool = False):
    """Show or change the ways in.

    The TUI face of Settings → Channels. This is the face that matters most on a
    headless machine: the box you can only reach over SSH is exactly the one where
    "who can talk to this, and how far do I trust it" needs answering, and there
    is no settings window there to answer it in.
    """
    from . import config as cfgmod
    from . import channels as chmod

    cfg = cfgmod.load_config()
    if not channel:
        for c in chmod.state(cfg):
            mark = {"on": "●", "off": "○", "needs": "!"}.get(c["status"], "·")
            trust = c["posture_label"] + ("" if c["own_gate"]
                                          else f" (follows {c['posture_from']})")
            print(f"  {mark} {c['title']:<16} {c['detail']:<34} {trust}")
            print(f"      {c['reach']}")
            # "needs Bot token" names the gap and not the way out of it, and this is
            # the surface where that hurts most: a headless box has no Settings panel
            # to go and read. Only for what is actually unconfigured — a working
            # channel does not need reminding how it was set up.
            if c["status"] == "needs" and c.get("setup"):
                for i, line in enumerate(c["setup"], 1):
                    # The registry marks emphasis for the desktop; a terminal wants
                    # the words, not the asterisks.
                    plain = line.replace("**", "").replace("`", "")
                    print(f"        {i}. {_wrap_plain(plain, 11)}")
        print()
        print("  agentos channels <id> --on|--off --posture "
              f"{'|'.join(chmod.POSTURE_LABELS)}")
        return

    if channel not in chmod.BY_ID:
        print(f"no such channel: {channel}")
        print("  known: " + ", ".join(chmod.BY_ID))
        return

    patch: dict = {}
    if on:
        patch["enabled"] = True
    if off:
        patch["enabled"] = False
    if posture:
        patch["posture"] = posture
    known = {f.key for f in chmod.BY_ID[channel].fields}
    for pair in (sets or []):
        key, _, val = str(pair).partition("=")
        key = key.strip()
        if key not in known:
            print(f"  {chmod.BY_ID[channel].title} has no field '{key}'"
                  + (f" — it takes: {', '.join(sorted(known))}" if known else ""))
            return
        patch[key] = val
    if channel == "whatsapp" and (pair or unpair):
        _whatsapp_pair_cli(cfg, unpair=unpair)
        return
    if not patch:
        c = next(x for x in chmod.state(cfg) if x["id"] == channel)
        print(f"  {c['title']} — {c['detail']}")
        print(f"  who: {c['reach']}")
        print(f"  trust: {c['posture_label']}"
              + ("" if c["own_gate"] else f" (follows {c['posture_from']})"))
        if c.get("note"):
            print(f"  note: {c['note']}")
        for f in chmod.BY_ID[channel].fields:
            print(f"    --set {f.key}={'…' if f.secret else '<value>'}"
                  f"{'  (set)' if c['set'].get(f.key) else ''}  {f.label}")
        if channel == "whatsapp":
            _whatsapp_webhook_note(cfg)
        return

    ok, message = chmod.save(cfg, channel, patch)
    cfgmod.save_config(cfg)          # a partial change still persists what took
    print(("  " if ok else "  refused: ") + message)
    if ok:
        print("  a running server picks this up on its next turn")
        if channel == "whatsapp":
            _whatsapp_webhook_note(cfg)


def _qr_ascii(data: str) -> str:
    """A scannable QR in a terminal, with no new dependency.

    `qrcode` is not a dependency of AgentOS and adding one for a pairing screen
    would be a poor trade, so this encodes it here. Two rows per line via the
    half-block character, because a QR drawn one row per line is twice as tall as
    most terminals and scans badly when it wraps.
    """
    try:
        import qrcode                      # present on some machines; use it if so
        q = qrcode.QRCode(border=1)
        q.add_data(data)
        q.make(fit=True)
        m = q.get_matrix()
    except Exception:
        return ""
    out = []
    for y in range(0, len(m), 2):
        row = ""
        for x in range(len(m[0])):
            top, bot = m[y][x], (m[y + 1][x] if y + 1 < len(m) else False)
            row += "█" if top and bot else "▀" if top else "▄" if bot else " "
        out.append(row)
    return "\n".join(out)


def _whatsapp_pair_cli(cfg: dict, unpair: bool = False):
    """Link this machine to WhatsApp from a terminal.

    The QR is the whole reason this verb exists. On a headless box there is no
    browser to render one, and telling somebody to "open Settings → Channels" on a
    machine with no screen is the kind of instruction that makes a feature
    theoretical. So it is drawn here, in the terminal, and failing that the raw
    payload is printed so it can be turned into a QR anywhere.
    """
    import json as _json
    import urllib.request
    from . import wa_baileys

    base = f"http://127.0.0.1:{cfg.get('port', 8321)}"

    def api(path, method="GET"):
        req = urllib.request.Request(base + path, method=method)
        with urllib.request.urlopen(req, timeout=180) as r:
            return _json.loads(r.read() or b"{}")

    if unpair:
        try:
            api("/api/whatsapp/link", method="DELETE")
            print("✓ unlinked — the device credentials and the paired chat are gone")
        except Exception as e:
            print(f"could not reach the Bento server at {base}: {e}")
            sys.exit(1)
        return

    gap = wa_baileys.why_not()
    if gap:
        # The component ladder, in a terminal: say what is missing, what it costs,
        # and the exact command — then stop. Nothing installs without a yes.
        from . import components
        comp = components.CATALOG["whatsapp-bridge"]
        print(f"\n  {gap}\n")
        print(f"  {comp['title']} — {comp['licence']}")
        print(f"  {comp['unlocks']}\n")
        cmd = components.install_command(comp)
        if cmd:
            print(f"  Install it with:\n    {cmd}\n")
            print("  or from the desktop: Settings → Channels → WhatsApp → Install")
        else:
            print(f"  {components.unavailable_reason(comp)}")
        sys.exit(1)

    print("  starting the WhatsApp Web bridge…")
    try:
        d = api("/api/whatsapp/link", method="POST")
    except Exception as e:
        print(f"could not reach the Bento server at {base}: {e}")
        print("is it running?  systemctl --user status agentos.service")
        sys.exit(1)

    if d.get("state") == "ready":
        print("✓ already linked — this machine is connected to WhatsApp.")
        return
    qr = d.get("qr") or ""
    if not qr:
        print(f"  no pairing code arrived: {d.get('error') or d.get('state') or 'unknown'}")
        sys.exit(1)
    art = _qr_ascii(qr)
    print()
    if art:
        print(art)
    else:
        print("  (install `qrcode` to render this here: uv pip install qrcode)")
        print("  pairing payload:\n")
        print("   " + qr)
    print("\n  On your phone: WhatsApp → Settings → Linked devices → Link a device,")
    print("  and scan the code above. It expires after about 20 seconds; re-run")
    print("  this command for a fresh one.\n")
    print("  Then message this WhatsApp from your phone — the first chat to write")
    print("  becomes the owner. Check with: bento channels whatsapp")


def _whatsapp_webhook_note(cfg: dict):
    """The callback URL, or the sentence that says why there is not one yet.

    A webhook channel that is "on" but unreachable receives nothing, forever, with
    no error anywhere. Over SSH there is no settings page to notice that on, so the
    terminal has to say it out loud.
    """
    import asyncio as _aio

    from . import whatsapp as wamod
    try:
        reach = _aio.run(wamod.reachability(cfg))
    except Exception:
        reach = {"reachable": False, "why": "could not check how this machine is reachable"}
    if reach.get("reachable"):
        print(f"  webhook URL (paste into developers.facebook.com):\n    {reach['webhook']}")
    else:
        print(f"  not reachable yet: {reach.get('why', '')}")


def delegate(prompt: str, workdir: str | None, tools: str | None,
             model: str | None, budget: float | None):
    """Hand a task to an executor from the terminal.

    The TUI face of Settings → Executors: over SSH there is no model picker, so
    the envelope is stated as flags instead — and printed before the run starts,
    because delegating work to another agent should never be silent about what
    that agent was allowed to touch.
    """
    import asyncio

    from . import config as cfgmod
    from . import executors as execmod

    info = execmod.available()
    if not info.get("available"):
        print(info.get("reason", "no executor available"))
        if info.get("install"):
            print(f"  {info['install']}")
        return

    cfg = cfgmod.load_config()
    conf = (cfg.get("executors") or {}).get("claude_code") or {}
    env = execmod.Envelope(
        workspace=workdir or conf.get("workspace") or str(cfgmod.AGENTOS_HOME / "workspace"),
        tools=tuple(t.strip() for t in tools.split(",") if t.strip()) if tools
              else tuple(conf.get("tools") or execmod.CHAT_TOOLS),
        model=model or conf.get("model", ""),
        budget_usd=budget if budget is not None
                   else float(conf.get("budget_usd", execmod.DEFAULT_BUDGET_USD)),
        shares=execmod.shares_of(cfg),
        person=True,        # somebody at this terminal, in their own session
        unjailed_ok=bool(conf.get("unjailed_ok")),
    ).sanitized()
    print(f"→ {env.describe()}\n")

    run = execmod.Run()

    async def emit(ev: dict):
        kind = ev.get("type")
        if kind == "text_delta":
            print(ev.get("text", ""), end="", flush=True)
        elif kind == "tool_start":
            print(f"\n  · {ev.get('name')}", flush=True)
        elif kind == "error":
            print(f"\n  ! {ev.get('message')}", flush=True)

    try:
        asyncio.run(execmod.run_task(prompt, env, emit, run))
    except KeyboardInterrupt:
        execmod.stop(run)
        print("\nstopped.")
        return
    print(f"\n\n— {run.turns} turn(s), ${run.cost_usd:.4f}")


def doctor(fix: bool = False, session: bool = False, every: bool = False):
    """Environment sanity: the checks that catch every 'it hangs' class of incident.
    With fix=True, auto-remediate what is safe to fix and print sudo steps for the rest."""
    import json as _json
    import shutil
    import socket
    from . import dbcrypt
    import subprocess
    import urllib.request
    from . import config as cfgmod

    ok = lambda m: print(f"  \033[32m✓\033[0m {m}")           # noqa: E731
    warn = lambda m: print(f"  \033[33m!\033[0m {m}")         # noqa: E731
    bad = lambda m: print(f"  \033[31m✗\033[0m {m}")          # noqa: E731
    # An extra this machine simply hasn't got isn't a fault: a dozen of them, marked as warnings, met
    # everybody who ran this on a healthy new machine. They are counted, and shown with --all.
    extras: list = []
    extra = warn if every or fix or session else extras.append
    fixed = lambda m: print(f"  \033[36m⚑ fixed:\033[0m {m}")  # noqa: E731
    todo = lambda m: print(f"  \033[35m→ do:\033[0m {m}")     # noqa: E731

    def run(argv):
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=15)
        except Exception:
            return None

    cfg = cfgmod.load_config()
    port = cfg.get("port", 8321)
    print("Bento doctor" + ("  (--fix: auto-repair on)" if fix else "") + "\n")

    # --session answers one question — what can draw the desktop here — and it is
    # the only thing worth printing when that is what you are asking. Every probe
    # runs in a subprocess, because the failures it looks for are aborts and
    # segfaults inside GTK and WebKit.
    if session:
        from . import sessiondoctor
        sessiondoctor.report(ok, warn, bad, todo)
        return

    # 1. who owns the port?
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/build/status", timeout=3) as r:
            _json.loads(r.read())
        ok(f"server responding on 127.0.0.1:{port}")
    except urllib.error.HTTPError as e:
        # An ANSWER, just not one this caller is allowed to read. `/api/build/status`
        # needs a session, so on a machine with accounts doctor was accusing its own
        # healthy server of being "another app" — the one check whose whole job is
        # telling those two apart. Only a stranger fails to speak HTTP at all.
        if e.code in (401, 403):
            ok(f"server responding on 127.0.0.1:{port} (locked by this machine's accounts)")
        else:
            bad(f"port {port} answers HTTP {e.code} — something is there, but not a healthy Bento")
    except Exception:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                bad(f"port {port} is taken but does not answer like Bento — another app owns it")
            else:
                warn(f"no server on port {port} (start with: bento serve)")

    # 2. duplicate instances (the crash-loop incident class)
    try:
        out = subprocess.run(["pgrep", "-fc", "agentos serve"], capture_output=True, text=True)
        n = int(out.stdout.strip() or 0)
        if n > 1:
            bad(f"{n} 'bento serve' processes are running — they will fight over the port and the DB")
        elif n == 1:
            ok("exactly one server process")
    except Exception:
        pass
    r = run(["systemctl", "--user", "is-active", "agentos"])
    if r is not None:
        st = r.stdout.strip()
        if st == "activating":
            bad("systemd unit 'agentos' is crash-looping (activating)")
            if fix:
                # if something already answers the port, the unit is the loser of a
                # port war and should stand down; otherwise stopping is still safe
                run(["systemctl", "--user", "stop", "agentos"])
                after = run(["systemctl", "--user", "is-active", "agentos"])
                if after and after.stdout.strip() != "activating":
                    fixed("stopped the crash-looping unit (re-enable later with: "
                          "systemctl --user start agentos)")
                else:
                    todo("systemctl --user stop agentos   (couldn't stop it automatically)")
            else:
                todo("bento doctor --fix   (or: systemctl --user stop agentos)")
        elif st == "active":
            ok("systemd user service active")
        else:
            warn(f"the background service isn't running ({st or 'no user services here'}): bento service start")

    # 3. Ollama + VRAM pressure
    base = cfg["providers"]["ollama"]["base_url"]
    try:
        with urllib.request.urlopen(f"{base}/api/ps", timeout=3) as r:
            loaded = _json.loads(r.read()).get("models", [])
        ok(f"ollama up at {base} ({len(loaded)} model(s) loaded)")
        for m in loaded:
            gb = m.get("size_vram", 0) / 1e9
            pinned = (str(m.get("expires_at", "")).startswith("2")
                      and int(str(m.get("expires_at", "0"))[:4] or 0) > 2100)
            (warn if pinned else ok)(
                f"  loaded: {m['name']} ({gb:.1f}GB VRAM)"
                + (" — pinned forever (keep_alive=-1)" if pinned else ""))
            if pinned and fix:
                try:
                    req = urllib.request.Request(
                        f"{base}/api/generate", method="POST",
                        data=_json.dumps({"model": m["name"], "keep_alive": 0}).encode(),
                        headers={"Content-Type": "application/json"})
                    urllib.request.urlopen(req, timeout=10).read()
                    fixed(f"released {m['name']} from VRAM (keep_alive=0 for this run)")
                except Exception:
                    todo(f"ollama stop {m['name']}")
    except Exception:
        (warn if str(cfg.get("default_model") or "").startswith("ollama/") else extra)(f"ollama not reachable at {base} (local models unavailable)")
    # exposure check: an unauthenticated Ollama on 0.0.0.0 is reachable by the whole LAN
    r = run(["ss", "-tln"])
    if r is not None:
        for line in r.stdout.splitlines():
            if ":11434" in line and ("0.0.0.0:11434" in line or "*:11434" in line or "[::]:11434" in line):
                bad("ollama listens on ALL interfaces (OLLAMA_HOST=0.0.0.0) — the LAN can use it")
                # needs root to edit the service → always guidance, never auto-sudo
                todo("set OLLAMA_HOST=127.0.0.1: edit /etc/systemd/system/ollama.service.d/*.conf "
                     "(or `launchctl setenv` on macOS), then restart ollama")
                break

    # 3a. The profile — what this machine has decided to keep. On a Pi it is the
    # line that explains why the MCP Store is slower and the database smaller.
    try:
        from . import profile as profmod
        ok(f"profile {profmod.describe(cfg)}")
    except Exception as exc:
        warn(f"could not read the profile: {exc}")

    # 3b. The brain. "What will answer a turn here" is the first thing to check on
    # a headless box, and it was the one thing this report did not say — a machine
    # with no reachable model looks healthy in every other line.
    try:
        import asyncio as _aio

        from . import executors as _exec
        from . import providers as _prov
        _models = _aio.run(_prov.available_models(cfg))
        _brain = _exec.brains(cfg, _models)
        _cur, _ex = _brain["current"], None
        _ex = next((e for e in _brain["executors"] if e["id"] == _cur["executor"]), None)
        _hidden = _exec.hidden_signin("claude-code") if _exec.claude_exe() else ""
        if _hidden and _cur["executor"] == "claude-code":
            bad(_exec.signin_words("claude-code", _hidden))
        elif _ex and _ex["available"]:
            ok(f"answering with {_ex['name']} · {_cur['model'] or 'its own default'}")
        elif _ex:
            bad(f"set to answer with {_ex['name']}, which cannot: {_ex['reason']}")
        else:
            warn("no brain set — nothing can answer a turn yet")
            todo("bento setup            # adds one, step by step")
        if _hidden and _cur["executor"] != "claude-code":
            warn(_exec.signin_words("claude-code", _hidden))
    except Exception as exc:
        warn(f"could not work out what answers turns here: {exc}")

    # 4. DB
    try:
        db = dbcrypt.connect(str(cfgmod.DB_PATH), timeout=3)
        mode = db.execute("PRAGMA journal_mode").fetchone()[0]
        if mode != "wal" and fix:
            new = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            db.execute("PRAGMA busy_timeout=5000")
            if new == "wal":
                fixed("set db journal_mode=WAL")
                mode = new
        integ = db.execute("PRAGMA integrity_check").fetchone()[0]
        (ok if mode == "wal" else warn)(f"db journal_mode={mode}")
        (ok if integ == "ok" else bad)(f"db integrity: {integ}")
        try:
            from . import integrity as _integrity
            _st = _integrity.status()
            _st["watching"] = _server_up()
            _st["line"] = _integrity.line(_st)
            (bad if _st["held"] or _st["sealed"] == "bad" else ok)(f"security: {_st['line']}")
        except Exception as e:  # noqa: BLE001 - a doctor keeps going
            warn(f"security: could not check ({type(e).__name__})")
        # How much disk it is using, and what is using it. On an SD card this is
        # the number that matters and nothing reported it — a database that grows
        # every day is invisible until the machine cannot write at all.
        size = 0
        for suffix in ("", "-wal", "-shm"):
            try:
                size += os.path.getsize(str(cfgmod.DB_PATH) + suffix)
            except OSError:
                pass
        mb = size / 1_048_576
        rows = db.execute("SELECT count(*) FROM logs").fetchone()[0]
        ret = (cfg.get("retention") or {})
        line = f"database {mb:.1f} MB, {rows} log rows"
        if mb > 2000:
            bad(line + " — that is a lot for an SD card")
            todo("bento config retention.logs_days 7   # and restart, or prune by hand")
        elif mb > 500:
            warn(line)
        else:
            ok(line + (" · retention off" if not ret.get("enabled", True) else
                       f" · keeping {ret.get('logs_days', 30)}d of logs"))
    except Exception as e:
        bad(f"db check failed: {e}")
    # the browser Bento drives (ownbrowser.py): none, the machine's, or its own and how old
    try:
        from . import cdpbrowser as _cb
        from . import ownbrowser as _ob
        _b = _ob.status(system=_cb.system_binary(), setting=_cb._named(cfg))
        _lvl = bad if (_b["own"] or {}).get("missing") else warn if (_b["using"] == "none" or _b["stale"]) else ok
        _lvl("browser: " + _b["line"] + ("  (bento browser install)" if _b["using"] == "none" and _b["can_install"]
                                         else "  (bento browser update)" if _b["stale"] else ""))
    except Exception as e:
        warn(f"browser: could not check ({type(e).__name__})")
    # a copy somewhere else (offsite.py): a backup on this disk is lost with the disk
    try:
        from . import offsite as _offsite
        _o = _offsite.state(cfg=cfg)
        {"ok": ok, "warn": warn, "bad": warn}[_o["level"]](f"copy elsewhere: {_o['line']}")
        if _o["level"] != "ok" and _o["doors"]:
            todo("bento standby pair URL CODE   # a second Bento keeps a sealed copy; or `bento backup DIR` to another disk")
    except Exception as e:  # noqa: BLE001 - a doctor keeps going
        warn(f"copy elsewhere: could not check ({type(e).__name__})")
    # the databases and the disk, encrypted at rest or not (dbcrypt.py, diskcrypt.py)
    try:
        from . import dbcrypt as _dbc
        from . import diskcrypt as _dkc
        _st = _dbc.status()
        (ok if _st["state"] == "encrypted" else warn)(f"databases: {_st['line']}")
        if _st["state"] in ("plain", "partly"):
            todo("bento restart   # the databases are encrypted at Bento's next start")
        _dk = _dkc.state()
        {"on": ok, "off": warn, "unknown": warn}[_dk["state"]](f"disk: {_dk['line']}")
    except Exception as e:  # noqa: BLE001 - a doctor keeps going
        warn(f"encryption at rest: could not check ({type(e).__name__})")
    # a 32-bit Pi: deprecated, or too old for anything newer (oldpi.py)
    try:
        from . import oldpi as _oldpi
        _op = _oldpi.state()
        if _op["too_old"]:
            bad(f"32-bit Pi: {_op['line']}")
            todo("flash 64-bit Raspberry Pi OS Bookworm (Raspberry Pi Imager), then run the install line again")
        elif _op["deprecated"]:
            warn(f"32-bit Pi: {_op['line']}")
    except Exception as e:  # noqa: BLE001 - a doctor keeps going
        warn(f"32-bit check: could not run ({type(e).__name__})")

    # 5. optional companions
    ok("git available" if shutil.which("git") else "")
    if not shutil.which("git"):
        warn("git not installed — the Ship pillar (git_* tools) needs it")
    from .tools import jail_state
    js = jail_state(cfg)
    if js["mechanism"]:
        ok(f"sandbox can run ({js['mechanism']})")
    elif js["enabled"]:
        warn(js["words"])
        if "not installed" in js["why"]:
            todo("bento installer --only sandbox")
    else:
        warn("the sandbox is off, and could not start here anyway: " + js["why"])
    # Safe folders, and — the point of saying anything here — the ones that are
    # configured but not being used. A folder silently dropped for a typo looks
    # exactly like one the agent is refusing to touch.
    from .tools import folder_problems, folder_risk, folder_shares, share_label
    for sh in folder_shares(cfg):
        who = share_label(sh["users"])
        if (risk := folder_risk(sh["path"], sh["mode"])):
            warn(f"safe folder {sh['mode']}: {sh['path']} ({who}) — {risk}")
        else:
            ok(f"safe folder {sh['mode']}: {sh['path']}  ({who})")
    for entry, why in folder_problems(cfg):
        warn(f"safe folder not in use — {entry}: {why}")
    from . import slm
    if slm.ready():
        ok(f"training stack installed: {slm.hardware().get('words')}  (bento train)")
    else:
        extra("training your own small models is not installed: bento train install")

    # 6. the desktop (AgentOS-as-the-DE)
    if sys.platform == "linux":
        from pathlib import Path as _P

        from . import compositor as compmod
        from . import runmode
        effective, detected = runmode.resolve(cfg)
        ok(f"desktop mode: {effective}"
           + (f" (pinned; detected {detected})" if effective != detected else "")
           + f" — session type {os.environ.get('XDG_SESSION_TYPE', 'unknown')}")

        wl_entry = _P("/usr/share/wayland-sessions/agentos.desktop")
        x_entry = _P("/usr/share/xsessions/agentos.desktop")
        if wl_entry.exists():
            ok("Bento Wayland session installed (pick it at the login screen)")
        elif x_entry.exists():
            extra("only the legacy X11 Bento session is installed — "
                 "`bento install-session` adds the Wayland one")
        else:
            extra("Bento is not installed as a login session — `bento install-session`")

        if shutil.which("sway"):
            if compmod.available():
                try:
                    n = len(compmod.Compositor().windows())
                    ok(f"compositor reachable on $SWAYSOCK ({n} managed windows)")
                except Exception as e:
                    bad(f"compositor socket present but not answering: {e}")
                _doctor_session_handover(compmod, effective, runmode, ok, warn, bad)
            elif effective == runmode.DE:
                bad("in DE mode but $SWAYSOCK is not set — window management is dead")
            else:
                ok("sway installed (compositor for the Bento session)")
        elif wl_entry.exists() or effective == runmode.DE:
            bad("sway is not installed but the Bento session expects it — apt install sway")
        else:
            extra("sway not installed — needed only for the Bento Wayland session")

        # How the desktop gets DRAWN, which decides whether it is a real desktop
        # surface or a window pretending to be one.
        from . import shellhost as _sh
        from . import desktop as desktopmod
        # A previous login tried the native surface and got nothing on screen, so
        # the session launcher parked it. Say so loudly: otherwise the machine
        # silently keeps using the fallback and nobody knows why.
        _lsfail = cfgmod.AGENTOS_HOME / "layer-shell-failed"
        if _lsfail.is_file():
            warn("the native desktop surface is DISABLED — it failed to render here")
            for _line in _lsfail.read_text().splitlines()[:2]:
                print(f"      {_line}")
            if fix:
                _lsfail.unlink()
                fixed("cleared the flag — the next login will try the native surface again")
            else:
                todo(f"bento doctor --fix   (or: rm {_lsfail})   to try it again")
        _py, _wk = _sh.python_with_gi()
        if _py and not _lsfail.is_file():
            ok(f"native desktop surface available (WebKit2GTK {_wk} via {_py})")
            ok("  → app windows stack above the desktop natively; the menu bar and dock "
               "are reserved with the compositor")
        elif _py:
            pass                        # already reported as disabled above
        else:
            extra("no native desktop surface — the session will draw the desktop in a "
                 "Chromium window instead, which has to fake the stacking order")
            if extra is warn:
                todo(_sh.install_hint())
        if desktopmod.find_browser():
            ok("Chromium-family browser found (the fallback renderer, and the Web app)")
        elif not _py:
            bad("nothing can draw the desktop: no WebKitGTK layer-shell stack and no "
                "chromium-family browser")
        else:
            extra("no chromium-family browser (only needed as the fallback renderer)")

        # The browser remote desktop: reachable from a phone with nothing on it.
        from . import remotedesktop as _rd
        _have = _rd.available()
        if _have["wayvnc"] and _have["novnc"]:
            ok("Remote Desktop ready (wayvnc + noVNC) — usable from a phone browser")
        elif _have["wayvnc"]:
            warn("wayvnc is installed but noVNC is not — remote control needs a VNC "
                 "client app until you add it (apt install novnc)")
        else:
            extra("Remote Desktop not installed (apt install wayvnc novnc) — optional")

        try:
            from . import session as _sess
            if _sess.SWAY_CONF.is_file() and _sess.config_is_stale():
                if fix:
                    _changed, _how = _sess.refresh_config()
                    fixed(f"compositor config was from an older Bento — {_how}")
                else:
                    bad("the installed compositor config is older than this Bento. "
                        "Window rules shipped since you installed the session are not "
                        "active — that is what 'no window controls' and 'apps always on "
                        "top' look like")
                    todo("bento doctor --fix   (or `bento install-session` again)")
            elif _sess.SWAY_CONF.is_file():
                ok("compositor config matches this version of Bento")
        except Exception:
            pass

        if effective == runmode.DE and os.environ.get("AGENTOS_SESSION") != "1":
            warn("server reports DE mode but wasn't started by the session launcher — "
                 "a stale server from another session may be holding the port")

        # NVIDIA + wlroots: modeset must be on for the session to light up.
        # (Some driver builds make this file root-only — unreadable is not a finding.)
        try:
            modeset = _P("/sys/module/nvidia_drm/parameters/modeset").read_text().strip()
        except OSError:
            modeset = ""
        if modeset and modeset not in ("Y", "1"):
            warn("NVIDIA without nvidia-drm.modeset=1 — the Wayland session may not start "
                 "on this GPU (add nvidia-drm.modeset=1 to the kernel cmdline, or let it "
                 "use the iGPU)")

        from .hostctl import audio as _au
        from .hostctl import bluetooth as _bt
        from .hostctl import brightness as _br
        from .hostctl import network as _net
        for label, avail in (("wifi control (NetworkManager)", _net.available()[:2]),
                             ("bluetooth (BlueZ)", _bt.available()[:2]),
                             ("audio devices (PipeWire)", _au.available()[:2]),
                             ("brightness", _br.available()[:2])):
            avail_ok, why = avail
            if avail_ok:
                ok(label)
            else:
                extra(f"{label}: {why}")
    print()
    if extras:
        print(f"  \033[90m{len(extras)} extras this machine doesn't have (a login session, bluetooth and so on): bento doctor --all\033[0m")
    if not fix:
        print("  \033[90mrun `bento doctor --fix` to auto-repair the fixable items above\033[0m\n")



def _doctor_session_handover(compmod, effective, runmode, ok, warn, bad):
    """The three facts that decide whether launching an app actually works.

    Every one of these was broken at some point in a way no unit test could see,
    because they are properties of a LIVE compositor: the desktop has to be
    findable, it has to be able to step back, and a command has to survive sway's
    own parser on the way to the shell.
    """
    if effective != runmode.DE:
        return
    C = compmod.Compositor()
    port = compmod.shell_port()

    shell = ""
    try:
        shell = C.find_shell(port)
    except Exception as e:
        bad(f"could not look for the desktop window: {e}")
    if shell:
        ok(f"the desktop window is identifiable (con_id {shell}) — raise/lower can work")
    else:
        bad(f"the desktop window was NOT found on port {port}. Launching an app cannot "
            f"lower it, so the app will open behind a screen-filling window and look "
            f"like nothing happened")

    # can the desktop actually step back? do it and put it straight back.
    if shell:
        try:
            was = compmod.SHELL_RAISED[0]
            C.raise_shell(False)
            floating = next((w["floating"] for w in C.windows(include_shell=True)
                             if w["id"] == shell), None)
            if floating:
                warn("the desktop is still floating after being lowered — apps will be "
                     "painted underneath it")
            else:
                ok("the desktop steps back on demand (apps can come to the front)")
            if was:
                C.raise_shell(True)
        except Exception as e:
            bad(f"lowering the desktop failed: {e}")

    # does a command survive sway's parser? `,` and `;` are separators to it, and
    # real .desktop Exec lines are full of them.
    try:
        C.exec("sh -c 'exit 0'  # agentos doctor, ignore")
        ok("the compositor accepts launch commands verbatim (.desktop Exec lines are safe)")
    except Exception as e:
        bad(f"the compositor rejected a launch command: {e}")


def _openclaw_cli(args):
    """`bento openclaw` — extend OpenClaw, through this OS's review.

    A headless machine is exactly where this earns its keep: `openclaw plugins
    install` already works there, and this is the same install with a scan, a
    consent screen you can read in a terminal, a grant row and a way to hold it.
    It goes through `ocplugins`, the same module the desktop and the agent use,
    because a second install path would be a second permission model.

    Nothing here runs through the server: the module is HTTP-free on purpose, so
    a Pi with the server down can still see and stop what it is running.
    """
    import json as _json

    from . import config as cfgmod
    from . import ocplugins as ocp

    act = args.action

    # A plugin DIRECTORY is a first-class source, and the actions that only read
    # it need no `openclaw` CLI at all. Requiring one made somebody migrating OFF
    # OpenClaw install OpenClaw to do it — backwards for exactly the person this
    # is for. So the CLI gate applies to the verbs that genuinely drive it
    # (acquire, enable, update, uninstall, hold, doctor, list, search) and not to
    # the ones that read bytes already here.
    local, local_err = ({}, "")
    if getattr(args, "target", "") and act in ("show", "report", "native", "verify"):
        cand = Path(os.path.expanduser(args.target))
        if cand.is_dir():
            local, local_err = ocp.local_record(args.target)
            if local_err:
                print(f"✗ {local_err}")
                sys.exit(1)

    if not local and (problem := ocp.problem()):
        print(f"✗ {problem}")
        if act in ("show", "report", "native", "verify"):
            print("\n  You do NOT need OpenClaw to read, report on or port a plugin —\n"
                  "  only to fetch one. Point at a plugin folder instead and this works\n"
                  "  with no OpenClaw here:\n"
                  f"    bento openclaw {act} ./path/to/the-plugin\n"
                  "  (a git clone, an unpacked tarball, or a copy of\n"
                  "   ~/.openclaw/extensions/<id> from the machine you are leaving)")
        sys.exit(1)

    cfg, store = _open_store(getattr(args, "user", ""))

    def preview_of(target: str) -> dict:
        """The review for either an installed id or a local directory."""
        if local:
            return ocp.preview(local["id"], cfg, store, record=local)
        return ocp.preview(target, cfg, store)

    def show(pv: dict, header: str = "") -> None:
        if pv.get("error"):
            print(f"✗ {pv['error']}")
            return
        if header:
            print(header)
        print(f"  {pv['id']}" + (f"@{pv['version']}" if pv["version"] else "")
              + f" — {'enabled' if pv['enabled'] else 'disabled'}"
              + (" · bundled with OpenClaw" if pv["bundled"] else ""))
        print(f"  source:  {pv['source_note']}")
        print(f"  history: {pv['tofu_note']}")
        if pv.get("manifest_note"):
            print(f"  note:    {pv['manifest_note']}")
        sec = pv["security"]
        print(f"  scan:    {sec['verdict']}  ({sec['scanner']})")
        for f in sec["findings"]:
            print(f"    [{f['severity']:6}] {f['note']}")
        print("  enabling would let it:")
        for c in pv["capabilities"]:
            print(f"    · {c}")
        if pv.get("quarantined"):
            print(f"  ⛔ HELD: {pv['quarantine']['reason']}")
        disclaim(pv)

    def disclaim(pv: dict) -> bool:
        """The honest part: what will NOT work here, and the way out.

        Printed on every surface that offers to install or enable, from the one
        computation in `ocnative` — a disclaimer that differs between the CLI and
        the desktop is one somebody has already got wrong. Returns True when there
        is something worth stopping for.
        """
        comp = pv.get("compatibility") or {}
        gaps = comp.get("gaps") or []
        if not gaps:
            return False
        print(f"\n  ⚠ {comp.get('headline', '')}")
        for g in gaps:
            print(f"    [{g['severity']:6}] {g['what']}")
            print(f"             {g['why']}")
            if g.get("remedy"):
                print(f"             → {g['remedy']}")
        if (pv.get("native") or {}).get("buildable"):
            print(f"\n  Instead of living with that, Bento can rebuild this out of its own "
                  f"parts —\n  MCP servers, flows and skills, all behind the permission "
                  f"engine:\n    bento openclaw native {pv['id']}")
        return True

    if act == "native":
        # The fork the disclaimer offers. It does NOT build anything here: the
        # brief goes to the agent, which builds with the ordinary tools and then
        # checks its own work. A second build path would be a second set of bugs,
        # which is the argument jobs.py makes about not having a job engine.
        from . import ocnative
        if not args.target:
            print("which plugin? `bento openclaw native <id>`")
            sys.exit(2)
        pv = preview_of(args.target)
        if pv.get("error"):
            print(f"✗ {pv['error']}")
            sys.exit(1)
        b = pv["native"]
        if not b.get("buildable"):
            print(f"✗ '{pv.get('id') or args.target}' declares nothing in its manifest "
                  f"that a native build could be derived from. Bento will not guess what "
                  f"it does.")
            sys.exit(1)
        prompt = ocnative.brief_prompt(b)
        if args.print_brief:
            print(prompt)
            return
        # The licence question, asked at the moment it actually bites. Porting is
        # not the same act as installing — see ocnative.licence_position — so it
        # gets its own answer and its own acknowledgement.
        lp = pv["licence_port"]
        print(f"  {lp['headline']}")
        print(f"  {lp['implication']}")
        print(f"\n  A native build reads {ocnative.PORT_READS}")
        if lp["needs_ack"] and not args.accept_licence:
            print(f"\n✗ {lp['ask']}")
            print("  Bento cannot answer that for you — it is not legal advice and this "
                  "is not a lawyer.\n  If you have considered it and want to go ahead, "
                  f"re-run with --accept-licence:\n    bento openclaw native {args.target} "
                  f"--yes --accept-licence")
            sys.exit(1)
        print(f"\nHanding this brief to the agent:\n\n{prompt}\n")
        if not args.yes:
            print("Re-run with --yes to start the build (everything it creates lands "
                  "disabled), or --print-brief to keep the brief and drive it yourself.")
            sys.exit(1)
        # `ask` is the ordinary agent turn, which is the point: the build uses the
        # same tools, the same PDP and the same approvals as anything else the
        # agent does. Every create_flow / add_mcp_server it reaches for is gated
        # exactly as it would be if the user had asked in chat.
        ask(prompt, "", False)
        print(f"\nWhen it says it is done, check it yourself:  "
              f"bento openclaw verify {args.target}")
        return

    if act == "report":
        # The document somebody moving off OpenClaw signs off on: what came
        # across, what did not, what each gap costs, and three ways forward.
        # One name for it everywhere — see `ocnative.report`.
        from . import ocnative
        if not args.target:
            print("report on what? `bento openclaw report <id>`")
            sys.exit(2)
        pv = preview_of(args.target)
        if pv.get("error"):
            print(f"✗ {pv['error']}")
            sys.exit(1)
        v = ocnative.verify(pv["native"], store, cfg)
        print(ocnative.report_text(
            ocnative.report(pv.get("id") or args.target, pv["native"], v,
                            pv["licence"], pv.get("compatibility"))))
        return

    if act == "verify":
        from . import ocnative
        if not args.target:
            print("verify what? `bento openclaw verify <id>`")
            sys.exit(2)
        pv = preview_of(args.target)
        if pv.get("error"):
            print(f"✗ {pv['error']}")
            sys.exit(1)
        v = ocnative.verify(pv["native"], store, cfg)
        for r in v["results"]:
            print(f"  {'✓' if r['ok'] else '✗'} [{r['target']:6}] {r['item']} — {r['note']}")
        print(f"\n{ocnative.verdict_line(v)}")
        sys.exit(0 if v["ok"] else 1)

    if act == "search":
        if not args.target:
            print("search for what? `bento openclaw search calendar`")
            sys.exit(2)
        rows, err = ocp.search(args.target, limit=args.limit)
        if err:
            print(f"✗ {err}")
            sys.exit(1)
        if not rows:
            print(f"nothing on ClawHub for {args.target!r}")
            return
        for r in rows:
            print(f"{r['name']}" + (f"@{r['version']}" if r["version"] else ""))
            print(f"    {r['summary'] or 'no summary'}")
            print(f"    bento openclaw install {r['spec']}")
        return

    if act == "list":
        rows, err = ocp.installed()
        if err:
            print(f"✗ {err}")
            sys.exit(1)
        if not rows:
            print("OpenClaw has no plugins installed here.")
            return
        for r in rows:
            flag = "⛔" if ocp.held(store, r["id"]) else ("●" if r["enabled"] else "○")
            print(f"{flag} {r['id']}" + (f"@{r['version']}" if r["version"] else "")
                  + ("  bundled" if r["bundled"] else "")
                  + (f"  {r['source']}" if r["source"] else ""))
        print("\n● enabled  ○ disabled  ⛔ held by Bento   ·   "
              "`bento openclaw show <id>` for the scan")
        return

    if act == "doctor":
        # OpenClaw's own diagnosis, then ours. Two questions: is the plugin tree
        # healthy, and does OpenClaw's enablement still agree with what this OS
        # was told to allow? The second is the one nothing else asks.
        d, err = ocp.doctor()
        print("OpenClaw's own check:")
        if err:
            print(f"  {err}")
        else:
            for ln in _json.dumps(d, indent=2)[:1500].splitlines():
                print(f"  {ln}")
        res = ocp.reconcile(store, cfg)
        if res.get("error"):
            print(f"\n✗ {res['error']}")
            sys.exit(1)
        print(f"\nBento: {res['checked']} plugin(s) checked.")
        if not res["disabled"]:
            print("  every enabled plugin still has the permission it was given.")
        for d2 in res["disabled"]:
            print(f"  ⛔ {d2['id']} — {d2['why']}; "
                  + ("turned off" if d2["ok"] else f"could NOT turn off: {d2['detail']}"))
        return

    if not args.target:
        print(f"which plugin? `bento openclaw {act} <id>`  "
              f"(`bento openclaw list` shows them)")
        sys.exit(2)
    pid = args.target

    if act == "install":
        info = ocp.parse_spec(pid)
        print(f"About to install: {info['spec']}")
        print(f"  {ocp.source_sentence(info)}")
        if not info["trusted"] and not args.yes:
            # OpenClaw asks this question itself and refuses non-interactively
            # without --force. Passing --force is answering it, so the answer has
            # to come from a person — not from the fact that a command was typed.
            print("\nOpenClaw will not install an unreviewed source without being told to.\n"
                  "Re-run with --yes if you have looked at it and vouch for it.")
            sys.exit(1)
        ok, out = ocp.install(info["spec"], pin=not args.no_pin, force=args.yes)
        if not ok:
            print(f"✗ install failed:\n{out}")
            sys.exit(1)
        print("✓ installed — and DISABLED. It holds nothing until you enable it.\n")
        got = ocp.installed_id(info["spec"], out)
        if not got:
            print("Installed, but I could not work out which id it took. "
                  "`bento openclaw list` will show it.")
            return
        show(ocp.preview(got, cfg, store), "What it declares:")
        print(f"\nTo turn it on:  bento openclaw enable {got} --yes")
        return

    if act == "show":
        show(preview_of(pid))
        return

    if act == "enable":
        pv = ocp.preview(pid, cfg, store)
        show(pv, "You are about to enable:")
        if pv.get("error"):
            sys.exit(1)
        if not args.yes:
            # `show` has already printed the gaps. The refusal names BOTH ways
            # forward, because a disclaimer whose only button is "proceed" is not a
            # choice — it is a formality people learn to click through.
            print("\nEnabling writes those permissions and lets it run inside OpenClaw, "
                  "where Bento can no longer refuse individual calls.")
            print("  · accept that and go ahead:   "
                  f"bento openclaw enable {pid} --yes")
            if (pv.get("native") or {}).get("buildable"):
                print("  · or have Bento rebuild it out of its own parts, behind the "
                      f"permission engine:\n      bento openclaw native {pid} --yes")
            sys.exit(1)
        res = ocp.enable_plugin(store, cfg, pid)
        if not res.get("ok"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        cfgmod.save_config(cfg)
        print(f"\n✓ '{pid}' is on — {res['grants']['added']} permission(s) written "
              f"(see them in `bento config` \u2192 Permissions).")
        print(f"  {res['restart_note']}")
        return

    if act == "disable":
        res = ocp.disable_plugin(store, pid)
        print(f"✓ '{pid}' is off — {res['revoked']} permission(s) taken back"
              if res["ok"] else f"✗ {res['error']}")
        sys.exit(0 if res["ok"] else 1)

    if act == "uninstall":
        res = ocp.uninstall_plugin(store, cfg, pid)
        if res["ok"]:
            cfgmod.save_config(cfg)
        print(f"✓ '{pid}' removed — {res['revoked']} permission(s) taken back"
              if res["ok"] else f"✗ {res['error']}")
        sys.exit(0 if res["ok"] else 1)

    if act == "update":
        res = ocp.update_plugin(store, cfg, pid)
        if not res.get("ok"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        if res.get("held"):
            print(f"⛔ '{pid}' updated and was HELD: {res['reason']}\n"
                  f"   It is disabled and its permissions are taken back. "
                  f"Review it, then `bento quarantine release <id>`.")
            show(res["preview"])
            sys.exit(1)
        cfgmod.save_config(cfg)
        print(f"✓ '{pid}' updated.")
        show(res["preview"])
        return

    if act == "hold":
        qid = ocp.hold(store, pid, args.reason or "held by hand", kind="manual")
        print(f"⛔ '{pid}' held, disabled, and its permissions taken back "
              f"({qid or 'was already held'}). "
              f"Release it with `bento quarantine release <id>`.")
        return


def _mode_cli(args):
    """`bento mode [CHAT] [ask|auto|dont|account]`: how much a chat asks you.

    With no chat, the account's own mode (the autonomy setting, read as a mode). With a chat,
    that chat's, and a word to change it. Works with the server down; each change is a ledger row
    (policy.CHAT_MODES, the chat header's select)."""
    from .policy import CHAT_MODES, MODE_WORDS, chat_mode, account_mode
    cfg, store = _open_store(getattr(args, "user", "") or "")
    cid, want = (args.chat or "").strip(), (args.mode or "").strip().lower()
    if not cid:
        print(f"Your account's chat mode: {MODE_WORDS[account_mode(cfg)]}")
        print("  A chat can choose its own: bento mode CHAT_ID ask|auto|dont|account")
        return 0
    conv = store.get_conversation(cid) or next(
        (c for c in store.list_conversations(limit=500) if c["id"].startswith(cid)), None)
    if not conv:
        raise SystemExit(f"✗ no chat {cid}")
    cid = conv["id"]
    if not want:
        mode, where = chat_mode(cfg, store, cid)
        print(f"{conv.get('title') or cid}: {MODE_WORDS[mode]}"
              + (" (the account's)" if where == "account" else ""))
        return 0
    if want not in CHAT_MODES + ("account",):
        raise SystemExit("✗ the mode is ask, auto, dont, or account")
    before = chat_mode(cfg, store, cid)[0]
    store.set_conversation_mode(cid, "" if want == "account" else want)
    now, where = chat_mode(cfg, store, cid)
    from . import users as usersmod
    store.audit_add(uid=usersmod.current() or "", principal_kind="user", principal_id="", surface="cli",
                    action="chat.mode", resource=f"conv:{cid}", effect="allow", rule="person",
                    reason=f"{MODE_WORDS[before]} → {MODE_WORDS[now]}" + (" (the account's)" if where == "account" else ""),
                    outcome="ok")
    print(f"✓ {conv.get('title') or cid}: {MODE_WORDS[now]}" + (" (the account's)" if where == "account" else ""))
    return 0


def _quarantine_cli(args):
    """Quarantine from a terminal.

    Quarantine shipped with a GUI tab and nothing else, which meant that on a headless
    box — over SSH, on a Pi — an app the OS had stopped could be seen in the logs and
    never released. "Something stopped working and I cannot un-stop it" is the worst
    shape for this feature to have, so the way out exists wherever the hold does.
    """
    import json as _json
    import time
    import urllib.request
    from . import config as cfgmod

    cfg = cfgmod.load_config()
    base = f"http://127.0.0.1:{cfg.get('port', 8321)}"

    def api(path, method="GET", body=None):
        data = _json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            base + path, method=method, data=data,
            headers={"Content-Type": "application/json"} if data else {})
        with urllib.request.urlopen(req, timeout=30) as r:
            return _json.loads(r.read() or b"{}")

    try:
        if args.action == "release":
            if not args.id:
                print("which hold? run `bento quarantine list` for the ids")
                sys.exit(2)
            out = api(f"/api/quarantine/{args.id}/release", method="POST",
                      body={"mode": args.mode})
            if out.get("error"):
                print(out["error"])
                sys.exit(1)
            print({"once": "✓ released — still watched",
                   "forever": "✓ allowed forever — recorded as your decision",
                   "deleted": "✓ deleted"}[args.mode])
            return

        d = api("/api/quarantine?history=1")
        held = d.get("held") or []
        if args.action == "history":
            rows = [r for r in (d.get("history") or []) if r.get("released_at")]
            if not rows:
                print("Nothing has been released yet.")
                return
            for r in rows:
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created_at"]))
                print(f"  {when}  {r.get('label') or r.get('principal_id')} "
                      f"({r.get('principal_kind')}) → {r.get('release_mode')} "
                      f"by {r.get('released_by') or 'user'}")
            return

        if not held:
            print("Nothing is quarantined.")
            print("\nIf an app, agent or flow starts calling in a loop, the OS holds it")
            print("and it shows up here with the numbers that justified the hold.")
            return
        for q in held:
            ev = q.get("evidence") or {}
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(q["created_at"]))
            print(f"\n  {q['id']}  {q.get('label') or q.get('principal_id')} "
                  f"({q.get('principal_kind')}) — held {when}")
            print(f"    {q.get('reason', '')}")
            if ev.get("count"):
                kind = "model" if ev.get("class") == "llm" else "tool"
                print(f"    {ev['count']} {kind} calls in {round(ev.get('window', 0))}s "
                      f"— the limit is {ev.get('allowed')}")
        print("\n  bento quarantine release <id> --mode once|forever|deleted")
    except Exception as e:
        print(f"could not reach the Bento server at {base}: {e}")
        print("is it running?  systemctl --user status agentos.service")
        sys.exit(1)


def _mcp_key_cli(args, cfg):
    """Bento as an MCP server for an AI app of the person's (bentomcp.py): make its key, list them,
    end one, or be the program an app starts (`stdio`). Works with the server down, except stdio."""
    from . import bentomcp
    base = f"http://127.0.0.1:{cfg.get('port', 8321)}"
    if args.action == "stdio":
        key = os.environ.get("BENTO_MCP_KEY", "")
        if not key:
            raise SystemExit("BENTO_MCP_KEY is not set. Make a key with: bento mcp key NAME")

        def out(line):
            sys.stdout.write(line)
            sys.stdout.flush()
        return bentomcp.stdio(os.environ.get("BENTO_MCP_URL") or base + bentomcp.PATH, key, sys.stdin, out)
    _cfg, store = _open_store(getattr(args, "user", "") or "")
    try:
        if args.action == "key":
            key, row = bentomcp.mint(store, args.name, args.parts, not args.read_only, args.days)
            print(f"✓ {row['name']} may {'read, and ask to change,' if row['changes'] else 'read'} your {', '.join(row['parts'])}.")
            print("  Copy this now. It isn't shown again.\n")
            for s in bentomcp.setup(base, key, shutil.which("bento") or "bento"):
                print(f"  {s['title']}: {s['how']}\n")
                print("    " + s["text"].replace("\n", "\n    ") + "\n")
            return 0
        if args.action == "drop":
            print(f"✓ {bentomcp.revoke(store, args.name)['name']} is disconnected. What it made stays.")
            return 0
    except bentomcp.ClientError as e:
        raise SystemExit(f"✗ {e}") from None
    rows = bentomcp.listing()
    if not rows:
        print("No AI app is connected. Connect one with: bento mcp key \"Claude Desktop\"")
    for c in rows:
        last = time.strftime("%d %b %H:%M", time.localtime(c["last_at"])) if c["last_at"] else "never"
        print(f"  {c['name']:<22} {'asks to change' if c['changes'] else 'reads only':<15} {', '.join(c['parts'])}  (last used {last})")
    return 0


def _mcp_cli(args):
    """MCP servers from a terminal — the TUI/headless face of the Store.

    This is not a convenience wrapper on the GUI. A machine with no screen is the
    case OAuth is hardest for: the consent page has to be opened *somewhere else*,
    so `connect` prints the URL instead of assuming a browser exists here, and the
    callback is served over HTTP so finishing it from a laptop works. Set
    `mcp_oauth.redirect_base` in the config when this box is not reachable at
    127.0.0.1 from wherever you will open that link.
    """
    import json as _json
    import urllib.request
    from . import config as cfgmod
    from . import mcp_catalog

    cfg = cfgmod.load_config()
    base = f"http://127.0.0.1:{cfg.get('port', 8321)}"

    hdrs = {}
    if args.action in ("list", "add", "connect", "disconnect", "signout") and (args.name or args.action == "list"):
        # on a machine with accounts these are somebody's own connectors: signed in, as the other verbs are
        from . import termcli
        hdrs = termcli._login(termcli._base(cfg))
        if "error" in hdrs:
            print(hdrs["error"])
            sys.exit(1)

    def api(path, method="GET"):
        req = urllib.request.Request(base + path, method=method, headers=hdrs)
        with urllib.request.urlopen(req, timeout=90) as r:
            return _json.loads(r.read() or b"{}")

    if args.action in ("key", "keys", "drop", "stdio"):
        return _mcp_key_cli(args, cfg)
    if args.action == "catalog":
        by_cat: dict[str, list] = {}
        for c in mcp_catalog.all_candidates():
            by_cat.setdefault(c["category_title"], []).append(c)
        for title, entries in by_cat.items():
            print(f"\n{title}")
            for c in entries:
                print(f"  {c['key']:<12} {c['description']}")
        print("\n  bento mcp add <key>        add it and start sign-in")
        print("  bento mcp connect <name>   sign in (or sign in again)")
        return

    if args.action == "claude":
        return _mcp_claude_cli(args)

    if args.action == "find":
        # the same ranked list as Chat's Connect a tool (mcprank.py). A terminal can't see what
        # the server has connected, so a server set up here reads "set up here".
        import asyncio as _asyncio
        from . import mcprank
        from .memory import Store
        try:
            store = Store()
        except Exception:                                            # noqa: BLE001
            store = None
        found = _asyncio.run(mcprank.find(cfg, store, args.name or "", {}))
        print(mcprank.text(found))
        print("\n  bento mcp add <key>   add one from the catalogue and sign in")
        return

    if args.action in ("add", "connect", "disconnect", "signout") and not args.name:
        print(f"which server? try: bento mcp {args.action} canva")
        sys.exit(2)

    try:
        if args.action == "list":
            from . import connectors
            print(connectors.text(api("/api/connectors")))
            return

        if args.action in ("disconnect", "signout"):
            mine = {y["name"]: y for y in api("/api/connectors")["yours"]}
            y = mine.get(args.name) or next((y for y in mine.values() if args.name.lower() in (y["title"].lower(), y["key"])), None)
            if not y:
                print(f"nothing here is called '{args.name}'. See: bento mcp list")
                sys.exit(2)
            if y["how"] == "key":
                api(f"/api/connectors/{y['name']}/key", method="DELETE")
                print(f"✓ signed out of {y['title']}: its key is gone from the vault")
            else:
                told = api(f"/api/mcp/oauth/{y['name']}", method="DELETE").get("told")
                print(f"✓ signed out of {y['title']}" + (", and it ended the sign-in too" if told else f". It may still list Bento in {y['title']}'s own settings"))
            return

        name = args.name
        if args.action == "add":
            cand = mcp_catalog.get(args.name)
            if not cand:
                print(f"'{args.name}' is not in the curated catalogue — "
                      f"see: bento mcp catalog")
                sys.exit(2)
            req = urllib.request.Request(
                base + "/api/store/mcp/install", method="POST",
                data=_json.dumps({"registry_name": cand["registry_name"]}).encode(),
                headers={"Content-Type": "application/json", **hdrs})
            with urllib.request.urlopen(req, timeout=90) as r:
                name = _json.loads(r.read()).get("name", args.name)
            print(f"✓ added {name}")

        out = api(f"/api/mcp/oauth/{name}/connect", method="POST")
        if out.get("url"):
            print("\nOpen this to sign in — any browser, on any machine that can reach"
                  "\nthis one. Bento is waiting for you to finish:\n")
            print("  " + out["url"] + "\n")
            print("Then: bento mcp list")
        elif out.get("authorized"):
            print(f"{name} is already signed in.")
        else:
            print(f"{name} did not ask for a sign-in — check `bento mcp list` for its error.")
    except Exception as e:
        print(f"could not reach the Bento server at {base}: {e}")
        print("is it running?  systemctl --user status agentos.service")
        sys.exit(1)


def _mcp_claude_cli(args):
    """`bento mcp claude [NAME|all]`: Claude's connectors, and bringing them into Bento.

    Through the running server, signed in like `bento terminal`: it holds each account's config
    in memory, so a file written from here would be overwritten by its next save."""
    import httpx
    from . import config as cfgmod
    from . import termcli
    base = termcli._base(cfgmod.load_config())
    hdrs = termcli._login(base)
    if "error" in hdrs:
        print(hdrs["error"])
        sys.exit(1)
    if not args.name:
        print("  asking Claude Code for its connectors (it checks each one, ~10 s)…")
        d = httpx.get(base + "/api/mcp/claude", headers=hdrs, timeout=120).json()
        if d.get("error") or not d.get("ok"):
            print("✗ " + (d.get("error") or d.get("why") or "no answer"))
            sys.exit(1)
        mark = {"ready": "+", "in-bento": "✓", "program": "·", "not-answering": "✗"}
        for it in d["items"]:
            print(f"  {mark.get(it['state'], '?')} {it['key']:<30} {it['shown'][:44]:<44} {it['why']}")
        if any(it["state"] == "ready" for it in d["items"]):
            print()
            print("  bento mcp claude all       bring every ready one into Bento")
            print("  bento mcp claude <name>    bring one")
        return
    body = {"all": True} if args.name == "all" else {"keys": [args.name]}
    r = httpx.post(base + "/api/mcp/claude/bring", headers=hdrs, json=body, timeout=120)
    d = r.json() if r.content else {}
    if r.status_code >= 400:
        print("✗ " + (d.get("error") or f"HTTP {r.status_code}"))
        sys.exit(1)
    for a in d.get("added", []):
        print(f"✓ {a['key']}" + ("  sign in: bento mcp connect " + a["key"] if a["oauth"] else "  connected from your vault"))
    for sk in d.get("skipped", []):
        print(f"· {sk['key']}: {sk['why']}")
    if not d.get("added") and not d.get("skipped"):
        print(f"  nothing called {args.name!r} — see: bento mcp claude")


def _apps_cli(args):
    """Native applications from a terminal.

    The same catalogue and the same consent ladder as the desktop's
    Applications -> Get apps. It exists because a headless Pi reached over SSH is
    a first-class way to run AgentOS, and "install this program" is the most
    ordinary thing anyone does with a machine.
    """
    from . import appstore
    b = appstore.backends()
    if not appstore.available():
        print("No package manager found (looked for flatpak, apt, dnf, pacman).")
        sys.exit(1)

    if args.action == "list" and not args.name:
        print("available here: " + ", ".join(k for k, v in b.items() if v and k != "needs_root"))
        print("\n  agentos apps search <query>")
        print("  agentos apps install <package> [--backend flatpak|apt|dnf|pacman]")
        print("  agentos apps remove  <package>")
        return

    if args.action in ("list", "search"):
        res = asyncio.run(appstore.search(args.name, 40))
        if res.get("message"):
            print(res["message"])
        for r in res["results"]:
            mark = "installed" if r["installed"] else ""
            print(f"  {r['name'][:34]:36} {r['backend']:8} {mark:9} {r['summary'][:60]}")
        if not res["results"]:
            print("  nothing matched")
        return

    if not args.name:
        print(f"which package? e.g. agentos apps {args.action} gimp")
        sys.exit(2)
    # Say what will run before running it. This is someone's machine.
    print(f"{args.action}: {args.name}"
          + (f" (via {args.backend})" if args.backend else ""))
    res = asyncio.run(appstore.act(args.action, args.name, args.backend))
    if res.get("command"):
        print(f"  $ {res['command']}")
    print(("✓ " if res.get("ok") else "✗ ") + (res.get("message") or ""))
    sys.exit(0 if res.get("ok") else 1)


def _samples_cli(act: str):
    """`bento studio samples [list|build|check]`: Bento's own sample apps (agentos/sampleapps).

    Each is an ordinary app package in registry/apps, so it installs through Store → Import
    and publishes with `bento registry push app FILE`, like any app made on a machine."""
    from . import appcheck
    from . import registryhub as hub
    from . import sampleapps
    if act == "build":
        for p in sampleapps.build():
            print(f"✓ wrote {p.relative_to(sampleapps.REPO)}")
        return
    if act not in ("list", "check"):
        print("usage: bento studio samples [list|build|check]")
        sys.exit(2)
    stale = set(sampleapps.stale())
    bad = 0
    for a in sampleapps.APPS:
        pkg = sampleapps.package(a["slug"])
        issues = [i for i in appcheck.check(pkg["html"]).issues if i.level in ("broken", "contract")]
        rep = hub.report("app", hub.text_of(pkg), pkg)
        notes = [f"{i.level}: {i.message}" for i in issues]
        notes += [f"report: {w['what']}" for w in rep["blocking"] + rep["warnings"]]
        if a["slug"] in stale:
            notes.append("its package is out of date: bento studio samples build")
        bad += bool(notes)
        mark = "✗" if notes else "✓"
        print(f"{mark} {a['name']:<16} {a['summary']}")
        if act == "check" or notes:
            for n in notes:
                print(f"    {n}")
    print(f"\n  packages: {sampleapps.OUT.relative_to(sampleapps.REPO)}/<name>/<name>.agentapp.json")
    print("  install one: Store → Import, and pick the file")
    print("  publish one: bento registry push app registry/apps/focus-sessions/focus-sessions.agentapp.json "
          "--version 1.0.0")
    if act == "check" and bad:
        sys.exit(1)


def _studio_cli(args):
    """`bento studio` — App Studio's code editor for a terminal.

    The same source, checker and save as the desktop's editor (agentos/appsource.py), so a
    push from SSH is a version like a Save in the window, and is refused in the same words
    when the app changed since it was pulled. `edit` opens $EDITOR on the source and pushes
    what you save. Works with the server down: it is the account's own database.
    """
    import re
    import shlex
    import tempfile
    if args.action == "samples":
        _samples_cli((args.name or "list").strip())
        return
    from . import appsource
    from . import users as usersmod
    scfg, store = _open_store(getattr(args, "user", ""))
    act, name = args.action, (args.name or "").strip()
    if act == "services":
        # what the person's agent may ask each app from a chat (appServe; appservices.py)
        from . import appservices
        rows = appservices.catalogue(store)
        if name:
            rows = [r for r in rows if r["name"].lower() == name.lower()]
            if not rows:
                print(f"no app called {name!r}. `bento studio` lists them")
                sys.exit(1)
        if not rows:
            print("no apps yet")
            return
        for r in rows:
            print(f"  {r['name']}" + (f": {r['description']}" if r["description"] else ""))
            for x in r["services"]:
                print(f"      {x['name']:<14} {x['description']}")
            if not r["services"]:
                print("      (nothing your agent can ask yet: in App Studio, Permissions → Let my agent use it)")
        return

    def find(n):
        hit = [a for a in store.list_apps() if a["name"].lower() == n.lower()]
        if not hit:
            print(f"no app called {n!r}. `bento studio` lists them")
            sys.exit(1)
        return hit[0]

    def report(probs):
        if not probs:
            print("  ✓ no problems")
            return
        for p in probs:
            at = f"line {p['line']}" if p["line"] else "file"
            print(f"  {p['severity']:8} {at:9} {p['message']}")
            if p["fix"]:
                print(f"  {'':8} {'':9} → {p['fix']}")

    with usersmod.as_user(usersmod.current()):
        if act == "list":
            apps = store.list_apps()
            if not apps:
                print("no apps yet. `bento studio new \"My app\"` starts one from a blank file")
                return
            for a in apps:
                print(f"  {a['name'][:34]:36} v{appsource.current_version(store, a['id'])}")
            print("\n  bento studio pull <app> [file.html]   ·   push <app> <file.html>   ·   edit <app>   ·   db <app>"
                  "   ·   map <app>")
            return
        if not name:
            print(f"which app? bento studio {act} <name>")
            sys.exit(2)
        if act == "needs":
            # the services it needs and whether each is ready here (the Studio's Waiting on list).
            # With the server down nobody can say whether a server answers, so this says what the
            # config and the grants say, and the Studio says the rest.
            import json as _json
            from . import appmcp, appsource
            from .mcp_client import _safe
            a = store.get_app(find(name)["id"])
            try:
                man = _json.loads(a.get("manifest") or "{}") or {}
            except ValueError:
                man = {}
            perms = [p for p in man.get("permissions") or [] if str(p.get("resource") or "").startswith("mcp:")]
            have = scfg.get("mcp_servers") or {}
            for t in appsource.mcp_names(a.get("html") or ""):
                srv = next((s for s in have if t[4:].startswith(_safe(s) + "_") or t[4:-1] == _safe(s)), "")
                perms.append({"resource": f"mcp:{srv or t[4:].split('_')[0]}/{t[4 + len(_safe(srv)) + 1:] if srv else ''}"})
            needs = appmcp.needed(perms, man.get("prerequisites"))
            if not needs:
                print(f"{a['name']} uses no MCP server")
                return
            grants = store.list_grants("app", a["id"])
            rows = [{"name": n, "enabled": bool((have.get(n) or {}).get("enabled", True)), "status": "connected"}
                    for n in have]
            for p in appmcp.pending(needs, rows, grants):
                here = p["name"] in have
                state = ("not added here" if not here else
                         "added, switched off" if not have[p["name"]].get("enabled", True) else "added")
                print(f"  {'✓' if here and p['granted'] else '○'} {p['name']:<20} {state}"
                      f"{'' if p['granted'] else ' · not granted to the app'}"
                      + (f" · uses {', '.join(p['tools'][:4])}" if p["tools"] else ""))
            print("Whether each one answers and is signed in: App Studio → Permissions, or `bento mcp`.")
            return
        if act in ("versions", "rollback"):
            # every saved version, and going back to one (the app window's version menu)
            import datetime as _dt
            from . import appmerge
            a = find(name)
            vs = store.app_versions(a["id"])
            if act == "rollback":
                want = (args.file or "").strip().lstrip("v")
                if not want.isdigit():
                    raise SystemExit("say which version: bento studio rollback APP N "
                                     "(bento studio versions APP lists them)")
                if int(want) == (vs[0]["version"] if vs else 0):
                    print(f"{a['name']} is on version {want} already")
                    return
                if not store.restore_app_version(a["id"], int(want)):
                    raise SystemExit(f"{a['name']} has no version {want}")
                now = store.app_versions(a["id"])[0]["version"]
                print(f"✓ {a['name']} is back to what version {want} was, saved as version {now}. "
                      f"An open window shows it once the server sees the change.")
                return
            m = appmerge.pending(a["id"])
            if m:
                print(f"registry {m['version']} waits to be merged: ask for it in the app's side panel")
            for v in vs:
                when = _dt.datetime.fromtimestamp(v["created_at"]).strftime("%d %b %H:%M")
                print(f"  v{v['version']:<4} {when}  {(v.get('note') or '')[:80]}")
            return
        if act == "map":
            # everything it reaches: asked for, granted, and what the ledger saw (appmap.py)
            from . import appmap
            print(appmap.text(appmap.gather(store, find(name)["id"], scfg)))
            return
        if act == "db":
            # its own database (appdb.py): tables, columns and row counts, never the rows
            from . import appdb
            a = find(name)
            schema, dropped = appdb.declared(a.get("html") or "")
            have = appdb.info(appdb.home_of_store(store), a["id"])
            if not schema["tables"] and not have["exists"]:
                print(f"{a['name']} keeps no database of its own (no bento-db block in its source)")
                return
            print(f"{a['name']}: its own database, apart from Bento's" +
                  (f" · {have['bytes'] // 1024} KB" if have["exists"] else " · not made yet: approve its "
                   "permissions in App Studio"))
            for t in sorted(set(have["tables"]) | set(schema["tables"])):
                cols = have["tables"].get(t) or schema["tables"].get(t) or {}
                n = have["rows"].get(t)
                print(f"  {t:<24} {'' if n is None else str(n) + ' rows'}")
                print(f"      id, " + ", ".join(f"{c} {ty}" for c, ty in cols.items()))
            new = sorted({x[3:].rsplit(":", 1)[0] for x in appdb.asks(a.get("html") or "")
                          if x.count(":") == 2} -
                         {f"{t}.{c}" for t, cols in have["tables"].items() for c in cols})
            if new and have["exists"]:
                print("  waiting for your approval: " + ", ".join(new))
            for d in dropped:
                print(f"  left out: {d}")
            return
        if act == "new":
            from .executors import _unique_app_name
            nm = _unique_app_name(store, name[:60])
            store.save_app(nm, "", "", appsource.blank(nm), note="started from a blank file")
            print(f"✓ {nm} started from a blank file. `bento studio edit {shlex.quote(nm)}` to write it")
            return
        if act == "check":
            html = Path(args.file).read_text() if args.file else \
                (store.get_app(find(name)["id"]) or {}).get("html") or ""
            report(appsource.problems(html))
            return
        a = find(name)
        src = appsource.load(store, a["id"])
        if act == "pull":
            if not args.file:
                sys.stdout.write(src["html"])
                return
            Path(args.file).write_text(src["html"])
            print(f"✓ v{src['version']} of {a['name']} → {args.file}")
            print(f"  push it back with: bento studio push {shlex.quote(a['name'])} {args.file} "
                  f"(it is refused if the app moves past v{src['version']} meanwhile)")
            Path(args.file + ".bento-base").write_text(str(src["version"]))
            return

        def push(html, base):
            try:
                res = appsource.save(store, a["id"], html, base=base, force=args.force)
            except appsource.Conflict as e:
                print(f"✗ {e}. Pull it again, or push with --force to save over it")
                sys.exit(1)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            if not res["changed"]:
                print("  nothing changed")
                return
            print(f"✓ saved as v{res['version']} of {a['name']}")
            report(appsource.problems(html))
            if res["review"]:
                print("  it now asks for something different: App Studio will ask you to "
                      "review its permissions")

        if act == "push":
            if not args.file:
                print("which file? bento studio push <app> <file.html>")
                sys.exit(2)
            mark = Path(args.file + ".bento-base")
            base = int(mark.read_text()) if mark.exists() and mark.read_text().strip().isdigit() else None
            push(Path(args.file).read_text(), base)
            if mark.exists():
                mark.unlink()
            return
        if act == "edit":
            editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / (re.sub(r"[^\w.-]+", "-", a["name"]).strip("-") + ".html")
                path.write_text(src["html"])
                if subprocess.call([*shlex.split(editor), str(path)]) != 0:
                    print("✗ the editor did not finish cleanly, so nothing was saved")
                    sys.exit(1)
                push(path.read_text(), src["version"])


def _remote_desktop_cli(args):
    """Turn the browser remote desktop on or off without a desktop to click in.

    This is the switch you want over SSH: enable it, then open the machine's
    AgentOS address on your phone and go to /remote-desktop. The VNC server it
    starts is bound to 127.0.0.1 — AgentOS relays it over the connection your
    passphrase already protects.
    """
    import urllib.error
    import urllib.request
    from . import config as cfgmod
    from . import remotedesktop as rd

    port = cfgmod.load_config().get("port", 8321)
    base = f"http://127.0.0.1:{port}"
    have = rd.available()

    def call(path, data=None):
        req = urllib.request.Request(base + path, method="POST" if data else "GET",
                                     data=json.dumps(data).encode() if data else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return {"error": json.loads(e.read() or b"{}").get("error", str(e))}
        except Exception as e:                                    # noqa: BLE001
            return {"error": f"{e} — is Bento running? (bento serve)"}

    if args.on or args.off:
        if args.on and not (have["wayvnc"] and have["novnc"]):
            missing = [n for n in ("wayvnc", "novnc") if not have[n]]
            print(f"! {' and '.join(missing)} not installed — the packages that make this work.")
            print(f"    sudo apt install {' '.join(missing)}")
            sys.exit(1)
        res = call("/api/screen/control", {"action": "start" if args.on else "stop"})
        if res.get("error"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        print("✓ remote desktop " + ("on" if args.on else "off"))

    st = call("/api/screen/control")
    if st.get("error"):
        print(f"  ({st['error']})")
        return
    print(f"  wayvnc installed : {st.get('installed')}")
    print(f"  noVNC client     : {st.get('novnc')}")
    print(f"  running          : {st.get('running')}")
    if st.get("running"):
        from . import remote as remotemod
        print("  open on your phone:")
        for a in (remotemod.lan_addresses(port) or [f"http://127.0.0.1:{port}"]):
            print(f"    {a.rstrip('/')}/remote-desktop")
        print("  (sign in with your Bento passphrase; the VNC port stays on 127.0.0.1)")


_HUB_ACTIONS = ("whoami", "login", "logout", "handle", "register", "revoke", "browse",
                "versions", "get", "report", "push", "outdated", "updates", "dismiss", "update",
                "sources", "add-source", "remove-source", "index")


def _hub_sources_cli(act, target, args):
    """`bento registry sources|add-source|remove-source|index`: registries added beside the Bento
    Registry (regsources.py). Adding one shows the warning and wants a typed yes; `index` makes
    the bento-registry.json for a folder of your own packages."""
    import json as _json

    from . import config as cfgmod
    from . import memory
    from . import regsources
    cfg = cfgmod.load_config()

    def ledger(detail, sid):
        try:
            memory.Store().audit_add(principal_kind="user", principal_id="owner", surface="cli",
                                     action="registry.source", resource=f"registry-source:{sid}",
                                     effect="allow", rule="person", outcome="ok", detail=detail[:300])
        except Exception:
            pass
    if act == "index":
        folder = Path(target or ".")
        out = regsources.build_index(folder, args.name, sign=args.sign)
        dest = folder / regsources.INDEX
        dest.write_text(_json.dumps(out["index"], indent=1, ensure_ascii=False) + "\n")
        for it in out["index"]["items"]:
            print(f"  {it['kind'] + '/' + it['slug']:<34} {it['version']:<9} {it['file']}")
        for s in out["skipped"]:
            print(f"  · skipped {s}")
        print(f"✓ wrote {dest} ({len(out['index']['items'])} listed{', signed with this machine' if args.sign else ''})")
        print("  push the folder to GitHub, then anyone can add it: bento registry add-source OWNER/REPO")
        return
    if act == "sources":
        rows = regsources.sources(cfg)
        print("  the Bento Registry (bentoboxos.com), curated")
        for s in rows:
            print(f"  {s['id']}  {s['name']}  ({s['where']})")
        if not rows:
            print("  no registries of your own: bento registry add-source OWNER/REPO")
        return
    if act == "remove-source":
        out = regsources.remove(cfg, target)
        cfgmod.save_config(cfg)
        ledger(f"removed the registry {out['removed']['name']}", target)
        print(f"✓ removed {out['removed']['name']}. What you installed from it stays.")
        return
    print(f"! {regsources.WARNING}")
    if input("type add to add it: ").strip() != "add":
        print("nothing was added")
        return
    tok = ""
    if getattr(args, "sign_in", False):
        import getpass
        tok = getpass.getpass("the registry's token (not shown): ").strip()
        if not tok:
            print("no token, so nothing was added")
            return
    try:
        out = regsources.add(cfg, target, args.name, understood=True, token=tok,
                             private=bool(getattr(args, "own_network", False)))
    except regsources.SourceError as e:
        print(f"✗ {e}")
        sys.exit(1)
    cfgmod.save_config(cfg)
    s = out["source"]
    ledger(f"added the registry {s['name']} ({s['where']})", s["id"])
    print(f"✓ added {s['name']} ({s['id']}): {out['count']} listed"
          + (f", {out['dropped']} left out because they couldn't be read" if out["dropped"] else "")
          + (f", read at commit {out['commit'][:12]}" if out["commit"] else ""))
    print(f"  bento registry browse --source {s['id']}")


def _hub_updates_cli(act, target, args):
    """`bento registry outdated|updates|dismiss|update`: new versions, from both ends
    (appupdates.py). The terminal acts as the machine's own home. `update` installs a newer
    skill, soul or tool after showing it and asking for a typed yes, through the same
    registryhub.install_checked the Store uses; an app or agent updates in the desktop."""
    from . import appupdates
    from . import config as cfgmod
    from . import memory
    from . import registryhub as hub
    cfg, store = cfgmod.load_config(), memory.Store()
    if act == "update":
        ref = target if "/" in target else "app/" + target
        ups = {u["ref"]: u for u in appupdates.available(cfg, store)}
        todo = list(ups.values()) if target in ("", "all") else [ups[ref]] if ref in ups else []
        if not todo:
            print(f"✗ no new version of {target or 'anything'} is waiting; bento registry updates looks again")
            sys.exit(1)
        for u in todo:
            if u["kind"] in ("app", "agent"):
                print(f"  {u['ref']} {u['latest']}: update it in the desktop (Store → Registry), "
                      "where it shows what it may do first")
                continue
            got = hub.fetch(u["kind"], u["slug"], u["latest"], cfg)
            print(f"\n✓ {u['ref']} {got['version']} by {got['publisher']}: hash and signature check out")
            print(f"  {got['pin_note']}")
            p = got["package"]
            print(json.dumps(p.get("mcp"), indent=1) if u["kind"] == "tool" else (p.get("content") or "")[:4000])
            if input(f"type update to replace your {u['kind']} '{u['local']}' with it: ").strip() != "update":
                print("  left as it is")
                continue
            try:
                out = hub.install_checked(got, store, cfg, update=True)
            except hub.HubError as e:
                print(f"  ✗ {e}")
                continue
            cfgmod.save_config(cfg)
            print(f"  ✓ updated {out['installed']}")
        return
    if act == "dismiss":
        ref = target if "/" in target else "app/" + target
        ver = args.version or next((u["latest"] for u in appupdates.available(cfg, store) if u["ref"] == ref), "")
        if not ver:
            print(f"✗ no new version of {ref} is waiting; name one with --version")
            sys.exit(1)
        appupdates.dismiss(ref, ver)
        print(f"✓ {ref} {ver} won't be offered again. A later version will.")
        return
    if act == "outdated":
        try:
            appupdates.backfill(store)
        except hub.HubError as e:
            print(f"  (couldn't read your listings: {e})")
        rows = appupdates.outdated(store, cfg)
        if not rows:
            print("every app you published or installed from the registry is the version on it")
            return
        for o in rows:
            if o.get("fork"):
                print(f"  {o['name']}: installed from {o['from']}'s app/{o['from_slug']} {o['published']}, changed since. "
                      f"Only {o['from']} can update that listing, so it would go out as yours: app/{o['slug']} {o['suggest']}")
            else:
                print(f"  {o['name']}: {'installed as' if o.get('installed') else 'published as'} {o['published']}, "
                      f"changed since. Next: {o['suggest']} ({o['why']})")
            for n in o["since"][-5:]:
                print(f"      · {n}")
            for c in o["changes"]:
                print(f"      {c}")
        print("\n  to publish: Store → Registry in the desktop (your AI drafts the notes), or\n"
              "  bento registry package \"NAME\" then bento registry push app FILE --version X --notes \"…\"")
        return
    out = appupdates.check(cfg, store, force=True)
    if out.get("error"):
        print(f"✗ the registry didn't answer: {out['error']}")
    ups = out["available"]
    if not ups:
        print("" if out.get("error") else "everything you installed from the registry is up to date")
        return
    for u in ups:
        print(f"  {u['kind']} {u['name']} {u['latest']} is out (you have {u['installed']})" + (f": {u['first']}" if u["first"] else ""))
        for v in u["versions"]:
            print(f"    {v['version']}  {v['at']}")
            for ln in (v["notes"] or "no notes were given").splitlines()[:8]:
                print(f"      {ln}")
        for c in u["changes"]:
            print(f"    {c}")
    print("\n  to update: Store → Registry → Update in the desktop (it shows what it may do first);\n"
          "  bento registry update KIND/NAME (or all) for a skill, soul or tool here;\n"
          "  bento registry dismiss KIND/NAME skips this version")


def _app_summary(pkg: dict) -> str:
    """The registry's one line for an app pushed without --summary (sampleapps.summary_of)."""
    from . import sampleapps
    return sampleapps.summary_of(pkg)


def _hub_cli(args):
    """`bento registry whoami|login|…|push`: the Bento Registry at bentoboxos.com.

    Browsing and getting need no account. Pushing needs a sign-in, a publisher name
    and this machine registered, and always shows the sensitive-data report first.
    Run from a terminal this acts as the machine's own home, not an account's.
    """
    from . import config as cfgmod
    from . import memory
    from . import registryhub as hub

    act, target = args.action, (args.target or "").strip()

    def show_status(st):
        if not st["signed_in"]:
            print("not signed in to the Bento registry. Browsing needs no account.")
            print("  sign in to publish:  bento registry login you@example.com")
            return
        print(f"signed in as {st['email']}" + (f", publishing as {st['handle']}" if st["handle"] else ""))
        print(f"this machine: {st['machine'] + ' (' + st['key_id'] + ')' if st['registered'] else 'not registered'}")
        if st["next"]:
            print("next: " + st["next"])

    def show_report(rep):
        mark = {"blocked": "✗", "review": "!", "caution": "!", "pass": "✓"}.get(rep["verdict"], "·")
        words = {"blocked": "can't be published as it is", "review": "has personal details, look at them first",
                 "caution": "the app scan has notes", "pass": "nothing personal or secret found"}
        print(f"{mark} {words.get(rep['verdict'], rep['verdict'])}  ({rep['bytes']:,} bytes)")
        for b in rep["blocking"]:
            print(f"  ✗ {b['what']}" + (f", line {b['line']}" if b["line"] else "") +
                  (f"  {b['excerpt']}" if b["excerpt"] else ""))
        for w in rep["warnings"]:
            print(f"  ! {w['what']}" + (f", line {w['line']}" if w["line"] else "") +
                  (f"  {w['excerpt']}" if w["excerpt"] else ""))
        for f in (rep.get("security") or {}).get("findings") or []:
            print(f"  · line {f.get('line')}: {f.get('note')}")
        if rep["permissions"]:
            print("  asks for: " + ", ".join(rep["permissions"][:12]) +
                  (" …" if len(rep["permissions"]) > 12 else ""))
        ai = (rep.get("security") or {}).get("ai")
        if ai:
            print(f"  AI review: {ai.get('verdict')} by {ai.get('model') or 'unknown'} on {(ai.get('at') or '')[:10]}"
                  + (f" ({ai['why']})" if ai.get("why") else ""))
            for f in ai.get("findings") or []:
                print(f"    {f.get('severity')} line {f.get('line')}: {f.get('note')}")
        elif rep.get("kind") == "app":
            print("  AI review: none. Publish from the Store to have it reviewed, or run "
                  "bento registry scan FILE --ai")
        for w in rep.get("needs_words") or []:
            print(f"  when installed it {w}")
        for w in rep.get("claims_words") or []:
            print(f"  you claim: {w}")
        for pp in rep.get("people") or []:
            print(f"  {pp['name']:<22} {pp['department']:<14} {pp['licence']['id'] or 'no licence'}")
        for w in rep.get("licence_mix") or []:
            print(f"  {w}")
        if rep["blocking"]:
            print("  Remove what's marked ✗ and try again. There is no way to publish it as it is.")

    def build(kind, item):
        if kind == "app":
            if not item or not Path(item).is_file():
                raise hub.HubError("an app is pushed from its .agentapp.json file: "
                                   "bento registry package \"Your App\" makes one")
            pkg = json.loads(Path(item).read_text())
            return pkg, (pkg.get("manifest") or {}).get("name") or Path(item).stem
        if kind == "dataset":
            return _dataset_for_push(hub, item)
        cfg = cfgmod.load_config()
        store = memory.Store()
        if kind == "company":
            from . import company as companymod
            c = companymod.find(cfg, item) if item else None
            if item and not c:
                raise hub.HubError(f"no company called '{item}' here: bento company companies lists them")
            item = (c or {}).get("id") or ""
            if c and c["active"]:
                item = ""                 # the open company, which may have no id of its own yet
        if kind in ("skill", "tool") and not item:
            raise hub.HubError(f"name the {kind}: bento registry push {kind} NAME")
        if kind == "scene" and not item:
            from . import scenepack
            mine = scenepack.publishable(store)
            raise hub.HubError("name the world to publish as a scene: bento registry push scene WORLD"
                               + ("\n  yours: " + ", ".join(w["id"] for w in mine) if mine else
                                  "\n  you have none of your own yet: build one in the World scene"))
        if kind == "town" and not item:
            from . import townkit
            mine = townkit.publishable(store)
            raise hub.HubError("name the town to publish: bento registry push town NAME"
                               + ("\n  yours: " + ", ".join(w["name"] for w in mine) if mine else
                                  "\n  you have kept none yet: bento office towns keep NAME, or keeplook NAME for a skin"))
        if kind == "reel" and not item:
            from . import reelstyle
            mine = reelstyle.publishable(store)
            raise hub.HubError("name the style to publish: bento registry push reel STYLE"
                               + ("\n  yours: " + ", ".join(w["name"] for w in mine) if mine else
                                  "\n  you have none yet: bento stage reel style \"warm, like an old travel film\""))
        pkg = hub.package(kind, store, cfg, name=item)
        return pkg, pkg.get("name") or item or kind

    try:
        if act == "whoami":
            show_status(hub.status())
        elif act == "login":
            if args.code:
                show_status(hub.finish_login(args.code, target))
                return
            out = hub.start_login(target)
            print(f"a sign-in code is on its way to {out['to']}.")
            try:
                code = input("code from the email: ").strip()
            except EOFError:
                print(f"then: bento registry login {target} --code 123456")
                return
            show_status(hub.finish_login(code, target))
        elif act == "logout":
            show_status(hub.logout())
        elif act == "handle":
            show_status(hub.set_handle(target))
        elif act == "register":
            if args.new_key:
                hub.new_key()
            show_status(hub.register_machine(target))
        elif act == "revoke":
            if input("stop this machine publishing for you? type revoke: ").strip() != "revoke":
                print("left as it was")
                return
            show_status(hub.revoke_machine())
        elif act in ("sources", "add-source", "remove-source", "index"):
            _hub_sources_cli(act, target, args)
        elif act == "browse" and args.source:
            from . import regsources
            out = regsources.search(cfgmod.load_config(), args.source, target, args.kind)
            s = out["source"]
            print(f"{s['name']} ({s['where']}{', commit ' + s['commit'][:12] if s.get('commit') else ''})")
            print(f"  ! {regsources.WARNING}")
            for r in out["items"]:
                print(f"  {r['kind'] + '/' + r['slug']:<34} {r['latest']:<9} {'signed' if r['signed'] else 'unsigned':<9} "
                      f"{r['publisher']:<14} {r['name']}")
            if out["items"]:
                print(f"\n  bento registry get KIND/NAME --source {s['id']}   checks it and saves it here")
        elif act == "browse":
            rows = hub.search(target, args.kind)
            if not rows:
                print("nothing in the registry matches" + (f" '{target}'" if target else ""))
            for r in rows:
                print(f"  {r['kind'] + '/' + r['slug']:<34} {r.get('latest') or '-':<9} "
                      f"↓{r.get('downloads') or 0:<6} "
                      f"{(r.get('publisher') or '') + (' ✓' if r.get('publisher') == hub.OFFICIAL else ''):<16} "
                      f"{r.get('name')}")
            if rows:
                print("\n  bento registry get KIND/NAME   checks it and saves it here")
        elif act == "versions":
            kind, slug, _v = hub.parse_ref(target)
            for v in hub.versions(kind, slug):
                print(f"  {v['version']:<10} ↓{v.get('downloads') or 0:<6} {v['created_at'][:10]}"
                      f"{'  (withdrawn)' if v.get('yanked') else ''}  {v.get('notes') or ''}")
        elif act == "get":
            kind, slug, ver = hub.parse_ref(target)
            cfg = cfgmod.load_config()
            if args.source:
                from . import regsources
                got = regsources.fetch(cfg, args.source, kind, slug, ver)
                print(f"✓ {kind}/{slug} {got['version']} from {got['source_name']}"
                      + (f" at {got['commit'][:12]}" if got.get("commit") else "")
                      + (": hash and signature check out" if got["signed"] else ": the hash checks out"))
                if not got["signed"]:
                    print(f"  ! {got['signed_words']}")
            else:
                got = hub.fetch(kind, slug, ver, cfg)
                print(f"✓ {kind}/{slug} {got['version']} by {got['publisher']}: hash and signature check out")
            if got["revoked"]:
                print("  ! the publisher has since revoked the machine that signed it")
            print(f"  {got['pin_note']}")
            lic = got["licence"]
            print(f"  licence: {lic['name'] + ' — ' if lic['id'] else ''}{lic['words']}")
            show_report(got["local"])
            out = Path(args.out or ".") / f"{kind}-{slug}-{got['version']}.json"
            out.write_text(got["text"])
            print(f"  saved {out}")
            door = {"app": "Store → Import in the desktop",
                    "agent": f"bento agent fork {out}",
                    "skill": "Store → Registry in the desktop (it never replaces a skill you have)",
                    "soul": "Profile → Soul in the desktop, read it before you adopt it",
                    "tool": "Store → Connectors on the desktop (it arrives switched off)",
                    "dataset": "Store → Registry in the desktop (read its claims and licence, then Add it to Train)",
                    "company": "", "scene": "", "town": "", "reel": ""}[kind]
            if kind == "company":
                _company_get_cli(hub, got, cfg, args)
                return
            if kind == "scene":
                _scene_get_cli(hub, got, cfg, args)
                return
            if kind == "town":
                _town_get_cli(hub, got, cfg, args)
                return
            if kind == "reel":
                _reel_get_cli(hub, got, cfg, args)
                return
            print(f"  to install it: {door}")
        elif act in ("outdated", "updates", "dismiss", "update"):
            _hub_updates_cli(act, target, args)
        elif act in ("report", "push"):
            kind = target
            if kind not in hub.KINDS:
                print("usage: bento registry " + act + " app|agent|skill|soul|tool|dataset|company|scene|town "
                      "[NAME, FILE, DATASET ID, COMPANY, WORLD or TOWN]")
                sys.exit(2)
            pkg, name = build(kind, args.item)
            if (act == "push" or args.licence) and kind != "dataset":
                from . import licences
                lid = args.licence or licences.of(pkg)["id"]
                if not lid:
                    # never shared under one: the permissive suggestion, said out loud
                    lid = licences.DEFAULT
                    print(f"  no --licence given, so it goes out under the suggestion, {lid}. "
                          f"bento registry licences lists the others.")
                people = {}
                for pair in args.person or []:
                    who, _, plid = str(pair).partition("=")
                    if not plid or not licences.find(plid):
                        print(f"✗ --person is NAME=LICENCE, like maya=CC-BY-NC-4.0 (got {pair})")
                        sys.exit(2)
                    people[who.strip()] = plid
                pkg = hub.with_licence(pkg, lid, people if kind == "company" else None)
                print(f"  shared under {pkg['licence']['name']}: {licences.of(pkg)['words']}")
            text = hub.text_of(pkg)
            rep = hub.report(kind, text, pkg)
            show_report(rep)
            for w in rep.get("scene_words") or []:
                print(f"  {w}")
            if act == "report" or not rep["ok"]:
                return
            version = args.version or "1.0.0"
            slug = args.slug or hub.slug_of(name)
            if not args.slug and kind != "dataset":
                slug, whose = hub.own_address(kind, slug, hub.status().get("handle") or "")
                if whose:
                    print(f"  {whose} already publishes {kind}/{hub.slug_of(name)}, so this goes out as {slug} "
                          "(--slug to choose another)")
            print(f"\npublish {kind}/{slug} {version} as {hub.status()['handle'] or '(no name yet)'} "
                  f"to {hub.SITE} — anyone will be able to download it.")
            if rep["warnings"]:
                print("it carries the personal details marked ! above.")
            if input("type publish to go ahead: ").strip() != "publish":
                print("nothing was sent")
                return
            summary = args.summary or (_app_summary(pkg) if kind == "app" else "")
            # an app file's pictures sit in a `media` folder beside it, named in its manifest
            beside = Path(args.item).parent / "media" if kind == "app" and args.item else None
            out = hub.publish(kind, slug, version, text, ack=rep["ack"], name=name,
                              summary=summary, notes=args.notes,
                              media_from=beside if beside and beside.is_dir() else None)
            from . import registryhub as _rh
            if out.get("held"):
                print(f"⏸ sent {kind}/{slug} {out['version']}, held for review")
            else:
                print(f"✓ published {kind}/{slug} {out['version']}  {out['page']}")
            if _rh.review_words(out):
                print("  " + _rh.review_words(out))
    except hub.HubError as e:
        print(f"✗ {e}")
        leaks = e.extra.get("leaks")
        if leaks:
            print("  found: " + ", ".join(map(str, leaks)))
        sys.exit(1)


def _town_get_cli(hub, got: dict, cfg: dict, args) -> None:
    """After `bento registry get town/…`: what it is, then put on the shelf on a typed yes."""
    from . import config as cfgmod, memory, townkit
    store = memory.Store()
    try:
        pv = townkit.preview(store, got["package"])
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)
    print(f"\n{pv['name']}" + (f"\n  {pv['blurb']}" if pv["blurb"] else "") + "".join("\n  " + w for w in pv["words"]))
    if pv["dropped"]:
        print("  Left out: " + ", ".join(pv["dropped"]) + ".")
    if not pv["fits"]:
        print("✗ " + pv["why_not"])
        sys.exit(1)
    if getattr(args, "yes", False) is not True:
        try:
            ok = input("\ntype add to put it on your Towns list (yours are kept): ").strip() == "add"
        except EOFError:
            ok = False
        if not ok:
            print("nothing was added. The file is saved above.")
            return
    try:
        out = hub.install_checked(got, store, cfg)
    except hub.HubError as e:
        print(f"✗ {e}")
        sys.exit(1)
    cfgmod.save_config(cfg)
    print(f"✓ added {out['town']['name']} · bento office towns {'look' if out['town']['skin'] else 'use'} {out['town']['name']}")


def _reel_get_cli(hub, got: dict, cfg: dict, args) -> None:
    """After `bento registry get reel/…`: what the style is like, then added to the reel looks on a typed yes."""
    from . import config as cfgmod, memory, reelstyle
    store = memory.Store()
    try:
        pv = reelstyle.preview(store, got["package"])
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)
    print("\n" + reelstyle.text(pv))
    if not pv["fits"]:
        sys.exit(1)
    if getattr(args, "yes", False) is not True:
        try:
            ok = input("\ntype add to put this style in your reel looks (yours are kept): ").strip() == "add"
        except EOFError:
            ok = False
        if not ok:
            print("nothing was added. The file is saved above.")
            return
    try:
        out = hub.install_checked(got, store, cfg)
    except hub.HubError as e:
        print(f"✗ {e}")
        sys.exit(1)
    cfgmod.save_config(cfg)
    print(f"✓ added {out['style']['name']} · bento stage reel new --look \"{out['style']['name']}\" --say \"…\"")


def _scene_get_cli(hub, got: dict, cfg: dict, args) -> None:
    """After `bento registry get scene/…`: what it is, then added to the World's list on a typed yes."""
    from . import config as cfgmod, memory, scenepack
    store = memory.Store()
    try:
        pv = scenepack.preview(store, got["package"])
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)
    print("\n" + scenepack.text(pv))
    if not pv["fits"]:
        sys.exit(1)
    if getattr(args, "yes", False) is not True:
        try:
            ok = input("\ntype add to put this scene in your World's list (yours are kept): ").strip() == "add"
        except EOFError:
            ok = False
        if not ok:
            print("nothing was added. The file is saved above.")
            return
    try:
        out = hub.install_checked(got, store, cfg)
    except hub.HubError as e:
        print(f"✗ {e}")
        sys.exit(1)
    cfgmod.save_config(cfg)
    print(f"✓ added {out['world']['name']} ({out['world']['id']}). Open the World scene and pick it, or give it "
          f"to a company: bento company look scene world world {out['world']['id']}")


def _company_get_cli(hub, got: dict, cfg: dict, args) -> None:
    """After `bento registry get company/…`: what it would make here, then made on a typed yes."""
    from . import accounts as accountsmod, companypack, memory, tools as toolsmod
    from . import config as cfgmod
    store = memory.Store()
    try:
        acc = {k: bool(v.get("ready")) for k, v in accountsmod.readiness(cfg).items()}
    except Exception:                                             # noqa: BLE001
        acc = {"mail": False, "calendar": False}
    names = [t["name"] for t in toolsmod.TOOL_SCHEMAS]
    pv = companypack.preview(cfg, store, got["package"], acc, names)
    print("\n" + companypack.text(pv))
    if not pv["fits"]:
        print("✗ it can't be added here as it is")
        sys.exit(1)
    if getattr(args, "yes", False) is not True:
        try:
            ok = input("\ntype add to make this company here (it opens; yours is kept): ").strip() == "add"
        except EOFError:
            ok = False
        if not ok:
            print("nothing was added. The file is saved above.")
            return
    made = companypack.install(cfg, store, got["package"], acc, surface="cli",
                               origin={"ref": f"{got['kind']}/{got['slug']}@{got['version']}",
                                       "publisher": got.get("publisher") or "",
                                       "source": got.get("source_name") or ""}, tools=names)
    hub.pin(cfg, got, local=made["company"]["name"])
    cfgmod.save_config(cfg)
    print(f"✓ added {made['company']['name']}: {len(made['made'])} people, {len(made['desks'])} desks, "
          f"all switched off. It's the open company now.")
    if made.get("try"):
        print("  " + made["try"])


def _dataset_for_push(hub, ident: str):
    """A Train dataset for `bento registry push dataset ID`. Its claims are the ones kept from the
    Store's card; at a terminal, any that are missing are asked here, one by one, and kept."""
    from . import datapublish, slm
    from . import users as usersmod
    if not ident:
        raise hub.HubError("name the dataset by its id: bento train datasets lists them")
    base = slm.root(usersmod.home_for(""))
    try:
        meta = slm.dataset(base, ident)
    except (KeyError, ValueError):
        raise hub.HubError(f"there is no dataset {ident} here") from None
    form = datapublish.form(hub.home(), meta)
    claims, tags = dict(form["claims"]), form["tags"]
    if datapublish.problems(datapublish.clean_claims(claims)) and sys.stdin.isatty():
        print(f"What you claim about {meta.get('name')}. It is shown on its page as yours.")

        def pick(key, title, choices):
            if claims.get(key) in choices:
                return
            opts = list(choices)
            for i, k in enumerate(opts, 1):
                print(f"  {i}. {choices[k]}")
            got = input(f"{title} (number): ").strip()
            claims[key] = opts[int(got) - 1] if got.isdigit() and 0 < int(got) <= len(opts) else ""
        ch = form["choices"]
        pick("origin", "Where it came from", ch["origin"])
        if claims.get("origin") == "ai-generated" and not claims.get("model"):
            claims["model"] = input("The AI model that wrote it: ").strip()
        if claims.get("origin") == "public-source":
            claims["source"] = claims.get("source") or input("The public source (its address): ").strip()
            pick("source_licence", "The source's licence", ch["licence"])
        pick("personal", "Personal data", ch["personal"])
        pick("checked", "How it was checked", ch["checked"])
        pick("licence", "The licence you share it under", ch["licence"])
        claims["intended_use"] = claims.get("intended_use") or input("What it's for, in a sentence: ").strip()
        if not claims.get("rights"):
            claims["rights"] = input("Do you have the right to share it under that licence? type yes: ").strip() == "yes"
        if not tags:
            tags = input("Tags, comma separated (e.g. training, stage, reports): ").strip()
        datapublish.keep(hub.home(), ident, {**form, "claims": claims, "tags": tags})
    pkg = datapublish.package(base, hub.home(), ident)
    return pkg, pkg.get("name") or ident


def _licences_cli(lid: str) -> None:
    """`bento registry licences [ID]`: every licence on the list, or one in full, in plain words."""
    from . import licences
    if lid:
        d = licences.explain(lid)
        if not d:
            print(f"✗ {lid} isn't on the list. The choices: {', '.join(licences.ORDER)}")
            sys.exit(2)
        print(f"{d['name']} ({d['id']}, {d['kind_words']})")
        print(f"  {d['words']}")
        print(f"  choose it when: {d['pick']}")
        for head, key in (("anyone may", "can"), ("in return they must", "must"), ("it doesn't let them", "cannot")):
            if d[key]:
                print(f"  {head}:")
                for w in d[key]:
                    print(f"    · {w}")
        if d["url"]:
            print(f"  the licence text: {d['url']}")
        print(f"\n{licences.NOT_ADVICE}")
        return
    for c in licences.choices():
        mark = "  (suggested)" if c["id"] == licences.DEFAULT else ""
        print(f"{c['id']:<14} {c['kind_words']:<20} {c['words']}{mark}")
    print("\nbento registry licences ID says what one lets people do, what it asks and what it doesn't give.")
    print(licences.NOT_ADVICE)


def _registry_cli(args):
    """`agentos registry` — the app store's supply chain, from a terminal.

    package → scan → sign → publish is the whole pipeline, and verify is what the
    receiving side runs. Everything here is also what the registry's CI runs, so a
    package that passes locally passes there.
    """
    if args.action in ("licences", "licenses"):
        _licences_cli((args.target or "").strip())
        return
    if args.action in _HUB_ACTIONS:
        _hub_cli(args)
        return
    import urllib.request

    from . import appregistry as reg
    from . import config as cfgmod

    def load_pkg(target: str) -> tuple[dict, str]:
        if Path(target).is_file():
            return json.loads(Path(target).read_text()), target
        last = ""
        for cand in reg.resolve_source(target):        # URL, owner/repo, owner/repo@ref
            try:
                with urllib.request.urlopen(cand, timeout=30) as r:
                    return json.loads(r.read()), ""
            except Exception as e:                                # noqa: BLE001
                last = str(e)
        print(f"✗ no package at '{target}'"
              + (f" ({last})" if last else "")
              + f" — an app repo keeps it at {reg.WELL_KNOWN[0]}")
        sys.exit(1)

    act, target = args.action, args.target

    if act == "keygen":
        try:
            path, key_id, pub = reg.keygen()
        except FileExistsError as e:
            print(f"✗ {e}")
            sys.exit(1)
        print(f"✓ signing key minted → {path}  (0600 — this file IS the registry's identity)")
        print(f"\n  key id:      {key_id}")
        print(f"  public key:  {pub}")
        print("\n  To make packages signed with it show as VERIFIED:")
        print(f"    · add to agentos/appregistry.py BUILTIN_KEYS:  \"{key_id}\": \"{pub}\"")
        print("    · or per machine:  bento config registry.keys." + key_id + f" {pub}")
        print("  For the registry's CI, add the FILE's content as the Actions secret "
              "REGISTRY_SIGNING_KEY.")
        print("  Never commit the private key; the public half is the only thing that travels.")
        return

    if not target:
        print(f"what should I {act}? an app name, or a .agentapp.json path/URL")
        sys.exit(1)

    if act == "package":
        # Through the RUNNING server's export route — the same door the UI uses, so
        # there is one packaging path and the CLI cannot drift from it.
        cfg = cfgmod.load_config()
        base = f"http://127.0.0.1:{cfg.get('port', 8321)}"
        try:
            apps = json.loads(urllib.request.urlopen(base + "/api/apps", timeout=10).read())
        except Exception:
            print("✗ the server is not running — packaging goes through it "
                  "(`bento serve`) so the CLI and the UI produce identical packages")
            sys.exit(1)
        match = [a for a in apps.get("apps", []) if a["name"].lower() == target.lower()]
        if not match:
            print(f"✗ no app called '{target}' — `bento apps` lists them")
            sys.exit(1)
        pkg = json.loads(urllib.request.urlopen(
            base + f"/api/apps/{match[0]['id']}/export", timeout=30).read())
        slug = target.lower().replace(" ", "-")
        out = Path(args.out) / f"{slug}.agentapp.json"
        out.write_text(json.dumps(pkg, indent=1))
        print(f"✓ packaged → {out}")
        print(f"  checksum {pkg.get('checksum', '')[:23]}…  ·  unsigned, unscanned")
        print(f"  next:  agentos registry scan {out}   then   agentos registry sign {out}")
        return

    if act == "scan":
        pkg, path = load_pkg(target)
        if not path:
            print("✗ scan writes the verdict into the file — give it a path, not a URL")
            sys.exit(1)
        man, html = pkg.get("manifest") or {}, pkg.get("html") or ""
        extra, scanner = [], "static/1"
        if args.ai:
            report = _ai_scan(man.get("description") or "", html)
            scanner = report["scanner"]
            if report["text"] and report["text"].strip().upper() != "CLEAN":
                extra.append({"severity": "medium", "line": 0, "rule": "ai",
                              "note": report["text"][:400]})
        man["security"] = reg.scan_block(html, scanner=scanner, extra=extra)
        pkg["manifest"] = man
        pkg["checksum"] = reg.package_checksum(man, html)
        pkg["signature"] = None          # the old signature covered a manifest without
        Path(path).write_text(json.dumps(pkg, indent=1))   # this verdict — void it
        sec = man["security"]
        print(f"▲ scan: {sec['verdict']}  ({sec['scanner']}, "
              f"{len(sec['findings'])} finding(s))")
        for f in sec["findings"]:
            where = f" (line {f['line']})" if f.get("line") else ""
            print(f"  {'!' if f['severity'] == 'high' else '·'} [{f['severity']}]{where} {f['note'][:110]}")
        print(f"✓ verdict written into the manifest → {path}  (signature cleared — re-sign)")
        return

    if act == "sign":
        pkg, path = load_pkg(target)
        if not path:
            print("✗ sign writes into the file — give it a path, not a URL")
            sys.exit(1)
        if not (pkg.get("manifest") or {}).get("security"):
            print("✗ refusing to sign an unscanned package — a signature vouches for the "
                  "code AND its scan verdict together. Run `agentos registry scan` first.")
            sys.exit(1)
        try:
            pkg = reg.sign_package(pkg)
        except FileNotFoundError:
            print(f"✗ no signing key at {reg.SIGNING_KEY_PATH} — `agentos registry keygen`")
            sys.exit(1)
        Path(path).write_text(json.dumps(pkg, indent=1))
        print(f"✓ signed by {pkg['signature']['key_id']} → {path}")
        return

    if act == "verify":
        pkg, _ = load_pkg(target)
        cfg = {}
        with contextlib.suppress(Exception):
            cfg = cfgmod.load_config()
        status, why = reg.verify_package(pkg, reg.trusted_keys(cfg))
        man = pkg.get("manifest") or {}
        sec = man.get("security") or {}
        mark = {"verified": "✓", "unsigned": "○", "unknown-key": "?",
                "bad-signature": "✗", "checksum-mismatch": "✗"}[status]
        print(f"{mark} {status} — {why}")
        print(f"  app:      {man.get('name') or '?'} · {(man.get('description') or '')[:60]}")
        print(f"  checksum: {pkg.get('checksum', '(none)')[:71]}")
        print(f"  security: {sec.get('verdict') or 'unscanned'}"
              + (f" ({sec.get('scanner')}, {len(sec.get('findings') or [])} finding(s))"
                 if sec else ""))
        perms = sorted({p.get('action') or '' for p in man.get('permissions') or []})
        print(f"  asks for: {', '.join(x for x in perms if x) or 'nothing beyond its own data'}")
        if status in ("bad-signature", "checksum-mismatch"):
            sys.exit(1)
        return

    if act == "search":
        import urllib.parse
        q = f"topic:{reg.DISCOVERY_TOPIC}" + (f" {target}" if target else "")
        req = urllib.request.Request(
            "https://api.github.com/search/repositories?sort=stars&per_page=30&q="
            + urllib.parse.quote(q), headers={"Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                items = json.loads(r.read()).get("items") or []
        except Exception as e:                                    # noqa: BLE001
            print(f"✗ search failed: {e}")
            sys.exit(1)
        if not items:
            print(f"nothing tagged '{reg.DISCOVERY_TOPIC}'"
                  + (f" matching '{target}'" if target else "")
                  + " — tag your app repo with the topic and it appears here, "
                    "no registry needed")
            return
        for it in items:
            print(f"\n▲ {it.get('full_name')}  ★{it.get('stargazers_count') or 0}")
            if it.get("description"):
                print(f"    {it['description'][:100]}")
            print(f"    agentos registry verify {it.get('full_name')}")
        return

    if act == "publish":
        slug = target.lower().replace(" ", "-")
        print(f"Publishing '{target}' — YOUR repo is the host; nobody else runs anything:\n")
        print(f"  agentos registry package {json.dumps(target)}")
        print(f"  agentos registry scan {slug}.agentapp.json --ai")
        print(f"  agentos registry sign {slug}.agentapp.json     # your own key: agentos registry keygen")
        print(f"\n  gh repo create {slug} --public   # or make it on github.com")
        print(f"  cp {slug}.agentapp.json {slug}/{reg.WELL_KNOWN[0]}")
        print(f"  cd {slug} && git add -A && git commit -m 'Publish {slug}' && git push")
        print(f"  gh repo edit --add-topic {reg.DISCOVERY_TOPIC}   # ← this line IS the listing")
        print("\n  Done. Anyone installs it with:")
        print(f"      Store → Import →  <you>/{slug}")
        print(f"      (or pin a release forever:  <you>/{slug}@<commit-hash> — immutable)")
        print("  Their machine re-scans the code itself and pins your key on first "
              "install, so a hijacked repo or a swapped signer raises an alarm on update.")
        print(f"\n  The curated registry ({reg.REGISTRY_REPO}) is optional on top: a PR "
              "there gets a maintainer review and the official signature.")
        return


def _agent_cli(args):
    """`bento agent` — share this agent, fork somebody else's.

    The protocol is two verbs and one refusal. `share` writes a bundle built by
    WHITELIST — skills, subagents, flows (disabled, secrets stripped), the apps
    you name, MCP server shapes with placeholder credentials — and then runs a
    leak scan over the finished bytes; a credential anywhere in them refuses the
    export with no override flag, because the one thing that must never travel
    is data and keys. `fork` creates everything DISABLED with ZERO grant rows:
    the bundle's permission list is disclosure, and enabling each flow later is
    the act of granting, exactly as if you had written it yourself.
    """
    import urllib.request

    from . import agentbundle as ab
    from . import config as cfgmod

    cfg, store = _open_store(getattr(args, "user", ""))
    act, target = args.action, (getattr(args, "target", "") or "").strip()

    def load_bundle(src: str) -> tuple[dict, str]:
        """(bundle, source-label). A file path, a URL, or owner/repo[@ref] — or,
        with --key, another machine's HOSTED share through its MCP door."""
        if getattr(args, "key", ""):
            b, perr = ab.fetch_peer(src, args.key)
            if perr:
                print(f"✗ {perr}")
                sys.exit(1)
            return b, src
        p = Path(os.path.expanduser(src))
        if p.is_file():
            try:
                return json.loads(p.read_text()), str(p)
            except Exception as e:                             # noqa: BLE001
                print(f"✗ {src} is not a bundle: {e}")
                sys.exit(1)
        last = ""
        for cand in ab.resolve_source(src):
            try:
                with urllib.request.urlopen(cand, timeout=30) as r:
                    return json.loads(r.read()), src
            except Exception as e:                             # noqa: BLE001
                last = str(e)
        print(f"✗ no shared agent at '{src}'"
              + (f" ({last})" if last else "")
              + f"\n  a sharing repo keeps it at {ab.WELL_KNOWN[0]}"
              f" (discovery: GitHub topic '{ab.DISCOVERY_TOPIC}')")
        sys.exit(1)

    def show_preview(pv: dict):
        print(f"\n  {pv['name']}" + (f" — {pv['description']}" if pv["description"] else ""))
        print(f"  integrity:  {pv['verify']['status']} — {pv['verify']['note']}")
        print(f"  provenance: {pv['tofu']['status']} — {pv['tofu']['note']}")
        v = pv["security"]["verdict"]
        print(f"  app scan:   {v}" if pv.get("items") else "", end="")
        print()
        for i in pv["items"]:
            mark = "· skipped" if i["skipped"] else "·"
            note = f"  ({i['note']})" if i["note"] else ""
            print(f"    {mark} {i['kind']}: {i['name']}{note}")
        ceil = pv["permissions_ceiling"]
        print(f"\n  permissions written by the fork NOW: {pv['grants_written_now']}")
        if ceil:
            print(f"  ceiling — what enabling EVERY flow would grant ({len(ceil)}):")
            for g in ceil:
                who = f"{g.get('principal_kind','?')}:{g.get('principal_id','?')}"
                print(f"    · {who} may {g.get('action','?')}"
                      + (f" on {g['resource']}" if g.get("resource") else ""))
        for m in pv["mcp_needs"]:
            if m["fill"]:
                print(f"  mcp '{m['name']}' will need you to fill: {', '.join(m['fill'])}")
        if pv["soul_included"]:
            print("\n  a soul IS included — it is NOT adopted unless you say --adopt-soul."
                  "\n  read it first:\n")
            for ln in (pv["soul_text"] or "").splitlines():
                print(f"    {ln}")

    if act == "host":
        # "Hosted with me — take it": the standing arrangement, distinct from a
        # published file. Serving is live, so a peer always takes the CURRENT
        # agent, and revoking their key or grant ends it.
        sc = ab.share_conf(cfg)
        if getattr(args, "on", False) or getattr(args, "off", False):
            sc["enabled"] = bool(getattr(args, "on", False))
            apps = getattr(args, "apps", "") or sc["include"].get("apps", "none")
            sc["include"]["apps"] = apps if apps in ("none", "all") \
                else [a for a in str(apps).split(",") if a.strip()]
            if getattr(args, "with_soul", False):
                sc["include"]["with_soul"] = True
            cfgmod.save_config(cfg)
        from . import remote as remotemod
        on = ab.hosting(cfg)
        port = cfg.get("port", 8321)
        print(f"hosting: {'ON' if on else 'off'}  —  door: POST /api/agent/mcp "
              f"(port {port}, Bearer <peer key>)")
        inc = sc["include"]
        print(f"  a fetch serves: skills, subagents, flows (disabled), apps={inc['apps']}"
              f"{', the soul' if inc.get('with_soul') else ''} — leak-scanned every time")
        if on and not remotemod.enabled(cfgmod.load_config()):
            print("  ⚠ remote access is OFF, so this door is reachable only from this "
                  "machine.\n    `bento remote --on` (or Settings → System) is what "
                  "makes it reachable by peers.")
        live = [p for p in ab.list_peers(cfg) if not p["revoked"]]
        print(f"  peers with live keys: {len(live)}"
              + (f" ({', '.join(p['name'] for p in live)})" if live else
                 " — mint one:  bento agent peers --add <name>"))
        return

    if act == "peers":
        if getattr(args, "add", ""):
            key, err = ab.mint_peer(cfg, store, args.add, days=getattr(args, "days", 0))
            if err:
                print(f"✗ {err}")
                sys.exit(1)
            cfgmod.save_config(cfg)
            print(f"✓ '{args.add.strip().lower()}' may now take this agent — its grant "
                  f"is in Permissions, revocable there or here.")
            print(f"\n  Their key (shown ONCE — hand it over yourself):\n    {key}")
            print(f"\n  They take it with:\n    bento agent fork http://<this-host>:"
                  f"{cfg.get('port', 8321)} --key {key[:12]}… --yes")
            if not ab.hosting(cfg):
                print("\n  ⚠ hosting is off — the key opens nothing until "
                      "`bento agent host --on`.")
            return
        if getattr(args, "revoke", ""):
            if not ab.revoke_peer(cfg, store, args.revoke):
                print(f"✗ no live peer called '{args.revoke}'")
                sys.exit(1)
            cfgmod.save_config(cfg)
            print(f"✓ '{args.revoke}' revoked — the key and its grant died together.")
            return
        if getattr(args, "rotate", ""):
            key, err = ab.rotate_peer(cfg, store, args.rotate,
                                      days=getattr(args, "days", 0))
            if err:
                print(f"✗ {err}")
                sys.exit(1)
            cfgmod.save_config(cfg)
            print(f"✓ rotated — the old key is dead. New key (shown once):\n    {key}")
            return
        ps = ab.list_peers(cfg)
        if not ps:
            print("nobody holds a key to this agent.\n"
                  "  bento agent peers --add <name>   mints one (and its grant)")
            return
        for p in ps:
            state_txt = "revoked" if p["revoked"] else (
                "expires " + time.strftime("%Y-%m-%d", time.localtime(p["expires_at"]))
                if p["expires_at"] else "no expiry")
            last = time.strftime("%Y-%m-%d %H:%M", time.localtime(p["last_fetch"])) \
                if p["last_fetch"] else "never"
            print(f"  {p['name']:<20} {state_txt:<20} last fetch: {last}")
        return

    if act == "share":
        apps = getattr(args, "apps", "") or "none"
        if apps not in ("none", "all"):
            apps = [a for a in apps.split(",") if a.strip()]
        mcp = getattr(args, "mcp", "") or "used"
        if mcp not in ("used", "none"):
            mcp = [m for m in mcp.split(",") if m.strip()]
        try:
            bundle, report = ab.export(
                store, cfg, name=target, description=getattr(args, "desc", ""),
                apps=apps, with_soul=getattr(args, "with_soul", False), mcp=mcp)
        except ab.LeakRefusal as e:
            print("⛔ refusing to share — the leak scan found what looks like a "
                  "credential in the bundle:")
            for f in e.findings:
                print(f"    · {f['looks_like']} (line {f['line']} of the bundle, "
                      f"starts {f['excerpt']})")
            print("\n  Remove it from the skill/flow/app it lives in and share again."
                  "\n  There is deliberately no --force: a shared credential cannot "
                  "be unshared.")
            sys.exit(1)
        if getattr(args, "sign", False):
            try:
                bundle = ab.sign_bundle(bundle)
            except FileNotFoundError:
                print("✗ no signing key — mint one first: bento registry keygen")
                sys.exit(1)
        out = Path(getattr(args, "out", ".") or ".") / ab.WELL_KNOWN[0]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(bundle, indent=2))
        t = report["traveled"]
        print(f"✓ wrote {out}")
        print(f"\n  traveled: {t['skills']} skill(s), {t['subagents']} subagent(s), "
              f"{t['flows']} flow(s) (all disabled), "
              f"{len(t['apps'])} app(s){' (' + ', '.join(t['apps']) + ')' if t['apps'] else ''}, "
              f"{len(t['mcp_servers'])} MCP shape(s)"
              + (", the soul" if t["soul"] else ""))
        print("  withheld:")
        for w in report["withheld"]:
            print(f"    · {w}")
        if report["soul_text"]:
            print("\n  the soul travels with it — this is the exact text:\n")
            for ln in report["soul_text"].splitlines():
                print(f"    {ln}")
        print(f"\n  leak scan: {report['leak_scan']}"
              + ("  |  signed" if bundle.get("signature") else "  |  unsigned "
                 "(fine for your own shares; --sign to prove identity)"))
        print(f"\n  To publish: commit {ab.WELL_KNOWN[0]} to a repo and add the "
              f"GitHub topic '{ab.DISCOVERY_TOPIC}'.\n"
              f"  Anyone forks it with:  bento agent fork <owner>/<repo>")
        return

    if not target:
        print(f"what should I {act}? a {ab.WELL_KNOWN[0]} path, a URL, or owner/repo[@ref]"
              if act != "share" else "")
        sys.exit(1)

    bundle, src_label = load_bundle(target)

    if act == "verify":
        status, note = ab.verify_bundle(bundle, cfg)
        print(f"{status}: {note}")
        sys.exit(0 if status in ("verified", "unsigned") else 1)

    if act == "show":
        show_preview(ab.fork_preview(bundle, store, cfg, source=src_label))
        print(f"\n  To take it:  bento agent fork {target} --yes")
        return

    if act == "fork":
        pv = ab.fork_preview(bundle, store, cfg, source=src_label)
        show_preview(pv)
        if pv["verify"]["status"] in ("checksum-mismatch", "bad-signature"):
            print(f"\n⛔ not forking: {pv['verify']['note']}")
            sys.exit(1)
        if not getattr(args, "yes", False):
            print(f"\n  Nothing written. To proceed:  bento agent fork {target} --yes"
                  + ("  [--adopt-soul]" if pv["soul_included"] else ""))
            return
        res = ab.fork(bundle, store, cfg, source=src_label,
                      adopt_soul=getattr(args, "adopt_soul", False))
        if not res["ok"]:
            print(f"⛔ {res['error']}")
            sys.exit(1)
        cfgmod.save_config(cfg)
        print(f"\n✓ forked — {len(res['created'])} thing(s) created, "
              f"{len(res['skipped'])} skipped, {res['grants_written']} permission(s) "
              "granted (that number is the design)")
        if res["soul"]:
            print(f"  soul: {res['soul']}")
        arr = res["arrival"]
        print("\n  What changed:")
        for c in arr["changed"] or [{"kind": "nothing", "names": ["every name already "
                                                                  "existed here"], "note": ""}]:
            print(f"    · {c['kind']}: {', '.join(c['names'])}"
                  + (f" — {c['note']}" if c.get("note") else ""))
        print("  What did not:")
        for u in arr["unchanged"]:
            print(f"    · {u}")
        print(f"\n  Test it:  bento ask \"{arr['try_message']}\"")
        print(f"  next: {res['next']}")
        return


def _ai_scan(desc: str, html: str) -> dict:
    """Read the app with this machine's own brain. Returns {scanner, text}."""
    from . import config as cfgmod
    from .agent import Agent
    from .appregistry import AI_SCAN_PROMPT
    from .memory import Store
    from .tools import Toolbox
    cfg = cfgmod.load_config()
    store = Store(cfgmod.DB_PATH)
    chunks: list[str] = []

    async def emit(ev):
        if ev.get("type") == "text_delta":
            chunks.append(ev.get("text") or "")

    async def approver(name, a, reason, offer=None):
        return False                       # an audit READS; it never needs a tool grant

    async def go():
        model = cfg.get("default_model", "")
        # No tools at all: it is reading a stranger's HTML, and a page written to talk
        # to the scanner could otherwise have it fetch, remember or run the safe tools.
        tb = Toolbox(cfg, store)
        from .policy import PDP
        tb.pdp = PDP(cfg, store)
        agent = Agent(cfg, tb, model, emit, approver, tool_filter=[], surface="tui")
        await agent.run([{"role": "user",
                          "content": AI_SCAN_PROMPT.format(desc=desc[:300],
                                                           html=html[:60_000])}])
        return model
    try:
        model = asyncio.run(go())
        return {"scanner": f"ai/{model or 'unknown'}", "text": "".join(chunks)}
    except Exception as e:                                        # noqa: BLE001
        print(f"  (ai scan unavailable: {e} — static verdict only)")
        return {"scanner": "static/1", "text": ""}


def _skills_cli(args) -> int:
    """`bento skills` — the downloadable skills (agentos/skillpack): list them, copy them
    into an agent's skills folder, zip them, or (from a checkout) rebuild plugins/bento."""
    from pathlib import Path
    from . import skillpack
    act = args.action
    if act == "list":
        for name in skillpack.SKILLS:
            md = (skillpack.SRC / name / "SKILL.md").read_text(encoding="utf-8")
            desc = next((ln[13:] for ln in md.splitlines() if ln.startswith("description: ")), "")
            print(f"{name:16} {desc.split('. ')[0]}")
        print("\ninstall: bento skills install   (into ~/.claude/skills)")
        print(f"Claude Code: /plugin marketplace add {skillpack.REPO_SLUG} · "
              f"/plugin install {skillpack.PLUGIN}@{skillpack.MARKET}")
        return 0
    if act == "install":
        dest = Path(args.to).expanduser() if args.to else Path.home() / ".claude" / "skills"
        try:
            for line in skillpack.install(dest, args.names or None, replace=args.replace):
                print(line)
        except ValueError as e:
            print(f"✗ {e}")
            return 1
        return 0
    if act == "zip":
        for z in skillpack.zip_all(Path(args.to or "skills-dist").expanduser()):
            print(f"wrote {z.resolve()}")
        return 0
    if not (skillpack.REPO / "pyproject.toml").exists():
        print("build and check need a checkout of the Bento source")
        return 1
    if act == "build":
        changed = skillpack.build()
        print("\n".join(changed) if changed else "up to date")
        return 0
    bad = skillpack.stale()
    print("up to date" if not bad else "stale (run `bento skills build`):\n  " + "\n  ".join(bad))
    return 1 if bad else 0


def _flow_cli(args):
    """`agentos flow` — the control plane from a terminal.

    Runs, boards and approvals go over the local HTTP API, because a flow is a live thing
    the running server owns; listing and hooks read the store directly so they still work
    with the server down. Answering an approval from here is the point: until this
    existed, a flow started from a terminal could only be watched failing.
    """
    import urllib.error
    import urllib.request

    from . import config as cfgmod
    from . import flows as flowsmod
    cfg, store = _open_store(getattr(args, "user", ""))
    base = f"http://127.0.0.1:{cfg.get('port', 8321)}"

    def call(path, data=None, method=None):
        req = urllib.request.Request(
            base + path, method=method or ("POST" if data is not None else "GET"),
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return {"error": json.loads(e.read() or b"{}").get("error", str(e))}
        except Exception as e:                                    # noqa: BLE001
            return {"error": f"{e} — is Bento running? (bento serve)"}

    act = args.action
    if act == "list":
        rows = store.list_flows()
        if not rows:
            print("no flows yet — make one in Missions, or with the API")
            return
        for f in rows:
            trigs = store.flow_triggers(f["name"])
            last = [r for r in store.fabric_runs(limit=60)
                    if (r.get("flow") or "") == f["name"]]
            print(f"\n▲ {f['name']}{'' if f['enabled'] else '  (disabled)'}")
            print(f"    {(f.get('mission') or '')[:90]}")
            print(f"    roster: {', '.join(r['subagent'] for r in f['roster']) or '—'}")
            print(f"    starts: {', '.join(t['kind'] for t in trigs) or 'only when you say so'}")
            if last:
                print(f"    last:   {last[0]['status']} · "
                      f"{time.strftime('%d %b %H:%M', time.localtime(last[0]['started_at']))}")
        return

    if act == "add" and getattr(args, "file", ""):
        # a mission designed anywhere (the bento-mission skill) comes in through the same door
        # Missions' drafts use, save_draft: switched off, a taken name numbered, agents made
        try:
            draft = json.loads(Path(args.file).expanduser().read_text(encoding="utf-8"))
            if not isinstance(draft, dict):
                raise ValueError("a mission file is one JSON object")
            if args.name:
                draft["name"] = args.name
            flow, report = flowsmod.save_draft(store, draft)
        except (OSError, ValueError) as e:
            print(f"✗ {e}")
            sys.exit(1)
        print(f"✓ added '{flow['name']}' — switched off, so it holds no permissions yet")
        if report.get("agents_created"):
            print(f"    new agents: {', '.join(report['agents_created'])}")
        print(f"    read it in Missions, then: agentos flow enable {flow['name']}")
        return

    if act in ("add", "trigger", "rotate", "enable", "disable", "db"):
        if not args.name:
            print(f"which flow? `agentos flow {act} <name>`")
            sys.exit(1)

    if act == "db":
        # a mission's own database: the tables it declares, how many rows each holds and
        # the file's size. Never the rows: they are the mission's working notes, and the
        # mission says what matters in its answer. Works with the server stopped.
        if not store.get_flow(args.name):
            print(f"no flow '{args.name}'")
            sys.exit(1)
        info = flowsmod.db_info(store, args.name)
        if not info["declared"]:
            print(f"'{args.name}' keeps no database of its own.")
            print(f"  Its tables are set in the mission: Missions, or bento flow add … --table \"songs: day date, title text\"")
            return
        print(f"'{args.name}' {info['words']}")
        for t, cols in sorted(info["declared"].items()):
            n = (info.get("rows") or {}).get(t)
            print(f"  {t:<18} {('not used yet' if n is None else str(n) + (' row' if n == 1 else ' rows')):<14} "
                  + ", ".join(f"{c} {ty}" for c, ty in cols.items()))
        print(f"  {('%.1f kB' % (info['bytes'] / 1024)) if info.get('exists') else 'the file is made the first time the mission uses it'}")
        return

    if act == "add":
        # Straight through flows.save — the SAME door the editor uses, so a flow
        # written from a terminal gets exactly the permissions, grants and triggers
        # a flow written in the GUI does. A second authoring path would be a second
        # permission model, which is the bug this avoids.
        if store.get_flow(args.name):
            print(f"'{args.name}' already exists — `agentos flow trigger {args.name} …` to add a start")
            sys.exit(1)
        names = [a.strip() for a in (args.agents or "").split(",") if a.strip()]
        if not names:
            print("a flow needs a roster: --agents researcher,writer")
            sys.exit(1)
        roster = [{"subagent": n} for n in names]
        # A flow and the specialists it needs are one thought, so they are one save —
        # the same `new_agents` path the editor uses (flows.ensure_agents), which
        # never overwrites a name that already exists. Without this a fresh headless
        # machine could not create its first flow at all: there is no other terminal
        # route to a subagent.
        have = {a["name"] for a in store.list_subagents()}
        missing = [{"name": n} for n in names if n not in have]
        try:
            flow, report = flowsmod.save(store, {
                "name": args.name,
                "mission": args.mission or f"Standing mission: {args.name}",
                "roster": roster,
                "new_agents": missing,
                # tables of its own, kept between runs: --table "songs: day date, title text"
                "permissions": {
                    **({"db": "\n".join(args.table)} if getattr(args, "table", None) else {}),
                    # missions and desks it may start while it runs: --may-start sales-desk
                    **({"calls": list(args.may_start)} if getattr(args, "may_start", None) else {}),
                },
                # Disabled on purpose: enabling is the act of granting, so a flow
                # created from a script never silently acquires permissions.
                "enabled": 0,
            })
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)
        print(f"✓ created '{flow['name']}' — disabled, so it holds no permissions yet")
        print(f"    roster: {', '.join(r['subagent'] for r in flow['roster'])}")
        if (flow.get("permissions") or {}).get("db"):
            print(f"    {flowsmod.db_words(flow['permissions']['db'])}")
        if (flow.get("permissions") or {}).get("calls"):
            print("    may start: " + ", ".join(flowsmod.calls_words(store, flow["permissions"]["calls"])))
        if report.get("created"):
            print(f"    new agents: {', '.join(report['created'])}")
        print(f"    next:   agentos flow trigger {flow['name']} --kind cron --at 08:00")
        print(f"            agentos flow enable {flow['name']}")
        return

    if act in ("enable", "disable"):
        if not store.get_flow(args.name):
            print(f"no flow called '{args.name}'")
            sys.exit(1)
        want = act == "enable"
        flowsmod.set_enabled(store, args.name, want)
        print(f"✓ '{args.name}' {'enabled — its declared permissions are now real grants' if want else 'disabled — its grants and clocks are gone, the definition is kept'}")
        return

    if act == "trigger":
        flow = store.get_flow(args.name)
        if not flow:
            print(f"no flow called '{args.name}'")
            sys.exit(1)
        kind = (args.kind or "").strip()
        if kind not in flowsmod.TRIGGER_KINDS:
            print(f"--kind is one of {', '.join(flowsmod.TRIGGER_KINDS)}")
            sys.exit(1)
        if kind == "cron":
            conf = ({"type": "interval", "minutes": args.every} if args.every
                    else {"type": "daily", "at": args.at or "08:00"})
        elif kind == "message":
            conf = {"pattern": args.pattern, "mode": "prefix"}
        elif kind == "os_event":
            conf = {"event": args.event or "file_change", "path": args.path, "match": args.match}
        elif kind == "flow_done":
            conf = {"flow": args.after, "status": args.status}
        elif kind == "device":
            conf = {"machine": args.machine, "item": args.item, "when": args.when, "value": args.value,
                    "for": args.for_s}
        else:
            conf = {}
        # Keep the triggers it already has; this ADDS one.
        keep = [{"kind": t["kind"], "config": t["config"],
                 "cooldown_secs": t["cooldown_secs"], "enabled": t["enabled"]}
                for t in store.flow_triggers(args.name)]
        body = dict(flow)
        body["triggers"] = keep + [{"kind": kind, "config": conf,
                                    "cooldown_secs": args.cooldown, "enabled": 1}]
        try:
            saved, report = flowsmod.save(store, body)
        except ValueError as e:
            print(f"✗ {e}")           # includes the os_event 'not on this machine' sentence
            sys.exit(1)
        trigs = store.flow_triggers(args.name)
        from . import devtrig

        def _said(t):
            return devtrig.words(t.get("config") or {}) if t["kind"] == "device" else t["kind"]
        print(f"✓ '{args.name}' now starts on: " + ("; ".join(_said(t) for t in trigs) or "nothing"))
        if kind == "webhook":
            new = [t for t in trigs if t["kind"] == "webhook"][-1]
            print(f"\n  curl -X POST '{flowsmod.hook_url(cfg, args.name, new)}' -d '{{}}'")
        if not flow.get("enabled"):
            print(f"    (still disabled — `agentos flow enable {args.name}` to arm it)")
        return

    if act == "rotate":
        hooks = store.flow_triggers(args.name, kind="webhook")
        if not hooks:
            print(f"'{args.name}' has no webhook trigger to rotate")
            sys.exit(1)
        for t in hooks:
            store.rotate_hook_secret(t["id"], ttl_days=args.days)
            fresh = store.flow_trigger(t["id"])
            print("✓ rotated — the previous URL no longer works")
            if args.days:
                print(f"    expires in {args.days:g} days "
                      f"({time.strftime('%d %b %Y', time.localtime(fresh['secret_expires_at']))})")
            print(f"\n  curl -X POST '{flowsmod.hook_url(cfg, args.name, fresh)}' -d '{{}}'")
        return

    if act == "runs":
        # What actually happened, from a terminal. Until this existed a headless box
        # could start flows and had no way to see how any of them went.
        rows = [r for r in store.fabric_runs(limit=400)
                if not args.name or (r.get("flow") or r.get("ref") or "") == args.name]
        if not rows:
            print("no runs yet" + (f" for '{args.name}'" if args.name else ""))
            return
        for r in rows[:args.limit]:
            when = time.strftime("%d %b %H:%M", time.localtime(r.get("started_at") or 0))
            took = ((r.get("finished_at") or 0) - (r.get("started_at") or 0))
            mark = {"ok": "✓", "error": "✗", "timeout": "⏱", "cancelled": "⊘",
                    "denied": "⊘", "parked": "⏸", "interrupted": "✗",
                    "expired": "⏱"}.get(r.get("status"), "▸")
            print(f"  {mark} {r['id'][:8]}  {when}  {(r.get('flow') or r.get('ref') or '')[:24]:24}"
                  f"  {r.get('status') or 'running':9} {took:5.1f}s  steps {r.get('steps') or 0}")
            if r.get("fault"):
                print(f"       fault: {str(r['fault'])[:100]}")
        print(f"\n  `agentos flow events <run-id>` for one run's steps")
        return

    if act == "events":
        if not args.name:
            print("which run? `agentos flow events <run-id>` (ids from `agentos flow runs`)")
            sys.exit(1)
        runs = [r for r in store.fabric_runs(limit=400) if r["id"].startswith(args.name)]
        if not runs:
            print(f"no run starting '{args.name}'")
            sys.exit(1)
        rid = runs[0]["id"]
        evs = store.fabric_events_for(rid, limit=args.limit * 20)
        print(f"▲ run {rid}  ({runs[0].get('status')})")
        for e in evs[:args.limit * 20]:
            when = time.strftime("%H:%M:%S", time.localtime(e.get("ts") or 0))
            pay = e.get("payload") or {}
            # the payload shape differs per event type, so show whichever of the
            # usual keys this one carries rather than dumping the whole dict
            detail = (pay.get("text") or pay.get("name") or pay.get("agent")
                      or pay.get("status") or pay.get("message") or "")
            if not detail and pay:
                detail = json.dumps(pay)[:90]
            if e.get("type") == "talk" and pay.get("phase") == "say":
                # a free talk: every message in full, because the whole point is the record
                import textwrap
                head = f"{pay.get('from', '?')}" + (f" to {pay['to']}" if pay.get("to") else "")
                print(f"  {when}  {'said':16} {head} · {pay.get('provider') or pay.get('model') or ''}")
                for ln in textwrap.wrap(str(pay.get("text", "")), 88):
                    print(f"  {'':8}  {'':16} {ln}")
                continue
            if e.get("type") == "talk":
                # agents talking inside the mission: who asked whom, then what was said
                verb = "answered" if pay.get("phase") == "reply" else "asked"
                detail = f"{pay.get('from', '?')} {verb} {pay.get('to', '?')}: {pay.get('text', '')}"
            print(f"  {when}  {(e.get('type') or '')[:16]:16} {str(detail)[:90]}")
        if not evs:
            print("  (no events recorded for that run)")
        return

    if act == "doctor":
        # One command that answers "is any of this actually working?" — the CLI half
        # of the honesty rules: every trigger says whether it can fire HERE, and why
        # not when it cannot.
        flows_ = [store.get_flow(args.name)] if args.name else store.list_flows()
        flows_ = [f for f in flows_ if f]
        if not flows_:
            print("no flows to check" + (f" — no flow called '{args.name}'" if args.name else ""))
            return
        problems = 0
        for f in flows_:
            trigs = store.flow_triggers(f["name"])
            print(f"\n▲ {f['name']}{'' if f['enabled'] else '  (disabled — holds no grants)'}")
            if not trigs:
                print("    ! no trigger — it can only be started by hand")
            for t in trigs:
                why = ""
                if t["kind"] == "os_event":
                    why = flowsmod.os_event_problem((t["config"] or {}).get("event") or "")
                if t["kind"] == "flow_done":
                    up = (t["config"] or {}).get("flow") or ""
                    if not store.get_flow(up):
                        why = f"follows '{up}', which does not exist"
                if t["kind"] == "device":
                    why = _device_rule_problem(cfg, t["config"] or {})
                if t["kind"] == "webhook":
                    q = store.quarantined("hook", t["id"])
                    exp = float(t.get("secret_expires_at") or 0)
                    if q:
                        why = f"quarantined: {q['reason'][:70]}"
                    elif exp and time.time() > exp:
                        why = "its secret has expired — `agentos flow rotate` and update the caller"
                armed = f["enabled"] and t["enabled"] and not why
                mark = "✓" if armed else ("·" if not f["enabled"] else "!")
                extra = f" — {why}" if why else ""
                fired = (f"  fired {t['fires']}×" + (f", {t['dropped']} dropped" if t['dropped'] else "")
                         if t["fires"] or t["dropped"] else "  never fired")
                print(f"    {mark} {t['kind']:10}{fired}{extra}")
                if t["kind"] == "device" and not why:
                    from . import devtrig
                    print(f"      {devtrig.words(t['config'] or {})}")
                problems += bool(why)
        held = [q for q in store.quarantine_list() if q["principal_kind"] in ("hook", "flow")]
        if held:
            print(f"\n  {len(held)} held in quarantine — `agentos quarantine` to review")
        print(f"\n{'✓ nothing blocking' if not problems else f'! {problems} thing(s) cannot fire as written'}")
        return

    if act == "hooks":
        hooks = store.flow_triggers(args.name, kind="webhook")
        if not hooks:
            print(f"'{args.name}' has no webhook trigger — add one in Missions")
            return
        for t in hooks:
            url = flowsmod.hook_url(cfg, args.name, t)
            print(f"\n  curl -X POST '{url}' -d '{{\"hello\":\"world\"}}'")
            print("  (or send the secret as the X-AgentOS-Hook-Secret header)")
            print(f"  fired {t['fires']}×, {t['dropped']} refused by the "
                  f"{t['cooldown_secs']}s cooldown")
            # A key's age and its fate are the two things you need before deciding to
            # rotate, and neither was stated anywhere.
            rot = t.get("secret_rotated_at") or 0
            exp = t.get("secret_expires_at") or 0
            if rot:
                print(f"  key set {time.strftime('%d %b %Y', time.localtime(rot))}", end="")
                if exp:
                    left = (exp - time.time()) / 86400
                    print(f", {'EXPIRED' if left <= 0 else f'expires in {left:.0f}d'}")
                else:
                    print(", never expires (`--days N` on rotate to change that)")
            if store.quarantined("hook", t["id"]):
                print("  ! QUARANTINED — asked too often; release it in Settings → "
                      "Quarantine or `agentos quarantine`")
        return

    if act == "approvals":
        res = call("/api/fabric/approvals")
        if res.get("error"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        rows = res.get("approvals") or []
        if not rows:
            print("nothing is waiting on you")
            return
        for a in rows:
            from . import approvalcard
            card = a.get("card") or approvalcard.card(a["name"], a.get("args") or {})
            print(f"\n  {a['id']}  {approvalcard.headline(card)}")
            if approvalcard.told(card):
                print("      " + approvalcard.told(card))
            for m in card.get("means") or []:
                print("      " + m)
            print("\n".join("      " + ln[:100] for ln in approvalcard.preview(card, lines=3).splitlines()))
            print(f"      {a.get('flow') or a.get('run_id', '')[:8]} · {a.get('reason', '')[:120]}")
            if a.get("ethics"):
                e = a["ethics"]
                for f in e.get("facts") or []:
                    print(f"      • {f[:100]}")
                print(f"      ⚖ ethics check: bento flow allow {a['id']} --type \"{e.get('confirm')}\"")
        print("\n  bento flow allow <id> [--hour | --always]   |   bento flow deny <id>")
        return

    if act in ("allow", "deny"):
        res = call(f"/api/fabric/approvals/{args.name}",
                   {"approved": act == "allow",
                    "remember": "always" if args.always else "hour" if getattr(args, "hour", False)
                    else False,
                    # an ethics caution's phrase (agentos/ethics.py): `--type "delete 300 files"`
                    **({"typed": args.type} if getattr(args, "type", None) else {})})
        print("✓ answered" if not res.get("error") else f"✗ {res['error']}")
        return

    if act == "show":
        res = call(f"/api/fabric/runs/{args.name}")
        if res.get("error"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        run = res["run"]
        print(f"▲ {run.get('flow') or run['ref']} · {run['status']} · model {run.get('model') or '—'}")
        for s in res.get("steps") or []:
            print(f"  ├─ {s['ref']:<14} {s['status']:<9} "
                  f"{(s.get('tokens_in') or 0) + (s.get('tokens_out') or 0):>6} tok")
        board = call(f"/api/flows/runs/{args.name}/board").get("board") or []
        for a in board:
            print(f"  {a['handle']:<4} {(a['agent'] or a['kind']):<12} {a['status']:<8} "
                  f"{a['bytes']:>7}B  {(a['preview'] or '')[:60]}")
        if run.get("output"):
            print("\n" + run["output"][:2000])
        return

    if act == "run":
        if not args.name:
            print("which flow? (agentos flow list)")
            sys.exit(2)
        res = call(f"/api/flows/{args.name}/run",
                   {"input": args.input, "surface": "tui"})
        if res.get("error"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        rid = res["run_id"]
        print(f"▶ {args.name} started · run {rid}")
        if not args.wait:
            print(f"  agentos flow show {rid}")
            return
        while True:
            time.sleep(2)
            d = call(f"/api/fabric/runs/{rid}")
            run = d.get("run") or {}
            if run.get("status") and run["status"] != "running":
                break
            for a in (call(f"/api/flows/runs/{rid}/board").get("board") or [])[-1:]:
                print(f"  · {a['handle']} {a['agent'] or a['kind']} {a['status']}")
        print(f"\n{run.get('status')} · {run.get('output') or run.get('fault') or ''}"[:4000])
        return


def _job_cli(args):
    """`bento job` — give this machine something to do, from a terminal.

    The TUI face of the first-run "give it a job" beat (CLAUDE.md: every feature in
    all three). A headless Pi is exactly where a standing job earns its keep and
    exactly where there is no wizard to run one, so the same catalogue and the same
    `jobs.install` are reachable here.

    Listing and adding go straight through the store, so they work with the server
    down; only `run` needs the running server, because a run is a live thing it owns.
    """
    import urllib.error
    import urllib.request

    from . import jobs as jobsmod
    cfg, store = _open_store(getattr(args, "user", ""))
    act = args.action

    if act == "persona":
        # who is asking, so `recipes` opens on their missions
        if not args.name:
            p = jobsmod.persona_of(cfg)
            print(p or "not set — one of: " + ", ".join(jobsmod.PERSONA_IDS))
            return
        try:
            jobsmod.set_persona(cfg, args.name)
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)
        from . import config as cfgmod
        cfgmod.save_config(cfg)
        print(f"✓ {args.name} — `bento job recipes` now opens on your missions")
        return

    if act == "show":
        # one mission taken apart: the same answer as its Details panel (missionview.py)
        from . import missionview
        if not args.name:
            print("usage: bento job show NAME   (bento job list names them)")
            sys.exit(1)
        d = missionview.detail(store, cfg, args.name)
        print(missionview.text(d))
        if not d:
            sys.exit(1)
        return

    if act == "history":
        # what ran on its own, schedules included: the Missions app's History tab.
        # Read from the database, so it works with the server down.
        from . import runlog
        task_id = (getattr(args, "task", "") or "").strip()
        if task_id and not any(t["id"] == task_id for t in store.list_tasks()):
            known = [t for t in runlog.schedules(store)]
            print(f"✗ no schedule with id {task_id}. Schedules here:")
            for t in known[:20]:
                print(f"  {t['id']}  {t['words']:<22} {t['title'][:60]}")
            sys.exit(1)
        print(runlog.text(runlog.history(store, task_id=task_id, mission=args.name or "",
                                         limit=40)))
        return

    if act == "schedules":
        # the Schedule tab, with the app each one is for: `bento job schedules [APP]`
        from . import runlog
        print(runlog.schedules_text(runlog.schedules(store), app=args.name or ""))
        return

    if act == "list":
        rows = jobsmod.installed(store)
        rd = jobsmod.readiness(cfg)
        if not rd["ok"]:
            print(f"✗ missions cannot run here yet: {rd['note']}\n  {rd['fix']}\n")
        if not rows:
            print("nothing is running yet.\n")
            print("  bento job recipes           what this machine can be asked to do")
            return
        s = jobsmod.summary(store)
        print(f"{s['missions']} mission{'s' if s['missions'] != 1 else ''} · this week: "
              f"{s['runs_7d']} run{'s' if s['runs_7d'] != 1 else ''}, {s['ok_7d']} delivered, "
              f"{s['failed_7d']} failed · {s['tokens_7d']:,} tokens · "
              f"{s['grants']} permissions held")
        for j in rows:
            print(f"\n▲ {j['name']}{'' if j['enabled'] else '  (off)'}  — {j['title']}")
            last = j.get("last") or {}
            if last:
                when = time.strftime("%a %H:%M", time.localtime(last.get("at") or 0))
                said = (last.get("said") or "")[:90]
                print(f"    last: {last.get('status')} · {when}" + (f" · {said}" if said else ""))
            else:
                print("    last: has not run yet")
            print(f"    this week: {j['runs_7d']} runs, {j['ok_7d']} ok, "
                  f"{j['tokens_7d']:,} tokens · holds {j['grants']} permissions")
            print(f"    next: {j['next']}")
        print("\n  bento job history [MISSION]   every run, schedules included")
        return

    if act == "recipes":
        persona = (args.for_ or jobsmod.persona_of(cfg) or "").strip().lower()
        if persona and persona not in jobsmod.PERSONA_IDS:
            print(f"✗ --for is one of: {', '.join(jobsmod.PERSONA_IDS)}")
            sys.exit(2)
        if persona:
            print(f"missions for a {persona} first, then everybody's:")
        from . import accounts as accountsmod
        acct_ready = accountsmod.readiness(cfg)
        for r in jobsmod.recipes_for(persona):
            who = "" if "everyone" in r.for_ else "  (" + "/".join(r.for_) + ")"
            print(f"\n{r.icon}  {r.id}{who}")
            for acct in r.wants:
                if not acct_ready.get(acct, {}).get("ready"):
                    print(f"    ✗ {acct_ready.get(acct, {}).get('detail')}")
            print(f"    {r.title} — {r.blurb}")
            if r.worth:
                print(f"    worth: {r.worth}")
            print(f"    e.g. {r.example}")
            for n in r.needs:
                if n.key == "deliver":
                    continue
                print(f"    --{n.key:<8} {n.label}"
                      + ("  (one per line, or comma-separated)" if n.kind == "lines" else "")
                      + (f"  (default {n.default})" if n.default else ""))
        ways = [d for d in jobsmod.deliveries(cfg)]
        print("\n  --deliver  " + ", ".join(
            f"{d['id']}{'' if d['ready'] else ' (not set up)'}" for d in ways))
        print("\n  bento job add standup --folder ~/code --at 09:00")
        print("  bento job add competitor-watch --urls 'https://acme.com/pricing,https://acme.com/changelog'")
        print("  bento job persona founder        open on a founder's missions from now on")
        return

    if act == "add":
        if not args.name:
            print("which recipe? (bento job recipes)")
            sys.exit(2)
        answers = {k: v for k, v in
                   (("topics", args.topics), ("folder", args.folder), ("url", args.url),
                    ("urls", args.urls), ("names", args.names), ("client", args.client),
                    ("day", args.day), ("at", args.at), ("minutes", args.minutes),
                    ("deliver", args.deliver), ("site", args.site), ("about", args.about),
                    ("publish", args.publish), ("what", args.what), ("page", args.page),
                    ("recording", getattr(args, "recording", "")), ("then", getattr(args, "then", "")))
                   if v}
        try:
            res = jobsmod.install(cfg, store, args.name, answers)
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)
        print(f"✓ {res['flow']['name']} — runs {jobsmod.describe_next(store, res['flow']['name'])}")
        for p in res.get("reads") or []:
            print(f"  reads: {p}")
        print(f"  delivers: {res['delivery']['label'].lower()}")
        if res.get("substituted"):
            print(f"  note: {res['substituted']}")
        # a site it works on: signed in yet, and what the site says about automation (jobs.sites_view)
        for sv in jobsmod.sites_view(((res["flow"].get("permissions") or {}).get("sites")) or []):
            print(f"  site: {sv['words']}" + ("" if sv["signed_in"] else
                  f"  ·  not signed in yet: bento sites signin {sv['site']}"))
            if sv.get("warn"):
                print(f"  ⚠ {sv['warn']}")
        # a recording it replays: what it may do with it, and the sites it needs you signed in on
        for rv in jobsmod.recordings_view(((res["flow"].get("permissions") or {}).get("recordings")) or []):
            print(f"  recording: {rv['words']}")
            for host, ok in (rv.get("signed_in") or {}).items():
                if not ok:
                    print(f"    not signed in on {host} yet: bento sites signin {host}")
            if rv.get("warn"):
                print(f"  ⚠ {rv['warn']}")
        # The clock lives in the running server's scheduler; a job added while it is
        # down is still a real row, it just starts ticking at the next start.
        print(f"\n  bento job run {res['flow']['name']}     try it now")
        return

    if act == "run":
        if not args.name:
            print("which job? (bento job list)")
            sys.exit(2)
        url = f"http://127.0.0.1:{cfg.get('port', 8321)}/api/jobs/{args.name}/run"
        req = urllib.request.Request(url, method="POST", data=b"{}",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                res = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            print(f"✗ {json.loads(e.read() or b'{}').get('error', e)}")
            sys.exit(1)
        except OSError:
            print("✗ Bento is not running here — start it with `bento serve`")
            sys.exit(1)
        print(f"▶ {args.name} started · run {res['run_id']}\n  bento flow show {res['run_id']}")
        return


def _cli_surface() -> str:
    """The surface a terminal command acts for: the one a forwarded agent was asked
    from (AGENTOS_SURFACE, set by the team door), else the desktop's."""
    from .policy import SURFACES
    s = os.environ.get("AGENTOS_SURFACE", "").strip().lower()
    return s if s in SURFACES else "cli"


def _api_call(port: int, path: str, method: str = "GET", body: dict | None = None) -> dict:
    """One call to the running server on loopback; OSError when it is not there."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read() or b"{}")
        except ValueError:
            return {"error": str(e)}


def _ethics_cli(args):
    """`bento ethics` — Bento's ethics check (agentos/ethics.py) from a terminal: the rules,
    the one switch that is yours (typed confirmation before deleting a lot of your own
    things), the sites you proved are yours, and `check` to ask what it would say about a
    command without running anything."""
    from . import config as cfgmod
    from . import ethics as eth
    cfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or cfg.get("port") or 8321)
    act, rest = args.action, list(args.rest or [])
    try:
        live = _api_call(port, "/api/ethics")
        if live.get("error"):
            live = None
    except OSError:
        live = None

    def ledger(action, resource, reason):
        from .memory import Store
        with contextlib.suppress(Exception):
            Store(cfgmod.DB_PATH).audit_add(uid="", principal_kind="user", principal_id="",
                                            surface="tui", action=action, resource=resource,
                                            effect="allow", rule="person", reason=reason[:400],
                                            outcome="ok")

    def show(sm):
        print("Bento's ethics check: whether a step should be done at all, whoever says yes.\n")
        for r in sm["rules"]:
            mark = "on " if r["on"] else "off"
            sw = "your switch" if r["switchable"] else "no switch"
            print(f"  {mark}  {r['level']:<8} {r['harmed_words']:<26} {r['words']}  ({sw})")
        print()
        if sm["sites"]:
            print("  Sites you proved are yours: " + ", ".join(x["host"] for x in sm["sites"]))
        for p in sm.get("pending") or []:
            print(f"  Waiting for proof: {p['host']} (put {p['token']} in https://{p['host']}{eth.PROOF_PATH})")
        print("\n  bento ethics own on|off · check \"COMMAND\" · prove SITE · proved SITE · forget SITE")

    if act in ("", "show"):
        show(live or eth.summary(cfg))
        return
    if act == "check":
        line = " ".join(rest)
        if not line:
            print('bento ethics check "rm -rf ~/Documents"')
            sys.exit(2)
        v = eth.judge("run_command", {"command": line, "cwd": os.getcwd()}, cfg)
        if v.level == "ok":
            print("✓ ok: nothing here for the ethics check. The rest of the gate still decides.")
            return
        print(f"{'✗ refused' if v.level == 'refuse' else '⚖ caution'} ({v.rule}): {v.why}")
        for f in v.facts:
            print(f"  • {f}")
        if v.confirm:
            print(f"  A person would type “{v.confirm}” at a screen to go ahead.")
        return
    if act == "own":
        if not rest or rest[0] not in ("on", "off"):
            print("bento ethics own on|off")
            sys.exit(2)
        on = rest[0] == "on"
        if live is not None:
            got = _api_call(port, "/api/ethics", "PUT", {"own": on})
            if got.get("error"):
                print(f"✗ {got['error']}")
                sys.exit(1)
        else:
            cfg.setdefault("ethics", {})["own"] = on
            cfgmod.save_config(cfg)
            ledger("ethics.write", "ethics:own",
                   "typed confirmation before deleting a lot of your own things: " + ("on" if on else "off"))
        print("✓ Deleting a lot of your own things is typed to confirm." if on else
              "✓ Your own deletes go through the ordinary gate now. Harm to others is still refused.")
        return
    if act in ("prove", "proved", "forget"):
        if not rest:
            print(f"bento ethics {act} example.com")
            sys.exit(2)
        host = rest[0]
        if live is not None:
            if act == "forget":
                got = _api_call(port, f"/api/ethics/sites/{host}", "DELETE")
            else:
                got = _api_call(port, "/api/ethics/prove", "POST", {"host": host, "check": act == "proved"})
            if got.get("error"):
                print(f"✗ {got['error']}")
                sys.exit(1)
        else:
            try:
                if act == "prove":
                    got = eth.prove_start(cfg, host)
                elif act == "forget":
                    if not eth.forget_site(cfg, host):
                        print("✗ that site isn't on your list")
                        sys.exit(1)
                    got = {}
                else:
                    ok, said = asyncio.run(eth.prove_check(cfg, host))
                    if not ok:
                        print(f"✗ {said}")
                        sys.exit(1)
                    ledger("ethics.site", f"site:{host}", said)
                    got = {"said": said}
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            cfgmod.save_config(cfg)
        if act == "prove":
            print(f"Put this line in a file at {got['url']}:\n\n  {got['token']}\n")
            print(f"Then run: bento ethics proved {got['host']}")
        elif act == "proved":
            print(f"✓ {got.get('said')}")
        else:
            print(f"✓ {host} no longer counts as yours.")
        return
    if act in ("flags", "report", "score", "clear", "library", "reviewer"):
        _ethics_cli2(act, rest, cfg, port, live, ledger)
        return
    print("bento ethics [show | check \"COMMAND\" | own on|off | prove SITE | proved SITE | forget SITE |\n"
          "              flags | report | score CONVERSATION | clear CONVERSATION | library [update] |\n"
          "              reviewer off|flagged|risky]")
    sys.exit(2)


def _ethics_cli2(act, rest, cfg, port, live, ledger):
    """The ethics score, its flags, the week's report, the library and the reviewer, from a terminal.
    Read from this machine's database when the server is down (ethicsctx.py)."""
    import datetime
    from . import config as cfgmod
    from . import ethics as eth
    from . import ethicsctx
    from . import ethicslib
    from .memory import Store

    def store():
        return Store(cfgmod.DB_PATH)

    def when(ts):
        return datetime.datetime.fromtimestamp(ts).strftime("%d %b %H:%M")

    def flags_out(rows):
        if not rows:
            print("  no flags")
        for f in rows:
            done = " (cleared)" if f.get("cleared_at") else ""
            print(f"  {when(f['ts'])}  +{f['weight']:<2} {f['words']}{done}")
            if f.get("detail"):
                print(f"           {str(f['detail'])[:110]}")
            if f.get("category_words"):
                print(f"           MIT AI Risk {f['category']}: {f['category_words']}")

    if act == "flags":
        rows = (_api_call(port, "/api/ethics/flags?limit=40") if live is not None else
                {"flags": ethicsctx.recent(store(), limit=40)}).get("flags", [])
        print("Ethics flags, last 7 days, newest first:\n")
        flags_out(rows)
        return
    if act == "report":
        rep = _api_call(port, "/api/ethics/report") if live is not None else ethicsctx.report(store())
        print(f"Ethics report, last {rep['days']:g} days: {rep['flags']} flags. "
              f"Account score {rep['account']} ({rep['account_level']}).\n")
        for c in rep["by_category"][:8]:
            print(f"  {c['weight']:>4}  {c['id']}  {c['words']}")
        if rep["conversations"]:
            print("\n  Conversations that rose:")
            for c in rep["conversations"]:
                t = c.get("title") or c["ctx"]
                print(f"  {c['score']:>4}  {c['level']:<8} {t[:60]}{'  (reviewed)' if c['cleared'] else ''}")
        return
    if act in ("score", "clear"):
        if not rest:
            print(f"bento ethics {act} CONVERSATION_ID")
            sys.exit(2)
        cid = rest[0]
        if act == "score":
            st = (_api_call(port, f"/api/ethics/score?conversation={cid}") if live is not None
                  else ethicsctx.state(store(), cid, flags=True))
            t = st["thresholds"]
            print(f"Ethics score {st['score']} ({st['conversation_level']}); account {st['account']} "
                  f"({st['account_level']}). Lines: watch {t['watch']}, caution {t['caution']}, hold {t['hold']}"
                  f" (the account's are ×{t['account_x']}).\n")
            flags_out(st.get("flags") or [])
            return
        phrase = "clear the flags"
        try:
            typed = input(f"Type “{phrase}” to clear this conversation's flags: ")
        except EOFError:
            typed = ""
        if not eth.typed_ok(phrase, typed):
            print("✗ not cleared")
            sys.exit(1)
        if live is not None:
            got = _api_call(port, "/api/ethics/clear", "POST", {"conversation": cid, "typed": typed})
            if got.get("error"):
                print(f"✗ {got['error']}")
                sys.exit(1)
            n = got.get("cleared", 0)
        else:
            n = ethicsctx.clear(store(), cid)
            ledger("ethics.clear", f"conversation:{cid}", f"{n} flags reviewed and cleared")
        print(f"✓ {n} flag{'s' if n != 1 else ''} cleared for that conversation. The account keeps them for a day.")
        return
    if act == "library":
        if rest and rest[0] == "update":
            if live is not None:
                got = _api_call(port, "/api/ethics/library/update", "POST", {})
                if got.get("error"):
                    print(f"✗ {got['error']}")
                    sys.exit(1)
            else:
                got = asyncio.run(ethicslib.update())
                ledger("ethics.library", "ethics:library",
                       f"added {got['added_programs']} programs and {got['added_phrases']} phrases")
            print(f"✓ added {got['added_programs']} programs and {got['added_phrases']} phrases.")
        sm = ethicslib.summary()
        print(f"Ethics library: {sm['programs']} programs, {sm['phrases']} phrases, {sm['curated']} of Bento's own.")
        for k, v in sorted(sm["kinds"].items()):
            print(f"  {v:>5} {k}")
        print()
        for src in sm["sources"]:
            print(f"  {src['name']} ({src['licence']})" + (f": {src['url']}" if src.get('url') else ""))
            if src.get("notice"):
                print(f"    {src['notice']}")
        return
    if act == "reviewer":
        from . import ethicseval
        if not rest:
            print(f"The ethics reviewer reads: {eth.conf(cfg)['evaluator']}. bento ethics reviewer off|flagged|risky")
            return
        m = rest[0]
        if m not in ethicseval.MODES:
            print("bento ethics reviewer off|flagged|risky")
            sys.exit(2)
        if live is not None:
            got = _api_call(port, "/api/ethics", "PUT", {"evaluator": m})
            if got.get("error"):
                print(f"✗ {got['error']}")
                sys.exit(1)
        else:
            cfg.setdefault("ethics", {})["evaluator"] = m
            cfgmod.save_config(cfg)
            ledger("ethics.write", "ethics:evaluator", f"the ethics reviewer reads: {m}")
        print({"off": "✓ The reviewer is off. The deterministic check still runs.",
               "flagged": "✓ The reviewer reads risky steps in conversations that have flags.",
               "risky": "✓ The reviewer reads every risky step."}[m])
        return


def _sites_cli(args):
    """`bento sites` — the websites this machine's shared browser is signed in to (cdpbrowser),
    from a terminal: list them, open one to sign in (it shows in the Web window, or on a phone
    through a sign-in link when nobody is at a screen), and sign the browser out of one. A
    terminal can't draw a sign-in page, so `signin` needs the server and a screen or phone."""
    from . import cdpbrowser
    from . import config as cfgmod
    from . import users as usersmod
    cfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or cfg.get("port") or 8321)
    act, site = args.action, (args.site or "").strip()
    if act == "list":
        if usersmod.enabled():
            print("This machine has accounts: each person's websites are in Settings → Accounts → "
                  "Websites, signed in as them. The list below is the machine's own.")
        rows = cdpbrowser.signed_in(usersmod.home_for(""))
        if not rows:
            print("No websites signed in yet. `bento sites signin instagram.com` opens one.")
        for r in rows:
            when = time.strftime("%d %b %Y", time.localtime(float(r.get("last") or 0)))
            print(f"  {r['site']:<28} signed in, last seen {when}")
            if cdpbrowser.strict_words(r["site"]):
                print(f"  {'':<28} note: {cdpbrowser.strict_words(r['site'])}")
        return
    if not site:
        print(f"✗ say which site: bento sites {act} instagram.com")
        sys.exit(2)
    try:
        win = act == "signin" and getattr(args, "window", False)
        path = "signin-window" if win else ("signin" if act == "signin" else "forget")
        got = _api_call(port, "/api/sites/" + path, "POST", {"site": site})
    except OSError:
        print("✗ Bento isn't running here. Start it (`bento serve`), then try again.")
        sys.exit(1)
    if got.get("error"):
        print(f"✗ {got['error']}")
        sys.exit(1)
    if win:
        print(f"✓ A normal window for {got.get('site')} is open on this computer's screen. Sign in there "
              f"yourself, then close it. Your missions use that sign-in.")
        if got.get("warn"):
            print(f"  note: {got['warn']}")
    elif act == "signin":
        print(f"✓ {got.get('site')} is open in the Web window. Sign in there (or from your phone when "
              f"a mission asks), and it is remembered.")
        if got.get("warn"):
            print(f"  note: {got['warn']}")
    else:
        print(f"✓ {got.get('said') or 'signed out'}")


def _twin_cli(args):
    """`bento twin` — your agent's other self on another agent CLI (agentos/twin.py): who it is,
    set it, or remove it. Read and written in the account's own config, server up or down."""
    from . import config as cfgmod
    from . import executors as execmod
    from . import twin as twinmod
    from . import users as usersmod
    cfg, _ = _open_store(getattr(args, "user", ""))
    uid = usersmod.current() or ""

    def save():
        if uid:
            usersmod.save_user_cfg(uid, cfg)
        else:
            cfgmod.save_config(cfg)
    if args.action == "off":
        twinmod.set_twin(cfg, "")
        save()
        print("✓ No other self now. Your agent answers on one brain.")
        return
    if args.action in ("add", "drop", "backup"):
        t = twinmod.conf(cfg)
        if not t:
            print("✗ set its first other self first: bento twin set ENGINE")
            raise SystemExit(1)
        more = list(t["more"])
        backups = None
        if args.action == "add":
            if not args.engine:
                print("  bento twin add ENGINE [MODEL] [--name NAME] [--backup BRAIN]")
                raise SystemExit(2)
            if len(more) + 1 >= twinmod.MAX_SELVES:
                print(f"✗ {twinmod.MAX_SELVES} other selves at most: each one asked is a whole model turn")
                raise SystemExit(1)
            more.append({"engine": args.engine, "model": args.model or "", "name": args.name or "",
                         "backups": args.backup or []})
        elif args.action == "drop":
            who = (args.engine or "").lstrip("@").lower()
            ss = twinmod.selves(cfg)
            idx = next((i for i, x in enumerate(ss) if x["name"].lower() == who), -1)
            if idx < 1:
                print("✗ name one of the others to drop (bento twin off removes them all): "
                      + ", ".join(x["name"] for x in ss[1:]))
                raise SystemExit(1)
            more.pop(idx - 1)
        else:
            who = (args.engine or "").lstrip("@").lower()
            ss = twinmod.selves(cfg)
            idx = next((i for i, x in enumerate(ss) if x["name"].lower() == who), 0 if not who else -1)
            if idx < 0:
                print("✗ no other self called " + who)
                raise SystemExit(1)
            if idx == 0:
                backups = args.backup or []
            else:
                more[idx - 1] = {**more[idx - 1], "backups": args.backup or []}
        try:
            twinmod.set_twin(cfg, t["engine"], t["model"], t["opinion"], t["fallback"], t["name"],
                             backups=backups, more=more)
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
        save()
        print(f"✓ {twinmod.words(cfg)}")
        for x in twinmod.selves(cfg):
            if x["backups"]:
                print(f"  {x['name']} falls back to: " + ", ".join(x["backups"]))
        return
    if args.action == "set":
        if not args.engine:
            print("  bento twin set ENGINE [MODEL] [--every] [--no-fallback] [--name NAME]")
            print("  engines: " + ", ".join(execmod.DRIVEN))
            raise SystemExit(2)
        try:
            twinmod.set_twin(cfg, args.engine, args.model or "", "always" if args.every else "asked",
                             not args.no_fallback, args.name or "", backups=args.backup)
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
        save()
        print(f"✓ {twinmod.words(cfg)}")
        print(f"  Talk to it with @{twinmod.name(cfg)} …, or ask both with @both ….")
        return
    print(f"  {twinmod.words(cfg)}")
    for e in execmod.DRIVEN:
        why = twinmod.problem(cfg, e)
        title = execmod.EXECUTORS_BY_ID.get(e, {}).get("title", e)
        print(f"    {e:<16} {title:<16} {'can be its other self' if not why else why}")
    print("\n  bento twin set codex [gpt-5]   ·   bento twin add claude-code   ·   "
          "bento twin backup NAME --backup openai/MODEL   ·   bento twin off")


def _self_save(cfg):
    from . import config as cfgmod
    from . import users as usersmod
    uid = usersmod.current() or ""
    if uid:
        usersmod.save_user_cfg(uid, cfg)
    else:
        cfgmod.save_config(cfg)


def _self_cli(args):
    """`bento self` — what this Bento is and can do here, where it fell short lately, and the
    self-check (agentos/selfmodel.py, gaps.py, selfcheck.py). Read from the account's own
    database, so it works with the server down. From a terminal the check runs the plain half;
    the two checks that ask the AI run with the night's check, or from the Brief."""
    from . import gaps as gapsmod
    from . import selfcheck as checkmod
    from . import selfmodel
    from . import users as usersmod
    cfg, store = _open_store(getattr(args, "user", ""))
    uid = usersmod.current() or ""
    home = usersmod.home_for(uid)
    act, rest = args.action, list(args.rest or [])
    if act == "show":
        print(selfmodel.text(selfmodel.snapshot(cfg, store, None, uid, home)))
        s = checkmod.settings(cfg)
        print("\nSelf-check: " + (f"every night at {s['at']}" if s["on"] else "off")
              + (", with the two AI checks" if s["on"] and s["model"] else "") + ".")
        return
    if act == "gaps":
        if rest[:1] in (["dismiss"], ["keep"]):
            if len(rest) < 2:
                print("  bento self gaps dismiss ID   (or: keep ID, to count it again)")
                return
            try:
                gapsmod.dismiss(store, rest[1], rest[0] == "dismiss")
            except ValueError as e:
                print(f"✗ {e}")
                raise SystemExit(1)
            print("✓ Not counted any more." if rest[0] == "dismiss" else "✓ Counted again.")
            return
        print(gapsmod.text(gapsmod.scan(store, days=max(1, min(60, int(args.days or gapsmod.DAYS))))))
        rv = gapsmod.last_review(store)
        if rv and rv.get("reading"):
            when = time.strftime("%d %b", time.localtime(rv["at"]))
            print(f"\nThe weekly reading ({when}, by {rv.get('by') or 'the AI'}; its reading, not a measurement):")
            print("  " + rv["reading"])
        return
    if act == "check":
        res = checkmod.plain_checks(cfg, store, None, uid, home)
        run = checkmod.record(store, res, "terminal")
        filed = checkmod.file_to_brief(store, res)
        print(checkmod.text(run))
        print("\nThe two checks that ask the AI run with the night's check, or from the Brief.")
        if filed["filed"]:
            print(f"{len(filed['filed'])} filed in the Brief: bento brief")
        return
    if act in ("on", "off", "at", "ai", "review"):
        try:
            if act in ("on", "off"):
                s = checkmod.set_settings(cfg, {"on": act == "on"})
            elif act == "at":
                s = checkmod.set_settings(cfg, {"at": rest[0] if rest else ""})
            else:
                if rest[:1] not in (["on"], ["off"]):
                    print(f"  bento self {act} on|off")
                    return
                s = checkmod.set_settings(cfg, {"model" if act == "ai" else "review": rest[0] == "on"})
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
        _self_save(cfg)
        print("✓ Self-check " + (f"every night at {s['at']}" if s["on"] else "off")
              + f". AI checks {'on' if s['model'] else 'off'}, weekly reading {'on' if s['review'] else 'off'}.")
        print("  " + checkmod.COST_WORDS)


def _suggest_cli(args):
    """`bento suggest` — what Bento proposes, and your answer (agentos/suggest.py). The same
    rows the Brief's Suggested tab shows. `yes` does what the card says for a way, a skill or a
    note; a mission, a schedule or a screen is answered in the Brief, where Bento is running."""
    from . import gaps as gapsmod
    from . import selfmodel
    from . import suggest as sg
    from . import users as usersmod
    cfg, store = _open_store(getattr(args, "user", ""))
    uid = usersmod.current() or ""
    act, rest = args.action, list(args.rest or [])
    if act == "list":
        snap = selfmodel.snapshot(cfg, store, None, uid, usersmod.home_for(uid))
        admin = (not usersmod.enabled()) or usersmod.is_admin(uid)
        sg.refresh(cfg, store, sg.find(cfg, store, snap["can"], snap["not_working"], gapsmod.scan(store), admin))
        print(sg.text(sg.view(cfg, store)))
        if not sg.settings(cfg)["on"]:
            print("\nSuggestions are off: bento suggest on")
        return
    if act in ("on", "off"):
        sg.set_settings(cfg, {"on": act == "on"})
        _self_save(cfg)
        print("✓ Suggestions " + ("on." if act == "on" else "off. Nothing new will be suggested."))
        return
    if act == "again":
        try:
            sg.unmute(store, rest[0] if rest else "")
        except ValueError:
            print("  bento suggest again KIND   one of: " + ", ".join(sg.KINDS))
            raise SystemExit(1)
        print("✓ You'll be suggested those again.")
        return
    if not rest:
        print(f"  bento suggest {act} KEY   (bento suggest lists them)")
        return
    row = sg.get(store, rest[0])
    if not row:
        print("✗ That suggestion isn't on the list any more.")
        raise SystemExit(1)
    choice = {"yes": "approve", "later": "later", "never": "never", "undo": "undo"}[act]
    done = ""
    if choice == "undo":
        try:
            if row["action"].get("type") != "soul" or row["state"] != "approved":
                raise ValueError("there is nothing to undo for this one")
            done = sg.soul_undo(store, row)["done"]
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
    if choice == "approve":
        t = row["action"].get("type")
        if t in sg.NEEDS_SERVER or t in sg.PAGE_DOES:
            print("  This one opens a screen or needs Bento running. Say yes to it in the Brief, under Suggested.")
            return
        try:
            done = sg.carry_out(store, row, (cfg.get("company") or {}).get("space_id") or "", cfg)["done"]
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
    row = sg.decide(store, rest[0], choice)
    sg.ledger(store, uid, choice, row, surface="cli")
    print("✓ " + (done or {"later": "It will come back in a week if it still holds.",
                           "never": "It won't be suggested again.", "approve": "Noted."}[choice]))


def _services_cli(args):
    """`bento services` — search for the services a kind of work needs (agentos/servicefind.py):
    Bento's checked list, the public MCP registry, npm and GitHub, for each name you give and
    for the work itself. With no words it lists the kinds of work Bento recognises and the
    services it already knows for your country. It reads; it connects nothing."""
    import asyncio
    from . import needs, servicefind
    cfg, store = _open_store(getattr(args, "user", ""))
    words = " ".join(args.words or []).strip()
    names = getattr(args, "names", "") or ""
    if not words and not names:
        print(needs.text(cfg))
        print("\nThese are only the ones Bento already knows. Search for any service:\n"
              "  bento services stock trading --names \"Dhan, Angel One, Fyers\"")
        return
    if words.lower() in {k["id"] for k in needs.KINDS} and not names:
        print(needs.text(cfg, words.lower()))
        return
    res = asyncio.run(servicefind.search(cfg, store, words, names))
    print(servicefind.report(res))


def _browser_cli(args):
    """`bento browser` — the browser Bento drives, and one of its own (agentos/ownbrowser.py).
    Fetching, checking and removing work with Bento stopped: the browser is a folder of this
    OS user's, not something the server holds."""
    from . import cdpbrowser
    from . import config as cfgmod
    from . import ownbrowser as own
    act = args.action
    cfg = cfgmod.load_config()
    if act == "allow":
        # Ubuntu's AppArmor blocks Chromium's sandbox for Bento's own browser until it has a rule
        st = own.sandbox_state(cdpbrowser.binary(cfg) or "")
        if not st["restricted"]:
            print("  This machine doesn't restrict Chromium's sandbox. Nothing to add.")
            return
        if st["allowed"]:
            print(f"  The rule is already there ({own.APPARMOR_FILE}).")
            return
        print("  Adds one AppArmor rule so Bento's browser may start its sandbox:")
        print("  " + st["rule"].replace("\n", "\n  "))
        from . import session as _sess
        ok, words = own.sandbox_allow(cdpbrowser.binary(cfg) or "", _sess._run_root)
        print(("✓ " if ok else "✗ ") + words)
        raise SystemExit(0 if ok else 1)
    if act == "deps":
        print(" ".join(own.deps()))
        return
    if act == "auto":
        # whether a start may fetch the browser by itself (the machine's setting)
        want = (args.value or "").strip().lower()
        if want in ("on", "off"):
            cfg.setdefault("browser", {})["auto"] = want == "on"
            cfgmod.save_config(cfg)
        on = own.auto_wanted(cfg)
        print("  When Bento has no browser of its own it fetches one at a start: " + ("on" if on else "off")
              + ("" if want in ("on", "off") else "   (bento browser auto on|off)"))
        return
    if act == "status":
        st = own.status(system=cdpbrowser.system_binary(), setting=cdpbrowser._named(cfg))
        print("  " + st["line"])
        using = cdpbrowser.binary(cfg)
        if using:
            print(f"  it runs: {using}")
        if st["using"] in ("system", "none") and st["can_install"]:
            print(f"  get Bento its own ({st['size']}): bento browser install")
        elif st["stale"]:
            print("  update it: bento browser update")
        return
    if act == "check":
        got = own.recheck()
        if not got:
            print("✗ Bento has no browser of its own. bento browser install")
            raise SystemExit(1)
        print("✓ It starts." if not got["missing"] else "✗ " + own.deps_words(got["missing"]))
        if got["missing"]:
            raise SystemExit(1)
        return
    if act == "remove":
        if not own.installed():
            print("  Bento has no browser of its own to remove.")
            return
        if not args.yes and input("  Remove Bento's own browser? Your sign-ins are kept. [y/N] ").strip().lower() not in ("y", "yes"):
            return
        own.remove()
        print("✓ Removed. Restart Bento if its Web window is open.")
        return
    # install / update
    key, why = own.platform_key()
    if not key:
        print(f"✗ {why}")
        raise SystemExit(1)
    if not args.yes:
        print("  Bento's own browser is Google's Chrome for Testing build of Chromium.")
        print(f"  {own.LICENCE}.")
        print(f"  This machine downloads it from Google ({own.SIZE_WORDS}) into {own.home()}. No admin password is needed.")
        if input("  Download it? [Y/n] ").strip().lower() in ("n", "no"):
            return
    last = {"pct": -1}

    def progress(got, total):
        pct = int(100 * got / total) if total else 0
        if pct >= last["pct"] + 5:
            last["pct"] = pct
            print(f"\r  {got // 1048576} of {total // 1048576} MB", end="", flush=True)
    try:
        res = own.install(progress, force=(act == "update" and args.force))
    except Exception as e:      # ownbrowser's sentence, or the network's own
        print(f"\n✗ {e}")
        raise SystemExit(1)
    if last["pct"] >= 0:
        print()
    print(("✓ " if res["ok"] else "✗ ") + res["words"])
    if res["ok"]:
        print("  Restart Bento if it is running and its Web window was open.")
    else:
        print("  Then run: bento browser check")
        raise SystemExit(1)


def _said(q: str) -> str:
    try:
        return input(q).strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def _scripts_cli(args):
    """`bento scripts` — code your agents keep and run again (agentos/scripts.py). Works on the
    account's own files, with the server down too. Approving here is a person at the keyboard."""
    from . import scripts as sc
    cfg, store = _open_store(getattr(args, "user", ""))
    act, name = args.action, " ".join(args.name or []).strip()
    rows = sc.rows(store)
    if act == "list":
        if not rows:
            print("  No scripts yet. An agent keeps one when the same code will run again.")
            return
        h = None
        for r in rows:
            if r["heading"] != h:
                h = r["heading"]
                print(f"  {h}")
            st = sc.state(cfg, store, r)
            print(f"      {sc.line(r)}\n          {st['words']} · run {r['runs'] or 0} time{'' if r['runs'] == 1 else 's'}")
        print(f"\n  In {sc.root(cfg)}\n  bento scripts show NAME   ·   approve NAME   ·   take-back NAME   ·   remove NAME")
        return
    r = sc.get(store, name)
    if not r:
        raise SystemExit("✗ there is no script called that. See them with: bento scripts")
    if act == "show":
        st = sc.state(cfg, store, r)
        print(f"  {sc.line(r)}\n  {st['words']} · {sc.path_of(cfg, r)}")
        if st["does"]:
            print("  Read from its text, it " + sc._and(st["does"]) + ". That is a reading, not a check.")
        ch = sc.changes(r, st.get("text", ""))
        if ch:
            print("\n  What changed since you approved it:\n" + "\n".join("    " + x for x in ch.splitlines()))
        print("\n" + st.get("text", ""))
    elif act == "approve":
        st = sc.state(cfg, store, r)
        print(st.get("text", ""))
        if (_said(f"  Any of your agents may run {r['name']} exactly as above until it changes. yes? ") or "").lower() not in ("y", "yes"):
            raise SystemExit("  Nothing changed.")
        got = sc.approve(cfg, store, r["name"], via="a terminal")
        if not got["ok"]:
            raise SystemExit("✗ " + got["error"])
        print("✓ approved until it changes")
    elif act == "take-back":
        print("✓ it asks you again from now on" if sc.take_back(store, r["name"]) else "  It wasn't approved.")
    else:
        if (_said(f"  Remove {r['name']} and its file? yes? ") or "").lower() not in ("y", "yes"):
            raise SystemExit("  Nothing changed.")
        sc.remove(cfg, store, r["name"])
        print("✓ removed")


def _recordings_cli(args):
    """`bento recordings` — browser tasks done once and kept (agentos/recordings.py). Listing,
    showing and removing read the account's own files, so they work with the server down. A
    replay needs the server, because the browser is its: `run` asks it and waits."""
    import json as _json
    import urllib.error
    import urllib.request
    from pathlib import Path
    from . import recordings as recs
    cfg, store = _open_store(getattr(args, "user", ""))
    home = Path(store.path).parent
    act, name = args.action, " ".join(args.name or []).strip()
    rows = recs.all_(home)
    if act == "list":
        if not rows:
            print("  No recordings yet. In the Web window press Record, do the task, then Stop and keep.")
            print("  Your agent can also keep what it just did in the browser (it offers after the turn).")
            return
        for r in rows:
            sm = recs.summary(r)
            last = sm["last"]
            ran = (f"last run {'worked' if last.get('ok') else 'stopped'} in {int(last.get('ms') or 0)} ms"
                   if last else "not run yet")
            print(f"  {sm['name']}")
            print(f"      {sm['count']} steps" + (f" on {', '.join(sm['sites'][:3])}" if sm["sites"] else "")
                  + f" · {ran}" + (f" · needs {', '.join(sm['values'])}" if sm["values"] else "")
                  + (" · posts or sends" if sm["commits"] else ""))
        print("\n  bento recordings show NAME   ·   bento recordings run NAME [--value name=text]")
        return
    if act == "plan":
        # the AI proposes steps from your words; nothing is added here. Work steps are added with
        # `bento recordings step`, and a part in a web page is handed to your agent in a chat
        # (it works in the shared browser and adds its steps on a card).
        want = (getattr(args, "want", "") or "").strip()
        rec = recs.get(home, name) if name else None
        if not rec or not want:
            raise SystemExit("✗ bento recordings plan NAME --want \"what it should do\"")
        import asyncio
        from . import executors as ex, knowledge as kn
        agents = [str(a.get("name")) for a in store.list_subagents() if a.get("name")]
        apps = [str(a.get("name")) for a in store.list_apps() if a.get("name")]
        text, who, why = asyncio.run(ex.ask_brain(cfg, "You plan flows. Answer with JSON only.",
                                                  recs.plan_prompt(rec, want, agents, apps), timeout=180))
        if not text:
            raise SystemExit("✗ " + (why or "no AI answered"))
        items, dropped = recs.read_plan(kn._parse_json(text), agents, apps)
        if not items:
            raise SystemExit("✗ the AI proposed no steps I could use" + (f": {'; '.join(dropped[:3])}" if dropped else ""))
        print(f"  Proposed by {who} for “{rec['name']}”. Nothing is added until you add it.\n")
        for i, it in enumerate(items, 1):
            print(f"  {i}. {it['words']}")
        n = len(rec.get("steps") or [])
        if any(it["kind"] == "browse" for it in items):
            print("\n  A part in a web page is done by your agent. Say this to it in a chat (bento tui):")
            for it in items:
                if it["kind"] == "browse":
                    print("\n    " + recs.browse_task(rec, it["what"], n).replace("\n", "\n    "))
        if any(it["kind"] != "browse" for it in items):
            print("\n  Add a step with: bento recordings step NAME --code … | --ask AGENT --task … | --app APP --input … | --send telegram --text …")
        if dropped:
            print("\n  Left out: " + "; ".join(dropped[:5]))
        return
    if act == "new":
        # a flow made here, not in the browser: steps follow with `step`, and browser steps
        # are recorded into it from the Web window (Record browser steps here)
        if not name:
            raise SystemExit("✗ give it a name: bento recordings new NAME")
        got, _dropped, why = recs.save(home, {"name": name, "steps": [], "by": "you"}, empty_ok=True)
        if not got:
            raise SystemExit("✗ " + why)
        from . import users as usersmod
        store.audit_add(uid=usersmod.current() or "", principal_kind="user", principal_id="", surface="cli",
                        action="recording.save", resource=f"recording:{got['id']}", effect="allow",
                        rule="person", reason=f"made the flow “{got['name']}”", outcome="ok")
        print(f"✓ made the flow {got['name']!r}, with no steps yet")
        print(f"  bento recordings step {got['name']!r} --code … | --ask AGENT --task … | --app APP | --send telegram --text …")
        return
    if act in ("step", "unstep"):
        rec = recs.get(home, name) if name else None
        if not rec:
            raise SystemExit("✗ which recording? bento recordings step NAME --code … | --ask AGENT --task … | "
                             "--app APP [--service S] [--input …] | --send telegram --text …")
        if act == "unstep":
            new, why = recs.remove_step(rec, args.at - 1)
            verb_words = "took out step " + str(args.at)
        else:
            if args.code:
                step = {"kind": "code", "code": args.code}
            elif args.ask:
                step = {"kind": "ask", "agent": args.ask, "task": args.task}
            elif args.app:
                step = {"kind": "app", "app": args.app, "service": args.service, "input": args.input}
            elif args.send:
                step = {"kind": "send", "to": args.send, "text": args.text}
            else:
                raise SystemExit("✗ say what the step does: --code, --ask, --app or --send")
            at = len(rec.get("steps") or []) if args.at < 1 else args.at - 1
            new, why = recs.insert_step(rec, at, step)
            verb_words = "added “" + (recs.step_words(new["steps"][at]) if new else "") + "”"
        if not new:
            raise SystemExit("✗ " + why)
        got, _dropped, why = recs.save(home, new, empty_ok=True)
        if not got:
            raise SystemExit("✗ " + why)
        from . import users as usersmod
        store.audit_add(uid=usersmod.current() or "", principal_kind="user", principal_id="", surface="cli",
                        action="recording.save", resource=f"recording:{got['id']}", effect="allow",
                        rule="person", reason=f"“{got['name']}”: {verb_words}", outcome="ok")
        print(f"✓ {got['name']}: {verb_words}")
        for i, w in enumerate(recs.summary(got)["steps"], 1):
            print(f"  {i}. {w}")
        print("  A mission that replays it needs saving again: its steps changed.")
        return
    rec = recs.get(home, name) if name else None
    if not rec:
        print(f"✗ There is no recording called {name!r}." if name else "  Which one? bento recordings list")
        raise SystemExit(1)
    if act == "show":
        print(recs.card_text(rec))
        need = recs.needs(rec)["values"]
        if need:
            print("Asked for each time: " + ", ".join(f"{k} (recorded with “{v}”)" for k, v in need.items()))
        return
    if act == "remove":
        if not args.yes and input(f"  Remove “{rec['name']}”? [y/N] ").strip().lower() not in ("y", "yes"):
            return
        recs.delete(home, rec["id"])
        store.audit_add(uid=getattr(args, "user", "") or "", principal_kind="user", principal_id="", surface="cli",
                        action="recording.delete", resource=f"recording:{rec['id']}", effect="allow",
                        rule="person", reason=f"removed “{rec['name']}” from the terminal", outcome="ok")
        print(f"✓ Removed “{rec['name']}”.")
        return
    # run
    values = dict(v.split("=", 1) for v in (args.value or []) if "=" in v)
    press = recs.commits(rec)
    if press and not rec.get("trusted") and not args.yes:
        print(f"  “{rec['name']}” presses {', '.join(press)}, which may post, send, pay or delete as you.")
        if input("  Replay it? [y/N] ").strip().lower() not in ("y", "yes"):
            return
    import os
    base = f"http://127.0.0.1:{int(os.environ.get('AGENTOS_PORT') or cfg.get('port') or 8321)}"
    req = urllib.request.Request(f"{base}/api/recordings/{rec['id']}/run", method="POST",
                                 data=_json.dumps({"values": values, "confirm": True, "wait": True}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            out = _json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            why = _json.loads(e.read() or b"{}").get("error") or str(e)
        except ValueError:
            why = str(e)
        if e.code == 401:
            why = "this machine has accounts, so replay it from the Web window or ask your agent to"
        print(f"✗ {why}")
        raise SystemExit(1)
    except OSError:
        print("✗ Bento isn't running here. A replay needs it: the browser is the server's. Start it with `bento serve`.")
        raise SystemExit(1)
    print(("✓ " if out.get("ok") else "✗ ") + (out.get("words") or "it ended"))
    if not out.get("ok"):
        raise SystemExit(1)


def _home_cli(args):
    """`bento home` and `bento next`: what waits, what is being made, what is ready and the next thing
    with its plan (agentos/home.py, nextup.py). Reads the same rows as the desktop, server or not."""
    from . import executors as ex, goals as gm, home as hm, nextup, onboarding as onb, works
    cfg, store = _open_store(getattr(args, "user", ""))
    uid = getattr(args, "user", "") or ""
    news = works.news(store, uid)
    extra = {"brain": ex.has_brain(cfg), "phone": bool(onb._live_channels(cfg))}
    if args.cmd == "home":
        due = []
        with contextlib.suppress(Exception):
            due = gm.due_now(store, cfg)
        print(hm.words(hm.view(cfg, store, uid, [], True, extra), due))
        return
    rows = nextup.candidates(cfg, store, news, True, extra)
    if args.action in ("later", "never"):
        if not rows:
            print("Nothing is next, so there is nothing to put away.")
            return
        nextup.put_away(Path(store.path).parent, rows[0]["key"], never=args.action == "never")
        print(f"✓ {rows[0]['title']}: " + ("not suggested again." if args.action == "never" else "put away for a few days."))
        return
    print(nextup.words(rows))
    if rows and rows[0]["ask"]:
        print(f"\n  Start it: bento ask \"{rows[0]['ask']}\"")


def _goals_cli(args):
    """`bento goals`: what you want to reach, the plan, and today's step (agentos/goals.py). It reads
    and writes the same rows as the Goals app, so it works with the server down. Only `plan` needs
    a brain: it asks the one this machine runs on."""
    import asyncio

    from . import goals as gm
    cfg, store = _open_store(getattr(args, "user", ""))
    act, rest = args.action, list(args.rest or [])
    uid = getattr(args, "user", "") or ""

    def fail(msg):
        print(f"✗ {msg}")
        raise SystemExit(1)

    def goal(ref):
        g = gm.find(store, ref)
        return g or fail(f"no goal called {ref!r} (bento goals lists them)" if ref else "which goal? bento goals lists them")

    def show(g):
        import time

        from . import goalhas, goalwork, outputs
        v = gm.view(store, gm.get(store, g["id"]), cfg, full=True)
        v["has"] = goalhas.view(cfg, store, g, outputs.roots(cfg), v.get("belongs"))
        v["people"] = goalhas.people(cfg, store, goalwork.mission(store, g["id"]), time.time(), str(cfg.get("agent_name") or "Bento"))
        print(gm.text(v))

    def line(v):
        n = v["next"]
        print(f"  {v['title']}  [{v['standing']['words']}]" + (f"  {v['progress_words']}" if v["progress_words"] else "")
              + (f"  {v['left']}" if v["left"] else ""))
        if n:
            print(f"      {'Bento' if n['kind'] == 'work' else 'next'}: {n['title']}" + (f" ({n['when']})" if n["when"] else ""))
        with contextlib.suppress(Exception):                 # the services it names: a terminal can say set up or not, never connected
            from . import goaluses
            g_ = gm.get(store, v["id"])
            use = goaluses.words(goaluses.of(cfg, store, g_, None)) if g_ and g_["state"] == "active" else ""
            if use:
                print("    " + use.replace("\n", "\n    "))
        now = v.get("now") or {}
        if act == "today" and (now.get("help") or now.get("kind") in ("fit", "mission")):    # what Bento got ready for it
            from . import goalguide
            print("      " + goalguide.words(now).replace("\n", "\n      "))
            if (now.get("help") or {}).get("choose"):
                print(f"      Take one:  bento goals pick \"{v['title']}\" 1")
        for q in v["questions"]:
            print(f"      ? {q['title']}   bento goals answer \"{v['title']}\" \"...\"")

    def due():
        from datetime import date, timedelta
        d = args.day.strip().lower()
        return "" if not d else (date.today() + timedelta(days=1)).isoformat() if d == "tomorrow" \
            else date.today().isoformat() if d == "today" else gm.clean_day(d) or fail(f"{args.day!r} isn't a date like 2027-03-14")

    if act in ("think", "say", "redirect", "wake", "rethink", "yes", "no"):      # its thinking: the same verbs `bento mission` has
        g = goal(rest[0] if rest else "") if act not in ("yes", "no") else None
        from . import goalwork
        if g and not goalwork.mission(store, g["id"]):
            fail(f"Bento doesn't work on that one by itself yet:  bento goals start {g['id']}")
        told = {"action": "look" if act == "think" else act, "rest": [g["id"], *rest[1:]] if g else rest, "user": uid, "yes": args.yes, "now": False, "limit": None, "service": None, "lines": 12, "why": False}
        if act == "think" and len(rest) < 2:
            told["rest"].append("thinking")
        return _mission_cli(argparse.Namespace(**told))
    try:
        if act in ("list", "today"):
            rows = gm.due_now(store, cfg) if act == "today" else [gm.view(store, g, cfg) for g in gm.listing(store)]
            if not rows:
                print("  Nothing is due today." if act == "today" else
                      "  No goals yet. Say one:  bento goals plan \"I want to run a half marathon in March\"")
            for v in rows:
                line(v)
            return
        if act == "box":                                    # the Goals scene, in words; with a goal and a thing, what stands for it
            from . import goalbox, home as homemod
            if rest:
                try:
                    if len(rest) < 2:
                        fail("say the goal, then one of: " + ", ".join(goalbox.THINGS))
                    goalbox.pick(store, "goal:" + goal(" ".join(rest[:-1]))["id"], rest[-1])
                except goalbox.BoxError as e:
                    fail(str(e))
            print(goalbox.words(goalbox.view(store, cfg, homemod.waiting(store, [], cfg))))
            return
        if act == "plan":
            from . import executors as execmod
            from . import goalguide as gg
            said = " ".join(rest).strip() or fail("say what you want to reach")

            def ask(system, prompt, t):
                got, _w, no = asyncio.run(execmod.ask_brain(cfg, system, prompt, timeout=t))
                return "" if no else got
            answers, way = [], ""
            if not args.yes:                                 # the same three steps as the app: what only you know, the ways, the plan
                print("  Reading it…")
                c = gg.read_clear(ask(gg.CLEAR_SYSTEM, gg.clear_prompt(said, "", due(), cfg=cfg), 90)) or {"ask": [], "open": False}
                for q in c["ask"]:
                    print(f"\n  {q['q']}" + (f"\n    {q['why']}" if q.get("why") else ""))
                    for i, o in enumerate(q["choices"]):
                        print(f"    {i + 1}. {o}" + ("   <- Bento would say this" if i == q["pick"] else ""))
                    if q.get("because"):
                        print(f"    {q['because']}")
                    a = input("  A number, your own words, or Enter to leave it to Bento: ").strip()
                    answers.append({"q": q["q"], "a": q["choices"][int(a) - 1] if a.isdigit() and 0 < int(a) <= len(q["choices"]) else a})
                w = c["open"] and gg.read_ways(ask(gg.CLEAR_SYSTEM, gg.ways_prompt(said, "", due(), answers, cfg=cfg), 150))
                if w:
                    print("\n  Ways to get there." + (f" {w['honest']}" if w["honest"] else ""))
                    for i, x in enumerate(w["ways"]):
                        print(f"\n    {i + 1}. {x['title']}" + ("   <- Bento would take this one" if i == w["pick"] else "") + f"\n       {x['how']}"
                              + "".join(f"\n       {k}: {x[f]}" for k, f in (("It needs", "needs"), ("It could bring", "could"), ("What can go wrong", "risk")) if x[f]))
                    a = input("\n  Which one? Enter takes Bento's: ").strip()
                    x = w["ways"][int(a) - 1 if a.isdigit() and 0 < int(a) <= len(w["ways"]) else w["pick"]]
                    way = f"{x['title']}. {x['how']}"
            print("  Working out a plan…")
            reply, _who, why = asyncio.run(execmod.ask_brain(cfg, gm.DRAFT_SYSTEM, gm.draft_prompt(cfg, store, said, "", due(), answers=answers, way=way), timeout=150))
            d = None if why else gm.read_draft(reply)
            if d is None:
                fail(f"no plan came back: {why or 'the answer could not be read'}. bento goals add keeps it without one")
            d = gm.preview(cfg, store, d)
            print(f"\n  {d['title']}" + (f"\n  {d['target']}" if d["target"] else "") + (f"\n  by {d['due']}" if d["due"] else "")
                  + (f"\n  {d['company_name']} works on it" if d["company_name"] else ""))
            for s in d["plan"]:
                print(f"    {'?' if s['kind'] == 'question' else '○'} {s['due'] or '          '}  {s['title']}"
                      + (f"  ({s['owner_words']})" if s["owner_words"] else "  (checkpoint)" if s["kind"] == "checkpoint" else ""))
            if not args.yes and input("\n  Keep it? [y/N] ").strip().lower() not in ("y", "yes"):
                print("  Not kept.")
                return
            g = gm.create(cfg, store, d["title"], target=d["target"], due=d["due"], start=d["start"], why=d["why"], plan=d["plan"],
                          company=d["company"], unit=d["unit"], from_n=d["from_n"], to_n=d["to_n"])["goal"]
            gm.hello(store, g["id"])
            gm.ledger(store, uid, "goal.write", g, "kept a goal", surface="tui")
            print("✓ Kept. Its next step comes to you on the day.")
            return
        if act == "add":
            g = gm.create(cfg, store, " ".join(rest) or fail("what do you want to reach?"), target=args.target, due=due(),
                          company="none", plan=[{"title": t.rpartition("@")[0] or t, "due": t.rpartition("@")[2] if "@" in t else ""}
                                                for t in args.step or []])["goal"]
            gm.hello(store, g["id"])
            gm.ledger(store, uid, "goal.write", g, "kept a goal", surface="tui")
            print("✓ Kept.")
            return show(g)
        g = goal(rest[0] if rest else "")
        if act == "show":
            return show(g)
        if act == "step":
            made, dropped = gm.add_steps(cfg, store, g["id"], [{"title": " ".join(rest[1:]), "due": due()}])
            print("✓ Added." if made else "✗ " + ("; ".join(dropped) or "that step is already in the plan"))
        elif act == "now":                                    # one of Bento's steps, without waiting for its day or for another one
            s = gm.find_step(store, g["id"], " ".join(rest[1:])) or fail("no step like that (bento goals show lists them)")
            gm.set_step(store, s["id"], "now")
            print(f"✓ {s['title']}: Bento starts it within a minute, while it is running.")
        elif act in ("done", "skip", "move", "reopen"):
            s = gm.find_step(store, g["id"], " ".join(rest[1:])) or fail("no step like that (bento goals show lists them)")
            r = gm.set_step(store, s["id"], act, note=args.note, due=due())
            print(f"✓ {'Done' if act == 'done' else 'Moved' if act == 'move' else 'Dropped' if act == 'skip' else 'Open again'}: {s['title']}")
            n = gm.next_up(gm.steps(store, r["goal"]["id"]))
            if n:
                print(f"  Next: {n['title']}" + (f" ({gm.when_words(n)})" if gm.when_words(n) else ""))
        elif act == "change":                                # its finish or its day; Bento works out what that means for its missions
            f = {**({"target": args.target} if args.target else {}), **({"due": due()} if args.day else {}), **({"to_n": rest[1]} if len(rest) > 1 else {})} or fail("say --target, --day, or the new number")
            gm.edit(cfg, store, g["id"], f)
            from . import goalwork
            p = goalwork.mission(store, g["id"])
            print("✓ Changed." + (" Bento works out what that means for its missions, and asks you before one stops or changes:  bento goals show " + g["id"] if p and p["turn_said"] else ""))
        elif act == "aim":                                   # a smaller goal: add one, or done, now or drop with a word of it
            from . import goalaims
            what, words = (rest[1], " ".join(rest[2:])) if len(rest) > 2 and rest[1] in ("done", "now", "drop") else ("add", " ".join(rest[1:]))
            if what == "add":
                goalaims.change(store, g["id"], {"add": words, "due": due(), "done_when": args.target})
            else:
                a = next((x for x in goalaims.listing(store, g["id"]) if words.lower() in x["title"].lower()), None) or fail("no smaller goal like that (bento goals show lists them)")
                goalaims.change(store, g["id"], {"id": a["id"], what: True})
            print("✓ " + "; ".join(f"{'done: ' if x['state'] == 'done' else 'now: ' if x['state'] == 'now' else ''}{x['title']}" for x in goalaims.listing(store, g["id"])))
        elif act == "answer":
            q = next((s for s in gm.steps(store, g["id"]) if s["kind"] in ("question", "checkpoint") and s["state"] == "todo"), None) or fail("nothing is being asked about this goal")
            gm.set_step(store, q["id"], "answer", note=" ".join(rest[1:]))
            print(f"✓ Answered: {q['title']}")
        elif act == "pick":                                  # one of what Bento offers for the step now
            from . import goalguide as gg
            now = gg.focus(store, g)
            c = (now.get("help") or {}).get("choose") or fail("there is nothing to choose for this goal now")
            n = rest[1] if len(rest) > 1 else str(c["pick"] + 1)
            took = c["options"][int(n) - 1]["title"] if n.isdigit() and 0 < int(n) <= len(c["options"]) else " ".join(rest[1:])
            gg.chose(store, g["id"], now["step"]["id"], took)
            print(f"✓ {took}. Bento gets the rest ready with it, at the server's next minute.")
        elif act == "progress":
            n = rest[1] if len(rest) > 1 else fail("what number is it at now?")
            print("✓ " + (gm.progress_words(gm.set_progress(store, g["id"], n, args.note)) or f"Noted: {n}"))
        elif act == "start":                             # Bento works on it by itself, from this plan
            from . import goalwork, pursuit
            goalwork.may_start(store, g["id"])
            print("  " + pursuit.summary(goalwork.from_goal(cfg, store, g)).replace("\n", "\n  "))
            if not args.yes and input("\n  Start it? [y/N] ").strip().lower() not in ("y", "yes"):
                print("  Not started.")
                return
            p = goalwork.start(cfg, store, g["id"])
            print("✓ Started. It studies first, at the server's next minute.  bento mission show " + p["flow"])
        elif act == "tie":
            from . import goalwork, pursuit
            u = pursuit.get(store, " ".join(rest[1:])) if len(rest) > 1 else goalwork.untied(store, g)
            p = goalwork.tie(cfg, store, (u or fail("which mission? bento mission lists them"))["id"], g["id"])
            print(f"✓ “{p['title']}” works from this goal's plan now.")
        elif act == "all-in":                                # don't stop, don't ask, get it done; `off` puts it back
            from . import goalwork, pursuitallin
            p = goalwork.mission(store, g["id"]) or fail("Bento isn't working on that goal by itself yet: bento goals start " + g["id"])
            if rest[1:] == ["off"]:
                pursuitallin.turn_off(cfg, store, p["id"])
                print("✓ Off. Its limits are back, and it asks you again.")
                return
            print("  " + pursuitallin.WORDS)
            if not args.yes and input("  Go all in? [y/N] ").strip().lower() not in ("y", "yes"):
                return
            gap, own = pursuitallin.view(cfg, store, p, time.time())["gap"], False
            if gap and not args.yes:                         # a yes of its own, and --yes never gives it
                print("  " + gap)
                own = input("  Let its code run with your own access? [y/N] ").strip().lower() in ("y", "yes")
            pursuitallin.turn_on(cfg, store, p["id"], via="the terminal", open_=own)
            print("✓ All in. It works until this is done, from the server's next minute.")
        elif act in ("pause", "reached", "drop", "carry-on"):
            gm.edit(cfg, store, g["id"], {"state": {"pause": "paused", "drop": "dropped", "carry-on": "active"}.get(act, act)})
            print("✓ " + gm.view(store, gm.get(store, g["id"]), cfg)["standing"]["words"])
        elif act == "delete":
            if not args.yes and input(f"  Delete {g['title']!r} and its plan? [y/N] ").strip().lower() not in ("y", "yes"):
                return
            gm.remove(store, g["id"])
            print("✓ Deleted. Its chat stays in Chat.")
        gm.file_due(store)
        gm.ledger(store, uid, "goal.write", g, act, surface="tui")
    except ValueError as e:                              # a goal's or a mission's own sentence
        fail(e)


def _goal_title(store, gid):
    from . import goals as gm
    return (gm.get(store, gid) or {}).get("title") or "a goal that is gone"


def _pursuit_of(store, rest):
    """What Bento does for a goal, by the goal's id or its name."""
    from . import goals as gm, goalwork
    said = str(rest[0] if rest else "").strip().strip("#").lower()
    g = (gm.get(store, said) or next((x for x in gm.listing(store) if said in x["title"].lower()), None)) if said else None
    return goalwork.mission(store, g["id"]) if g else None


def _mission_cli(args):
    """`bento mission`: the missions that work on a goal by themselves (agentos/pursuit.py). It reads
    and writes the same rows as the Missions app, so it works with the server down; the thinking and
    the steps happen in the server, at its next minute."""
    import asyncio
    import time

    from . import pursuit as pm, pursuitsteer as steer
    cfg, store = _open_store(getattr(args, "user", ""))
    act, rest = args.action, list(args.rest or [])

    def fail(msg):
        print(f"✗ {msg}")
        raise SystemExit(1)

    def note(p, words):
        store.audit_add(uid=getattr(args, "user", "") or "", principal_kind="user", surface="tui", action="flow.write",
                        resource=f"flow:{p['flow']}", effect="allow", rule="person", reason=words[:300], outcome="ok")

    def limits():
        out = {}
        for x in args.limit or []:
            k, _, v = x.partition("=")
            k = {"minutes": "gap_min", "looks": "looks_day", "tokens": "tokens_day", "sends": "sends_day", "setup": "setup_day"}.get(k, k)
            if k == "setup_day":                             # whether setting up counts towards the first day's AI: yes or no
                v = {"yes": "1", "no": "0", "counts": "1", "apart": "0"}.get(v.lower(), v)
            if k in pm.UNLIMITED and v.lower() in ("none", "off", "no"):      # theirs to take off: no daily limit
                out[k] = 0
                continue
            if k not in pm.LIMITS or not v.replace(",", "").replace("_", "").isdigit():
                fail(f"{x!r}: write it as looks=24, sends=2, minutes=5, tokens=2000000 or setup=no. tokens=none and looks=none take that daily limit off.")
            out[k] = int(v.replace(",", "").replace("_", ""))
        return out

    try:
        from . import goalmission as gmi
        if act == "list":
            rows = [pm.view(store, p, cfg) for p in pm.listing(store)]
            out = gmi.every(store, time.time())
            joined = {j["flow"]: j for j in gmi.joins(store)}
            if out:
                print("  FOR YOUR GOALS")
                for m in out:
                    print(f"  {m['id']}  {m['title']}  [{m['standing']['words']}]" + (f"\n              {m['line']}" if m["line"] else "") + f"\n              for {m['goal']['title']}")
            own = [f for f in store.list_flows() if not pm.by_flow(store, f["name"]) and not f["name"].endswith("-desk")]
            if own:
                print("  ON THEIR OWN" + "   (bento job shows them in full)")
                for f in own:
                    g = joined.get(f["name"])
                    print(f"  {f['name']}  [{'on' if f.get('enabled') else 'off'}]" + (f"  feeds {_goal_title(store, g['goal_id'])}" if g else ""))
            print("  GOALS BENTO WORKS ON" if rows else "  Bento works on no goal by itself yet. Start one:  bento mission start \"Grow my evening class to 300 students\"")
            for v in rows:
                print(f"  {v['title']}  [{v['state'] if v['state'] != 'active' else v['say']}]")
                now = v["doing"] or {}
                print(f"      {now.get('title') or ''}" + (f"  {now['sub']}" if now.get("sub") else ""))
                for a in v["waiting"]:
                    print(f"      ? {a['title']}   bento mission yes {a['id']}")
            return
        if act == "start":
            from . import executors as execmod
            said = " ".join(rest).strip() or fail("say what you want to reach")
            print("  Working out how to count it…")
            who = "\n".join(f"- {s['name']}" for s in store.list_subagents())
            reply, _w, why = asyncio.run(execmod.ask_brain(cfg, pm.DRAFT_SYSTEM, pm.draft_prompt(said, time.time(), who, pm.services(cfg)), timeout=150))
            d = (None if why else pm.read_draft(reply)) or pm.from_words(said)
            d.update({k: v for k, v in (("target", args.target), ("measure", args.measure), ("due", args.day), ("company", args.company)) if v})
            d["limits"] = {**(d.get("limits") or {}), **limits()}
            if args.service is not None:
                d.update(services=args.service, connected=[])
            o = pm.offer(cfg, store, d, time.time())
            d.update(services=o["services"], connected=o["connected"])
            print("\n  " + pm.summary(o).replace("\n", "\n  "))
            print("\n  Without asking it may:\n" + "\n".join("    - " + x for x in o["may"]))
            if not args.yes and input("\n  Start it? [y/N] ").strip().lower() not in ("y", "yes"):
                print("  Not started.")
                return
            p = pm.create(cfg, store, d)
            note(p, "started a mission that works by itself")
            print("✓ Started. It gets ready at the server's next minute.  bento mission show " + p["flow"])
            return
        if act in ("yes", "no", "answer"):
            a = pm.ask_get(store, rest[0] if rest else "") or fail("which question? bento mission lists them, each with its id")
            r = pm.answer(store, a["id"], None if act == "answer" else act == "yes", " ".join(rest[1:]))
            note(pm.get(store, a["pid"]), f"answered: {a['title']}")
            print("✓ " + ("It is done at the server's next minute." if (r or {}).get("state") == "approved" else "Noted."))
            return
        if act == "allow":                                          # yes to the one that waits, and to ones like it inside these amounts
            from . import pursuitallow as pa
            a = pm.ask_get(store, rest[0] if rest else "") or fail("which step? bento mission show lists what waits, each with its id")
            sug = pa.suggest(a["tool"], a["args"], a["risk"])
            names = [f["name"] for f in sug["fields"]]
            pick = lambda v, was: [x for x in v.split(",") if x] if v is not None else was          # noqa: E731
            for n in (pick(args.amount, []) + pick(args.change, [])):
                if n not in names:
                    fail(f"{n!r} isn't a part of it. Its parts: {', '.join(names)}")
            print(f"  {a['title']}")
            for f in sug["fields"]:
                how = "the amount" if f["name"] in pick(args.amount, sug["amount"]) else "may change" if f["name"] in pick(args.change, sug["change"]) else "stays the same"
                print(f"    {f['name']:<22} {str(f['value'])[:50]:<52} {how}")
            spec = {"amount": pick(args.amount, sug["amount"]), "change": pick(args.change, sug["change"]), "each": args.each, "day": args.per_day, "total": args.total,
                    "times": args.times, "unit": args.unit}
            if not args.yes and input("  Yes to this one, and to ones like it inside those amounts? [y/N] ").strip().lower() not in ("y", "yes"):
                return
            got = pa.make(store, a["id"], spec)
            pm.answer(store, a["id"], True)
            note(pm.get(store, a["pid"]), "allowed without asking: " + pa.words(got))
            print("✓ " + pa.words(got) + ".")
            return
        if act in ("join", "leave"):                                # one of your own feeds a goal, or no longer
            flow = rest[0] if rest else fail(f"which mission? bento mission {act} NAME" + (" GOAL" if act == "join" else ""))
            if act == "leave":
                print("✓ It runs on its own again." if gmi.leave(store, flow) else "  It wasn't feeding a goal.")
                return
            from . import goals as gm
            said = " ".join(rest[1:]).lower()
            g = gm.get(store, said) or next((x for x in gm.listing(store) if said and said in x["title"].lower()), None) or fail("which goal? bento goals lists them")
            gmi.join(store, flow, g["id"])
            print(f"✓ What it brings back goes to “{g['title']}” from its next run.")
            return
        one = gmi.find(store, rest[0]) if rest and act in ("show", "stop", "tell") else None
        if one:                                                     # one mission of a goal, by the id the list shows
            if act == "stop":
                gmi.stop(store, one["id"], time.time())
                note(pm.get(store, one["pid"]), "stopped: " + one["title"])
                print("✓ Stopped. Its goal decides what to do instead.")
            elif act == "tell":
                gmi.tell(store, one["id"], " ".join(rest[1:]) or fail("tell it what?"), time.time())
                print("✓ Its goal hears that at the server's next minute.")
            else:
                print("  " + gmi.text(gmi.view(cfg, store, one["id"])).replace("\n", "\n  "))
            return
        if act in ("stop", "tell"):
            fail("which one? bento mission lists what is out, each with its id")
        p = pm.get(store, rest[0] if rest else "") or _pursuit_of(store, rest) or fail(f"no mission called {rest[0]!r} (bento mission lists them)" if rest else "which mission? bento mission lists them")
        if act == "show":
            v = pm.view(store, p, cfg, full=True)
            print("  " + pm.text(v).replace("\n", "\n  "))
            if v["live"]:
                print("  This minute:")
                for x in v["live"]:
                    print(f"    {x['who']}: {x['what']}" + (f" ({x['detail']})" if x["detail"] else "") + (f" → {x['came']}" if x["came"] else " …" if x["going"] else ""))
            for x in v["log"][:args.lines]:
                print(f"    {x['when']:<16} {x['text']}" + (f" ({x['times']} times running)" if x.get("times") else "") + (f"\n{'':21}because {x['why']}" if x.get("why") and args.why else "")
                      + (f"\n{'':21}expected {x['expect']}" if x.get("expect") and args.why else ""))
            pm.seen(store, p["id"])
            return
        words, now = " ".join(rest[1:]).strip(), time.time()
        if act == "room":                                           # the room it is worked in, told in words (workroom.py)
            from . import workroom
            if len(rest) > 1:                                       # which world it stands in: a screen draws it, this only says so
                try:
                    workroom.set_look(store, cfg, "mission", p["id"], "" if rest[1] == "auto" else rest[1])
                except ValueError as e:
                    fail(f"{e} ({', '.join(workroom.WORLDS)}, or auto)")
            print("  Stands in: " + workroom.WORLDS[workroom.read(store, cfg, "mission", p["id"])["look"]])
            print("  " + workroom.text(store, cfg, "mission", p["id"]).replace("\n", "\n  "))
            return
        if act == "look":                                           # one part of its mind (pursuitmind.py)
            from . import pursuitmind as mind
            which = rest[1] if len(rest) > 1 else "now"
            if which not in mind.PARTS:
                fail("which part? " + ", ".join(f"{k} ({v})" for k, v in mind.PARTS.items()))
            print("  " + mind.part(cfg, store, p, which, now).replace("\n", "\n  "))
            return
        if act == "ask":                                            # answered from its record by the AI, with nothing in its hands
            from . import executors as execmod
            from . import pursuitmind as mind
            q = words or fail("ask what?  bento mission ask " + p["flow"] + " \"why did you stop buying?\"")
            text, _w, why = asyncio.run(execmod.ask_brain(cfg, mind.ANSWER, mind.answer_prompt(cfg, store, p, q, now), timeout=150))
            if why or not text.strip():
                fail(why or "it gave no answer")
            mind.talked(store, p["id"], q, text, now)
            print("  " + text.strip().replace("\n", "\n  "))
            return
        if act in ("free", "ask-each"):                             # its calculations: one yes for the mission, or a question each time
            from . import pursuitfree
            gap = pursuitfree.gap(cfg)
            if act == "ask-each":
                pursuitfree.off(store, p["flow"])
            else:
                print("  " + pursuitfree.covers(not gap))
                if not args.yes and input("  Say yes to that? [y/N] ").strip().lower() not in ("y", "yes"):
                    return
                pursuitfree.on(store, p["flow"], bool(gap), "the terminal")
            note(p, "works without asking, inside its limits" if act == "free" else "asks before each calculation")
            print("✓ " + ("It works inside its limits without asking." if act == "free" else "It asks you before each calculation."))
            return

        def belief():
            """The numbered belief, as `show` lists them."""
            held = pm.beliefs(store, p["id"])
            i = int(rest[1]) if len(rest) > 1 and rest[1].isdigit() else 0
            return held[i - 1]["id"] if 1 <= i <= len(held) else fail("which one? bento mission show numbers what it believes")
        if act == "say":
            pm.say(store, p["id"], words or fail("say what?"))
        elif act == "redirect":
            steer.redirect(store, p["id"], words, now)
            note(p, act)
            print("✓ It says back what it understood at the server's next minute. Nothing changes until you say yes:  bento mission show " + p["flow"])
            return
        elif act == "back":
            steer.back(store, p["id"], rest[1] if len(rest) > 1 else fail("which way? bento mission show numbers them"), now)
            a = steer.pending(store, p["id"])
            note(p, act)
            print(f"  {a['title']}\n  " + a["body"].replace("\n", "\n  ") + f"\n  bento mission yes {a['id']}")
            return
        elif act == "next":
            steer.set_next(store, p["id"], words, now, at_once=bool(args.now))
        elif act == "skip":
            steer.skip(store, p["id"], now)
        elif act == "knows":
            steer.add_belief(store, p["id"], words, now)
        elif act in ("right", "wrong"):
            steer.mark(store, p["id"], belief(), act, now)
        elif act == "reword":
            steer.reword(store, p["id"], belief(), " ".join(rest[2:]), now)
        elif act == "forget":
            steer.forget(store, p["id"], belief(), now)
        elif act == "confirms":
            steer.set_confirms(store, p["id"], words, now)
            print("✓ It asks you: " + steer.CONFIRMS[words].lower() + ".")
            note(p, act)
            return
        elif act in ("paper", "real", "disallow", "stop-at"):
            from . import pursuitallow as pa, pursuitwatch as pw
            if act == "disallow":
                pa.off(store, p["id"], rest[1] if len(rest) > 1 else "") or fail("which one? bento mission show lists what it may do, each with its id")
            elif act == "stop-at":
                ch = pw.choices(store, p["id"], now)
                if len(rest) < 3 and rest[1:] != ["none"]:
                    for i, c in enumerate(ch, 1):
                        print(f"  {i}. {c['words']} = {pm.num_words(c['n'])}  (read {c['ago']})")
                    print(f"  bento mission stop-at {p['flow']} 1 80" if ch else "  It hasn't read a number from a connected service yet.")
                    return
                c = ch[int(rest[1]) - 1] if rest[1].isdigit() and 0 < int(rest[1]) <= len(ch) else {"read": "", "path": ""}
                pa.set_floor(store, p["id"], c["read"], c["path"], rest[2] if len(rest) > 2 else None, now)
            else:
                if act == "real" and not args.yes and input("  Orders will use real money, each one asked first. Go on? [y/N] ").strip().lower() not in ("y", "yes"):
                    return
                pa.set_paper(store, p["id"], act == "paper", now)
        elif act == "limits":
            got = {**({"limits": limits()} if args.limit else {}), **({"services": args.service} if args.service is not None else {})} \
                or fail("write them as --limit looks=24 --limit tokens=none, or --service NAME")
            if [k for k in got if k != "limits"]:
                pm.edit(cfg, store, p["id"], {k: v for k, v in got.items() if k != "limits"})
            if "limits" in got:                              # --all: every goal they have going; --new: the ones they start from now on
                did = pm.set_limits(cfg, store, got["limits"], p["id"], others=args.all_goals, new=args.new_goals)
                if did["new"]:
                    from . import config as cfgmod
                    cfgmod.save_config(cfg)
                print(f"  {did['words']}" + (f" For {len(did['changed'])} goals." if args.all_goals else "") + (" And for the goals you start from now on." if did["new"] else ""))
        elif act == "wake":
            pm.wake(store, p["id"], "You woke it", time.time())
        elif act == "rethink":                                      # read all of it again; on a finished one, what could come next
            from . import pursuitgrow
            pursuitgrow.ask_for(store, p["id"], now)
            note(p, act)
            print("✓ " + ("It goes over all of it again at the server's next minute." if p["state"] == "active" else "It looks back and offers what could come next, at the server's next minute."))
            return
        elif act == "delete":
            if not args.yes and input(f"  Delete {p['title']!r} and everything it learned? [y/N] ").strip().lower() not in ("y", "yes"):
                return
            pm.remove(store, p["id"])
            note(p, "deleted a mission that worked by itself")
            print("✓ Deleted.")
            return
        else:
            pm.set_state(store, p["id"], {"pause": "paused", "resume": "active", "end": "ended"}[act], "You ended it." if act == "end" else "")
        note(p, act)
        v = pm.view(store, pm.get(store, p["id"]), cfg)
        print("✓ " + (v["doing"] or {}).get("title", "Done") + ". " + ((v["doing"] or {}).get("sub") or ""))
    except pm.PursuitError as e:
        fail(e)


def _project_cli(args):
    """`bento project` — your projects (agentos/projects.py): something you want to make, with a
    team (a company of its own or one you have), its own knowledge, a git repository and the
    extensions its work uses. Everything here works with the server down."""
    import getpass
    from . import gitlink, projtemplates
    from . import company as companymod
    from . import projects as pm
    from . import config as cfgmod
    cfg, store = _open_store(getattr(args, "user", ""))
    act, rest = args.action, list(args.rest or [])

    def fail(msg):
        print(f"✗ {msg}")
        raise SystemExit(1)

    def save():
        if getattr(args, "user", ""):
            from . import users as _u
            _u.save_user_cfg(args.user, cfg)
        else:
            cfgmod.save_config(cfg)

    if act in ("list", ""):
        rows = pm.load_all()
        gh = pm.connections(cfg)["github"]
        print(f"  GitHub    {'connected as ' + gh['login'] if gh['connected'] else 'not connected (bento project github); projects stay on this computer'}")
        print()
        if not rows:
            print("  No projects yet. Make one:  bento project new NAME --kind saas")
            print("  Kinds: " + ", ".join(f"{t['id']} ({t['label']})" for t in projtemplates.catalogue()))
            return
        for p in rows:
            k = pm.kind_of(p)
            co = (p.get("company") or {}).get("name") or "-"
            print(f"  {p['name']:<20} {k['label']:<22} {co:<20} {p.get('repo') or 'this computer'}"
                  + ("   (stopped: " + p["broken"] + ")" if p.get("broken") else ""))
        return
    if act in ("kinds", "templates"):
        for t in projtemplates.catalogue():
            print(f"  {t['id']:<8} {t['label']}: {t['line']}")
            print(f"           team: " + "; ".join(f"{d['name']} ({', '.join(x['name'] for x in d['people'])})"
                                          for d in t["departments"]))
            if t["extensions"]:
                print(f"           extensions: {', '.join(e['name'] for e in t['extensions'])}")
        return
    if act == "github":
        how = rest[0] if rest else "status"
        if how == "status":
            s = gitlink.status(cfg)
            print(f"  {'Connected as ' + s['login'] + ' (' + s['how'] + ')' if s['connected'] else 'Not connected.'}")
            if not s["connected"]:
                if s["stopped"]:
                    print("  " + s["stopped"])
                if s["way"] == "code":
                    print("  bento project github signin   (type a short code on GitHub's page)")
                else:
                    print("  On the desktop: Projects, then Connect GitHub. It takes one press and nothing to copy.")
                print("  bento project github token    (or paste a fine-grained token from " + s["token_page"] + ")")
            elif s["pick"]:
                print("  Choose the repositories Bento may use: " + s["add_url"])
            for a in s["accounts"]:
                print(f"  {'All of ' if a['all'] else 'The repositories chosen of '}{a['login']}'s   change: {a['url']}")
            from . import gitkeep
            k = gitkeep.status(cfg)
            if k["on"]:
                import time as _t
                print(f"  Files and memory are kept in {k['repo']}" + (f", last saved {_t.strftime('%d %b %H:%M', _t.localtime(k['at']))}" if k["at"] else ""))
                if k["error"]:
                    print("  " + k["error"])
            return
        if how in ("keep", "save", "stop", "back"):
            from . import gitkeep
            try:
                if how == "keep":
                    st = gitkeep.choose(cfg, store, True, repo=rest[1] if len(rest) > 1 and "/" in rest[1] else "",
                                        new=rest[1] if len(rest) > 1 and "/" not in rest[1] else ("" if len(rest) > 1 or gitkeep.conf(cfg)["repo"] else "my-bento"))
                    save()
                    gitkeep.save(cfg, store, force=True)
                    print(f"\u2713 Your files and what Bento remembers are kept in {st['repo']} (private). Chats, passwords and settings never go.")
                elif how == "save":
                    r = gitkeep.save(cfg, store, force=True)
                    print(f"\u2713 Saved: {r['files']} files changed" + (", and what Bento remembers" if r["memory"] else ""))
                    for x in r["left_out"]:
                        print(f"  left out {x['file']}: {x['why']}")
                elif how == "stop":
                    gitkeep.choose(cfg, store, False)
                    save()
                    print("\u2713 Stopped. What is in the repository stays there.")
                else:
                    r = gitkeep.bring_back(cfg, store, rest[1] if len(rest) > 1 else "")
                    print(f"\u2713 Brought back {r['files']} files, {r['memories']} memories and {r['facts']} facts. {r['there']} files were here already and stay as they are.")
            except gitkeep.KeepError as e:
                fail(e)
            return
        if how == "off":
            gitlink.disconnect()
            print("✓ Disconnected. The token is gone from your vault; remove it on GitHub too if you made one.")
            return
        if how == "token":
            tok = getpass.getpass("  GitHub token (not shown): ")
            try:
                meta = gitlink.paste(tok)
            except gitlink.GitError as e:
                fail(e)
            print(f"✓ Connected as {meta['login']}. The token is in your vault.")
            return
        if how == "signin":
            try:
                st = gitlink.start(cfg)
            except gitlink.GitError as e:
                fail(e)
            print(f"  Open {st['verification_uri']} and type {st['user_code']}")
            import time as _t
            until = _t.time() + st["expires_in"]
            while _t.time() < until:
                _t.sleep(st["interval"])
                r = gitlink.poll()
                if r["state"] == "done":
                    print(f"✓ Connected as {r['login']}.")
                    return
                if r["state"] not in ("waiting",):
                    fail(r.get("words") or r["state"])
            fail("the code ran out")
        fail("bento project github [status|signin|token|off|keep [REPOSITORY]|save|stop|back [OWNER/REPOSITORY]]")
    if act == "versions":
        from . import projversions as pv
        import time as _t
        if not rest:
            fail("bento project versions NAME [keep|back ID|latest|send|github]")
        try:
            p, what = pm.need(rest[0]), rest[1] if len(rest) > 1 else ""
            if what == "keep":
                r = pv.save(cfg, store, p)
                print(f"\u2713 Kept {r['files']} changed files" if r else "Nothing changed since the last version.")
            elif what == "back":
                print("\u2713 " + pv.go_back(cfg, store, p, rest[2] if len(rest) > 2 else "")["words"])
            elif what == "latest":
                print(f"\u2713 {pv.latest(cfg, store, p)['changes']} changes came in from GitHub")
            elif what == "send":
                pv.save(cfg, store, p)
                ok, why = pv.send(cfg, pm.need(p["name"]))
                print("\u2713 On GitHub") if ok else fail(why)
            elif what == "github":
                print("\u2713 " + pv.to_github(cfg, store, p, rest[2] if len(rest) > 2 else "")["url"])
            else:
                v = pv.listing(cfg, p)
                for x in v["versions"]:
                    print(f"  {x['id'][:7]}  {_t.strftime('%d %b %H:%M', _t.localtime(x['at']))}  {(x['asked'] or x['title'])[:70]}" + (f"   {x['who']}" if x["who"] else ""))
                if v.get("waiting"):
                    print(f"  {v['waiting']} files changed since then")
        except (pm.ProjectError, gitlink.GitError) as e:
            fail(e)
        return
    if act == "new":
        if not rest:
            fail("bento project new NAME --kind " + "|".join(projtemplates.ORDER))
        team = {"mode": "new"}
        if args.company:
            hit = companymod.find(cfg, args.company)
            if not hit:
                fail(f"you have no company called {args.company}: " +
                     (", ".join(c["name"] for c in companymod.companies(cfg)) or "none yet"))
            team = {"mode": "existing", "company": hit["id"], "add_people": not args.nobody}
        spec = {"name": rest[0], "title": args.title or "", "kind": args.kind, "team": team,
                "brief": {"goal": args.goal or "", "audience": args.audience or ""},
                "github": "existing" if args.repo else ("none" if args.local else ""), "for_goal": args.for_goal,
                "repo": args.repo or "", "autonomy": "ask" if args.ask else "previews", "private": not args.public}
        if not spec["github"]:
            spec.pop("github")
        try:
            pl = pm.plan(cfg, spec, store)
        except (pm.ProjectError, gitlink.GitError) as e:
            fail(e)
        print(f"  {pl['title']} ({pl['label']}) will:")
        for st_ in pl["steps"]:
            print(f"   · {st_}")
        if not args.yes and input("  Go ahead? [y/N] ").strip().lower() not in ("y", "yes"):
            print("  Nothing was made.")
            return
        res = pm.create(cfg, store, spec, on_step=lambda w: print(f"  … {w}"), surface="cli")
        save()
        if not res["ok"]:
            fail(f"{res['error']}. What was made so far is kept: bento project show {pl['name']}")
        p = res["project"]
        print(f"✓ {p['name']} is ready: {pm.folder_of(cfg, p)}"
              + (f" and {gitlink.web_base()}/{p['repo']}" if p.get("repo") else ""))
        print(f"  Team: {', '.join(p['people']) or 'none'} ({(p.get('company') or {}).get('name') or ''})")
        if p.get("missions"):
            print(f"  Its missions are off. Turn them on in Missions, or: bento flow enable {p['missions'][0]}")
        return
    if not rest:
        fail(f"bento project {act} NAME")
    try:
        p = pm.need(rest[0])
    except pm.ProjectError as e:
        fail(e)
    if act == "show":
        v = pm.view(cfg, store, p)
        b = v.get("brief") or {}
        print(f"  {v['title']} ({v['name']}), {v['kind_label']}")
        if v.get("goal"):
            print(f"  Works for   {v['goal']['title']}  (your goal)")
        if b.get("goal"):
            print(f"  Goal        {b['goal']}")
        if b.get("audience"):
            print(f"  For         {b['audience']}")
        print(f"  Company     {(v.get('company') or {}).get('name') or '-'}"
              + ("  (made for this project)" if (v.get("company") or {}).get("made") else ""))
        print("  Team        " + (", ".join(f"{t['name']}" + (f" ({t['title']})" if t.get("title") else "")
                                            for t in v["team"]) or "-"))
        print(f"  Repository  {v['repo_url'] or 'on this computer only'}  (branch {v['branch']})")
        print(f"  Folder      {v['folder']}" + ("" if v["here"] else "  (not on this machine)"))
        kn = v.get("knowledge") or {}
        print(f"  Knowledge   {kn.get('memories', 0)} memories, {kn.get('facts', 0)} facts in its own space")
        for e in v["extensions"]:
            print(f"  Extension   {e['name']:<12} {'set up' + (' as ' + e['server'] if e.get('server') else '') if e['added'] else 'not set up: Settings, MCP servers'}")
        print(f"  Setting     {v['autonomy_words']}")
        for m in v["missions"]:
            print(f"  Mission     {m['title']:<28} {'on' if m['enabled'] else 'off'}  ({m['name']})")
        for t in v.get("schedules") or []:
            print(f"  Schedule    {t['title'][:60]}, {t['words']}{'' if t['enabled'] else ' (paused)'}")
        for a in v.get("apps") or []:
            print(f"  App         {a['name']}")
        if p.get("broken"):
            print(f"  Stopped     {p['broken']}")
        return
    if act == "link":
        what, ref = (rest[1] if len(rest) > 1 else ""), " ".join(rest[2:])
        if what not in ("goal", "app", "drop") or not ref:
            fail('bento project link NAME goal "THE GOAL"|none, or link NAME app APP, or link NAME drop APP')
        try:
            p = pm.link(store, p["name"], ("" if ref.lower() == "none" else ref) if what == "goal" else None,
                        ref if what == "app" else "", ref if what == "drop" else "")
        except pm.ProjectError as e:
            fail(e)
        print(f"✓ {p.get('title') or p['name']} is saved. See it: bento project show {p['name']}")
        return
    if act == "autonomy":
        if len(rest) < 2:
            fail("bento project autonomy NAME previews|ask")
        try:
            pm.set_autonomy(store, p["name"], rest[1])
        except pm.ProjectError as e:
            fail(e)
        print(f"✓ {pm.AUTONOMY_WORDS[rest[1]]}.")
        return
    if act == "brief":
        patch = {k: getattr(args, k) for k in ("goal", "audience") if getattr(args, k)}
        if len(rest) > 1:
            patch["notes"] = " ".join(rest[1:])
        if not patch:
            b = p.get("brief") or {}
            for k in ("goal", "audience", "notes"):
                print(f"  {k.title():<9} {b.get(k) or '-'}")
            return
        pm.set_brief(store, p["name"], patch)
        print("✓ The brief is saved. Every agent working on the project hears it.")
        return
    if act == "know":
        if len(rest) < 2:
            fail("bento project know NAME what the team should know")
        try:
            pm.add_knowledge(store, p["name"], " ".join(rest[1:]))
        except pm.ProjectError as e:
            fail(e)
        print("✓ Added to the project's knowledge.")
        return
    if act == "edit":
        brief = {k: getattr(args, k) for k in ("goal", "audience") if getattr(args, k)}
        if not args.title and not brief:
            fail("bento project edit NAME [--title T] [--goal G] [--audience A]")
        p = pm.edit(store, p["name"], args.title or None, brief or None)
        print(f"✓ {p['title']} is saved. Its folder and repository stay {p['name']}.")
        return
    if act == "team":
        how = rest[1] if len(rest) > 1 else "list"
        if how == "list":
            for t in pm.team(cfg, store, p):
                print(f"  @{t['name']:<22} {t.get('title') or '':<24} {t.get('department') or ''}"
                      + ("   (made for it)" if t.get("made") else ""))
            print("\n  Add:    bento project team NAME add ROLE | --title T [--about A] | --agent NAME  [--department D]")
            print("  Roles:  " + ", ".join(r["role"] for r in pm.roles()))
            print("  Remove: bento project team NAME remove AGENT")
            return
        if how == "add":
            spec = {"department": args.department or ""}
            if args.agent:
                spec["agent"] = args.agent
            elif args.title:
                spec.update(title=args.title, about=args.about or "")
            elif len(rest) > 2:
                spec["role"] = rest[2]
            else:
                fail("say who: a role, --title, or --agent")
            try:
                got = pm.add_to_team(cfg, store, p["name"], spec, move=args.move)
            except companymod.WorksElsewhere as e:
                fail(f"{e} Add --move to move them.")
            except (pm.ProjectError, ValueError) as e:
                fail(e)
            save()
            print(f"✓ @{got['agent']} is on the team, in {got['department']}.")
            return
        if how == "remove" and len(rest) > 2:
            try:
                r = pm.remove_from_team(cfg, store, p["name"], rest[2])
            except pm.ProjectError as e:
                fail(e)
            save()
            print(f"✓ {r['words']}")
            return
        fail("bento project team NAME [list|add|remove]")
    if act in ("forget", "delete"):
        r0 = pm.removable(cfg, p)
        also = [w for w, on in (("the people made for it" + (f" and {r0['company']}" if r0["company"] else ""), args.people),
                                ("its folder", args.folder), ("what it knows", args.knowledge)) if on]
        if not args.yes and input(f"  Delete {p['name']}? Its missions and settings go"
                                  + (", and " + ", ".join(also) if also else "") + ". [y/N] "
                                  ).strip().lower() not in ("y", "yes"):
            return
        r = pm.remove(store, p["name"], cfg, people=args.people, folder=args.folder, knowledge=args.knowledge)
        if args.people:
            save()
        print("✓ Deleted. Removed: " + ", ".join(r["gone"]) + ". Kept: " + (", ".join(r["left"]) or "nothing else"))
        return
    fail("bento project [list|kinds|github|new|show|edit|team|brief|know|autonomy|delete]")


def _kg_cli(args):
    """`bento kg` — the knowledge graph (agentos/kgview.py): search it, fill it from what is
    remembered, take a fact back. Reads and writes the account's own database, so it works with
    the server down (filling asks the machine's brain)."""
    import asyncio
    from . import kgview, knowledge
    cfg, store = _open_store(getattr(args, "user", ""))
    act, rest = args.action, list(args.rest or [])
    if act in ("show", "search"):
        rows = kgview.facts(store)
        if args.setup:
            rows = rows + kgview.setup(cfg, store)
        v = kgview.view(rows, " ".join(rest))
        c = kgview.counts(kgview.facts(store))
        print(f"  {c['things']} things, {c['facts']} connections, {c['learned']} learned on its own"
              f"; {len(store.kg_unmined(10**6))} memories not in it yet (bento kg fill)")
        for f in v["facts"][:args.limit]:
            src = kgview.source_words(f["source"])
            print(f"  {f['id'] or '-':<12} {f['s']}  —{f['r']}→  {f['o']}" + (f"   ({src})" if src else ""))
        if v["total"] > args.limit:
            print(f"  … and {v['total'] - args.limit} more (search to narrow it down)")
        return
    if act == "fill":
        r = asyncio.run(knowledge.kg_from_memories(cfg, store))
        print(f"✗ {r['why']}" if r.get("why") else
              f"✓ {r['facts']} facts from {r['read']} memories" + (". More to read: run it again." if r.get("left") else "."))
        return
    if act == "forget":
        if not rest:
            print("  bento kg forget FACT_ID   (the id is the first column of bento kg)")
            raise SystemExit(1)
        ok = store.kg_delete_edge(rest[0])
        print("✓ Taken back." if ok else "✗ there's no fact with that id")
        raise SystemExit(0 if ok else 1)


def _notify_cli(args):
    """`bento notify` — the phones and browsers this account hears from Bento on (agentos/webpush.py).
    A device is added from itself, because its browser has to ask; from here they are listed, tested
    and taken off. Read and sent from the account's own file, so it works with the server down."""
    import asyncio
    from . import users as usersmod, webpush
    cfg, store = _open_store(getattr(args, "user", ""))
    home = usersmod.home_for(usersmod.current() or "")
    rows, act, want = webpush.devices(home), args.action, " ".join(args.device or []).strip()
    if not rows:
        print("  No phone or browser hears from Bento yet. Open Bento on it, then Settings, Channels,\n"
              "  Notifications, Turn on. It needs an https address.")
        return
    hit = rows
    if want:
        hit = [d for d in rows if d["id"].startswith(want.lower()) or want.lower() in d["name"].lower()]
        if len(hit) != 1:
            print(f"✗ {'No device is' if not hit else 'More than one device is'} called {want}. See: bento notify devices")
            raise SystemExit(1)
    if act == "test":
        got = asyncio.run(webpush.test(home, hit[0]["id"] if want else ""))
        now = {d["id"]: d for d in webpush.devices(home)}
        if got["full"]:
            print(f"✗ {webpush.HOUR_MAX} in an hour is the most Bento sends. Try again later.")
            raise SystemExit(1)
        for d in hit:
            why = "" if d["id"] in got["sent"] else (now.get(d["id"]) or {}).get("last_error") \
                or "its browser turned notifications off, so it was taken off the list"
            print(f"  {'✗' if why else '✓'} {d['name']}{': ' + why if why else ': sent'}")
        if not got["sent"]:
            raise SystemExit(1)
        return
    if act == "off":
        try:
            sure = args.yes or input(f"\n  Stop notifying {hit[0]['name'] if want else f'all {len(rows)} devices'}? "
                                     "[y/N] ").strip().lower() in ("y", "yes")
        except EOFError:
            sure = False
        if not sure:
            print("  Nothing was changed.")
            return
        for name in webpush.remove(home, hit[0]["id"] if want else ""):
            store.audit_add(uid=usersmod.current() or "", principal_kind="user", principal_id="", surface="tui",
                            action="push.unsubscribe", resource=f"device:{name}", effect="allow", rule="person",
                            reason="notifications turned off from the terminal", outcome="ok")
            print(f"✓ {name} no longer hears from Bento.")
        return
    for d in hit:
        off = [w for k, (w, _on) in webpush.KINDS.items() if not d["kinds"][k]]
        last = time.strftime("%d %b %H:%M", time.localtime(d["last_sent"])) if d["last_sent"] else "nothing sent yet"
        print(f"  {d['id'][:6]}  {d['name']}  ·  {d['last_error'] or last}")
        if off:
            print(f"          not told about: {', '.join(off)}")
    print("\n  bento notify test [DEVICE]   bento notify off [DEVICE]")


def _ways_cli(args):
    """`bento ways` — how you want kinds of work done (agentos/ways.py): the choices your agent
    asked you about and remembered, per company and per agent. Read and changed in the
    account's own database, so it works with the server down."""
    from . import ways as waysmod
    cfg, store = _open_store(getattr(args, "user", ""))
    act, rest = args.action, list(args.rest or [])
    here = ((cfg.get("company") or {}).get("space_id") or "")
    if act == "set":
        if len(rest) < 2:
            print("  bento ways set \"product videos\" mcp:higgsfield [--everywhere] [--agent NAME]")
            return
        space = "" if args.everywhere else here
        if args.agent and not store.get_subagent(args.agent):
            print(f"✗ There is no agent called {args.agent}.")
            raise SystemExit(1)
        try:
            row = waysmod.set_way(store, rest[0], rest[1], space_id=space, agent=args.agent or "")
        except ValueError as e:
            print(f"✗ {e}")
            raise SystemExit(1)
        if not row:
            print(f"✓ Forgot it. Your agent will ask about {rest[0]} next time.")
            return
        waysmod.record(store, f"{row['topic']} → {row['choice']} ({waysmod.where(store, space, args.agent)}) from the terminal")
        print(f"✓ {row['topic']}: {row['label']} ({waysmod.where(store, space, args.agent)}).")
        return
    if act == "forget":
        if not rest:
            print("  bento ways forget ID   (or: bento ways forget all)")
            return
        if rest[0] == "all":
            try:
                sure = args.yes or input("\n  Forget every way? Your agent will ask again. [y/N] ").strip().lower() in ("y", "yes")
            except EOFError:
                sure = False
            if not sure:
                print("  Nothing was changed.")
                return
            n = waysmod.forget(store)
        else:
            try:
                n = waysmod.forget(store, int(rest[0]))
            except ValueError:
                print("✗ Give the number from `bento ways`.")
                raise SystemExit(1)
        waysmod.record(store, f"forgot {rest[0]} from the terminal ({n})", action="ways.forget")
        print(f"✓ Forgot {n}.")
        return
    rows = waysmod.listing(store)
    if not rows:
        print("  No ways yet. When your agent could do a job itself or with an extension, it asks once"
              " which you want and remembers your answer here.")
        return
    print("  How you want things done:")
    for r in rows:
        print(f"  {r['id']:>4}  {r['topic']}: {r['label']}  ({r['where']}, used {r['uses']} times)")
    print("\n  bento ways forget ID · bento ways set TOPIC CHOICE")


def _handoff_cli(args):
    """`bento handoff` — sign-in links for your phone (agentos/handoff.py), from a terminal:
    whether they are offered here, what is open now, and closing it. The link's page is a
    phone's; a terminal can't draw it, so this is the switch and the record."""
    from . import config as cfgmod
    from . import handoff
    cfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or cfg.get("port") or 8321)
    act = args.action
    try:
        live = _api_call(port, "/api/handoff")
    except OSError:
        live = None
    if act in ("on", "off"):
        on = act == "on"
        if live is None:
            cfg.setdefault("handoff", {})["enabled"] = on
            cfgmod.save_config(cfg)
        else:
            got = _api_call(port, "/api/handoff/switch", "POST", {"enabled": on})
            if got.get("error"):
                print(f"✗ {got['error']}")
                print("  Sign in on this machine as its admin and use Settings → Remote access.")
                sys.exit(1)
        print("✓ Sign-in links will be offered when a page needs you and remote access is on." if on else
              "✓ Sign-in links are off. A page that needs you waits for a screen.")
        return
    if act == "close":
        if live is None:
            print("Bento isn't running here, so nothing is open.")
            return
        got = _api_call(port, "/api/handoff", "DELETE")
        print("✓ Closed." if got.get("closed") else "Nothing was open.")
        return
    st = live if (live is not None and "enabled" in live) else handoff.status(cfg)
    print("Sign-in links: " + ("offered" if st.get("enabled") else "off"))
    if st.get("enabled"):
        can = st.get("can") or {}
        if not can.get("ok"):
            print(f"  Can't be offered now: {can.get('why') or 'no reason given'}")
        else:
            print("  A link goes through remote access: you sign in there, then the page opens.")
    o = st.get("open")
    if o:
        left = max(0, int((o.get("until") or 0) - time.time()))
        words = {"sent": "sent, not opened yet", "live": "open on a phone"}.get(o.get("state"), o.get("state"))
        print(f"  Open now: {o.get('site')} · {words} · closes by itself in {left // 60} min")
        print("  bento handoff close   closes it")
    elif live is None:
        print("  Bento isn't running here, so nothing is open.")
    else:
        print("  Nothing is open.")


def _voice_cli(args):
    """`bento voice` — which engine reads your agents aloud (agentos/speech.py), from a
    terminal: the same settings and the same speaking function Settings → Voice uses.
    `try` writes the audio to a file (and plays it where a player exists), because a
    terminal over SSH has no speaker of its own."""
    from . import config as cfgmod
    from . import speech
    cfg = cfgmod.load_config()
    act = args.action
    if act == "set":
        patch = {}
        if args.name:
            patch["engine"] = args.name
        if args.key is not None:
            patch["keys"] = {args.name or speech.conf(cfg)["engine"]: args.key}
        if args.voice is not None:
            patch["voice"] = args.voice
        try:
            got = speech.save(cfg, patch)
        except ValueError as e:
            print(e)
            return 2
        cfgmod.save_config(cfg)
        print(f"  voice engine: {speech.TITLES[got['engine']]}"
              + (f", your lead's voice {got['voice']}" if got["voice"] else ""))
        print("  a running server reads it from the next line it speaks")
        return 0
    if act == "get":
        from . import components, naturalvoice as nv
        if nv.ready():
            print("  the natural voices are here already: bento voice voices natural")
            return 0
        c = components.CATALOG["natural-voice"]
        print(f"  {c['title']}. {c['unlocks']}\n  Licence: {c['licence']}")
        if input("  Get them? [y/N] ").strip().lower() not in ("y", "yes"):
            return 0
        got = asyncio.run(components.install("natural-voice"))
        print(("✓ " if got["ok"] else "✗ ") + str(got["message"]))
        return 0 if got["ok"] else 1
    if act == "voices":
        vs = asyncio.run(speech.voices(cfg, args.name or None))
        for v in vs[:80]:
            print(f"  {v['id']:<36} {v['name'][:30]:<30} {v.get('lang', '')}")
        if not vs:
            print("  no voices: pick an engine that is ready (bento voice)")
        return 0
    if act == "try":
        text = args.text or args.name or "Hello. This is how I sound."
        try:
            data, mime, who = asyncio.run(speech.speak(cfg, text, agent=args.agent,
                                                       lead=not args.agent))
        except Exception as e:
            print(f"✗ {e}")
            return 1
        out = Path(args.out or f"bento-voice{'.mp3' if mime == 'audio/mpeg' else '.wav'}")
        out.write_bytes(data)
        print(f"  {speech.TITLES[who['engine']]} · {who['voice'] or 'default voice'} → {out}")
        for player in (["afplay"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
            if shutil.which(player[0]) and not (player[0] in ("aplay", "paplay") and mime == "audio/mpeg"):
                subprocess.run(player + [str(out)], check=False)
                break
        return 0
    st = speech.status(cfg)
    c = speech.public(cfg)
    print(f"  voice engine: {speech.TITLES[st['engine']]}"
          + (f", your lead's voice {c['voice']}" if c["voice"] else ""))
    for e, v in st["engines"].items():
        print(f"    {'✓' if v['ok'] else '·'} {speech.TITLES[e]:<14} {v.get('why') or ('ready' + (' (' + v['tool'] + ')' if v.get('tool') else ''))}")
    print("\n  bento voice set elevenlabs --key … · bento voice voices · bento voice try \"hello\" --agent researcher")
    return 0


def _vault_cli(args):
    """`bento vault` — what the vault holds and what protects it. It never prints a
    value: there is no verb for that, which is the point of having a vault."""
    from . import users as usersmod
    from . import vault
    _open_store(getattr(args, "user", ""))          # resolves --user, or refuses ambiguity
    uid = usersmod.current()
    with usersmod.as_user(uid):
        st = vault.status()
        if args.action == "forget":
            if not args.name:
                print("bento vault forget <name>   (names: bento vault list)")
                sys.exit(2)
            print("forgotten" if vault.forget(args.name) else f"no secret called '{args.name}'")
            return
        if args.action in ("revoke", "reinstate"):
            # stop one being used without throwing it away, and put it back
            if not args.name:
                print(f"bento vault {args.action} <name>   (names: bento vault list)")
                sys.exit(2)
            ok = (vault.revoke if args.action == "revoke" else vault.reinstate)(args.name)
            if not ok:
                print(f"no secret called '{args.name}'")
                sys.exit(1)
            with contextlib.suppress(Exception):
                usersmod.store_for(uid).audit_add(
                    uid=uid or "", principal_kind="user", principal_id="", surface="cli",
                    action="vault." + args.action, resource=f"vault:{args.name}", effect="allow", rule="user",
                    reason="revoked, kept and used by nothing" if args.action == "revoke" else "in use again")
            print("revoked: it is kept, and nothing can use it until you reinstate it" if args.action == "revoke"
                  else "reinstated: it is in use again")
            return
        if args.action == "away":
            _vault_away(args, uid)
            return
        if args.action == "code":
            _vault_code(uid)
            return
        if args.action == "at-rest":
            _at_rest_cli()
            return
        print(f"vault: {st['detail']}")
        if st.get("path"):
            print(f"  file: {st['path']}")
        away = {x["name"]: x for x in (st.get("away") or [])}
        if args.action == "list" or st["count"]:
            rows = {r["name"]: r for r in vault.listing()}
            for n in st["names"]:
                x = away.get(n)
                r = rows.get(n) or {}
                tail = "   REVOKED (bento vault reinstate " + n + ")" if r.get("revoked") else ""
                what = f"  ({r['label']})" if r.get("label") and r["label"] != n else ""
                print((f"  {n:<32} {x['words']}" if x else f"  {n}") + what + tail)
            if "browser" in away:
                print(f"  {'browser':<32} {away['browser']['words']}  (websites you're signed in to)")
        if not st["count"]:
            print("  (nothing stored yet)")
        if away:
            print("  change one: bento vault away <name> off|always|once|until --days N")


def _vault_code(uid: str):
    """`bento vault code`: a new recovery code, shown once, the old one stops working. The
    terminal face of Settings → Accounts → Your secrets → New code. The password is typed,
    never on the command line, and the code is printed here and kept nowhere."""
    import getpass
    from . import seal
    from . import users as usersmod
    if not uid or not seal.exists(uid):
        print("✗ this account has no sealed secrets yet: a recovery code exists only on a machine "
              "with accounts, once the account has signed in")
        sys.exit(1)
    pw = getpass.getpass("Your Bento password (to make a new recovery code): ")
    priv = None
    try:
        priv = seal.open_with_password(uid, pw)
        code = seal.new_recovery(uid, priv)
    except seal.Sealed as e:
        print(f"✗ {e}")
        sys.exit(1)
    finally:
        priv = None
    print("\n  Your new recovery code (the old one no longer works):\n")
    print(f"    {code}\n")
    print("  Write it down or keep it in a password manager, away from this computer. If you forget\n"
          "  your password, or an admin resets it, this code is the only way back to your saved\n"
          "  passwords and website sign-ins. Bento keeps no copy and won't show it again.")
    try:
        usersmod.store_for(uid).audit_add(
            uid=uid, principal_kind="user", principal_id="", surface="cli", action="seal.code",
            resource=f"user:{uid}", effect="allow", rule="person",
            reason="a new recovery code shown once", outcome="ok")
    except Exception:
        pass


def _at_rest_cli():
    """`bento vault at-rest`: are the databases and the disk encrypted (dbcrypt, diskcrypt)."""
    from . import dbcrypt, diskcrypt
    st, disk = dbcrypt.status(), diskcrypt.state()
    mark = {"encrypted": "✓", "partly": "!", "plain": "!", "unavailable": "!"}.get(st["state"], "!")
    print(f"  {mark} databases: {st['line']}")
    if st["detail"]:
        print(f"    {st['detail']}")
    for f in st.get("plain_files") or []:
        print(f"    not yet: {f}")
    dm = {"on": "✓", "off": "!", "unknown": "?"}[disk["state"]]
    print(f"  {dm} disk: {disk['line']}")


def _vault_away(args, uid: str):
    """`bento vault away <name> <mode>`: how long one secret works with nobody signed in. Turning
    one on needs your key, so the terminal asks for your password (never on the command line)."""
    from . import away as awaymod
    from . import seal
    from . import vault
    if not args.name or not args.mode:
        for x in vault.away_list():
            print(f"  {x['name']:<32} {x['words']}")
        print("bento vault away <name> off|always|once|until --days N")
        print(awaymod.COST_WORDS)
        return
    priv = None
    try:
        try:
            meta = vault.set_away(args.name, args.mode, args.days)
        except seal.Sealed:
            import getpass
            pw = getpass.getpass("Your Bento password (to make the copy that works while you're away): ")
            priv = seal.open_with_password(uid, pw)
            meta = vault.set_away(args.name, args.mode, args.days, priv)
    except (ValueError, seal.Sealed) as e:
        print(f"✗ {e}")
        sys.exit(1)
    except KeyError:
        print(f"✗ no secret called '{args.name}' (bento vault list)")
        sys.exit(1)
    finally:
        priv = None
    print(f"✓ {vault.label(args.name)}: {awaymod.words(meta)}")
    try:
        from . import users as usersmod
        usersmod.store_for(uid).audit_add(
            uid=uid, principal_kind="user", principal_id="", surface="cli", action="seal.away",
            resource=f"vault:{args.name}", effect="allow", rule="person",
            reason=f"{args.name}: {awaymod.words(meta)}"[:400], outcome="ok")
    except Exception:
        pass


def _account_cli(args, aid: str):
    """`bento mail` / `bento calendar` — the terminal face of Settings → Accounts.

    Setting up goes through `accounts.save`, the same door the card uses; `test`
    really signs in and records the outcome on the account, so `bento job recipes`
    and the Missions app agree about whether a mail mission can run here. `search`,
    `read` and `today` read through the same modules the tools use — with the server
    down, which is where a headless box is driven from.
    """
    from . import accounts as accountsmod
    from . import calendars as calmod
    from . import config as cfgmod
    from . import mail as mailmod
    cfg, store = _open_store(getattr(args, "user", ""))
    act = args.action
    title = accountsmod.ABOUT[aid]["title"]

    if act == "show":
        a = next(x for x in accountsmod.state(cfg) if x["id"] == aid)
        lt = a["last_test"] or {}
        print(f"{title}: {'set up' if a['configured'] else 'not set up'}"
              f"{'' if a['enabled'] or not a['configured'] else '  (switched off)'}")
        print(f"  {'reads through':<28} {a['door']['detail']}")
        # the IMAP / CalDAV fields describe the app-password door only; behind a
        # sign-in or an MCP server they are not what is being read
        for f in (a["fields"] if a["via"] in ("imap", "ics", "caldav") else []):
            v = a["values"].get(f["key"], "")
            if f["kind"] == "secret":
                v = a["masked"].get(f["key"], "") if a["set"].get(f["key"]) else "(not set)"
            if v not in ("", None):
                print(f"  {f['label']:<28} {v}")
        if lt:
            print(f"  last test: {'ok' if lt.get('ok') else 'FAILED'} — {lt.get('detail', '')}")
        if a["problem"]:
            print(f"  ✗ {a['problem']}")
        if a["hint"] and a["via"] in ("imap", "ics", "caldav"):
            print(f"  note: {a['hint']}")
        return

    if act in ("signin", "signout"):
        # the consent page has to come back to the SERVER (the callback route), so
        # this asks the running one for the URL and prints it — a headless box's
        # owner opens it wherever they are
        from . import signin
        provider = (args.query or "google").strip().lower()
        if provider not in signin.PROVIDERS:
            print(f"which sign-in? one of: {', '.join(signin.PROVIDERS)}")
            sys.exit(2)
        port = cfg.get("port", 8321)
        try:
            if act == "signout":
                _ = _api_call(port, f"/api/accounts/oauth/{provider}", method="DELETE")
                print(f"signed out of {signin.PROVIDERS[provider]['label']}")
                return
            uses = ["mail", "calendar"] if aid == "mail" else ["calendar"]
            if getattr(args, "send", False):
                uses.append("send")
            res = _api_call(port, f"/api/accounts/oauth/{provider}/start", method="POST",
                            body={"uses": uses})
        except OSError:
            print("✗ Bento is not running here — the sign-in comes back to the server, "
                  "so start it with `bento serve` first")
            sys.exit(1)
        if res.get("error"):
            print(f"✗ {res['error']}")
            sys.exit(1)
        print(f"Open this in a browser and sign in with {signin.PROVIDERS[provider]['label']} "
              f"(asks for: {', '.join(res['uses'])}):\n\n  {res['url']}\n\n"
              "When it says 'Signed in', this account reads through it. `bento "
              f"{aid} show` says who.")
        return

    if act == "set":
        patch = {k: v for k, v in (("preset", args.preset), ("user", args.username),
                                   ("password", args.password), ("host", args.host),
                                   ("port", args.port), ("url", args.url), ("name", args.name),
                                   ("kind", args.kind)) if v}
        if getattr(args, "on", False):
            patch["enabled"] = True
        if getattr(args, "off", False):
            patch["enabled"] = False
        if not patch:
            print(f"nothing to set — bento {aid} set --help")
            sys.exit(2)
        ok, msg = accountsmod.save(cfg, aid, patch)
        if not ok:
            print(f"✗ {msg}")
            sys.exit(1)
        cfgmod.save_config(cfg)
        print(f"✓ {msg}\n  bento {aid} test        sign in and record the outcome")
        return

    if act == "test":
        if aid == "mail":
            res = mailmod.test_login(cfg)
        else:
            res = asyncio.run(calmod.test_access(cfg))
        accountsmod.record_test(cfg, aid, res)
        cfgmod.save_config(cfg)
        print(("✓ " if res.get("ok") else "✗ ") + str(res.get("detail", "")))
        sys.exit(0 if res.get("ok") else 1)

    if aid == "mail" and act in ("search", "read"):
        p = mailmod.problem(cfg)
        if p:
            print(f"✗ {p}")
            sys.exit(1)
        with mailmod.open_box(cfg) as mb:
            if act == "search":
                rows = mb.search(query=args.query or "", sender=args.sender or "",
                                 unread=bool(args.unread), since_days=int(args.days or 7),
                                 folder=args.folder or "INBOX", limit=int(args.limit or 20))
                if not rows:
                    print("no messages matched")
                for r in rows:
                    print(f"\n{r['uid']:>6}  {'*' if r['unread'] else ' '} {r['date']}\n"
                          f"        {r['from']}\n        {r['subject']}\n        {r['snippet'][:120]}")
            else:
                if not args.query:
                    print("which uid? (bento mail search)")
                    sys.exit(2)
                m = mb.read(args.query, folder=args.folder or "INBOX")
                print(f"from: {m['from']}\nto: {m['to']}\ndate: {m['date']}\nsubject: {m['subject']}")
                if m["attachments"]:
                    print(f"attachments: {', '.join(m['attachments'])}")
                print("\n" + (m["body"] or "(empty)"))
        return

    if aid == "calendar" and act in ("today", "week"):
        out = asyncio.run(calmod.events(cfg, days=1 if act == "today" else 7))
        if out.get("error"):
            print(f"✗ {out['error']}")
            sys.exit(1)
        evs = out.get("events") or []
        print(f"{len(evs)} event{'s' if len(evs) != 1 else ''} · {out['window']['start']} → {out['window']['end']}")
        for e in evs:
            when = e["start"][:10] + " all day" if e["all_day"] else f"{e['start'][:16]} → {e['end'][11:16]}"
            print(f"  {when}  {e['summary']}" + (f"  @ {e['location']}" if e.get("location") else ""))
        for n in out.get("notes") or []:
            print(f"  note: {n}")
        return

    print(f"bento {aid} show | set | test" + (" | search | read <uid>" if aid == "mail" else " | today | week"))
    sys.exit(2)


RESET_PHRASE = "reset everything"


def _reset_cli(args):
    """`bento reset` — the desktop's Factory reset, from a terminal: every memory,
    conversation, app, specialist, flow, the soul, the settings, and on a machine with
    accounts every account and its home. Then first-run setup starts again.

    Two refusals, each for a real reason:
    - **A running server.** It holds the config in memory and writes it back, so a wipe
      underneath it would be quietly undone; and it would keep answering with a
      database that no longer matches. Stop it first — the sentence names the command.
    - **No typed phrase.** There is deliberately no `--yes`: this cannot be undone, and
      a flag is what a script or a pasted line supplies without anybody reading it.
      With no terminal to type into, it refuses.
    """
    from . import config as _cfgmod
    port = getattr(args, "port", 0) or _cfgmod.load_config().get("port", 8321)
    if _server_answers(port):
        print(f"✗ Bento is running on port {port}. Stop it first, then reset:\n"
              f"    bento service stop      (or Ctrl+C where `bento serve` is running)\n"
              f"  From the desktop instead: Settings → System → Danger zone → Factory reset.",
              file=sys.stderr)
        sys.exit(1)
    print("  This wipes EVERYTHING on this machine: memory, knowledge, conversations, apps,\n"
          "  specialists, flows, the soul and every setting — and, if there are accounts,\n"
          "  every account and its home. It cannot be undone. (Settings → Snapshots first,\n"
          "  if you might want any of it back.)")
    if not sys.stdin.isatty():
        print("✗ refused: there is no terminal to confirm in, and this has no --yes on purpose.",
              file=sys.stderr)
        sys.exit(2)
    from . import users as _users
    if _users.enabled():
        # the route's rule, in a terminal: only an admin wipes a machine with accounts
        import getpass
        try:
            who = input("  An admin's name: ").strip()
            pw = getpass.getpass("  Their password: ")
        except (EOFError, KeyboardInterrupt):
            who, pw = "", ""
        u = _users.by_name(who) if who else None
        if not (u and _users.is_admin(u["id"]) and _users.check_password(u["id"], pw)):
            print("✗ refused: only an admin can reset a machine with accounts. Nothing was changed.",
                  file=sys.stderr)
            sys.exit(2)
    try:
        said = input(f"  Type \"{RESET_PHRASE}\" to go ahead: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        said = ""
    if said != RESET_PHRASE:
        print("  Nothing was changed.")
        sys.exit(1)
    from . import setup as _setupmod
    from .memory import Store
    cfg = _cfgmod.load_config()
    _setupmod.factory_reset(cfg, Store(_cfgmod.DB_PATH))
    print("✓ reset. Start it again and setup begins: `bento` (the desktop wizard) or `bento setup`.")


def _backup_passphrase(args, twice: bool) -> str:
    """The passphrase: a file or BENTO_BACKUP_PASSPHRASE for an unattended backup (a
    cron line), otherwise asked for, and twice when it is being chosen, because a typo
    in it is a backup nobody can open."""
    pf = getattr(args, "passphrase_file", "")
    if pf:
        try:
            return Path(pf).expanduser().read_text().strip()
        except OSError as e:
            print(f"✗ could not read the passphrase file: {e}", file=sys.stderr)
            sys.exit(2)
    env = os.environ.get("BENTO_BACKUP_PASSPHRASE", "")
    if env:
        return env
    if not sys.stdin.isatty():
        print("✗ no passphrase: run it in a terminal, or pass --passphrase-file, or set "
              "BENTO_BACKUP_PASSPHRASE.", file=sys.stderr)
        sys.exit(2)
    import getpass
    try:
        pw = getpass.getpass("  Passphrase: ")
        if twice and getpass.getpass("  Again: ") != pw:
            print("✗ the two did not match. Nothing was written.", file=sys.stderr)
            sys.exit(2)
    except (EOFError, KeyboardInterrupt):
        print()
        sys.exit(1)
    return pw


def _size(n: int) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def _cloudflare_cli(args):
    """`bento cloudflare` — the Cloudflare connection (agentos/cfrelay.py) from a terminal: see it, set it
    up with a relay you deployed, switch linked teams through it on or off, change its door code, or stop
    using it. Everything goes through the running server, which keeps the connection up."""
    from . import cfrelay
    from . import config as cfgmod
    cfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or cfg.get("port") or 8321)
    act, rest = args.action, list(args.rest or [])
    try:
        if act == "status":
            d = _api_call(port, "/api/cloudflare")
        elif act == "setup":
            if not rest:
                print("1. Deploy the relay into your Cloudflare account (you sign in on Cloudflare's page):")
                print("   " + cfrelay.deploy_url(cfg))
                print("2. Then: bento cloudflare setup https://bento-relay.<you>.workers.dev")
                return
            d = _api_call(port, "/api/cloudflare/claim", "POST", {"url": rest[0]})
        elif act in ("on", "off-links"):
            d = _api_call(port, "/api/cloudflare", "PUT", {"links": act == "on"})
        elif act == "door":
            d = _api_call(port, "/api/cloudflare/door", "POST")
        elif act == "off":
            d = _api_call(port, "/api/cloudflare", "DELETE")
        else:
            raise SystemExit("bento cloudflare [status | setup [URL] | on | off-links | door | off]")
    except OSError:
        raise SystemExit("Bento isn't running here. Start it with `bento serve`, then try again.")
    if d.get("error"):
        raise SystemExit("✗ " + d["error"])
    if act == "status":
        if not d.get("ready"):
            print("Not set up. Reach linked teams anywhere with no port open: bento cloudflare setup")
            return
        st = "connected" if d.get("connected") else ("not connected: " + d["error"]) if d.get("error") else \
            ("linked teams off" if not d.get("links") else "connecting…")
        print(f"Cloudflare connection: {st}")
        print(f"  relay    {d.get('url')}")
        if d.get("address"):
            print(f"  address  {d['address']}  (share only with people you link with)")
        u = d.get("usage") or {}
        if u.get("ok"):
            print(f"  today    {u.get('opened_today', 0)} connections · {u.get('streams', 0)} open now")
        return
    if act == "setup":
        print(f"✓ the relay at {d.get('url')} is this machine's now.\n  address  {d.get('address')}")
    elif act == "door":
        print(f"✓ new door code. Address: {d.get('address')}\n  Linked teams this machine can reach get it within a minute;"
              " anyone you gave the old address to needs this one.")
    elif act == "off":
        print("✓ stopped. " + (d.get("note") or ""))
    else:
        print(f"✓ linked teams through Cloudflare: {'on' if d.get('links') else 'off'}")


def _cloud_host_cli(args):
    """`bento cloud railway …`: sign in to Railway and put a Bento there (agentos/railway.py), from a
    terminal, with the server up or down. The same functions the Settings card calls."""
    from . import config as cfgmod
    from . import railway as rw
    if args.where != "railway":
        raise SystemExit("bento cloud railway [status | login | deploy | retry | remove | logout | template]\n"
                         "Other ways to get a cloud machine: bento cloud")
    cfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or cfg.get("port") or 8321)
    act = args.action

    def ledger(action, resource, reason):
        from .memory import Store
        with contextlib.suppress(Exception):
            Store(cfgmod.DB_PATH).audit_add(uid="", principal_kind="user", principal_id="",
                                            surface="cli", action=action, resource=resource,
                                            effect="allow", rule="person", reason=reason[:400],
                                            outcome="ok")

    def login():
        st = rw.start(port)
        print("Open this address in a browser and sign in to Railway. Tick your workspace when it asks:\n")
        print("  " + st["url"] + "\n")
        print("Your browser is then sent to an address that starts http://127.0.0.1 (Railway takes a")
        print("plain-http return address only there).")
        print("If the page says Signed in, press Enter. If it will not load (the browser is on")
        print("another computer, or Bento is not running here), paste that whole address here.")
        try:
            got = input("> ").strip()
        except EOFError:
            got = ""
        if got:
            who = rw.finish_pasted(got)
        else:
            who = rw.signed_in()
            if not who or who.get("problem") or rw.pending():
                raise SystemExit("✗ Not signed in yet. Run it again and paste the address.")
        ledger("cloud.signin", "cloud:railway", f"signed in to Railway as {who.get('email') or 'an account'}")
        print(f"✓ Signed in to Railway as {who.get('email') or who.get('name') or 'your account'}.")

    try:
        if act == "status":
            if args.json:
                print(json.dumps(rw.status_of(), indent=2))
            else:
                print(rw.text())
        elif act == "login":
            login()
        elif act == "deploy":
            if not rw.signed_in() or rw.signed_in().get("problem"):
                login()
            standby = not args.no_standby
            p = rw.plan(cfg, standby=standby)
            if p["problems"]:
                raise SystemExit("✗ " + p["problems"][0])
            print("\nThis will, in your Railway account:")
            for step in p["steps"]:
                print("  - " + step)
            print(f"  It is {p['source_words']}.")
            print("  " + p["costs"])
            print("  " + p["limits"] + "\n")
            pw = args.passphrase
            if not pw:
                from . import clouddeploy
                suggestion = clouddeploy.suggest_passphrase()
                try:
                    pw = input(f"A password for the new machine [{suggestion}]: ").strip() or suggestion
                except EOFError:
                    pw = suggestion
            if (why := rw.passphrase_problem(pw)):
                raise SystemExit("✗ " + why)
            if not args.passphrase:
                print(f"  Its password is: {pw}   (write it down: Bento does not keep it)")
            ledger("cloud.deploy", "cloud:railway", "started a Bento on Railway"
                   + (", to pair as this machine's standby" if standby else ""))
            got = rw.deploy(cfg, pw, standby=standby, on_step=lambda _s, words: print("  … " + words))
            dep = got["deploy"]
            ledger("cloud.deployed", "cloud:" + (dep.get("url") or "railway"), dep.get("words") or "deployed")
            print("✓ " + (dep.get("words") or "Deployed."))
            if dep.get("pair_note"):
                print("  ! " + dep["pair_note"])
            if dep.get("paired"):
                print("  Restart Bento here if it is running, so it starts sending copies: bento restart")
        elif act == "retry":
            if not rw.can_retry():
                raise SystemExit("Nothing to try again. `bento cloud railway status` says what is there.")
            if not rw.signed_in() or rw.signed_in().get("problem"):
                login()
            ledger("cloud.deploy", "cloud:railway", "tried the Railway deploy again on what it had made")
            got = rw.retry(cfg, on_step=lambda _s, words: print("  … " + words))
            dep = got["deploy"]
            ledger("cloud.deployed", "cloud:" + (dep.get("url") or "railway"), dep.get("words") or "deployed")
            print("✓ " + (dep.get("words") or "Deployed."))
            if dep.get("pair_note"):
                print("  ! " + dep["pair_note"])
        elif act == "remove":
            dep = rw.load().get("deploy") or {}
            if not dep.get("project_id"):
                raise SystemExit("Nothing from this machine is on Railway.")
            print(f"This deletes the Bento at {dep.get('url') or 'Railway'}, its disk and everything on it.")
            try:
                typed = input('Type "remove" to go on: ').strip().lower()
            except EOFError:
                typed = ""
            if typed != "remove":
                raise SystemExit("Nothing was removed.")
            rw.remove()
            ledger("cloud.remove", "cloud:" + (dep.get("url") or "railway"), "removed the Bento on Railway")
            print("✓ Removed from Railway. If it was this machine's standby, unpair it: bento standby off")
        elif act == "logout":
            dep = rw.load().get("deploy") or {}
            if dep.get("project_id") and dep.get("stage") in ("up", "failed"):
                # signing out leaves it running, and only a sign-in can remove it: asked, as on the card
                print(f"The Bento {('at ' + dep['url']) if dep.get('url') else 'on Railway'} keeps running after you "
                      "sign out, and Bento can't remove it until you sign in again.")
                try:
                    pick = input('Type "remove" to delete it first, or press Enter to only sign out: ').strip().lower()
                except EOFError:
                    pick = ""
                if pick == "remove":
                    rw.remove()
                    ledger("cloud.remove", "cloud:" + (dep.get("url") or "railway"), "removed the Bento on Railway")
                    print("✓ Removed from Railway.")
            rw.sign_out()
            ledger("cloud.signout", "cloud:railway", "signed out of Railway")
            print("✓ Signed out of Railway." + ("" if (rw.load().get("deploy") or {}).get("stage") == "removed"
                                                 or not dep.get("project_id") else " What it made is still there."))
        elif act == "template":
            # Bento's Railway template: how to publish it, the button once it is (railway.template_text)
            from . import clouddeploy
            if args.json:
                img = rw.public_image(clouddeploy.repo(cfg)) or rw.source(cfg).get("image") or ""
                print(json.dumps(rw.template_config(img), indent=2))
            else:
                print(rw.template_text(cfg))
        else:
            raise SystemExit("bento cloud railway [status | login | deploy | retry | remove | logout | template]")
    except rw.RailwayError as e:
        raise SystemExit("✗ " + str(e))


def _standby_cli(args):
    """`bento standby`: the cloud standby from a terminal. Everything but `copy`, `move`
    and `back` works with the server down; those talk to the other machine directly."""
    from . import standby as sb
    act = args.action
    say = print
    try:
        if act == "status":
            s = sb.status()
            if not s["role"]:
                say("  Not paired.")
                say("  On the cloud machine:  bento standby wait      (shows a pairing code)")
                say("  Then on this machine:  bento standby pair https://<cloud> <code>")
                if s.get("waiting_code"):
                    say("  This machine is waiting to be paired.")
                return
            if s["role"] == "primary":
                say(f"  This is the main machine. Standby: {s['peer_host']} at {s['url']}")
                say(f"  {'Working here.' if s['active'] else 'Handed over: your agent is working in the cloud.'}")
                say(f"  Heard back {sb.ago(s['last_contact'])} · last copy {sb.ago(s['last_push'])}"
                    + (f", {sb.size(s['last_push_bytes'])}" if s.get("last_push_bytes") else ""))
                if s.get("sync") == "active":
                    ch = ", ".join(s.get("sync_changes") or [])
                    say(f"  Active sync is on: last update {sb.ago(s.get('sync_at', 0))}" + (f" ({ch})" if ch else ""))
                else:
                    say("  Copies every 10 minutes at most. `bento standby set --active` sends every change as it happens.")
                if s.get("last_error"):
                    say(f"  ! {s['last_error']}")
                if s.get("workspace_note"):
                    say(f"  · {s['workspace_note']}")
                if s.get("split"):
                    say(f"  ! Both machines worked while apart. The cloud's copy: {s['split'].get('path')}")
                    say("    bento standby adopt  (use it)   ·   bento standby keep  (drop it)")
            else:
                say(f"  This machine stands by for {s['peer_host']}.")
                if s["active"]:
                    say(f"  It is the one WORKING now, since {sb.ago(s.get('since', 0))}: {s.get('reason', '')}")
                else:
                    say(f"  Heard from it {sb.ago(s.get('last_beat', 0))} · newest copy "
                        f"{sb.ago(s.get('copy_at', 0))}"
                        + (f", {sb.size(s['copy_bytes'])}" if s.get("copy_bytes") else ""))
                    say(f"  Takes over after {max(1, round(s['grace'] / 60))} min of silence"
                        + ("" if s["auto"] else " (only when told: --manual is on)"))
                    if s.get("update_at"):
                        say(f"  Changes arrive as they happen: last {sb.ago(s['update_at'])}")
                        for f in s.get("feed", [])[:5]:
                            say(f"    {sb.ago(f.get('at', 0)):>12}  {', '.join(f.get('changes') or [])}")
                for n in s.get("notes", []):
                    say(f"  · {n}")
            if s.get("version_note"):
                say(f"  ! {s['version_note']}")
        elif act == "wait" and getattr(args, "given", False):
            # a machine that was handed its code when it was made (railway.py): the container's
            # entrypoint runs this, and it prints nothing that could be the code
            if sb.offer_given(os.environ.get("BENTO_STANDBY_CODE") or ""):
                say("waiting to be paired with the machine that made this one")
        elif act == "wait":
            o = sb.offer()
            say(f"\n  Pairing code for {o['host']}:   {o['code']}\n")
            say("  On your own machine run:")
            say(f"    bento standby pair https://<this machine's address> {o['code']}")
            say("  or Settings → System → Cloud standby. The code works once, for ten minutes.")
        elif act == "pair":
            if len(args.rest) != 2:
                raise SystemExit("usage: bento standby pair URL CODE [--plain-http]")
            s = sb.pair(args.rest[0], args.rest[1], plain_ok=bool(getattr(args, "plain_http", False)))
            say(f"  ✓ Paired. {s['peer_host']} now stands by for this machine.")
            say("  Restart Bento here (or keep it running: a running server starts copying within a minute).")
        elif act == "copy":
            r = sb.push(force=True)
            say(f"  ✓ Sent a copy ({sb.size(r.get('bytes', 0))})." if r.get("sent") else f"  {r.get('why')}")
        elif act == "takeover":
            r = sb.takeover("You asked this machine to take over (bento standby takeover).")
            say(f"  ✓ The copy from {r['host'] or 'your machine'} checked out.")
            say("  Restart Bento on this machine to finish (for Docker: docker restart <container>).")
        elif act == "move":
            r = sb.move()
            say(f"  ✓ Handed over. Your agent now works at {r['url']}.")
            say("  Restart Bento here: it stands down until `bento standby back`.")
        elif act == "back":
            r = sb.back(echo=say)
            say(f"  ✓ {r.get('message', 'Done.')}")
            if r.get("restart"):
                say("  Restart Bento here to load it.")
        elif act == "adopt":
            sb.adopt()
            say("  ✓ The cloud's copy checked out. Restart Bento here to switch to it.")
        elif act == "keep":
            sb.dismiss_split()
            say("  ✓ Kept this machine's work; the cloud's copy is deleted.")
        elif act == "off":
            r = sb.unpair()
            say("  ✓ Unpaired." + (" The other machine was told." if r.get("told") else ""))
        elif act == "set":
            body = {}
            if args.grace:
                body["grace"] = args.grace * 60
            if args.auto is not None:
                body["auto"] = args.auto
            if args.workspace is not None:
                body["workspace"] = args.workspace
            if args.sync is not None:
                body["sync"] = args.sync
            if not body:
                raise SystemExit("usage: bento standby set [--grace MIN] [--auto|--manual] "
                                 "[--workspace|--no-workspace] [--active|--copies]")
            sb.settings(body)
            say("  ✓ Saved.")
    except sb.StandbyError as e:
        raise SystemExit(f"  ✗ {e}")


def _backup_cli(args):
    """`bento backup` — the whole machine in one encrypted file (backup.py): every
    account, the databases, the settings, the vault keys and the workspace. It runs
    beside a running server (the databases are copied through SQLite's backup API).
    `--inspect FILE` says what a backup holds without restoring it."""
    from . import backup as bk
    if getattr(args, "inspect", ""):
        pw = _backup_passphrase(args, twice=False)
        try:
            m = bk.inspect(args.inspect, pw)
        except bk.BackupError as e:
            print(f"✗ {e}", file=sys.stderr)
            sys.exit(1)
        _print_manifest(m)
        return
    dest = Path(getattr(args, "path", "") or ".").expanduser()
    if dest.is_dir():
        dest = dest / bk.default_name()
    plan = bk.plan(workspace=not args.no_workspace)
    print(f"  Backing up {plan['files']} files ({_size(plan['bytes'])})"
          + (f" and your workspace {plan['workspace']} ({plan['workspace_files']} files, "
             f"{_size(plan['workspace_bytes'])})" if plan["workspace"] else "")
          + f" to {dest}")
    print("  The passphrase is the only way to open it. Keep it somewhere safe.")
    pw = _backup_passphrase(args, twice=True)
    try:
        m = bk.create(dest, pw, workspace=not args.no_workspace)
    except bk.BackupError as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(1)
    from . import offsite
    offsite.note_made(m["size"], str(m["path"]))
    print(f"✓ backed up to {m['path']} ({_size(m['size'])}, {m['files']} files, "
          f"{len(m['accounts']) or 'no'} account{'s' if len(m['accounts']) != 1 else ''}).")
    if m["changed_while_reading"]:
        print(f"  {len(m['changed_while_reading'])} file(s) changed while it was being made.")
    print("  Restore it with `bento restore FILE`, here or on another machine.")
    print("  Keep it on another disk: a copy on this one is lost with it.")


def _print_manifest(m: dict) -> None:
    import datetime as _dt
    when = _dt.datetime.fromtimestamp(m.get("created", 0)).strftime("%Y-%m-%d %H:%M")
    acc = [u.get("name", "") for u in m.get("accounts", [])]
    print(f"  Made {when} on {m.get('host') or '?'} ({m.get('os', '')}), Bento {m.get('version', '')}")
    print(f"  {m.get('files', 0)} files, {_size(int(m.get('bytes', 0)))}"
          + (f"; accounts: {', '.join(acc)}" if acc else "; no accounts"))
    if m.get("workspace_included"):
        print(f"  Workspace: {m.get('workspace')}")


def _restore_cli(args):
    """`bento restore FILE` — replace this machine's Bento with a backup. The file is
    checked in full before anything moves, and what was here is kept, not deleted
    (`.before-restore-<time>` inside the home), so there is a `--yes` for a script.
    Refused while a server runs: it would keep answering from the home being replaced."""
    from . import backup as bk
    from . import config as _cfgmod
    port = getattr(args, "port", 0) or _cfgmod.load_config().get("port", 8321)
    if _server_answers(port):
        print(f"✗ Bento is running on port {port}. Stop it first, then restore:\n"
              f"    bento service stop      (or Ctrl+C where `bento serve` is running)\n"
              f"  From the desktop instead: Settings → System → Backup → Restore.",
              file=sys.stderr)
        sys.exit(1)
    pw = _backup_passphrase(args, twice=False)
    try:
        m = bk.inspect(args.file, pw)
    except bk.BackupError as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(1)
    _print_manifest(m)
    print(f"  This replaces everything in {_cfgmod.AGENTOS_HOME}. What is there now is kept "
          "aside inside it (.before-restore-<time>), not deleted.")
    from . import users as _users
    if _users.enabled():
        # a machine with accounts: only its admin replaces them (the reset rule)
        if not sys.stdin.isatty():
            print("✗ refused: this machine has accounts, and only an admin can restore over "
                  "them. Run it in a terminal.", file=sys.stderr)
            sys.exit(2)
        import getpass
        try:
            who = input("  An admin's name on this machine: ").strip()
            apw = getpass.getpass("  Their password: ")
        except (EOFError, KeyboardInterrupt):
            who, apw = "", ""
        u = _users.by_name(who) if who else None
        if not (u and _users.is_admin(u["id"]) and _users.check_password(u["id"], apw)):
            print("✗ refused: only an admin can restore over a machine with accounts. "
                  "Nothing was changed.", file=sys.stderr)
            sys.exit(2)
    if not args.yes:
        if not sys.stdin.isatty():
            print("✗ refused: no terminal to confirm in. Pass --yes to restore anyway.",
                  file=sys.stderr)
            sys.exit(2)
        try:
            ok = input("  Restore it? [y/N] ").strip().lower() in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            ok = False
        if not ok:
            print("  Nothing was changed.")
            sys.exit(1)
    try:
        r = bk.restore(args.file, pw, keyring=not args.no_keyring)
    except bk.BackupError as e:
        print(f"✗ {e} Nothing was changed.", file=sys.stderr)
        sys.exit(1)
    print(f"✓ restored the backup from {r['from_host'] or 'another machine'}"
          + (f", with your workspace in {r['workspace']}" if r["workspace"] else "") + ".")
    if r.get("paths_rewritten"):
        print(f"  {r['paths_rewritten']} folder path(s) now point at this machine.")
    for line in r["attention"]:
        print(f"  · {line}")
    print("  Start it: `bento` (or `bento service start`).")


def _files_cli(args):
    """The terminal's filing cabinet: the files your agents made lately, newest first, with
    the full path, so a headless box can say where the deck is (outputs.recent)."""
    from . import config as cfgmod
    from . import outputs
    cfg = cfgmod.load_config()
    rts = outputs.roots(cfg, admin=True)          # the terminal is the machine's owner
    rows = outputs.recent(rts, limit=max(1, min(args.limit, 200)))
    if not rows:
        print("  nothing yet: ask your agent for a deck or a report and it lands in "
              + (str(rts[0]) if rts else "the workspace"))
        return
    now = time.time()
    for f in rows:
        s = now - f["mtime"]
        ago = f"{int(s // 60)}m" if s < 3600 else f"{int(s // 3600)}h" if s < 86400 else f"{int(s // 86400)}d"
        print(f"  {f['name'][:40]:40} {outputs.size_words(f['size']):>8}  {ago:>4} ago  {f['path']}")


def _make_cli(args):
    """`bento make`: the maker's tools from a terminal (agentos/maker), with the server up or down. A deck and
    a sheet are the same JSON the agent writes: {"title": …, "slides": […]} or {"title": …, "sheets": […]}."""
    from .tools import Toolbox
    cfg, store = _open_store(args.user)
    tb = Toolbox(cfg, store)
    if args.kind == "show":
        print(asyncio.run(tb.file_source(os.path.abspath(args.file) if os.path.exists(args.file) else args.file)))
        return
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).expanduser().read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        sys.exit(f"could not read {args.file}: {getattr(e, 'strerror', '') or 'it is not text'}")
    kw = {"title": args.title, "theme": args.theme, "file_name": args.name, "format": "both" if args.pdf else ""}
    if args.kind == "document":
        if not args.title and not args.name and args.file != "-":
            kw["file_name"] = Path(args.file).stem
        out = asyncio.run(tb.make_document(body=text, by=args.by, style=args.style, **kw))
    else:
        try:
            spec = json.loads(text)
        except ValueError as e:
            sys.exit(f"{args.file} isn't JSON: {e}")
        key = "slides" if args.kind == "deck" else "sheets"
        spec = {key: spec} if isinstance(spec, list) else spec if isinstance(spec, dict) else {}
        kw = {**{k: v for k, v in spec.items() if k in ("title", "by", "theme", "accent", "currency", key)}, **{k: v for k, v in kw.items() if v}}
        if args.by and args.kind == "deck":
            kw["by"] = args.by
        if args.kind == "sheet":
            kw.pop("by", None)
        else:
            kw.pop("currency", None)
        out = asyncio.run(getattr(tb, "make_" + args.kind)(**kw))
    # the last line is advice to an agent about its reply
    print("\n".join(x for x in out.split("\n") if not x.startswith("Name the path")))
    if out.startswith("["):
        sys.exit(0 if out.startswith("[saved") else 1)


def _intent_cli(args):
    """`bento intent` — start from what you want (intents.py): say it in a sentence, answer at most
    three questions, read the plan, say yes. Through the running server when one answers (it holds
    the config in memory), straight to the files when none does."""
    from . import config as _cfgmod
    from . import intents
    cfg, store = _open_store(getattr(args, "user", ""))
    port = int(cfg.get("port") or 8321)
    up = _server_answers(port)
    words = " ".join(args.words or []).strip()
    if words.lower() in ("list", "templates"):
        print(intents.text_list())
        return
    if not words or words.lower() == "show":
        v = intents.view(cfg)
        if not v:
            print("This company wasn't set up from a sentence. Say what you want to do:\n"
                  '  bento intent "I run a shop and want to keep my stock right"\n\n' + intents.text_list())
            return
        print(f"“{v['text']}”\n  {v['label']}: {intents.ROLES[v['role']]['label']}")
        return
    tid = (args.template or "").lower()
    if not tid:
        got = intents.choose(words)
        tid = got["template"]
        if not tid and got["close"]:
            print("Two ready setups are close. Say which with --template:")
            for m in got["close"]:
                print(f"  {m['id']:<14} {m['label']}: {m['line']}")
            sys.exit(1)
        if not tid:
            print("No ready setup fits that yet. Building one from your words isn't in this version.\n\n"
                  + intents.text_list())
            sys.exit(1)
    answers = dict(a.split("=", 1) for a in (args.answer or []) if "=" in a)
    try:
        qs = intents.questions(tid, words)
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)
    if sys.stdin.isatty() and not args.yes:
        for q in qs:
            if q["id"] in answers:
                continue
            print(f"\n{q['ask']}")
            for i, (v, label) in enumerate(q["options"], 1):
                print(f"  {i}. {label}")
            dflt = next((i for i, o in enumerate(q["options"], 1) if o[0] == q["default"]), 1)
            if q.get("heard"):
                print(f"  (you said so: {dflt})")
            pick = input(f"  [1-{len(q['options'])}, Enter for {dflt}] ").strip()
            answers[q["id"]] = q["options"][int(pick) - 1][0] if pick.isdigit() and 0 < int(pick) <= len(q["options"]) else q["default"]
    body = {"text": words, "template": tid, "answers": answers, "name": args.name or "", "surface": _cli_surface()}
    if up:
        d = _api_call(port, "/api/intents/preview", "POST", body)
        if d.get("error"):
            print(f"✗ {d['error']}")
            sys.exit(1)
        plan = d["plan"]
    else:
        try:
            plan = intents.plan(cfg, store, words, tid, answers, body["name"], {"mail": False, "calendar": False})
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)
    print("\n" + intents.text_plan(plan))
    if not plan["fits"]:
        print("\n✗ It doesn't fit here: " + (plan["notes"][-1] if plan["notes"] else "nothing to make"))
        sys.exit(1)
    if not args.yes:
        if not sys.stdin.isatty() or input("\nSet it up? [y/N] ").strip().lower() not in ("y", "yes"):
            print("  Nothing was changed.")
            return
    if up:
        made = _api_call(port, "/api/intents/start", "POST", body)
        if made.get("error"):
            print(f"✗ {made['error']}")
            sys.exit(1)
    else:
        from . import goals as _goals
        try:
            made = intents.start(cfg, store, words, tid, answers, body["name"], {"mail": False, "calendar": False},
                                 surface=body["surface"])
        except (ValueError, _goals.GoalError) as e:
            print(f"✗ {e}")
            sys.exit(1)
        _cfgmod.save_config(cfg)
    print(f"\n✓ {made['company']['name']} is open, with the goal “{made['goal']['title']}”.")
    print("  Its missions are switched off until you switch them on. Next: bento goals")


def _company_cli(args):
    """`bento company` — the company from a terminal: its departments with the same
    counts the Office's cards show, the task board, the catalogue, setting it up from a
    sentence, and giving a department a task.

    Setup goes through the running server when one answers (it holds the config in
    memory, and writing the file under it would be overwritten at its next save), and
    straight to the files when none does, so a headless box can be set up before it is
    ever started. A task needs the server: a department's work runs in its control plane."""
    from . import company as co
    from . import config as _cfgmod
    cfg, store = _open_store(getattr(args, "user", ""))
    a, rest = args.action, list(args.args or [])
    port = int(cfg.get("port") or 8321)
    # With the server up, the change goes through it even for `--user`: writing that
    # account's file under a running server was kept only in the file, and the server's
    # copy in memory overwrote it at its next save (found as "restart AgentOS first").
    up = _server_answers(port)
    surface = _cli_surface()

    def show_plan(pv):
        pr = pv.get("company") or {}
        print(f"\n  {pr.get('name') or 'Your company'}" + (f": {pr['about']}" if pr.get("about") else ""))
        for d in pv["departments"]:
            print(f"\n  {d['name']}  ({d.get('about') or ''})")
            for p in d["people"]:
                tag = "head  " if p["lead"] else "      "
                st = "" if p["status"] == "new" else "  (already here, joins as it is)"
                print(f"    {tag}{p['name']:<18} {p['title']}{st}")
        print(f"\n  {pv['new']} new agents, {pv['existing']} already here, {pv['desks']} desks "
              f"(each off until you switch it on), {pv['talk_pairs']} who-may-ask-whom cells.")
        for n in pv.get("notes") or []:
            print(f"  note: {n}")
        if pv.get("work"):
            show_work(pv["work"])

    def show_work(w):
        if w.get("objective"):
            print(f"\n  Objective: {w['objective']}")
        if w.get("missions"):
            print("\n  Missions (each starts off; its schedule runs once you switch it on):")
            for m in w["missions"]:
                st = "" if m["status"] == "new" else "  (already here, kept as it is)"
                print(f"    {m['department']:<12} {m['title']:<26} {m['when']}{st}")
        if w.get("tasks"):
            print("\n  Tasks to start:")
            for t in w["tasks"]:
                print(f"    {t['department']:<12} {t['text'][:90]}")
        for n in w.get("notes") or []:
            print(f"  note: {n}")

    def refused(d):
        # a machine with accounts refuses a terminal with no sign-in; writing the files
        # under the running server instead is lost at its next save, so say where to go
        if d.get("login"):
            print("✗ Bento is running and this machine has accounts, so the change has to "
                  "come from a signed-in screen: the Office's ▦ Company panel, or /companies "
                  "on Telegram. Nothing was changed.")
        else:
            print(f"✗ {d['error']}")
        sys.exit(1)

    def confirm(q):
        if getattr(args, "yes", False):
            return True
        try:
            return input(f"\n  {q} [y/N] ").strip().lower() in ("y", "yes")
        except EOFError:
            return False

    if a == "edit":
        # Settings → Companies' name, line and objective, for any company, open or parked
        hit = co.find(cfg, " ".join(rest))
        if not hit:
            print(f"✗ no company called {' '.join(rest) or '?'}. bento company companies")
            sys.exit(1)
        fields = {k: v for k, v in (("name", getattr(args, "rename", "")), ("about", args.about),
                                    ("objective", args.objective)) if v}
        pr = getattr(args, "principles", None)
        if pr is not None:
            # one a line; "" clears them (company.clean_principles)
            fields["principles"] = pr.replace("\\n", "\n").replace(";", "\n") if pr else ""
        if not fields:
            print('say what to change: --rename "New name", --about "what it does", --objective "what it is for", '
                  '--principles "one; two; three"')
            sys.exit(1)
        if up:
            d = _api_call(port, "/api/companies/one", "PUT", {"id": hit["id"], **fields})
            if d.get("error"):
                refused(d)
        else:
            try:
                co.update_profile(cfg, hit["id"], fields)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            _cfgmod.save_config(cfg)
            co.record(store, f"company changed from the terminal: {hit['name']} ({', '.join(fields)})",
                      action="company.principles" if set(fields) == {"principles"} else "company.write")
        print(f"✓ {fields.get('name') or hit['name']}: {', '.join(fields)} saved.")
        if "principles" in fields:
            now = co.clean_principles(fields["principles"])
            print("  its principles:" if now else "  it has no principles now.")
            for x in now:
                print(f"  - {x}")
        return
    if a in ("route", "handoffs", "handoff", "routes"):
        # who does the work (dispatch.py): a dry run, the record, the mode, what was learned
        from . import dispatch as dp
        if a == "route":
            text = " ".join(rest).strip()
            if not text:
                print('✗ say the request: bento company route "draft a launch post"')
                sys.exit(1)
            d = dp.decide(cfg, store, text)
            print(dp.explain(d))
            ln = dp.line(d).strip()
            if ln:
                print("\n  The lead is told: " + ln)
            if dp.firm(d):
                print("  Its own shell, file-writing and web tools are off for this request (firm).")
            return
        if a == "handoff":
            mode = (rest[0] if rest else "").lower()
            if mode not in dp.MODES:
                print(f"  Hand-over is {dp.handoff_mode(cfg)}. bento company handoff firm|advise|off")
                print("  firm: the lead's own work tools are off when someone on the team does that kind of work.")
                print("  advise: it is told who owns it and keeps its tools. off: it decides alone.")
                return
            if up:
                d = _api_call(port, "/api/company/handoff", "PUT", {"mode": mode})
                if d.get("error"):
                    refused(d)
            else:
                cfg.setdefault("company", {})["handoff"] = mode
                _cfgmod.save_config(cfg)
                co.record(store, f"hand-over set to {mode} from the terminal", action="company.handoff")
            print(f"✓ Hand-over is {mode}.")
            return
        if a == "routes" and rest[:1] == ["forget"]:
            owner, word = (rest[1] if len(rest) > 1 else ""), (rest[2] if len(rest) > 2 else "")
            if not owner and not confirm("Forget everything learned about who does what?"):
                print("  Nothing was changed.")
                return
            n = dp.forget(store, owner, word)
            co.record(store, f"hand-over routes forgotten from the terminal: {owner or 'all'} {word}".strip(),
                      action="company.handoff")
            print(f"✓ Forgot {n}.")
            return
        if a == "routes":
            rows = dp.routes(store, 40)
            if not rows:
                print("  Nothing learned yet. A hand-over that comes back teaches its words to whoever did it.")
                return
            for r in rows:
                print(f"  {r['said']:<18} → {r['owner']:<22} {r['weight']:.1f}  ({r['uses']}×)")
            return
        sm = dp.summary(store)
        print(f"  Hand-over: {dp.handoff_mode(cfg)}. Last {sm['days']} days: {sm['work']} requests were work, "
              f"{sm['handed']} went to the team ({sm['came_back']} came back), "
              f"{sm['kept_when_clear']} kept by the lead when a department clearly owned them.")
        for r in dp.recent(store, 20):
            when = time.strftime("%d %b %H:%M", time.localtime(r["at"] or 0))
            who = r["handed_to"] or "—"
            print(f"  {when}  {r['did']:<9} {who:<16} decided {r['decided'] or '—':<14} {r['request'][:60]}")
        return
    if a in ("industries", "industry"):
        # a ready company for one kind of business (industries.py), through the same
        # preview and install as a company from the registry
        from . import industries as ind
        if a == "industries" or not rest:
            print(ind.text_list())
            return
        pid = rest[0].lower()
        name = " ".join(rest[1:]).strip() or getattr(args, "rename", "") or ""
        body = {"name": name, "about": getattr(args, "about", "") or "", "surface": surface}
        if up:
            d = _api_call(port, f"/api/companies/industries/{pid}/preview", "POST", body)
            if d.get("error"):
                refused(d)
            pv = d["preview"]
        else:
            try:
                pv = ind.preview(cfg, store, pid, body["name"], body["about"],
                                 {"mail": False, "calendar": False})
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
        print(ind.text_preview(pv))
        if not pv.get("fits"):
            print("\n✗ It doesn't fit here: " + (pv["notes"][-1] if pv.get("notes") else "nothing to make"))
            sys.exit(1)
        if not getattr(args, "yes", False) and not confirm(f"Add {pv['company']['name']} as a new company and open it?"):
            print("  Nothing was changed.")
            return
        if up:
            d = _api_call(port, f"/api/companies/industries/{pid}", "POST", body)
            if d.get("error"):
                refused(d)
            row, asks = d["company"], d.get("asks") or []
        else:
            try:
                made = ind.install(cfg, store, pid, body["name"], body["about"], surface=surface)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            _cfgmod.save_config(cfg)
            row, asks = made["company"], made["asks"]
        print(f"\n✓ {row['name']} is open: {row.get('people', 0)} people in {row.get('departments', 0)} "
              f"departments, {row.get('missions', 0)} missions, all switched off until you switch them on.")
        print("  Try: " + (asks[0] if asks else "bento company"))
        return
    if a in ("companies", "new", "open", "drop"):
        # several companies, each its own office, objective, work and space
        if a == "new":
            name = " ".join(rest).strip()
            body = {"name": name, "about": getattr(args, "about", "") or "",
                    "objective": getattr(args, "objective", "") or "", "surface": surface}
            if up:
                d = _api_call(port, "/api/companies", "POST", body)
                if d.get("error"):
                    refused(d)
                row = d["company"]
            else:
                try:
                    row = co.create(cfg, store, name, body["about"], body["objective"], surface=surface)
                except ValueError as e:
                    print(f"✗ {e}")
                    sys.exit(1)
                _cfgmod.save_config(cfg)
                co.record(store, f"company started from the terminal: {row['name']}")
            print(f"✓ {row['name']} is open: an empty office of its own and its own space.\n"
                  f'  bento company setup "what {row["name"]} does" --objective "what it is for"')
            return
        if a in ("open", "drop"):
            hit = co.find(cfg, " ".join(rest))
            if not hit:
                print(f"✗ no company called {' '.join(rest) or '?'}. bento company companies")
                sys.exit(1)
            if a == "drop" and not confirm(f"Take {hit['name']} off your list? Its missions are "
                                           f"switched off; its agents and space stay."):
                print("  Nothing was changed.")
                return
            if up:
                d = (_api_call(port, "/api/companies/active", "PUT", {"id": hit["id"], "surface": surface})
                     if a == "open" else _api_call(port, f"/api/companies/{hit['id']}", "DELETE"))
                if d.get("error"):
                    refused(d)
            else:
                try:
                    if a == "open":
                        co.switch(cfg, store, hit["id"], surface=surface)
                    else:
                        co.remove(cfg, store, hit["id"])
                except ValueError as e:
                    print(f"✗ {e}")
                    sys.exit(1)
                _cfgmod.save_config(cfg)
                co.record(store, f"{'opened' if a == 'open' else 'removed'} company "
                                 f"{hit['name']} from the terminal")
            print(f"✓ {hit['name']} is " + ("open." if a == "open" else "off your list."))
            if a == "drop":
                return
            cfg, store = _open_store(getattr(args, "user", ""))
        rows = co.companies(cfg)
        if not rows:
            print('No company yet:  bento company setup "what your company does"')
            return
        for c in rows:
            print(f"  {'▸' if c['active'] else ' '} {c['name']:<22} {c['departments']} departments, "
                  f"{c['people']} people, {c['missions']} missions"
                  + (f"\n    objective: {c['objective']}" if c["objective"] else ""))
        print("\n  bento company open NAME  ·  bento company new NAME --objective \"…\"")
        return
    if a == "objective":
        goal = " ".join(rest).strip() or co.objective(cfg)
        if len(goal) < 3:
            print('say what the company is trying to achieve:\n'
                  '  bento company objective "win ten clinic clients this quarter"')
            print(f"  Now: {co.objective(cfg) or '(none)'}")
            sys.exit(2)
        if up:
            d = _api_call(port, "/api/company/work/draft", "POST", {"objective": goal})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
            work, pv = d["work"], d["preview"]
            how = f"drafted by {d['who']}" if d["how"] == "brain" else (d.get("said") or "")
        else:
            import asyncio as _aio
            from . import executors as _ex
            depts = co.departments(cfg, store)
            if not depts:
                print('✗ set up the departments first:  bento company setup "what it does"')
                sys.exit(1)
            work, how = {}, ""
            if not getattr(args, "words", False):
                system, prompt = co.work_prompt(co.profile(cfg), goal, depts)
                raw, who = _aio.run(_ex.ask_once(cfg, system, prompt, timeout=180))
                work, _ = co.read_work(raw, [x["name"] for x in depts]) if raw else ({}, [])
                how = f"drafted by {who}" if work.get("missions") or work.get("tasks") else ""
            if not (work.get("missions") or work.get("tasks")):
                work = co.work_from_words(goal, depts)
                how = "filled in from the catalogue"
            pv = co.preview_work(cfg, store, work, goal=goal)
        if how:
            print(f"  {how[0].upper() + how[1:]}.")
        show_work(pv)
        if not confirm("Make this?"):
            print("  Nothing was changed.")
            return
        if up:
            rep_ = _api_call(port, "/api/company/work/apply", "POST", {"work": work, "objective": goal})
            if rep_.get("error"):
                print(f"✗ {rep_['error']}")
                sys.exit(1)
        else:
            rep_ = co.apply_work(cfg, store, work, goal)
            _cfgmod.save_config(cfg)
            co.record(store, f"objective from the terminal: {goal}")
        print(f"✓ {len(rep_['missions'])} missions made ({rep_['scheduled']} on a schedule, all "
              f"off until you switch them on in Missions), {rep_['tasks']} tasks to start.")
        for e in rep_.get("errors") or []:
            print(f"  ✗ {e}")
        if rep_["tasks"]:
            print("  bento company todo   lists them; bento company start ID starts one")
        return
    if a in ("todo", "start"):
        if a == "todo" or not rest:
            items = co.todo(cfg)
            if not items:
                print("No tasks waiting. bento company objective \"…\" drafts some.")
                return
            for t in items:
                print(f"  {t['id']}  {t['department']:<12} {t['text'][:90]}")
            print("\n  bento company start ID")
            return
        if not _server_answers(port):
            print("✗ Bento is not running here. A department's work runs in the server: "
                  "start it with `bento serve`.")
            sys.exit(1)
        d = _api_call(port, f"/api/company/todo/{rest[0]}/start", "POST", {"surface": "cli"})
        if d.get("error"):
            print(f"✗ {d['error']}")
            sys.exit(1)
        print(f"▶ {d['department']} is on it · run {d['run_id']}\n  bento flow show {d['run_id']}")
        return

    if a in ("show", "list"):
        # the server knows what is waiting for approval right now; the files do not
        d = _api_call(port, "/api/company") if up else {}
        if d.get("error"):
            print(f"✗ {d['error']}")
            sys.exit(1)
        print(co.text(cfg, store, st=d.get("departments")))
        b = d.get("board") or co.board(cfg, store)
        if b["tasks"]:
            print("\n  Tasks:")
            for t in b["tasks"][:12]:
                au = t.get("audit") or {}
                mark = ({"pass": "✓ checked", "concerns": "⚑ concerns", "fail": "✗ failed the check",
                         "skipped": "– not checked", "unchecked": "– not checked"}.get(au.get("verdict"))
                        or ("… checking" if au.get("state") == "checking" else ""))
                print(f"    {t['status']:<12} {t['department']:<12} {t['task'][:56]:<56} "
                      f"{mark}  {t.get('run_id') or ''}".rstrip())
                rv = t.get("review") or {}
                if rv.get("gates"):
                    ticks = " → ".join(
                        f"{g['who']} " + {"approve": "✓", "send_back": "↩", "escalate": "↑",
                                          "skipped": "–", "unchecked": "?"}.get(g.get("answer"), "…")
                        for g in rv["gates"])
                    print(f"    {'':<12} {'':<12} sign-off: {ticks}"
                          + (f" · {rv['rounds']} round{'s' if rv['rounds'] != 1 else ''} of fixes"
                             if rv.get("rounds") else ""))
                    if rv.get("outcome") in ("sent_back", "escalated", "unchecked", "unreviewed"):
                        print(f"    {'':<12} {'':<12} {rv['line'][:110]}")
                if au.get("verdict") in ("concerns", "fail") and au.get("findings"):
                    print(f"    {'':<12} {'':<12} auditor: {au['findings'][0][:90]}")
                elif au.get("verdict") in ("skipped", "unchecked") and au.get("why"):
                    print(f"    {'':<12} {'':<12} {au['why'][:100]}")
            if any(t.get("can_check") and not (t.get("audit") or {}).get("verdict")
                   for t in b["tasks"][:12]):
                print("\n  Check a finished task:  bento company check RUN")
        return
    if a == "audit":
        # the independent auditor: on by default, and a person's to switch off
        if not rest or rest[0] not in ("on", "off"):
            print(f"The independent auditor is {'on' if co.audit_on(cfg) else 'off'}: "
                  + ("every finished department task is checked by an agent that did none of "
                     "the work." if co.audit_on(cfg) else "finished tasks are not checked."))
            print("  bento company audit on|off")
            return
        want = rest[0] == "on"
        if up:
            d = _api_call(port, "/api/company", "PUT", {"audit": want})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            was = co.audit_on(cfg)
            cfg["company"] = {**(cfg.get("company") or {}), "audit": want}
            _cfgmod.save_config(cfg)
            if want != was:
                if want:
                    co.ensure_auditor(store)
                co.record(store, "the independent auditor switched " + rest[0] + " from the terminal",
                          action="company.audit")
        print("✓ the independent auditor is " + ("on: every finished department task is checked."
                                                 if want else "off: finished tasks are not checked."))
        return
    if a == "folders":
        # the folders a company works in: its own list (each read-only or read-write), or
        # the account's. The same save as the panel (company.set_folders), so the same checks.
        cid = str(getattr(args, "company", "") or "")

        def show(st):
            print(f"{st['company']} " + ("uses your account's folders." if st["inherit"] else
                                          f"works in {len(st['folders'])} folder{'' if len(st['folders']) == 1 else 's'} of its own:"))
            for f in st["folders"]:
                print(f"  {'read and write' if f['mode'] == 'rw' else 'read only     '}  {f['label']}"
                      + ("" if f["exists"] else "  (missing)"))
            if st["inherit"] or not st["folders"]:
                print("  bento company folders make | add PATH [ro] | inherit")
        try:
            st = co.folders_state(cfg, cid)
        except KeyError:
            print(f"✗ you keep no company with the id {cid}. bento company companies lists them.")
            sys.exit(1)
        if not rest or rest[0] == "show":
            show(st)
            return
        verb, args_ = rest[0], rest[1:]
        rows = [{"path": f["path"], "mode": f["mode"]} for f in st["folders"]]
        body = {"company": st["id"]}
        if verb == "inherit":
            body["inherit"] = True
        elif verb == "make":
            body.update(folders=rows, make=True)
        elif verb in ("add", "remove", "ro", "rw") and args_:
            path = os.path.realpath(os.path.expanduser(args_[0])) if args_[0] != "@workspace" else "@workspace"
            same = [r for r in rows if (r["path"] if r["path"] == "@workspace"
                                        else os.path.realpath(os.path.expanduser(r["path"]))) == path]
            if verb == "add":
                rows = [r for r in rows if r not in same] + [
                    {"path": path, "mode": "ro" if args_[1:] and args_[1] == "ro" else "rw"}]
            elif not same:
                print(f"✗ {args_[0]} is not one of {st['company']}'s folders")
                sys.exit(1)
            elif verb == "remove":
                rows = [r for r in rows if r not in same]
            else:
                rows = [{**r, "mode": verb} if r in same else r for r in rows]
            body["folders"] = rows
        else:
            print("bento company folders [show | make | add PATH [ro|rw] | "
                  "remove PATH | ro PATH | rw PATH | inherit]")
            sys.exit(2)
        if up:
            d = _api_call(port, "/api/company/folders", "PUT", body)
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
            show(d)
            return
        try:
            got = co.set_folders(cfg, store, None if body.get("inherit") else body.get("folders") or [],
                                 cid=st["id"], make=bool(body.get("make")))
        except (ValueError, OSError) as e:
            print(f"✗ {e}")
            sys.exit(1)
        _cfgmod.save_config(cfg)
        show(got)
        return
    if a in ("add", "leave", "look"):
        # people and the desktop of one company, open or parked: the same functions the
        # Spaces app and Settings call (company.add_person / remove_person / set_desktop)
        want = str(getattr(args, "company", "") or "")
        hit = co.find(cfg, want) if want else None
        if want and not hit:
            print(f"✗ you keep no company called {want}. bento company companies lists them.")
            sys.exit(1)
        cid = hit["id"] if hit else ""
        if a == "look":
            words = [w.lower() for w in rest]
            fields = {}
            i = 0
            while i + 1 < len(rest):
                # read as pairs, so "scene world world night-bakery" is the World scene on that world
                if words[i] in ("scene", "theme", "world"):
                    fields[words[i]] = rest[i + 1]
                    i += 2
                else:
                    i += 1
            if not fields:
                for c in co.companies(cfg):
                    scene = co.SCENE_NAMES.get(c["scene"], "the desktop’s own") + (f" ({c['world']})" if c.get("world") else "")
                    print(f"  {c['name']:<24} scene: {scene:<18} "
                          f"theme: {c['theme'] or 'the desktop’s own'}" + ("   (open)" if c["active"] else ""))
                print("\n  bento company look scene NAME [theme NAME] [--company NAME]     desktop = none of its own")
                print("  bento company look scene world world ID      the World scene, on one of your worlds")
                print("  scenes: " + ", ".join(co.SCENE_NAMES[k] for k in co.SCENES))
                return
            d = _api_call(port, "/api/companies/desktop", "PUT", {"id": cid, **fields}) if up else None
            if d is None:
                try:
                    if fields.get("world"):
                        from . import world as _worldmod
                        if not _worldmod.world(store, fields["world"].lower()):
                            raise ValueError("you have no world by that id")
                    got = co.set_desktop(cfg, cid, fields)
                except (KeyError, ValueError) as e:
                    print(f"✗ {e}")
                    sys.exit(1)
                _cfgmod.save_config(cfg)
                co.record(store, f"{got.get('name') or 'company'} desktop changed from the terminal", action="company.desktop")
                d = {"company": got}
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
            g = d["company"]
            print(f"✓ {g.get('name') or 'Your company'} opens on {co.SCENE_NAMES.get(g['scene'], 'whatever the desktop shows')}"
                  + (f" ({g['world']})" if g.get("world") else "")
                  + (f", in the {g['theme']} theme" if g["theme"] else "") + ".")
            return
        if a == "leave":
            if not rest:
                print("bento company leave AGENT [--company NAME]")
                sys.exit(2)
            d = _api_call(port, "/api/companies/person/remove", "POST", {"id": cid, "agent": rest[0]}) if up else None
            if d is None:
                try:
                    d = co.remove_person(cfg, store, cid, rest[0])
                except (KeyError, ValueError) as e:
                    print(f"✗ {e}")
                    sys.exit(1)
                _cfgmod.save_config(cfg)
                co.record(store, f"{d['agent']} left {d['department']}", action="company.people")
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
            print(f"✓ {d['agent']} left {d['department']}." + (f" ({d['desk']})" if d.get("desk") else ""))
            return
        if len(rest) < 2:
            print("bento company add AGENT DEPARTMENT [--company NAME] [--title \"what they do\"] [--move]")
            sys.exit(2)
        body = {"id": cid, "agent": rest[0], "department": " ".join(rest[1:]),
                "title": getattr(args, "title", "") or "", "move": bool(getattr(args, "move", False))}
        if up:
            d = _api_call(port, "/api/companies/person", "PUT", body)
        else:
            try:
                d = co.add_person(cfg, store, cid, body["agent"], body["department"], move=body["move"], title=body["title"])
            except co.WorksElsewhere as e:
                d = {"error": str(e), "elsewhere": {"company": e.company}}
            except (KeyError, ValueError) as e:
                d = {"error": str(e)}
            else:
                _cfgmod.save_config(cfg)
                co.record(store, f"{d['agent']} joined {d['department']} in {d['company']}", action="company.people")
        if d.get("error"):
            print(f"✗ {d['error']}" + ("\n  add --move to move them." if d.get("elsewhere") else ""))
            sys.exit(1)
        print(f"✓ {d['agent']} is in {d['department']}" + (f" at {d['company']}" if d.get("company") else "")
              + (f", and on its desk ({d['desk']})." if d.get("on_desk") else "."))
        for m in d.get("moved") or []:
            print(f"  {m}")
        return
    if a == "review":
        # who signs finished work off: each boss up to the lead, each department's own
        # head, or nobody. Up to the lead unless the person says otherwise.
        words = {"lead": f"each boss signs finished work off, up to {co.lead_name(cfg)}",
                 "heads": "each department's own head signs its finished work off",
                 "off": "nobody signs finished work off"}
        if not rest or rest[0] not in co.REVIEW_MODES:
            print(f"Sign-off: {co.review_mode(cfg)} ({words[co.review_mode(cfg)]}).")
            print("  bento company review lead|heads|off")
            return
        want = rest[0]
        if up:
            d = _api_call(port, "/api/company", "PUT", {"review": want})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            was = co.review_mode(cfg)
            cfg["company"] = {**(cfg.get("company") or {}), "review": want}
            _cfgmod.save_config(cfg)
            if want != was:
                co.record(store, f"sign-off changed from {was} to {want} from the terminal",
                          action="company.review")
        print(f"✓ {words[want]}.")
        return
    if a == "talk":
        # bento company talk [COMPANY] [off|matrix|swarm|default]   a company's own talk mode
        # bento company talk COMPANY A B allow|block|default         one of its own cells
        from . import fabric as _fab
        if len(rest) >= 4:
            name, frm, to, eff = rest[0], rest[1], rest[2], rest[3].lower()
            eff = {"allow": "allow", "block": "deny", "deny": "deny", "default": "ask", "ask": "ask"}.get(eff)
            if not eff:
                sys.exit("  the last word is allow, block or default")
            if up:
                d = _api_call(port, "/api/team/matrix", "PUT", {"company": name, "from": frm, "to": to, "effect": eff})
                if d.get("error"):
                    sys.exit(f"✗ {d['error']}")
            else:
                try:
                    cid = co.ensure_id(cfg, store, name)
                    _cfgmod.save_config(cfg)
                    _fab.set_cell(store, frm, to, eff, company=cid)
                except (KeyError, ValueError) as e:
                    sys.exit(f"✗ {e}")
            print(f"✓ in {name}, {frm} → {to}: " + {"allow": "may ask", "deny": "may not ask",
                                                    "ask": "as the Default company says"}[eff])
            return
        if len(rest) >= 2:
            if up:
                d = _api_call(port, "/api/companies/talk", "PUT", {"company": rest[0], "talk": rest[1]})
                if d.get("error"):
                    sys.exit(f"✗ {d['error']}")
            else:
                try:
                    got = co.set_talk(cfg, co.ensure_id(cfg, store, rest[0]), rest[1])
                except ValueError as e:
                    sys.exit(f"✗ {e}")
                _cfgmod.save_config(cfg)
                _fab.audit_team(store, "team.write", f"company:{got['id']}",
                                f"agents message each other in {got['name']}: {got['talk'] or 'as the Default company'}")
            print(f"✓ {rest[0]}: agents message each other "
                  + ({"off": "never", "matrix": "when a cell allows it, else asking you",
                      "swarm": "freely unless blocked"}.get(rest[1].lower(), "as the Default company says")))
            return
        from .policy import team_talk
        print(f"  Default company (every agent): {team_talk(cfg)}")
        for c in co.companies(cfg):
            own = _fab.talk_mode_of(cfg, c["id"]) if c.get("id") else ""
            m = _fab.matrix(store, cfg, c["id"]) if c.get("id") else {"cells": {}}
            print(f"  {c['name']:<22} {own or 'as the Default company'}"
                  + (f", {len(m['cells'])} cell{'' if len(m['cells']) == 1 else 's'} of its own" if m["cells"] else ""))
            for k, v in sorted(m["cells"].items()):
                print(f"      {k.replace('>', ' → ')}: {'allow' if v == 'allow' else 'block'}")
        print("\n  bento company talk COMPANY off|matrix|swarm|default"
              "\n  bento company talk COMPANY ASKER ANSWERER allow|block|default")
        return
    if a == "permissions":
        # bento company permissions agent|department   who decides who may ask whom
        m = co.dept_matrix(cfg, store)
        if not rest or rest[0] not in co.PERMISSION_MODES:
            print(f"Who may ask whom is decided per {m['mode']}.")
            if m["mode"] == "department":
                print("  colleagues in one department may ask each other")
                for k, v in sorted(m["cells"].items()):
                    print(f"  {k.replace('>', ' → ')}: {'allow' if v == 'allow' else 'block'}")
                print("  every other pair of departments: ask, swarm or vote, as the team's talk says")
            print("  bento company permissions agent|department · bento company allow|block|ask DEPT DEPT")
            return
        if up:
            d = _api_call(port, "/api/company/permissions", "PUT", {"mode": rest[0]})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            try:
                co.set_permission_mode(cfg, store, rest[0])
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            _cfgmod.save_config(cfg)
        print(f"✓ who may ask whom is decided per {rest[0]}.")
        return
    if a in ("allow", "block", "ask"):
        # bento company allow SALES FINANCE   Sales may ask Finance (department level)
        if len(rest) < 2:
            print(f"  bento company {a} DEPARTMENT DEPARTMENT   (the first asks, the second answers)")
            sys.exit(2)
        eff = {"allow": "allow", "block": "deny", "ask": "ask"}[a]
        if up:
            d = _api_call(port, "/api/team/matrix", "PUT",
                          {"level": "department", "from": rest[0], "to": rest[1], "effect": eff})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            try:
                co.set_dept_cell(cfg, store, rest[0], rest[1], eff)
            except KeyError as e:
                print(f"✗ there is no department called {e.args[0]}")
                sys.exit(1)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
        print(f"✓ {rest[0]} → {rest[1]}: {a}"
              + ("" if co.permission_mode(cfg) == "department" else
                 ". This counts once the company decides per department: "
                 "bento company permissions department"))
        return
    if a == "kit":
        # bento company kit SALES                       what teams like Sales commonly use
        # bento company kit SALES crm=hubspot --yes     give it to Sales (every person in it)
        if not rest:
            print("  bento company kit DEPARTMENT [QUESTION=ANSWER ...] [--yes]")
            sys.exit(2)
        dept = next((x for x in co.departments(cfg, store) if x["name"].lower() == rest[0].lower()), None)
        if not dept:
            print(f"✗ there is no department called {rest[0]}")
            sys.exit(1)
        answers = dict(x.split("=", 1) for x in rest[1:] if "=" in x)
        offer = co.recommend(dept, answers)
        print(f"{dept['name']}: what teams like it commonly use ({offer['kind']})")
        for q in offer["questions"]:
            opts = " | ".join(f"{v}" for v, _ in q["options"])
            print(f"  {q['ask']}  {q['id']}={offer['answers'][q['id']]}   ({opts})")
        print(f"  tools:   {', '.join(offer['tools']) or '-'}")
        print(f"  skills:  {', '.join(s['name'] for s in offer['skills']) or '-'}")
        print("  servers: " + (", ".join(f"{m['name']} ({m['why']})" for m in offer["mcp"]) or "-"))
        if not getattr(args, "yes", False):
            print(f"\n  give it to {dept['name']}: bento company kit \"{dept['name']}\" "
                  + " ".join(f"{k}={v}" for k, v in offer["answers"].items()) + " --yes")
            print("  servers are never installed by a kit: set each one up in the Store, under Connectors with its own key.")
            return
        kit = {"tools": offer["tools"], "skills": [s["id"] for s in offer["skills"]],
               "mcp": [m["id"] for m in offer["mcp"]]}
        if up:
            d = _api_call(port, "/api/company/kit", "POST", {"department": dept["name"], "kit": kit})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            d = co.apply_kit(cfg, store, dept["name"], kit)
            _cfgmod.save_config(cfg)
        print(f"✓ {dept['name']}: {len(kit['tools'])} tools and {len(kit['skills'])} skills for "
              f"{len(d.get('agents') or [])} agents; {len(d.get('skills_made') or [])} new skills.")
        for m in (d.get("kit") or {}).get("mcp") or []:
            if not m.get("added"):
                print(f"  set up {m['name']} in the Store, under Connectors ({m['why']})")
        return
    if a == "code":
        # bento company code                     who can run Python
        # bento company code RESEARCH on|off     Research's people can run Python (asked each time)
        if not rest:
            for s in co.stats(cfg, store):
                print(f"  {s['name']:<16} {dict(all='runs code', some='some of it runs code', none='read-only').get(s.get('code'), s.get('code'))}")
            print("  bento company code DEPARTMENT on|off   (each run asks you)")
            return
        on = len(rest) > 1 and rest[1].lower() in ("on", "yes", "true", "1")
        if len(rest) < 2 or rest[1].lower() not in ("on", "off", "yes", "no", "true", "false", "1", "0"):
            print("✗ say on or off: bento company code DEPARTMENT on|off")
            sys.exit(1)
        if up:
            d = _api_call(port, "/api/company/code", "PUT", {"department": rest[0], "on": on})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            try:
                d = co.set_code(cfg, store, rest[0], on)
            except KeyError as e:
                print(f"✗ there is no department called {e.args[0]}")
                sys.exit(1)
        print(f"✓ {d.get('department') or rest[0]} " + ("can run Python now. You're asked each time it does."
                                                        if on else "can't run code now."))
        return
    if a == "hands":
        # bento company hands                    each department's executor
        # bento company hands SALES research     Sales works with the 'research' executor
        # bento company hands SALES own          each agent's own again
        if not rest:
            for s in co.stats(cfg, store):
                print(f"  {s['name']:<16} {s.get('hands') or 'each agent’s own'}")
            print("  bento company hands DEPARTMENT EXECUTOR|own   (bento hands lists the executors)")
            return
        prof = "" if len(rest) < 2 or rest[1].lower() in ("own", "none", "-") else rest[1]
        if up:
            d = _api_call(port, "/api/company/hands", "PUT", {"department": rest[0], "hands": prof})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
        else:
            try:
                co.set_hands(cfg, store, rest[0], prof)
            except KeyError as e:
                print(f"✗ there is no department called {e.args[0]}")
                sys.exit(1)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            _cfgmod.save_config(cfg)
        print(f"✓ {rest[0]} " + (f"works with the '{prof}' executor." if prof
                                  else "people each use their own executor."))
        return
    if a == "chain":
        # bento company chain                 every department's line of bosses
        # bento company chain TECH OPS|lead   Tech reports to Ops (or to the lead)
        if len(rest) >= 2:
            body = {"department": rest[0], "reports_to": " ".join(rest[1:])}
            if up:
                d = _api_call(port, "/api/company/reports", "PUT", body)
                if d.get("error"):
                    print(f"✗ {d['error']}")
                    sys.exit(1)
            else:
                from . import office as _office
                cur = _office.current(cfg)
                boss = body["reports_to"]
                if boss.lower() in ("lead", "@agent", co.lead_name(cfg).lower()):
                    boss = ""
                depts = [dict(x) for x in cur["departments"]]
                hit = next((x for x in depts if x["name"].lower() == rest[0].lower()), None)
                if not hit:
                    print(f"✗ there is no department called {rest[0]}")
                    sys.exit(1)
                hit.pop("reports_to", None)
                if boss:
                    hit["reports_to"] = boss
                try:
                    _office.save(cfg, store, {"departments": depts})
                except ValueError as e:
                    print(f"✗ {e}")
                    sys.exit(1)
                _cfgmod.save_config(cfg)
                co.record(store, f"{hit['name']} reports to {boss or co.lead_name(cfg)} "
                                 f"(from the terminal)")
            cfg, store = _open_store(getattr(args, "user", ""))
        depts = co.departments(cfg, store)
        if not depts:
            print("No departments yet: bento company setup \"what your company does\"")
            return
        mode = co.review_mode(cfg)
        for d in depts:
            gates = co.chain(cfg, store, d["name"], "lead" if mode == "off" else mode)
            line = " → ".join(g["who"] or f"(nobody in {g['department']})" for g in gates)
            print(f"  {d['name']:<14} reports to {d.get('reports_to') or co.lead_name(cfg):<12} "
                  f"sign-off: {line}")
        if mode == "off":
            print("\nSign-off is off, so this is the line work WOULD go up: "
                  "bento company review lead")
        return
    if a == "check":
        if not rest:
            print("bento company check RUN   (the run id from `bento company`)")
            sys.exit(2)
        if not _server_answers(port):
            print("✗ Bento is not running here. The auditor works in the server: "
                  "start it with `bento serve`.")
            sys.exit(1)
        d = _api_call(port, "/api/company/audit", "POST", {"run_id": rest[0]})
        if d.get("error"):
            print(f"✗ {d['error']}")
            sys.exit(1)
        print(f"▶ the auditor is checking {d['department']}'s task · run {d['run_id']}\n"
              f"  bento company   shows the verdict when it is done")
        return
    if a == "templates":
        for c in co.catalogue():
            print(f"  {c['id']:<10} {c['label']:<10} {c['mandate']}")
            print(f"  {'':<10} {', '.join(p['name'] + (' (head)' if p['lead'] else '') for p in c['people'])}")
        return
    if a == "setup":
        desc = " ".join(rest).strip()
        ids = [x.strip().lower() for x in (getattr(args, "departments", "") or "").split(",") if x.strip()]
        bad = [x for x in ids if x not in co.DEPARTMENTS]
        if bad:
            print(f"✗ not in the catalogue: {', '.join(bad)} (bento company templates)")
            sys.exit(2)
        if len(desc) < 3 and not ids:
            print('say what the company does:  bento company setup "a coffee subscription startup"')
            sys.exit(2)
        talk = not getattr(args, "no_talk", False)
        # a company opened with `bento company new --objective` keeps it for its setup
        goal = ((getattr(args, "objective", "") or "").strip()
                or (co.objective(cfg) if not co.departments(cfg, store) else ""))
        if up:
            d = _api_call(port, "/api/company/draft", "POST",
                          {"description": desc, "departments": ids, "talk": talk, "objective": goal})
            if d.get("error"):
                print(f"✗ {d['error']}")
                sys.exit(1)
            plan, pv, how = d["plan"], d["preview"], (f"designed by {d['who']}" if d["how"] == "brain"
                                                      else d.get("said") or "from the catalogue")
        else:
            import asyncio as _aio
            from . import executors as _ex
            from . import tools as _tools
            names = [t["name"] for t in _tools.TOOL_SCHEMAS]
            plan, how = {}, ""
            if len(desc) >= 3 and not getattr(args, "words", False):
                system, prompt = co.design_prompt(desc, names, goal)
                raw, who = _aio.run(_ex.ask_once(cfg, system, prompt, timeout=240))
                plan, _ = co.read_plan(raw, names) if raw else ({}, [])
                how = f"designed by {who}" if plan else ""
            if not plan:
                raw_plan = co.from_words(desc, ids)
                if goal:
                    raw_plan["work"] = co.work_from_words(goal, raw_plan["departments"])
                plan, _ = co.normalize(raw_plan, names)
                how = ("filled in from the catalogue, as asked" if getattr(args, "words", False) else
                       "nothing answered, so this was filled in from the catalogue" if _ex.has_brain(cfg)
                       else "no brain is set up, so this was filled in from the catalogue")
            if goal:
                plan["company"]["objective"] = goal
                if "work" not in plan:
                    plan["work"] = co.work_from_words(goal, plan["departments"])
            if not plan["company"].get("name") and co.profile(cfg).get("name"):
                plan["company"]["name"] = co.profile(cfg)["name"]
            from . import accounts as _acc
            accts = {k: bool(v.get("ready")) for k, v in _acc.readiness(cfg).items()}
            pv = co.preview(cfg, store, plan, accts, talk=talk)
        print(f"  {how[0].upper() + how[1:]}." if how else "")
        show_plan(pv)
        if not pv["fits"]:
            sys.exit(1)
        if not getattr(args, "yes", False):
            try:
                ok = input("\n  Set this up? [y/N] ").strip().lower() in ("y", "yes")
            except EOFError:
                ok = False
            if not ok:
                print("  Nothing was changed.")
                return
        if up:
            rep = _api_call(port, "/api/company/apply", "POST", {"plan": plan, "talk": talk})
            if rep.get("error"):
                print(f"✗ {rep['error']}")
                sys.exit(1)
        else:
            try:
                rep = co.apply(cfg, store, plan, accts, talk=talk)
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(1)
            _cfgmod.save_config(cfg)
            co.record(store, f"company set up from the terminal: {', '.join(rep['departments'])}")
        print(f"\n✓ {len(rep['departments'])} departments, {len(rep['made'])} agents made"
              + (f", {len(rep['joined'])} joined as they were" if rep["joined"] else "")
              + f", {rep['talk_cells']} talk cells.")
        for e in rep.get("errors") or []:
            print(f"  ✗ {e}")
        print("  Each department has a desk (a mission), off until you switch it on in Missions.")
        wk = rep.get("work") or {}
        if wk.get("missions") or wk.get("tasks"):
            print(f"  For the objective: {len(wk.get('missions') or [])} missions "
                  f"({wk.get('scheduled', 0)} on a schedule, all off) and {wk.get('tasks', 0)} "
                  f"tasks to start (bento company todo).")
        if rep.get("try"):
            print(f"  {rep['try']}")
            first = rep["departments"][0] if rep["departments"] else ""
            print(f"    bento company task {first} \"…\"")
        return
    if a == "task":
        if len(rest) < 2:
            print('bento company task DEPARTMENT "what to do"')
            sys.exit(2)
        if not _server_answers(port):
            print("✗ Bento is not running here. A department's work runs in the server: "
                  "start it with `bento serve`.")
            sys.exit(1)
        d = _api_call(port, "/api/company/task", "POST",
                      {"department": rest[0], "task": " ".join(rest[1:]), "surface": "cli"})
        if d.get("error"):
            print(f"✗ {d['error']}")
            sys.exit(1)
        print(f"▶ {rest[0]} is on it · run {d['run_id']}\n  bento flow show {d['run_id']}")
        return
    if a == "name" and rest:
        cur = dict(cfg.get("company") or {})
        cur["name"] = " ".join(rest)[:48]
        cfg["company"] = cur
        _cfgmod.save_config(cfg)
        co.record(store, f"company renamed: {cur['name']}")
        print(f"✓ the company is called {co.profile(cfg)['name']}")
        return
    print("bento company [show|templates|setup|task|name|objective|todo|start|folders|audit|review|"
          "chain|check|companies|new|open|drop]")
    sys.exit(2)


def _wifi_cli(args):
    """`bento wifi`: the same as the kiosk's Wi-Fi panel (wifi.py), for a screen with no kiosk
    or a terminal over SSH. The password is asked without echo, or read from stdin; never argv."""
    import getpass
    from . import wifi
    from .memory import Store
    why = wifi.available()
    if why:
        sys.exit("  " + why)
    if args.action == "status":
        st = wifi.status()
        w = st.get("wifi") or {}
        on = (f"on {w.get('connection')}" + (f" ({w['signal']}%)" if w.get("signal") is not None else "")
              if w.get("state") == "connected" else "Wi-Fi not connected")
        print(f"  {'✓ online' if st['online'] else '✗ not online'} · {on}" + (" · wired" if st.get("wired") else ""))
        return
    if args.action == "list":
        for n in wifi.networks():
            print(f"  {'●' if n['in_use'] else ' '} {n['signal']:>3}%  {'🔒' if n['secure'] else '  '} {n['ssid']}")
        return
    if not args.ssid:
        sys.exit("  bento wifi join NAME   (bento wifi list shows what is in range)")
    pw = ""
    if not args.open:
        pw = sys.stdin.readline().rstrip("\n") if args.password_stdin else getpass.getpass(f"  Password for {args.ssid}: ")
    try:
        got = wifi.connect(args.ssid, pw)
    except ValueError as e:
        sys.exit(f"  ✗ {e}")
    finally:
        pw = ""
    try:
        Store().audit_add(principal_kind="user", principal_id="", surface="cli", action="wifi.join",
                          resource=f"wifi:{got['ssid']}", effect="allow", rule="person", outcome="ok",
                          reason=f"joined {got['ssid']}")
    except Exception:
        pass
    print(f"  ✓ joined {got['ssid']}; it joins again on its own at the next start")


def _screen_cli(args):
    """`bento screen`: Bento on this machine's own screen when it starts (screen.py). `on`
    shows every change first and asks; `run` and `wait` are what the unit or the desktop's
    autostart start, not something a person types."""
    from . import config as _cfgmod
    from . import screen as scr
    from .memory import Store
    cfg = _cfgmod.load_config()
    a = args.action

    def ledger(action, reason):
        try:
            Store().audit_add(principal_kind="user", principal_id="", surface="cli", action=action,
                              resource="screen:this", effect="allow", rule="person", outcome="ok", reason=reason)
        except Exception:
            pass
    if a == "run":
        return scr.run(cfg)
    if a == "wait":
        scr.wait(cfg)
        return
    st = scr.status(cfg)
    if a == "status":
        print("  " + st["words"])
        if st["road"]:
            print(f"  {st['why']}.")
            print(f"  screens plugged in: {', '.join(st['screens']) or 'none'}")
            if st["missing"]:
                print(f"  needs: {', '.join(st['missing'])} (`bento screen on` installs them, after asking)")
            if not st["on"]:
                print("  turn it on:  bento screen on")
        return
    if a == "off":
        got = scr.disable(cfg, say=lambda ln: print("  " + ln))
        ledger("screen.off", "removed " + (", ".join(got["removed"]) or "nothing"))
        if got["needs"]:
            print(f"  ✗ {got['error']}. To finish, run:")
            for c in got["needs"]:
                print("    " + c)
            sys.exit(1)
        print("  ✓ Bento no longer opens on this screen at start")
        if scr.close_now():
            print("  ✓ and it is closed there now")
        return
    if not st["road"]:
        sys.exit("  " + st["why"])
    if st["on"] and not st["missing"]:
        print("  " + st["words"])
        if scr.open_now(cfg):
            print("  ✓ and it is opening there now")
        return
    print(f"  {st['why']}.\n\n  This will:")
    for step in scr.plan(cfg):
        print(f"    {step['title']}{' (as root)' if step['root'] else ''}: {step['why']}\n      {step['runs']}")
    if not args.yes:
        try:
            if input("\n  Go ahead? (y/n) ").strip().lower()[:1] != "y":
                return
        except EOFError:
            sys.exit("\n  Nobody answered, so nothing changed. `bento screen on --yes` skips the question.")
    got = scr.enable(cfg, say=lambda ln: print("    " + ln))
    if not got["ok"]:
        ledger("screen.failed", got["error"])
        print("  ✗ " + got["error"])
        for c in got["needs"]:
            print("    " + c)
        sys.exit(1)
    ledger("screen.on", "ran " + ", ".join(got["done"]))
    print("  ✓ " + scr.status(cfg)["words"])
    if scr.open_now(cfg):
        print("  ✓ and it is opening there now")
    if got.get("mic"):
        print(f"  ! {got['mic']}. To allow it ahead, run:")
        for c in got["needs"]:
            print("    " + c)


def _faces_cli(cfg, rest):
    """`bento face faces`: what this screen can wear (faces.py), and which it wears."""
    from . import config as _cfgmod
    from . import faces as facesmod
    try:
        if rest[:1] == ["use"] and len(rest) > 1:
            facesmod.use(cfg, rest[1])
            _cfgmod.save_config(cfg)
        elif rest[:1] == ["add"] and len(rest) > 3:
            face, dropped = facesmod.save(cfg, {"name": rest[1], "layout": rest[2],
                                                "widgets": [w.strip() for w in rest[3].split(",")]})
            facesmod.use(cfg, face["id"])
            _cfgmod.save_config(cfg)
            if dropped:
                print("  left out: " + ", ".join(dropped))
        elif rest[:1] == ["remove"] and len(rest) > 1:
            if not facesmod.delete(cfg, rest[1]):
                sys.exit(f"  ✗ no face of your own called '{rest[1]}' (the built-in ones stay)")
            _cfgmod.save_config(cfg)
    except ValueError as e:
        sys.exit(f"  ✗ {e}")
    st = facesmod.state(cfg)
    print("  Faces for this machine's screen (◐ or a swipe changes them there):")
    for f in st["faces"]:
        on = "●" if f["id"] == st["current"] else " "
        print(f"   {on} {f['id']:<12} {f['name']:<14} {f['layout']:<8} {', '.join(f['widgets'])}")
    print("\n  Widgets: " + ", ".join(w["id"] for w in st["widgets"]) + ", or app:<id> for one of your apps.")
    print("  bento face faces use ID · add NAME LAYOUT W1,W2 · remove ID")


def _voiceprint_cli(cfg, rest):
    """`bento face print`: a voice print from a terminal (voiceprint.py). It is the print of
    whoever owns this home: on a machine with accounts each person records theirs on the
    screen, signed in, because a terminal has no sign-in and a print must not be made for
    somebody else."""
    from . import config as _cfgmod
    from . import hearing, users as _users, voiceprint
    if _users.enabled():
        sys.exit("  This machine has accounts, and a voice print is each person's own. Record it on the "
                 "screen while signed in: Settings → Voice → Listening.")
    home = _cfgmod.AGENTOS_HOME
    a = (rest[0].lower() if rest else "status")

    def show():
        st = voiceprint.status(cfg, home)
        print(f"  {st['line']}")
        print(f"  recordings: {st['samples']} of {st['need']}" + ("   only your voice wakes it" if st["only"] and st["enrolled"] else ""))
    if a == "status":
        return show()
    if a == "install":
        from . import setup_tui
        setup_tui._offer_component(voiceprint.COMPONENT)
        return show()
    if a == "forget":
        print("  deleted" if voiceprint.forget(home) else "  there was no voice print")
        cfg["voiceprint"] = {"only": False}
        return _cfgmod.save_config(cfg)
    if a == "only":
        on = (rest[1].lower() if len(rest) > 1 else "") in ("on", "yes", "true", "1")
        if on and not voiceprint.enrolled(home):
            sys.exit("  Record your voice first: bento face print record")
        cfg["voiceprint"] = {"only": on}
        _cfgmod.save_config(cfg)
        return show()
    if a != "record":
        sys.exit("  bento face print [install | record [FILE.wav] | only on|off | forget]")
    if not voiceprint.ready():
        sys.exit("  " + voiceprint.why_not())
    files = rest[1:]
    try:
        if files:
            for f in files:
                got = voiceprint.enroll(home, Path(f).expanduser().read_bytes())
                print(f"  ✓ {f}: {got['samples']} of {got['need']}")
        else:
            if not hearing.recorder():
                sys.exit("  There is no recorder here (arecord, rec or parecord). Give recordings instead: "
                         "bento face print record one.wav two.wav three.wav")
            word = (cfg.get("agent_name") or "Bento")
            while not voiceprint.enrolled(home):
                input(f"  Press Enter, then say “{word}, good morning.” ")
                print("  ● listening for 4 seconds…")
                try:
                    got = voiceprint.enroll(home, hearing.record(4))
                except (voiceprint.PrintError, hearing.HearError) as e:
                    print(f"  {e}")
                    continue
                print(f"  ✓ {got['samples']} of {got['need']}")
    except voiceprint.PrintError as e:
        sys.exit(f"  {e}")
    except OSError as e:
        sys.exit(f"  could not read that file ({e})")
    if voiceprint.enrolled(home):
        cfg["voiceprint"] = {"only": True}
        _cfgmod.save_config(cfg)
    show()


def _face_cli(args):
    """`bento face` — this machine's own screen: one agent drawn, and the kiosk face.

    The settings are the machine's (face.py), so this writes the machine's config
    directly and works with the server down. What a terminal cannot have is the face
    itself: the kiosk is a page on the attached screen, and this says so.
    """
    from . import config as _cfgmod
    from . import face as facemod
    from . import hearing
    cfg = _cfgmod.load_config()
    if args.action == "faces":
        return _faces_cli(cfg, list(args.args or []))
    if args.action == "print":
        return _voiceprint_cli(cfg, list(args.args or []))
    a, rest = args.action, [x.lower() for x in (args.args or [])]
    val = rest[0] if rest else ""
    if a in ("show", "status"):
        print("  " + facemod.describe(cfg))
        print("  " + hearing.status(cfg)["line"])
        h = facemod.heard(cfg)
        if h:
            print(f"  Last heard its wake word: “{h.get('text')}” ({h.get('engine')}). `bento face test` checks again.")
        else:
            print("  It has not heard its wake word yet. `bento face test` checks the microphone.")
        print("  The kiosk face shows on the screen plugged into this machine. A terminal has no office"
              "\n  to draw, so here you only set it.")
        return
    if a == "hear":
        if val not in hearing.ENGINES:
            sys.exit("  speech is understood by one of " + ", ".join(hearing.ENGINES))
        cfg.setdefault("speech", {}).setdefault("hear", {})["engine"] = val
        ok, msg = True, hearing.status(cfg)["line"]
    elif a == "buddy":
        ok, msg = facemod.set_face(cfg, buddy=val or "?")
    elif a == "kiosk":
        if val not in ("on", "off"):
            sys.exit("  bento face kiosk on | off")
        ok, msg = facemod.set_face(cfg, kiosk=val == "on")
    elif a == "wake":
        ok, msg = facemod.set_face(cfg, wake=val or "?")
    elif a == "word":
        ok, msg = facemod.set_face(cfg, wake_word=" ".join(args.args or []))
    elif a == "test":
        # the voice step on its own: record here, understand here, look for the wake word
        from . import setup_tui
        from .memory import Store
        setup_tui._step_voice(cfg, Store())
        return
    else:
        sys.exit("  bento face [show | buddy auto|on|off | kiosk on|off | wake name|always | "
                 "word [WAKE WORD] | test | hear ENGINE]")
    if not ok:
        sys.exit("  " + msg)
    _cfgmod.save_config(cfg)
    try:
        from .memory import Store
        facemod.record(Store(), f"{a} {val} (terminal)")
    except Exception:
        pass
    print("  " + msg)
    print("  A running server picks this up when it restarts. Settings → Appearance changes it live.")


def _pool_cli(args):
    """`bento pool` — this machine's community of machines (pool.py), in a terminal.

    Everything the Settings group does, with the server up or down: the community is two
    files under the teamlink home, and joining or handing out work is a call over a link
    this machine already holds. A running server reads the files fresh, so it sees a
    change at once; only "think with the leader's brain" edits the config, which a
    running server picks up when it restarts.
    """
    from . import config as _cfgmod
    from . import pool as poolmod
    from .memory import Store
    cfg = _cfgmod.load_config()
    a, rest = args.action, list(args.args or [])
    val = " ".join(rest).strip()

    def show():
        v = poolmod.view(cfg)
        print("  " + v["line"])
        if v["pool"]:
            print(f"  term {v['term']} · {v['notes']} shared note{'' if v['notes'] == 1 else 's'}"
                  + (" · this machine may lead" if v["lead_ok"] else " · this machine may not lead"))
            for m in v["machines"]:
                cap = m.get("cap") or {}
                seen = ("here" if m.get("here") else "up" if m.get("alive") else
                        f"last heard {m['seen']}s ago" if m.get("seen") is not None else "not heard yet")
                print(f"    {'★' if m.get('role') == 'leader' else '·'} {m['name']:<18} {m.get('state', ''):<8} "
                      f"{seen:<22} {cap.get('ram_mb', 0)} MB, {cap.get('cores', 0)} cores"
                      + (f", {cap.get('board')}" if cap.get("board") else ""))
        if v.get("note"):
            print("  last problem: " + v["note"])

    def run(coro):
        return asyncio.run(coro)

    try:
        if a in ("show", "status"):
            return show()
        if a == "create":
            poolmod.create(cfg, val)
            return show()
        if a == "join":
            if not rest:
                sys.exit("  bento pool join LINKED-MACHINE   (link the two machines first: bento link request)")
            run(poolmod.join(cfg, rest[0]))
            d = poolmod.load()
            store = Store()
            poolmod.grant_work(store, d["pool"]["id"], d["pool"]["name"])
            poolmod.ensure_worker(store)
            if getattr(args, "brain", False) or not poolmod.has_brain(cfg):
                poolmod.set_use_brain(cfg, True)
                _cfgmod.save_config(cfg)
                print("  This machine will think with the leader's brain (restart the server to use it now).")
            return show()
        if a == "vouch":
            if not rest:
                sys.exit("  bento pool vouch MACHINE [off]")
            off = rest[-1] == "off" and len(rest) > 1
            try:
                e = poolmod.set_vouch(" ".join(rest[:-1] if off else rest), not off)
            except ValueError as err:
                sys.exit(f"  {err}")
            print(f"  {e.get('name')} {'may not' if off else 'may'} take over if the leader goes.")
            return show()
        if a in ("approve", "remove"):
            if not val:
                sys.exit(f"  bento pool {a} MACHINE")
            e = (poolmod.approve if a == "approve" else poolmod.remove)(Store(), val)
            print(f"  {e.get('name')} {'is in' if a == 'approve' else 'was removed'}.")
            return show()
        if a == "leave":
            d = poolmod.load()
            store = Store()
            if d.get("pool"):
                store.revoke_grants_for("pool", d["pool"]["id"], source="pool")
            if d.get("role") == "leader":
                poolmod.drop_leader_grants(store, d)
            r = run(poolmod.leave(cfg))
            _cfgmod.save_config(cfg)
            print("  Left the community." if r["left"] else "  This machine was not in a community.")
            return
        if a in ("lead", "brain"):
            if val not in ("on", "off"):
                sys.exit(f"  bento pool {a} on | off")
            if a == "lead":
                if val == "on" and not poolmod.has_brain(cfg):
                    sys.exit("  to lead, this machine needs a brain of its own (a model with a key, or a local model)")
                poolmod.set_lead_ok(val == "on")
            else:
                if val == "on" and poolmod.load().get("role") != "member":
                    sys.exit("  only a member thinks with its leader's brain")
                poolmod.set_use_brain(cfg, val == "on")
                _cfgmod.save_config(cfg)
            return show()
        if a == "pin":
            d = poolmod.load()
            if d.get("role") != "leader":
                sys.exit("  only the leader chooses who leads next")
            e = poolmod._find_member(d, val) if val and val != "auto" else None
            if val and val != "auto" and not (e and poolmod.eligible(e)):
                sys.exit("  that machine may not lead (it needs a brain and its own admin's yes)")
            d["pin"] = e["fp"] if e else ""
            poolmod.save(d)
            print(f"  {e['name']} leads next." if e else "  The most capable machine leads next.")
            return
        if a == "notes":
            for r in poolmod.notes_search(val, limit=50):
                print(f"  [{r['id']}] ({r.get('machine') or '?'}) {r['content']}")
            return
        if a == "share":
            from . import teamlink
            got = poolmod.note_add(val, machine=teamlink.machine_name(cfg), agent="you")
            print(f"  shared (note {got['id']})" + ("" if got["shared"] else ", sent on the next heartbeat"))
            return
        if a == "forget":
            print("  forgotten" if poolmod.note_forget(val) else "  no such note")
            return
        if a == "task":
            if not rest:
                sys.exit('  bento pool task "first piece" "second piece" ...')
            res = run(poolmod.Pool(cfg=lambda: cfg, store=Store, pdp=lambda: None).hand_out(rest))
            for r in res:
                print(f"\n  ## {r['machine']}{'' if r['ok'] else ' (could not)'}\n  {r['text']}")
            return
        if a in ("discover", "machines", "enable", "ignore", "key", "keys", "wait", "enroll",
                 "zero", "standard", "hub", "mind"):
            return _provision_cli(args, cfg, a, rest, val, run)
        if a in ("devices", "install", "sshkey", "sdcard"):
            return _devices_cli(args, cfg, a, rest, run)
    except ValueError as e:
        sys.exit("  " + str(e))
    sys.exit("  bento pool [status | create NAME | join MACHINE [--brain] | approve M | remove M | leave"
             " | lead on|off | brain on|off | pin MACHINE|auto | notes [Q] | share TEXT | forget ID | task PIECE..."
             " | discover | enable MACHINE... [--code N] | ignore M | key [LABEL] [--auto] | keys"
             " | wait [on|off|auto] | enroll KEY | zero [--tailscale-key K] | standard [set FILE] | hub ADDR,..."
             " | mind [ZERO] [--soul FILE]]")


def _ssh_says(e) -> str:
    """A refused login for the terminal. A changed host key (a reformatted machine) says both
    fingerprints and the command that forgets the old one."""
    from . import remoteinstall as ri
    if isinstance(e, ri.NewKey):
        return (f"  {e}.\n  If that is the key it should have: "
                f"bento network trust {e.host} {e.seen}" + (f" --port {e.port}" if e.port != 22 else ""))
    if not isinstance(e, ri.KeyChanged):
        return "  " + str(e)
    f = e.facts()
    return (f"  {e}\n  Old key:       {f['old'] or 'unknown'}\n  It now shows:  {f['new'] or 'not read'}"
            f"\n  If you reformatted it: bento network rekey {e.host}")


def _network_cli(args):
    """Settings → Network from a terminal: every machine Bento knows on this network
    (inventory.py), whether each is secure, securing one (harden.py) and removing what ties
    it to this machine. Works with the server down, except a link, which the server ends."""
    import asyncio
    import getpass
    from . import harden
    from . import inventory as inv
    from . import remoteinstall as ri
    from . import config as _cfgm
    from . import hostfirewall as _fw
    from .memory import Store
    a, rest = args.action, list(args.args or [])

    def ledger(action, resource, reason):
        try:
            Store().audit_add(principal_kind="user", principal_id="", surface="cli", action=action,
                              resource=resource, effect="allow", rule="person", outcome="ok", reason=reason)
        except Exception:
            pass

    def password():
        if args.password_stdin:
            return sys.stdin.readline().rstrip("\n")
        if args.key_only:
            return ""
        return getpass.getpass("  Password there (blank to use this machine's SSH key): ")

    def machine(required=True):
        if not rest:
            if required:
                sys.exit(f"  bento network {a} MACHINE (an address, a name or a MAC; see `bento network`)")
            return None
        r = inv.find(inv.rows(), rest[0])
        if r is None and a in ("check", "secure", "install", "letin", "rekey", "trust", "controls", "switch", "remove", "update"):
            return {"ip": rest[0], "mac": "", "display": rest[0], "user": "", "ssh": True, "ports": [22],
                    "connections": [], "key": rest[0]}
        if r is None:
            sys.exit(f"  no machine called {rest[0]} on the list")
        return r

    def port(r):
        try:
            return int((r.get("ports") or [22])[0]) if r.get("ssh") else 22
        except (TypeError, ValueError):
            return 22

    if a == "share":
        # devshare.py: a device is its owner's; another account sees it only when shared. At the
        # terminal there is no sign-in, so the owner is named (--as), as `pool zero --for` names one.
        from . import devshare
        from . import users as _users
        if len(rest) < 2:
            sys.exit("  bento network share DEVICE ACCOUNT ro|rw|off --as OWNER")
        owner_u = _users.get(getattr(args, "as_owner", "") or "") or _users.by_name(getattr(args, "as_owner", "") or "")
        if owner_u is None:
            sys.exit("  name the device's owner with --as ACCOUNT")
        lv = rest[2] if len(rest) > 2 else "ro"

        def store_for(uid):
            return Store(str(_users.home_for(uid) / "agentos.db"))
        try:
            got = devshare.set_share(rest[0], owner_u["id"], rest[1], lv, store_for)
        except (ValueError, LookupError) as e:
            sys.exit(f"  {e}")
        with contextlib.suppress(Exception):
            store_for(owner_u["id"]).audit_add(
                principal_kind="user", principal_id="", surface="cli", action="device.share",
                resource=f"device:{rest[0].lower()}/*", effect="allow", rule="person", outcome="ok",
                reason=f"{rest[0]} " + (f"shared with {got['account']} ({got['level']})" if got["level"]
                                        else f"no longer shared with {got['account']}"))
        if got["level"]:
            print(f"  ✓ {rest[0]} is shared with {got['account']}: they {devshare.WORDS[got['level']]}.")
        else:
            print(f"  ✓ {rest[0]} is no longer shared with {got['account']}.")
        return
    if a in ("look", "install"):
        from . import config as _cfgmod
        cfg = _cfgmod.load_config()
        if a == "look":
            return _devices_cli(args, cfg, "devices", [], asyncio.run, verb="network")
        r = machine()
        if r.get("ssh_off"):
            sys.exit("  " + r["ssh_off"])
        return _devices_cli(args, cfg, "install", [r["ip"]], asyncio.run, port=port(r),
                            user=args.user or r.get("user") or "")
    if a == "ties":
        return _ties_cli(rest)
    if a == "hardware":
        return _hardware_cli(rest, args.check)
    if a in ("get", "set", "permit"):
        return _device_cli(a, rest, args)
    if a == "esp":
        return _esp_cli(rest, args)
    if a == "alarms":
        return _alarm_rules_cli(rest, args)
    if a == "company":
        return _device_company_cli(rest)
    if a == "board":
        # the Devices scene in a terminal: the running server holds the newest readings
        import json as _json
        import urllib.error
        import urllib.request
        from . import config as _cfgmod
        from . import devboard
        base = f"http://127.0.0.1:{_cfgmod.load_config().get('port', 8321)}"
        try:
            with urllib.request.urlopen(base + "/api/devices/board", timeout=10) as r:
                print(devboard.text(_json.loads(r.read() or b"{}")))
        except urllib.error.HTTPError as e:
            sys.exit("  this machine has accounts, so the board needs a sign-in: it is in Devices on the desktop"
                     if e.code == 401 else f"  the server said {e.code}")
        except Exception as e:
            sys.exit(f"  the live board comes from the running server, and it isn't answering at {base} ({e})")
        return
    if a == "readings":
        # Devices → Hardware → a sensor: what the hub kept of it (telemetry.py)
        from . import telemetry as _tm
        if len(rest) < 2:
            r = inv.find(inv.rows(), rest[0]) if rest else None
            if not r:
                sys.exit("  bento network readings MACHINE ITEM [--range day|week|month|quarter]")
            have = _tm.items(r["key"])
            print(f"  {r['display']} has readings for: " + (", ".join(have) or "nothing yet"))
            return
        r = inv.find(inv.rows(), rest[0])
        if not r:
            sys.exit(f"  no machine called {rest[0]} on the list")
        it = next((i for i in ((r.get("hardware") or {}).get("items") or []) if i["id"] == rest[1]), None)
        if not it:
            sys.exit(f"  {r['display']} has nothing called {rest[1]} (`bento network hardware {rest[0]}` lists them)")
        print(_tm.text(r["display"], rest[1], _tm.series(r["key"], rest[1], args.range), it.get("unit") or ""))
        return
    if a in ("map", "talks"):
        # Network & Teams → Maps (logical) and Team to agent mapping, for the owner of the links
        from . import ties as _ties
        from . import topology as _topo
        from . import teamlink as _tl
        cfg, store = _open_store(getattr(args, "for_", "") or "")      # --for ACCOUNT, on a machine with several
        if a == "map":
            print(_topo.text(_topo.logical(cfg, store, _ties.ties(None))))
            return
        if not rest:
            for t in _ties.ties(None):
                print(f"  {t['label']:<24} talks to {_ties.target_words(cfg, t['talks_to'])}")
            print("\n  `bento network talks LINK lead` or `bento network talks LINK DEPARTMENT [--company ID]`")
            return
        t = next((x for x in _ties.ties(None) if x["label"] == rest[0]), None)
        if not t:
            sys.exit(f"  no link called {rest[0]}")
        if len(rest) > 1:
            want = {"to": "lead"} if rest[1].lower() == "lead" else \
                {"to": "department", "company": getattr(args, "company", "") or "", "department": " ".join(rest[1:])}
            try:
                got = _ties.set_target(t["owner"], t["label"], want, cfg, store)
            except (ValueError, LookupError) as e:
                sys.exit(f"  {e}")
            ledger("link.target", f"link:{t['label']}", f"{t['label']} talks to {_ties.target_words(cfg, got)}")
        lk = next(x for x in _tl._load()["links"]
                  if x.get("label") == t["label"] and (x.get("owner") or "") == t["owner"])
        acc = _topo.access(cfg, store, lk)
        print(f"  {t['label']} talks to {acc['words']}")
        if acc.get("caution"):
            print(f"  ⚠ {acc['caution']}")
        print(f"  reaches: {', '.join(p['name'] for p in acc['reach']) or 'nobody'}")
        print(f"  also may ask: {', '.join(acc['asks']) or 'none of your agents directly'}")
        for g in acc["grants"]:
            print(f"  permission: {g['words']}")
        return
    if a == "events":
        # Devices → Events: the machine's own diary and ledger (the person's account is the page's)
        from . import devevents
        print(devevents.text(devevents.gather([Store()], who=",".join(rest), limit=60)))
        return
    if a == "list":
        every = inv.rows()
        rows = [r for r in every if not r.get("ignored")]
        hidden = [r for r in every if r.get("ignored")]
        tail = ("\n  Hidden: " + ", ".join(f"{r['display']} ({r['ip'] or r['key']})" for r in hidden)
                + "\n  `bento network show MACHINE` lists one again.") if hidden else ""
        if not rows:
            print("  Nothing listed yet. `bento network look` looks at the network." + tail)
            return
        sm = inv.summary(rows)
        print(f"  {sm['machines']} machine(s) · {sm['bento']} with Bento · {sm['secured']} secured\n")
        for r in rows:
            seen = "" if r["age"] is None else ("not heard for a week" if r["stale"] else
                                                f"heard {r['age'] // 60} min ago")
            print(f"  {r['display'][:22]:<22} {r['ip'] or '?':<15} {r['bento']:<10} {r['security_words']:<16} "
                  f"{(r['board'] or r['maker'] or '')[:24]:<24} {seen}")
            ties = ", ".join(c["words"] for c in r["connections"])
            if ties:
                print(f"  {'':<22} tied by {ties}")
        if tail:
            print(tail)
        fw = _fw.state(_cfgm.load_config())
        if fw["words"]:
            print(f"\n  ! {fw['words']}\n    `bento network firewall open` opens them.")
        return
    if a == "firewall":
        cfg = _cfgm.load_config()
        fw = _fw.state(cfg)
        sub = (rest[0] if rest else "").lower()
        if not fw["kind"]:
            print("  No firewall is on here (ufw or firewalld), so nothing to open.")
            return
        if sub == "open":
            got = _fw.open_ports(cfg)
            if not got["ok"]:
                print(f"  ✗ {got['error']}. Run:")
                for c in got["needs"]:
                    print("    " + c)
                sys.exit(1)
            _cfgm.save_config(cfg)
            ledger("network.firewall", "firewall:this", "opened " + ", ".join(
                f"{x['port']}/{x['proto']}" for x in fw["ports"]))
            print("  ✓ open: " + ", ".join(f"{x['port']}/{x['proto']}" for x in fw["ports"]))
            return
        if sub == "done":
            _fw.mark_opened(cfg)
            _cfgm.save_config(cfg)
            print("  Noted: you opened them.")
            return
        print(f"  {fw['kind']} is on here." + ("  The ports are open (opened from Bento)." if fw["opened"] else ""))
        for x in fw["ports"]:
            print(f"    {x['port']}/{x['proto']}: {x['for']}")
        if not fw["opened"]:
            print("  `bento network firewall open` opens them, or run:")
            for c in fw["commands"]:
                print("    " + c)
            print("  then `bento network firewall done`.")
        return
    def mine():
        """The person's own public key: --your-key FILE, else theirs in ~/.ssh on this machine."""
        if args.your_key:
            try:
                k = harden.your_key(Path(os.path.expanduser(args.your_key)).read_text())
            except OSError as e:
                sys.exit(f"  could not read {args.your_key}: {e.strerror}")
            if not k:
                sys.exit(f"  {args.your_key} is not an SSH public key (a .pub file)")
            return k
        return harden.local_key()

    if a == "letin":
        r = machine()
        user = args.user or r.get("user") or ""
        if not user:
            sys.exit("  which user logs in there? --user NAME")
        k = mine() if (args.your_key or not args.passwords_on) else ""
        if not k and not args.passwords_on:
            sys.exit("  nothing to let in: --your-key FILE (or a key in ~/.ssh here), or --passwords-on")
        print("  This will run there:")
        if k:
            print("    Let your own key in: " + k[:60] + "…")
        if args.passwords_on:
            print("    Turn password logins back on: " + harden.PASSWORDS_BACK[:70] + "…")
        if not args.yes and input("  Go ahead? (y/n) ").strip().lower()[:1] != "y":
            return
        try:
            got = asyncio.run(harden.let_in(r["ip"], user, password(), port(r), k, args.passwords_on))
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        inv.note_security(r["ip"], r.get("mac") or "", got["security"], user, by="cli")
        ledger("device.letin", f"device:{r['ip']}", f"{user}@{r['ip']}: {', '.join(got['done']) or 'nothing'}")
        if "yourkey" in got["done"]:
            print(f"  ✓ your key is on {r['display']}: ssh {user}@{r['ip']}")
        if "passwords_on" in got["done"]:
            print(f"  ✓ password logins are back on {r['display']}")
        return
    if a in ("controls", "switch", "remove", "update"):
        from . import devicectl
        from . import edgecode
        r = machine()
        which = (rest[1] if len(rest) > 1 else "").lower() if a == "switch" else ""
        want = (rest[2] if len(rest) > 2 else "").lower() if a == "switch" else ""
        if a == "switch" and (which not in devicectl.IDS or want not in ("on", "off")):
            sys.exit(f"  bento network switch MACHINE {{{'|'.join(devicectl.IDS)}}} on|off")
        if which == "code":
            # the hub's own permission: no login there
            labels = [lk["label"] for lk in r.get("links") or []]
            if not labels:
                sys.exit(f"  {r['display']} isn't linked to this computer, so there is nothing to allow")
            st_ = Store()
            for lb in labels:
                if want == "on":
                    edgecode.grant(st_, lb)
                else:
                    for g in st_.list_grants(principal_kind="team", principal_id=f"{lb}/*"):
                        if g.get("action") == edgecode.ACTION:
                            st_.revoke_grant(g["id"])
            ledger("device.switch", f"device:{r['ip']}", f"big code to the hub {want} for {', '.join(labels)}")
            print(f"  ✓ big code to the hub is {want} for {r['display']}")
            return
        user = args.user or r.get("user") or ""
        if not user:
            sys.exit("  which user logs in there? --user pi")
        pw = password()

        def show(st):
            print(f"  {r['display']}: " + ("Bento " + (st["version"] or "?") if st["installed"] else "no Bento")
                  + (" · its screen shows Bento now" if st.get("showing") else ""))
            if st["installed"]:
                for sw in devicectl.SWITCHES:
                    if sw["remote"]:
                        print(f"    {'●' if st[sw['id']] else '○'} {sw['title']}: {'on' if st[sw['id']] else 'off'}")
        try:
            if a == "controls":
                st = asyncio.run(devicectl.state(r["ip"], user, pw, port(r)))
                inv.note_controls(r["ip"], r.get("mac") or "", st, user, by="cli")
                ledger("device.controls", f"device:{r['ip']}", f"read {user}@{r['ip']}")
                show(st)
                return
            if a == "switch":
                st = asyncio.run(devicectl.state(r["ip"], user, pw, port(r)))
                print("  runs there: " + devicectl.command(which, want == "on", st["port"]))
                got = asyncio.run(devicectl.switch(r["ip"], user, pw, port(r), which, want == "on", st["port"]))
                inv.note_controls(r["ip"], r.get("mac") or "", got["state"], user, by="cli")
                took = bool(got["state"].get(which)) == (want == "on") and not (
                    which in ("screen", "running") and want == "off" and got["state"].get("showing"))
                ledger("device.switch", f"device:{r['ip']}", f"{which} {want} on {user}@{r['ip']}: "
                       + ("done" if took else "did not take"))
                show(got["state"])
                if not took:
                    sys.exit(f"  ✗ it is still {'off' if want == 'on' else 'on'} there"
                             + (f": {got['said']}" if got["said"] else ""))
                return
            if a == "update":
                before = asyncio.run(devicectl.state(r["ip"], user, pw, port(r)))["version"]
                print("  runs there: " + devicectl.UPDATE + "   (a Pi takes a few minutes)")
                got = asyncio.run(devicectl.update(r["ip"], user, pw, port(r)))
                inv.note_controls(r["ip"], r.get("mac") or "", got["state"], user, by="cli")
                ledger("device.update", f"device:{r['ip']}", f"updated {user}@{r['ip']}: {before} → {got['state']['version']}")
                for ln in got["said"]:
                    print("    " + ln)
                print(f"  {'✓' if got['ok'] else '✗'} {r['display']}: {before or '?'} → {got['state']['version'] or '?'}")
                if not got["ok"]:
                    sys.exit(1)
                return
            print("  This takes Bento off there and sets its ~/.agentos aside (never deleted), then\n"
                  "  ends what tied it to this computer. Installing it again sets it up as a new machine.")
            if not args.yes and input(f"  Remove Bento from {r['display']}? (y/n) ").strip().lower()[:1] != "y":
                return
            got = asyncio.run(devicectl.remove(r["ip"], user, pw, port(r)))
            inv.note_controls(r["ip"], r.get("mac") or "", got["state"], user, by="cli")
            ended = devicectl.end_ties(r)
            ledger("device.remove", f"device:{r['ip']}", f"removed Bento from {user}@{r['ip']}"
                   + (f" (its data set aside at {got['kept']})" if got.get("kept") else "")
                   + (f"; ended {', '.join(ended)}" if ended else ""))
            if got.get("kept"):
                print(f"  · its memory and settings are set aside there: {got['kept']}")
            for x in ended:
                print(f"  · ended: {x}")
            for x in got.get("left") or []:
                print(f"  ✗ still there: {x}")
            if not got["ok"]:
                sys.exit(f"  ✗ Bento is not fully removed from {r['display']}")
            print(f"  ✓ Bento removed from {r['display']}")
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        return
    if a in ("check", "secure"):
        r = machine()
        user = args.user or r.get("user") or ""
        if not user:
            sys.exit("  which user logs in there? --user pi")
        pw = password()
        try:
            c = asyncio.run(harden.check(r["ip"], user, pw, port(r)))
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        inv.note_security(r["ip"], r.get("mac") or "", c["done"], user, by="cli")
        for s_ in harden.STEPS:
            shown = "✓" if c["done"][s_["id"]] else "?" if s_["id"] in c.get("unknown", []) else "·"
            print(f"  {shown} {s_['title']}" + ("  (can't tell without root there)" if shown == "?" else ""))
        for p in c["problems"]:
            print(f"  ✗ {p}")
        ledger("device.check", f"device:{r['ip']}", f"checked {user}@{r['ip']}")
        if a == "check":
            return
        steps = harden.clean_steps([x.strip() for x in args.steps.split(",") if x.strip()] or None)
        k = mine() if not c["done"].get("passwords") and "passwords" in steps else (mine() if args.your_key else "")
        todo = [x for x in harden.plan([p["id"] for p in c["plan"]], port(r), not c["sudo"], k)
                if x["id"] in steps or x["id"] == "yourkey"]
        if "passwords" in steps and not c["done"].get("passwords") and not k:
            print("  ! Password logins go off, yours too. Only this machine's key will get in."
                  "\n    Add yours with --your-key ~/.ssh/id_ed25519.pub, or later with `bento network letin`.")
        if not todo:
            print("  Nothing to do: everything asked for is in place.")
            return
        print("\n  This will run there:")
        for x in todo:
            print(f"    {x['title']}: {x['why']}\n      {x['runs'][:400]}")
        if not args.yes and input("  Secure it? (y/n) ").strip().lower()[:1] != "y":
            return
        ledger("device.secure", f"device:{r['ip']}", f"started securing {user}@{r['ip']}: {', '.join(steps)}")

        async def show(ln):
            print("    │ " + ln[:150])
        try:
            got = asyncio.run(harden.secure(r["ip"], user, pw, port(r), steps, on_line=show, mine=k))
        except ri.InstallError as e:
            ledger("device.secure_failed", f"device:{r['ip']}", str(e))
            sys.exit(_ssh_says(e))
        inv.note_security(r["ip"], r.get("mac") or "", got["done"], user, by="cli")
        n = sum(1 for v in got["done"].values() if v)
        ledger("device.secured", f"device:{r['ip']}", f"ran {', '.join(got['ran']) or 'nothing new'}")
        print(f"  ✓ {n} of {len(got['done'])} in place on {r['display']}")
        return
    if a == "disconnect":
        r = machine()
        have = {c["id"]: c for c in r["connections"]}
        want = [x.strip() for x in args.what.split(",") if x.strip()] or list(have)
        bad = [x for x in want if x not in have]
        if bad or not want:
            sys.exit("  " + (f"not tied by {', '.join(bad)}; " if bad else "")
                     + "its ties: " + (", ".join(have) or "none"))
        print("  This removes " + ", ".join(have[x]["words"] for x in want) + ". Bento stays installed there.")
        if not args.yes and input("  Disconnect it? (y/n) ").strip().lower()[:1] != "y":
            return
        done = []
        for cid in want:
            c = have[cid]
            if c["kind"] == "link":
                print(f"  The link “{c['label']}” is ended by the running server: "
                      f"Settings → Network → Disconnect, or `bento link remove {c['label']}`.")
            elif c["kind"] == "community":
                from . import pool
                pool.remove(Store(), r["fp"])
                done.append(c["words"])
            elif c["kind"] == "key":
                user = args.user or r.get("user") or ""
                if not user:
                    sys.exit("  which user logs in there? --user pi")
                try:
                    got = asyncio.run(harden.remove_key(r["ip"], user, password(), port(r), force=args.force))
                except ri.InstallError as e:
                    sys.exit(_ssh_says(e))
                sec = dict((r.get("security") or {}).get("done") or {})
                sec["key"] = False
                inv.note_security(r["ip"], r.get("mac") or "", sec, user, by="cli")
                done.append(c["words"] if got["removed"] else f"{c['words']} ({got['why']})")
        ledger("device.disconnect", f"device:{r['ip'] or r['key']}", f"removed {', '.join(done) or 'nothing'}")
        print("  ✓ removed " + (", ".join(done) or "nothing"))
        return
    if a == "label":
        r = machine()
        if len(rest) < 2:
            sys.exit("  bento network label MACHINE NAME")
        inv.set_label(r["ip"], r.get("mac") or "", " ".join(rest[1:]))
        print("  ✓ named " + " ".join(rest[1:]))
        return
    if a in ("forget", "hide"):
        r = machine()
        inv.hide(r)
        ledger("device.forget", f"device:{r['ip'] or r['key']}", f"hid {r['display']}")
        print(f"  ✓ {r['display']} is hidden. `bento network show {r['ip'] or r['key']}` lists it again.")
        return
    if a == "trust":
        r = machine()
        if len(rest) < 2:
            sys.exit("  bento network trust MACHINE SHA256:…   (the key it shows, as a login printed it)")
        try:
            ok = ri.pin_host(r["ip"], port(r), rest[1])
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        if not ok:
            sys.exit("  That machine no longer shows that key.")
        ledger("device.trust", f"device:{r['ip']}", f"trusted the SSH key of {r['ip']} ({rest[1]})")
        print(f"  ✓ Bento will log in to {r['display']} with that key from now on.")
        return
    if a == "rekey":
        r = machine()
        old, new = ri.fingerprint(r["ip"], port(r)), ri.seen_key(r["ip"], port(r))
        if not old:
            print(f"  Bento keeps no key for {r['display']}: the next login keeps the one it shows.")
            return
        print(f"  Old key:       {old}\n  It now shows:  {new or 'nothing (is it on?)'}")
        print("  Forget the old key only if you reformatted or reinstalled it.")
        if not args.yes and input("  Forget it? (y/n) ").strip().lower()[:1] != "y":
            return
        try:
            ri.forget_host(r["ip"], port(r))
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        ledger("device.rekey", f"device:{r['ip']}", f"forgot the old SSH key of {r['ip']} ({old})")
        print(f"  ✓ forgotten. `bento network check {r['ip']} --user U` keeps the new one.")
        return
    if a == "show":
        r = machine()
        inv.unhide(r)
        ledger("device.show", f"device:{r['ip'] or r['key']}", f"listed {r['display']} again")
        print(f"  ✓ {r['display']} is listed again")


def _devices_cli(args, cfg, a, rest, run, port: int = 22, user: str = "", verb: str = "pool"):
    """Machines on the network WITHOUT Bento (netscan.py), installing it on one over SSH
    (remoteinstall.py), and an SD card that installs it on first boot (sdcard.py). A
    password is read without echo (or from stdin with --password-stdin) and kept nowhere."""
    import getpass
    from . import netscan
    from . import provision as prov
    from . import remoteinstall as ri
    from . import sdcard
    from . import teamlink
    from .memory import Store

    def ledger(action, resource, reason):
        try:
            Store().audit_add(principal_kind="user", principal_id="", surface="cli", action=action,
                              resource=resource, effect="allow", rule="person", outcome="ok", reason=reason)
        except Exception:
            pass

    def password():
        if getattr(args, "password_stdin", False):
            return sys.stdin.readline().rstrip("\n")
        if getattr(args, "key_only", False):
            return ""
        return getpass.getpass("  Password there (blank to use this machine's SSH key): ")

    if a == "sshkey":
        print("  " + ri.ensure_key(teamlink.machine_name(cfg)))
        print("\n  Paste that into Raspberry Pi Imager → OS customisation → Services → \"Allow public-key"
              "\n  authentication only\", and this machine can install Bento on that Pi with no password.")
        return
    if a == "devices":
        nets = netscan.local_networks()
        print(f"  Looking at {', '.join(map(str, nets)) or 'no private network'} …")
        found = run(netscan.scan(nets))
        bento = {b["addr"] for b in run(prov.scan(1.5))}
        d = prov.load()
        for dev in found:
            netscan.remember(d["devices"], dev)
        prov.save(d)
        for dev in found:
            what = "runs Bento" if dev["ip"] in bento else ("SSH open" if dev["ssh"] else "no SSH")
            print(f"    {dev['ip']:<15} {(dev['name'] or '?')[:24]:<24} {dev['maker'] or '':<15} "
                  f"{dev['os'] or '':<20} {what}")
            if dev["ip"] not in bento and netscan.ssh_off_words(dev):
                print(f"    {'':<15} {netscan.ssh_off_words(dev)}")
        if not found:
            print("  Nothing answered.")
        else:
            print(f"  `bento {verb} install IP --user NAME` installs Bento on one with SSH open.")
        ledger("device.scan", "network:local", f"{len(found)} answered")
        return
    if a == "install":
        if not rest:
            sys.exit("  bento pool install IP --user NAME [--authorize] [--kiosk] [--password-stdin]")
        host, user = rest[0], user or getattr(args, "user", "") or ""
        if not user:
            sys.exit("  which user logs in there? --user NAME (the user set in Raspberry Pi Imager)")
        pw = password()
        print(f"  Checking {user}@{host} …")
        try:
            c = run(ri.check(host, user, pw, port))
        except ri.InstallError as e:
            sys.exit(_ssh_says(e))
        print(f"    {c['board'] or c['arch']} · {c['os']} · {c['ram_mb']} MB memory · {c['free_mb']} MB free"
              + (" · Bento is already there" if c["bento"] else ""))
        print(f"    its key: {c['host_key'] or 'unknown'}")
        for prob in c["problems"]:
            print(f"    ✗ {prob}")
        if c["problems"]:
            sys.exit(1)
        print("  This will run there:\n    " + ri.plan(cfg, "bento-enroll-1.…", authorize=getattr(args, "authorize", False),
                                                     screen=bool(getattr(args, "kiosk", False))))
        if getattr(args, "agent_name", ""):
            print(f"  Its agent is called {getattr(args, 'agent_name')}: say that name to wake it on its screen.")
        if not getattr(args, "yes", False) and input("  Install Bento there? (y/n) ").strip().lower()[:1] != "y":
            return
        prof = prov.clean_profile({"kiosk": bool(getattr(args, "kiosk", False)), "lite": True,
                                   "agent_name": getattr(args, "agent_name", "") or ""})
        k = prov.make_key(f"install on {host}", auto=True, profile=prof, single=True,
                          owner=_install_owner(getattr(args, "for_", "") or ""))
        ledger("device.install", f"device:{host}", f"started installing Bento on {user}@{host}")

        steps = ri.stages(bool(getattr(args, "kiosk", False)))
        order, seen = [s_["id"] for s_ in steps], {"at": -1}

        async def show(ln):
            # the same named steps the Network tab's card shows, as the installer reaches them
            st = ri.stage_of(ln)
            if st in order and order.index(st) > seen["at"]:
                seen["at"] = order.index(st)
                print(f"  ── step {seen['at'] + 1} of {len(order)}: {steps[seen['at']]['words']}")
            print("    │ " + ln[:150])
        try:
            got = run(ri.install(cfg, host, user, pw, k["text"], authorize=getattr(args, "authorize", False),
                                 port=port, on_line=show, screen=bool(getattr(args, "kiosk", False))))
        except ri.InstallError as e:
            prov.drop_key(k["id"])
            ledger("device.failed", f"device:{host}", f"installing on {user}@{host}: {e}")
            sys.exit("  ✗ " + str(e))
        d = prov.load()
        for e in d["devices"].values():
            if e.get("ip") == host:
                e["state"] = "installed"
        prov.save(d)
        ledger("device.installed", f"device:{host}", f"Bento installed on {user}@{host}")
        print(f"  ✓ Bento is installed on {host}. When it starts it carries a key this machine made for it,"
              f"\n    so a running server here sets it up as a member the moment it hears it.")
        print(f"    its key: {got['host_key']}")
        return
    if a == "sdcard":
        if not rest:
            sys.exit("  bento pool sdcard /path/to/bootfs [--user NAME] [--hostname NAME] "
                     "[--wifi SSID --wifi-country GB]")
        wifi = None
        if getattr(args, "wifi", ""):
            wifi = {"ssid": args.wifi, "country": getattr(args, "wifi_country", "") or "GB",
                    "password": (sys.stdin.readline().rstrip("\n") if getattr(args, "password_stdin", False)
                                 else getpass.getpass("  Wi-Fi password: "))}
        try:
            pk = ri.ensure_key(teamlink.machine_name(cfg))
        except ri.InstallError:
            pk = ""
        prof = prov.clean_profile({"kiosk": bool(getattr(args, "kiosk", False)), "lite": True,
                                   "agent_name": getattr(args, "agent_name", "") or ""})
        k = prov.make_key("SD card", auto=True, profile=prof, single=True)
        try:
            got = sdcard.write(rest[0], url=ri.install_url(cfg), key_text=k["text"], pubkey=pk,
                               user=getattr(args, "user", "") or "", hostname=getattr(args, "hostname", "") or "",
                               wifi=wifi, screen=bool(getattr(args, "kiosk", False)))
        except sdcard.KitError as e:
            prov.drop_key(k["id"])
            sys.exit("  " + str(e))
        ledger("device.sdcard", "provision:sd-card", f"added Bento to the card at {rest[0]}")
        print(f"  ✓ wrote {', '.join(got['written'])} for the user {got['user']}.")
        print("    Put the card in the Pi and switch it on. On its first boot it joins the network,")
        print("    installs Bento and is set up by this machine when it is heard (keep the server running).")
        print(f"    On the Pi, {got['log']} says how the install went.")
        return


def _provision_cli(args, cfg, a, rest, val, run):
    """New machines on the network (provision.py), from a terminal: the leader's half
    (discover, enable, ignore, key, keys) and the new machine's half (wait, enroll).
    Works with the server down; a running server sees the files at once."""
    from . import config as _cfgmod
    from . import pool as poolmod
    from . import provision as prov
    from .memory import Store

    def row(m):
        hw = m.get("hw") or {}
        how = ("your key" + (", automatic" if m.get("auto") else "")) if m.get("our_key") else "needs its code"
        return (f"    {m['name']:<18} {m.get('state', 'new'):<8} id {m.get('id', ''):<10} "
                f"{hw.get('board') or hw.get('arch') or '?'}, {hw.get('ram_mb', 0)} MB · {how} · {m.get('addr')}")

    if a in ("discover", "machines"):
        if a == "discover":
            print("  Looking for machines waiting to be set up…")
            found = run(prov.scan(2.5))
            print(f"  {len(found)} answered.")
        seen = [m for m in prov.seen_list() if m.get("state") != "ignored"]
        for m in seen:
            print(row(m))
        if not seen:
            print("  None heard. A fresh Raspberry Pi with Bento waits by itself; any other machine waits"
                  "\n  after `bento pool wait on` there. Both must be on this network.")
        else:
            print("  `bento pool enable NAME --code 123456` sets one up (the code is on its screen,"
                  "\n  or in `bento pool wait` there).")
        return
    if a == "ignore":
        print("  ignored" if prov.ignore(val) else "  no such machine")
        return
    if a == "keys":
        for k in prov.keys():
            print(f"    {k['id']}  {k['label']:<18} {'automatic' if k['auto'] else 'waits for you'}")
        if not prov.keys():
            print("  No enrolment keys. `bento pool key \"kitchen Pis\" --auto` makes one.")
        return
    if a == "key":
        if rest and rest[0] == "revoke":
            print("  revoked" if prov.drop_key(rest[1] if len(rest) > 1 else "") else "  no such key")
            return
        prof = {"kiosk": bool(getattr(args, "kiosk", False))} if getattr(args, "kiosk", False) else {}
        k = prov.make_key(val, bool(getattr(args, "auto", False)), prof,
                          reusable=bool(getattr(args, "reusable", False)))
        print(f"  Enrolment key '{k['label']}'"
              + (" (sets every machine up the moment it is heard)" if k["reusable"] and k["auto"] else
                 " (sets one machine up the moment it is heard; the next one asks you)" if k["auto"] else ""))
        print(f"\n    {k['text']}\n")
        print("  Save it as bento-enroll.txt on a new Pi's SD card (the boot partition), or run")
        print("  `bento pool enroll KEY` there. It is shown once.")
        return
    if a == "zero":
        # the one line that makes a Zero (zero.py): this hub's automatic key and addresses
        from . import zero as zeromod
        addrs = zeromod.hub_addresses()
        hubs = zeromod.clean_hubs(rest) or [x["addr"] for x in addrs]
        owner = _zero_account(getattr(args, "for_account", ""))
        key = prov.zero_key(owner)
        try:
            line = zeromod.one_line(cfg, key["text"], hubs, getattr(args, "tailscale_key", "") or "")
        except ValueError as e:
            sys.exit("  " + str(e))
        if owner:
            print(f"  For {_usersmod().get(owner)['name']}: their agents, memory and integrations answer it.")
        print("  Paste this on the Pi (any Pi or small Linux machine, as a user that can sudo):\n")
        print(f"    {line}\n")
        for x in addrs:
            print(f"  This hub is {x['addr']} {zeromod.via_words(x['via'])}.")
        if not any(x["via"] == "tailscale" for x in addrs):
            print("  This hub is not on Tailscale, so a Zero must be on the same network as it.")
        print("  It installs Bento in Light mode, joins Tailscale when the line has a key, and is set up")
        print("  here with the standard profile the moment it is heard (`bento pool standard` shows it).")
        if not getattr(args, "tailscale_key", ""):
            print("  Add --tailscale-key tskey-auth-… for a Pi on another network. The key is put in the")
            print("  line only; this machine keeps no copy.")
        return
    if a == "standard":
        if val == "set":
            src = rest[1] if len(rest) > 1 else ""
            try:
                raw = json.loads(Path(src).read_text() if src and Path(src).is_file() else (src or "{}"))
            except (OSError, ValueError) as e:
                sys.exit(f"  bento pool standard set FILE.json (or the JSON itself): {e}")
            prof, dropped = prov.set_standard(raw.get("profile", raw) if isinstance(raw, dict) else {})
            if dropped:
                print("  Dropped: " + "; ".join(dropped))
        prof = prov.standard()
        print(f"  The standard profile (every machine set up from here gets it):")
        print(f"    work runs     {'on this hub' if prof.get('execution') == 'hub' else 'on the machine'}")
        print(f"    Light mode    {'yes' if prof.get('lite') else 'no'}")
        for k in ("name", "agent_name", "kiosk", "wake_word"):
            if k in prof:
                print(f"    {k.replace('_', ' '):<13} {prof[k]}")
        ags = prof.get("agents") or []
        print(f"    agents        {', '.join(a['name'] + (' (' + a['hands'] + ')' if a.get('hands') else '') for a in ags) or 'none of its own'}")
        for h in prof.get("hands") or []:
            print(f"    executor      {h['name']}: tools {', '.join(h['spec']['tools']) or 'none'}")
        if val != "set":
            print("  Change it with `bento pool standard set profile.json`, or in Settings → Team & Communications.")
        return
    if a == "mind":
        return _zero_mind_cli(cfg, rest, getattr(args, "soul", "") or "", run)
    if a == "hub":
        if val:
            got = prov.set_hubs(rest)
            print(f"  This machine announces itself to {', '.join(got) or 'nobody but its network'} as well.")
        else:
            print(f"  Hub addresses: {', '.join(prov.hubs()) or 'none (it is heard on its own network only)'}")
        return
    if a == "enroll":
        if not val:
            sys.exit("  bento pool enroll bento-enroll-1.…")
        if val == "forget":
            print("  This machine no longer carries a key. It shows a code instead." if prov.drop_own_key()
                  else "  This machine carries no key.")
            return
        # `-` reads it from stdin, which is how the installer passes it: arguments show in `ps`
        prov.adopt_key(sys.stdin.read().strip() if val == "-" else val)
        print("  This machine carries the key and waits to be set up. A running server announces it now.")
        return
    if a == "wait":
        if val in ("on", "off", "auto"):
            prov.set_wait({"on": True, "off": False, "auto": None}[val])
        st = prov.status(cfg)
        if st["waiting"]:
            print(f"  Waiting to be set up ({st['why']}). Machine id {st['id']}.")
            print(f"  Code: {st['pin'][:3]} {st['pin'][3:]}" if st["pin"] else
                  "  It carries its hub's key: the hub chooses everything and sets it up by itself.")
            if st["locked"]:
                print(f"  Too many wrong codes: closed for {st['locked'] // 60 + 1} more minutes.")
        else:
            print(f"  Not waiting to be set up{(' (' + st['why'] + ')') if st['why'] else ''}."
                  "  `bento pool wait on` to wait.")
        return
    # enable
    names = [x for x in rest if x]
    if not names:
        sys.exit("  bento pool enable NAME [NAME...] [--code 123456] [--kiosk] [--agent-name NAME]")
    d = poolmod.load()
    if d.get("role") in ("member", "pending"):
        sys.exit("  this machine is a member; machines are set up from its leader")
    if not d.get("role"):
        poolmod.create(cfg, "")
        print(f"  Started the community '{poolmod.load()['pool']['name']}' to set them up in.")
    team = cfg.setdefault("team", {})
    if not team.get("listen"):
        team["listen"] = True
        _cfgmod.save_config(cfg)
        print("  Switched this machine's link door on (new members join over it). Restart the server to open it.")
    d = poolmod.load()
    prof = prov.clean_profile({"kiosk": bool(getattr(args, "kiosk", False)), "lite": True,
                               "agent_name": getattr(args, "agent_name", "") or ""})
    store = Store()
    owner = _zero_account(getattr(args, "for_account", "")) if getattr(args, "for_account", "") else None
    for n in names:
        t = prov.find_seen(n)
        if not t:
            print(f"  {n}: not heard — `bento pool discover` first")
            continue
        try:
            r = run(prov.enable(cfg, t, prof, code=getattr(args, "code", "") or "",
                                pool_info={"id": d["pool"]["id"], "name": d["pool"]["name"]}, owner=owner))
        except ValueError as e:
            print(f"  {t['name']}: {e}")
            continue
        try:
            store.audit_add(principal_kind="user", principal_id="", surface="cli", action="provision.enable",
                            resource=f"pool:{t['fp'][:16]}", effect="allow", rule="person", outcome="ok",
                            reason=f"set up {r['name']} ({r['how']})")
        except Exception:
            pass
        if r["profile"].get("execution") == "hub":
            from . import zero as _z
            # in the account the machine belongs to: its store, its workspace
            us = _usersmod()
            o_store = us.store_for(r.get("owner") or "") if r.get("owner") else store
            o_cfg = us.cfg_for(r["owner"], cfg) if r.get("owner") else cfg
            done = _z.hub_side(o_store, o_cfg, r["label"])
            with contextlib.suppress(Exception):
                o_store.audit_add(principal_kind="user", principal_id="", surface="cli", action="provision.hub",
                                resource=f"team:{r['label']}/*", effect="allow", rule="person", outcome="ok",
                                reason="; ".join(done))
        print(f"  ✓ {r['name']} is set up ({r['how']}, heard {_zero_words(r.get('via'))}) and is joining "
              f"'{d['pool']['name']}'.")


def _usersmod():
    from . import users
    return users


def _zero_account(raw: str) -> str:
    """`--for NAME`: the account a Zero belongs to ('' is the machine). Without accounts
    there is only the machine; with them, a name that is not one is refused."""
    us = _usersmod()
    v = (raw or "").strip()
    if not us.enabled() or not v:
        return ""
    u = us.get(v) or us.by_name(v)
    if not u:
        sys.exit(f"  there is no account called {v!r} here (`bento users` lists them)")
    return u["id"]


def _hardware_cli(rest, check: bool):
    """Devices → Hardware from a terminal: what each Zero this hub set up has, under its inventory
    name, as its hub last read it; `--check` asks it now (the link answers without the server)."""
    import asyncio
    from . import hardware as hwmod
    from . import inventory as inv
    from . import teamlink
    from . import ties as tiesmod
    from . import zero as zeromod
    rows = [r for r in inv.rows() if not r.get("ignored")]
    if not rest:
        have = [r for r in rows if r.get("hardware")]
        if not have:
            print("  No machine's hardware has been read yet. A Zero set up from here is read once a day.")
            return
        for r in have:
            hw = r["hardware"]
            print(f"  {r['display']:<24} {(hw.get('board') or {}).get('model', '')[:40]:<40} {len(hw.get('items') or [])} things")
        print("\n  `bento network hardware MACHINE` lists one, `--check` reads it now.")
        return
    r = inv.find(rows, rest[0])
    if not r:
        sys.exit(f"  no machine called {rest[0]} on the list")
    if check:
        labels = {x.get("label") for x in r.get("links") or []}
        lk = next((x for x in teamlink._load()["links"] if x.get("label") in labels and zeromod.ships_to(x)), None)
        if not lk:
            sys.exit(f"  {r['display']} isn't a machine this hub set up, so it doesn't report its hardware here")
        got = asyncio.run(tiesmod.ask_hardware(lk))
        if not got.get("ok"):
            sys.exit(f"  {got.get('error')}")
        for _e, t in got["events"]:
            print(f"  {t}")
        r = inv.find(inv.rows(), rest[0]) or r
    print(hwmod.text(r["display"], r.get("hardware") or {}))


def _device_rule_problem(cfg: dict, c: dict) -> str:
    """Why a device trigger can't fire as written, from what this hub knows with the server down:
    the machine is one this hub set up (or itself), and the item is on its hardware list."""
    from . import espnodes, teamlink
    from . import ties as tiesmod
    from . import zero as zeromod
    m = str(c.get("machine") or "")
    if m.lower() == teamlink.machine_name(cfg).lower():
        items = [i["id"] for i in espnodes.items()]
    else:
        lk = next((x for x in teamlink._load()["links"] if str(x.get("label") or "").lower() == m.lower()
                   and zeromod.ships_to(x)), None)
        if not lk:
            return f"no machine called {m} was set up from here"
        items = [i.get("id") for i in (((tiesmod.inventory_row(lk) or {}).get("hardware") or {}).get("items") or [])]
    if c.get("item") and c["item"] not in items:
        return f"{m} has nothing called {c['item']} on its hardware list (Devices → its row → Hardware)"
    return ""


def _device_company_cli(rest):
    """`bento network company [MACHINE [COMPANY|none]]`: which of your companies each machine is
    for. The Devices scene's company picker in a terminal; a view, never a permission."""
    import json as _json
    import urllib.error
    import urllib.request
    from . import config as _cfgmod
    base = f"http://127.0.0.1:{_cfgmod.load_config().get('port', 8321)}"

    def ask(path, method="GET", body=None):
        req = urllib.request.Request(base + path, method=method, data=_json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return _json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("  this machine has accounts, so this needs a sign-in: it is on the Devices scene on the desktop")
            try:
                sys.exit("  " + str(_json.loads(e.read() or b"{}").get("error") or f"the server said {e.code}"))
            except ValueError:
                sys.exit(f"  the server said {e.code}")
        except OSError as e:
            sys.exit(f"  the running server keeps this, and it isn't answering at {base} ({e})")

    board = ask("/api/devices/board")
    cos, ms = board.get("companies") or [], board.get("machines") or []
    if not rest:
        if not ms:
            print("  no devices yet")
        for m in ms:
            print(f"  {m.get('machine'):<28} {m.get('company_name') or 'every company'}")
        if len(cos) < 2:
            print("\n  A machine can be given to a company once you keep two: bento company new NAME")
        else:
            print("\n  bento network company MACHINE COMPANY   (or: none)   companies: "
                  + ", ".join(c["name"] for c in cos))
        return
    m = next((x for x in ms if str(x.get("machine") or "").lower() == rest[0].lower()), None)
    if not m:
        sys.exit(f"  no machine called '{rest[0]}': " + (", ".join(x["machine"] for x in ms) or "there are none yet"))
    want = " ".join(rest[1:]).strip().lower()
    if not want:
        sys.exit("  bento network company MACHINE COMPANY   (or: none)")
    cid = ""
    if want not in ("none", "any", "every"):
        c = next((x for x in cos if want in (x["id"].lower(), x["name"].lower())), None)
        if not c:
            sys.exit(f"  you keep no company called '{want}': " + (", ".join(x["name"] for x in cos) or "none yet"))
        cid = c["id"]
    got = ask("/api/devices/company", "PUT", {"machine": m.get("ckey"), "company": cid})
    print(f"  {m['machine']} is for {got.get('company_name') or 'every company'}")


def _alarm_rules_cli(rest, args):
    """`bento network alarms`: the rules that raise alarms; `add` and `remove` change your own. The
    running server holds them (and on a machine with accounts wants a sign-in, as `board` does)."""
    import json as _json
    import urllib.error
    import urllib.request
    from . import config as _cfgmod
    from . import devboard
    base = f"http://127.0.0.1:{_cfgmod.load_config().get('port', 8321)}"

    def ask(path, method="GET", body=None):
        req = urllib.request.Request(base + path, method=method, data=_json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return _json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            sys.exit("  this machine has accounts, so alarm rules need a sign-in: they are in Devices on the desktop"
                     if e.code == 401 else f"  the server said {e.code}")
        except OSError as e:
            sys.exit(f"  alarm rules are held by the running server, and it isn't answering at {base} ({e})")

    if rest and rest[0] == "call":
        # who is called about an alarm nobody acknowledged (alarmcall.py)
        got = ask("/api/devices/escalation")
        p = dict(got.get("policy") or {})
        words = list(rest[1:])
        if words:
            for w in list(words):
                if w in ("on", "off"):
                    p["on"] = w == "on"
                elif w == "warnings":
                    p["levels"] = ["alarm", "warning"]
                elif w == "alarms":
                    p["levels"] = ["alarm"]
            for flag, key in (("--after", "after_min"), ("--then", "then_min")):
                if flag in words:
                    i = words.index(flag)
                    p[key] = words[i + 1] if i + 1 < len(words) else p.get(key)
            if "--second" in words:
                i = words.index("--second")
                want = (words[i + 1] if i + 1 < len(words) else "").lower()
                if want in ("none", "nobody", ""):
                    p["second"] = None
                else:
                    hit = next((c for c in got.get("choices") or [] if want in (c["name"].lower(), c["to"])), None)
                    if not hit:
                        sys.exit("  not one of your chats: " + (", ".join(c["name"] for c in got.get("choices") or [])
                                                             or "none yet (let somebody in on Telegram or WhatsApp)"))
                    p["second"] = {"channel": hit["channel"], "to": hit["to"], "name": hit["name"]}
            got = ask("/api/devices/escalation", "PUT", p)
            for d in got.get("dropped") or []:
                print(f"  corrected: {d}")
            print("  " + got.get("words", ""))
            return
        print("  " + got.get("words", ""))
        own = ", ".join(o["name"] for o in got.get("own") or [])
        print(f"  first: {own}" if own else "  " + (got.get("nobody") or ""))
        for c in got.get("choices") or []:
            mark = "→" if (p.get("second") or {}).get("to") == c["to"] else " "
            print(f"  {mark} {c['name']:<28} {c['channel']}" + ("" if c["ready"] else f"  ({c['why']})"))
        print("\n  bento network alarms call on|off [warnings|alarms] [--after MIN] [--then MIN] [--second NAME|none]")
        return
    board = ask("/api/devices/board")
    if not rest:
        print(devboard.rules_text(board))
        print("\n  bento network alarms add <machine> <item> above|below|on|off [value] [for <seconds>] [warning]")
        print("  bento network alarms remove <number>")
        print("  bento network alarms call      (who is called when nobody acknowledges one)")
        return
    rules = board.get("rules") or []
    if rest[0] == "remove":
        try:
            del rules[int(rest[1]) - 1]
        except (IndexError, ValueError):
            sys.exit("  bento network alarms remove <number>, from the list `bento network alarms` prints")
    elif rest[0] == "add" and len(rest) >= 4:
        words = list(rest[4:])
        r = {"machine": rest[1], "item": rest[2], "when": rest[3], "level": "alarm"}
        if "warning" in words:
            words.remove("warning")
            r["level"] = "warning"
        if "for" in words:
            i = words.index("for")
            r["for"] = words[i + 1] if i + 1 < len(words) else 0
            del words[i:i + 2]
        if words:
            r["value"] = words[0]
        try:
            rules.append(devboard.clean_rule(r))
        except ValueError as e:
            sys.exit(f"  {e}")
    else:
        sys.exit("  bento network alarms [add <machine> <item> <when> [value] [for <seconds>] [warning] | remove <number>]")
    got = ask("/api/devices/alarms", "PUT", {"alarms": rules})
    for d in got.get("dropped") or []:
        print(f"  not kept: {d}")
    print(f"  {len(got.get('alarms') or [])} alarm rules of your own")


def _esp_cli(rest, args):
    """The ESP32 nodes a Zero looks after (espnodes.py), from a terminal: `esp MACHINE` lists them,
    `find` asks its network, `add NAME ADDRESS [PORT] [--user U]` reads one and keeps it (the
    password is asked here and kept in the Zero's vault), `look` reads them all now, `remove NAME`."""
    import asyncio
    import getpass
    from . import espnodes
    from . import inventory as inv
    from . import teamlink
    from . import ties as tiesmod
    from . import zero as zeromod
    from .memory import Store
    if not rest:
        sys.exit("  bento network esp MACHINE|here [find | add NAME ADDRESS [PORT] [--user U] | look | remove NAME]")
    from .config import load_config
    me = teamlink.machine_name(load_config())
    if rest[0].lower() in ("here", me.lower()):
        # this hub holds the boards itself (no Pi between): the same functions, run here. A
        # running server picks a new node's stream up within a minute.
        lk = {"label": me, "here": True}
        port = int(os.environ.get("AGENTOS_PORT") or load_config().get("port") or 8321)
        up = _server_answers(port)

        async def call(_lk, req):
            act_ = req.get("action")
            if up and act_ != "find":
                # the running server holds the streams: it says which are heard live, and a
                # node added through it is held at once, with its diary line and ledger row
                return _api_call(port, "/api/devices/esp", "POST", {**req, "key": "here"})
            if act_ == "find":
                return {"ok": True, "found": await espnodes.discover()}
            if act_ == "add":
                got_ = espnodes.add(req["name"], req["host"], req.get("port") or 80, req.get("user") or "",
                                    req.get("password") or "", by="the terminal")
            elif act_ == "remove":
                got_ = espnodes.remove(espnodes.node_name(req["name"]))
            else:
                if act_ == "look":
                    espnodes.look_all(skip_down=False)
                got_ = {"ok": True}
            if got_.get("ok"):
                got_["nodes"] = [espnodes.public(n) for n in espnodes.nodes()]
            return got_
    else:
        r = inv.find([x for x in inv.rows() if not x.get("ignored")], rest[0])
        if not r:
            sys.exit(f"  no machine called {rest[0]} on the list (`here` is this hub's own boards)")
        labels = {x.get("label") for x in r.get("links") or []}
        lk = next((x for x in teamlink._load()["links"] if x.get("label") in labels and zeromod.ships_to(x)), None)
        if not lk:
            sys.exit(f"  {r['display']} isn't a machine this hub set up, so it doesn't look after ESP32 nodes for you")
        call = tiesmod.esp_call
    act = rest[1] if len(rest) > 1 else "list"
    req = {"op": "esp_nodes", "action": act}
    if act == "add":
        if len(rest) < 4:
            sys.exit(f"  bento network esp {rest[0]} add NAME ADDRESS [PORT] [--user U]")
        req.update(name=rest[2], host=rest[3], port=rest[4] if len(rest) > 4 else 80)
        if args.user:
            req["user"] = args.user
            req["password"] = (sys.stdin.readline().rstrip("\n") if args.password_stdin
                               else getpass.getpass(f"  {args.user}'s password on {rest[2]}: "))
    elif act == "remove":
        if len(rest) < 3:
            sys.exit(f"  bento network esp {rest[0]} remove NAME")
        req["name"] = rest[2]
    elif act not in ("list", "find", "look"):
        sys.exit("  find, add, look or remove")
    got = asyncio.run(call(lk, req))
    if act in ("add", "remove", "find"):
        words = espnodes.words(req, got, "you").removeprefix("you ") if act != "find" else \
            f"looked for ESP32 nodes near {lk['label']}: {len(got.get('found') or [])} answered"
        try:
            Store().log("device", f"{lk['label']}: {words}", {"event": "esp", "link": lk["label"]})
            Store().audit_add(principal_kind="user", principal_id="", surface="cli", action="device.esp",
                              resource=f"device:{lk['label'].lower()}/esp", effect="allow", rule="person",
                              outcome="ok" if got.get("ok") else "error", reason=words[:400])
        except Exception:
            pass
    if not got.get("ok"):
        sys.exit(f"  ✗ {got.get('error')}")
    if act == "find":
        found = got.get("found") or []
        if not found:
            print(f"  No ESPHome node answered on {lk['label']}'s network. A node is heard when it has api: "
                  f"in its YAML (that is what announces it); web_server: is what Bento talks to.")
        for f in found:
            print(f"  {f['name']:<16} {f['title'][:28]:<28} {f['host']}:{f['port']}  {f.get('platform', '')} "
                  f"{f.get('board', '')}" + ("  (added)" if f.get("added") else "")
                  + ("" if f.get("web") else "  (no web_server: Bento can't use it)"))
        return
    if act == "add":
        n = got["node"]
        print(f"  ✓ {n['title']} ({n['name']}) at {n['host']}:{n['port']}: {n['things']} things. "
              f"They're on {lk['label']}'s hardware list now; permit what agents may use with "
              f"`bento network permit {rest[0]} ITEM read|set`.")
        print("  " + got.get("said", ""))
        return
    if act == "remove":
        print(f"  ✓ removed {rest[2]} from {lk['label']}")
        return
    nodes = got.get("nodes") or []
    if not nodes:
        print(f"  {lk['label']} looks after no ESP32 nodes. `bento network esp {rest[0]} find` asks its network.")
    for n in nodes:
        state = ("answering" if n.get("answering") else f"not answering: {n['error']}" if n.get("answering") is False
                 else "not read yet")
        print(f"  {n['name']:<16} {n['title'][:28]:<28} {n['host']}:{n['port']}  {n['things']} things, {state}"
              + (", live" if n.get("live") else ""))


def _device_cli(a, rest, args):
    """A Zero's get and set from a terminal (devio.py): `get MACHINE [ITEM]`, `set MACHINE ITEM
    1|0`, `permit MACHINE [ITEM read|set|off]`. You are the person at the hub, so the hub's gate
    isn't asked; the machine still answers only what it permits, and both sides write it down."""
    import asyncio
    import getpass
    from . import devio
    from . import inventory as inv
    from . import teamlink
    from . import ties as tiesmod
    from . import users as usersmod
    from . import zero as zeromod
    from .memory import Store
    if not rest:
        sys.exit(f"  bento network {a} MACHINE" + {"get": " [ITEM]", "set": " ITEM 1|0", "permit": " [ITEM read|set|off]"}[a])
    r = inv.find([x for x in inv.rows() if not x.get("ignored")], rest[0])
    if not r:
        sys.exit(f"  no machine called {rest[0]} on the list")
    labels = {x.get("label") for x in r.get("links") or []}
    lk = next((x for x in teamlink._load()["links"] if x.get("label") in labels and zeromod.ships_to(x)), None)
    if not lk:
        sys.exit(f"  {r['display']} isn't a machine this hub set up, so its hardware isn't used from here")
    me = getpass.getuser()

    def record(action, item, words):
        try:
            Store().log("device", f"{lk['label']}: {words}", {"event": action.split(".")[1], "link": lk["label"], "item": item})
            Store().audit_add(principal_kind="user", principal_id="", surface="cli", action=action,
                              resource=devio.resource(lk["label"], item), effect="allow", rule="person",
                              outcome="ok", reason=words[:400])
        except Exception:
            pass

    if a == "get" and len(rest) < 2 or a == "permit" and len(rest) < 3:
        if a == "permit" and len(rest) == 2:
            sys.exit(f"  bento network permit {rest[0]} {rest[1]} read|set|off")
        print("\n".join("  " + x for x in devio.list_words(lk["label"], r).splitlines()))
        return
    if len(rest) < 2:
        sys.exit(f"  bento network set {rest[0]} ITEM 1|0")
    item = rest[1].strip().lower()
    if a == "get":
        req = {"op": "device_get", "item": item, "who": me, "why": "asked in a terminal"}
    elif a == "set":
        if len(rest) < 3 or devio.level(rest[2]) is None:
            sys.exit(f"  bento network set {rest[0]} {item} 1|0")
        if not args.yes and input(f"  Set {item} on {lk['label']} to {devio.level(rest[2])}? [y/N] ").strip().lower() != "y":
            sys.exit("  left as it is")
        req = {"op": "device_set", "item": item, "value": devio.level(rest[2]), "who": me, "why": "asked in a terminal"}
    else:
        how = rest[2].strip().lower()
        if how not in ("read", "set", "off"):
            sys.exit(f"  bento network permit {rest[0]} {item} read|set|off")
        p = r.get("device_permits") or {}
        g, st = set(p.get("get") or []), set(p.get("set") or [])
        g.discard(item)
        st.discard(item)
        if how in ("read", "set"):
            g.add(item)
        if how == "set":
            st.add(item)
        dropped: list = []
        g2, st2 = devio.clean_permits(sorted(g), sorted(st), dropped)
        if dropped:
            sys.exit("  " + "; ".join(dropped))
        req = {"op": "device_permits", "permits": {"get": g2, "set": st2}}
    got = asyncio.run(tiesmod.device_call(lk, req))
    words = devio.words(req, got, "you").removeprefix("you ")
    record("device." + req["op"].split("_", 1)[1], item, words)
    if not got.get("ok"):
        sys.exit(f"  ✗ {got.get('error')}")
    if a == "permit":
        kept = {"get": got.get("get") or [], "set": got.get("set") or [], "at": got.get("at") or 0}
        inv.record(r.get("ip") or "", r.get("mac") or "", device_permits=kept)
        owner = lk.get("owner") or ""
        devio.sync_grants(usersmod.store_for(owner) if usersmod.enabled() and owner else Store(), lk["label"],
                          kept["get"], kept["set"])
        print(f"  ✓ {item} on {lk['label']}: {how}. Agents may read {len(kept['get'])} things and set {len(kept['set'])}.")
        return
    unit = f" {got['unit']}" if got.get("unit") else ""
    if got.get("detail") in ("on", "off") and item.startswith("esp."):
        # a contact, a switch, a light or a fan: on or off, as Devices shows it
        print(f"  {got.get('name') or item} on {lk['label']}: {got['detail']}"
              + (f" (was {'on' if got.get('was') else 'off'}, read back from the node)" if a == "set" else ""))
        return
    print(f"  {got.get('name') or item} on {lk['label']}: {got.get('value', got.get('detail', ''))}{unit}"
          + (f" (was {got['was']})" if a == "set" else ""))


def _ties_cli(rest):
    """Network → Teams and Zeros from a terminal: each tie, whether it answers, and one tie's own
    sessions, memory, knowledge or log lines (ties.py). Read-only; Network changes them."""
    import asyncio
    from . import ties as tiesmod
    from . import teamlink
    from . import users as usersmod
    from .memory import Store
    asyncio.run(tiesmod.probe([lk for lk in teamlink._load()["links"] if lk.get("kind") in ("machine", "account")]))
    all_ = tiesmod.ties(None)
    if not rest:
        if not all_:
            print("  Nothing is linked yet.")
            return
        for t in all_:
            st = "old link" if t["stale"] else "answering" if t["answering"] else f"not answering ({t['why']})"
            b = t["brain"]
            runs = ("this machine's brain" if not b["executor"] else b["model"] if b["executor"] == "aria"
                    else b["executor"] + (f" ({b['model']})" if b["model"] else ""))
            whose = (usersmod.get(t["owner"]) or {}).get("name", "an account") if t["owner"] else "the machine"
            ver = (t["version"] + (" (behind this hub)" if t["behind"] else "")) if t["version"] else ""
            print(f"  {t['label']:<24} {t['kind']:<8} {st}{'  · ' + ver if ver else ''}")
            print(f"  {'':<24} {t['peer']}{' at ' + t['addr'] if t['addr'] else ''} · belongs to {whose} · runs on {runs}")
        print("\n  `bento network ties LINK sessions|memory|knowledge|logs` shows one tie's own rows,"
              "\n  `bento network ties LINK update` asks a Zero to update itself.")
        return
    t = next((x for x in all_ if x["label"] == rest[0]), None)
    if not t:
        sys.exit(f"  no link called {rest[0]}")
    what = rest[1] if len(rest) > 1 else "sessions"
    if what == "update":
        # ask a Zero this hub set up to update itself, over its link (no password)
        lk = next(x for x in teamlink._load()["links"] if x.get("id") == t["id"])
        got = asyncio.run(tiesmod.ask_update(lk))
        if not got.get("ok"):
            sys.exit(f"  ✗ {got.get('error')}")
        if got.get("current"):
            print(f"  ✓ {got['said']}: nothing to install.")
            return
        print(f"  ✓ {t['label']} is updating ({t['version'] or 'its version'} → this hub's). "
              f"It restarts on its own; a Pi takes a few minutes.")
        return
    with usersmod.as_user(t["owner"]):
        try:
            got = tiesmod.view(Store(), t, what)
        except ValueError as e:
            sys.exit(f"  {e}")
    print(f"  {t['label']} · {what}")
    if not got["rows"]:
        print(f"    {got.get('note') or 'nothing here yet'}")
    for r in got["rows"]:
        line = (f"{r['title']} ({r['messages']} messages)" if what == "sessions" else r["content"] if what == "memory"
                else f"{r['subject']} {r['relation']} {r['object']}" if what == "knowledge" else f"[{r['kind']}] {r['text']}")
        print("    " + " ".join(str(line).split())[:110])


def _fallbacks_cli(spec: str):
    """`bento brain fallbacks [LIST | clear]`: the brains asked next when the lead's isn't
    available (fallback.py). LIST is comma-separated: claude-code,ollama/qwen3.5:9b,antigravity-cli."""
    from . import config as _cfgm
    from . import fallback as fb
    cfg = _cfgm.load_config()
    if spec:
        items = [] if spec == "clear" else [
            {"executor": x.split("/", 1)[0] if "/" in x and x.split("/", 1)[0] in cfg.get("providers", {}) else x,
             "model": x if "/" in x else ""} for x in (p.strip() for p in spec.split(",")) if x]
        try:
            cfg["brain_fallbacks"] = fb.clean(items, cfg)
        except ValueError as e:
            sys.exit(f"  ✗ {e}")
        _cfgm.save_config(cfg)
    chain = fb.chain(cfg)
    if not chain:
        print("  No fallbacks. If the lead's brain can't answer, the chat says why.")
        print("  Add some:  bento brain fallbacks claude-code,ollama/qwen3.5:9b")
        return
    print("  If the lead's brain isn't available, these are asked in turn:")
    for i, f in enumerate(chain, 1):
        print(f"    {i}. {fb.words(f)}" + ("" if fb.usable(cfg, f) else "   (not on this machine right now, skipped)"))


def _video_cli(args):
    """`bento video "…" [--seconds N] [--aspect 9:16] [--yes]`: the same request and price as
    the generate_video tool (agentos/videogen.py). Without --yes it only says what it would
    cost, because a clip is billed per second and has no free tier."""
    import asyncio as _aio
    import httpx
    from . import assets as assetmod
    from . import usage as usagemod
    from . import videogen
    cfg, store = _open_store("")
    prompt = " ".join(args.prompt or []).strip()
    c = videogen.conf(cfg)
    ok, why = videogen.ready(cfg)
    print(f"  Video: google/{c['model']}, {c['resolution']}. "
          + ("Ready." if ok else why))
    for k, w in videogen.GONE.items():
        print(f"    ({w})")
    if not prompt:
        sys.exit("  usage: bento video \"what happens\" [--seconds 8] [--aspect 9:16] [--yes]")
    secs = videogen.seconds_of(args.seconds)
    print(f"  {secs} s, {args.aspect}: {videogen.cost_words(secs, c['resolution'])}")
    if not ok:
        sys.exit(1)
    if not args.yes:
        print("  Add --yes to make it.")
        return
    google = cfg["providers"]["google"]
    base = (google.get("base_url") or "https://generativelanguage.googleapis.com").rstrip("/")
    print("  Making it (this can take a minute or two)…")
    r = httpx.post(base + videogen.ENDPOINT, timeout=600.0, headers={"x-goog-api-key": __import__("agentos.providers", fromlist=["_key"])._key(google)},
                   json=videogen.request(prompt, secs, args.aspect, c["resolution"], c["model"]))
    try:
        ans = r.json()
    except ValueError:
        ans = r.text
    if r.status_code != 200:
        sys.exit("  ✗ " + videogen.refusal(r.status_code, ans))
    data = videogen.video_of(ans if isinstance(ans, dict) else {})
    if not data:
        sys.exit("  ✗ Google answered, but the answer carried no video")
    row = _aio.run(assetmod.put_bytes(store, data, name="generated.mp4", mime="video/mp4",
                                      title=prompt[:80], prompt=prompt,
                                      source=f"bento video (google/{c['model']}, {secs}s {c['resolution']})"))
    usagemod.record(store, cfg, f"google/{c['model']}", {}, kind="video", surface="cli",
                    cost_usd=videogen.cost(secs, c["resolution"]), estimated=True)
    print(f"  ✓ asset {row['id']}  ·  bento assets path {row['id']}")


def _brain_agents_cli(spec: str):
    """`bento brain agents [on|off ID]`: which installed agents (Claude Code, Antigravity CLI, Codex,
    Hermes, OpenClaw) may be a brain here. Settings → AI providers → Agents installed here."""
    from . import config as _cfgm
    from . import executors as ex
    cfg = _cfgm.load_config()
    words = spec.split()
    if words:
        if len(words) != 2 or words[0] not in ("on", "off"):
            sys.exit("  usage: bento brain agents [on|off <id>]   e.g. bento brain agents off codex")
        ok, said = ex.set_use(cfg, words[1], words[0] == "on")
        if not ok:
            sys.exit(f"  ✗ {said}")
        _cfgm.save_config(cfg)
        print(f"  ✓ {said}")
    for r in ex.roster():
        if r.get("builtin"):
            continue
        state = ("off" if ex.switched_off(cfg, r["id"]) else "on") if r.get("installed") else "not installed"
        print(f"    {r['id']:<12} {r.get('title', r['id']):<14} {state}")


def _install_owner(name: str) -> str:
    """Whose a machine installed from this terminal is. Named with --for; else, on a machine
    whose accounts have ONE admin, that admin (the terminal has no sign-in, and a Pi left
    with the machine was a Pi whose chats nobody's Chat showed); else the machine."""
    from . import users as usersmod
    if not usersmod.enabled():
        return ""
    us = usersmod.list_users()
    if name:
        u = next((u for u in us if name in (u.get("id"), u.get("name"))), None)
        if not u:
            raise SystemExit(f"  ✗ no account called '{name}'")
        return u["id"]
    admins = [u for u in us if u.get("admin") or u.get("role") == "admin"]
    return admins[0]["id"] if len(admins) == 1 else ""


def _zero_mind_cli(cfg, rest, soul_file, run):
    """`bento pool mind`: a Zero's memory, graph and soul, kept on its hub (zeromind.py).
    On the hub, every Zero's section, or one of them; `--soul FILE` replaces its soul. On a
    Zero, what its hub keeps for it (that one needs the hub to answer)."""
    from . import zeromind
    from .memory import Store
    if zeromind.on_hub(cfg):
        r = run(zeromind.ask(cfg, "list"))
        if not r.get("ok"):
            sys.exit("  " + r["error"])
        hub = (zeromind.hub_link(cfg) or {}).get("label")
        print(f"  This machine's memory, graph and soul are kept on {hub}, in '{r['section']}':")
        print(f"    {len(r['memories'])} memories · {len(r['graph']['edges'])} facts · soul "
              f"{len(r['soul'])} characters")
        for m in r["memories"][:12]:
            print(f"    - {m['content'][:100]}")
        return
    from . import config as _cfgmod
    store = Store(_cfgmod.DB_PATH)
    secs = zeromind.sections(store)
    if not rest:
        if not secs:
            print("  No Zero keeps its mind here yet. A Zero set up with its work on this hub does.")
            return
        print("  The Zeros whose minds are kept here, each in its own section:")
        for x in secs:
            only = Store.only(x["space"])
            print(f"    {x['label']:<18} {len(store.search_memories('', limit=10**6, space=only))} memories · "
                  f"{len(store.kg_query('', limit=10**6, space=only))} facts")
        print("  `bento pool mind NAME` shows one; `--soul FILE` replaces its soul.")
        return
    x = next((s for s in secs if s["label"] == rest[0]), None)
    if not x:
        sys.exit(f"  No Zero called {rest[0]} keeps its mind here.")
    if soul_file:
        text = Path(soul_file).read_text()
        if len(text.strip()) < 40:
            sys.exit("  That soul is too short to replace one with.")
        zeromind.set_soul(store, x["label"], text[:zeromind.MAX_SOUL], by="a person at the hub's terminal")
        print(f"  The soul of {x['label']} is replaced.")
        return
    only = Store.only(x["space"])
    print(f"  {zeromind.SECTION.format(label=x['label'])}")
    soul = " ".join(zeromind.soul_of(x["label"]).split())
    print(f"    soul      {soul[:160]}{'…' if len(soul) > 160 else ''}")
    for m in store.search_memories("", limit=20, space=only):
        print(f"    memory    {m['content'][:100]}")
    for f in store.kg_query("", limit=20, space=only):
        print(f"    fact      {f[:100]}")


def _zero_words(v) -> str:
    from . import zero as zeromod
    return zeromod.via_words(v or "")


def _context_cli(args):
    """`bento context "a question"` — what a chat on this machine would be told with it: each part, how long it is, and whether anything
    had no room (turncontext.py). Asks no AI and writes nothing. --all prints the text itself."""
    import asyncio as _aio
    from . import executors as ex
    from . import turncontext as tc
    from .tools import Toolbox
    cfg, store = _open_store(getattr(args, "user", ""))
    q = " ".join(args.text or []) or "What should I do today?"
    engine = ex.resolve_engine(cfg)
    if engine == "aria":
        from .agent import Agent

        async def quiet(_e):
            pass
        a = Agent(cfg, Toolbox(cfg, store), cfg.get("default_model") or "", quiet, None, surface="gui")
        a._task_text = q
        text = _aio.run(a._system(q))
        told = a.told
    else:
        env = ex.envelope_from(cfg, ex.default_workspace(cfg), engine)
        env.context = ex.context_for("")
        space = (cfg.get("company") or {}).get("space_id") or ""

        async def go():
            return await ex.mind_parts(cfg, Toolbox(cfg, store), store, space, "", q)
        ex.open_team_door(env, cfg, Toolbox(cfg, store), store, None, None, space_id=space, text=q, mind=_aio.run(go()))
        text, told = env.context, env.told
    if args.all:
        print(text)
        return
    print(tc.in_words(told))
    for x in told.get("parts") or []:
        print(f"  {x['label']:<34}{x['chars']:>7,}")
    print(f"  {'in all':<34}{told['chars']:>7,} characters" + (f", at most {tc.LIMIT:,}" if told.get("parts") else ""))


def _paths_cli(args):
    """`bento paths` — a chat as a tree of the ways it took (chatpaths.py), standing it at an earlier answer, carrying on with another way,
    naming one and holding two side by side. Works with the server down; don't move a chat that is answering."""
    from . import chatpaths as cp
    _cfg, store = _open_store(getattr(args, "user", ""))
    want, rest = args.conv, list(args.rest or [])
    convs = store.list_conversations(300)
    conv = next((c for c in convs if c["id"] == want), None) or next((c for c in convs if want and want.lower() in (c["title"] or "").lower()), None) or (convs[0] if convs and not want else None)
    if not conv:
        print("no chat like that. bento paths with nothing after it shows the newest one")
        sys.exit(2)
    cid, act = conv["id"], rest[0] if rest else "show"
    try:
        if act == "show":
            print(f"{conv['title'] or 'Untitled'}  ({cid})")
            print(cp.text(store, cid))
            return
        ends = {p["name"].lower(): p["end"] for p in cp.view(store, cid)["paths"]}
        at = lambda x: ends.get(x.lower(), x)                              # noqa: E731  a path by its name, or a turn by its id
        if act in ("go", "switch") and len(rest) == 2:
            cp.go(store, cid, rest[1]) if act == "go" else cp.switch(store, cid, at(rest[1]))
            got = cp.settle(store, cid)
            print(cp.text(store, cid))
            if got:
                print(f"{got['name']} was changed somewhere else since, so it stays as it is." if got.get("stays") else f"{got['name']} is as it was there (v{got['version']}, saved as v{got['saved']}).")
        elif act == "name" and len(rest) == 3:
            key = next((p["key"] for p in cp.view(store, cid)["paths"] if p["name"].lower() == rest[1].lower()), rest[1])
            print("named: " + cp.name(store, cid, key, rest[2]))
        elif act == "compare" and len(rest) == 3:
            c = cp.compare(store, cid, at(rest[1]), at(rest[2]))
            if c["fork"]:
                print("They parted after: " + c["fork"]["q"])
            for s in (c["a"], c["b"]):
                print(f"\n{s['path'] or s['turn']['q']}" + (f"  [{s['app']['name']} v{s['app']['version']}]" if s["app"] else ""))
                print("  asked: " + ("; ".join(s["asked"]) or "nothing more") + f"\n  took {s['took']:.0f} s, {s['read'] + s['wrote']:,} tokens" + (f", {s['changed']} lines changed" if s.get("changed") is not None else ""))
                print("  " + s["answer"][:600].replace("\n", "\n  "))
        else:
            print("bento paths [CHAT] · CHAT go TURN · CHAT switch PATH · CHAT name PATH NAME · CHAT compare ONE OTHER")
            sys.exit(2)
    except cp.PathError as e:
        print(str(e))
        sys.exit(2)


def _timetravel_cli(args):
    """`bento timetravel` — the checkpoints kept before each step that changed something,
    what going back to one would undo (`plan`, the same computation the desktop's
    scrubber shows), and `rewind ID --yes`. Reads the person's own database, so it works
    with the server down; a running server would keep writing, so stop the turn first.
    Forking onto another brain is the desktop's and the server's (it starts a turn)."""
    from . import timetravel as tt
    from . import users as usersmod
    cfg, store = _open_store(getattr(args, "user", ""))
    home = Path(store.path).parent
    a = args.action
    if a == "list":
        print(tt.text(store.db, args.conv or "", int(args.n or 30)))
        return
    if not args.id:
        print("say which checkpoint: bento timetravel list shows their ids")
        sys.exit(2)
    try:
        pl = tt.plan(store.db, home, args.id)
    except KeyError:
        print(f"no checkpoint {args.id!r}")
        sys.exit(2)
    except tt.Forged as e:
        print(str(e))
        sys.exit(2)
    print(f"going back to before {pl['point']['tool']} ({pl['point']['detail']}) would undo {pl['steps']} step(s):")
    for w in pl["words"]:
        print("  - " + w)
    for f in pl["restore"]:
        print("    put back " + f)
    for f in pl["remove"]:
        print("    set aside " + f)
    if pl["warning"]:
        print("  ! " + pl["warning"])
    if a == "rewind":
        if not args.yes:
            print("nothing changed: add --yes to rewind")
            return
        got = tt.rewind(store.db, home, args.id)
        print("rewound." + (f" What it replaced is in {got['aside']}" if got["aside"] else ""))


def _train_cli(args):
    """`bento train` — the Train app from a terminal: datasets from the Hugging Face Hub, a
    file or a teacher, a LoRA fine-tune of a small open model on this machine, the check
    on held-back examples, and the model in Ollama. It reads and runs the same files as the
    app (agentos/slm.py), with the server down. A teacher here is this machine's brain,
    asked directly."""
    import asyncio
    from . import executors, slm
    from . import users as usersmod
    from .slmdesk import Desk
    cfg, _store = _open_store(getattr(args, "user", ""))
    base = slm.root(usersmod.home_for(usersmod.current() or ""))
    a, rest = args.action, list(args.rest or [])
    one = rest[0] if rest else ""

    async def ask(system, prompt):
        text, _who, why = await executors.ask_brain(cfg, system, prompt, timeout=300)
        return text, why
    desk = Desk(lambda: cfg, None, ask=ask)

    def tok():
        # the Hub token the app keeps in the vault, for a private or gated dataset
        try:
            from . import vault
            return vault.get("hf.token", "train") or ""
        except Exception:
            return ""

    def need(what):
        if not one:
            print(f"say which: bento train {a} {what}")
            sys.exit(2)

    def fail(e):
        print(f"✗ {e.args[0] if isinstance(e, KeyError) and e.args else e}")
        sys.exit(1)

    def ds_line(d):
        left = d["rows"] - d.get("answers", 0)
        extra = f", {left} without an answer" if left else ""
        state = "" if d.get("state") == "ready" else f"  [{d.get('state')}]"
        return f"  {d['id']}  {d['name']:<28.28} {d['rows']:>6} examples{extra}  ({d['source']}){state}"

    def follow(jid):
        """Print a job's log as it grows, then its result."""
        off, last = 0, ""
        while True:
            j = slm.job(base, jid)
            chunk = slm.log(base, jid, off)
            off = chunk["offset"]
            for line in chunk["content"].splitlines():
                if line.strip():
                    print("    " + line[:200])
            where = j["phase"] + (f" {j['step']}/{j['total']}" if j["total"] and j["state"] == "running" else "")
            if j["state"] == "running" and where != last:
                print(f"  … {where}")
                last = where
            if j["state"] != "running":
                break
            time.sleep(2)
        if j["state"] != "done":
            print(f"✗ {j['state']}" + (f": {j['error']}" if j["error"] else ""))
            sys.exit(1)
        m = slm.model(base, jid)
        print(f"✓ {m['name']}  ({m['id']}, {m['bytes'] // 2**20} MB, from {m['base']})")
        print("  " + m["verdict"]["words"])
        print(f"  try it: bento train try {m['id']} \"...\"    use it: bento train ollama {m['id']}")

    try:
        if a == "status":
            st = slm.status(base)
            if not st["ready"]:
                print("Training is not installed on this machine.\n  bento train install    (PyTorch and "
                      "the Hugging Face libraries, in a folder of their own)")
            else:
                print(f"Training is ready. {st['hardware'].get('words')}")
                print(f"  the student this machine can train: {st['suggested_base']}")
            who, why = desk.teacher_name("")
            print(f"  teacher: {who}" if who else f"  no teacher: {why}")
            if st["busy"]:
                print(f"  training now: {st['busy'].get('name')}")
            print(f"  {st['datasets']} datasets, {st['jobs']} runs, {st['models']} models"
                  + ("" if st["ollama"] else "   (Ollama is not installed, so a model can be tried but not chosen as a brain)"))
            if st["ready"] and not st["models"]:
                print('\n  start with:  bento train make "sort support mail into billing, bug or other"')
        elif a == "install":
            from . import components
            comp = next((c for c in components.catalog() if c["id"] == slm.COMPONENT), None)
            if slm.ready():
                print(f"Training is already installed. {slm.hardware(fresh=True).get('words')}")
                return
            if not comp or not comp.get("available"):
                fail(ValueError((comp or {}).get("reason") or "this machine has no way to install it"))
            print(f"{comp['title']}\n  {comp['unlocks']}\n  licence: {comp['licence']}\n  into: {slm.stack_dir()}")
            if not args.yes and (not sys.stdin.isatty() or input("Install? [y/N] ").strip().lower() not in ("y", "yes")):
                print("nothing was installed (add --yes to skip the question)")
                return
            print("installing… this downloads a few gigabytes and can take several minutes")
            got = asyncio.run(components.install(slm.COMPONENT))
            if not got.get("ok"):
                fail(ValueError(got.get("message") or got.get("error") or "the install failed"))
            print(f"✓ {slm.hardware(fresh=True).get('words')}")
        elif a == "bases":
            for b in slm.BASES:
                print(f"  {b['id']:<40} {b['params']:>5}  {b['licence']:<10} {b['fits']}\n      {b['note']}")
        elif a == "datasets":
            rows = desk.datasets()
            print("\n".join(ds_line(d) for d in rows) if rows else
                  "no datasets yet: bento train search WORDS, bento train file PATH, or bento train write \"the task\"")
        elif a == "data":
            need("DATASET")
            d = slm.dataset(base, one)
            print(ds_line(d).strip())
            if d.get("system"):
                print(f"  the task: {d['system']}")
            if d.get("note"):
                print(f"  note: {d['note']}")
            for r in slm.rows(base, one, 8):
                print(f"  - {r['prompt'][:110]!r}\n      → {(r.get('response') or '(no answer yet)')[:110]!r}")
        elif a == "search":
            need("WORDS")
            for r in slm.hub_search(" ".join(rest)):
                print(f"  {r['repo']:<44.44} {r['downloads']:>9,} downloads  {r['licence'] or 'licence not stated'}"
                      + ("  [gated]" if r["gated"] else "") + (f"\n      {r['about'][:120]}" if r["about"] else ""))
        elif a == "preview":
            need("OWNER/NAME")
            want = {"prompt": args.prompt, "response": args.answer} if args.prompt else None
            v = slm.hub_preview(one, args.config, args.split, slm.PREVIEW_ROWS, tok(), want)
            ra = v["read_as"]
            print(f"{v['repo']} · {v['split']}" + (f" ({v['config']})" if v["config"] != "default" else "")
                  + (f" · splits: {', '.join(s['split'] if s['config'] == 'default' else s['config'] + '/' + s['split'] for s in v['splits'])}"
                     if len(v["splits"]) > 1 else ""))
            print("  columns: " + ", ".join(c + (" [prompt]" if c == ra["prompt"] else " [answer]" if c == ra["response"] else "")
                                            for c in v["columns"]))
            if not ra["prompt"]:
                print("  no column reads as a prompt by its name: pick one with --prompt COLUMN")
            for r in v["rows"]:
                print("  - " + " | ".join(f"{c}: {r.get(c, '')[:80]!r}" for c in v["columns"]))
            print(f"  import it with: bento train import {one}" + (f" --prompt {ra['prompt']}" if ra["prompt"] else "")
                  + (f" --answer {ra['response']}" if ra["response"] else ""))
        elif a == "import":
            need("OWNER/NAME")
            want = {"prompt": args.prompt, "response": args.answer} if args.prompt else None
            d = slm.import_hub(base, one, args.name, args.config, args.split, args.rows or 2000, want, args.task or "", tok())
            print("✓ imported\n" + ds_line(d))
            print(f"  read as: prompt = {d['how'].get('prompt')!r}, answer = {d['how'].get('response') or 'none'!r}")
        elif a == "file":
            need("PATH")
            d = slm.import_file(base, one, Path(one).expanduser().read_bytes(), args.name, None, args.task or "")
            print("✓ imported\n" + ds_line(d))
        elif a == "devices":
            # with the server down: the readings store, this machine's links and its diary
            from . import devboard, devevents, slmiot, teamlink
            from . import ties as tiesmod
            from .memory import Store
            from . import config as cfgmod
            if usersmod.enabled() and not usersmod.is_admin(usersmod.current() or ""):
                fail(ValueError("from a terminal, the machine's readings are an admin's. In the Train app you see your own."))
            have = slmiot.machines()
            names = {tiesmod.machine_of(lk): lk["label"] for lk in teamlink._load()["links"]}
            names.setdefault("here", teamlink.machine_name(cfg))     # the hub's own boards, named as Devices names it
            with usersmod.as_user(""):
                lines = [e for e in devevents.gather([Store(cfgmod.DB_PATH)], limit=4000) if e.get("event") in ("alarm", "cleared")]
            ended, still = devboard.episodes(lines)
            if not one:
                for k, items in have.items():
                    lab = names.get(k, k)
                    n = sum(1 for e in ended + still if str(e.get("machine") or "").lower() == lab.lower())
                    print(f"  {lab:<24.24} {sum(i['n'] for i in items.values()):>8,} readings of {len(items)} things, {n} alarms on record")
                if not have:
                    print("no readings are kept on this machine yet (a Pi or an ESP32 node set up in Devices sends them)")
                return
            key = next((k for k in have if names.get(k, k).lower() == one.lower() or k == one), None)
            if not key:
                fail(ValueError(f"no machine called {one!r} has readings here: bento train devices"))
            lab = names.get(key, key)
            eps = [e for e in ended + still if str(e.get("machine") or "").lower() == lab.lower()]
            things = [{"id": i, "name": " ".join(i.split(".")[-3::2]).replace("_", " ") if i.startswith("esp.") else
                       i.split(".")[-1].replace("_", " "), "onoff": ".binary_sensor." in i or ".switch." in i}
                      for i in have[key]]
            rows, how = slmiot.build(key, lab, things, eps, None, args.rows or 7)
            if not rows:
                fail(ValueError(slmiot.words(how)))
            kinds = [r["response"].split(": ", 1)[1] for r in rows if ": " in r["response"]]
            d = slm.add_dataset(base, args.name or lab + " readings", rows, "devices", lab,
                                args.task or slmiot.task_for(lab, kinds), how)
            print("✓ " + slmiot.words(how) + "\n" + ds_line(d))
        elif a in ("write", "answer"):
            need('"THE TASK"' if a == "write" else "DATASET")
            who, why = desk.teacher_name("")
            if why:
                fail(ValueError("no teacher can answer: " + why))

            async def go():
                if a == "write":
                    n = args.count or 100
                    print(f"{who} writes {n} examples, ten to a call ({(n + 9) // 10} calls)…")
                    d = desk.synth(args.name or "written examples", one, n)
                else:
                    d = desk.label(one, task=args.task or None)
                    print(f"{who} answers {d['progress']['want']} prompts, one call each…")
                task = desk.tasks[desk._key(d["id"])]
                seen = -1
                while not task.done():
                    await asyncio.sleep(1)
                    done = (slm.dataset(base, d["id"]).get("progress") or {}).get("done", 0)
                    if done != seen:
                        seen = done
                        print(f"  … {done}")
                return await task
            d = asyncio.run(go())
            print(("✓ " if not d.get("note") else "• ") + ds_line(d).strip() + (f"\n  {d['note']}" if d.get("note") else ""))
        elif a == "start":
            need("DATASET")
            hp = {k: v for k, v in (("epochs", args.epochs), ("learning_rate", args.lr), ("max_length", args.max_length)) if v}
            j = slm.start_job(base, args.name, one, args.base or "", hp, args.task or None)
            print(f"training {j['name']} ({j['id']}): {j['rows']} examples to learn from, {j['held']} held back, base {j['base']}")
            if not args.no_wait:
                follow(j["id"])
        elif a == "jobs":
            js = slm.jobs(base)
            for j in js:
                where = f"{j['phase']} {j['step']}/{j['total']}" if j["state"] == "running" else j["state"]
                print(f"  {j['id']}  {j['name']:<26.26} {where:<22} {j['base']}")
            if not js:
                print("no runs yet")
        elif a == "log":
            need("JOB")
            follow(one)
        elif a == "stop":
            need("JOB")
            print(f"{slm.stop_job(base, one)['state']}")
        elif a == "models":
            ms = slm.models(base)
            for m in ms:
                tag = f"  in Ollama as {m['ollama']}" if m.get("ollama") else ""
                print(f"  {m['id']}  {m['name']:<26.26} {m['verdict']['word']:<10} {m['bytes'] // 2**20:>5} MB  {m['base']}{tag}")
            if not ms:
                print("no models yet: bento train make \"what it should do\"")
        elif a == "examples":
            need("MODEL")
            m = slm.model(base, one)
            print(m["verdict"]["words"])
            for it in (slm.evaluation(base, one).get("items") or [])[:args.count or 10]:
                mark = "✓" if it["exact_after"] else "·"
                print(f"\n  {it['prompt'][:140]!r}\n    wanted  {it['want'][:120]!r}\n    before  {it['before'][:120]!r}\n  {mark} after   {it['after'][:120]!r}")
        elif a == "try":
            need("MODEL")
            if len(rest) < 2:
                print('say what to ask it: bento train try MODEL "a prompt"')
                sys.exit(2)
            got = slm.try_model(base, one, rest[1:])
            for x in got["answers"]:
                print(f"  {x['prompt'][:100]!r}\n    → {x['answer']!r}")
            print(f"  ({got['seconds']} s on {got['device']}, after loading)")
        elif a == "ollama":
            need("MODEL")
            if usersmod.enabled() and not usersmod.is_admin(usersmod.current() or ""):
                fail(ValueError("adding a model to this machine's Ollama is an admin's"))
            print("handing the weights to Ollama (it converts them, which can take minutes)…")
            m = slm.ollama_add(base, one)
            print(f"✓ in Ollama as {m['ollama']}. Choose it under Settings, AI providers, or: ollama run {m['ollama']}")
        elif a == "make":
            need('"WHAT IT SHOULD DO"')
            goal = " ".join(rest)

            async def go():
                plan = await desk.plan(goal)
                if args.count:
                    plan["examples"] = args.count
                if args.base:
                    plan["base"] = args.base
                if args.epochs:
                    plan["epochs"] = args.epochs
                print(f"The plan ({plan['how']}):\n  name      {plan['name']}\n  the task  {plan['task']}")
                print(f"  examples  {plan['examples']}, " + (f"from the Hub (search: {plan['hub_query']})" if plan["source"] == "hub"
                      else f"written by {plan['teacher'] or 'a teacher'} in about {plan['calls']} calls"))
                print(f"  student   {plan['base']}   ({slm.hardware().get('words')})")
                if plan.get("teacher_missing"):
                    fail(ValueError("no teacher can answer: " + plan["teacher_missing"]))
                if not args.yes:
                    if not sys.stdin.isatty() or input("Go? [y/N] ").strip().lower() not in ("y", "yes"):
                        print("nothing was started (add --yes to skip the question)")
                        return None
                r = desk.run(goal, plan)
                task = desk.tasks[desk._key(r["id"])]
                shown = ""
                while True:
                    cur = slm.run_get(base, r["id"])
                    if cur["steps"]:
                        line = f"{cur['steps'][-1]['title']}: {cur['steps'][-1]['detail']}"
                        if line != shown:
                            shown = line
                            print("  " + line[:230])
                    if task.done():
                        break
                    await asyncio.sleep(1)
                return slm.run_get(base, r["id"])
            r = asyncio.run(go())
            if r is None:
                return
            if r["state"] != "done":
                sys.exit(1)
            m = slm.model(base, r["model"])
            print(f"✓ {m['name']} ({m['id']})\n  try it: bento train try {m['id']} \"...\"    use it: bento train ollama {m['id']}")
    except (KeyError, ValueError, OSError, slm.HubError) as e:
        fail(e)


def _arena_cli(args):
    """`bento arena` — the Arena from a terminal: the same task to two to four brains at
    once, run by the server (the gate, the ledger and the folders are its), shown here as
    a table that updates until every brain is done. `brains` lists what can be seated;
    `show ID` reads a finished arena with the server down."""
    from . import arena as ar
    from . import users as usersmod
    cfg, _store = _open_store(getattr(args, "user", ""))
    uid = usersmod.current() if usersmod.enabled() else ""
    port = int(cfg.get("port") or 8321)
    a = args.action
    if a == "show" or (a == "list" and args.arg):
        got = ar.load(uid, args.arg)
        print(ar.text(got) if got else f"no arena {args.arg!r}")
        return
    if a == "list":
        rows = ar.recent(uid)
        for r in rows:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created"]))
            print(f"  {r['id']}  {when}  {r['status']:<8} {' vs '.join(r['brains'])}\n      {r['task']}")
        if not rows:
            print("no arenas yet: bento arena run \"a task\" --vs 1 --vs 2  (bento arena brains lists them)")
        return
    try:
        info = _api_call(port, "/api/arena")
    except OSError:
        print("the Arena runs in the server, and it is not running. Start it with `bento serve`.")
        sys.exit(1)
    if info.get("error"):
        print(info["error"])
        sys.exit(1)
    choices = info.get("choices") or []
    if a == "brains":
        for i, c in enumerate(choices, 1):
            print(f"  {i:>2}. {c['label']:<40} --vs {c['executor']}:{c['model']}")
        return
    if a == "stop":
        print(_api_call(port, f"/api/arena/{args.arg}/stop", "POST", {}))
        return
    # run
    picks = []
    for v in args.vs or []:
        if v.isdigit() and 1 <= int(v) <= len(choices):
            c = choices[int(v) - 1]
            picks.append({"executor": c["executor"], "model": c["model"]})
        else:
            ex, _, model = v.partition(":")
            picks.append({"executor": ex, "model": model})
    got = _api_call(port, "/api/arena", "POST", {"task": args.arg, "contenders": picks})
    if got.get("error"):
        print(got["error"])
        sys.exit(2)
    aid = got["id"]
    print(f"arena {aid}: every brain works in {got['folder']}/<n>-<brain>")
    last = ""
    while True:
        cur = _api_call(port, f"/api/arena/{aid}")
        txt = ar.text(cur)
        if txt != last:
            print(txt + "\n")
            last = txt
        if not cur.get("live"):
            break
        time.sleep(2)


def _drama_cli(args):
    """`bento drama` — the crew's latest episode (drama.story): the argument, the
    tantrum, the fix, the ship, in words; `strip FILE.png` paints it as the four-panel
    strip with the watermark (comic.manga), the same picture the desktop offers. What a
    terminal cannot make is the clip with voices; that is recorded by the desktop page,
    and this says so. Reads the person's own drama.json, so it works with the server down.
    """
    from . import comic, drama
    from . import avatars as av
    from . import users as usersmod
    cfg, store = _open_store(getattr(args, "user", ""))
    uid = usersmod.current() if usersmod.enabled() else ""
    beats = drama.load(uid)
    st = drama.story(beats, cfg)
    a = args.action
    if a in ("show", "story"):
        print(drama.text(st))
        if st["panels"]:
            print("\n  bento drama strip FILE.png paints it; the clip with voices is made on the desktop"
                  " (Drama reel).")
    elif a == "beats":
        for b in beats[-int(args.n or 20):]:
            when = time.strftime("%H:%M", time.localtime(b["ts"]))
            print(f"  {when}  {b['kind']:<9} {drama.label(b['who'], cfg)}: {b.get('text', '')}")
        if not beats:
            print("no beats yet")
    elif a == "strip":
        out = Path(args.file or "drama.png").expanduser()
        av.ensure(store, cfg)
        out.write_bytes(comic.manga(store, cfg, st["panels"], st["title"]))
        print(f"wrote {out} ({len(st['panels'])} panels)")
    elif a == "clear":
        print(f"forgot {drama.clear(uid)} beats")


def _demo_cli(args):
    """`bento demo warehouse`: a hub, three zone Pis and six ESP32 nodes to play with, in a sandbox
    of their own (demos/warehouse.py), on this machine's brain or the scripted one. Start waits and
    prints each step; the floor page and the hub are then on loopback."""
    from .demos import warehouse as wh
    if args.name not in ("", "warehouse"):
        sys.exit(f"there is no demo called {args.name!r}; `bento demo` lists them")
    a = args.action
    if not args.name:
        st = wh.status()
        print("  warehouse   a hub, three zone Pis and six ESP32 nodes running a warehouse (simulated)")
        print(f"              {st['phase']}" + (f": {wh.keyed_urls()['floor']}" if st["phase"] == "ready" else ""))
        print("\n  bento demo warehouse          start it (on your brain, or --scripted)")
        print("  bento demo warehouse stop     stop it")
        return
    if a == "stop":
        wh.stop()
        print("the warehouse demo is stopped. Its homes are kept, so the next start is quick; --fresh starts over.")
        return
    if a == "status":
        st = wh.status()
        print(f"warehouse demo: {st['phase']}" + (f", {st['step'].lower()}" if st["phase"] == "starting" else ""))
        if st.get("error"):
            print(f"  {st['error']}")
        if st["phase"] == "ready":
            print(f"  floor  {wh.keyed_urls()['floor']}\n  hub    {wh.keyed_urls()['hub']}\n  brain  {st['brain']}")
        return
    if a == "floor":
        try:
            fl = wh.floor()
        except OSError:
            sys.exit("the warehouse demo isn't running: bento demo warehouse")
        for z, ns in fl["zones"].items():
            print(z)
            for n in ns:
                vals = ", ".join(f"{e['name']} {_demo_value(e)}" for e in n["ents"])
                print(f"  {n['node']:<9} {n['title']:<13} {vals}")
        return
    if a == "poke":
        if len(args.rest) != 3:
            sys.exit('bento demo warehouse poke NODE "ENTITY" VALUE   e.g. poke cold-2 Compressor off')
        try:
            out = wh.poke(*args.rest)
        except OSError:
            sys.exit("the warehouse demo isn't running: bento demo warehouse")
        if not out.get("ok"):
            sys.exit(out.get("error") or "that didn't work")
        print(f"{out['node']}: {out['entity']} is now {out['value']}")
        return
    from .config import load_config
    st = wh.start(load_config(), scripted=args.scripted, fresh=args.fresh)
    if st.get("error"):
        sys.exit(st["error"])
    if st.get("note"):
        print(st["note"])
    if st["phase"] == "ready":
        print("the warehouse demo is already running")
    elif args.no_wait:
        print(f"starting; `bento demo warehouse status` says how far it got. Logs: {st['dir']}")
        return
    else:
        print(f"starting the warehouse demo on {st['brain']}" + ("" if st["set_up"] else
              ". The first start sets the three zones up from the hub and takes a minute or two."))
        said = ""
        while st["phase"] == "starting":
            if st["step"] and st["step"] != said:
                said = st["step"]
                print(f"  {st['done'] + 1}/{st['of']} {said}")
            time.sleep(0.5)
            st = wh.status()
        if st["phase"] != "ready":
            sys.exit(st.get("error") or f"it stopped. Logs: {st['dir']}")
    doors = wh.keyed_urls()
    print(f"\n  the floor  {doors['floor']}   readings live, and trouble to cause")
    print(f"  the hub    {doors['hub']}   ask it in Chat")
    print("\n  try asking:")
    for t in st["try"]:
        print(f"    {t}")
    print("\n  bento demo warehouse poke cold-2 Compressor off   trips cold room B's compressor")
    print("  bento demo warehouse stop                         ends it")
    if args.open:
        import webbrowser
        webbrowser.open(wh.keyed_urls()["floor"])


def _demo_value(e: dict) -> str:
    v = e["value"]
    if e["domain"] == "binary_sensor":
        return ("open" if v else "shut") if "door" in e["name"].lower() else ("yes" if v else "no")
    if e["domain"] in ("switch", "light", "fan"):
        return "on" if v else "off"
    if isinstance(v, float):
        return f"{v:.{e.get('decimals', 1)}f}" + (f" {e['uom']}" if e.get("uom") else "")
    return str(v)


def _office_cli(args):
    """`bento office` — the Office playground, as a terminal can have it.

    The TUI face of a place that is otherwise a picture: which departments there are,
    who sits in each, and the same editor as the desktop's (office.py's closed set).
    What a terminal cannot have is the animation — agents walking over to ask each
    other, papers flying to a desk — and this says so rather than pretending; the
    live version of "who is doing what" in a terminal is `bento flow runs` and the
    chat TUI. Reads and writes config directly, so it works with the server down.
    """
    from . import office as of
    from . import config as _cfgmod
    cfg, store = _open_store(getattr(args, "user", ""))
    a, rest = args.action, list(args.args or [])

    def done(msg):
        _cfgmod.save_config(cfg)
        of.record(store, msg)
        print(of.text(of.view(cfg, store)))

    try:
        if a in ("show", "list"):
            print(of.text(of.view(cfg, store)))
            # who is at work right now: the same rows Telegram's /office draws
            from . import playground as _pg
            print("\n  Right now:")
            for ln in _pg.rollcall_text(_pg.rollcall(store, cfg, lead_busy=None)).splitlines():
                print("    " + ln)
            print("\n  The desktop's Office app animates this: agents walk over to ask each other,"
                  "\n  huddles gather in the meeting room. A terminal shows the plan, not the play.")
            return
        if a == "styles":
            for k, st in of.STYLES.items():
                print(f"  {k:<8} {st['label']:<16} {st['blurb']}")
            return
        if a == "style" and rest:
            of.save(cfg, store, {"style": " ".join(rest)})
            return done(f"style set to {of.current(cfg)['style']}")
        if a == "name" and rest:
            of.save(cfg, store, {"name": " ".join(rest)})
            return done(f"office renamed to {of.current(cfg)['name']}")
        if a == "move" and rest:
            of.place(cfg, store, rest[0], " ".join(rest[1:]), getattr(args, "color", "") or "")
            return done(f"{rest[0]} moved to {' '.join(rest[1:]) or of.FLOOR}")
        if a == "dept-rm" and rest:
            name = " ".join(rest).lower()
            cur = of.current(cfg)["departments"]
            left = [d for d in cur if d["name"].lower() != name]
            if len(left) == len(cur):
                raise ValueError(f"there is no department called '{' '.join(rest)}'")
            of.save(cfg, store, {"departments": left})
            return done(f"department {' '.join(rest)} removed; its people are on the open floor")
        if a in ("meeting", "lounge") and rest:
            of.save(cfg, store, {a: rest[0].lower() in ("on", "yes", "true", "1")})
            return done(f"{a} {'on' if of.current(cfg)[a] else 'off'}")
        if a == "decor":
            of.save(cfg, store, {"decor": [x for x in rest if x.lower() != "none"]})
            return done("decor: " + (", ".join(of.current(cfg)["decor"]) or "none"))
        if a == "pet" and rest:
            of.save(cfg, store, {"pet": rest[0]})
            return done(f"pet: {of.current(cfg)['pet']}")
        if a == "look" and rest:
            # how the desktop draws it: 3D rooms around the Brain, the flat comic plan, or an island
            of.save(cfg, store, {"look": rest[0]})
            return done(f"look: {of.LOOKS[of.current(cfg)['look']]}")
        if a == "setting":
            # the place the town stands in: one of office.SETTINGS. Naming one turns the town on,
            # as the desktop's Design panel and "Describe it" do.
            cur = (of.current(cfg).get("island") or {}).get("setting", "island")
            if not rest:
                for k, d in of.SETTINGS.items():
                    print(f"  {'▸' if k == cur else ' '} {k:<8} {d}")
                if of.current(cfg).get("look") != "island":
                    print("\n  The office is not drawn as a town yet: bento office setting NAME turns it on.")
                return
            of.save(cfg, store, {"look": "island", "island": {"setting": rest[0]}})
            now = of.current(cfg)["island"]["setting"]
            return done(f"setting: {now} · {of.SETTINGS[now]}")
        if a == "island":
            # the town builder (look "island"): houses per district, the railway, the trees.
            # The same closed set as the desktop's Design panel and the agent's set_office.
            isl = dict(of.current(cfg).get("island") or of.ISLAND_DEFAULT)
            isl["houses"] = dict(isl.get("houses") or {})
            if not rest:
                v = of.view(cfg, store)
                print(f"  {of.island_text(v)}")
                for r in v["rooms"]:
                    if r["kind"] == "dept":
                        n = of.houses_of(isl, r["name"], v)
                        print(f"    {r['name']:<20} {'▮' * n}{'·' * (of.MAX_HOUSES - n)} {n}  {r.get('brings_words', '')}")
                if v.get("grows_words"):
                    print(f"    {'For everybody':<20} {v['grows_words']}")
                if v["office"].get("look") != "island":
                    print("\n  The office is not drawn as a town yet: bento office look island")
                print("\n  The desktop draws it: Settings → Appearance → Scene → Town, or the Office's look.")
                return
            what = rest[0].lower()
            if what == "houses" and len(rest) >= 3:
                dept = " ".join(rest[1:-1])
                known = {d["name"].lower(): d["name"] for d in of.current(cfg)["departments"]}
                if dept.lower() not in known:
                    raise ValueError(f"there is no department called '{dept}' — the office has: "
                                     f"{', '.join(known.values()) or 'none yet'}")
                isl["houses"][known[dept.lower()]] = rest[-1]
                of.save(cfg, store, {"island": isl})
                return done(f"island: {known[dept.lower()]} grows {of.current(cfg)['island']['houses'][known[dept.lower()]]} houses")
            if what == "train" and len(rest) == 2:
                isl["train"] = rest[1].lower() in ("on", "yes", "true", "1")
                of.save(cfg, store, {"island": isl})
                return done(f"island: train {'on' if isl['train'] else 'off'}")
            if what == "setting" and len(rest) == 2:
                isl["setting"] = rest[1]
                of.save(cfg, store, {"island": isl})
                return done(f"island: setting {of.current(cfg)['island']['setting']}")
            if what == "trees" and len(rest) == 2:
                isl["trees"] = rest[1]
                of.save(cfg, store, {"island": isl})
                return done(f"island: trees {of.current(cfg)['island']['trees']}")
            if what == "look":
                # how it looks in its setting: parts and colours (office.LOOK_PARTS, LOOK_COLORS)
                if len(rest) == 1:
                    now = isl.get("look") or {}
                    for k, p in of.LOOK_PARTS.items():
                        print(f"  {k:<7} {now.get(k, 'as the setting has it'):<22} {' | '.join(p)}")
                    for k, p in of.LOOK_COLORS.items():
                        print(f"  {k:<7} {now.get(k, 'as the setting has it'):<22} {p}, a colour like #3fa9b5")
                    return
                if rest[1].lower() == "none" and len(rest) == 2:
                    isl["look"] = {}
                elif len(rest) == 3:
                    isl["look"] = {**(isl.get("look") or {}), rest[1].lower(): "" if rest[2].lower() == "none" else rest[2]}
                else:
                    raise ValueError("island look FIELD VALUE · island look FIELD none · island look none")
                of.save(cfg, store, {"look": "island", "island": isl})
                now = of.current(cfg)["island"].get("look") or {}
                return done("island: look " + (", ".join(f"{k} {x}" for k, x in now.items()) or "as the setting has it"))
            raise ValueError("island · island look · island setting NAME · island houses DEPARTMENT N · island train on|off · island trees few|some|lots")
        if a == "tour":
            from . import towntour
            print(towntour.text(towntour.stops(cfg, store)))
            print("\n  Approvals open on the desktop are counted there, not here.")
            return
        if a == "towns":
            # the shelf (townkit.py): ready-made towns, kept ones, ones from a file
            from . import townkit as tk
            what, more = (rest[0].lower(), " ".join(rest[1:])) if rest else ("", "")
            if not rest:
                print(tk.text(cfg, store))
                return
            if what == "use" and more:
                name = tk.use(cfg, store, more)["pkg"]["name"]
                return done(f"the office stands in {name} now · bento office towns undo puts the last one back")
            if what == "look" and more:
                name = tk.use(cfg, store, more, look=True)["pkg"]["name"]
                return done(f"the town looks like {name} now, with what you built · bento office towns undo puts the look back")
            if what == "undo" and not more:
                if not tk.undo(cfg, store):
                    raise ValueError("there is no earlier town to go back to")
                return done("the town from before is back. Run it again to swap them.")
            if what in ("keep", "keeplook") and more:
                row, left = tk.keep(cfg, store, more, look=what == "keeplook")
                said = f"{row['pkg']['name']} is on the shelf"
            elif what == "add" and more:
                try:
                    row, left = tk.add(store, Path(more).expanduser().read_bytes()[:tk.MAX_BYTES + 1])
                except OSError as e:
                    raise ValueError(f"could not read {more}: {e.strerror}") from None
                said = f"{row['pkg']['name']} is on the shelf · open it with: bento office towns use {row['pkg']['name']}"
            elif what == "rm" and more:
                said, left = f"{tk.remove(store, more)} is off the shelf", []
            elif what == "export" and len(rest) >= 3:
                pkg, left = tk.export(cfg, store, " ".join(rest[1:-1]))
                out = Path(rest[-1]).expanduser()
                if out.exists():
                    raise ValueError(f"{out} is already there")
                out.write_text(json.dumps(pkg, indent=1))
                said = f"{pkg['name']} is in {out}"
            else:
                raise ValueError("bento office towns [use NAME | look NAME | keep NAME | keeplook NAME | add FILE | export NAME|now FILE | rm NAME | undo]")
            of.record(store, "towns: " + said)
            print("✓ " + said + (f"\n  Left out: {', '.join(left)}." if left else ""))
            return
        if a == "town":
            # what the Town's game and its editor built. Playing needs the picture, so a terminal
            # shows it, and can put back the town from before the last session.
            from . import town as tw
            if not rest:
                print(tw.text(tw.load(cfg, store)))
                return
            if rest == ["undo"]:
                got = tw.restore(cfg, store)
                if got is None:
                    raise ValueError("there is no earlier town to go back to")
                of.record(store, "town put back: " + tw.summary(got))
                print("✓ the town from before the last session is back. Run it again to swap them.")
                print(tw.text(got))
                return
            raise ValueError("bento office town · bento office town undo")
        if a == "design" and rest:
            # the same designer as the Office's "Describe it": the machine's brain picks
            # from the closed set, and with nothing answering the words are matched
            import asyncio as _aio
            from . import executors as _ex
            desc = " ".join(rest)[:300]
            v = of.view(cfg, store)
            system, prompt = of.design_prompt(desc, v)
            raw, who = _aio.run(_ex.ask_once(cfg, system, prompt))
            patch, dropped = of.read_design(raw, v["agents"]) if raw else ({}, [])
            how = f"designed by {who}" if patch else (
                "nothing answered, so this matched the words you used" if _ex.has_brain(cfg)
                else "no brain is set up, so this matched the words you used")
            patch = patch or of.from_words(desc)
            if not patch:
                raise ValueError("that did not name anything an office can have — try a style "
                                 "(space station, loft, greenhouse…), a pet, decor, or 'called …'")
            of.save(cfg, store, patch)
            print(f"  {how[0].upper() + how[1:]}.")
            if dropped:
                print(f"  not used: {', '.join(dropped)}")
            return done(f"office designed from \"{desc}\" ({how})")
        if a == "picture":
            # the roll call as a PNG — for a box with no screen and no channel set up
            from . import comic, playground as _pg
            path = rest[0] if rest else "office.png"
            rows = _pg.rollcall(store, cfg, lead_busy=None)
            with open(path, "wb") as f:
                f.write(comic.rollcall_image(store, cfg, rows, of.current(cfg)["name"]))
            print(f"✓ the office, drawn to {path}")
            return
        if a == "visit":
            # a linked team's office, as that link lets you see it: the same answer the
            # desktop's Visit shows (fabric.office_for_link over there, clean_office here)
            import asyncio as _aio
            from . import teamlink, users as _users
            from . import fabric as _fab
            owner = getattr(args, "user", "") or ""
            if not rest:
                names = [lk["label"] for lk in teamlink.links(owner)]
                print("  bento office visit LINK — linked: " + (", ".join(names) or "none (bento link request ADDRESS)"))
                return
            lk = teamlink.find(owner, rest[0])
            if not lk:
                raise ValueError(f"no link called '{rest[0]}'")
            if lk.get("kind") == "account":
                peer = lk.get("peer") or ""
                theirs = next((x for x in teamlink.links(peer) if x.get("kind") == "account"
                               and x.get("pair_id") == lk.get("pair_id")), None)
                if not theirs:
                    raise ValueError("the other account has ended this link")
                with _users.as_user(peer):
                    got = _fab.office_for_link(_users.store_for(peer), _users.cfg_for(peer), theirs["label"])
            else:
                got = _aio.run(teamlink.call(lk, {"op": "office"}, timeout=15))
            if not got.get("ok"):
                raise ValueError(teamlink.plain(got.get("error") or "no answer", 200, newlines=False))
            for ln in teamlink.visit_text(lk["label"], teamlink.clean_office(got)).splitlines():
                print("  " + ln)
            print("\n  Ask one of them through yours: in chat, @researcher ask NAME@" + lk["label"] + ": …")
            return
        if a == "snap":
            # Snap from a terminal: the same function as the Office's button. A linked
            # WhatsApp is held by the running server, so it is said, not attempted.
            import asyncio as _aio
            from . import playground as _pg
            from . import whatsapp as _wa
            from .telegram import TelegramBridge
            to = (rest[0].lower() if rest else "")
            if to not in ("", "telegram", "whatsapp"):
                raise ValueError("snap to telegram or whatsapp (or neither, for every channel set up)")
            tg = TelegramBridge(cfg, store, None, None)
            wa = None if _wa.conf(cfg).get("mode") == "baileys" else _wa.WhatsAppBridge(cfg, store, None, None)
            out = _aio.run(_pg.snap(cfg, store, tg, wa, to, lead_busy=None))
            for n in out["notes"]:
                print(f"  {n}")
            if not out["sent"]:
                sys.exit(1)
            print(f"✓ the office, sent to {' and '.join(out['sent'])}")
            return
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(2)
    print("  bento office [show] · styles · style NAME · name TEXT · move AGENT [DEPARTMENT] [--color C]\n"
          "  dept-rm DEPARTMENT · meeting on|off · lounge on|off · decor plants coffee … · pet cat|dog|robot|none\n"
          "  look 3d|flat|island · island [houses DEPARTMENT N | train on|off | trees few|some|lots] · town [undo]\n"
          "  design WORDS · snap [telegram|whatsapp] · picture [FILE.png] · visit LINK",
          file=sys.stderr)
    sys.exit(2)


def _avatar_cli(args):
    """`bento avatar` — the crew's characters in a terminal, and the same editor.

    The TUI face of the character feature. The drawing is the SAME pixel grid the
    desktop's PNGs are cut from, printed two rows per line with half blocks, so the
    person on an SSH session is the same person as on the desktop and the phone.
    Without colour (a pipe, NO_COLOR) it prints each character in words instead.
    Reads and writes the rows directly, so it works with the server down; an open
    desktop shows an edit made here the next time it loads the crew.
    """
    import os as _os
    from . import avatars as av
    cfg, store = _open_store(getattr(args, "user", ""))
    colour = sys.stdout.isatty() and not _os.environ.get("NO_COLOR")
    people = av.ensure(store, cfg)

    def resolve(name: str) -> str:
        low = (name or "").strip().lower().lstrip("@")
        if low in ("me", "you"):
            return av.ME
        if low in ("agent", "") or low == (cfg.get("agent_name") or "").lower():
            return av.AGENT
        return name

    if args.action == "list":
        if not colour:
            for p in people:
                print(f"  {p['label']:<16} {p['about']}")
            return
        # faces side by side, six to a row, names under them
        for i in range(0, len(people), 6):
            row = people[i:i + 6]
            faces = [av.terminal(p["recipe"], crop="face") for p in row]
            for ln in range(len(faces[0])):
                print("  " + "  ".join(f[ln] if f[ln].strip() else " " * 14 for f in faces))
            print("  " + "  ".join(p["label"][:14].center(14) for p in row))
            print()
        print("  bento avatar show NAME · set NAME hair=pink style=bun glasses=yes · reroll NAME\n"
              "  bento avatar design NAME \"a calm lead with a grey bun, in a violet blazer\"")
        return

    key = resolve(args.name)
    if not av.is_known(store, cfg, key):
        print(f"nobody called '{args.name}' has a character here — "
              f"one of: {', '.join(p['label'] for p in people)}")
        sys.exit(2)
    label = next(p["label"] for p in people if p["key"] == key)
    try:
        if args.action == "reroll":
            av.reroll(store, cfg, key)
        elif args.action == "design":
            # The same designer as the editor's box: the machine's model picks from the
            # closed set; with none answering, the palette's words in the description.
            from . import providers
            from .teamlink import plain
            desc = plain(" ".join(args.changes), 300, newlines=False)
            if len(desc) < 3:
                print('  bento avatar design NAME "a calm lead with a grey bun and glasses, in a violet blazer"')
                sys.exit(2)
            patch, dropped, note, how, model = {}, [], "", "words", cfg.get("default_model", "")
            if model:
                system, prompt = av.design_prompt(desc, label)
                try:
                    import asyncio as _aio
                    raw = _aio.run(_aio.wait_for(providers.complete(cfg, model, prompt, system=system), 25))
                    patch, dropped, note = av.read_design(raw)
                    how = "model" if patch else how
                except Exception:
                    pass
            if not patch:
                patch = av.from_words(desc)
            if not patch:
                print("  that did not name anything a character can have — try a hair colour or style,\n"
                      "  glasses, a colour to wear, or blazer / hoodie")
                sys.exit(2)
            av.update(store, cfg, key, patch)
            print(f"  designed by {model}" + (f" — {note}" if note else "") if how == "model" else
                  "  no model answered, so this matched the words you used")
            if dropped:
                print(f"  left out (not an option): {', '.join(dropped)}")
        elif args.action == "set":
            patch = {}
            for kv in args.changes:
                if "=" not in kv:
                    print(f"'{kv}' — write changes as field=value, e.g. hair=pink")
                    sys.exit(2)
                k, v = kv.split("=", 1)
                patch[k.strip()] = v.strip()
            av.update(store, cfg, key, patch)
    except ValueError as e:
        print(e)
        sys.exit(2)
    rec = av.recipe_for(store, key)
    if colour:
        for ln in av.terminal(rec):
            print("  " + ln)
    print(f"  {label}: {av.describe(rec)}")
    if args.action == "show":
        pal = av.palette()
        print(f"  set with: skin={'|'.join(x['name'] for x in pal['skin'])}\n"
              f"            hair={'|'.join(x['name'].replace(' ', '-') for x in pal['hair'])}\n"
              f"            style={'|'.join(pal['style'])}  shirt={'|'.join(x['name'] for x in pal['shirt'])}\n"
              f"            pants={'|'.join(x['name'] for x in pal['pants'])}  outfit={'|'.join(pal['outfit'])}\n"
              f"            glasses=yes|no  blush=yes|no")


def _team_draft(args, cfg, store, colour):
    """`bento team draft "<what it should do>"` — the agent editor's Draft it, in a
    terminal: the machine's brain drafts the name, the persona, the tools, the look and
    any new skills it would bring; ALL of it is printed in full before anything is
    written, and saving is a question (or `--yes`). The same save as the editor's
    (flows.save_specialist), so a skill of that name that already exists is kept."""
    import asyncio as _asyncio
    from . import avatars as av
    from . import flows as flowsmod
    from .tools import TOOL_SCHEMAS
    desc = " ".join(x for x in [args.name, args.model, *(getattr(args, "more", None) or [])] if x).strip()
    if not desc:
        print('say what it should do:  bento team draft "someone who files the invoices that arrive"')
        return 2
    tools = [{"name": t["name"], "description": t.get("description", "")} for t in TOOL_SCHEMAS]
    print("drafting — the brain designs it, this can take a minute…")
    d = _asyncio.run(flowsmod.compose_subagent(cfg, store, desc, tools))
    if d.get("error"):
        print(d["error"])
        return 1
    b = (lambda t: f"\033[1m{t}\033[0m") if colour else (lambda t: t)
    rec = av.clean({**av.recipe_for(store, d["name"]), **(d.get("look") or {})})
    print(f"\n{b('@' + d['name'])}  ·  drafted by {d.get('model_used') or 'the brain'}\n")
    if colour:
        for line in av.terminal(rec, crop="face"):
            print("  " + line)
    print(f"{b('Look')}     {av.describe(rec)}" + (f" — {d['look_note']}" if d.get("look_note") else ""))
    print(f"{b('Persona')}")
    for para in (d.get("soul") or "").splitlines() or [""]:
        print("  " + para)
    print(f"{b('Tools')}    {', '.join(d.get('tools') or []) or 'the safe read-only set'}")
    print(f"{b('Skills')}   {', '.join(d.get('skills') or []) or 'none installed that fit'}")
    for sk in d.get("new_skills") or []:
        print(f"\n{b('New skill')} {sk['name']} — {sk['description']}")
        for line in sk["content"].splitlines():
            print("  │ " + line)
    print(f"{b('Limits')}   {d['autonomy_cap']} · {d['max_steps']} steps · {d['max_seconds']}s")
    for w in d.get("warnings") or []:
        print(f"  note: {w}")
    if store.get_subagent(d["name"]):
        print(f"\n@{d['name']} already exists — nothing saved. Edit it in Settings → Agents, "
              f"or draft again with different words.")
        return 1
    if not getattr(args, "yes", False):
        if not sys.stdin.isatty():
            print("\nnot saved — run again with --yes to save it as shown")
            return 0
        ans = input(f"\nSave @{d['name']}" + (f" and create {len(d['new_skills'])} new skill(s)"
                    if d.get("new_skills") else "") + "? [y/N] ").strip().lower()
        if ans not in ("y", "yes"):
            print("not saved")
            return 0
    rep = flowsmod.save_specialist(store, cfg, {k: v for k, v in d.items() if k in (
        "name", "soul", "tools", "skills", "autonomy_cap", "max_steps", "max_seconds", "new_skills", "look")})
    print(f"saved @{d['name']}" + (f" · created {', '.join(rep['skills_created'])}" if rep["skills_created"] else "")
          + (f" · kept your existing {', '.join(rep['skills_kept'])}" if rep["skills_kept"] else ""))
    if rep["look_error"]:
        print(rep["look_error"])
    print(f"address it in chat with @{d['name']} — change anything in Settings → Agents")
    return 0


def _team_cli(args):
    """`bento team` — who answers on which AI provider, in a terminal.

    The TUI face of Settings → Team & Communications. `list` prints each agent with
    the brain it answers on RIGHT NOW (fabric.agent_brain — the same answer the Crew
    stage's tag and the chat's chip show) and why, if that is not its pin. `set`
    pins one agent through the same door the page and the agent's tool use
    (fabric.set_agent_model). `own on|off` is the team switch. Works with the server
    down: the roster is read from the database, and the switch is written to the
    machine's config — and, when a server is running, sent to it too, so it applies
    now rather than at the next start.
    """
    import json as _json
    import urllib.request
    from . import avatars as av
    from . import config as cfgmod
    from . import fabric as fabricmod
    cfg, store = _open_store(getattr(args, "user", ""))
    colour = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    act = args.action
    if act == "draft":
        return _team_draft(args, cfg, store, colour)
    if act == "log":
        # every time agents talked to each other, from the runs (fabric.talk_log): works
        # with the server down, like `bento flow runs`
        log = fabricmod.talk_log(store, 30)
        if not log:
            print("  your agents haven't talked to each other yet")
            return
        kinds = {"freetalk": "free talk", "huddle": "huddle", "ask": "asked"}
        for e in log:
            when = time.strftime("%d %b %H:%M", time.localtime(e["when"]))
            who = (f"{e['who'][0]} → {e['who'][1]}" if e["kind"] == "ask"
                   else ", ".join(e["who"]))
            n = "" if e["kind"] == "ask" else f"  ({e['messages']} message{'s' if e['messages'] != 1 else ''})"
            print(f"  {when}  {kinds.get(e['kind'], e['kind']):<9}  {who}{n}")
            if e["title"]:
                print(f"      {e['title'][:110]}")
            if e["kind"] == "ask" and e["detail"]:
                print(f"      ↳ {e['detail'][:110]}")
            print(f"      bento flow events {e['run_id']}")
        return
    if act == "freetalk":
        # the person lets the team talk among themselves; the agents run in the server,
        # so this is the same route the Settings panel uses, and it needs a server
        port = int(cfg.get("port", 8321))
        what = (args.name or "").strip()
        if what == "stop":
            live = [t for t in (_api_call(port, "/api/team/freetalk").get("talks") or [])
                    if t.get("status") == "running"]
            if not live:
                print("  nobody is talking")
                return
            got = _api_call(port, f"/api/team/freetalk/{live[0]['id']}/stop", "POST", {})
            print("  stopping them now" if got.get("ok") else f"  {got.get('error', got)}")
            return
        if not args.yes:
            try:
                st = _api_call(port, "/api/team/freetalk")
            except OSError:
                st = {"error": "no server answered. Start one with: bento serve"}
            live = [t for t in (st.get("talks") or []) if t.get("status") == "running"]
            if live:
                t = live[0]
                print(f"  your team is talking: {', '.join(t['agents'])}, {t['messages']} of "
                      f"{t['max_messages']} messages\n  bento team freetalk stop")
                return
            print("  Free talk lets your agents talk among themselves for a few minutes.\n"
                  "  It's experimental and every message is a model call. With --act they can\n"
                  "  also use their tools; anything that needs permission still asks you.\n"
                  "  Everything is kept: Chat, the runs, and the ledger.\n\n"
                  "  bento team freetalk \"what should we try next?\" --minutes 5 --messages 20 --yes\n"
                  "  options: --agents a,b  --act  · stop it with: bento team freetalk stop"
                  + (f"\n\n  ({st['error']})" if st.get("error") else ""))
            return
        body = {"topic": what, "minutes": args.minutes, "messages": args.messages,
                "mode": "act" if args.act else "talk", "understood": True,
                "agents": [a.strip() for a in (args.agents or "").split(",") if a.strip()]}
        try:
            got = _api_call(port, "/api/team/freetalk", "POST", body)
        except OSError:
            print("  no server answered. Free talk runs in the server: bento serve")
            sys.exit(2)
        if not got.get("ok"):
            print(f"  {got.get('error') or got.get('detail') or got}")
            sys.exit(2)
        t = got["talk"]
        print(f"  {', '.join(t['agents'])} are talking, for up to {t['minutes']} min or "
              f"{t['max_messages']} messages ({'talk and act' if t['mode'] == 'act' else 'talk only'}).\n"
              f"  Read it in Chat, or afterwards: bento team log · stop: bento team freetalk stop")
        return
    if act == "limits":
        pairs = [x for x in [args.name, args.model, *(getattr(args, "more", None) or [])] if x]
        if pairs:
            patch = {}
            for kv in pairs:
                if "=" not in kv:
                    print(f"'{kv}' — write limits as name=value, e.g. hops=3")
                    sys.exit(2)
                k, v = kv.split("=", 1)
                patch[k.strip()] = v.strip()
            mcfg = cfgmod.load_config()
            try:
                got = fabricmod.set_limits(mcfg, patch)
            except ValueError as e:
                print(e)
                sys.exit(2)
            cfgmod.save_config(mcfg)
            cfg.setdefault("team", {})["limits"] = mcfg["team"]["limits"]
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{mcfg.get('port', 8321)}/api/config", method="PUT",
                    data=_json.dumps({"team": {"limits": patch}}).encode(),
                    headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=5).read()
            except Exception:
                fabricmod.audit_team(store, "team.write", "team:limits",
                                     "limits: " + ", ".join(f"{k}={v}" for k, v in got.items())
                                     + " (bento team)")
        lim = fabricmod.team_limits(cfg)
        for k, (d, lo, hi, what) in fabricmod.LIMITS.items():
            print(f"  {k:<14} {lim[k]:>3}   {what} ({lo}–{hi}, default {d})")
        print("\n  bento team limits hops=3 budget=12 clarify=2")
        return
    if act == "talk":
        want = (args.name or "").strip().lower()
        if want not in ("off", "matrix", "swarm"):
            from .policy import team_talk
            print(f"  agents message each other: {team_talk(cfg)}\n"
                  f"  bento team talk matrix|swarm|off\n"
                  f"    matrix: each pair asks you first\n"
                  f"    swarm: they work together, and your agent hands them work, without asking")
            return
        mcfg = cfgmod.load_config()
        mcfg.setdefault("team", {})["talk"] = want
        cfgmod.save_config(mcfg)
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{mcfg.get('port', 8321)}/api/config", method="PUT",
                data=_json.dumps({"team": {"talk": want}}).encode(),
                headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
            live = " — the running server has it too"
        except Exception:
            # no server to record it, so the ledger line is written here (the
            # server writes its own when it takes the change)
            fabricmod.audit_team(store, "team.write", "team:talk",
                                 f"agents message each other: {want} (bento team)")
            live = " — saved; no server answered, so it applies when one starts"
        print(f"  agents message each other: {want}{live}")
        return
    if act in ("allow", "block", "ask"):
        try:
            c = fabricmod.set_cell(store, args.name, args.model,
                                   {"allow": "allow", "block": "deny", "ask": "ask"}[act])
        except KeyError as e:
            print(f"no agent called '{e.args[0]}'")
            sys.exit(2)
        except ValueError as e:
            print(e)
            sys.exit(2)
        print(f"  {c['from']} → {c['to']}: {act}")
        return
    if act == "matrix":
        m = fabricmod.matrix(store, cfg)
        names = m["agents"]
        if len(names) < 2:
            print("  two or more specialists are needed before any of them can message another")
            return
        blank = {"swarm": "swarm"}.get(m["talk"], "ask")
        w = max(len(n) for n in names) + 2
        print(f"  agents message each other: {m['talk']}   (rows ask, columns answer)\n")
        print(" " * (w + 2) + "".join(f"{n[:9]:<10}" for n in names))
        for a in names:
            row = "".join(f"{('·' if a == b else {'allow': 'allow', 'deny': 'block'}.get(m['cells'].get(f'{a}>{b}', ''), blank)):<10}"
                          for b in names)
            print(f"  {a:<{w}}{row}")
        print("\n  bento team allow|block|ask ASKER ANSWERER · bento team talk matrix|swarm|off")
        return
    if act == "own":
        want = (args.name or "").strip().lower()
        if want not in ("on", "off"):
            on = (cfg.get("team") or {}).get("own_brains", True)
            print(f"  agents answer on their own providers: {'on' if on else 'off'}"
                  f"\n  bento team own on|off")
            return
        mcfg = cfgmod.load_config()
        mcfg.setdefault("team", {})["own_brains"] = want == "on"
        cfgmod.save_config(mcfg)
        cfg.setdefault("team", {})["own_brains"] = want == "on"
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{mcfg.get('port', 8321)}/api/config", method="PUT",
                data=_json.dumps({"team": {"own_brains": want == "on"}}).encode(),
                headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
            live = " — the running server has it too"
        except Exception:
            fabricmod.audit_team(store, "team.write", "team:own_brains",
                                 f"agents answer on their own providers: {want == 'on'} (bento team)")
            live = " — saved; no server answered, so it applies when one starts"
        print(f"  agents answer on their own providers: {want}{live}")
    elif act == "set":
        try:
            b = fabricmod.set_agent_model(store, cfg, args.name, args.model or "")
        except KeyError:
            print(f"no agent called '{args.name}' — have: "
                  f"{', '.join(x['name'] for x in store.list_subagents()) or '(none)'}")
            sys.exit(2)
        except ValueError as e:
            print(e)
            sys.exit(2)
        print(f"  {args.name} now answers on {b['provider_name']} · {b['short']}"
              + (f"  ({b['note']})" if b["note"] else ""))
        return
    elif act == "backups":
        # the agent's priority list after its first choice (fabric.set_agent_backups)
        spec = (args.model or "").strip()
        try:
            if spec:
                b = fabricmod.set_agent_backups(store, cfg, args.name, [] if spec == "clear" else
                                                [x.strip() for x in spec.split(",") if x.strip()])
            else:
                if not store.get_subagent(args.name):
                    raise KeyError(args.name)
                b = fabricmod.agent_brain(cfg, store.get_subagent(args.name))
        except KeyError:
            print(f"no agent called '{args.name}'")
            sys.exit(2)
        except ValueError as e:
            print(e)
            sys.exit(2)
        sa = store.get_subagent(args.name)
        print(f"  {args.name}: first {sa.get('model') or 'this machine’s brain'}")
        for i, m in enumerate(sa.get("backups") or [], 1):
            print(f"    then {i}. {m}")
        print(f"  answers on {b['provider_name']} · {b['short']}" + (f"  ({b['note']})" if b["note"] else ""))
        return
    subs = store.list_subagents()
    if not subs:
        print("  no specialists yet — ask your agent for one, or: bento flow add")
        return
    # each name in its character's shirt colour, as on the stage (bento avatar draws them)
    people = {p["key"]: p for p in av.ensure(store, cfg)} if colour else {}
    me = fabricmod.agent_brain(cfg, None)
    print(f"  your agent: {me['provider_name']} · {me['short']}\n")
    for sa in subs:
        b = fabricmod.agent_brain(cfg, sa)
        name = f"{sa['name']:<14}"
        if sa["name"] in people:
            r, g, bl = av._hsl(people[sa["name"]]["recipe"]["hue"], .6, .62)
            name = f"\x1b[1;38;2;{r};{g};{bl}m{name}\x1b[0m"
        print(f"  {name} {b['provider_name'] or '—':<16} {b['short']}"
              + (f"   ({b['note']})" if b["note"] else ""))
    from .policy import team_talk
    print(f"\n  agents message each other: {team_talk(cfg)}  (bento team matrix)")
    print("\n  bento team set NAME provider/model · bento team backups NAME a,b · bento team own on|off\n"
          "  talk it through: in chat, \"@researcher @validator should we…\"")


def _link_cli(args):
    """`bento link` — linked teams from a terminal: this machine's identity, the door,
    invites, joining, and what each link may do. The same functions the Settings
    section calls (teamlink, fabric.set_link_access), so a headless Pi links exactly as
    a desktop does. Joining is done from HERE (the handshake is this machine's own TLS
    client); the running server picks the new link up from links.json on its next
    connection, without a restart."""
    import asyncio as _aio
    import json as _json
    import urllib.request
    from . import config as cfgmod
    from . import fabric as fabricmod
    from . import teamlink
    from . import users as usersmod
    cfg, store = _open_store(getattr(args, "user", ""))
    owner = usersmod.current() or ""
    act, a1, a2 = args.action, args.arg1, args.arg2
    ident = teamlink.ensure_pki()
    port = teamlink.team_port(cfg)

    def server(path, method, body):
        req = urllib.request.Request(f"http://127.0.0.1:{cfg.get('port', 8321)}{path}", method=method,
                                     data=_json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        return _json.loads(urllib.request.urlopen(req, timeout=10).read() or b"{}")

    if act == "listen":
        if a1 not in ("on", "off"):
            print(f"  accepting linked teams: {'on' if (cfg.get('team') or {}).get('listen') else 'off'} "
                  f"(port {port}, mutual TLS)\n  bento link listen on|off")
            return
        try:
            got = server("/api/team/listen", "PUT", {"on": a1 == "on"})
            print(f"  accepting linked teams: {a1} — port {got.get('port')}" if not got.get("error")
                  else f"  {got['error']}")
        except Exception:
            mcfg = cfgmod.load_config()
            mcfg.setdefault("team", {})["listen"] = a1 == "on"
            cfgmod.save_config(mcfg)
            fabricmod.audit_team(store, "team.write", "team:listen", f"accept linked teams: {a1} (bento link)")
            print(f"  saved: {a1}; no server answered, so the door opens when it starts")
        return
    if act == "request":
        # The device flow from a terminal: ask, show the six digits, and wait here for
        # the other side's answer — no string to carry between machines.
        if a1 == "account":
            names = {u["id"]: u.get("name", "") for u in usersmod.list_users()} if usersmod.enabled() else {}
            if not names or not owner:
                print("  an account link is between two accounts on this machine — use --user")
                sys.exit(2)
            to = next((uid for uid, n in names.items() if uid == (a2 or "").lower() or n == (a2 or "").lower()), "")
            try:
                r = teamlink.request_account(owner, to, names)
            except ValueError as e:
                print(f"  {e}")
                sys.exit(2)
            fabricmod.audit_team(store, "link.request", f"link:{r['to_name']}",
                                 f"asked {r['to_name']} to link teams (bento link)")
            print(f"  asked {r['to_name']}. They approve in Settings → Team, or:\n"
                  f"    bento link approve {r['id']} --user {r['to_name']}")
            return
        if not a1:
            print("  bento link request ADDRESS   — the other machine, e.g. office.local or 192.168.1.20\n"
                  "  bento link request account NAME — another account on this machine")
            sys.exit(2)

        async def go():
            p = await teamlink.request_link(a1, owner, cfg=cfg, label=a2 or "",
                                            my_port=port if (cfg.get("team") or {}).get("listen") else 0)
            fabricmod.audit_team(store, "link.request", f"link:{p['name']}",
                                 f"asked {p['name']} at {p['host']}:{p['port']} to link (code {p['sas']}; bento link)")
            print(f"  asked {p['name']} ({p['host']}:{p['port']}).\n\n"
                  f"      {p['sas']}\n\n"
                  f"  Approve it there (Settings → Team, or bento link requests) and check it shows\n"
                  f"  these same six digits. Different digits: deny it — something is in between.\n"
                  f"  Waiting up to ten minutes… (Ctrl-C withdraws)")
            try:
                return p, await teamlink.wait_link(p)
            except (KeyboardInterrupt, _aio.CancelledError):
                await teamlink.cancel_link(p)
                raise
        try:
            p, got = _aio.run(go())
        except (ValueError, ConnectionError) as e:
            print(f"  {e}")
            sys.exit(2)
        except KeyboardInterrupt:
            print("\n  withdrawn")
            sys.exit(1)
        if got["state"] != "approved":
            print(f"  {p['name']}: " + {"denied": "said no", "expired": "nobody answered in ten minutes",
                                         "withdrawn": "withdrawn"}.get(got["state"], got.get("error") or got["state"]))
            sys.exit(1)
        lk = got["link"]
        fabricmod.audit_team(store, "link.write", f"link:{lk['label']}",
                             f"{p['name']} approved (bento link); certificate {lk['peer_host_fp'][:16]}…")
        print(f"  ✓ linked with {lk['label']}. Nothing is allowed yet:\n"
              f"    bento link allow {lk['label']} AGENT   — let their agents ask one of yours (lead: hand your lead whole tasks)")
        return
    if act in ("say", "chat"):
        # People on a linked team, from a terminal. Straight to the other side — over
        # the link's own mTLS for a machine, into their home for an account — so it
        # works with this machine's server down. (Sent from here, it reaches an account
        # the next time they open the thread: there is no socket here to wake theirs.)
        from . import teamchat
        lk = teamlink.find(owner, a1 or "")
        if not lk:
            names = ", ".join(x["label"] for x in teamlink.links(owner)) or "none yet — bento link request ADDRESS"
            print(f"  no linked team called '{a1}' — linked: {names}")
            sys.exit(2)
        me = teamchat.identity(cfg, store, owner)

        def show(msgs):
            for m in msgs[-30:]:
                who = "you" if m.get("dir") == "out" else m.get("sender", "?")
                mark = "" if m.get("dir") != "out" else {1: " ✓", -1: " (refused)"}.get(m.get("delivered"), " (kept)")
                print(f"  {time.strftime('%d %b %H:%M', time.localtime(m.get('ts') or 0))}  {who}: {m.get('text')}{mark}")

        async def pull():
            if lk.get("kind") == "machine" and lk.get("url"):
                got = await teamlink.call(lk, {"op": "chat_pull"}, timeout=20)
                for m in (got or {}).get("messages") or []:
                    teamchat.receive(store, owner, lk, m)
        if act == "chat":
            _aio.run(pull())
            msgs = store.team_msgs(lk["id"])
            store.team_msg_read(lk["id"])
            print(f"  {lk['label']}" + (f" — {lk.get('peer_identity', {}).get('agent_name')}'s team"
                                        if (lk.get('peer_identity') or {}).get('agent_name') else ""))
            show(msgs) if msgs else print("  no messages yet — bento link say " + lk["label"] + " 'hello'")
            return
        text = " ".join(x for x in [a2] + list(getattr(args, "rest", []) or []) if x)
        try:
            m = teamchat.new_message(text, me)
        except ValueError as e:
            print(f"  {e}")
            sys.exit(2)
        store.team_msg_add(lk["id"], m, "out")
        wire = {k: m[k] for k in ("id", "text", "ts", "sender", "look")}
        if lk.get("kind") == "account":
            peer = lk.get("peer") or ""
            theirs = next((x for x in teamlink.links(peer) if x.get("kind") == "account"
                           and x.get("pair_id") == lk.get("pair_id")), None)
            _, why = teamchat.receive(usersmod.store_for(peer), peer, theirs, wire) if theirs else (None, "the link is gone")
            store.team_msg_delivered([m["id"]], -1 if why else 1)
            print(f"  {lk['label']} refused it: {why}" if why else f"  sent to {lk['label']} ✓")
            return
        if not lk.get("url"):
            print(f"  kept — this machine cannot reach {lk['label']}; it goes the next time they talk to you")
            return
        got = _aio.run(teamlink.call(lk, {"op": "chat", "identity": me, "message": wire}, timeout=20))
        if got.get("ok"):
            store.team_msg_delivered([m["id"]])
            for x in got.get("messages") or []:
                teamchat.receive(store, owner, lk, x)
            print(f"  sent to {lk['label']} ✓")
        elif got.get("refused"):
            store.team_msg_delivered([m["id"]], -1)
            print(f"  {lk['label']} refused it: {got.get('error')}")
        else:
            print(f"  kept — {got.get('error')}; the server sends it again when it can")
        return
    if act == "requests":
        who = {"multi": usersmod.enabled(), "admin": usersmod.is_admin(owner or ""),
               "name": (usersmod.get(owner) or {}).get("name", "") if owner else ""}
        rs = teamlink.requests(owner, who)
        if not rs["incoming"] and not rs["outgoing"]:
            print("  no link requests waiting")
            return
        for r in rs["incoming"]:
            if r["kind"] == "machine":
                print(f"  {r['id']}  {r['name']} ({r.get('addr', '')}) asks to link — code {r['sas']}\n"
                      f"            check the asking machine shows the same, then: bento link approve {r['id']}")
            else:
                print(f"  {r['id']}  {r['name']} (an account here) asks to link — bento link approve {r['id']}")
        for r in rs["outgoing"]:
            print(f"  {r['id']}  you asked {r.get('to_name')} — waiting")
        return
    if act in ("approve", "deny"):
        names = {u["id"]: u.get("name", "") for u in usersmod.list_users()} if usersmod.enabled() else {}
        who = {"multi": usersmod.enabled(), "admin": usersmod.is_admin(owner or ""),
               "name": (usersmod.get(owner) or {}).get("name", "") if owner else ""}
        try:
            if act == "deny":
                r = teamlink.deny(a1 or "", owner, who)
                fabricmod.audit_team(store, "link.deny", f"link:{r.get('name')}",
                                     f"refused a link request from {r.get('name')} (bento link)")
                print(f"  refused {r.get('name')}")
                return
            got = teamlink.approve(a1 or "", owner, label=a2 or "", names=names, who=who)
        except ValueError as e:
            print(f"  {e}")
            sys.exit(2)
        if got.get("pending"):
            r = got["pending"]
            fabricmod.audit_team(store, "link.approve", f"link:{r.get('name')}",
                                 f"approved {r.get('name')}'s link request (code {r.get('sas')}; bento link)")
            print(f"  approved — {r.get('name')} is linked the moment it hears back (it asks every "
                  f"two seconds while it waits).")
        else:
            print(f"  ✓ linked with {got['mine']['label']}")
        return
    if act == "invite":
        kind = "account" if a1 == "account" else "machine"
        inv = teamlink.invite(owner, kind, label=a2 or "", cfg=cfg)
        fabricmod.audit_team(store, "link.invite", f"link:{kind}", f"a one-time {kind} invite (bento link)")
        if kind == "account":
            print(f"  code: {inv['code']}\n  the other account redeems it: bento link redeem CODE --user THEM "
                  f"(or Settings → Team). Works once, for ten minutes.")
        else:
            print(f"  {inv['invite']}\n\n  On the other machine: bento link join '<that line>'\n"
                  f"  It works once, for ten minutes, and the joiner checks this machine's certificate\n"
                  f"  ({ident['host_fp'][:16]}…) before sending anything."
                  + ("" if (cfg.get("team") or {}).get("listen") else
                     "\n  ⚠ this machine is not accepting linked teams — bento link listen on"))
        return
    if act == "join":
        try:
            lk = _aio.run(teamlink.join(a1 or "", owner, label=a2 or "", cfg=cfg,
                                        my_port=port if (cfg.get("team") or {}).get("listen") else 0))
        except ValueError as e:
            print(f"  {e}")
            sys.exit(2)
        fabricmod.audit_team(store, "link.write", f"link:{lk['label']}",
                             f"joined {lk.get('peer_name')} (bento link); certificate {lk['peer_host_fp'][:16]}…")
        print(f"  linked with {lk['label']} ({lk['url']}). Nothing is allowed yet:\n"
              f"  bento link allow {lk['label']} AGENT   — let their agents ask one of yours (lead: hand your lead whole tasks)")
        return
    if act == "redeem":
        if not usersmod.enabled() or not owner:
            print("  an account link is between two accounts on this machine — use --user")
            sys.exit(2)
        names = {u["id"]: u.get("name", "") for u in usersmod.list_users()}
        try:
            got = teamlink.redeem_account(a1 or "", owner, names)
        except ValueError as e:
            print(f"  {e}")
            sys.exit(2)
        theirs = got["theirs"]
        if theirs.get("pass"):
            # a guest pass: the lender's one expiring cell, in the LENDER's database
            fabricmod.grant_pass(usersmod.store_for(theirs.get("owner") or ""), theirs)
            p = got["mine"]["pass"]
            print(f"  linked with {got['mine']['label']}: {p['agent']} is yours to ask for "
                  f"{max(1, round((p['until'] - time.time()) / 60))} minutes "
                  f"(seat it in a huddle: @YOURS @{p['agent']}@{got['mine']['label']} …)")
            return
        print(f"  linked with {got['mine']['label']}")
        return
    if act == "pass":
        # Lend one of your agents for a few minutes: an invite that carries the agent.
        d = store.get_subagent((a1 or "").lstrip("@")) if a1 else None
        if not d:
            print("  bento link pass AGENT [machine|account] --minutes N   — lend one of your agents")
            sys.exit(2)
        kind = "account" if a2 == "account" else "machine"
        mins = max(teamlink.PASS_MIN, min(teamlink.PASS_MAX, int(args.minutes or teamlink.PASS_DEFAULT)))
        if kind == "machine" and not (cfg.get("team") or {}).get("listen"):
            print("  this machine is not accepting linked teams: bento link listen on")
            sys.exit(2)
        from . import avatars as _av
        inv = teamlink.invite(owner, kind, cfg=cfg, guest={"agent": d["name"], "minutes": mins,
                                                            "look": _av.recipe_for(store, d["name"])})
        fabricmod.audit_team(store, "link.invite", f"link:{kind}",
                             f"a guest pass for {d['name']} ({mins} min, words only; bento link)")
        line = inv.get("invite") or inv["code"]
        how = f"bento link join '{line}'" if kind == "machine" else f"bento link redeem {line} --user THEM"
        print(f"  {d['name']} on loan for {mins} minutes once it is redeemed:\n\n    {line}\n\n"
              f"  They run: {how}\n"
              f"  It works once, for ten minutes. {d['name']} answers in words only: no tools,\n"
              f"  no files, no keys. The link ends itself when the time is up.")
        return
    if act == "remove":
        lk = teamlink.find(owner, a1 or "")
        if not lk or not teamlink.remove(owner, a1):
            print(f"  no link called '{a1}'")
            sys.exit(2)
        n = fabricmod.forget_link_grants(store, lk["label"])
        fabricmod.audit_team(store, "link.revoke", f"link:{lk['label']}",
                             f"link ended (bento link); {n} permission(s) revoked")
        print(f"  removed {lk['label']}; {n} permission(s) that named it revoked")
        return
    if act == "files":
        # files my agents make for their tasks go back with the answer (linkfiles.py)
        from . import linkfiles
        lk = teamlink.find(owner, a1 or "")
        if not lk:
            print(f"  no link called '{a1}'")
            sys.exit(2)
        if a2 in ("on", "off"):
            linkfiles.set_back(store, lk["label"], a2 == "on", cfg)
        on = linkfiles.back_state(store, lk["label"])
        print(f"  {lk['label']}: files your agents make for their tasks "
              + ("go back with the answer." if on else "stay here; they get words only."))
        print(f"  Files they send you land in from-{lk['label']}/ in your workspace.")
        return
    if act in ("allow", "disallow", "mine"):
        lk = teamlink.find(owner, a1 or "")
        if not lk:
            print(f"  no link called '{a1}'")
            sys.exit(2)
        if lk.get("pass"):
            print(f"  {lk['label']} is a guest pass: one agent, for a set time. "
                  f"bento link remove {lk['label']} ends it")
            sys.exit(2)
        cur = fabricmod.link_access(store, lk["label"])
        if act == "mine":
            got = fabricmod.set_link_access(store, lk["label"], mine_may_ask=(a2 or "on") == "on")
        else:
            want = set(cur["theirs_may_ask"])
            (want.add if act == "allow" else want.discard)(a2 or "")
            got = fabricmod.set_link_access(store, lk["label"], theirs_may_ask=sorted(want))
        print(f"  {lk['label']}: their agents may ask {', '.join(got['theirs_may_ask']) or 'nobody'}; "
              f"mine ask theirs {'freely' if got['mine_may_ask'] else 'after asking me'}")
        return
    if act in ("missions", "stop", "resume"):
        # That team's missions that use MY agents, recorded here when they saved them (or
        # on their first question) — and the switch that stops one (fabric.stop_mission).
        lk = teamlink.find(owner, a1 or "")
        if not lk:
            print(f"  no link called '{a1}'")
            sys.exit(2)
        if act in ("stop", "resume"):
            if not any(m["mission"] == a2 for m in fabricmod.linked_missions(store, lk["label"])):
                print(f"  {lk['label']} has no mission called '{a2 or '(name)'}' recorded here — "
                      f"bento link missions {lk['label']}")
                sys.exit(2)
            fabricmod.stop_mission(store, lk["label"], a2, stop=act == "stop")
            print(f"  {lk['label']}'s mission '{a2}' "
                  + ("is stopped: its questions are refused here" if act == "stop"
                     else "may ask your agents again (within what the link allows)"))
            return
        ms = fabricmod.linked_missions(store, lk["label"])
        print(f"  {lk['label']}'s missions that use your agents:")
        for m in ms:
            last = time.strftime("%Y-%m-%d %H:%M", time.localtime(m["last_used"])) if m.get("last_used") else "never"
            state_ = "STOPPED" if m["stopped"] else ("on" if m.get("enabled", True) else "off on their side")
            print(f"    {m['mission']:<20} {state_:<18} {', '.join(m['agents']) or '-'}\n"
                  f"      {m.get('schedule') or ''}{' · ' if m.get('schedule') else ''}asked {m['runs']} time(s), last {last}"
                  + (f"\n      {m['text'][:120]}" if m.get("text") else ""))
        if not ms:
            print("    none recorded — a mission there that names one of your agents shows up here")
        return
    if act in ("let", "unlet", "standing"):
        # Standing permissions: what that team may have one of YOUR agents do without a
        # person saying yes each time (policy.STANDING_ACTIONS; the same rows Settings and
        # the approval card's "Always" write, and Permissions revokes).
        from .policy import STANDING_ACTIONS, STANDING_TOOLS, taint_mode
        lk = teamlink.find(owner, a1 or "")
        if not lk:
            print(f"  no link called '{a1}'")
            sys.exit(2)
        if act == "let":
            rest = list(getattr(args, "rest", []) or [])
            if not a2 or len(rest) < 2:
                print(f"  bento link let {lk['label']} AGENT ACTION SCOPE [--days N]\n"
                      f"    ACTION: {', '.join(STANDING_ACTIONS)}\n"
                      f"    SCOPE:  a folder by full path (~/shared) · a tool ({', '.join(STANDING_TOOLS)}) · "
                      f"memory:user · kg:<space> · media:image")
                sys.exit(2)
            try:
                got = fabricmod.add_standing(store, lk["label"], a2, rest[0], rest[1],
                                             days=getattr(args, "days", None))
            except ValueError as e:
                print(f"  refused: {e}")
                sys.exit(2)
            print(f"  {lk['label']} may now have {got['agent']} {got['action']} {got['scope']} "
                  f"without asking" + (f" for {args.days:g} day(s)" if getattr(args, "days", None) else "")
                  + f"  (id {got['id']} · bento link unlet {lk['label']} {got['id']})")
        elif act == "unlet":
            if not any(x["id"] == a2 for x in fabricmod.standing(store, lk["label"])):
                print(f"  no standing permission {a2 or '(id)'} on {lk['label']} — bento link standing {lk['label']}")
                sys.exit(2)
            store.revoke_grant(a2)
            print(f"  revoked {a2}: {lk['label']} asks a person again for that")
            return
        rows = fabricmod.standing(store, lk["label"])
        mode = taint_mode(cfg)
        print(f"  what {lk['label']} may have your agents do without asking:")
        for x in rows:
            exp = time.strftime(" until %Y-%m-%d", time.localtime(x["expires_at"])) if x.get("expires_at") else ""
            print(f"    {x['id']}  {x['agent']:<12} {x['action']:<13} {x['scope']}{exp}")
        if not rows:
            print("    nothing — every change their questions ask for needs a person here")
        if mode != "ask":
            print("  (not in use: 'Content from outside' is "
                  + ("strict, so nothing another team asks may change anything)" if mode == "strict"
                     else "off, so these are not needed)"))
        return
    # list
    print(f"  this machine: {teamlink.machine_name(cfg)}  certificate {ident['host_fp'][:16]}…  "
          f"accepting links: {'on, port ' + str(port) if (cfg.get('team') or {}).get('listen') else 'off'}")
    ls = teamlink.links(owner)
    if not ls:
        print("\n  no linked teams — bento link request ADDRESS (they approve) · "
              "bento link requests (to approve one here)")
        return
    for lk in ls:
        acc = fabricmod.link_access(store, lk["label"])
        print(f"\n  {lk['label']:<14} {lk['kind']:<8} {lk.get('url') or ''}\n"
              f"    their agents may ask: {', '.join(acc['theirs_may_ask']) or 'nobody'}\n"
              f"    mine ask theirs: {'freely' if acc['mine_may_ask'] else 'after asking me'}   "
              f"(as NAME@{lk['label']})")
        from . import linkfiles as _lf
        print(f"    files made for their tasks: {'go back with the answer' if _lf.back_state(store, lk['label']) else 'stay here'}")
        for x in fabricmod.standing(store, lk["label"]):
            print(f"    without asking: {'any agent' if x['agent'] == '*' else x['agent']} {x['action']} {x['scope']}")
        for m in fabricmod.linked_missions(store, lk["label"]):
            print(f"    their mission {m['mission']}: {', '.join(m['agents']) or '-'}"
                  + (" (stopped)" if m["stopped"] else ""))
        p = teamlink.pass_state(lk)
        if p:
            who = (f"you lent {p['agent']}" if p["role"] == "lender" else f"{p['agent']} is on loan to you")
            print(f"    guest pass: {who}, " + ("ended" if p["over"] else f"{p['left_s'] // 60} min {p['left_s'] % 60} s left"))


def _hands_cli(args):
    """`bento hands` — executor profiles (an agent's hands) from a terminal: the same
    rows Settings → Executors edits (agentos/hands.py). Works with the server down;
    every write is an audit row."""
    from . import hands
    cfg, store = _open_store(getattr(args, "user", ""))
    act, name = args.action, (args.name or "").strip()
    if act == "list":
        for p in hands.list_profiles(store):
            print(f"  {p['name']:<14} {'(built in) ' if p['builtin'] else ''}{p['summary']}")
            if p.get("description"):
                print(f"  {'':<14} {p['description'][:110]}")
        print("\n  bento hands show NAME · bento hands set NAME --tools … --folder PATH:rw … "
              "· bento agents hands AGENT NAME")
        return 0
    if not name:
        print(f"  bento hands {act} NAME")
        return 2
    if act == "show":
        p = hands.get(store, name)
        if not p:
            print(f"  no executor called '{name}'")
            return 2
        sp = p["spec"]
        print(f"{p['name']}{'  (built in)' if p['builtin'] else ''}\n  {p['summary']}")
        print(f"  tools    {', '.join(sp['tools']) or 'none'}")
        print("  folders  " + (", ".join(f"{f['path']} ({f['mode']})" for f in sp["folders"]) or "none"))
        print(f"  web      {sp['web'] if isinstance(sp['web'], str) else ', '.join(sp['web'])}")
        print(f"  mcp      {', '.join(sp['mcp']) or 'none'}")
        if "*" in sp["tools"] or any(t in sp["tools"] for t in hands.SHELL_TOOLS):
            print("  note     a shell reaches whatever the machine's folder jail allows, not only "
                  "these folders")
        return 0
    if act == "rm":
        try:
            n = hands.delete(store, name)
        except ValueError as e:
            print(f"✗ {e}")
            return 2
        print(f"✓ deleted {name}" + (f"; {n} agent(s) moved to default" if n else ""))
        return 0
    # set: start from the profile as it is (or from nothing, for a new one), change
    # only what was given — a flag left out keeps its value
    cur = hands.get(store, name)
    spec = dict(cur["spec"]) if cur else {"tools": [], "folders": [], "web": "none", "mcp": []}
    if args.tools is not None:
        spec["tools"] = [t.strip() for t in args.tools.split(",") if t.strip()]
    if args.folder:
        fl = []
        for f in args.folder:
            path, _, mode = f.rpartition(":") if f.rsplit(":", 1)[-1] in ("ro", "rw") else (f, "", "rw")
            fl.append({"path": path, "mode": mode or "rw"})
        spec["folders"] = fl
    if args.web:
        spec["web"] = args.web[0] if len(args.web) == 1 and args.web[0] in ("any", "none") else args.web
    if args.mcp is not None:
        spec["mcp"] = [m.strip() for m in args.mcp.split(",") if m.strip()]
    try:
        p = hands.save(store, name, spec, args.description if args.description is not None
                       else (cur or {}).get("description", ""))
    except ValueError as e:
        print(f"✗ {e}")
        return 2
    print(f"✓ {p['name']}: {p['summary']}")
    return 0


def _agents_cli(args):
    """`bento agents` — every agent with its brain, hands, authority, skills and
    company (agentos/agentmap.py, the map Settings → Agents draws); `hands AGENT
    PROFILE` gives one its hands."""
    from . import agentmap, hands
    from . import config as cfgmod
    cfg, store = _open_store(getattr(args, "user", ""))
    if args.action == "hands":
        if not args.agent or not args.profile:
            print("  bento agents hands AGENT PROFILE   (AGENT: @agent for the lead, or a specialist)")
            return 2
        try:
            got = hands.assign(store, cfg, args.agent, args.profile)
        except ValueError as e:
            print(f"✗ {e}")
            return 2
        if args.agent in ("@agent", "master"):
            cfgmod.save_config(cfg)
        print(f"✓ {args.agent} now works with the '{got}' executor")
        return 0
    ov = agentmap.overview(store, cfg)
    if args.action == "map":
        g = agentmap.graph(ov)
        label = {n["id"]: n["label"] for n in g["nodes"]}
        for e in g["edges"]:
            print(f"  {label.get(e['from'], e['from']):<18} ─{e['label']}→  {label.get(e['to'], e['to'])}")
        return 0
    print(agentmap.text(ov))
    return 0


def _version_cli(args):
    """`bento version` — the number and the build; `bump` moves it (VERSION,
    pyproject.toml and the changelog heading together); `check BASE` is what CI runs:
    exit 1 when something that ships changed since BASE and the number did not."""
    from . import versioning as vmod
    if args.action == "bump":
        try:
            got = vmod.bump(args.arg or "patch", to=args.to)
        except ValueError as e:
            print(f"✗ {e}")
            return 2
        print(f"✓ {got['from']} → {got['to']}  ({', '.join(got['files'])})")
        print("  write what changed under the new heading in CHANGELOG.md, then commit all three")
        # the model names go stale faster than anything else: a release refreshes them
        # like the docs (CLAUDE.md, "Every release"). A reminder, never a refusal.
        from . import modelcatalog as _mc
        note = _mc.stale_note()
        if note:
            print("  ! " + note)
        return 0
    if args.action == "check":
        base = args.arg or "origin/master"
        r = vmod.needs_bump(base)
        if r["error"]:
            print(f"✗ {r['error']}")
            return 2
        if r["needed"]:
            print(f"✗ {len(r['shipped'])} shipped file(s) changed since {base}, and the version is "
                  f"still {r['head_version'] or '?'} (it was {r['base_version'] or '?'} there).")
            for p in r["shipped"][:12]:
                print(f"    {p}")
            if len(r["shipped"]) > 12:
                print(f"    … and {len(r['shipped']) - 12} more")
            print("  Every change that ships moves the version, so `bento update` on a machine\n"
                  "  says something new arrived. Run:  bento version bump patch   (or minor)")
            return 1
        print(f"✓ version {r['head_version']}"
              + (f" (was {r['base_version']} on {base})" if r["shipped"] else " — nothing that ships changed"))
        return 0
    print(f"Bento Box AI {vmod.label()}")
    # That line is this copy. The server may be on something else (not restarted since
    # an update, or run from another checkout), and it is what a browser or a phone gets.
    try:
        from . import desktop
        for line in desktop.running_words(desktop.running_state()):
            print(line)
    except Exception:
        pass
    return 0


def _mind_cli(args):
    """`bento mind` — the Mind scene's picture in a terminal (agentos/mind.py): what
    your lead and each specialist hold, who talked to whom this week, and the sentence
    the scene's Tell me says aloud. Read from the database, so it works with the
    server down. The drawing has no terminal form; the numbers are the same ones."""
    import json as _json

    from . import mind as mindmod
    cfg, store = _open_store(getattr(args, "user", ""))
    snap = mindmod.snapshot(store, cfg)
    if getattr(args, "json", False):
        print(_json.dumps(snap, indent=2, default=str))
        return
    print(f"{snap['lead']}'s mind")
    print(f"  {snap['spoken']}")
    print()
    held = {}
    for n in snap["nodes"]:
        held[n["hub"]] = held.get(n["hub"], 0) + 1
    width = max(len(h["label"]) for h in snap["hubs"])
    for h in snap["hubs"]:
        extra = ""
        if h["kind"] == "agent":
            t = next((x for x in snap["team"] if x["name"] == h["label"]), {})
            extra = ("working now" if t.get("busy") else
                     f"{t.get('runs', 0)} run{'s' if t.get('runs', 0) != 1 else ''} this week")
            extra += f" · {t['brain']}" if t.get("brain") else ""
        elif h["kind"] == "dept":
            ppl = [x for x in snap["team"] if x.get("dept") == h["label"]]
            busy = [x["name"] for x in ppl if x.get("busy")]
            runs = sum(x.get("runs", 0) for x in ppl)
            extra = (f"{len(ppl)} {'person' if len(ppl) == 1 else 'people'}, head {h.get('head') or '-'} · "
                     + (f"{', '.join(busy)} working now" if busy else
                        f"{runs} run{'s' if runs != 1 else ''} this week"))
        elif h["kind"] == "knowledge":
            extra = f"{snap['stats']['facts']} facts between them"
        elif h["kind"] == "missions":
            extra = f"{snap['stats']['missions_on']} on"
        print(f"  {h['label']:<{width}}  {held.get(h['id'], 0):>4}  {extra}")
    talk = [k for k in snap["links"] if k["kind"] == "talk"]
    if talk:
        print()
        print("  talked this week:")
        for k in sorted(talk, key=lambda k: -k["n"]):
            print(f"    {k['a'].split(':', 1)[1]} ↔ {k['b'].split(':', 1)[1]}  ×{k['n']}")


def _reel_voices_cli(cfg) -> int:
    """`bento stage reel voices`: who can read a reel aloud here."""
    from . import naturalvoice as nv, reelvoice
    now = reelvoice.default(cfg)
    print(f"  A reel is read by {now['name']} unless you pick somebody else." if now else "  Nobody reads your reels aloud yet.")
    for c in reelvoice.choices(cfg):
        print(f"  {'✓' if c['ok'] else '·'} {c['name']}" + (f"  {c['why']}" if c["why"] else "  (your key pays, by the word)" if c["paid"] else ""))
        if c["by"] == "natural" and c["ok"]:
            for accent in nv.ACCENTS:
                V = [v for v in nv.VOICES.values() if v["accent"] == accent]
                print(f"      {accent}: " + ", ".join(f"{v['called']} ({v['who']})" for v in V))
    if not nv.ready():
        print("  Get the natural ones: Stage → Reels → Narrator, or bento voice get")
    print("  Use one: bento stage reel ID --voice Emma --make")
    return 0


def _reel_style_cli(args, cfg, store, what: str, say: str) -> int:
    """`bento stage reel styles` lists the person's own; `reel style --say "…"` makes one, with --look NAME changes it, `--drop` deletes it."""
    import asyncio as _aio

    from . import reelroom, reelstyle
    from .tools import Toolbox
    rows = reelstyle.listing(store)
    name = getattr(args, "look", "") or ""
    had = reelstyle.find(store, name) if name else None
    if name and not had:
        print(f"✗ you have no style called '{name}'" + (": " + ", ".join(r["name"] for r in rows) if rows else ""))
        return 2
    if what == "style" and getattr(args, "drop", False) is True:
        if not had:
            print("✗ name the style to delete: bento stage reel style --look NAME --drop")
            return 2
        reelstyle.drop(store, had["id"])
        print(f"✓ deleted {had['name']}")
        return 0
    if what == "style" and say:
        try:
            row, said = _aio.run(reelroom.style(cfg, Toolbox(cfg, store), store, say, had["id"] if had else ""))
        except ValueError as e:
            print(f"✗ {e}")
            return 1
        print(f"✓ {row['name']}: {row['line']}")
        for w in [*reelstyle.words(row), *["Left out: " + s + "." for s in said]]:
            print("  " + w)
        print(f"  use it: bento stage reel new --look \"{row['name']}\" --say \"…\" · publish it: bento registry push reel \"{row['name']}\"")
        return 0
    for r in [had] if had else rows:
        print(f"  {r['name']}  {r['line']}")
        for w in reelstyle.words(r) if had else []:
            print("    " + w)
    if not rows:
        print("No style of your own yet. bento stage reel style --say \"warm, like an old travel film, in green, calm, with jazz\"")
    return 0


def _reel_cli(args, cfg, store, what: str) -> int:
    """`bento stage reel`: the reels here; one in words; `new` cuts one from the newest answer or writes one from your words
    (--say); `make` films it (--look, --shape). Works with the server down."""
    import asyncio as _aio

    from . import executors as _ex, reel as rm, reelroom, reelstyle, stage as stagemod
    say = getattr(args, "say", "") or ""
    if what in ("styles", "style"):
        return _reel_style_cli(args, cfg, store, what, say)
    if what == "voices":
        return _reel_voices_cli(cfg)
    reads = None
    if (getattr(args, "voice", "") or "").strip():
        from . import reelvoice
        try:
            reads = _aio.run(reelvoice.find(cfg, args.voice))
        except ValueError as e:
            print(f"✗ {e}")
            return 2
    looks = []
    for x in (getattr(args, "look", "") or "").split(","):
        if x.strip():
            got = reelstyle.of(store, x)[0]
            if not got:
                own = [s["name"] for s in reelstyle.listing(store)]
                print(f"✗ there is no look called '{x.strip()}'. They are: {', '.join([*rm.LOOKS, *own])}")
                return 2
            looks.append(got)
    secs = getattr(args, "seconds", 30) or 30
    find = getattr(args, "find", False) is True
    rows = rm.listing(store)
    r = next((x for x in rows if x["id"] == what), None)
    if what == "new" or (say and not r):
        async def go():
            if say:
                from .tools import Toolbox
                x = rm.new(store, {"title": rm._s(say, 80), "tag": "", "look": (looks or ["cutout"])[0], "accent": "", "source": "", "caption": "", "hashtags": [], "shots": []}, material=say, basis="words", seconds=secs, **{"from": rm._s(say, 80)})
                if find and not reelroom.can_look(cfg):
                    print("  (your AI can't search the web by itself, so it is written from your own words)")
                try:
                    return await reelroom.write(cfg, Toolbox(cfg, store), store, x, say, "", (looks or [""])[0], find=find and reelroom.can_look(cfg))
                except Exception:
                    rm.drop(store, x["id"])
                    raise
            lib = stagemod.library(store, 1)
            if not lib:
                raise ValueError("No answer on the Stage yet. Say what it's about: bento stage reel new --say \"…\"")
            return await reelroom.from_story(store, cfg, lib[0]["conversation_id"], lib[0]["answer_to"], (looks or [""])[0])
        try:
            r = _aio.run(go())
        except (ValueError, RuntimeError) as e:
            print(f"✗ {e}")
            return 1
        if reads:
            r = rm.save(store, {**r, "reel": {**r["reel"], "voice": reads}})
        print(f"{r['id']}  {rm.words(r, reelstyle.name_of(store, r['reel']['look']))}\n")
        for f in r.get("facts") or []:
            print(f"  · {f['say']}  ({f['from'] or f['url']})")
        if not getattr(args, "make", False):
            print(f"Make the video: bento stage reel {r['id']} --look \"{','.join(reelstyle.name_of(store, k) for k in looks or [r['reel']['look']])}\" --make")
            return 0
    if not r:
        if what:
            print(f"✗ no reel here called '{what}'")
        elif not rows:
            print("No reel yet. bento stage reel new cuts one from your newest answer, and --say \"…\" writes one.")
        for x in rows:
            print(f"  {x['id']}  {x['reel']['title'] or x.get('from') or 'A reel'}  ({len(x['reel']['shots'])} shots, {len(rm.films(store, x['id']))} videos)")
        return 2 if what else 0
    if reads and what != "new":
        r = rm.save(store, {**r, "reel": {**r["reel"], "voice": reads}})
        print("✓ nobody reads it aloud" if reads["by"] == "off" else f"✓ {reads['name']} reads it aloud")
    if not getattr(args, "make", False):
        print(rm.words(r, reelstyle.name_of(store, r['reel']['look'])))
        for f in rm.films(store, r["id"]):
            print(f"  ▶ {rm.film_path(store, r['id'], f['name'])}")
        return 0

    async def step(ev):
        b = ev.get("busy") or {}
        print(f"\r  {reelstyle.name_of(store, b.get('look') or r['reel']['look'])} {round((b.get('p') or 0) * 100)}%   ", end="", flush=True)
    try:
        reelroom.BUSY[("", r["id"])] = {"what": "film", "t0": __import__("time").time(), "p": 0.0}
        got = _aio.run(reelroom.film(cfg, store, "", r["id"], looks or [r["reel"]["look"]], getattr(args, "shape", "") or "tall", True, step, _ex.default_workspace(cfg)))
    except (ValueError, RuntimeError) as e:
        print(f"\n✗ {e}")
        return 1
    print()
    for f in got:
        print(f"✓ {f['path']}")
    return 0


def _stage_cli(args) -> int:
    """`bento stage` — the Stage in a terminal (stage.py). Reads the rows directly, so a
    headless box can see what its answers showed with the server down. Each scene is drawn
    as text: a chart as a sparkline or bars, a map as its places with their coordinates."""
    import datetime as _dt

    from . import stage as stagemod
    cfg, store = _open_store(getattr(args, "user", ""))
    act, what = args.action, args.what
    when = lambda t: _dt.datetime.fromtimestamp(t).strftime("%d %b %H:%M") if t else "never"
    if act == "live":
        # the live scene in words: every fact the 3D one shows, with how sure it is and where it came from
        from . import livescene, pursuit as _pm
        rows = _pm.listing(store)
        p = _pm.get(store, what) or next((x for x in rows if what.lower() in x["title"].lower()), None) if what else rows[0] if len(rows) == 1 else None
        if p:
            print(livescene.text(livescene.mission(store, p, cfg)))
            return 0
        if what:
            print(f"✗ no mission here called '{what}'")
        elif not rows:
            print("No mission is working on a goal by itself yet. Say one: bento mission new \"…\"")
        for x in rows:
            print(f"  {x['id']}  {x['title']}  ({x['state']})")
        return 2 if what else 0
    if act == "pictures":
        # the BIG pictures in words: every fact they show and where it came from
        from . import big as bigmod
        rows = bigmod.listing(store)
        got = [r for r in rows if r["id"] == what] if what else rows[-1:] if len(rows) == 1 else []
        for r in got:
            print(bigmod.text(r))
        if not got:
            print(f"✗ no picture here called '{what}'" if what else "Pictures:" if rows else "No BIG picture yet. Ask something worth seeing in chat.")
            for r in rows[::-1]:
                print(f"  {r['id']}  {r.get('point') or r['question']}  ({bigmod.STATES.get(r['state'], r['state'])})")
        return 2 if what and not got else 0
    if act == "reel":
        return _reel_cli(args, cfg, store, what)
    if act == "big":
        if what not in ("on", "off"):
            st = stagemod.settings(cfg)
            print(f"Answer BIG is {'on' if st['big'] else 'off'}: answers are "
                  f"{'shown on the Stage without being asked' if st['big'] else 'shown when you ask'}.")
            return 0
        cfg.setdefault("stage", {})["big"] = what == "on"
        from . import config as _cfgmod
        _cfgmod.save_config(cfg)
        print(f"Answer BIG is {what}. A running server reads it on the next turn.")
        return 0
    if act == "export" and getattr(args, "fmt", ""):
        # a story as a file to pass on (stagedoc.py): the newest one, or the chat id given
        import asyncio as _aio
        from . import executors as _ex, stagedoc
        try:
            fmt = stagedoc.fmt_of(args.fmt)
            cid = what or (stagemod.library(store, 1) or [{}])[0].get("conversation_id") or ""
            ans = stagedoc.newest(store, cid)
            p = _aio.run(stagedoc.to_file(store, cfg, cid, ans, fmt, _ex.default_workspace(cfg),
                                          cfg.get("agent_name") or ""))
        except KeyError:
            print("No story there yet. Ask something worth showing, then: bento stage export --as pptx")
            return 1
        except (ValueError, RuntimeError) as e:
            print(str(e))
            return 1
        print(f"The story as a {stagedoc.FORMATS[fmt][0]} file: {p}")
        return 0
    if act == "export":
        # a blueprint as drawing sheets (bpdoc.py): the newest one, or the scene id given
        import asyncio as _aio
        from . import bpdoc, executors as _ex
        if what:
            r = store.db.execute("SELECT id, answer_to, scene FROM stage_scenes WHERE id=?", (what,)).fetchone()
        else:
            r = store.db.execute("SELECT id, answer_to, scene FROM stage_scenes WHERE scene LIKE '%\"kind\": \"blueprint\"%' "
                                 "ORDER BY rowid DESC LIMIT 1").fetchone()
        if not r:
            print("No blueprint here yet. Ask for one, for example: give me a blueprint of a jet engine.")
            return 1
        try:
            page = bpdoc.html(store, r[0], cfg.get("agent_name") or "", stagemod.question_of(store, r[1] or ""))
        except ValueError as e:
            print(str(e))
            return 1
        subject = json.loads(r[2]).get("subject") or "blueprint"
        out = Path(_ex.default_workspace(cfg)) / "stage"
        out.mkdir(parents=True, exist_ok=True)
        data = _aio.run(bpdoc.pdf(page, cfg))
        p = out / bpdoc.filename(subject, "pdf" if data else "html")
        if data:
            p.write_bytes(data)
        else:
            p.write_text(page, encoding="utf-8")
            print("No browser here to print a PDF with, so this is the web page; print it from a browser.")
        print(f"The {subject} blueprint, as drawing sheets: {p}")
        return 0
    if act == "contact":
        # Wikimedia asks a client to name a contact before it answers picture lookups
        st = cfg.setdefault("stage", {})
        if what is None or what == "":
            c = st.get("contact") or ""
            print(f"Blueprint drawings are looked up with contact {c}." if c else
                  "No contact set, so Wikimedia may refuse blueprint drawing lookups. "
                  "Set one with: bento stage contact <your web address or email>  ('off' clears it)")
            return 0
        from . import bppicture, config as _cfgmod
        st["contact"] = "" if what == "off" else bppicture.user_agent(what)[len(bppicture.UA) + 2:-1]
        _cfgmod.save_config(cfg)
        print(f"Contact {'cleared' if what == 'off' else 'set to ' + st['contact']}. "
              f"A running server reads it on the next blueprint.")
        return 0
    if act == "list":
        rows = stagemod.library(store)
        if not rows:
            print("No stories yet. Ask something with numbers or places in it and the answer shows them.")
        for r in rows:
            print(f"{when(r['last_at'])}  {r['scenes']} scene{'s' if r['scenes'] != 1 else ''}  "
                  f"{r['question'] or r['chat']}   [{r['conversation_id']}]")
        return 0
    if act == "boards":
        bs = stagemod.boards(store)
        if not bs:
            print("No boards. Keep a story with `bento stage keep <chat-id>`, or ★ on the Stage.")
        for b in bs:
            print(f"{b['id']}  {b['title']}  · {b['when']} · last {when(b['last_run'])}"
                  + (f" ({b['last_status']})" if b["last_status"] not in ("", "ok") else ""))
        return 0
    if act == "drop":
        if not stagemod.drop_board(store, what):
            print(f"no board {what!r}: `bento stage boards` lists them")
            return 1
        print("board removed; its stories stay with their chats")
        return 0
    if act == "xray":
        # one answer or one run taken apart from the records (xray.py): the same scene the
        # Stage draws, as a tree, readable over SSH with the server down
        from . import xray as xraymod
        ref = what or ""
        try:
            from . import recordings as _recs
            if ref and store.get_flow(ref):
                # a mission, drawn from its definition: what runs where, and its last run
                sc = xraymod.mission(store, cfg, ref, Path(store.path).parent)
            elif ref and _recs.get(Path(store.path).parent, ref):
                sc = xraymod.recording(Path(store.path).parent, ref)
            elif ref and store.db.execute("SELECT 1 FROM fabric_runs WHERE id=?", (ref,)).fetchone():
                sc = xraymod.run(store, cfg, ref)
            else:
                cid = ref or (store.db.execute("SELECT conversation_id FROM messages WHERE role='user' "
                                               "ORDER BY created_at DESC LIMIT 1").fetchone() or [""])[0]
                if not cid:
                    print("Nothing to X-ray yet: ask something first.")
                    return 0
                sc = xraymod.turn(store, cfg, cid, args.answer)
        except KeyError:
            print(f"no chat, message or run {ref or args.answer!r} here")
            return 1
        print(stagemod.text(sc))
        return 0
    cid = what or stagemod.latest_conversation(store)
    if act == "keep":
        st = stagemod.stories(store, cid) if cid else []
        if not st:
            print("that chat has no story to keep")
            return 1
        try:
            b = stagemod.save_board(store, cid, st[-1]["answer_to"], every=args.every)
        except ValueError as e:
            print(e)
            return 1
        print(f"kept: {b['title']} · {b['when']}" + ("  (the server refreshes it while it runs)"
                                                    if b["every"] else ""))
        return 0
    if not cid:
        print("No stories yet. Ask something with numbers or places in it and the answer shows them.")
        return 0
    stories = stagemod.stories(store, cid)
    if not stories:
        print("that chat has no story")
        return 1
    conv = store.get_conversation(cid) or {}
    print(f"{conv.get('title') or cid}")
    for st in stories:
        q = store.db.execute("SELECT content FROM messages WHERE id=?", (st["answer_to"],)).fetchone()
        if q:
            print(f"\n» {stagemod._s(stagemod._question(q[0]), 200)}")
        for sc in st["scenes"]:
            print(stagemod.text(sc["scene"]))
    return 0


def _trace_cli(args) -> int:
    """`bento trace` — one execution as one JSON file. Reads the rows directly, so it works
    with the server down, on a headless box, over SSH."""
    from . import trace as tracemod
    cfg, store = _open_store(getattr(args, "user", ""))
    ref = args.id
    if not ref:
        row = store.db.execute("SELECT id FROM conversations ORDER BY updated_at DESC LIMIT 1").fetchone()
        ref = row[0] if row else ""
    try:
        doc = tracemod.conversation(store, cfg, ref)
    except KeyError:
        try:
            doc = tracemod.run(store, cfg, ref)
        except KeyError:
            print(f"no chat or run called {ref!r}")
            return 1
    path = args.out or tracemod.filename(doc)
    with open(path, "w", encoding="utf-8") as f:
        f.write(tracemod.dumps(doc))
    n = len(doc.get("runs") or [])
    print(f"wrote {path}: {doc['kind']} {doc['ref']}, {n} run{'s' if n != 1 else ''}, "
          f"{len(doc.get('ledger') or [])} gate decisions (secrets masked)")
    return 0


def _connections_cli(args, rest, many, uid, admin, ledger) -> int:
    """`bento oversight connections [ask|watch|off|explain ID]`: what the programs Bento started connect
    to (agentos/netwatch.py). The list lives in the running server; with it down, the ledger's
    net.connect rows say what was decided. Ask AI what it means needs the server (it asks its brain)."""
    from . import config as cfgmod
    from . import netwatch
    from . import users as usersmod
    mcfg = cfgmod.load_config()
    port = int(os.environ.get("AGENTOS_PORT") or mcfg.get("port") or 8321)
    if rest and rest[0] in netwatch.MODES:
        if many and not usersmod.is_admin(admin):
            raise SystemExit("✗ the connection watcher is the machine's; an admin sets it")
        mcfg.setdefault("netwatch", {})["mode"] = rest[0]
        cfgmod.save_config(mcfg)
        ledger(admin, "netwatch.mode", "netwatch", f"connection watcher: {rest[0]}, from the terminal")
        print("✓ " + netwatch.MODE_WORDS[rest[0]])
        return 0
    if rest and rest[0] == "explain":
        if len(rest) < 2:
            raise SystemExit("usage: bento oversight connections explain ID")
        try:
            got = _api_call(port, "/api/oversight/connections/explain", "POST", {"id": rest[1]})
        except OSError:
            raise SystemExit("✗ Bento's server isn't answering, and Ask AI needs it: start it with bento serve")
        if got.get("error"):
            raise SystemExit("✗ " + str(got["error"]))
        print("  " + _wrap_plain(got.get("text") or "No answer came back.", 2, 88))
        print(f"\n  {got.get('who') or 'The AI'}'s reading. It explains, and decides nothing.")
        return 0
    if rest:
        raise SystemExit("usage: bento oversight connections [ask|watch|off|explain ID]")
    m = netwatch.mode(mcfg)
    live = None
    try:
        live = _api_call(port, "/api/oversight/connections")
        if live.get("error"):
            live = None
    except OSError:
        live = None
    if args.json:
        print(json.dumps(live or {"mode": m}, indent=1))
        return 0
    print(f"Connection watcher: {m}\n  {netwatch.MODE_WORDS[m]}\n")
    if live:
        rows = live.get("connections") or []
        if live.get("waiting"):
            print(f"  {live['waiting']} waiting for you: answer the card on a screen or a phone.")
        if not rows:
            print("  No program Bento started has connected anywhere yet.")
        for c in rows[:40]:
            st = {"asking": "WAITING", "allowed": "allowed", "blocked": "ENDED", "unapproved": "NOT ALLOWED",
                  "shown": "shown"}.get(c.get("state"), c.get("state") or "")
            print(f"  {c['id']}  {st:<11} {(c.get('name') or c['ip'])[:40]}:{c['port']}  {c.get('who', '')[:44]}")
        for c in live.get("counted") or []:
            print(f"  {c['words']}: {c['n']} connections, decided site by site.")
        if rows:
            print("\n  bento oversight connections explain ID   asks the AI what one means")
        return 0
    print("  Bento's server isn't answering here, so this is what the ledger kept:")
    since = time.time() - 7 * 86400
    targets = [u["id"] for u in usersmod.list_users()] if (many and not uid) else [uid]
    n = 0
    for t in targets:
        with usersmod.as_user(t):
            rows = [r for r in usersmod.store_for(t).audit_list(limit=400, action=netwatch.ACTION)
                    if float(r.get("ts") or 0) >= since]
        for r in rows[:40]:
            n += 1
            when = time.strftime("%d %b %H:%M", time.localtime(float(r.get("ts") or 0)))
            print(f"  {when}  {r.get('effect'):<5} {r.get('resource', '')[:48]}  "
                  f"{r.get('principal_kind')}:{r.get('principal_id') or 'your agent'}  {r.get('outcome') or ''}")
    if not n:
        print("  Nothing in the last week.")
    return 0


def _oversight_cli(args) -> int:
    """`bento oversight`: what is working, who can reach what, what looks wrong, and the two
    stops (hold one thing, pause every agent). The terminal is the machine's admin at the box,
    as for `bento user`: with accounts it reads every account unless `--user` names one. It
    reads the same records the Oversight app does (agentos/oversight.py), with the server down
    too; what only a running server knows (its channels, its tool servers) reads "not asked"."""
    import json as _json
    import socket as _socket
    from . import config as cfgmod
    from . import oversight
    from . import users as usersmod
    act, rest = args.action, list(args.rest or [])
    many = usersmod.enabled()

    def who(name: str) -> str:
        if not many:
            return ""
        u = usersmod.by_name(name) or usersmod.get(name) if name else None
        if name and not u:
            raise SystemExit(f"✗ no account called {name} (bento user list)")
        return u["id"] if u else ""

    uid = who(args.user)
    admin = next((u["id"] for u in usersmod.list_users() if usersmod.is_admin(u["id"])), "") if many else ""

    def live() -> dict | None:
        """What the running server listens on, read from its own sockets: the terminal is another
        process, so it asks the kernel about the one holding Bento's port."""
        from . import desktop, exposure
        mcfg = cfgmod.load_config()
        port = int(os.environ.get("AGENTOS_PORT") or mcfg.get("port") or 8321)
        pid = desktop._listening_pid(port)
        if not pid or not str(pid).isdigit():
            return None
        got = exposure.listening(exposure.names_for(mcfg, port), int(pid))
        if not got["known"] or not got["ports"]:
            return None
        return {"ports": got}

    def snap_for() -> dict:
        lv = live()
        if many and not uid:
            return oversight.everyone(admin, lv)
        with usersmod.as_user(uid):
            return oversight.snapshot(usersmod.cfg_for(uid) if uid else cfgmod.load_config(),
                                      usersmod.store_for(uid), lv, uid)

    def target() -> str:
        """The account a change is for: the one named, or the only one."""
        if not many:
            return ""
        if uid:
            return uid
        people = usersmod.list_users()
        if len(people) == 1:
            return people[0]["id"]
        raise SystemExit("✗ which account? add --user NAME (" + ", ".join(u["name"] for u in people) + ")")

    def ledger(t: str, action: str, resource: str, reason: str):
        with usersmod.as_user(t):
            usersmod.store_for(t).audit_add(uid=t, principal_kind="user", principal_id="", surface="cli",
                                            action=action, resource=resource, effect="allow", rule="person",
                                            reason=reason[:400], outcome="ok")

    if act == "connections":
        return _connections_cli(args, rest, many, uid, admin, ledger)
    if act == "doors":
        # Oversight → Exposure's "This computer only", from a terminal at the machine.
        ok = {("web", "local"), ("web", "network"), ("team", "local"), ("team", "network"),
              ("discovery", "off"), ("discovery", "on")}
        if len(rest) != 2 or (rest[0], rest[1]) not in ok:
            raise SystemExit("usage: bento oversight doors web|team local|network\n"
                             "       bento oversight doors discovery off|on")
        if many and not usersmod.is_admin(admin):
            raise SystemExit("✗ the machine's doors are an admin's")
        kind, to = rest
        from . import exposure
        mcfg = cfgmod.load_config()
        if kind == "discovery":
            from . import provision as provmod
            d = provmod.load()
            d["watch"] = False if to == "off" else None
            provmod.save(d)
            said = "stopped listening for new machines" if to == "off" else "listens for new machines again"
        else:
            sec = mcfg.setdefault("remote" if kind == "web" else "team", {})
            if to == "local":
                sec["bind"] = exposure.LOCAL
            else:
                sec.pop("bind", None)
            cfgmod.save_config(mcfg)
            said = (("Bento's page" if kind == "web" else "the linked-teams port")
                    + (" answers only on this computer" if to == "local" else " answers on the network again"))
        ledger(admin, "exposure.write", "port:" + kind, said + " (from the terminal)")
        print("✓ " + said[:1].upper() + said[1:] + ".")
        if kind == "web" and not (mcfg.get("remote") or {}).get("enabled"):
            print("  Remote access is off, so the page already answered only on this computer.")
        elif kind != "discovery":
            from . import desktop
            port = int(os.environ.get("AGENTOS_PORT") or mcfg.get("port") or 8321)
            if desktop._listening_pid(port):
                okr, words = desktop.service_restart()
                print(("  " if okr else "  ✗ ") + words)
        else:
            print("  A running server picks it up at its next heartbeat.")
        return 0
    if act == "strict":
        if many and not usersmod.is_admin(admin):
            raise SystemExit("✗ the jail is the machine's; an admin sets it")
        mcfg = cfgmod.load_config()
        sb = mcfg.setdefault("sandbox", {})
        if not rest:
            from . import exposure
            print(exposure.reach(mcfg)["shell"])
            return 0
        if rest[0] not in ("on", "off"):
            raise SystemExit("usage: bento oversight strict [on|off]")
        sb["strict"] = rest[0] == "on"
        cfgmod.save_config(mcfg)
        ledger(admin, "sandbox.strict", "sandbox", "strict jail " + rest[0] + " from the terminal")
        from . import exposure
        print("✓ " + exposure.reach(mcfg)["shell"])
        print("  A running server uses it from its next command. A Terminal already open keeps its jail until it is closed.")
        return 0

    if act in ("status", "access", "findings", "exposure"):
        snap = snap_for()
        if args.json:
            print(_json.dumps(snap, indent=1, default=str))
            return 0
        p = snap.get("paused")
        if p:
            print("‼ " + oversight.pause_words(p) + "\n")
        print(oversight.text(snap, "" if act == "status" and args.all else act), end="")
        if act == "status" and not args.all:
            c = snap["counts"]
            print(f"  {c['critical']} critical, {c['high']} high, {c['medium']} medium, {c['low']} low.\n"
                  f"  `bento oversight findings` lists them. `bento oversight access` is who can reach what.")
        return 1 if snap["state"] == "attention" else 0
    if act == "report":
        t = target() if many and uid else (admin if many else "")
        snap = snap_for()
        rep = oversight.keep_report(snap, t, how="asked")
        ledger(t, "oversight.report", rep["name"], "kept a report from the terminal")
        print(oversight.report_md(rep, _socket.gethostname()), end="")
        print(f"\n(kept as {rep['name']})")
        return 0
    if act == "reports":
        t = uid or admin
        if rest:
            rep = oversight.read_report(rest[0], t)
            if not rep:
                raise SystemExit(f"✗ no report called {rest[0]} (bento oversight reports)")
            print(oversight.report_md(rep, _socket.gethostname()), end="")
            return 0
        rows = oversight.list_reports(t)
        if not rows:
            print("no reports kept yet. `bento oversight report` keeps one now.")
        for r in rows:
            print(f"  {r['name']}  {r['line']}  (+{r['new']} new, {r['resolved']} resolved, {r['how']})")
        return 0
    if act == "hold":
        if len(rest) < 2:
            raise SystemExit("usage: bento oversight hold KIND NAME [--reason WHY]   (kinds: "
                             + ", ".join(oversight.HOLDABLE) + ")")
        t = target()
        with usersmod.as_user(t):
            qid, err = oversight.hold(usersmod.store_for(t), rest[0], rest[1], args.reason, by="the terminal")
        if err:
            raise SystemExit("✗ " + err)
        ledger(t, "oversight.hold", f"{rest[0]}:{rest[1]}", args.reason or "held from the terminal")
        print(f"✓ {rest[0]} {rest[1]} is held ({qid}). Nothing it asks for runs until: bento oversight release {qid}")
        return 0
    if act == "release":
        if not rest:
            raise SystemExit("usage: bento oversight release HOLD_ID   (bento oversight access shows what is held)")
        t = target()
        with usersmod.as_user(t):
            store = usersmod.store_for(t)
            qid = rest[0]
            if len(rest) >= 2:                       # KIND NAME
                want = rest[1] if rest[0] != "team" or rest[1].endswith("/*") else rest[1].split("/", 1)[0] + "/*"
                qid = next((q["id"] for q in store.quarantine_list()
                            if q["principal_kind"] == rest[0] and q["principal_id"] == want), "")
            row = store.quarantine_release(qid, "once") if qid else None
            if not row:
                raise SystemExit("✗ nothing held by that name")
            if row["principal_kind"] == "app":
                store.resume_app(row["principal_id"])
        ledger(t, "quarantine.release", f"{row['principal_kind']}:{row['principal_id']}", "released: once (terminal)")
        print(f"✓ {row['principal_kind']} {row['principal_id']} may run again. A running server sees it at once.")
        return 0
    if act in ("pause", "resume"):
        on = act == "pause"
        machine = not many or not args.user
        t = "" if machine else uid
        now = oversight.pause(on, machine=machine, uid=t, by="the terminal", reason=args.reason)
        ledger(admin if machine else t, "oversight.pause" if on else "oversight.resume",
               "agents:" + ("machine" if machine else "account"), args.reason or act)
        if on:
            print("✓ every agent " + ("on this machine" if machine else "of that account") + " is paused. "
                  "Nothing runs until: bento oversight resume")
        else:
            still = oversight.paused(t)
            print("✓ agents may run again." if not still else "✓ resumed here, but " + oversight.pause_words(still))
        return 0
    if act in ("ack", "unack"):
        if not rest:
            raise SystemExit("usage: bento oversight ack FINDING_ID [--note WHY]   (ids: bento oversight findings)")
        t = target() if many else ""
        oversight.acknowledge(rest[0], args.note, t, "the terminal", on=act == "ack")
        ledger(t, "oversight." + act, rest[0][:200], args.note)
        print("✓ acknowledged." if act == "ack" else "✓ open again.")
        return 0
    if act == "schedule":
        t = target() if many else ""
        cfg = usersmod.cfg_for(t) if t else cfgmod.load_config()
        patch = {}
        if rest:
            patch["report"] = rest[0]
        for k in ("hour", "weekday"):
            if getattr(args, k) is not None:
                patch[k] = getattr(args, k)
        if args.notify:
            patch["notify"] = args.notify
        if args.auto_hold:
            patch["auto_hold"] = args.auto_hold == "on"
        if patch:
            new, dropped = oversight.clean_settings(patch, cfg)
            if dropped:
                raise SystemExit("✗ not understood: " + ", ".join(dropped) + ". report is off, daily or weekly; "
                                 "--notify is off, critical, high or medium; --hour 0-23; --weekday 0-6 (Monday is 0)")
            cfg["oversight"] = new
            usersmod.save_user_cfg(t, cfg)
            ledger(t, "oversight.settings", "oversight", "report " + new["report"] + ", tell me from " + new["notify"])
        s = oversight.settings(cfg)
        days = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        when = {"off": "no report is kept on a schedule",
                "daily": f"a report every day at {s['hour']:02d}:00",
                "weekly": f"a report every {days[s['weekday']]} at {s['hour']:02d}:00"}[s["report"]]
        print(f"  {when}\n  tell me about: " + {"off": "nothing", "critical": "critical findings",
              "high": "high and critical findings", "medium": "medium findings and up"}[s["notify"]]
              + f"\n  hold what is refused {oversight.BURST_N} times in ten minutes: {'on' if s['auto_hold'] else 'off'}")
        return 0
    if act == "export":
        t = uid or admin
        with usersmod.as_user(t):
            for line in oversight.export_lines(usersmod.store_for(t), args.days):
                print(line)
        return 0
    raise SystemExit(f"✗ unknown: {act}")



def _brief_cli(args):
    """`bento brief` — today's Brief in a terminal, and the same hands.

    Reads the rows directly, so a headless box sees what its missions found with
    the server down. `done` / `later` / `reopen` are pure state; `decide` needs
    the running server because the answer starts the agent's turn.
    """
    import urllib.error
    import urllib.request

    from . import brief as briefmod
    cfg, store = _open_store(getattr(args, "user", ""))
    act = args.action
    if act == "show":
        pg = briefmod.page(store)
        print(f"{pg['day']} · {briefmod.headline(pg['counts'])}")
        if not pg["items"]:
            print("  nothing yet — when a mission runs, what it finds lands here")
            return
        n = 0
        # a decision stays in view with what was decided (and the reply, once it
        # landed) — the same rule as the desktop: only Done goes under "handled"
        shown = ("open", "later", "decided")
        for g in pg["groups"]:
            live = [i for i in g["items"] if i["state"] in shown]
            if not live:
                continue
            print(f"\n{g['label'].upper()}")
            for i in live:
                n += 1
                who = f" — {i['who']}" if i.get("who") else ""
                due = f" (by {i['due']})" if i.get("due") else ""
                print(f"  {i['id']}  {i['title']}{who}{due}")
                if i.get("body"):
                    print(f"          {i['body'][:160]}")
                if i["state"] == "decided":
                    print(f"          decided: {i.get('decision', '')}"
                          + (f" — the reply is conversation {i['answer_cid']}" if i.get("answer_cid")
                             else " — the reply is being written"))
                elif i["kind"] == "decide":
                    print(f"          choices: {' / '.join(i.get('options') or [])}")
                if i.get("draft"):
                    print(f"          draft: {i['draft'][:120]}…" if len(i["draft"]) > 120 else f"          draft: {i['draft']}")
        handled = [i for i in pg["items"] if i["state"] not in shown]
        if handled:
            print(f"\n  {len(handled)} handled")
        print("\n  bento brief done <id> | later <id> | reopen <id> | decide <id> <choice>")
        return
    if act == "schedule":
        # when the Brief comes (brief.schedule): the same setting the Brief page edits
        import time as _t
        try:
            if args.id:
                import re as _re
                if args.id in ("on", "off"):
                    # this account's Brief on or off; off keeps the times
                    sch = briefmod.set_schedule(cfg, on=args.id == "on")
                else:
                    times = [x for x in _re.split(r"[,\s]+", args.id) if x]
                    sch = briefmod.set_schedule(cfg, times=times, on=True,
                                                days="weekdays" if args.weekdays else "daily",
                                                summary=("ai" if args.ai == "on" else "plain") if args.ai else None)
                from . import config as _cfgmod
                _cfgmod.save_config(cfg)
            else:
                sch = briefmod.schedule(cfg)
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(2)
        if not sch["on"]:
            print("  your Brief is switched off"
                  + (f" (it was set for {', '.join(sch['times'])})" if sch["times"] else "")
                  + ". bento brief schedule on brings it back")
            return
        if not sch["times"]:
            print("  no scheduled Brief. bento brief schedule 08:00,18:00 sets one")
            return
        nxt = briefmod.next_at(sch, _t.time())
        print(f"  the Brief comes at {', '.join(sch['times'])} {'on weekdays' if sch['days'] == 'weekdays' else 'every day'}"
              f"{', with an AI summary' if sch['summary'] == 'ai' else ''}"
              + (f"; next {_t.strftime('%a %H:%M', _t.localtime(nxt))}" if nxt else ""))
        return
    if act == "company":
        # which of your companies are in your Brief: `bento brief company` lists them,
        # `bento brief company "Bhav Capital" off` leaves one out (the same switch the page has)
        from . import company as companymod, config as _cfgmod
        if args.id:
            if args.choice not in ("on", "off"):
                print('say on or off:  bento brief company "<name>" off')
                sys.exit(2)
            try:
                got = companymod.set_brief(cfg, args.id, args.choice == "on")
            except ValueError as e:
                print(f"✗ {e}")
                sys.exit(2)
            _cfgmod.save_config(cfg)
            print(f"✓ {got['name']} is {'in' if got['on'] else 'left out of'} your Brief")
        rows = companymod.brief_list(cfg)
        if not rows:
            print("  no company yet, so the Brief has everything in it")
        for c in rows:
            print(f"  {'✓' if c['on'] else '·'} {c['name']}" + ("" if c["on"] else "  (left out of your Brief)"))
        return
    if act == "play":
        # the story the Brief page plays, as the terminal prints a scene
        import time as _t
        from . import stage as stagemod
        for sc in briefmod.story(store.brief_items(day=briefmod.today(), open_only=True), _t.time(),
                                 since=briefmod.schedule(cfg)["last_at"], agent=cfg.get("agent_name") or ""):
            print(stagemod.text(stagemod.clean(sc)[0]))
            print()
        return
    if act in ("done", "later", "reopen"):
        if not args.id:
            print("which item? (bento brief)")
            sys.exit(2)
        try:
            item = briefmod.act(store, args.id, act)
            from . import goals as goalsmod
            goalsmod.brief_acted(cfg, store, item, act)
        except ValueError as e:
            print(f"✗ {e}")
            sys.exit(1)
        print(f"✓ {act}: {item['title']}")
        return
    if act == "decide":
        if not args.id or not args.choice:
            print("bento brief decide <id> <choice>")
            sys.exit(2)
        url = f"http://127.0.0.1:{cfg.get('port', 8321)}/api/brief/{args.id}/act"
        req = urllib.request.Request(url, method="POST",
                                     data=json.dumps({"action": "decide", "choice": args.choice,
                                                      "wait": True}).encode(),   # a terminal waits for the answer
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                res = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            print(f"✗ {json.loads(e.read() or b'{}').get('error', e)}")
            sys.exit(1)
        except OSError:
            item = store.brief_get(args.id) or {}
            run_id = briefmod.parked_run(item)
            from . import goals as goalsmod
            if goalsmod.is_goal_item(item):
                # a goal's checkpoint or question: recorded here, and the plan is looked at when
                # the server next runs
                item = briefmod.act(store, args.id, "decide", args.choice)
                goalsmod.brief_acted(cfg, store, item, "decide", args.choice)
                print(f"→ {args.choice}. Kept with your goal; `bento goals` shows it.")
                return
            if not run_id:
                print("✗ Bento is not running here — a decision starts the agent, so start it with `bento serve`")
                sys.exit(1)
            # A mission waiting for this answer: the answer is kept, and the server
            # carries the run on when it next starts (fabric.sweep_parked).
            from .fabric import ControlPlane
            got = ControlPlane(cfg, store, None).answer_parked(run_id, briefmod.allows(item, args.choice))
            if not got["ok"]:
                store.brief_set(args.id, state="done")
                print(f"✗ {got['why']}")
                sys.exit(1)
            briefmod.act(store, args.id, "decide", args.choice)
            print(f"→ {args.choice}. Bento is not running, so the mission carries on "
                  f"when it starts (`bento serve`).")
            return
        if res.get("resumed"):
            st = res.get("status") or ""
            print(f"→ {args.choice}. The mission carried on"
                  + {"parked": " and stopped at another question (bento brief).",
                     "ok": " and finished."}.get(st, f" and ended: {st}.")
                  + (f"\n\n{res['answer']}" if res.get("answer") else ""))
            return
        print(f"→ {args.choice}\n\n{res.get('answer', '')}")
        return
    print("bento brief [show] | done <id> | later <id> | reopen <id> | decide <id> <choice>")
    sys.exit(2)


def _bind_problem(host: str, port: int) -> tuple[str, str]:
    """Can this process bind host:port, and if not, why — ASKED, not assumed.

    ('', '') when it can. Otherwise (kind, explanation) where kind is 'denied',
    'taken', 'no-such-address' or 'other'.

    It really binds rather than reasoning from the port number, because the rule of
    thumb is wrong on a machine somebody actually owns. "Below 1024 needs root" is
    true on Linux and FALSE on macOS, which has let unprivileged processes bind low
    TCP ports for years — so a `port < 1024` warning tells half our users their
    install is broken when it is about to work perfectly. Linux itself is not fixed
    either: `net.ipv4.ip_unprivileged_port_start` is tunable and containers routinely
    ship it lowered, so even there the number does not decide. The kernel does, and
    it will answer in a microsecond if asked.
    """
    import errno
    import socket

    fam = socket.AF_INET6 if ":" in host and host != "" else socket.AF_INET
    try:
        with socket.socket(fam, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, port))
        return "", ""
    except PermissionError:
        lines = [f"  The OS refused to let this process bind port {port}."]
        if port < 1024:
            lines.append("  Ports below 1024 are privileged, and Bento runs as you,"
                         " not as root.")
        lines.append("  Ways out, cheapest first:")
        if sys.platform.startswith("linux"):
            lines += [
                f"    · allow it for unprivileged processes (survives reboot):",
                f"        echo 'net.ipv4.ip_unprivileged_port_start={port}' | "
                f"sudo tee /etc/sysctl.d/50-agentos.conf",
                f"        sudo sysctl --system",
                f"    · or redirect {port} to an unprivileged port and leave Bento there:",
                f"        sudo nft add rule inet nat prerouting tcp dport {port} redirect to :8321",
                f"    · or put nginx/caddy in front of it",
            ]
        else:
            lines += [
                f"    · redirect {port} to an unprivileged port and leave Bento there",
                f"    · or put a reverse proxy in front of it",
            ]
        lines.append("  Running the server as root is not advised: the agent has a"
                     " real shell.")
        # macOS refuses 127.0.0.1:80 to a non-root process and ALLOWS 0.0.0.0:80 —
        # the privileged-port check is per-address there, not per-port. So the same
        # port can be refused on loopback and granted on the wildcard, and somebody
        # setting up a public server hits the refusal first, on the configuration
        # they are about to change. Say so rather than let them conclude it is
        # impossible.
        if host not in ("0.0.0.0", "::", "") and not _bind_problem("0.0.0.0", port)[0]:
            lines.append(f"  Note: this machine WILL allow port {port} on 0.0.0.0"
                         f" (all interfaces), just not on {host}.")
        return "denied", "\n".join(lines)
    except OSError as e:
        if e.errno in (errno.EADDRINUSE,):
            return "taken", f"  {host}:{port} is already in use."
        if e.errno in (errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT):
            return "no-such-address", (
                f"  {host} is not an address this machine holds, so nothing can listen"
                f" on it.\n  0.0.0.0 listens on every interface; this machine's are:\n"
                + "\n".join(f"    {a}" for a in _local_addresses(port)))
        return "other", f"  {host}:{port} could not be bound: {e}"


def _local_addresses(port: int) -> list[str]:
    from . import remote as remotemod
    return remotemod.lan_addresses(port) or [f"http://127.0.0.1:{port}"]


def _display_url(host: str, port: int) -> str:
    """A URL a person can actually click, for a host that may be a wildcard.

    0.0.0.0 and :: are instructions to the kernel — "listen on everything" — not
    addresses. Chrome and Safari either refuse http://0.0.0.0:8321 or silently
    reinterpret it, so printing it as the way in (and handing it to
    `webbrowser.open`) offers a link that does not work, on exactly the setup
    somebody has just gone to the trouble of configuring.
    """
    return f"http://{'127.0.0.1' if host in ('0.0.0.0', '::', '') else host}:{port}"


# Keys whose VALUE must never be printed. Matched on the key name, anywhere in the
# tree, deny-by-default — not an allowlist of known-secret paths.
#
# The allowlist is what /api/config does, and it has already drifted: it masks the
# provider keys, the Telegram token and the GitHub token, and prints `remote.pass_hash`
# and every MCP server's credentials in full. A name-pattern rule covers the provider
# added next week without anybody remembering to come back here, and the cost of a
# false positive is one `--raw` away.
_SECRET_HINTS = ("key", "token", "secret", "password", "passphrase", "pass_hash",
                 "pass_salt", "credential", "auth", "cookie", "session")


def _looks_secret(key: str) -> bool:
    k = key.lower()
    return any(h in k for h in _SECRET_HINTS)


def _mask_one(v: str) -> str:
    # a vault reference says only that it is set: the value is in the vault and no verb prints it
    return "••• (in the vault)" if v.startswith("vault:") else "•••" + v[-4:]


def _redact(value, key: str = ""):
    """A copy of `value` with anything secret-looking masked, preserving shape."""
    if isinstance(value, dict):
        return {k: (_mask_one(v) if _looks_secret(k) and isinstance(v, str) and v
                    else _redact(v, k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v, key) for v in value]
    if _looks_secret(key) and isinstance(value, str) and value:
        return _mask_one(value)
    return value


def _dig(cfg: dict, path: str):
    """Fetch a dotted path. Raises KeyError naming the part that was missing."""
    cur = cfg
    for i, part in enumerate(path.split(".")):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(".".join(path.split(".")[:i + 1]))
        cur = cur[part]
    return cur


def _plant(cfg: dict, path: str, value) -> None:
    parts = path.split(".")
    cur = cfg
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _config_cli(args) -> int:
    """`bento config` — read and change the settings file from a terminal.

    The file has always been there (`~/.agentos/config.json`, or under AGENTOS_HOME),
    but every documented way to change it was a GUI panel or a command that happened
    to own one key — so "change the port" meant `bento remote --port`, which is
    filed under remote access and is not where anybody looks. Editing the JSON by
    hand works and is what people were doing; the failure mode is that a typo makes
    the file unparseable and the server then will not start, with no clue which
    edit did it. This validates before it writes.
    """
    import json as _json

    from . import config as cfgmod

    path = cfgmod.CONFIG_PATH
    if args.path:
        print(path)
        return 0

    if args.edit:
        editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano"
        if not shutil.which(editor.split()[0]):
            print(f"{editor} is not installed. Set $EDITOR, or edit {path} directly.")
            return 1
        # `load_config()` reads and merges defaults; it does NOT write. On a machine
        # where nothing has saved yet there is no file to open, and $EDITOR on a
        # missing path is a blank buffer — save an empty edit and the defaults are
        # replaced by nothing. Materialise it first so what you see is what is live.
        if not path.exists():
            cfgmod.save_config(cfgmod.load_config())
        before = path.read_text()
        subprocess.run([*editor.split(), str(path)], check=False)
        after = path.read_text() if path.exists() else ""
        if after == before:
            print("unchanged")
            return 0
        # The whole reason to wrap $EDITOR rather than tell people the path: a
        # half-typed comma leaves a file the server cannot read, and the next thing
        # it does is fail to start for a reason that names JSON, not the edit.
        try:
            _json.loads(after)
        except Exception as e:
            path.write_text(before)
            print(f"✗ that left invalid JSON: {e}")
            print(f"  your edit was NOT kept — {path} is back as it was.")
            return 1
        print(f"✓ saved {path}")
        print("  restart to pick it up:  bento service restart")
        return 0

    cfg = cfgmod.load_config()

    if not args.key:                                # show everything
        print(_json.dumps(_redact(cfg) if not args.raw else cfg,
                          indent=2, sort_keys=True, ensure_ascii=False))
        if not args.raw:
            print(f"\n  secrets masked; --raw shows them.  file: {path}", file=sys.stderr)
        return 0

    if args.value is None:                          # show one key
        try:
            got = _dig(cfg, args.key)
        except KeyError as missing:
            print(f"no such setting: {missing.args[0]}")
            near = [k for k in cfg if args.key.split(".")[0] in k]
            if near:
                print(f"  did you mean: {', '.join(sorted(near))}")
            return 1
        got = got if args.raw else _redact(got, args.key.split(".")[-1])
        print(got if isinstance(got, str)
              else _json.dumps(got, indent=2, sort_keys=True, ensure_ascii=False))
        return 0

    # set. JSON first so `true`, `8080` and `["a"]` arrive as the types they look
    # like; anything else is the string it was typed as, which is what makes
    # `bento config remote.bind 0.0.0.0` work without quoting rules.
    try:
        value = _json.loads(args.value)
    except Exception:
        value = args.value

    if args.key == "port":
        if not isinstance(value, int):
            print(f"port must be a number, not {args.value!r}")
            return 1
        _set_port(cfg, value)
    else:
        _plant(cfg, args.key, value)

    cfgmod.save_config(cfg)
    shown = "•••" if _looks_secret(args.key.split(".")[-1]) else _json.dumps(value)
    print(f"✓ {args.key} = {shown}")
    if args.key == "port":
        _port_change_epilogue(value)
    else:
        print("  restart to pick it up:  bento service restart")
    return 0


def _set_port(cfg: dict, port: int) -> None:
    """Put `port` into cfg (NOT saved here) and say anything true about it.

    One copy, called by both `bento remote --port` and `bento config port`, because
    two commands that set the same key must not disagree about whether it is valid,
    whether it can be bound, or whether the boot service still points at the old one.
    A second copy is how one of them ends up silently skipping the service warning.
    """
    from . import remote as remotemod

    if not 1 <= port <= 65535:
        print(f"port must be 1–65535, not {port}")
        sys.exit(1)
    cfg["port"] = port
    # Saved either way — the setting is the user's to make, and a port that is merely
    # busy right now is a perfectly good port to configure. But a bind the kernel will
    # refuse is a service that never starts, and finding that out here beats finding
    # it out from a unit in a restart loop.
    kind, why = _bind_problem(remotemod.bind_host(cfg), port)
    if kind == "denied":
        print(f"! saved, but this machine will not let Bento listen on {port} "
              f"as things stand:")
        print(why)


def _port_change_epilogue(port: int) -> None:
    """Said after the save, because the unit/plist bakes the port into ExecStart.

    A port change that only touched config.json takes effect for `bento serve` and
    silently not for the service, and the two then disagree about which port this
    machine answers on — the hardest kind of "it works for me".
    """
    from . import desktop

    if desktop.autostart_installed():
        print("  the boot service still starts the old port — "
              "update it with:  bento service install && bento service restart")


def _remote_cli(args):
    """`bento remote` — the headless equivalent of Settings → Remote access,
    for machines you only ever reach over SSH (a Pi, a server)."""
    import getpass

    from . import config as cfgmod
    from . import remote as remotemod
    cfg = remotemod.sanitize_remote(cfgmod.load_config())
    r = cfg.setdefault("remote", {})

    # The port lives at the top of config, not under `remote`, because it is the
    # port on every surface — loopback included. It is settable HERE because this is
    # the command about how the machine is reached, and until now the only way to
    # change it for good was to edit config.json by hand: `serve --port` lasts one
    # run, and the systemd unit bakes in whatever the config said at install time.
    if args.port:
        _set_port(cfg, args.port)

    # A machine with accounts is ALREADY locked, and `remote.lock_kind` says so:
    # accounts win, and a shared passphrase in front of them is one more secret
    # held in common by people the rest of this OS keeps apart. Everything else
    # here understood that — `enabled()`, `sanitize_remote()`, the sign-in page —
    # and this command did not, so `bento remote --on` on a machine with users
    # refused with "set a passphrase first" and then stored a passphrase that
    # `lock_kind` would never consult. A door that cannot be opened, in front of
    # a door that works.
    by_accounts = remotemod.accounts_lock()
    pw = args.passphrase
    if pw and by_accounts:
        print("this machine is locked by its accounts — people sign in with their\n"
              "own username and password, here and from anywhere. A passphrase as\n"
              "well would be a second secret that nothing reads; not setting it.")
        pw = ""
    if args.on and not pw and not r.get("pass_hash") and not by_accounts:
        pw = getpass.getpass("Set a remote-access passphrase: ")
        if pw != getpass.getpass("Repeat it: "):
            print("those did not match")
            sys.exit(1)
    if pw:
        problem = remotemod.passphrase_problem(pw)
        if problem:
            print(f"passphrase: {problem}")
            sys.exit(1)
        # The same passphrase keeps its hash. Sessions are signed with it, and the
        # container entrypoint sets the passphrase on EVERY start, so a fresh salt
        # here signed everybody out on each restart (each cloud redeploy). A new
        # passphrase still rotates the hash and signs every device out.
        if not remotemod.check_passphrase({"remote": r}, pw):
            r["pass_hash"], r["pass_salt"] = remotemod.hash_passphrase(pw)
    if args.bind:
        r["bind"] = args.bind
    allow, forget = getattr(args, "allow_host", None) or [], getattr(args, "forget_host", None) or []
    if allow or forget:
        names = [str(h).lower() for h in (r.get("allowed_hosts") or [])]
        for h in allow:
            h = h.strip().lower()
            if h != "*" and not remotemod.parse_host(h.removeprefix("*.")):
                print(f"{h} isn't a host name")
                sys.exit(1)
            if h not in names:
                names.append(h)
        names = [h for h in names if h not in [x.strip().lower() for x in forget]]
        r["allowed_hosts"] = names
    if args.on:
        if not r.get("pass_hash") and not by_accounts:
            print("this machine has no lock, and an open port here is an open shell.\n"
                  "  one secret for the household:  bento remote --on --passphrase '<something long>'\n"
                  "  or an account each:            bento user add <name>   (then --on needs no passphrase)")
            sys.exit(1)
        r["enabled"] = True
    if args.off:
        r["enabled"] = False
        # a tailnet keeps publishing past a restart, so off has to reach it here
        import asyncio as _aio

        from . import tunnel as tunmod
        for t in _aio.run(tunmod.stop_published(cfg)):
            print(f"stopped {t}, which was publishing this machine")
    if args.on or args.off or pw or args.bind or args.port or allow or forget:
        remotemod.sanitize_remote(cfg)
        cfgmod.save_config(cfg)
        if args.port:
            _port_change_epilogue(args.port)

    st = remotemod.status(cfg)
    print(f"remote access: {'ON' if st['enabled'] else 'off'}"
          f"{'' if st['configured'] else '  (no lock — nothing to sign in with)'}")
    # Name the lock rather than only the port. "Who do I sign in as?" is the first
    # question anybody asks of a machine they have just made reachable, and the
    # answer is different on a machine with accounts — it is a username, not a
    # shared secret, and it is the same one at the keyboard.
    if st["lock"] == "accounts":
        try:
            from . import users as usersmod
            who = ", ".join(u["name"] for u in usersmod.list_users()[:4])
        except Exception:
            who = ""
        print(f"  sign in: a username and password{' — ' + who if who else ''}")
    elif st["lock"] == "passphrase":
        print("  sign in: the remote passphrase (this machine has no accounts, so "
              "there is no username to give)")
        print("           `bento user add <name>` if you would rather sign in as "
              "somebody — accounts then replace the passphrase.")
    print(f"  binds:   {remotemod.bind_host(cfg)}:{st['port']}")
    for a in st["addresses"]:
        print(f"  reach:   {a}")
    if st["enabled"]:
        print("  restart Bento for a bind change to take effect.")
    elif args.off:
        print("  a running server keeps its address until it restarts: bento service restart")
    if st["allowed_hosts"]:
        print(f"  also answers to: {', '.join(st['allowed_hosts'])}")


# ---------------------------------------------------------------------------
# Spaces, timeline, assets, audit — the terminal face
#
# These talk to the Store directly rather than to the HTTP API, so they work on a
# machine where the server is not running (which is when you most want to read an
# audit log). Nothing here writes to the desktop's live config except `space`,
# which sets the TUI surface's own default — never the GUI's.
# ---------------------------------------------------------------------------

def _user_cli(args):
    """`bento user` — accounts from a terminal.

    The TUI face of the Users app (CLAUDE.md: every feature in all three). It is
    not a nicety here: a headless machine has no desktop to add the first account
    from, and the alternative would be editing users.json by hand — which is also
    the only way back from a machine with no admin, so it must not be the normal
    way in.
    """
    import getpass

    from . import users as usersmod
    act = args.action

    if act == "list":
        if not usersmod.enabled():
            print("this machine has one user: whoever is at it.\n"
                  "`bento user add NAME` turns on accounts — everything already here "
                  "becomes that account's.")
            return
        names = {t["id"]: t["name"] for t in usersmod.tenants()}
        for u in usersmod.list_users():
            where = names.get(u.get("tenant") or "", "") or "Shared Tenant"
            print(f"  {u['name']:<16} {u['role']:<9} {where:<24} {u.get('display') or ''}")
        return

    if act == "scope":
        # which tenant an account spends keys from: the Shared Tenant (the machine's), or an
        # Isolated Tenant of its own with its own admin, people and LLM keys (users.set_scope)
        u = usersmod.by_name(args.name or "")
        if not u or args.scope not in usersmod.SCOPES:
            print("usage: bento user scope NAME shared|isolated [--tenant ID] [--yes]")
            sys.exit(2)
        drop = usersmod.would_drop(u["id"], args.scope, args.tenant)
        if drop and not args.yes:
            print(f"this leaves its tenant with nobody in it, so the tenant's own LLM keys are removed. "
                  "Add --yes to go ahead.")
            sys.exit(1)
        try:
            r = usersmod.set_scope(u["id"], args.scope, args.tenant)
        except ValueError as e:
            print(e)
            sys.exit(1)
        print(f"✓ {u['name']} is in " + ("an Isolated Tenant (" + r["tenant"] + "), role " + r["role"]
                                          if r["tenant"] else "the Shared Tenant, role " + r["role"])
              + (f"; {r['dropped']} and its keys removed" if r["dropped"] else ""))
        try:
            usersmod.store_for("").audit_add(uid="", principal_kind="user", principal_id="", surface="cli",
                                             action="account.scope", resource=f"user:{u['id']}",
                                             effect="allow", rule="person", reason=f"now {args.scope}",
                                             outcome="ok")
        except Exception:
            pass
        return

    if act == "tenants":
        ts = usersmod.tenants()
        if not ts:
            print("every account is in the Shared Tenant: they share this machine's LLM keys, "
                  "and each one's data is its own.")
        for t in ts:
            print(f"  {t['id']:<14} {t['name']:<28} {t['members']} people, admin: {', '.join(t['admins']) or 'none'}")
        return

    if act == "add":
        if not args.name:
            print("usage: bento user add NAME [--role admin|executor]")
            sys.exit(2)
        first = not usersmod.enabled()
        if first:
            print("Adding the first account turns on accounts for this machine.\n"
                  "  · everything already here becomes that account's\n"
                  "  · this machine starts asking who you are, at the keyboard too\n"
                  "  · the first account is an admin, whatever you ask for")
        pw = args.password or getpass.getpass("password: ")
        try:
            u = usersmod.create(args.name, pw, role=args.role, display=args.display,
                                scope=args.scope or "shared", tenant=args.tenant)
        except ValueError as e:
            print(e)
            sys.exit(1)
        print(f"✓ {u['name']} ({u['role']}) — home {usersmod.home_for(u['id'])}"
              + (f"\n  in an Isolated Tenant of its own: it sets up its own LLM keys" if u.get("tenant") else ""))
        return

    if act in ("role", "passwd", "signout", "remove"):
        u = usersmod.by_name(args.name or "")
        if not u:
            print(f"no user called {args.name!r}")
            sys.exit(1)
        try:
            if act == "role":
                print("✓ " + usersmod.set_role(u["id"], args.role)["role"])
            elif act == "passwd":
                usersmod.set_password(u["id"], args.password or getpass.getpass("new password: "))
                print("✓ password changed")
            elif act == "signout":
                usersmod.end_sessions(u["id"])
                print(f"✓ every device signed in as {u['name']} is signed out")
            else:
                # `--wipe` is separate and explicit: taking somebody's access away
                # and destroying what they made are two decisions.
                r = usersmod.delete(u["id"], wipe=args.wipe)
                print(f"✓ removed — {'home wiped' if r['wiped'] else 'home kept at ' + r['home']}")
        except ValueError as e:
            print(e)
            sys.exit(1)


def _open_store(uid: str = ""):
    """The config and database this command should work with.

    On a single-user machine that is the one pair it has always been. With users
    it has to be somebody's, and guessing is the wrong answer: a `bento job add`
    that silently landed in the wrong person's database would be discovered weeks
    later by whoever did not get their briefing. So: whoever `--user` names; the
    only account if there is exactly one; otherwise say who to choose between.
    """
    from . import config as cfgmod
    from . import users as usersmod
    from .memory import Store
    if usersmod.enabled():
        want = (uid or "").strip().lower()
        people = usersmod.list_users()
        u = usersmod.by_name(want) or usersmod.get(want) if want else (
            people[0] if len(people) == 1 else None)
        if not u:
            if want:
                print(f"no user called {want!r} on this machine")
            else:
                print("this machine has accounts, so a command has to say whose:\n"
                      "  " + "  ".join(x["name"] for x in people) + "\n"
                      "use --user NAME, or set AGENTOS_USER.")
            sys.exit(2)
        usersmod.set_current(u["id"])
        return usersmod.cfg_for(u["id"]), usersmod.store_for(u["id"])
    return cfgmod.load_config(), Store(cfgmod.DB_PATH)


def _since_secs(text: str) -> float:
    """'24h' / '7d' / '90m' -> seconds. Anything unparseable means 'all time',
    said out loud by the caller rather than silently becoming a default window."""
    text = (text or "").strip().lower()
    if not text or text == "all":
        return 0.0
    unit, num = text[-1], text[:-1]
    mult = {"m": 60, "h": 3600, "d": 86400, "w": 604800}.get(unit)
    if not mult:
        return 0.0
    try:
        return float(num) * mult
    except ValueError:
        return 0.0


def _pid_on_port(port: int) -> str:
    """The pid listening on `port`, or '' — best effort, for a message only.

    Never used to decide anything, only to save somebody a lookup, so every failure
    path returns '' and the caller falls back to a sentence that needs no pid.
    """
    import shutil
    import subprocess
    if not (lsof := shutil.which("lsof")):
        return ""
    try:
        out = subprocess.run([lsof, "-ti", f":{port}", "-sTCP:LISTEN"],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return ""
    return (out.split() or [""])[0]


def _log_cli(args) -> int:
    """`bento log` — everything you need when the desktop will not load.

    There was already `bento service logs`, and it was the wrong shape for the
    question people actually have. That verb tails ONE stream — the journal, or
    server.log — and the failure it is most often reached for does not live in
    either: a browser-side error leaves the server perfectly healthy and answering
    200s, and an exception during a turn is recorded in the OS's own log table,
    not on stderr. So somebody looking at a blank window read a clean journal and
    concluded nothing was wrong.

    This prints the three together, in the order you would want them: where things
    are, then the process output, then what AgentOS itself recorded as an error.
    """
    from . import config as cfgmod
    from . import desktop

    cfg = cfgmod.load_config()
    port = cfg.get("port", 8321)
    mgr = desktop.service_manager() or "none (started by hand)"
    path = desktop.server_log()

    if not args.errors_only:
        print("Bento logs")
        print(f"  service:   {mgr}")
        print(f"  file:      {path}{'' if path.exists() else '   (not written yet)'}")
        print(f"  port:      {port}", end="")
        try:
            import urllib.request
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/platform", timeout=2)
            print("   answering")
        except Exception as e:
            print(f"   NOT answering ({type(e).__name__})")
        print()
        print("── process output " + "─" * 44)
        ok, msg = desktop.service_logs(lines=args.lines, follow=args.follow)
        if not ok:
            print(f"  {msg}")
        if args.follow:
            return 0                      # -f never returns until interrupted

    # The half that is not on stderr. A turn that raised, a tool that was denied,
    # a bridge that could not start: all recorded here, by the process that is
    # still running fine as far as the OS is concerned.
    print()
    print("── what Bento recorded " + "─" * 37)
    try:
        from .memory import Store
        store = Store(cfgmod.DB_PATH)
    except Exception as e:
        print(f"  could not open the database: {e}")
        return 1
    kinds = ("error",) if args.errors_only else ("error", "system")
    rows = [r for k in kinds for r in store.list_logs(kind=k, limit=args.lines)]
    rows.sort(key=lambda r: r.get("created_at") or 0)
    if not rows:
        print("  nothing recorded"
              + ("" if args.errors_only else " — no errors and no system events"))
        return 0
    for r in rows[-args.lines:]:
        when = time.strftime("%H:%M:%S", time.localtime(r.get("created_at") or 0))
        print(f"  {when}  [{r.get('kind','')}] {(r.get('message') or '')[:150]}")
    return 0


def _confirm(question: str) -> bool:
    """Ask a yes/no question, and take silence for no.

    No terminal means nobody to ask: a systemd timer, a cron line or a CI step
    must never block on a prompt, and answering it for them is worse than refusing
    — so an unattended run gets the same refusal it always got, and only a person
    sitting in front of the command can say yes. `--stash` is how a script says it
    on purpose.
    """
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    try:
        return input(f"\n  {question} [y/N] ").strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def _served_behind(tracked: str) -> None:
    """This copy is current; the one the running server comes from may not be.
    Reported as "I upgraded from the backend and it worked, but the front end shows the
    error": the terminal's clone said up to date while the service ran a development
    tree (a systemd drop-in) three releases behind. Said here, so "up to date" is
    never read as being about the desktop the person is looking at."""
    import subprocess
    from . import desktop
    st = desktop.running_state()
    if st.get("stale"):
        # current on disk, but the process answering started before it arrived
        for line in desktop.running_words(st)[2 if st["other"] else 0:]:
            print(line)
    other = st.get("root") if st.get("other") else None
    if not other:
        return
    try:
        _served_copy(tracked, other)
    finally:
        # two copies is the cause, so the way to one copy goes with every answer
        print("  or serve this copy instead:  bento service here")


def _served_copy(tracked: str, other) -> None:
    import subprocess
    ref = tracked
    from . import config as cfgmod, updates as upd, versioning as vmod
    git = lambda *a: subprocess.run(["git", *a], cwd=str(other), capture_output=True, text=True).stdout.strip()
    label = vmod.label(other)
    # this copy's own code does the fetch, so a served copy on older code gets the HTTPS road too
    got, why = upd.fetch(cfgmod.load_config(), other, *ref.split("/", 1))
    if not got:
        # never "current too" for a copy that could not look: reported as a server four
        # versions back while this line vouched for it
        print(f"! Bento runs from {other}, which is on {label}. It could not be checked for updates:\n"
              f"  {why}")
        if label != vmod.label():
            print(f"  this copy is on {vmod.label()}, so that one is not the same.  update it:  bento update --apply")
        return
    n = git("rev-list", "--count", f"HEAD..{ref}")
    if n and n != "0":
        print(f"! but Bento runs from {other}, which is on {label}, {n} commit(s) behind {tracked}.\n"
              f"  update that copy too:  bento update --apply")
    else:
        print(f"  Bento runs from {other}, which is current too ({label}).")


def _update_cli(args) -> int:
    """`bento update` — is there a newer version, and pull it.

    Every part of this already existed in `agentos/updates.py`: the version check, the
    safety gate, the fast-forward, the dependency sync, the test gate and the rollback.
    What it did not have was a door from a terminal — it was reachable from the Settings
    panel and from a background watcher, and nowhere else. On a headless box, which is
    exactly where a standing install quietly falls behind, "update it" meant reading the
    source to find out what the panel would have called.

    Checking is the default and it changes nothing. Installing is `--apply`, because a
    pull that rewrites the code answering the user's turns is not something to do
    because they typed a bare verb.
    """
    from . import config as cfgmod
    from . import updates as upd

    cfg = cfgmod.load_config()
    root = upd.install_dir()

    if getattr(args, "rollback", False):
        # the way back from the last update: the same function the Settings button calls
        last = upd.last_update(root)
        if not last:
            print("  nothing to roll back: the code here is not the result of the last "
                  "update this machine installed")
            return 1
        print(f"  the last update: {last.get('from_version') or last['from'][:8]} → "
              f"{last.get('to_version') or last['to'][:8]}"
              + (f" (switched from '{last['from_branch']}')" if last.get("from_branch")
                 and last.get("from_branch") != last.get("to_branch") else ""))
        if not (getattr(args, "yes", False) or _confirm("roll it back?")):
            print("  stopped, nothing changed")
            return 1
        res = asyncio.run(upd.rollback(cfg, log=lambda m: print(f"  {m}")))
        if not res.get("ok"):
            print(f"✗ {res.get('error')}")
            return 1
        cfgmod.save_config(cfg)
        print(f"✓ rolled back {res['from']} → {res['to']} on '{res['branch']}'"
              + (f", version {res['version']}" if res.get("version") else ""))
        if args.no_restart:
            print("  load it:  bento service restart")
            return 0
        from . import desktop
        started, msg = desktop.service_restart()
        print(f"  {msg}")
        return 0 if started else 1

    # Where updates come from is a setting, so a fork under test is followed by
    # the watcher and Settings too — not only by this one invocation.
    if getattr(args, "official", False):
        src = upd.set_source(cfg, upd.DEFAULT_REPO, upd.DEFAULT_BRANCH)
        cfgmod.save_config(cfg)
        print(f"  updates now track the official repository: {src['repo']} @ {src['branch']}")
    elif getattr(args, "repo", None) or getattr(args, "branch", None):
        try:
            src = upd.set_source(cfg, getattr(args, "repo", None), getattr(args, "branch", None))
        except ValueError as e:
            print(f"✗ {e}")
            return 2
        cfgmod.save_config(cfg)
        print(f"  updates now track github.com/{src['repo']} @ {src['branch']}"
              + (f"  (git remote '{src['remote']}')" if src["remote"] != "origin" else ""))

    state = asyncio.run(upd.check(cfg, force=True))
    cfgmod.save_config(cfg)          # check() stamps last_check on the conf dict
    remote = state.get("remote") or "origin"
    tracked = f"{remote}/{state.get('tracks')}"

    from . import versioning as _vmod
    print(f"Bento Box AI {_vmod.label() or upd.current()}")
    print(f"  checkout:  {root or '(not a git checkout — installed some other way)'}")
    print(f"  source:    github.com/{state.get('repo') or upd.DEFAULT_REPO} @ {state.get('tracks')}"
          + ("" if remote == "origin" else f"  — a fork; `bento update --official` goes back"))
    print(f"  branch:    {state.get('on_branch') or '(unknown)'}"
          + (f"  → updates track '{state.get('tracks')}'"
             if state.get("mismatch") else "  (the branch updates track)"))
    if state.get("ahead"):
        # Somebody's own commits. Worth naming: it is the other half of "I pushed
        # and nothing happened" — the code is here, it is just not upstream.
        print(f"  ahead:     {state['ahead']} commit(s) of your own, not on {tracked}")

    # An error is not a reason to stop reporting: the version file may be
    # unreachable while git knows exactly how far behind this copy is, and vice
    # versa. Print what is known, then the failure.
    if state.get("error"):
        print(f"\n! {state['error']}")

    last = upd.last_update(root) if root else None
    if last:
        print(f"  last update: {last.get('from_version') or last['from'][:8]} → "
              f"{last.get('to_version') or last['to'][:8]}, "
              f"{time.strftime('%d %b %H:%M', time.localtime(last.get('at') or 0))}"
              f" · take it back: bento update --rollback")
    if not state.get("update_available"):
        if state.get("mismatch"):
            print(f"\n✓ up to date with {tracked} — but this checkout is "
                  f"on '{state.get('on_branch')}', so commits you pushed to another branch "
                  f"will never show up here")
        else:
            print(f"\n✓ up to date with {tracked} "
                  f"(published version {state.get('latest') or 'unknown'})")
        if getattr(args, "apply", False):
            # nothing to take here, but the server may run from another copy, or never have
            # loaded this one: `--apply` goes on to that, it does not stop at the check
            from . import desktop
            st = desktop.running_state()
            if st.get("other") or st.get("stale"):
                return _load_update(args, cfg, moved=False)
        _served_behind(tracked)
        return 0 if not state.get("error") else 1

    # Two different pieces of news. A version bump is a release; commits waiting on
    # the tracked branch are the code, and between releases only the second moves —
    # printing "0.2.0 is available (you have 0.2.0)" is how this said nothing.
    if state.get("latest") and upd.is_newer(state["latest"], upd.current()):
        print(f"\n▲ {state['latest']} is available (you have {upd.current()})")
        for e in upd.entries(state.get("notes") or "", limit=3):
            if e.get("title"):
                print(f"\n  {e['title']}")
            for line in (e.get("body") or "").splitlines()[:6]:
                if line.strip():
                    print(f"    {line.strip()[:100]}")
    else:
        n = state.get("behind") or 0
        # The number in VERSION moves only at a release; the code moves every
        # push. "Same version" was read as "nothing new" — say what it means.
        print(f"\n▲ {n} change{'s' if n != 1 else ''} waiting on {tracked} — "
              f"newer code, still published as {upd.current()} (the version moves with the "
              f"next bump; the build hash shows the code moved)")

    # The changelog nobody maintains by hand: the commits themselves, already
    # fetched by the check rather than fetched a second time here.
    waiting = state.get("commits") or []
    if waiting:
        print(f"\n  {len(waiting)} change{'s' if len(waiting) != 1 else ''} waiting:")
        for c in waiting:
            print(f"    {c['hash']}  {c['title'][:88]}")

    # Whether it COULD be installed is worth saying even on a bare check: a machine
    # with local edits or on the wrong branch will refuse at `--apply`, and finding
    # that out now beats finding it out halfway through an upgrade you scheduled.
    # A rewritten lockfile or a rebuilt UI bundle is this machine's doing, not
    # the user's: it is put back, said once, and never a reason to ask to stash.
    # (This is what made `bento update` ask to stash on every run: its own
    # `uv sync` rewrote uv.lock, and the next check found "1 uncommitted change".)
    for path in upd.restore_derived():
        print(f"  restored {path} — rewritten by this machine, not one of your edits")
    # The new options are passed only when used, so every older caller — and
    # every fake in the tests — keeps the shape it had.
    sw = bool(getattr(args, "switch", False))
    ok, why = upd.can_apply(cfg, switch=True) if sw else upd.can_apply(cfg)
    stashed = ""
    if not ok:
        # "1 uncommitted change(s)" and a full stop is a dead end: the one thing
        # the user needs — WHICH file, and what to do about it — is the thing the
        # refusal did not say, so every hit meant leaving the command and running
        # git by hand. Name them, then offer the one answer that loses nothing.
        dirty = upd.own_changes()
        if not dirty:
            print(f"\n✗ cannot install it here: {why}")     # wrong branch, no git, …
            return 1
        print(f"\n! this checkout has {len(dirty)} uncommitted change"
              f"{'s' if len(dirty) != 1 else ''} of your own:")
        for c in dirty:
            print(f"    {c['code']:<2}  {c['path']}")
        print(f"\n  Updating would pull on top of them. Stashing parks them in the "
              f"repository first —\n  nothing is discarded, and `git stash pop` brings "
              f"them straight back afterwards.")
        if not (getattr(args, "stash", False) or _confirm("stash them and install the update?")):
            # A no is a full answer: say what was NOT done, and leave the two ways
            # out that do not involve this command.
            print("\n  stopped — nothing was stashed, pulled or restarted.")
            print("  commit or stash them yourself, then:  bento update --apply")
            return 1
        okz, msg = upd.stash_local()
        print(f"\n  {msg}")
        if not okz:
            return 1
        stashed = msg
        ok, why = upd.can_apply(cfg, switch=True) if sw else upd.can_apply(cfg)
        if not ok:
            print(f"\n✗ still cannot install it here: {why}")
            return 1
        # Answering that prompt IS the instruction to install — asking again for
        # `--apply` after somebody typed 'y' to "install the update?" would be the
        # same dead end with an extra step.
        args.apply = True

    if not getattr(args, "apply", False):
        print(f"\n  install it:  bento update --apply")
        return 0

    # Work parked at the start of this command is the easiest thing in the world to
    # forget, and whoever forgets it concludes the update ate their edits. So it is
    # said again on the way out — on EVERY way out, including the two that fail:
    # a rolled-back update with a silent stash behind it is the worst version of this.
    def parked() -> None:
        if stashed:
            print(f"\n  your parked changes: {stashed.split('with: ')[-1]}")

    print()
    extra = {"switch": True} if sw else {}
    if getattr(args, "allow_unsigned", False):
        extra["allow_unsigned"] = True      # a person's word, for a machine with a release key pinned
    level = "none" if args.no_tests else (getattr(args, "tests", "") or "quick")
    result = asyncio.run(upd.apply(cfg, run_tests=level,
                                   log=lambda m: print(f"  {m}"), **extra))
    if not result.get("ok"):
        print(f"✗ {result.get('error')}")
        parked()
        return 1
    if result.get("unchanged"):
        print("✓ already at the newest commit — nothing changed")
        parked()
        from . import desktop
        st = desktop.running_state()
        if not st.get("other") and not st.get("stale"):
            return 0
        # this copy is current, the one the server runs may not be, or the server never
        # restarted into it: fall through to it
    if result.get("switched"):
        print(f"  switched from '{result['switched']}' to '{state.get('tracks')}'")
    was = upd.current()
    if not result.get("unchanged"):
        now = result.get("version") or "?"
        print(f"✓ updated {result['from']} → {result['to']} "
              f"({result['files']} files, from {result.get('source') or tracked})")
        # The number a person reads, before and after — read from disk AFTER the pull,
        # because this process imported the old one. Same number means the changes
        # landed without a release bump (a push the version workflow has not caught up
        # with yet), and saying so beats letting it read as "nothing happened".
        print(f"  version {was} → {now} (build {result['to']})" if now != was else
              f"  version {now}, build {result['from']} → {result['to']} — new code under the "
              f"same number; the next release moves it")
        # What actually landed. Printed after the fact as well as before it, because
        # an unattended update (a watcher, a cron line) is one nobody read the preview
        # of — this is the only place that machine's operator ever sees what changed.
        for c in (result.get("changes") or []):
            print(f"    {c['hash']}  {c['title'][:88]}")
        parked()

    return _load_update(args, cfg, moved=not result.get("unchanged"))


def _load_update(args, cfg, moved: bool) -> int:
    """Bring the copy the server runs up to date, then load what changed with one restart.

    Its own function because `--apply` reaches it two ways: after this copy took an update,
    and when this copy had nothing to take. The second used to stop at the check and print
    "update that copy too: bento update --apply", which was the command just run."""
    from . import updates as upd
    # An update that has not been loaded is a half-state: the files on disk and the
    # process answering turns disagree, and nothing on screen says which one you are
    # talking to. `apply()` deliberately leaves this to its caller — in the HTTP path
    # the response has to reach the browser first. Here there is no such constraint.
    # The server may run from another checkout than this command (a systemd drop-in
    # pointing at a development tree): that is the copy the person sees, so it is
    # updated too, by its own code, before the one restart.
    from . import desktop
    other = desktop.served_root()
    other_failed = ""
    if other:
        print(f"\n  Bento runs from {other}, not from this copy; updating that one too")
        head = lambda: subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(other),
                                      capture_output=True, text=True).stdout.strip()
        before = head()
        py = other / ".venv" / "bin" / "python"
        exe = str(py if py.exists() else sys.executable)
        level = "none" if args.no_tests else (getattr(args, "tests", "") or "quick")
        # That copy may be older than this one and know only --no-tests; then a quick check
        # is the start-up its own update does, rather than the whole suite.
        knows = "--tests" in subprocess.run([exe, "-m", "agentos", "update", "--help"], cwd=str(other),
                                            capture_output=True, text=True).stdout
        tests = ["--tests", level] if knows else (["--no-tests"] if level != "full" else [])
        cmd = [exe, "-m", "agentos", "update", "--apply",
               "--no-restart"] + tests + (
                   ["--allow-unsigned"] if getattr(args, "allow_unsigned", False) else [])
        # That copy updates itself with ITS OWN code, which may be too old to fetch any way
        # but its remote's. Tried from here first: when only HTTPS gets through, the same
        # road is handed to it in the environment, and nothing in its checkout is rewritten.
        _, how, road = upd.fetch_env(cfg, other, upd.remote_name(cfg), upd.conf(cfg).get("branch") or upd.DEFAULT_BRANCH)
        if road:
            print(f"  {how}")
        rc = subprocess.run(cmd, cwd=str(other), env={**os.environ, **road} if road else None).returncode
        if rc:
            # Said last as well as here: the line above scrolls away under the restart, and
            # this copy's "updated" read as the desktop's (reported as "the backend worked,
            # the front end shows the error")
            other_failed = f"{other} (the copy Bento runs) was not updated: see the ✗ above"
            print(f"✗ {other} could not be updated (exit {rc}); the server keeps running it as it is")
        moved = moved or head() != before
    if not moved and desktop.running_state().get("stale"):
        # nothing new to fetch, but the process answering started before the code it
        # runs from last changed: an update that was pulled and never loaded
        print("  the server started before this code arrived, so it still runs the code from before")
        moved = True
    if not moved:
        if other_failed:
            print(f"\n✗ {other_failed}")
        return 1 if other_failed else 0   # nothing new anywhere: restarting for nothing is noise
    if args.no_restart:
        print("  load it:  bento service restart")
        if other_failed:
            print(f"\n✗ {other_failed}")
        return 1 if other_failed else 0
    started, msg = desktop.service_restart()
    print(("✓ " if started else "✗ ") + msg)
    if other_failed:
        print(f"\n✗ {other_failed}")
    _update_news(other)
    return 0 if started and not other_failed else 1


def _update_news(other) -> None:
    """After an update, what is new to set up here (the registry sign-in), asked once.

    A fresh process from the updated checkout: this one imported the code from before
    the pull. Only with a person at the terminal; a cron line or a service is told the
    command instead."""
    root = other or Path(__file__).resolve().parent.parent
    py = Path(root) / ".venv" / "bin" / "python"
    cmd = [str(py if py.exists() else sys.executable), "-m", "agentos", "setup", "--news"]
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("  new to set up here, if anything:  bento setup --news")
        return
    # On a machine with accounts, what is new is somebody's: `setup --news` asks whose
    # and stopped the update's last line on "a command has to say whose". Only the
    # person can say, so the command is named with the accounts rather than run.
    who = os.environ.get("AGENTOS_USER", "").strip()
    try:
        from . import users as usersmod
        people = usersmod.list_users() if usersmod.enabled() else []
    except Exception:
        people = []
    if len(people) > 1 and not who:
        names = ", ".join(p["name"] for p in people)
        print(f"  new to set up here, if anything:  bento setup --news --user NAME  ({names})")
        return
    if who:
        cmd += ["--user", who]
    try:
        subprocess.run(cmd, cwd=str(root), timeout=900)
    except Exception as e:
        print(f"  could not offer what is new ({type(e).__name__}): bento setup --news")


def _service_cli(args) -> int:
    """`bento service …` — the background server, on whatever supervisor this
    machine has.

    Everything here goes through `desktop.service_*`, which is where the systemd /
    launchd / no-supervisor difference lives. This function only prints, and the
    thing it works hardest to print is WHICH of the three just happened: "stopped"
    means something different on a machine that will bring it back at boot than on
    one that will not, and a user cannot see which they have from the outside.
    """
    from . import desktop

    action = getattr(args, "action", "status")

    if action == "status":
        st = desktop.service_status()
        mark = "✓" if st["answering"] else ("!" if st["running"] else "·")
        where = {
            "systemd": "systemd user service",
            "launchagent": "launchd LaunchAgent",
            "startup": "Windows Startup entry",
            "none": "not installed as a service",
        }[st["manager"]]
        print(f"Bento background server")
        print(f"  {mark} {st['detail']}")
        print(f"  supervisor:  {where}"
              + (f"  (pid {st['pid']})" if st["pid"] else ""))
        if st["enabled"] is not None:
            print(f"  at boot:     {'yes' if st['enabled'] else 'no'}")
        if st["answering"]:
            where = desktop.where_it_answers(st["port"])
            print(f"  port {st['port']}:   answering — {where[0]}")
            for extra in where[1:]:
                print(f"               {extra}")
        else:
            print(f"  port {st['port']}:   nothing listening")
        # The disagreement is the interesting case, so name it rather than leaving
        # two lines that quietly contradict each other.
        if st["running"] and not st["answering"]:
            print("\n  ! the supervisor thinks it is up but the port is silent —"
                  "\n    that is a crash loop or a wedged startup:  bento service logs")
        if not st["installed"] and st["answering"]:
            print("\n  · started by hand, so a reboot loses it:  bento service install")
        # Which copy, because two checkouts on one machine is how "updated, but the
        # phone shows the old one" happened: each copy was right about itself.
        try:
            from . import versioning as _v
            runs, proc = desktop.service_runs(), desktop.server_process(st["port"])
            mine = Path(desktop.__file__).resolve().parent.parent
            if runs.get("root"):
                print(f"  service runs: {runs['root']} ({_v.label(runs['root'])})")
            for d in runs.get("dropins", []):
                print(f"  drop-in:      {d['path']} sets {', '.join(d['keys'])}")
            if proc:
                print(f"  port runs:    {proc['root']} ({_v.label(proc['root'])})")
            if proc and proc["root"] != mine or runs.get("root") and runs["root"] != mine:
                print(f"  this copy:    {mine} ({_v.label(mine)})")
                print("\n  ! the server is another copy than this one. Serve this one:  bento service here")
        except Exception:
            pass
        return 0 if st["answering"] else 1

    if action == "here":
        plan = desktop.here_plan()
        if plan["refused"] or not plan["steps"]:
            ok, msg = desktop.serve_here(plan)
            print(("✓ " if ok else "✗ ") + msg)
            return 0 if ok else 1
        print(f"To make port {plan['port']} run this copy ({plan['mine']}):")
        for _, _, words in plan["steps"]:
            print(f"  · {words}")
        if not args.yes:
            if not sys.stdin.isatty():
                print("\nNothing changed. Run it again with --yes, or from a terminal.")
                return 1
            if input("\nGo ahead? [y/N] ").strip().lower() not in ("y", "yes"):
                print("Nothing changed.")
                return 1
        ok, msg = desktop.serve_here(plan)
        print(("✓ " if ok else "✗ ") + msg)
        return 0 if ok else 1

    if action == "install":
        desktop.install(autostart=True, open_at_login=not args.no_login)
        return 0

    fn = {"start": desktop.service_start,
          "stop": desktop.service_stop,
          "restart": desktop.service_restart,
          "uninstall": desktop.service_uninstall}.get(action)
    if fn:
        ok, msg = fn()
        print(("✓ " if ok else "✗ ") + msg)
        return 0 if ok else 1

    if action == "logs":
        ok, msg = desktop.service_logs(lines=args.lines, follow=args.follow)
        if msg:
            print(msg)
        return 0 if ok else 1
    return 2


def _restart_cli(args) -> int:
    """`bento restart` — ask the running server to restart itself.

    Deliberately NOT `desktop.restart_service()` called here. That function's last
    resort is re-exec'ing the current process, which is right inside the server and
    wrong in a CLI: it would leave the stale server holding the port and start a
    second one beside it, sharing the database. The server is the only process that
    can correctly replace the server, so this asks it to.

    A server that is not running is not an error worth a traceback — it is somebody
    who wanted AgentOS running, so say the command that starts it.
    """
    import json as _json
    import urllib.error
    import urllib.request

    from . import config as cfgmod

    cfg = cfgmod.load_config()
    port = args.port or cfg.get("port", 8321)
    base = f"http://127.0.0.1:{port}"
    try:
        req = urllib.request.Request(base + "/api/restart", method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            res = _json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            # The one case this command cannot fix by itself, and the case it was
            # written for: a server running code older than the route it is being
            # asked for. Nothing on the wire can restart it, so print the two things
            # needed to do it by hand rather than a bare 404 — which reads as "the
            # restart failed" when the truth is "this server has never heard of it".
            print(f"This server predates `bento restart` (no /api/restart on {base}),\n"
                  "  which is itself a sign it is running old code. Stop it by hand:")
            pid = _pid_on_port(port)
            print(f"    kill {pid} && bento serve" if pid
                  else "    stop the terminal running it, then:  bento serve")
            return 1
        print(f"✗ the server refused the restart: {e.code} {e.reason}")
        return 1
    except Exception:
        # No server on the port. `_port_free` tells the two cases apart: something
        # else holding it is a different problem from nothing holding it, and
        # "start it with X" would be wrong advice for the first.
        if _port_free("127.0.0.1", port):
            print(f"Bento is not running on {base}.\n  start it:  bento serve")
        else:
            print(f"Something holds {base} but it is not answering as Bento.\n"
                  f"  check it:  bento doctor")
        return 1

    how = (res or {}).get("how", "process")
    print({
        "launchagent": "✓ restarting — launchd owns the server, so it comes back by itself",
        "systemd": "✓ restarting — systemd owns the server, so it comes back by itself",
    }.get(how, "✓ restarting the server process (started by hand, so it is not "
                "supervised — if it does not come back, run `bento serve`)"))
    print(f"  {base}  — give it a few seconds")
    return 0


def _space_cli(args):
    from . import config as cfgmod
    from . import spaces as spacemod
    cfg, store = _open_store(getattr(args, "user", ""))

    if args.new:
        sid = store.create_space(args.new, description=args.about)
        if not sid:
            print("a space needs a name")
            return
        spacemod.set_active(cfg, "tui", sid)
        cfgmod.save_config(cfg)
        print(f"✓ created '{args.new}' and this terminal is now working in it")
        return

    if args.none:
        spacemod.set_active(cfg, "tui", "")
        cfgmod.save_config(cfg)
        print("✓ this terminal works everywhere (the shared scope)")
        return

    if args.name:
        row = store.get_space(args.name)
        if not row:
            names = ", ".join(s["name"] for s in store.list_spaces()) or "(none)"
            print(f"no space called '{args.name}'. Known spaces: {names}")
            print("  create one with:  agentos space --new '<name>' --about '<one line>'")
            sys.exit(2)
        spacemod.set_active(cfg, "tui", row["id"])
        cfgmod.save_config(cfg)
        print(f"✓ this terminal is working in '{row['name']}'")
        return

    active = (cfg.get("spaces") or {}).get("active", {}).get("tui", "")
    rows = store.list_spaces()
    print(f"this terminal works in: {spacemod.label(store, active)}")
    print("  (a space sees its own memory and facts PLUS everything true everywhere)\n")
    if not rows:
        print("  no spaces yet — everything is shared.")
        print("  agentos space --new 'Q3 launch' --about 'the launch, its people and copy'")
        return
    for s in rows:
        mark = "*" if s["id"] == active else " "
        print(f" {mark} {s['name'][:24]:<24} {(s.get('description') or '')[:52]}")
    print("\n  agentos space '<name>'   ·   agentos space --none")


def _timeline_cli(args):
    cfg, store = _open_store(getattr(args, "user", ""))
    active = (cfg.get("spaces") or {}).get("active", {}).get("tui", "")
    since = _since_secs(args.since)
    rows = store.timeline(space=active, kind=args.kind,
                          since=(time.time() - since) if since else 0.0,
                          limit=args.limit)
    if not rows:
        print(f"nothing on the timeline for the last {args.since}.")
        return
    day = ""
    for e in rows:
        d = time.strftime("%A %d %B", time.localtime(e["ts"]))
        if d != day:
            day = d
            print(f"\n{d}")
        print(f"  {time.strftime('%H:%M', time.localtime(e['ts']))}  "
              f"[{e['kind']}] {e['title']}")


def _assets_cli(args):
    import subprocess

    from . import assets as assetmod
    cfg, store = _open_store(getattr(args, "user", ""))
    active = (cfg.get("spaces") or {}).get("active", {}).get("tui", "")

    if args.action in ("path", "open", "rm"):
        if not args.id:
            print(f"agentos assets {args.action} <id>")
            sys.exit(2)
        row = store.asset_get(args.id)
        if not row:
            print(f"no asset with id {args.id}")
            sys.exit(2)
        if args.action == "rm":
            assetmod.delete(store, args.id)
            print(f"✓ deleted {args.id}")
            return
        path = assetmod.path_of(row)
        if not path:
            print(f"the file behind {args.id} is missing from disk")
            sys.exit(1)
        if args.action == "path":
            print(path)
            return
        # A terminal cannot show a picture. Where there is a display, hand it to
        # the desktop; where there is not, say so and print the path — which is
        # the useful thing over SSH anyway.
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            subprocess.Popen(["xdg-open", str(path)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"opened {path} on this machine's display")
        else:
            print(f"no display on this session, so nothing can be shown here.\n{path}")
        return

    rows = store.asset_list(kind=args.kind, space=active, limit=200)
    cap = assetmod.capability()
    if not rows:
        print("no assets yet." if not args.kind else f"no {args.kind} assets.")
    for r in rows:
        size = f"{(r.get('bytes') or 0)//1024} KB"
        extra = f" {r['duration']:.0f}s" if r.get("duration") else ""
        print(f"{r['id']}  {r['kind']:<6} {size:>9}{extra:<6}  "
              f"{(r.get('title') or '')[:38]:<38} {r.get('source') or ''}")
    if not cap["ffmpeg"]:
        print(f"\n{cap['why']}")
        print(f"  the '{cap['component']}' component would fix it "
              f"(offered in Settings → Components, licence in view)")


def _grants_cli(args):
    """`bento grants` — the Permissions app's grants, from a terminal.

    Straight to the database, so it works with the server down; a running server sees
    the change at once (the gate's cache watches for writes from other processes).
    Every change is a ledger row, written by the store itself like the desktop's."""
    _, store = _open_store(getattr(args, "user", ""))
    act = args.action

    def who(g):
        return g["principal_kind"] + (f":{g['principal_id']}" if g["principal_id"] else "")
    if act == "list":
        kind, _, pid = (args.who or "").partition(":")
        rows = store.list_grants(kind, pid, include_revoked=bool(args.all))
        if not rows:
            print("no grants" + (" for " + args.who if args.who else ""))
            return
        now = time.time()
        for g in rows:
            exp = g.get("expires_at")
            when = ("" if not exp else
                    " · expired" if exp <= now else
                    f" · until {time.strftime('%d %b %H:%M', time.localtime(exp))}")
            gone = " · revoked" if g.get("revoked_at") else ""
            scope = f" · on {g['surfaces']}" if (g.get("surfaces") or "*") != "*" else ""
            ref = str(g.get("source_ref") or "")
            chat = " · one chat" if ref.startswith("conv:") else ""
            print(f"  {g['id']}  {g['effect']:<5} {who(g):<24} {g['action']:<14} "
                  f"{g['resource'][:48]}{scope}{when}{chat}{gone}  ({g.get('source') or 'user'})")
        print("\n  bento grants revoke <id>   ·   bento grants allow|deny <who> <action> <resource>")
        return
    if act == "why":
        _grants_why(args)
        return
    if act == "revoke":
        if not args.who:
            print("say which: bento grants revoke <id>")
            sys.exit(2)
        ok = store.revoke_grant(args.who)
        print("✓ revoked" if ok else f"✗ no live grant with id {args.who}")
        if not ok:
            sys.exit(1)
        return
    if act in ("allow", "deny"):
        if not (args.who and args.what and args.resource):
            print(f"say who, what and on what: bento grants {act} subagent:researcher "
                  f"fs.write 'fs:~/reports/*'")
            sys.exit(2)
        kind, _, pid = args.who.partition(":")
        if kind not in ("user", "app", "subagent", "flow", "team", "peer", "*"):
            print(f"✗ '{kind}' is not a kind of principal (user, app, subagent, flow, team, peer)")
            sys.exit(2)
        exp = time.time() + float(args.hours) * 3600 if args.hours else None
        gid = store.add_grant(kind, pid, args.what, args.resource, effect=act, source="user",
                              note=f"written from a terminal", expires_at=exp,
                              surfaces=args.surfaces or "*")
        print(f"✓ {act} {args.who} {args.what} {args.resource}"
              + (f" for {args.hours:g}h" if args.hours else "") + f"  ({gid})")
        return


def _grants_why(args):
    """`bento grants why <who> <tool> [detail]` — the Permissions app's Flow tab: a
    pretend call walked through the gate on the running server, step by step. Nothing
    runs and nothing is recorded. It needs the server, because the gate it asks is the
    one in that process (its grants cache, its hands, its channels)."""
    cfg, _ = _open_store(getattr(args, "user", ""))
    port = int(cfg.get("port") or 8321)
    if not (args.who and args.what):
        print("say who and which tool: bento grants why subagent:researcher run_command 'git push'")
        sys.exit(2)
    if not _server_answers(port):
        print("✗ Bento is not running here, and the gate lives in the server. Start it with `bento serve`.")
        sys.exit(1)
    kind, _, pid = args.who.partition(":")
    r = _api_call(port, "/api/policy/trace", "POST",
                  {"principal_kind": kind, "principal_id": pid, "tool": args.what,
                   "detail": args.resource, "surface": args.surface,
                   "after_web": bool(args.after_web)})
    if r.get("error"):
        print(f"✗ {r['error']}")
        sys.exit(1)
    print(f"  {args.who} → {args.what} {args.resource}".rstrip())
    print(f"  asks for {r['action']} on {r['resource']} · risk {r['risk']} · via {args.surface}\n")
    mark = {"passed": "✓", "decided": "●", "skipped": "·"}
    for st in r["steps"]:
        line = f"  {mark[st['state']]} {st['label']:<20}"
        if st["state"] == "decided":
            line += f" → {r['effect'].upper()}"
        print(line)
    print()
    if r.get("reason"):
        print(f"  {r['reason']}")
    g = r.get("grant")
    if g:
        print(f"  rule {g['id']}: {g['effect']} {g['action']} {g['resource']} ({g.get('source') or 'user'})")


def _fetch_allow_cli(args):
    """The terminal's face of Settings → Permissions → Local addresses (netguard.py). A person at
    the machine's own terminal: no agent tool reaches this list."""
    from . import config as cfgmod
    from . import netguard
    cfg = cfgmod.load_config()
    sec = cfg.setdefault("security", {})
    have = list(sec.get(netguard.CONFIG_KEY) or [])
    if args.allow:
        clean, why = netguard.clean_entry(args.allow)
        if why:
            print(f"✗ {why}")
            sys.exit(1)
        have = [*have, clean] if clean not in have else have
    if args.disallow:
        have = [h for h in have if h != args.disallow.strip().lower()]
    if args.allow or args.disallow:
        sec[netguard.CONFIG_KEY] = have
        cfgmod.save_config(cfg)
        print("Saved. Restart Bento if it is running, so it keeps this list.")
    print("\n".join(have) if have else "No local addresses are allowed. Fetches reach public addresses only.")


def _server_up() -> bool:
    """Does a server answer for this home? It is what's watching, and the terminal has no other
    way to ask: its own process isn't the server."""
    from . import desktop
    return desktop.served_home_matches()


def _integrity_person(args, phrase: str, what: str) -> bool:
    """The door only a person goes through: a real terminal, not one Bento started, and a typed
    phrase. On a machine with a signing key the record needs the key as well (integrity.seal)."""
    from . import integrity
    why = integrity.person_problem()
    if why:
        print(f"✗ {why}")
        return False
    print(what)
    try:
        got = input(f"  Type {phrase} to go on: ").strip()
    except (EOFError, KeyboardInterrupt):
        got = ""
    if got != phrase:
        print("  Stopped. Nothing changed.")
        return False
    return True


def _integrity_cli(args):
    """`bento integrity`: status, seal, accept, dev, keygen, trust, sign-release, lock, unlock.
    The watcher itself is the server's; these work with the server down, and read the same files."""
    from . import integrity
    from . import updates as upd
    root = Path(args.root).resolve() if args.root else None
    if root is None:
        from . import desktop
        root = desktop.served_root() or integrity.code_root()   # the copy the service really runs
    act = args.action
    if act == "status":
        st = integrity.status(root)
        st["watching"] = _server_up()
        st["line"] = integrity.line(st)
        if args.json:
            print(json.dumps(st, indent=2))
            return 0
        print(f"  {st['line']}")
        if st["held"]:
            from . import holdclear
            pic = holdclear.picture(root)
            print(f"  what it is: {pic['words']}")
            print("  more: bento integrity changes" + ("" if pic["kind"] != holdclear.UNKNOWN else
                                                       ". Accepting from a phone or Settings needs the authenticator code"))
        print(f"  code: {st['root']}")
        if st["state"] == "changed":
            print("  differs from the record: " + ", ".join(st["changed"][:8]))
        print("  signed by: " + ({"signed": "your key", "release": f"release key {(st['update'] or {}).get('key_id')}"}
                                 .get(st["signed"], "nobody. This record is unsigned, so a process running as this "
                                      "user could rewrite it.")))
        leds = integrity.verify_ledgers(full=True)
        broke = [v for v in leds if not v.get("ok")]
        print("  ledger: " + (f"changed. {broke[0].get('reason')} at row {broke[0].get('at_seq')}" if broke else
                              f"intact, {sum(int(v.get('checked') or 0) for v in leds)} rows checked"))
        print("  locked: " + ("yes, this user can't write the code" + (
            f". {st['open_parents'][0]} is still yours, so whoever runs as you can rename what's in it"
            if st["open_parents"] else "") if st["locked"] else
            "no. Whoever runs as this user can change it. bento integrity lock is the real boundary."))
        return 0 if not st["held"] else 1
    if act == "changes":
        from . import holdclear
        print(holdclear.changes(root=root))
        return 0
    if act in ("undo", "reset"):
        # Put the watched code back to its commit and let the agents run again: one command for
        # "an agent edited Bento, take it back". Changed and new files are copied aside first.
        from . import holdclear
        plan = holdclear.undo_plan(root)
        if plan["why"]:
            print(f"  {plan['why']}")
            return 0 if plan["why"] == "Nothing is held." else 1
        head = [f"  Code: {root}"]
        if plan["restore"]:
            head.append("  Put back as they are in the commit:")
            head += [f"    {r}" for r in plan["restore"][:20]]
        if plan["set_aside"]:
            head.append("  New files, moved aside:")
            head += [f"    {r}" for r in plan["set_aside"][:20]]
        head.append(f"  A copy of each goes to {integrity._home() / holdclear.ASIDE}/ first.")
        if not _integrity_person(args, "undo", "\n".join(head)):
            return 1
        got = holdclear.undo("the terminal", "terminal", root)
        if not got["done"]:
            print(f"✗ {got['why']}")
            return 1
        print(f"✓ Put back. The copies are in {got['aside']}.")
        if got["released"]:
            print("  The agents can run again within a minute.")
        else:
            print(f"  {got['why']}")
        if plan["left"]:
            print("  Not watched, so left as they are: " + ", ".join(plan["left"][:6])
                  + (f" and {len(plan['left']) - 6} more" if len(plan["left"]) > 6 else ""))
        return 0 if got["released"] else 1
    if act == "code":
        # The authenticator code an unknown change needs before a phone or Settings may accept it.
        from . import holdclear
        if not _integrity_person(args, "code", "  This makes the authenticator code that accepting an unknown "
                                 "change from a phone or Settings needs." + ("\n  It replaces the one set up now."
                                                                           if holdclear.code_set() else "")):
            return 1
        try:
            got = holdclear.new_code()
        except Exception as e:  # noqa: BLE001
            print(f"✗ The vault couldn't keep it: {e}")
            return 1
        from . import qr
        key = " ".join(got["secret"][i:i + 4] for i in range(0, len(got["secret"]), 4))
        print("✓ Shown once. On your phone, in an authenticator app (Google Authenticator, Microsoft")
        print("  Authenticator, Authy, 1Password…), tap + and scan this:\n")
        print(qr.text(got["uri"]))
        print("\n  No camera? Choose \"Enter a setup key\", type this key and pick time-based:")
        print(f"  {key}")
        print("  Then use the 6 digits it shows to accept a change in Settings or from your phone.")
        return 0
    if act in ("seal", "accept"):
        phrase = integrity.SEAL_PHRASE if act == "seal" else integrity.ACCEPT_PHRASE
        entry = integrity.record_for(root)
        now = integrity.hash_tree(root)
        verdict = integrity.judge(entry, now)
        held = integrity.held()
        head = [f"  Code: {root} ({len(now)} files)"]
        names = list((held or {}).get("files") or []) + [c for c in verdict["changed"] if c not in ((held or {}).get("files") or [])]
        if names:
            head.append("  This will be taken as correct:")
            head += [f"    {n}" for n in names[:20]]
            if len(names) > 20:
                head.append(f"    and {len(names) - 20} more")
        elif act == "accept":
            head.append("  Nothing differs from the record.")
        if act == "accept" and not held and verdict["state"] in ("match", "none"):
            print("  Nothing to accept: agents aren't held.")
            return 0
        if not _integrity_person(args, phrase, "\n".join(head)):
            return 1
        try:
            integrity.seal(root, key_path=args.key or None, by=act)
        except (ValueError, OSError) as e:
            print(f"✗ {e}")
            return 1
        print("✓ " + ("Sealed" + (", signed." if args.key else ", unsigned. Any process running as this user could "
                                  "rewrite it. bento integrity keygen makes a key that stays off this machine.")
                      if act == "seal" else "Accepted. The server lets agents run within a minute."))
        return 0
    if act == "dev":
        turn = (args.value or "").lower()
        if turn not in ("on", "off"):
            print("  bento integrity dev on|off")
            return 2
        said = ("  On this checkout, changed code will only warn. That includes a change an agent makes."
                if turn == "on" else "  Changed code will stop the agents again.")
        if not _integrity_person(args, "dev " + turn, said):
            return 1
        try:
            integrity.seal(root, key_path=args.key or None, by="seal", dev=turn == "on")
        except (ValueError, OSError) as e:
            print(f"✗ {e}")
            return 1
        print(f"✓ Development mode is {turn} for {root}.")
        return 0
    if act == "keygen":
        out = args.value or args.key
        if not out:
            print("  bento integrity keygen <path>. Choose a path on a USB stick or another machine.")
            return 2
        target = Path(out).expanduser()
        try:
            path, key_id, pub = integrity.keygen(target)
        except (OSError, FileExistsError) as e:
            print(f"✗ {e}")
            return 1
        print(f"✓ Private key: {path}\n  Public key:  {pub}\n  Key id:      {key_id}")
        with contextlib.suppress(OSError):
            if os.stat(path).st_dev == os.stat(integrity._home()).st_dev:
                print("  ! That is on this machine's disk. Move it somewhere else: a signature only means "
                      "something if this machine can't make one.")
        print(f"  To seal with it here:   bento integrity trust {pub}")
        print(f"  To sign releases, pin it in agentos/updates.py:  SIGNING_KEYS = {{\"{key_id}\": \"{pub}\"}}")
        return 0
    if act == "trust":
        if not args.value:
            print("  bento integrity trust <public key>")
            return 2
        if not _integrity_person(args, "trust", f"  From now on every seal on this machine must be signed by {args.value[:12]}…"):
            return 1
        try:
            print(f"✓ Trusted {integrity.trust(args.value)}. Seal again with --key so the record is signed.")
        except (ValueError, OSError) as e:
            print(f"✗ {e}")
            return 1
        return 0
    if act == "sign-release":
        if not args.key:
            print("  bento integrity sign-release --key <path> [tag]")
            return 2
        got = integrity.sign_release(args.key, root, args.value or "")
        if not got["ok"]:
            print(f"✗ {got['error']}")
            return 1
        print(f"✓ Signed {got['commit'][:12]} as tag {got['tag']} with {got['key_id']}.")
        print(f"  Publish it:  git push origin {got['tag']}")
        return 0
    if act in ("lock", "unlock"):
        script = integrity.lock_script(root) if act == "lock" else integrity.unlock_script(root)
        print(f"  This runs as root:\n    {script}")
        if act == "lock":
            print("  Afterwards this user can't write the code, so updates need bento integrity unlock first.")
        if not _integrity_person(args, act, ""):
            return 1
        ok, out = integrity.run_as_root(script, f"Bento needs root to {act} its code.")
        if not ok:
            print(f"✗ {out}" if out else "✗ That didn't run.")
            print(f"  Run it yourself:  {integrity.hand_back(script)}")
            return 1
        if integrity.is_locked(root) != (act == "lock"):
            print(f"✗ It ran, and this user {'can still' if act == 'lock' else 'still can not'} write the code.")
            return 1
        print(f"✓ {'Locked. This user can no longer write its own gate.' if act == 'lock' else 'Unlocked.'}")
        if act == "lock" and integrity.open_parents(root):
            print(f"  {integrity.open_parents(root)[0]} is still yours. Whoever runs as you can rename what's in it. "
                  "Installing under /opt closes that.")
        return 0
    print(f"  unknown: {act}")
    print(f"  (release keys pinned: {len(upd.SIGNING_KEYS)})")
    return 2


def _security_cli(args):
    """`bento security`: what the machine noticed. Reads the file, so it works with the server down."""
    from . import integrity, secevents
    if args.allow or args.disallow or args.local:
        return _fetch_allow_cli(args)
    rows = secevents.recent(args.limit, alerts_only=args.alerts)
    if not args.json:
        st = integrity.status()
        st["watching"] = _server_up()
        print(f"  {integrity.line(st)}")
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        print("Nothing on the security record.")
        return
    for ev in rows:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ev.get("at") or 0)))
        mark = "!" if ev.get("alert") else " "
        src = f" from {ev['source']}" if ev.get("source") else ""
        print(f"{mark} {when}  {ev['words']}{src}" + (f"  ({ev['detail']})" if ev.get("detail") else ""))


def _audit_cli(args):
    _, store = _open_store(getattr(args, "user", ""))
    if getattr(args, "verify", False) or getattr(args, "repair", False):
        # the ledger is hash-chained: an edited or deleted row breaks the chain here, and
        # ledgerfix says which kind of break it is and whether it can be put back
        from . import ledgerfix
        d = ledgerfix.diagnose(store.db, store.path)
        if d["ok"]:
            print(f"✓ the ledger is intact: {d['check'].get('checked', 0)} rows, each chained to the last")
            if d["check"].get("note"):
                print(f"  {d['check']['note']}")
            return
        print(f"✗ {d['words']}")
        r = d.get("row") or {}
        if r:
            print(f"  row {r['seq']} now reads: {r['when']}  {r['who']}  {r['action']}  {r['resource']}  → {r['effect']}")
        for c in d.get("changes") or []:
            print(f"  {c['label']}: now {c['now']!r}, recorded {c['was']!r}")
        if not d.get("repair"):
            print(f"  {d.get('why_not') or 'This cannot be repaired from here.'}")
            sys.exit(1)
        print(f"  repair: {d['fix_words']}")
        if not getattr(args, "repair", False):
            print("  run: bento audit --repair")
            sys.exit(1)
        try:
            typed = input("  type repair to go ahead: ").strip().lower()
        except EOFError:
            typed = ""
        if typed != "repair":
            print("  left as it is.")
            sys.exit(1)
        import getpass
        out = ledgerfix.repair(store, d["repair"], by=f"{getpass.getuser()} at the terminal")
        if out.get("error"):
            print(f"✗ {out['error']}")
            sys.exit(1)
        print(f"✓ {out['did']}." + ("" if out["ok"] else f" Still: {out['now']['words']}"))
        return
    since = _since_secs(args.since)
    ts = (time.time() - since) if since else 0.0
    summary = store.audit_summary(since=ts)
    eff = summary.get("effects") or {}
    print(f"access ledger — last {args.since}: "
          f"{eff.get('allow', 0)} allowed · {eff.get('deny', 0)} denied · "
          f"{eff.get('ask', 0)} asked")
    top = summary.get("top_denied") or []
    if top:
        print("\nmost refused:")
        for t in top[:5]:
            print(f"  {t['n']}×  {t['action']:<14} {t['resource'][:56]}")
    rows = store.audit_list(limit=args.limit, effect=args.effect,
                            principal_kind=args.who, surface=args.surface, since=ts)
    if not rows:
        print("\n(no matching decisions)")
        return
    print()
    from .policy import STAGES, stage_of
    words = {k: l.lower() for k, l, _ in STAGES}
    for a in rows:
        who = f"{a['principal_kind']}:{a['principal_id']}" if a["principal_id"] else a["principal_kind"]
        stage = "changed" if str(a["action"]).startswith("grant.") \
            else words[stage_of(a["rule"], a["action"])]
        print(f"{time.strftime('%d %b %H:%M:%S', time.localtime(a['ts']))}  "
              f"{a['effect']:<5} {a['action']:<14} {a['resource'][:44]:<44} "
              f"{who} via {a['surface'] or '?'} · {stage} ({a['rule']})")


def _help_keys() -> int:
    """`bento help keys` — the terminal's own keys.

    The desktop's shortcuts are a table in the page (SC_DEFAULTS, read by the
    Shortcuts app), and they are keys a browser receives; a terminal has a
    different set. These are read from the TUI's own BINDINGS as text, so this
    works with Textual absent and cannot drift from what `bento tui` binds.
    """
    import re as _re
    src = (Path(__file__).parent / "tui_app.py").read_text()
    rows = _re.findall(r'Binding\("([^"]+)",\s*"[^"]*",\s*"([^"]+)"', src)
    print("\nbento tui")
    for keys, label in rows:
        pretty = " or ".join(_re.sub(r"ctrl\+(\w)", lambda m: "Ctrl+" + m.group(1).upper(), k)
                             for k in keys.split(","))
        if label == "Sign out":
            label += " (a machine with accounts)"
        print(f"  {pretty:<22}{label}")
    print("  Tab / Shift+Tab       move between fields")
    print("\nthe plain terminal chat (when the full one cannot start)")
    print("  Enter                 send to the agent")
    print("  /help                 its commands")
    print("  Ctrl+C or /quit       leave")
    print("\nThe desktop's shortcuts are in its Shortcuts app (F1), for a Mac, Windows or Linux.\n")
    return 0


def _help_cli(parser, sub, verbs: dict, everyday, args) -> int:
    """`bento help` — the catalogue, in the two sizes it is actually wanted in.

    `--help` shows the verbs a new machine needs; this is where the rest of them
    are, so that shortening the front page never becomes hiding anything. A command
    that is real but undiscoverable is worse than a long list.
    """
    topic = (args.topic or "").strip()
    if topic == "keys" and topic not in sub.choices:
        return _help_keys()
    if topic:
        p = sub.choices.get(topic)
        if not p:
            print(f"no such command: {topic}")
            print(f"  `{parser.prog} help --all` lists every one")
            return 2
        p.print_help()
        return 0
    if not args.all:
        parser.print_help()
        return 0

    width = max(len(v) for v in verbs) + 2
    print(f"\n{parser.prog} — every command on this machine.\n")
    print("  every day")
    for v in verbs:
        if v in everyday:
            print(f"    {v:<{width}}{verbs[v]}")
    print("\n  the rest")
    for v in verbs:
        if v not in everyday:
            print(f"    {v:<{width}}{verbs[v]}")
    print(f"\n  `{parser.prog} help <command>` for one of them in full.\n")
    return 0


def main():
    _use_system_certs()
    # Name it after however it was invoked. `bento` and `agentos` are the same
    # program, and help text that answers with a different name than the one you
    # typed is the kind of small lie that makes people doubt the rest.
    parser = argparse.ArgumentParser(
        prog=os.path.basename(sys.argv[0]) or "bento",
        description="Bento Box AI — your machine, with a brain.")
    # Whose machine. Ignored entirely until somebody adds a user; after that every
    # verb that reads data needs to know, because there is no longer one answer.
    # An environment variable too, so a cron line or a systemd unit can say it once.
    parser.add_argument("--user", default=os.environ.get("AGENTOS_USER", ""),
                        help="act as this user (multi-user machines only)")
    # `metavar`, or the usage line is a 39-word comma-separated wall that scrolls
    # the actual help off an 80-column SSH window — which is exactly the terminal a
    # fresh Pi is read from.
    sub = parser.add_subparsers(dest="cmd", title="commands", metavar="<command>")

    # The verbs a machine that was installed ten minutes ago needs. Everything else
    # still exists, still works, and is still documented — it is just not the first
    # thing somebody is shown, because a list of 39 things reads as "you have to
    # understand all of this" rather than "start here".
    EVERYDAY = ("setup", "serve", "tui", "ask", "remote", "service",
                "doctor", "update", "job", "config")
    VERBS: dict[str, str] = {}          # every verb -> its one-liner, in order

    def verb(name, help="", **kw):
        """Register a subcommand.

        argparse has no notion of a hidden subcommand: a parser registered WITHOUT
        `help=` is absent from the listing while remaining a perfectly valid choice.
        That is the whole mechanism here — nothing is removed, and `bento help --all`
        prints the full catalogue from `VERBS`, which is why the text is recorded
        here rather than only handed to argparse.
        """
        VERBS[name] = help
        for a in kw.get("aliases", ()):
            VERBS[a] = f"same as `{name}`"
        if name in EVERYDAY:
            kw["help"] = help
        return sub.add_parser(name, **kw)

    p_help = verb("help", help="the full list of commands, or help for one of them")
    p_help.add_argument("topic", nargs="?", default="",
                        help="a command name — `bento help remote`")
    p_help.add_argument("--all", action="store_true",
                        help="every command, including the ones --help does not list")

    p_setup = verb("setup", help="set this machine up — the same arc as the desktop wizard, in the terminal")
    p_setup.add_argument("--again", action="store_true",
                         help="walk every step again, skipped ones included — nothing is wiped")
    p_setup.add_argument("--news", action="store_true",
                         help="only the steps new since this machine was set up")
    p_setup.add_argument("--user", default="", help="whose setup, on a machine with users")
    p_reset = verb("reset", help="factory reset: wipe everything on this machine and start setup again")
    p_reset.add_argument("--port", type=int, default=0, help="the server's port, if not the configured one")

    p_backup = verb("backup", help="save the whole machine to one encrypted file you can restore anywhere")
    p_backup.add_argument("path", nargs="?", default="",
                          help="where to write it: a file, or a folder (default: here)")
    p_backup.add_argument("--no-workspace", action="store_true",
                          help="leave the workspace folder out")
    p_backup.add_argument("--inspect", default="", metavar="FILE",
                          help="say what a backup holds, without restoring it")
    p_backup.add_argument("--passphrase-file", default="",
                          help="read the passphrase from a file (for an unattended backup)")
    p_keep = verb("keep", help="a free cloud machine's memory, kept sealed in your own storage bucket")
    p_keep.add_argument("action", nargs="?", default="status", choices=["status", "save", "restore"],
                        help="status | save (now) | restore (into an empty home; the container does this)")
    p_cloud = verb("cloud", help="put Bento in the cloud: sign in to Railway, or Render, Fly.io, your own server")
    p_cloud.add_argument("where", nargs="?", default="", metavar="HOST",
                         help="railway: sign in and deploy from here. Nothing: the list of ways")
    p_cloud.add_argument("action", nargs="?", default="status", metavar="ACTION",
                         help="railway: status | login | deploy | retry | remove | logout | template")
    p_cloud.add_argument("--json", action="store_true", help="the options as JSON")
    p_cloud.add_argument("--passphrase", default="", help="railway deploy: the new machine's password")
    p_cloud.add_argument("--no-standby", action="store_true",
                         help="railway deploy: do not pair it with this machine as its standby")
    p_sb = verb("standby", help="a cloud machine that takes over only while this one is away")
    p_sb.add_argument("action", nargs="?", default="status",
                      choices=["status", "wait", "pair", "copy", "takeover", "move", "back",
                               "adopt", "keep", "off", "set"],
                      metavar="ACTION",
                      help="status | wait (on the cloud: show a pairing code) | pair URL CODE | "
                           "copy | takeover | move | back | adopt | keep | off | set")
    p_sb.add_argument("rest", nargs="*", help="for pair: the cloud's address and its code")
    p_sb.add_argument("--given", action="store_true",
                      help="wait: for the code in BENTO_STANDBY_CODE, which the machine that made this one set")
    p_sb.add_argument("--plain-http", action="store_true",
                      help="pair: accept plain http on a private network, which anyone on it can read")
    p_sb.add_argument("--grace", type=int, default=0, help="set: minutes of silence before taking over")
    p_sb.add_argument("--auto", dest="auto", action="store_true", default=None,
                      help="set: take over by itself")
    p_sb.add_argument("--manual", dest="auto", action="store_false",
                      help="set: take over only when told to")
    p_sb.add_argument("--workspace", dest="workspace", action="store_true", default=None,
                      help="set: include the workspace folder in the copies")
    p_sb.add_argument("--no-workspace", dest="workspace", action="store_false")
    p_sb.add_argument("--active", dest="sync", action="store_const", const="active", default=None,
                      help="set: active sync, every change sent to the cloud within seconds")
    p_sb.add_argument("--copies", dest="sync", action="store_const", const="copies",
                      help="set: whole copies only, at most every 10 minutes")
    p_cf = verb("cloudflare", help="reach linked teams anywhere through a relay in your own Cloudflare account")
    p_cf.add_argument("action", nargs="?", default="status",
                      choices=["status", "setup", "on", "off-links", "door", "off"], metavar="ACTION",
                      help="status | setup [URL] | on | off-links | door (a new door code) | off (stop using it)")
    p_cf.add_argument("rest", nargs="*", help="for setup: the relay's address")
    p_restore = verb("restore", help="replace this machine's Bento with a backup (what is here is kept aside)")
    p_restore.add_argument("file", help="the .bento file")
    p_restore.add_argument("--yes", action="store_true", help="do not ask before restoring")
    p_restore.add_argument("--no-keyring", action="store_true",
                           help="keep vault keys in a file even if this machine has a keyring")
    p_restore.add_argument("--passphrase-file", default="")
    p_restore.add_argument("--port", type=int, default=0, help="the server's port, if not the configured one")

    p_serve = verb("serve", help="start the Bento server + UI (default)")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=0)
    p_serve.add_argument("--no-browser", action="store_true")
    # What to do when one is already running. `ask` needs a terminal and falls back
    # to `fail` without one — the unattended callers (the systemd unit, the
    # LaunchAgent, CI) are exactly the ones for whom guessing would be worst.
    p_serve.add_argument("--if-running", default="ask",
                         choices=["ask", "open", "port", "restart", "fail"],
                         help="one is already running: ask (default), open it, use "
                              "another port, restart it, or fail")

    verb("tui", help="terminal UI — the Bento agent in your terminal (great over SSH)")

    p_ask = verb("ask", help="one-shot agent run in the terminal")
    p_ask.add_argument("prompt", nargs="+")
    p_ask.add_argument("--model", default=None, help="e.g. ollama/qwen3.5:9b")
    p_ask.add_argument("--full", action="store_true", help="full autonomy (no approval prompts)")

    p_usage = verb("usage", help="what the agent has spent — tokens, and money where the model is priced")
    p_usage.add_argument("action", nargs="?", default="report", choices=["report", "llms", "share", "quota"],
                         help="llms: by LLM, tokens and money; share PROVIDER on|off; quota WHO LLM")
    p_usage.add_argument("rest", nargs="*", help=argparse.SUPPRESS)
    p_usage.add_argument("--user", default="", help="llms: one account's")
    p_usage.add_argument("--everyone", action="store_true", help="llms: every account's")
    p_usage.add_argument("--tokens", type=int, default=0, help="quota: tokens a day (0: no limit)")
    p_usage.add_argument("--usd", type=float, default=0.0, help="quota: dollars a day (0: no limit)")
    p_usage.add_argument("--days", type=float, default=1.0, help="how far back (default: 1)")
    p_usage.add_argument("--by", default="model",
                         choices=["model", "day", "surface", "kind", "conversation", "space"])

    p_ov = verb("oversight", help="what is working, who can reach what, findings; hold one thing or pause every agent")
    p_ov.add_argument("action", nargs="?", default="status",
                      choices=["status", "access", "findings", "report", "reports", "hold", "release", "pause",
                               "resume", "ack", "unack", "schedule", "export", "exposure", "strict", "connections",
                               "doors"],
                      help="status (default) | access | findings | exposure | strict [on|off] | "
                           "doors web|team local|network, doors discovery off|on | "
                           "connections [ask|watch|off|explain ID] | report | reports [NAME] | hold KIND NAME | "
                           "release HOLD_ID | pause | resume | ack ID | unack ID | schedule [off|daily|weekly] | export")
    p_ov.add_argument("rest", nargs="*", help=argparse.SUPPRESS)
    p_ov.add_argument("--user", default="", help="one account's (default: every account, or the only one)")
    p_ov.add_argument("--all", action="store_true", help="status: findings and access as well")
    p_ov.add_argument("--json", action="store_true", help="status, access, findings: the raw answer")
    p_ov.add_argument("--reason", default="", help="hold, pause: why (kept in the ledger)")
    p_ov.add_argument("--note", default="", help="ack: why this is accepted")
    p_ov.add_argument("--hour", type=int, default=None, help="schedule: the hour a report is kept (0-23)")
    p_ov.add_argument("--weekday", type=int, default=None, help="schedule: the day for weekly (Monday is 0)")
    p_ov.add_argument("--notify", default="", choices=["", "off", "critical", "high", "medium"],
                      help="schedule: tell me about findings from this level up")
    p_ov.add_argument("--auto-hold", dest="auto_hold", default="", choices=["", "on", "off"],
                      help="schedule: hold whatever is refused 25 times in ten minutes")
    p_ov.add_argument("--days", type=float, default=7.0, help="export: how far back (default 7)")

    p_eval = verb("eval", help="run the behavioural evals against a model (does the agent still behave?)")
    p_eval.add_argument("--model", action="append", default=None,
                        help="model to test; repeat to compare several (default: the configured one)")
    p_eval.add_argument("--case", action="append", default=None, help="run only this case id (repeatable)")
    p_eval.add_argument("--tag", action="append", default=None, help="run only cases with this tag")
    p_eval.add_argument("--network", action="store_true", help="include cases that need the internet")
    p_eval.add_argument("--list", action="store_true", help="list the cases and exit")
    p_eval.add_argument("--verbose", "-v", action="store_true", help="show every assertion, not just failures")
    p_eval.add_argument("--json", action="store_true", help="print the raw report")

    p_fwd = verb("forward", help="make this machine answer with another agent (or show what it does now)")
    p_fwd.add_argument("engine", nargs="?", choices=["aria", "claude-code", "antigravity-cli", "codex", "off"],
                       help="omit to show the current setting; 'off' is the same as 'aria'")

    p_prof = verb("profile", help="footprint profile — lite keeps nothing "
                                            "it is not using (for a Pi)")
    p_prof.add_argument("profile", nargs="?", choices=["auto", "full", "lite"],
                        help="omit to show what this machine is doing now")

    p_brain = verb("brain", help="which executor answers and which of its models "
                                          "(omit everything to list what could)")
    # No `choices=`: the executors are a probe of this machine, and a hardcoded
    # list here is how `bento forward` ended up unable to name Hermes or OpenClaw.
    p_brain.add_argument("executor", nargs="?", help="ollama | openai | anthropic | google | "
                                                    "openrouter | custom | claude-code | antigravity-cli | "
                                                    "codex | aria")
    p_brain.add_argument("model", nargs="?", help="one of THAT executor's models; omit for its default. "
                                                  "`bento brain fallbacks a,b` sets the brains asked next; "
                                                  "`bento brain agents off codex` switches an installed agent")
    p_brain.add_argument("which", nargs="?", help=argparse.SUPPRESS)

    p_del = verb("delegate", help="hand a task to an executor (Claude Code) and stream it here")
    p_del.add_argument("prompt", nargs="+")
    p_del.add_argument("--dir", default=None, help="the only folder it may touch (default: the configured workspace)")
    p_del.add_argument("--tools", default=None, help="comma-separated, e.g. Read,Grep,Edit (default: the configured envelope)")
    p_del.add_argument("--model", default=None, help="model for the executor; omit to use its own default")
    p_del.add_argument("--budget", type=float, default=None, help="hard spend ceiling in USD")

    verb("app", help="open Bento as a desktop app window")
    p_doctor = verb("doctor", help="check the environment: port conflicts, duplicate instances, Ollama/VRAM, DB health")
    p_doctor.add_argument("--all", action="store_true", help="also list the extras this machine doesn't have")
    p_doctor.add_argument("--fix", action="store_true", help="auto-repair what's safe; print sudo steps for the rest")
    p_doctor.add_argument("--session", action="store_true",
                          help="probe what can actually draw the desktop on this machine "
                               "(why the session came up, or did not)")
    p_install = verb("install", help="install app launcher + boot service + login autostart")
    p_install.add_argument("--no-service", action="store_true",
                           help="launcher only; skip the background boot service")
    p_install.add_argument("--no-login", action="store_true",
                           help="don't open Bento automatically at login")
    verb("uninstall", help="remove launcher + boot service")
    # The background server, from the terminal. This is the half of `install` that
    # was missing: `bento install` put a systemd unit / LaunchAgent on the machine
    # and then every later question about it — is it up, stop it, why did it die,
    # take it off this box — had to be answered in systemctl and launchctl, which
    # is asking the user to know which OS they are on to control their own agent.
    # Checking is the default and changes nothing; installing is an explicit flag.
    # A bare verb must not rewrite the code that is answering the user's turns.
    p_hands = verb("hands", help="executor profiles — what each agent's hands reach (tools, folders, web, MCP)")
    p_hands.add_argument("action", nargs="?", default="list", choices=["list", "show", "set", "rm"])
    p_hands.add_argument("name", nargs="?", default="")
    p_hands.add_argument("--tools", default=None, help="comma-separated tool names, or *")
    p_hands.add_argument("--folder", action="append", default=[],
                         help="PATH[:ro|rw] (repeat); * = anywhere the machine allows, @workspace")
    p_hands.add_argument("--web", action="append", default=[], help="any | none | URL pattern (repeat)")
    p_hands.add_argument("--mcp", default=None, help="comma-separated MCP server names, or *")
    p_hands.add_argument("--description", default=None)
    p_hands.add_argument("--user", default="", help="whose profiles, on a machine with users")
    p_agents = verb("agents", help="every agent: its brain, hands, authority, skills and who it works with")
    p_agents.add_argument("action", nargs="?", default="list", choices=["list", "map", "hands"])
    p_agents.add_argument("agent", nargs="?", default="")
    p_agents.add_argument("profile", nargs="?", default="")
    p_agents.add_argument("--user", default="", help="whose agents, on a machine with users")
    # Hidden (no help=): a release chore, not an everyday verb. `bento help --all`
    # lists it. Terminal-only by nature — there is no GUI for bumping a version,
    # and the GUI/SUI face of the result is the version + build on the update card.
    p_ver = verb("version")
    p_ver.add_argument("action", nargs="?", default="show", choices=["show", "bump", "check"])
    p_ver.add_argument("arg", nargs="?", default="",
                       help="bump: patch|minor|major (or --to) · check: the base, e.g. origin/master")
    p_ver.add_argument("--to", default="", help="bump to exactly this version")
    p_upd = verb("update",
                           help="check for a newer Bento, and pull it with --apply")
    p_upd.add_argument("--apply", action="store_true",
                       help="actually install it: fast-forward, sync deps, check it "
                            "(--tests), restart")
    p_upd.add_argument("--stash", action="store_true",
                       help="if the checkout has your own uncommitted edits, park them "
                            "with `git stash` and update anyway (answers the prompt "
                            "for an unattended run)")
    p_upd.add_argument("--allow-unsigned", action="store_true",
                       help="install an update that isn't signed by a key this machine trusts")
    p_upd.add_argument("--no-tests", action="store_true",
                       help="skip the tests (the new code is still checked to start)")
    p_upd.add_argument("--tests", choices=("none", "quick", "full"), default="",
                       help="how much to test before the update stands: quick (the default, "
                            "seconds), full (the whole suite, minutes) or none")
    p_upd.add_argument("--no-restart", action="store_true",
                       help="leave the restart to you")
    # Testing a fork: point updates at another repository and branch. Persisted,
    # so Settings and the background check follow the same source until
    # --official puts it back.
    p_upd.add_argument("--repo", metavar="OWNER/NAME",
                       help="take updates from this GitHub repository (a fork) from now on — "
                            "owner/name or a github.com URL")
    p_upd.add_argument("--branch", metavar="NAME",
                       help="take updates from this branch from now on")
    p_upd.add_argument("--switch", action="store_true",
                       help="with --apply: if the checkout is on another branch, check "
                            "the tracked one out (the tree must be clean)")
    p_upd.add_argument("--official", action="store_true",
                       help="go back to the official repository and branch")
    p_upd.add_argument("--rollback", action="store_true",
                       help="take the last update back: the commit and branch it came from")
    p_upd.add_argument("--yes", action="store_true", help="with --rollback: do not ask")

    p_svc = verb("service",
                           help="the background server: status, start, stop, restart, here, logs, uninstall")
    p_svc.add_argument("action", nargs="?", default="status",
                       choices=["status", "start", "stop", "restart", "here",
                                "install", "uninstall", "logs"])
    p_svc.add_argument("--yes", "-y", action="store_true",
                       help="here: don't ask before changing which copy is served")
    p_svc.add_argument("--lines", "-n", type=int, default=60,
                       help="logs: how many lines (default 60)")
    p_svc.add_argument("--follow", "-f", action="store_true",
                       help="logs: keep streaming")
    p_svc.add_argument("--no-login", action="store_true",
                       help="install: don't also open the Bento window at login")
    p_restart = verb("restart",
                               help="restart the running Bento server (to load code changes)")
    p_restart.add_argument("--port", type=int, default=0,
                           help="port the server is on (default: the configured one)")
    p_auto = verb("autostart", help="open Bento at login (on) or stop (--off)")
    p_auto.add_argument("--off", action="store_true", help="disable login autostart")
    # The installer is the one entry point that has to work BEFORE anything is
    # set up — on a machine where the session packages are missing and the
    # server has never run. That is why it is a plain terminal UI rather than a
    # screen in `bento tui`, which needs Textual and a live server.
    p_inst = verb("installer",
                            help="terminal installer — detect this OS and install what "
                                 "Bento needs (re-runnable; shows what is missing)")
    p_inst.add_argument("--only", metavar="NAME", default="",
                        help="install one component by name, e.g. sandbox")
    p_inst.add_argument("--session", action="store_true",
                        help="only what the login session needs")
    p_inst.add_argument("--yes", action="store_true",
                        help="install everything offered without asking (still prints "
                             "every package and licence first)")
    p_sess = verb("install-session",
                            help="add Bento as a login session (Linux only) — pick it at the login screen, "
                                 "or --autologin to boot straight into it")
    p_sess.add_argument("--wayland", action="store_true",
                        help="the sway-based Wayland session (default)")
    p_sess.add_argument("--x11", action="store_true",
                        help="the older X11 kiosk session instead")
    p_sess.add_argument("--autologin", action="store_true",
                        help="boot tty1 straight into Bento, no login screen (reversible; prints the escape hatch)")
    p_sess.add_argument("--force", action="store_true",
                        help="allow --autologin over SSH")
    p_sess.add_argument("--remove", action="store_true", help="remove the Bento session")
    p_log = verb("log", aliases=["logs"],
                           help="the process log and everything Bento recorded as an error")
    p_log.add_argument("-n", "--lines", type=int, default=60, help="how many lines (default 60)")
    p_log.add_argument("-f", "--follow", action="store_true", help="keep streaming")
    p_log.add_argument("--errors", dest="errors_only", action="store_true",
                       help="only what Bento recorded as an error")
    p_fold = verb("folders",
                            help="show or change the folders the agent may work in, and who may work there")
    p_fold.add_argument("action", nargs="?", default="", choices=["", "list", "add", "remove"],
                        help="omit to list")
    p_fold.add_argument("path", nargs="?", default="", help="the folder")
    p_fold.add_argument("--mode", default="rw", help="ro (read-only) or rw (read-write)")
    p_fold.add_argument("--users", default="",
                        help="accounts to share with, comma separated (omit for everyone)")
    p_chan = verb("channels", help="show or change the ways in (this window, terminal, remote, API, Telegram…) and how far each is trusted")
    p_chan.add_argument("channel", nargs="?", default="", help="channel id (omit to list them all)")
    p_chan.add_argument("--on", action="store_true", help="switch this channel on")
    p_chan.add_argument("--off", action="store_true", help="switch this channel off")
    p_chan.add_argument("--posture", default="",
                        help="how far to trust it: inherit | read_only | ask | full")
    # Telegram needs one value, WhatsApp needs four. Without this, configuring a
    # channel is a GUI-only act — which is exactly backwards for a headless machine.
    p_chan.add_argument("--pair", action="store_true",
                        help="whatsapp: link this machine by scanning a QR code "
                             "(the Baileys bridge — no Meta account needed)")
    p_chan.add_argument("--unpair", action="store_true",
                        help="whatsapp: unlink the device and forget the paired chat")
    p_chan.add_argument("--allow", default="", metavar="REF",
                        help="with `channels who`: let in tg:<chat id> or wa:<number or group id>")
    p_chan.add_argument("--block", default="", metavar="REF",
                        help="with `channels who`: block tg:<chat id> or wa:<number or group id>")
    p_chan.add_argument("--account", default="", metavar="NAME",
                        help="with `channels approvals` or `news`: the account whose phones to change")
    p_chan.add_argument("--mute", default="", metavar="WHAT",
                        help="with `channels news`: stop Bento messaging you: all, today, a kind (questions, steps, results, problems, "
                             "reminders, people, notes, updates), telegram, whatsapp, \"results on whatsapp\", or a name")
    p_chan.add_argument("--unmute", default="", metavar="WHAT", help="with `channels news`: let them message you again")
    p_chan.add_argument("--place", default="", metavar="NAME=CHAT",
                        help="with `channels news`: send one goal's or mission's news to a chat of its own, a group your bot "
                             "answers or a person you let in, by its name or id. NAME= alone brings it back to your own chat")
    p_chan.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="set one of this channel's fields, e.g. --set verify_token=hunter2 "
                             "(repeatable; `agentos channels <id>` lists the fields it needs)")

    p_tun = verb("tunnel", help="show how to reach this machine from elsewhere (Tailscale / tunnel), or publish it")
    p_tun.add_argument("--on", action="store_true", help="publish Bento")
    p_tun.add_argument("--off", action="store_true", help="stop publishing")
    p_tun.add_argument("--public", action="store_true",
                       help="publish to the whole internet, not just your own devices")
    p_tun.add_argument("--provider", default="tailscale", help="tailscale | cloudflared")
    p_tun.add_argument("--install", action="store_true",
                       help="install the provider (cloudflared) into ~/.local/bin")

    # Spaces, the gallery inventory and the access ledger from a terminal. Each of
    # these is a real capability, so each needs a way in with no pointer — a
    # headless server is exactly where you audit what ran overnight.
    p_space = verb("space", help="show or switch the space this terminal works in")
    p_space.add_argument("name", nargs="?", default="", help="space to work in (omit to list)")
    p_space.add_argument("--none", action="store_true", help="work everywhere (the shared scope)")
    p_space.add_argument("--new", default="", help="create a space with this name")
    p_space.add_argument("--about", default="", help="one line describing a new space")

    p_tl = verb("timeline", help="what happened — runs, assets, memory, apps")
    p_tl.add_argument("--since", default="7d", help="e.g. 24h, 7d, 30d (default 7d)")
    p_tl.add_argument("--kind", default="", help="run | asset | memory | app_version | conversation | task")
    p_tl.add_argument("--limit", type=int, default=40)

    p_assets = verb("assets", help="list, open or remove things the agent made")
    p_assets.add_argument("action", nargs="?", default="list",
                          choices=["list", "path", "open", "rm"])
    p_assets.add_argument("id", nargs="?", default="", help="asset id, for path/open/rm")
    p_assets.add_argument("--kind", default="", help="image | video | audio | doc")

    p_video = verb("video", help="make a short video from a description (Google Gemini Omni Flash)")
    p_video.add_argument("prompt", nargs="*", help="what happens, the look and the camera")
    p_video.add_argument("--seconds", type=int, default=8, help="3 to 15 (default 8)")
    p_video.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    p_video.add_argument("--yes", action="store_true", help="make it; without this only the cost is shown")

    p_audit = verb("audit", help="the access ledger — who was allowed to do what")
    p_audit.add_argument("--since", default="24h", help="e.g. 1h, 24h, 7d (default 24h)")
    p_audit.add_argument("--effect", default="", choices=["", "allow", "deny", "ask"])
    p_audit.add_argument("--who", default="", help="user | app | subagent | flow | team | peer")
    p_audit.add_argument("--surface", default="",
                         help="gui | tui | telegram | whatsapp | api | task | webhook")
    p_audit.add_argument("--limit", type=int, default=50)
    p_audit.add_argument("--verify", action="store_true",
                         help="check the ledger's hash chain for edited or deleted rows, and say what it found")
    p_audit.add_argument("--repair", action="store_true",
                         help="put the ledger back where that can be proved (asks you to type repair)")

    p_security = verb("security", help="what this machine noticed: failed sign-ins, forged tokens, changed security files")
    p_security.add_argument("--limit", type=int, default=50)
    p_security.add_argument("--alerts", action="store_true", help="only what raised an alert")
    p_security.add_argument("--json", action="store_true")
    p_security.add_argument("--allow", metavar="ADDRESS",
                            help="let fetches reach this local address (host, host:port or a network)")
    p_security.add_argument("--disallow", metavar="ADDRESS", help="take a local address off that list")
    p_security.add_argument("--local", action="store_true", help="list the local addresses fetches may reach")

    p_integrity = verb("integrity", help="the code watcher: status, undo or accept a change, keys, the root lock")
    p_integrity.add_argument("action", nargs="?", default="status",
                             choices=["status", "changes", "undo", "reset", "seal", "accept", "code", "dev",
                                      "keygen", "trust", "sign-release", "lock", "unlock"])
    p_integrity.add_argument("value", nargs="?", default="")
    p_integrity.add_argument("--key", default="", help="the private key's path, when you use one")
    p_integrity.add_argument("--root", default="", help="which copy of the code (default: the one the server runs)")
    p_integrity.add_argument("--json", action="store_true")

    p_grants = verb("grants", help="who may do what without asking — list, add, revoke")
    p_grants.add_argument("action", nargs="?", default="list",
                          choices=["list", "allow", "deny", "revoke", "why"])
    p_grants.add_argument("who", nargs="?", default="",
                          help="kind:id (subagent:researcher, app:<id>, user), or a grant id to revoke")
    p_grants.add_argument("what", nargs="?", default="", help="the action (fs.write, net.fetch, tool.use…)")
    p_grants.add_argument("resource", nargs="?", default="", help="what it applies to (fs:~/reports/*)")
    p_grants.add_argument("--hours", type=float, default=0, help="with allow/deny: expire after this long")
    p_grants.add_argument("--surfaces", default="", help="only on these ways in (gui,telegram…)")
    p_grants.add_argument("--all", action="store_true", help="with list: revoked ones too")
    p_grants.add_argument("--surface", default="gui",
                          help="with why: the way in the pretend call arrives on (default gui)")
    p_grants.add_argument("--after-web", action="store_true",
                          help="with why: as if the turn had read a web page first")

    p_reg = verb("registry", help="the app registry — package, scan, sign and verify apps")
    p_reg.add_argument("action", nargs="?", default="verify",
                       choices=["keygen", "package", "scan", "sign", "verify", "publish",
                                "search",
                                # the Bento Registry at bentoboxos.com (registryhub.py)
                                "whoami", "login", "logout", "handle", "register", "revoke",
                                "browse", "versions", "get", "report", "push",
                                # new versions, from both ends (appupdates.py)
                                "outdated", "updates", "dismiss", "update",
                                # registries you add beside it (regsources.py)
                                "sources", "add-source", "remove-source", "index",
                                # what each licence lets people do (licences.py)
                                "licences", "licenses"])
    p_reg.add_argument("target", nargs="?", default="",
                       help="app name (package/publish), a .agentapp.json path/URL, "
                            "owner/repo[@ref], or a search term")
    p_reg.add_argument("-o", "--out", default=".", help="where package writes the file")
    p_reg.add_argument("--ai", action="store_true",
                       help="with `scan`: also read the code with this machine's brain")
    p_reg.add_argument("item", nargs="?", default="",
                       help="with `report`/`push`: the skill, tool or agent name, or an "
                            ".agentapp.json file for an app")
    p_reg.add_argument("--kind", default="", help="with `browse`: app, agent, skill, soul, tool, dataset, company or scene")
    p_reg.add_argument("--version", default="", help="with `push`: the version, like 1.0.0; with `dismiss`: the version to skip")
    p_reg.add_argument("--slug", default="", help="with `push`: the address name (from the name if left out)")
    p_reg.add_argument("--summary", default="", help="with `push`: one line on what it does")
    p_reg.add_argument("--notes", default="", help="with `push`: what changed in this version")
    p_reg.add_argument("--licence", "--license", dest="licence", default="",
                       help="with `push`: the licence it's shared under, like MIT or Proprietary")
    p_reg.add_argument("--person", action="append", default=[], metavar="NAME=LICENCE",
                       help="with `push company`: one person's own licence (the company's otherwise)")
    p_reg.add_argument("--source", default="", help="with `browse`/`get`: a registry you added (bento registry sources)")
    p_reg.add_argument("--name", default="", help="with `add-source`/`index`: what to call the registry")
    p_reg.add_argument("--sign", action="store_true", help="with `index`: sign each file with this machine's registry key")
    p_reg.add_argument("--sign-in", action="store_true", dest="sign_in",
                       help="with `add-source`: a private registry; asks for its token (kept in the vault, never shown)")
    p_reg.add_argument("--own-network", action="store_true", dest="own_network",
                       help="with `add-source`: the registry is on your own network (a private address)")
    p_reg.add_argument("--code", default="", help="with `login`: the code from the email")
    p_reg.add_argument("--new-key", action="store_true", dest="new_key",
                       help="with `register`: retire this machine's key and make a new one")

    p_agent = verb("agent",
                   help="share this agent as a bundle, or fork somebody else's — "
                        "no data, no credentials, nothing enabled")
    p_agent.add_argument("action", nargs="?", default="show",
                         choices=["share", "show", "fork", "verify",
                                  # the OTHER intention: not a published file but a
                                  # standing arrangement — hosted with me, take it
                                  "host", "peers"])
    p_agent.add_argument("target", nargs="?", default="",
                         help="share: a name for the bundle; show/fork/verify: a "
                              "bento.agent.json path, a URL, or owner/repo[@ref]")
    p_agent.add_argument("-o", "--out", default=".", help="where `share` writes the file")
    p_agent.add_argument("--desc", default="", help="with `share`: one sentence on what "
                                                    "this agent is for")
    p_agent.add_argument("--apps", default="none",
                         help="with `share`: which apps travel — none (default), all, "
                              "or names a,b,c. Shipping an app is a per-app choice.")
    p_agent.add_argument("--mcp", default="used",
                         help="with `share`: which MCP server SHAPES travel — used "
                              "(default), none, or names. Values never travel.")
    p_agent.add_argument("--with-soul", action="store_true",
                         help="with `share`: include the soul — off by default; the "
                              "report shows you its exact text before you publish")
    p_agent.add_argument("--sign", action="store_true",
                         help="with `share`: sign with this machine's registry key")
    p_agent.add_argument("--yes", action="store_true",
                         help="with `fork`: I have read the preview — write it")
    p_agent.add_argument("--adopt-soul", action="store_true", dest="adopt_soul",
                         help="with `fork`: replace this agent's identity with the "
                              "shared one (never happens silently)")
    p_agent.add_argument("--key", default="",
                         help="with `show`/`fork`/`verify` and an http(s) target: the "
                              "peer key its owner minted — takes their HOSTED share "
                              "through the authenticated door instead of a published file")
    p_agent.add_argument("--on", action="store_true", help="with `host`: start hosting")
    p_agent.add_argument("--off", action="store_true", help="with `host`: stop hosting")
    p_agent.add_argument("--add", default="", metavar="NAME",
                         help="with `peers`: mint a key for NAME (shown once)")
    p_agent.add_argument("--revoke", default="", metavar="NAME",
                         help="with `peers`: end the arrangement — key and grant together")
    p_agent.add_argument("--rotate", default="", metavar="NAME",
                         help="with `peers`: new key, same arrangement; the old key dies")
    p_agent.add_argument("--days", type=float, default=0,
                         help="with `peers --add/--rotate`: key lifetime (default: none — "
                              "a key that dies on its own strands a standing arrangement)")

    p_ocp = verb("openclaw",
                 help="OpenClaw plugins — install, scan, grant and hold third-party extensions")
    p_ocp.add_argument("action", nargs="?", default="list",
                       choices=["list", "search", "show", "install", "enable", "disable",
                                "update", "uninstall", "hold", "doctor",
                                # the fork the disclaimer offers, its check, and
                                # the report a person signs off on
                                "native", "verify", "report"])
    p_ocp.add_argument("target", nargs="?", default="",
                       help="a plugin id, an install spec (clawhub:… npm:… git:… a path), "
                            "or a search term")
    p_ocp.add_argument("--yes", action="store_true",
                       help="I have read the source and the scan and I vouch for it. Required "
                            "to install from a source OpenClaw does not trust, and to enable.")
    p_ocp.add_argument("--no-pin", action="store_true",
                       help="with `install`: do NOT pin the resolved npm version")
    p_ocp.add_argument("--limit", type=int, default=20, help="with `search`")
    p_ocp.add_argument("--reason", default="", help="with `hold`: why")
    p_ocp.add_argument("--accept-licence", "--accept-license", action="store_true",
                       dest="accept_licence",
                       help="with `native`: I have considered what this plugin's licence "
                            "means for rebuilding it, and I want to proceed")
    p_ocp.add_argument("--print-brief", action="store_true",
                       help="with `native`: print the build brief and stop, rather than "
                            "handing it to the agent")

    p_flow = verb("flow", help="flows — standing missions run by a master orchestrator")
    p_flow.add_argument("action", nargs="?", default="list",
                        choices=["list", "run", "show", "approvals", "allow", "deny", "hooks",
                                 "add", "trigger", "rotate", "enable", "disable",
                                 "runs", "events", "doctor", "db"])
    p_flow.add_argument("name", nargs="?", default="",
                        help="flow name, or a run id for `show`, or an approval id")
    p_flow.add_argument("--input", default="", help="what to hand the flow")
    p_flow.add_argument("--wait", action="store_true", help="stay attached until it finishes")
    p_flow.add_argument("--always", action="store_true",
                        help="with `allow`: remember it as a grant, not just this once")
    p_flow.add_argument("--hour", action="store_true",
                        help="with `allow`: remember it for an hour")
    p_flow.add_argument("--type", default="",
                        help="with `allow`: the words an ethics check asks you to type")
    # authoring, so a headless machine can create what it can already run
    p_flow.add_argument("--mission", default="", help="with `add`: what the flow is for")
    p_flow.add_argument("--table", action="append", default=[],
                        help="with `add`: a table of the mission's own, kept between runs, e.g. "
                             "\"songs: day date, title text, plays integer\" (repeat for more)")
    p_flow.add_argument("--agents", default="",
                        help="with `add`: comma-separated roster, e.g. researcher,writer")
    p_flow.add_argument("--may-start", action="append", default=[], dest="may_start",
                        help="with `add`: another mission or a department's desk it may start "
                             "while it runs, e.g. sales-desk (repeat for more)")
    p_flow.add_argument("--kind", default="",
                        help="with `trigger`: cron | message | webhook | os_event | flow_done | device")
    p_flow.add_argument("--at", default="", help="cron daily time, HH:MM")
    p_flow.add_argument("--every", type=int, default=0, help="cron interval, in minutes")
    p_flow.add_argument("--pattern", default="", help="message trigger pattern")
    p_flow.add_argument("--event", default="", help="os_event: notification|file_change|login|idle")
    p_flow.add_argument("--path", default="", help="os_event file_change: the folder to watch")
    p_flow.add_argument("--match", default="", help="os_event notification: text to match")
    p_flow.add_argument("--after", default="", help="flow_done: the flow this one follows")
    p_flow.add_argument("--status", default="any", help="flow_done: any | ok | failed")
    p_flow.add_argument("--machine", default="", help="device: the machine, as Devices lists it")
    p_flow.add_argument("--item", default="", help="device: the item, e.g. esp.cold-2.sensor.cold_room_temperature")
    p_flow.add_argument("--when", default="", help="device: on | off | above | below | changes | offline | online")
    p_flow.add_argument("--value", type=float, default=None, help="device: the number for above / below")
    p_flow.add_argument("--for", dest="for_s", type=int, default=0,
                        help="device: seconds the condition must hold first")
    p_flow.add_argument("--cooldown", type=int, default=60, help="seconds between fires")
    p_flow.add_argument("--days", type=float, default=0,
                        help="with `rotate`: expire the new secret after N days (0 = never)")
    p_flow.add_argument("--limit", type=int, default=20, help="with `runs`/`events`: how many")
    p_flow.add_argument("--file", default="",
                        help="with `add`: a mission.json (the bento-mission skill's shape); arrives switched off")

    p_job = verb("job", help="give this machine a standing mission — the terminal "
                                       "half of the Missions app and the first-run screen")
    p_job.add_argument("action", nargs="?", default="list",
                       choices=["list", "recipes", "add", "run", "persona", "history",
                                "schedules", "show"])
    p_job.add_argument("name", nargs="?", default="",
                       help="recipe id for `add`, mission name for `run`, `show` or `history`, "
                            "an app's name for `schedules`, "
                            "founder|coder|consultant for `persona`")
    p_job.add_argument("--task", default="", help="history: only the runs of this schedule (its id)")
    p_job.add_argument("--for", dest="for_", default="",
                       help="recipes: founder | coder | consultant | everyone — theirs first")
    p_job.add_argument("--topics", default="", help="morning-brief: what to keep an eye on")
    p_job.add_argument("--folder", default="", help="the one folder it may read")
    p_job.add_argument("--url", default="", help="page-watch: the page to check")
    p_job.add_argument("--urls", default="", help="competitor-watch / dependency-watch: pages, comma-separated")
    p_job.add_argument("--names", default="", help="news-watch: names, comma-separated")
    p_job.add_argument("--client", default="", help="client-inbox / client-report: the client's name")
    p_job.add_argument("--day", default="", help="weekly missions: monday … sunday")
    p_job.add_argument("--at", default="", help="time of day, HH:MM")
    p_job.add_argument("--minutes", default="", help="how often, in minutes")
    p_job.add_argument("--deliver", default="", help="report | notify | telegram | whatsapp")
    p_job.add_argument("--site", default="", help="social-account / portal-fetch / login-watch: the site, e.g. instagram.com")
    p_job.add_argument("--about", default="", help="social-account: what the account is about, and how it sounds")
    p_job.add_argument("--publish", default="", help="social-account: ask (show me each post first) | auto")
    p_job.add_argument("--what", default="", help="portal-fetch: what to bring back")
    p_job.add_argument("--page", default="", help="login-watch: the page on the site to watch")
    p_job.add_argument("--recording", default="", help="replay-recording: the recording's name (bento recordings)")
    p_job.add_argument("--then", default="", help="replay-recording: what to do with the result, in a sentence")

    p_user = verb("user", help="accounts — several people on one machine, "
                                         "each with their own home")
    p_user.add_argument("action", nargs="?", default="list",
                        choices=["list", "add", "role", "passwd", "signout", "remove", "scope", "tenants"])
    p_user.add_argument("name", nargs="?", default="")
    p_user.add_argument("scope", nargs="?", default="",
                        help="scope: shared (the machine's LLM keys) or isolated (its own tenant)")
    p_user.add_argument("--tenant", default="", help="add/scope: join this Isolated Tenant")
    p_user.add_argument("--yes", action="store_true", help="scope: go ahead when it removes an empty tenant")
    p_user.add_argument("--role", default="executor", choices=["admin", "executor"])
    p_user.add_argument("--display", default="", help="the name shown on screen")
    p_user.add_argument("--password", default="", help="prompted for if omitted")
    p_user.add_argument("--wipe", action="store_true",
                        help="remove: also delete their home directory and everything in it")

    # The settings file, from a terminal. It has always existed and every documented
    # way to change it was a GUI panel or a command that happened to own one key —
    # so "change the port" lived under `bento remote`, which is filed under remote
    # access and is not where anybody looks for it.
    p_cfg = verb("config",
                           help="show or change settings (~/.agentos/config.json)")
    p_cfg.add_argument("key", nargs="?", default="",
                       help="dotted, e.g. port, remote.bind, telegram.enabled "
                            "(omit to show everything)")
    p_cfg.add_argument("value", nargs="?", default=None,
                       help="the new value (omit to just show it)")
    p_cfg.add_argument("--raw", action="store_true",
                       help="do not mask API keys, tokens and passphrase hashes")
    p_cfg.add_argument("--path", action="store_true", help="print the file's location")
    p_cfg.add_argument("--edit", action="store_true",
                       help="open it in $EDITOR; refuses to save invalid JSON")

    p_brief = verb("brief", help="today's Brief — what your missions found, as things to act on")
    p_brief.add_argument("action", nargs="?", default="show",
                         choices=["show", "done", "later", "reopen", "decide", "play", "schedule", "company"])
    p_brief.add_argument("id", nargs="?", default="",
                         help="the item's id (from `bento brief`); schedule: times like 08:00,18:00, or on/off; "
                              "company: a company's name")
    p_brief.add_argument("choice", nargs="?", default="", help="decide: the choice, in the item's words; company: on or off")
    p_brief.add_argument("--weekdays", action="store_true", help="schedule: on weekdays only")
    p_brief.add_argument("--ai", choices=["on", "off"], help="schedule: an AI summary on top")
    p_sk = verb("skills", help="Bento's Stage, Blueprint, Brief and Mission as Agent Skills to download")
    p_sk.add_argument("action", nargs="?", default="list",
                      choices=["list", "install", "zip", "build", "check"])
    p_sk.add_argument("names", nargs="*", help="install: which skills (all by default)")
    p_sk.add_argument("--to", default="", help="install: the skills folder (~/.claude/skills) · zip: the folder for the zips")
    p_sk.add_argument("--replace", action="store_true", help="install: overwrite a copy that is there")
    p_st = verb("stage", help="answers shown, not only written: the Stage's stories, boards and Answer BIG")
    p_st.add_argument("action", nargs="?", default="show",
                      choices=["show", "list", "boards", "big", "keep", "drop", "xray", "live", "pictures", "contact", "export", "reel"])
    p_st.add_argument("--say", default="", help="reel new: write one from these words (the facts it may use)")
    p_st.add_argument("--look", default="", help="reel: poster, cutout, studio, popup, gallery, podium, scrap, screen, loud or a style of yours; several with commas")
    p_st.add_argument("--seconds", type=int, default=30, choices=[15, 30, 60, 90], help="reel new: about how long")
    p_st.add_argument("--voice", default="", help="reel: who reads it aloud, by name or kind (\"a British man\"), or off")
    p_st.add_argument("--find", action="store_true", help="reel new: look the facts up on the web first")
    p_st.add_argument("--drop", action="store_true", help="reel style: delete the one named with --look")
    p_st.add_argument("--shape", default="tall", choices=["tall", "square", "wide"], help="reel: 9:16, 1:1 or 16:9")
    p_st.add_argument("--make", action="store_true", help="reel: make the video")
    p_st.add_argument("what", nargs="?", default="",
                      help="show: a chat id (the last chat with a story by default) · big: on|off · "
                           "keep: the chat id · drop: a board id · xray: a chat, a run, a mission or a flow · "
                           "live: a mission that works on a goal by itself")
    p_st.add_argument("--answer", default="", help="xray: the question (message id) to take apart; the last by default")
    p_st.add_argument("--every", default="", choices=["", "hour", "day", "week"],
                      help="keep: ask the question again this often (needs the server running)")
    p_st.add_argument("--as", dest="fmt", default="", metavar="FORMAT",
                      help="export: pptx (PowerPoint), docx (Word) or pdf, the newest story or the chat id given; "
                           "without it, export is a blueprint's drawing sheets")
    p_st.add_argument("--user", default="", help="whose stage, on a machine with users")
    p_tr = verb("trace", help="one execution as one JSON file: what happened, the office, what ran (secrets masked)")
    p_tr.add_argument("id", nargs="?", default="", help="a chat id or a run id (the last chat by default)")
    p_tr.add_argument("-o", "--out", default="", help="write it here (default: a file in this folder)")
    p_tr.add_argument("--user", default="", help="whose, on a machine with users")
    p_mind = verb("mind", help="your agents and what they know, connected: the Mind scene's numbers")
    p_mind.add_argument("--json", action="store_true", help="the whole snapshot, as the scene reads it")
    p_av = verb("avatar", help="the crew's characters — see them in the terminal, restyle or reroll")
    p_av.add_argument("action", nargs="?", default="list", choices=["list", "show", "set", "reroll", "design"])
    p_av.add_argument("name", nargs="?", default="", help="me, your agent's name, or a specialist")
    p_av.add_argument("changes", nargs="*", help="set: field=value, e.g. hair=pink style=bun glasses=yes · "
                                                   "design: a description in words")
    p_av.add_argument("--user", default="", help="whose characters, on a machine with users")
    verb("migrate")   # unlisted: what `bento update` runs in a fresh process, for every account
    p_fl = verb("files", help="what your agents made lately, newest first, with where each file is")
    p_fl.add_argument("--limit", type=int, default=20)
    p_mk = verb("make", help="a Word, PowerPoint, Excel or PDF file from your words, laid out by Bento")
    p_mk.add_argument("kind", choices=["document", "deck", "sheet", "show"], help="show: what a file Bento made was made from")
    p_mk.add_argument("file", help="document: a markdown file; deck and sheet: a JSON file; - reads from the terminal")
    p_mk.add_argument("--title", default="")
    p_mk.add_argument("--name", default="", help="the file's name, without its ending")
    p_mk.add_argument("--theme", default="", help="studio, paper, forest, ocean, sun, mono or night")
    p_mk.add_argument("--by", default="", help="who it is from")
    p_mk.add_argument("--style", default="", help="document: report, letter or plain")
    p_mk.add_argument("--pdf", action="store_true", help="a PDF as well")
    p_mk.add_argument("--user", default="", help="whose workspace, on a machine with users")
    p_int = verb("intent", help="start from what you want: one sentence, a plan, one yes")
    p_int.add_argument("words", nargs="*", help='what you want to do, in a sentence · list · show')
    p_int.add_argument("--template", default="", help="use this ready setup (see: bento intent list)")
    p_int.add_argument("--answer", action="append", default=[], metavar="ID=VALUE", help="answer a question ahead")
    p_int.add_argument("--name", default="", help="what to call the company")
    p_int.add_argument("--yes", action="store_true", help="do not ask before setting it up")
    p_int.add_argument("--user", default="", help="whose, on a machine with users")
    p_co = verb("company", help="your company: departments of agents, set up from a sentence, and their work")
    p_co.add_argument("action", nargs="?", default="show",
                      choices=["show", "list", "templates", "industries", "industry", "route", "handoffs",
                               "handoff", "routes", "setup", "task", "name", "audit",
                               "review", "chain", "check", "objective", "todo", "start",
                               "companies", "new", "open", "drop", "edit", "permissions", "allow", "block",
                               "ask", "hands", "kit", "code", "folders", "talk", "add", "leave", "look"], metavar="ACTION")
    p_co.add_argument("args", nargs="*", help="industry: ID [its name] · route: \"a request\" · handoff: firm|advise|off"
                                              " · routes: [forget OWNER [WORD]] · setup: what the company does · task: DEPARTMENT \"the task\""
                                              " · name: the company's name · audit: on|off"
                                              " · review: lead|heads|off"
                                              " · chain: [DEPARTMENT BOSS|lead] · check: RUN"
                                              " · objective: what it is for · start: TODO-ID"
                                              " · new/open/drop/edit: a company's name"
                                              " · permissions: agent|department"
                                              " · talk: COMPANY off|matrix|swarm|default, or COMPANY A B allow|block|default"
                                              " · allow/block/ask: DEPARTMENT DEPARTMENT"
                                              " · hands: DEPARTMENT EXECUTOR|own · kit: DEPARTMENT"
                                              " · code: DEPARTMENT on|off"
                                              " · folders: make|add PATH [ro]|remove PATH|ro PATH|rw PATH|inherit"
                                              " · add: AGENT DEPARTMENT · leave: AGENT"
                                              " · look: [scene NAME] [theme NAME]")
    p_co.add_argument("--company", default="", help="folders: the company's id (default: the open one); "
                                                    "add, leave, look: its name or id")
    p_co.add_argument("--title", default="", help="add: what the person does there, in a few words")
    p_co.add_argument("--move", action="store_true", help="add: move them here from another of your companies")
    p_co.add_argument("--objective", default="", help="setup, new, edit: what the company is trying to achieve")
    p_co.add_argument("--principles", default=None,
                      help='edit: how this company\'s work is done, one per line or separated by ";" ("" clears them)')
    p_co.add_argument("--about", default="", help="new, edit, industry: what the company does, in one line")
    p_co.add_argument("--rename", default="", help="edit: the company's new name")
    p_co.add_argument("--departments", default="", help="setup: exactly these, e.g. admin,hr,finance,sales")
    p_co.add_argument("--no-talk", action="store_true", help="setup: do not let colleagues ask each other")
    p_co.add_argument("--words", action="store_true", help="setup: skip the brain, use the catalogue as it is")
    p_co.add_argument("--yes", action="store_true", help="setup, industry: do not ask before making it")
    p_co.add_argument("--user", default="", help="whose company, on a machine with users")
    p_net = verb("network", help="the machines on your network: look, install, check, secure, disconnect")
    p_net.add_argument("action", nargs="?", default="list",
                       choices=["list", "look", "install", "check", "secure", "letin", "disconnect", "label",
                                "forget", "hide", "show", "rekey", "firewall", "controls", "switch", "remove", "update", "ties",
                                "events", "map", "talks", "hardware", "readings", "board", "alarms", "company", "get", "set", "permit", "esp",
                                "share"],
                       metavar="ACTION",
                       help="list | ties [LINK [sessions|memory|knowledge|logs|update]] | events [MACHINE] | map | "
                            "talks [LINK [lead|DEPARTMENT --company ID]] | "
                            "look | install MACHINE --user U [--authorize] [--kiosk] [--for ACCOUNT] | "
                            "check IP --user U | secure IP --user U [--steps a,b] [--your-key F] | "
                            "letin MACHINE --user U [--your-key F] [--passwords-on] | "
                            "disconnect MACHINE [--what link:NAME,community,key] | label MACHINE NAME | "
                            "hide MACHINE | show MACHINE (a hidden one, back on the list) | "
                            "rekey MACHINE (it was reformatted: forget its old SSH key) | "
                            "firewall [open|done] (the ports machines set up from here need) | "
                            "controls MACHINE --user U | switch MACHINE running|screen|listening|code on|off | "
                            "remove MACHINE --user U (Bento off it, its data kept) | update MACHINE --user U | "
                            "hardware [MACHINE] [--check] (what a Zero has, down to each sensor) | "
                            "readings MACHINE ITEM [--range day|week|month|quarter] (one sensor over time) | "
                            "board (every device live, with its alarms) | company [MACHINE COMPANY|none] | alarms [add MACHINE ITEM WHEN [VALUE] [for S] [warning] | remove N] | "
                            "get MACHINE [ITEM] (read it now) | set MACHINE ITEM 1|0 | permit MACHINE [ITEM read|set|off] | "
                            "esp MACHINE [find | add NAME ADDRESS [PORT] [--user U] | look | remove NAME] (its ESP32 nodes) | "
                            "share DEVICE ACCOUNT ro|rw|off --as OWNER (another account watches, or watches and switches, it)")
    p_net.add_argument("args", nargs="*", help="the machine (its address, name or MAC) and a value")
    p_net.add_argument("--user", default="", help="install / check / secure / disconnect: the user on that machine")
    p_net.add_argument("--as", dest="as_owner", default="", help="share: the account the device belongs to")
    p_net.add_argument("--authorize", action="store_true", help="install: let this machine's key in from now on")
    p_net.add_argument("--kiosk", action="store_true",
                       help="install: open Bento on its own screen at start (the Office, listening)")
    p_net.add_argument("--your-key", default="", help="secure / letin: your own public key file (default: ~/.ssh/id_*.pub here)")
    p_net.add_argument("--passwords-on", action="store_true", help="letin: turn password logins back on")
    p_net.add_argument("--agent-name", default="", help="install: what its agent is called, and the name you wake it with")
    p_net.add_argument("--company", default="", help="talks: the company the department is in (default: the open one)")
    p_net.add_argument("--for", dest="for_", default="", metavar="ACCOUNT", help="install: the account the machine belongs to (one admin: that admin)")
    p_net.add_argument("--steps", default="", help="secure: key,passwords,firewall,updates (default: all)")
    p_net.add_argument("--what", default="", help="disconnect: which ties to remove (default: all of them)")
    p_net.add_argument("--password-stdin", action="store_true", help="read the password from stdin")
    p_net.add_argument("--key-only", action="store_true", help="log in with this machine's key, ask no password")
    p_net.add_argument("--yes", action="store_true", help="install / secure / disconnect / rekey / set: do not ask first")
    p_net.add_argument("--check", action="store_true", help="hardware: ask the machine now rather than show the last look")
    p_net.add_argument("--range", default="day", choices=["day", "week", "month", "quarter"],
                       help="readings: the last day, week, 30 days or 90 days")
    p_net.add_argument("--force", action="store_true",
                       help="disconnect: take the key off even when it is the only way in")
    p_pool = verb("pool", help="a community of machines: one leader with the keys, members that share")
    p_pool.add_argument("action", nargs="?", default="status",
                        choices=["status", "show", "create", "join", "approve", "remove", "vouch", "leave",
                                 "lead", "brain", "pin", "notes", "share", "forget", "task",
                                 "discover", "machines", "enable", "ignore", "key", "keys", "wait", "enroll",
                                 "zero", "standard", "hub", "mind",
                                 "devices", "install", "sshkey", "sdcard"],
                        metavar="ACTION",
                        help="status | create NAME | join MACHINE | approve M | remove M | leave | "
                             "lead on|off | brain on|off | pin M|auto | notes [Q] | share TEXT | forget ID | task PIECE... | "
                             "discover | machines | enable M... | ignore M | key [LABEL] | keys | wait [on|off|auto] | enroll KEY | "
                             "zero | standard [set FILE] | hub ADDR,... | mind [ZERO] [--soul FILE] | "
                             "devices | install IP --user U | sshkey | sdcard PATH")
    p_pool.add_argument("args", nargs="*", help="the value")
    p_pool.add_argument("--brain", action="store_true", help="join: think with the leader's brain")
    p_pool.add_argument("--code", default="", help="enable: the six digits on the new machine's screen")
    p_pool.add_argument("--kiosk", action="store_true",
                        help="enable / key: set the new machine up as a kiosk; install / sdcard: also open it on its screen")
    p_pool.add_argument("--agent-name", default="", help="enable: what the new machine's agent is called")
    p_pool.add_argument("--auto", action="store_true", help="key: set the first machine that carries it up at once")
    p_pool.add_argument("--reusable", action="store_true",
                        help="key: with --auto, keep setting machines up with nobody asked (a batch of SD cards)")
    p_pool.add_argument("--tailscale-key", default="", help="zero: put this Tailscale auth key in the line (not kept)")
    p_pool.add_argument("--for", dest="for_account", default="",
                        help="zero / enable: the account it belongs to (its agents and integrations answer it)")
    p_pool.add_argument("--soul", default="", help="mind ZERO: replace that Zero's soul with this file")
    p_pool.add_argument("--user", default="", help="install / sdcard: the user on the other machine")
    p_pool.add_argument("--password-stdin", action="store_true", help="install / sdcard: read the password from stdin")
    p_pool.add_argument("--key-only", action="store_true", help="install: log in with this machine's SSH key")
    p_pool.add_argument("--authorize", action="store_true", help="install: let this machine's key in from now on")
    p_pool.add_argument("--yes", action="store_true", help="install: do not ask before running the installer")
    p_pool.add_argument("--hostname", default="", help="sdcard: the Pi's name on the network")
    p_pool.add_argument("--wifi", default="", help="sdcard: the Wi-Fi network to join")
    p_pool.add_argument("--wifi-country", default="", help="sdcard: two letters, like GB or IN")
    p_face = verb("face", help="this machine's screen: one agent drawn, and the kiosk that listens")
    p_face.add_argument("action", nargs="?", default="show",
                        choices=["show", "status", "buddy", "kiosk", "wake", "word", "test", "hear", "faces", "print"],
                        metavar="ACTION",
                        help="show | buddy auto|on|off | kiosk on|off | wake name|always | "
                             "word [WAKE WORD] | test | hear ENGINE | faces [use ID | add NAME LAYOUT W1,W2 | remove ID] | "
                             "print [install | record [FILE.wav] | only on|off | forget]")
    p_face.add_argument("args", nargs="*", help="the value")
    p_hw = verb("hardware", help="what this machine has: the board, cameras, sensors, pins, buses and ports")
    p_hw.add_argument("--json", action="store_true", help="the whole answer as JSON")
    p_scr = verb("screen", help="open Bento on this machine's own screen at start: the Office, listening")
    p_scr.add_argument("action", nargs="?", default="status", choices=["status", "on", "off", "run", "wait"],
                       metavar="ACTION", help="status | on | off  (run and wait are what the screen itself starts)")
    p_scr.add_argument("--yes", action="store_true", help="on: do not ask before making the changes")
    p_wifi = verb("wifi", help="this machine's Wi-Fi: on a network or not, what is in range, join one")
    p_wifi.add_argument("action", nargs="?", default="status", choices=["status", "list", "join"],
                        metavar="ACTION", help="status | list | join NAME")
    p_wifi.add_argument("ssid", nargs="?", default="", metavar="NAME", help="join: the network's name")
    p_wifi.add_argument("--password-stdin", action="store_true", help="join: read the password from stdin")
    p_wifi.add_argument("--open", action="store_true", help="join: a network with no password")
    p_of = verb("office", help="the Office playground — its departments, who sits where, and its look")
    p_of.add_argument("action", nargs="?", default="show",
                      choices=["show", "list", "styles", "style", "name", "move", "dept-rm", "meeting",
                               "lounge", "decor", "pet", "look", "setting", "island", "town", "towns", "tour", "design", "snap", "picture", "visit"])
    p_of.add_argument("args", nargs="*", help="move: AGENT [DEPARTMENT] · style: pop|loft|tower|cozy|space|garden|night"
                                              " · design: a description in words · snap: telegram|whatsapp"
                                              " · picture: FILE.png · visit: LINK"
                                              " · setting: island|islands|canals|castle|forest"
                                              " · island: setting NAME | houses DEPARTMENT N | train on|off | trees few|some|lots"
                                              " · island look FIELD VALUE | look none"
                                              " · towns: use NAME | keep NAME | add FILE | export NAME FILE | rm NAME | undo"
                                              " · town: what you built in the Town's game | undo")
    p_of.add_argument("--color", default="", help="move: the colour of a NEW department")
    p_of.add_argument("--user", default="", help="whose office, on a machine with users")
    p_cx = verb("context", help="what a chat is told about you and this machine, part by part")
    p_cx.add_argument("text", nargs="*", help="a question, as you'd ask it")
    p_cx.add_argument("--all", action="store_true", help="print the text itself")
    p_cx.add_argument("--user", default="", help="whose, on a machine with users")
    p_pa = verb("paths", help="a chat as a tree: go back to any answer, take another way, compare two")
    p_pa.add_argument("conv", nargs="?", default="", help="the chat: its id or part of its title (default: the newest)")
    p_pa.add_argument("rest", nargs="*", help="go TURN · switch PATH · name PATH NAME · compare ONE OTHER")
    p_pa.add_argument("--user", default="", help="whose chat, on a machine with users")
    p_tt = verb("timetravel", help="rewind files, memory and the graph to before an agent's step")
    p_tt.add_argument("action", nargs="?", default="list", choices=["list", "plan", "rewind"])
    p_tt.add_argument("id", nargs="?", default="", help="plan/rewind: the checkpoint id from `list`")
    p_tt.add_argument("--conv", default="", help="list: one conversation's checkpoints")
    p_tt.add_argument("-n", default="30", help="list: how many")
    p_tt.add_argument("--yes", action="store_true", help="rewind: really do it")
    p_tt.add_argument("--user", default="", help="whose timeline, on a machine with users")
    p_tm = verb("terminal", help="terminal sessions that outlive their window; attach one over SSH")
    p_tm.add_argument("action", nargs="?", default="list", choices=["list", "attach", "end"])
    p_tm.add_argument("id", nargs="?", default="", help="attach: a session id or name, or 'new' · end: the id")
    p_wn = verb("windows", help="the live windows: the shared browser, terminal sessions, apps in windows")
    p_wn.add_argument("action", nargs="?", default="list", choices=["list", "end"])
    p_wn.add_argument("id", nargs="?", default="", help="end: a terminal session or app window id")
    p_ar = verb("arena", help="the same task to two to four brains at once, side by side")
    p_ar.add_argument("action", nargs="?", default="list", choices=["list", "brains", "run", "show", "stop"])
    p_ar.add_argument("arg", nargs="?", default="", help="run: the task · show/stop: the arena id")
    p_ar.add_argument("--vs", action="append", help="a brain: its number from `bento arena brains`, "
                                                    "or EXECUTOR:MODEL (repeat 2 to 4 times)")
    p_ar.add_argument("--user", default="", help="whose arena, on a machine with users")
    p_tr = verb("train", help="make a small language model of your own: examples, a fine-tune, a check")
    p_tr.add_argument("action", nargs="?", default="status",
                      choices=["status", "install", "make", "bases", "datasets", "data", "search", "preview", "import", "file", "devices", "write",
                               "answer", "start", "jobs", "log", "stop", "models", "examples", "try", "ollama"])
    p_tr.add_argument("rest", nargs="*", help='make "what it should do" · search WORDS · preview/import OWNER/NAME · '
                                              'file PATH · write "the task" · answer DATASET · start DATASET · '
                                              'log/stop JOB · examples/try/ollama MODEL')
    p_tr.add_argument("--task", default="", help="the instruction the small model works under")
    p_tr.add_argument("--name", default="")
    p_tr.add_argument("--count", type=int, default=0, help="examples to write (make, write) or to show (examples)")
    p_tr.add_argument("--rows", type=int, default=0, help="import: how many rows to take (default 2000) · devices: days back (default 7)")
    p_tr.add_argument("--prompt", default="", help="preview, import: the column that is the prompt")
    p_tr.add_argument("--answer", default="", help="preview, import: the column that is the answer")
    p_tr.add_argument("--config", default="", help="preview, import: the Hub dataset's config")
    p_tr.add_argument("--split", default="", help="preview, import: the split (train by default)")
    p_tr.add_argument("--base", default="", help="the student: owner/name on the Hugging Face Hub (bento train bases)")
    p_tr.add_argument("--epochs", type=float, default=0)
    p_tr.add_argument("--lr", type=float, default=0)
    p_tr.add_argument("--max-length", type=int, default=0, dest="max_length")
    p_tr.add_argument("--no-wait", action="store_true", help="start: return at once")
    p_tr.add_argument("--yes", action="store_true", help="make, install: don't ask first")
    p_tr.add_argument("--user", default="", help="whose, on a machine with users")
    p_demo = verb("demo", help="a warehouse to play with: a hub, three zone Pis and six ESP32s, simulated")
    p_demo.add_argument("name", nargs="?", default="", help="the demo: warehouse")
    p_demo.add_argument("action", nargs="?", default="start", choices=["start", "stop", "status", "floor", "poke"])
    p_demo.add_argument("rest", nargs="*", help="poke: NODE ENTITY VALUE")
    p_demo.add_argument("--scripted", action="store_true", help="the hub runs on the scripted brain: free and offline")
    p_demo.add_argument("--fresh", action="store_true", help="set it up again from nothing")
    p_demo.add_argument("--no-wait", action="store_true", help="start it and return")
    p_demo.add_argument("--open", action="store_true", help="open the floor page when it is ready")
    p_dr = verb("drama", help="the crew's latest drama as a story; strip FILE.png paints it")
    p_dr.add_argument("action", nargs="?", default="show", choices=["show", "story", "beats", "strip", "clear"])
    p_dr.add_argument("file", nargs="?", default="", help="strip: where to write the PNG")
    p_dr.add_argument("-n", default="20", help="beats: how many")
    p_dr.add_argument("--user", default="", help="whose crew, on a machine with users")
    p_link = verb("link", help="linked teams — another machine (mTLS) or another account here")
    p_link.add_argument("action", nargs="?", default="list",
                        choices=["list", "request", "requests", "approve", "deny", "say", "chat",
                                 "listen", "invite", "join", "redeem", "remove", "allow", "disallow", "mine",
                                 "let", "unlet", "standing", "missions", "stop", "resume", "pass", "files"])
    p_link.add_argument("arg1", nargs="?", default="",
                        help="request: the other machine's address, or 'account' · say/chat: the link · "
                             "approve/deny: the "
                             "request's id · listen: on|off · invite: machine|account · join: the invite · "
                             "redeem: the code · pass: the agent to lend · remove/allow/disallow/mine/let/unlet/standing/missions/stop/"
                             "resume/files: the link")
    p_link.add_argument("arg2", nargs="?", default="",
                        help="say: the message · request account: the account · invite/join/request: a label · "
                             "pass: machine|account · "
                             "allow/disallow/let: one of your agents · mine: on|off · unlet: the id · "
                             "stop/resume: their mission")
    p_link.add_argument("rest", nargs="*", help=argparse.SUPPRESS)
    p_link.add_argument("--days", type=float, default=None,
                        help="let: the standing permission ends after this many days")
    p_link.add_argument("--minutes", type=int, default=None,
                        help="pass: how long the agent is lent (1 to 60, default 10)")
    p_link.add_argument("--user", default="", help="whose links, on a machine with users")
    p_team = verb("team", help="which AI provider each agent answers on — list, pin one, or the switch")
    p_team.add_argument("action", nargs="?", default="list",
                        choices=["list", "set", "backups", "own", "talk", "matrix", "allow", "block", "ask",
                                 "limits", "draft", "freetalk", "log"])
    p_team.add_argument("name", nargs="?", default="",
                        help="set: the agent · own: on|off · talk: matrix|swarm|off · allow/block/ask: the asker "
                             "· draft: what the new agent should do, in words "
                             "· freetalk: what they talk about, or stop")
    p_team.add_argument("model", nargs="?", default="",
                        help="set: provider/model, or an agent CLI such as antigravity-cli/gemini-4-neon-high, "
                             "codex/default or claude-code/sonnet ('' = this machine's brain) "
                             "· backups: the models tried next, comma-separated ('clear' for none) "
                             "· allow/block/ask: the one asked")
    p_team.add_argument("more", nargs="*", default=[], help="limits: more name=value pairs")
    p_team.add_argument("--user", default="", help="whose agents, on a machine with users")
    p_team.add_argument("--yes", action="store_true",
                        help="draft: save what was drafted without asking · freetalk: I understand, start it")
    p_team.add_argument("--minutes", type=int, default=5, help="freetalk: stop after this many minutes (5, 10 or 20)")
    p_team.add_argument("--messages", type=int, default=20, help="freetalk: stop after this many messages (up to 40)")
    p_team.add_argument("--agents", default="", help="freetalk: who talks, comma-separated (default: all)")
    p_team.add_argument("--act", action="store_true", help="freetalk: let them use their tools too")
    p_ethics = verb("ethics", help="the ethics check: its rules, your switch, check a command, the score and flags, the library")
    p_ethics.add_argument("action", nargs="?", default="",
                          choices=["", "show", "check", "own", "prove", "proved", "forget", "flags", "report", "score", "clear", "library", "reviewer"])
    p_ethics.add_argument("rest", nargs=argparse.REMAINDER)
    p_sites = verb("sites", help="websites your browser is signed in to for your agent: list, sign in, forget")
    p_sites.add_argument("action", nargs="?", default="list", choices=["list", "signin", "forget"])
    p_sites.add_argument("site", nargs="?", default="")
    p_sites.add_argument("--window", action="store_true",
                         help="sign in in a normal window on this computer's screen, for Google sign-in")
    p_twin = verb("twin", help="your agent's other self on another agent CLI: show, set or remove it")
    p_twin.add_argument("action", nargs="?", default="show", choices=["show", "set", "off", "add", "drop", "backup"])
    p_twin.add_argument("engine", nargs="?", default="", help="set: the CLI it runs on (claude-code, codex, antigravity-cli)")
    p_twin.add_argument("model", nargs="?", default="", help="set: that CLI's model, or leave it out for its own setting")
    p_twin.add_argument("--every", action="store_true", help="set: a second opinion on every question, not only @both")
    p_twin.add_argument("--no-fallback", action="store_true", help="set: don't let it answer when your agent's brain is down")
    p_twin.add_argument("--name", default="", help="set: what it is called (default: your agent's name and the CLI)")
    p_twin.add_argument("--backup", action="append", default=None,
                        help="set/add/backup: a brain it answers on when its CLI can't run (codex/default, openai/MODEL); up to 2")
    p_twin.add_argument("--user", default="", help="an account's other self (admins)")
    p_self = verb("self", help="what this Bento can do here, where it fell short lately, and its self-check")
    p_self.add_argument("action", nargs="?", default="show",
                        choices=["show", "gaps", "check", "on", "off", "at", "ai", "review"])
    p_self.add_argument("rest", nargs="*")
    p_self.add_argument("--days", type=int, default=14, help="gaps: how far back to read")
    p_self.add_argument("--user", default="", help="an account's (admins)")
    p_sugg = verb("suggest", help="what Bento proposes, and your answer: yes, later or never")
    p_sugg.add_argument("action", nargs="?", default="list",
                        choices=["list", "yes", "later", "never", "undo", "again", "on", "off"])
    p_sugg.add_argument("rest", nargs="*")
    p_sugg.add_argument("--user", default="", help="an account's (admins)")
    p_svc = verb("services", help="search for the services a kind of work needs (trading, video, accounting…): "
                                  "Bento's checked list, the public registry, npm and GitHub")
    p_svc.add_argument("words", nargs="*", help="the kind of work in your own words")
    p_svc.add_argument("--names", default="", help="services to look for, comma separated")
    p_svc.add_argument("--user", default="", help="an account's (admins)")
    p_brw = verb("browser", help="the browser Bento drives, and getting it one of its own")
    p_brw.add_argument("action", nargs="?", default="status",
                       choices=["status", "install", "update", "check", "remove", "deps", "auto", "allow"])
    p_brw.add_argument("value", nargs="?", default="", help="auto: on or off")
    p_brw.add_argument("--yes", action="store_true", help="don't ask before the download or the remove")
    p_brw.add_argument("--force", action="store_true", help="update: fetch it again even when it is the newest")
    p_scr = verb("scripts", help="code your agents keep and run again: list, show, approve, take-back, remove")
    p_scr.add_argument("action", nargs="?", default="list", choices=["list", "show", "approve", "take-back", "remove"])
    p_scr.add_argument("name", nargs="*")
    p_scr.add_argument("--user", default="", help="whose scripts, on a machine with accounts")
    p_recs = verb("recordings", help="flows: steps kept to replay with no AI (new, list, show, run, step, plan, remove)")
    p_recs.add_argument("action", nargs="?", default="list", choices=["list", "show", "run", "remove", "step", "unstep", "new", "plan"])
    p_recs.add_argument("name", nargs="*", help="the recording's name")
    p_recs.add_argument("--want", default="", help="plan: what the flow should do, in your words (the AI proposes steps)")
    p_recs.add_argument("--value", action="append", help="run: a value it asks for, as name=text (repeatable)")
    p_recs.add_argument("--yes", action="store_true", help="don't ask before a replay that posts or sends, or a remove")
    p_recs.add_argument("--user", default="", help="an account's recordings (admins)")
    p_recs.add_argument("--code", default="", help="step: Python to run")
    p_recs.add_argument("--ask", default="", help="step: which agent to ask (with --task)")
    p_recs.add_argument("--task", default="", help="step: what to ask; {last} is the step before's answer")
    p_recs.add_argument("--app", default="", help="step: which app to ask (with --service, --input)")
    p_recs.add_argument("--service", default="", help="step: the app's action")
    p_recs.add_argument("--input", default="", help="step: what to give the app")
    p_recs.add_argument("--send", default="", choices=["", "telegram", "whatsapp", "notify"], help="step: where to send (with --text)")
    p_recs.add_argument("--text", default="", help="step: what to send")
    p_recs.add_argument("--at", type=int, default=-1, help="step: put it before this step number (1 = first); unstep: which to take out")
    p_home = verb("home", help="what waits for you, what is being made, what's ready, and the next thing to do")
    p_home.add_argument("--user", default="", help="whose, on a machine with accounts")
    p_next = verb("next", help="the next important thing, with its plan (later or never puts it away)")
    p_next.add_argument("action", nargs="?", default="show", choices=["show", "later", "never"])
    p_next.add_argument("--user", default="", help="whose, on a machine with accounts")
    p_goal = verb("goals", help="what you want to reach: the plan, today's step, and one word to record it", aliases=("goal",))
    p_goal.add_argument("action", nargs="?", default="list",
                        choices=["list", "today", "show", "plan", "add", "step", "done", "skip", "move", "now", "reopen", "answer", "pick",
                                 "progress", "start", "tie", "change", "aim", "think", "say", "redirect", "wake", "rethink", "yes", "no", "pause", "carry-on", "all-in", "reached", "drop", "delete", "box"])
    p_goal.add_argument("rest", nargs="*", help="the goal (a few words of it), then the step, answer or number (change: the new number; aim: a smaller goal; say, redirect: your words; think: thinking, research, data, knows or ran); box: the goal, then what stands for it")
    p_goal.add_argument("--day", default="", help="a date like 2027-03-14, today or tomorrow: the finish, or the step's day")
    p_goal.add_argument("--target", default="", help="add: how you'll know it's reached")
    p_goal.add_argument("--step", action="append", help="add: a step, with @2027-01-31 after it for its day (repeat it)")
    p_goal.add_argument("--note", default="", help="done, skip, move, progress: what happened")
    p_goal.add_argument("--yes", action="store_true", help="plan, delete: don't ask")
    p_goal.add_argument("--user", default="", help="whose goals, on a machine with accounts")
    p_mis = verb("mission", help="what is being done now for your goals and on its own: see one, stop it, say yes, tell its goal something", aliases=("missions",))
    p_mis.add_argument("action", nargs="?", default="list",
                       choices=["list", "show", "stop", "tell", "join", "leave", "start", "say", "redirect", "back", "next", "skip", "knows", "right", "wrong", "reword", "forget",
                                "confirms", "yes", "no", "answer", "allow", "disallow", "paper", "real", "stop-at", "pause", "resume", "wake", "rethink", "limits", "end", "delete",
                                "look", "ask", "free", "ask-each", "room"])
    p_mis.add_argument("rest", nargs="*", help="the mission (its id from the list) or the goal, then what to say (say, redirect, next, knows), a number from `show` (back, right, wrong, "
                                               "reword, forget), or each, direction or never (confirms); for yes, no, answer and allow, the question's id. look NAME thinking, research, data, knows or ran; ask NAME a question")
    p_mis.add_argument("--now", action="store_true", help="next: do it now, not at its next look")
    p_mis.add_argument("--target", default="", help="start: how you'll know it's reached")
    p_mis.add_argument("--measure", default="", help="start: how progress is counted")
    p_mis.add_argument("--day", default="", help="start: a date like 2027-03-14")
    p_mis.add_argument("--company", default="", help="start: whose people work on it, or none")
    p_mis.add_argument("--service", action="append", help="start, limits: a connected service it may use (repeat it; none takes them all away)")
    p_mis.add_argument("--each", default="", help="allow: the most one may cost")
    p_mis.add_argument("--per-day", default="", help="allow: the most a day")
    p_mis.add_argument("--total", default=None, help="allow: the most in all")
    p_mis.add_argument("--times", type=int, default=3, help="allow: how many a day")
    p_mis.add_argument("--unit", default="", help="allow: what the amount is in, like $ or credits")
    p_mis.add_argument("--amount", default=None, help="allow: the part that says what it costs, or two to multiply (quantity,price)")
    p_mis.add_argument("--change", default=None, help="allow: the parts that may differ next time, with commas")
    p_mis.add_argument("--limit", action="append", help="start, limits: looks=24, sends=2, minutes=5 or tokens=2000000 (repeat it). tokens=none and looks=none take that daily limit off")
    p_mis.add_argument("--all", dest="all_goals", action="store_true", help="limits: for every goal you have going, not only this one")
    p_mis.add_argument("--new", dest="new_goals", action="store_true", help="limits: for the goals you start from now on too")
    p_mis.add_argument("--lines", type=int, default=12, help="show: how many lines of what happened")
    p_mis.add_argument("--why", action="store_true", help="show: why it did each thing and what it expected")
    p_mis.add_argument("--yes", action="store_true", help="start, delete: don't ask")
    p_mis.add_argument("--user", default="", help="whose missions, on a machine with accounts")
    p_proj = verb("project", help="your projects: something to make, with a team, its own knowledge, git and extensions",
                  aliases=("projects",))
    p_proj.add_argument("action", nargs="?", default="list",
                        choices=["list", "kinds", "templates", "github", "new", "show", "versions", "edit", "team", "brief", "know",
                                 "autonomy", "link", "forget", "delete"])
    p_proj.add_argument("rest", nargs="*")
    p_proj.add_argument("--for-goal", default="", help="new: which of your goals it works towards")
    p_proj.add_argument("--kind", default="saas", choices=["saas", "landing", "mobile", "api", "social", "ads", "custom"])
    p_proj.add_argument("--title", default="")
    p_proj.add_argument("--goal", default="", help="new, brief: what the project is for")
    p_proj.add_argument("--audience", default="", help="new, brief: who it's for")
    p_proj.add_argument("--company", default="", help="new: work in this company of yours (its name or id)")
    p_proj.add_argument("--nobody", action="store_true", help="new, with --company: add nobody, use its people")
    p_proj.add_argument("--repo", default="", help="new: start from this GitHub repository (owner/name)")
    p_proj.add_argument("--local", action="store_true", help="new: keep the repository on this computer only")
    p_proj.add_argument("--public", action="store_true", help="new: make the GitHub repository public")
    p_proj.add_argument("--ask", action="store_true", help="new: every push and pull request asks too")
    p_proj.add_argument("--agent", default="", help="team add: one of your agents")
    p_proj.add_argument("--about", default="", help="team add, with --title: what they do")
    p_proj.add_argument("--department", default="", help="team add: which department they sit in")
    p_proj.add_argument("--move", action="store_true", help="team add: move an agent from another company")
    p_proj.add_argument("--people", action="store_true", help="delete: also the people (and company) made for it")
    p_proj.add_argument("--folder", action="store_true", help="delete: also its folder on this computer")
    p_proj.add_argument("--knowledge", action="store_true", help="delete: also what it knows")
    p_proj.add_argument("--yes", action="store_true")
    p_proj.add_argument("--user", default="")
    p_kg = verb("kg", help="the knowledge graph: search it, fill it from memory, take a fact back")
    p_kg.add_argument("action", nargs="?", default="show", choices=["show", "search", "fill", "forget"])
    p_kg.add_argument("rest", nargs="*")
    p_kg.add_argument("--setup", action="store_true", help="show/search: include your companies and projects")
    p_kg.add_argument("--limit", type=int, default=60)
    p_kg.add_argument("--user", default="")
    p_notify = verb("notify", help="the phones and browsers that hear from Bento when it's closed")
    p_notify.add_argument("action", nargs="?", default="devices", choices=["devices", "test", "off"],
                          help="devices (the list), test (send one), off (stop one, or all of them)")
    p_notify.add_argument("device", nargs="*", help="which one: its name or the start of its id. None means all")
    p_notify.add_argument("--yes", action="store_true", help="don't ask before off")
    p_notify.add_argument("--user", default="", help="whose devices, on a machine with accounts")

    p_ways = verb("ways", help="how you want kinds of work done: here, a tool server, a skill or an agent")
    p_ways.add_argument("action", nargs="?", default="list", choices=["list", "set", "forget"])
    p_ways.add_argument("rest", nargs="*")
    p_ways.add_argument("--everywhere", action="store_true", help="set: for every company, not only the open one")
    p_ways.add_argument("--agent", default="", help="set: only for this agent's work")
    p_ways.add_argument("--user", default="", help="an account's ways (admins)")
    p_ways.add_argument("--yes", action="store_true", help="forget all: don't ask")
    p_handoff = verb("handoff", help="sign-in links for your phone: are they offered, what is open, close it")
    p_handoff.add_argument("action", nargs="?", default="status", choices=["status", "on", "off", "close"])
    p_voice = verb("voice", help="which engine reads your agents aloud: this browser, this computer, "
                                  "ElevenLabs, OpenAI or Google Cloud")
    p_voice.add_argument("action", nargs="?", default="show", choices=["show", "set", "voices", "try", "get"], help="get: the natural voices, free, 350 MB")
    p_voice.add_argument("name", nargs="?", default="",
                         help="set/voices: the engine (browser, natural, system, elevenlabs, openai, google)")
    p_voice.add_argument("--key", default=None, help="set: the engine's API key ('' removes it)")
    p_voice.add_argument("--voice", default=None, help="set: your lead's voice on that engine")
    p_voice.add_argument("--text", default="", help="try: what to say")
    p_voice.add_argument("--agent", default="", help="try: say it as this agent")
    p_voice.add_argument("-o", "--out", default="", help="try: where to write the audio")
    p_vault = verb("vault", help="the secrets this machine keeps for you — where, how protected, "
                                  "and which; never their values")
    p_vault.add_argument("action", nargs="?", default="status",
                         choices=["status", "list", "forget", "revoke", "reinstate", "away", "code", "at-rest"])
    p_vault.add_argument("name", nargs="?", default="", help="forget/away: the secret's name")
    p_vault.add_argument("mode", nargs="?", default="",
                         help="away: off (only while signed in) | always (until revoked) | until | once")
    p_vault.add_argument("--days", type=float, default=None, help="away until: how many days")
    p_vault.add_argument("--user", default="", help="which account's vault, on a machine with users")
    for _aid, _acts in (("mail", ["show", "set", "test", "search", "read", "signin", "signout"]),
                        ("calendar", ["show", "set", "test", "today", "week", "signin", "signout"])):
        _pa = verb(_aid, help=f"the {_aid} account the agent may read for you — "
                                f"the terminal half of Settings → Accounts")
        _pa.add_argument("action", nargs="?", default="show", choices=_acts)
        _pa.add_argument("query", nargs="?", default="",
                         help="search words, or the uid for `read`")
        _pa.add_argument("--preset", default="", help="gmail | outlook | icloud | fastmail | custom "
                                                       "(mail) · google | outlook | icloud | fastmail | nextcloud | ics (calendar)")
        _pa.add_argument("--username", default="", help="address / user name")
        _pa.add_argument("--password", default="", help="an APP password — never your login password")
        _pa.add_argument("--host", default="", help="mail: the IMAP host")
        _pa.add_argument("--send", action="store_true", help="signin: also ask to SEND (always asks per message)")
        _pa.add_argument("--port", default="", help="mail: the IMAP port")
        _pa.add_argument("--url", default="", help="calendar: the ICS address or CalDAV URL")
        _pa.add_argument("--kind", default="", help="calendar: ics | caldav")
        _pa.add_argument("--name", default="", help="calendar: what to call it")
        _pa.add_argument("--on", action="store_true", help="switch it on")
        _pa.add_argument("--off", action="store_true", help="switch it off")
        _pa.add_argument("--sender", default="", help="mail search: From matches")
        _pa.add_argument("--unread", action="store_true", help="mail search: unread only")
        _pa.add_argument("--days", default="", help="mail search: how far back")
        _pa.add_argument("--folder", default="", help="mail: IMAP folder (INBOX)")
        _pa.add_argument("--limit", default="", help="mail search: at most this many")
    p_remote = verb("remote", help="show or change remote access (reach this desktop from your phone)")
    p_remote.add_argument("--on", action="store_true", help="enable remote access (needs a passphrase)")
    p_remote.add_argument("--off", action="store_true", help="disable it and go back to loopback only")
    p_remote.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                          help="a name this machine also answers to (a domain in front of it). *.example.com covers a domain")
    p_remote.add_argument("--forget-host", action="append", default=[], metavar="NAME",
                          help="stop answering to a name added with --allow-host")
    p_remote.add_argument("--passphrase", default="", help="set the sign-in passphrase (prompted if omitted)")
    p_remote.add_argument("--bind", default="", help="interface to listen on once enabled (default 0.0.0.0)")
    p_remote.add_argument("--port", type=int, default=0,
                          help="the port this machine answers on, saved to config "
                               "(the service picks it up on `bento service install`)")

    # Every graphical capability needs a way in from a terminal too — a headless
    # Pi reached over SSH is a first-class way to run AgentOS, not an edge case.
    p_apps = verb("apps", help="find, install and remove native applications")
    p_apps.add_argument("action", nargs="?", default="list",
                        choices=["list", "search", "install", "remove"])
    p_apps.add_argument("name", nargs="?", default="", help="query, or the package to act on")
    p_apps.add_argument("--backend", default="", help="flatpak, apt, dnf or pacman")

    p_studio = verb("studio", help="your apps' source: list, check, pull, push or edit one "
                                   "from a terminal")
    p_studio.add_argument("action", nargs="?", default="list",
                          choices=["list", "check", "pull", "push", "edit", "new", "samples", "services", "db",
                                   "map", "versions", "rollback", "needs"])
    p_studio.add_argument("name", nargs="?", default="",
                          help="the app's name (with samples: list, build or check)")
    p_studio.add_argument("file", nargs="?", default="",
                          help="with pull/push/check: the .html file (pull prints when omitted); "
                               "with rollback: the version number")
    p_studio.add_argument("--force", action="store_true",
                          help="push even when the app changed since you pulled it")
    p_studio.add_argument("--user", default="", help="whose apps, on a machine with accounts")

    p_mcp = verb("mcp", help="MCP servers — what is connected, and add the "
                                       "first-party ones (Canva, Higgsfield, Notion…)")
    p_mcp.add_argument("action", nargs="?", default="list",
                       choices=["list", "catalog", "find", "add", "connect", "signout", "disconnect", "claude", "key", "keys", "drop", "stdio"])
    p_mcp.add_argument("--parts", default="", help="with key: goals,projects,companies,missions,agents,apps (all when left out)")
    p_mcp.add_argument("--read-only", action="store_true", help="with key: it can't ask for changes")
    p_mcp.add_argument("--days", type=float, default=0, help="with key: when it ends by itself")
    p_mcp.add_argument("--user", default="", help="with key, keys and drop: which account")
    p_mcp.add_argument("name", nargs="?", default="",
                       help="with add: a catalogue key (canva, higgsfield…); with find: what to look "
                            "for (best first, as Chat ranks it); with claude: a "
                            "connector's name or all; otherwise a configured server name")

    p_mode = verb("mode", help="how much a chat asks you: ask, auto or don't ask")
    p_mode.add_argument("chat", nargs="?", default="", help="a chat's id (or its start); none for the account's")
    p_mode.add_argument("mode", nargs="?", default="", help="ask, auto, dont, or account")
    p_mode.add_argument("--user", default="", help="which account, on a machine with accounts")

    p_quar = verb("quarantine",
                            help="what the OS stopped for running away, and let it go again")
    p_quar.add_argument("action", nargs="?", default="list",
                        choices=["list", "history", "release"])
    p_quar.add_argument("id", nargs="?", default="", help="with release: the hold id")
    p_quar.add_argument("--mode", default="once", choices=["once", "forever", "deleted"],
                        help="once (still watched), forever (an exemption), deleted")

    p_rd = verb("remote-desktop",
                          help="the browser remote desktop — use the real screen from a phone")
    p_rd.add_argument("--on", action="store_true", help="start it")
    p_rd.add_argument("--off", action="store_true", help="stop it")

    p_mode = verb("session", help="show or pin the desktop run mode (auto | de | hosted | kiosk)")
    p_mode.add_argument("action", nargs="?", default="show", choices=["show", "mode", "run"])
    p_mode.add_argument("value", nargs="?", default="",
                        help="with `mode`: auto, de, hosted or kiosk")

    # Set here rather than at construction: it counts the catalogue, and the
    # catalogue is not complete until the last verb above has registered.
    hidden = len(VERBS) - len([v for v in VERBS if v in EVERYDAY])
    parser.epilog = (f"{len(VERBS)} commands in all — `{parser.prog} help --all` lists "
                     f"the other {hidden}.\n"
                     f"New machine? `{parser.prog} setup` walks the whole thing.")
    parser.formatter_class = argparse.RawDescriptionHelpFormatter

    args = parser.parse_args()
    if args.cmd == "help":
        raise SystemExit(_help_cli(parser, sub, VERBS, EVERYDAY, args))
    if args.cmd == "doctor":
        doctor(fix=getattr(args, "fix", False), session=getattr(args, "session", False), every=getattr(args, "all", False))
    elif args.cmd == "ask":
        ask(" ".join(args.prompt), args.model, args.full)
    elif args.cmd == "eval":
        eval_cmd(args)
    elif args.cmd == "usage":
        usage_cmd(args)
    elif args.cmd == "forward":
        forward_cmd(args.engine)
    elif args.cmd == "brain" and args.executor == "fallbacks":
        _fallbacks_cli(args.model or "")
    elif args.cmd == "brain" and args.executor == "agents":
        _brain_agents_cli(" ".join(x for x in (args.model, getattr(args, "which", None)) if x))
    elif args.cmd == "brain":
        brain_cmd(args.executor, args.model)
    elif args.cmd == "profile":
        profile_cmd(args.profile)
    elif args.cmd == "tunnel":
        tunnel_cmd(args.on, args.off, args.public, args.provider, args.install)
    elif args.cmd in ("log", "logs"):
        raise SystemExit(_log_cli(args))
    elif args.cmd == "folders":
        folders_cmd(args.action, args.path, args.mode, args.users)
    elif args.cmd == "channels":
        if args.channel == "approvals":
            channels_approvals(args.set, args.account)
        elif args.channel == "news":
            channels_news(args.mute, args.unmute, args.account, args.place)
        elif args.channel == "who":
            channels_who(args.allow, args.block)
        else:
            channels_cmd(args.channel, args.on, args.off, args.posture, args.set, args.pair, args.unpair)
    elif args.cmd == "delegate":
        delegate(" ".join(args.prompt), args.dir, args.tools, args.model, args.budget)
    elif args.cmd == "app":
        from . import desktop
        desktop.app_mode()
    elif args.cmd == "setup":
        # The arc, not the old five-question form: the same catalogue and the same
        # probe the browser wizard uses, so a machine set up half way in one and
        # finished in the other picks up exactly where it was left.
        from . import setup_tui
        cfg, store = _open_store(getattr(args, "user", ""))
        from . import provision as _prov
        if _prov.from_hub(cfg) and not getattr(args, "again", False):
            # the hub chooses everything; asking here would answer for it
            sys.exit("  This machine is being set up from the Bento that installed it: nothing to answer here.\n"
                     "  To set it up here instead:  bento pool wait off  then  bento setup")
        if getattr(args, "news", False):
            setup_tui.news(cfg, store)
            return
        if getattr(args, "again", False):
            # the desktop's "Walk me through it": skips and confirmations cleared, the
            # arc from the top — onboarding.restart, which never deletes anything
            from . import onboarding as _ob
            from . import config as _cfgmod
            _ob.restart(cfg)
            _cfgmod.save_config(cfg)
            print("  Walking every step again — nothing has been deleted. (A wipe is `bento reset`.)")
        setup_tui.run(cfg, store, guide=True)
    elif args.cmd == "reset":
        _reset_cli(args)
    elif args.cmd == "backup":
        _backup_cli(args)
    elif args.cmd == "restore":
        _restore_cli(args)
    elif args.cmd == "keep":
        # Where a cloud machine on a host that forgets its disk keeps its home (keep.py).
        # Run by the container's entrypoint before the server starts, and by a person.
        from . import keep
        try:
            if args.action == "restore":
                r = keep.restore()
                if not r.get("restored"):
                    print(f"  nothing restored: {r.get('why')}")
            elif args.action == "save":
                r = keep.save(force=True)
                print(f"  saved to {r['where']} ({keep._size(r['bytes'])}, {r['seconds']}s)"
                      if r.get("saved") else f"  not saved: {r.get('why')}")
            else:
                st = keep.status()
                print(f"  {st['line'] or 'This machine keeps its own disk; nothing is kept in storage.'}")
                if st["prefix"] and st["enabled"]:
                    print(f"  under {st['prefix']}/ in the bucket")
                if st["restore_note"]:
                    print(f"  {st['restore_note']}")
                if not st["enabled"]:
                    print("  To keep it, set " + ", ".join(keep.ENVS) + " (any S3-compatible storage).")
                    p = keep.PROVIDERS[0]
                    print(f"  {p['name']}: {p['free']}. {p['card']} {p['signup']}")
        except keep.KeepError as e:
            print(f"  ✗ {e}")
            sys.exit(1)
    elif args.cmd == "cloud":
        # The terminal face of Settings → System → Put Bento in the cloud: the same
        # options, read from clouddeploy.py with the server down.
        from . import clouddeploy
        from . import config as cfgmod
        if getattr(args, "where", ""):
            _cloud_host_cli(args)
        elif args.json:
            print(json.dumps({"options": clouddeploy.options(cfgmod.load_config()),
                              "not_offered": clouddeploy.NOT_OFFERED,
                              "after": clouddeploy.after()}, indent=2))
        else:
            print(clouddeploy.text(cfgmod.load_config()))
    elif args.cmd == "standby":
        _standby_cli(args)
    elif args.cmd == "cloudflare":
        _cloudflare_cli(args)
    elif args.cmd == "tui":
        from . import config as cfgmod
        if cfgmod.is_first_run():
            from . import setup_tui
            setup_tui.run(guide=True)
        try:
            from . import tui_app          # full-screen Textual UI
            tui_app.run()
        except ImportError:
            import asyncio as _a            # fallback: simple REPL
            from . import clitui
            try:
                _a.run(clitui.run_tui())
            except KeyboardInterrupt:
                pass
    elif args.cmd == "installer":
        from . import installer
        if args.only:
            raise SystemExit(installer.run_only(args.only))
        raise SystemExit(installer.run(session_only=args.session, assume_yes=args.yes))
    elif args.cmd == "install":
        from . import desktop
        desktop.install(autostart=not args.no_service, open_at_login=not args.no_login)
    elif args.cmd == "uninstall":
        from . import desktop
        desktop.uninstall()
    elif args.cmd == "update":
        raise SystemExit(_update_cli(args))
    elif args.cmd == "version":
        raise SystemExit(_version_cli(args))
    elif args.cmd == "hands":
        raise SystemExit(_hands_cli(args))
    elif args.cmd == "agents":
        raise SystemExit(_agents_cli(args))
    elif args.cmd == "service":
        raise SystemExit(_service_cli(args))
    elif args.cmd == "restart":
        raise SystemExit(_restart_cli(args))
    elif args.cmd == "autostart":
        from . import desktop
        desktop.enable_login_app(not args.off)
    elif args.cmd == "install-session":
        from . import session
        if args.remove:
            session.remove(autologin=args.autologin)
        else:
            session.install(wayland=not args.x11, autologin=args.autologin,
                            force=args.force)
    elif args.cmd == "space":
        _space_cli(args)
    elif args.cmd == "timeline":
        _timeline_cli(args)
    elif args.cmd == "video":
        _video_cli(args)
    elif args.cmd == "assets":
        _assets_cli(args)
    elif args.cmd == "audit":
        _audit_cli(args)
    elif args.cmd == "security":
        _security_cli(args)
    elif args.cmd == "integrity":
        sys.exit(_integrity_cli(args))
    elif args.cmd == "grants":
        _grants_cli(args)
    elif args.cmd == "registry":
        _registry_cli(args)
    elif args.cmd == "flow":
        _flow_cli(args)
    elif args.cmd == "openclaw":
        _openclaw_cli(args)
    elif args.cmd == "agent":
        _agent_cli(args)
    elif args.cmd == "job":
        _job_cli(args)
    elif args.cmd == "user":
        _user_cli(args)
    elif args.cmd == "config":
        raise SystemExit(_config_cli(args))
    elif args.cmd == "oversight":
        raise SystemExit(_oversight_cli(args))
    elif args.cmd == "brief":
        _brief_cli(args)
    elif args.cmd == "trace":
        raise SystemExit(_trace_cli(args))
    elif args.cmd == "stage":
        raise SystemExit(_stage_cli(args))
    elif args.cmd == "skills":
        raise SystemExit(_skills_cli(args))
    elif args.cmd == "mind":
        _mind_cli(args)
    elif args.cmd == "link":
        _link_cli(args)
    elif args.cmd == "team":
        _team_cli(args)
    elif args.cmd == "avatar":
        _avatar_cli(args)
    elif args.cmd == "intent":
        _intent_cli(args)
    elif args.cmd == "company":
        _company_cli(args)
    elif args.cmd == "pool":
        _pool_cli(args)
    elif args.cmd == "network":
        _network_cli(args)
    elif args.cmd == "face":
        _face_cli(args)
    elif args.cmd == "hardware":
        # discovery only reads (hardware.py): /sys, /proc and the Pi's own listing tools
        from . import hardware as _hw
        import json as _json
        import platform as _pf
        got = _hw.probe()
        print(_json.dumps(got, indent=1) if args.json else _hw.text(_pf.node() or "this machine", got))
    elif args.cmd == "screen":
        _screen_cli(args)
    elif args.cmd == "wifi":
        _wifi_cli(args)
    elif args.cmd == "timetravel":
        _timetravel_cli(args)
    elif args.cmd == "context":
        _context_cli(args)
    elif args.cmd == "paths":
        _paths_cli(args)
    elif args.cmd == "terminal":
        from .termcli import terminal_cli
        sys.exit(terminal_cli(args))
    elif args.cmd == "windows":
        from .termcli import windows_cli
        sys.exit(windows_cli(args))
    elif args.cmd == "arena":
        _arena_cli(args)
    elif args.cmd == "train":
        _train_cli(args)
    elif args.cmd == "drama":
        _drama_cli(args)
    elif args.cmd == "demo":
        _demo_cli(args)
    elif args.cmd == "office":
        _office_cli(args)
    elif args.cmd == "files":
        _files_cli(args)
    elif args.cmd == "make":
        _make_cli(args)
    elif args.cmd == "migrate":
        from . import migrate as _mig
        rows = _mig.everyone(log=print)
        sys.exit(0 if all(r["ok"] for r in rows) else 1)
    elif args.cmd in ("mail", "calendar"):
        _account_cli(args, args.cmd)
    elif args.cmd == "ethics":
        _ethics_cli(args)
    elif args.cmd == "handoff":
        _handoff_cli(args)
    elif args.cmd == "twin":
        _twin_cli(args)
    elif args.cmd == "self":
        _self_cli(args)
    elif args.cmd == "suggest":
        _suggest_cli(args)
    elif args.cmd == "browser":
        _browser_cli(args)
    elif args.cmd == "scripts":
        _scripts_cli(args)
    elif args.cmd == "recordings":
        _recordings_cli(args)
    elif args.cmd == "notify":
        _notify_cli(args)
    elif args.cmd == "ways":
        _ways_cli(args)
    elif args.cmd == "kg":
        _kg_cli(args)
    elif args.cmd in ("home", "next"):
        _home_cli(args)
    elif args.cmd in ("goal", "goals"):
        _goals_cli(args)
    elif args.cmd in ("mission", "missions"):
        _mission_cli(args)
    elif args.cmd in ("project", "projects"):
        _project_cli(args)
    elif args.cmd == "services":
        _services_cli(args)
    elif args.cmd == "sites":
        _sites_cli(args)
    elif args.cmd == "voice":
        sys.exit(_voice_cli(args) or 0)
    elif args.cmd == "vault":
        _vault_cli(args)
    elif args.cmd == "remote":
        _remote_cli(args)
    elif args.cmd == "apps":
        _apps_cli(args)
    elif args.cmd == "studio":
        _studio_cli(args)
    elif args.cmd == "mcp":
        _mcp_cli(args)
    elif args.cmd == "mode":
        _mode_cli(args)
    elif args.cmd == "quarantine":
        _quarantine_cli(args)
    elif args.cmd == "remote-desktop":
        _remote_desktop_cli(args)
    elif args.cmd == "session":
        from . import config as cfgmod
        from . import runmode
        if args.action == "run":     # Exec target of the packaged session entry
            from . import session
            session.run_session()
            return
        cfg = cfgmod.load_config()
        if args.action == "mode" and args.value:
            if args.value not in runmode.CHOICES:
                print(f"mode must be one of: {', '.join(runmode.CHOICES)}")
                sys.exit(2)
            cfg.setdefault("desktop", {})["mode"] = args.value
            cfgmod.save_config(cfg)
            print(f"✓ desktop.mode = {args.value}  (takes effect on the next server start)")
        effective, detected = runmode.resolve(cfg)
        pin = cfg.get("desktop", {}).get("mode", "auto")
        print(f"mode: {effective}  (detected: {detected}, pinned: {pin})")
        print(f"  {runmode.describe(effective)}")
    else:
        host = getattr(args, "host", "127.0.0.1")
        port = getattr(args, "port", 0)
        no_browser = getattr(args, "no_browser", False)
        serve(host, port, not no_browser, getattr(args, "if_running", "ask"))


if __name__ == "__main__":
    main()
