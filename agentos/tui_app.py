"""AgentOS TUI — a full terminal management interface (for SSH / headless use).

A navigable, full-screen text UI over the running AgentOS server: chat with the agent, watch
the system live, switch models, launch installed apps, view tasks and logs, and edit config.

    agentos tui
"""

import asyncio
import json
import time

import contextlib
import httpx
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (Button, Checkbox, DataTable, Footer, Header, Input, Label,
                             ListItem, ListView, RichLog, Select, Static, TabbedContent, TabPane)

from rich.markup import escape as _rich_escape

from . import config as cfgmod


def _esc(v) -> str:
    """Words somebody else wrote, made into text for a log that reads Rich markup."""
    return _rich_escape(str(v if v is not None else ""))


def cfgmod_cookie() -> str:
    """The session cookie's name — remote.COOKIE, the one the server reads."""
    from .remote import COOKIE
    return COOKIE


def _base(port):
    return f"http://127.0.0.1:{port}"


class ApprovalScreen(ModalScreen):
    """The approval card, in the terminal. With a grant on offer it has the same
    remember choices as the desktop's card: this chat, an hour, or always. Answers with
    (approved, remember) where remember is '' or one of those scopes."""
    def __init__(self, name, detail, reason, offer=None, card=None, ethics=None):
        super().__init__()
        self._name, self._detail, self._reason = name, detail, reason
        self._offer = None if ethics else (offer or None)
        self._card = card or None
        # an ethics caution (agentos/ethics.py): the phrase is typed here, and checked again
        # by the server; a keypress alone never answers it
        self._ethics = ethics or None

    def compose(self) -> ComposeResult:
        with Vertical(id="ap-box"):
            if self._ethics:
                e = self._ethics
                yield Label(f"⚖  Ethics check · it would affect {e.get('harmed_words') or 'you'}", id="ap-title")
                yield Static(_esc(e.get("why") or ""), id="ap-reason")
                yield Static("\n".join("  • " + _esc(f) for f in (e.get("facts") or [])), id="ap-cmd")
                yield Input(placeholder=f"Type “{e.get('confirm')}” to go ahead", id="ap-typed")
                with Horizontal(id="ap-btns"):
                    yield Button("Go ahead", variant="warning", id="ap-allow")
                    yield Button("Deny", variant="error", id="ap-deny")
                return
            yield Label("⚠  Approval needed", id="ap-title")
            if self._card:
                # what it is for, then exactly what it does in a box that scrolls: a
                # long command used to push the buttons off the bottom of the terminal
                from . import approvalcard
                yield Static(f"[b]{_esc(approvalcard.headline(self._card))}[/b]", id="ap-goal")
                if approvalcard.told(self._card):
                    yield Static(_esc(approvalcard.told(self._card)), id="ap-story")
                ch = self._card.get("choices") or {}
                with VerticalScroll(id="ap-scroll"):
                    if self._card.get("means"):
                        # who wants what and what it would do to you, in words; inside the
                        # scroll, so a small terminal still shows the buttons
                        yield Static(_esc(" ".join(self._card["means"])), id="ap-means")
                    yield Static(_esc(self._card.get("body") or ""), id="ap-cmd")
                    if ch:
                        # what each button does: a terminal has no tooltip
                        names = {"allow": "Allow once" if self._offer else "Allow", "deny": "Deny",
                                 "chat": "This chat", "hour": "1 hour", "always": "Always"}
                        yield Static("\n".join(f"[b]{names[k]}[/b]: {_esc(ch[k])}"
                                               for k in names if ch.get(k)), id="ap-choices")
                if (self._card.get("lines") or 0) > 8 or self._card.get("cut"):
                    more = f"{self._card.get('lines')} lines, scroll to read all"
                    if self._card.get("cut"):
                        more += f"; the last {self._card['cut']} characters are not shown"
                    yield Static(more, id="ap-more")
            else:
                yield Static(f"[b]{_esc(self._name)}[/b]  {_esc(self._detail)}", id="ap-cmd")
            yield Static(_esc(self._reason or ""), id="ap-reason")
            with Horizontal(id="ap-btns"):
                yield Button("Allow once" if self._offer else "Allow", variant="success",
                             id="ap-allow")
                yield Button("Deny", variant="error", id="ap-deny")
                if self._offer and self._offer.get("sealed"):
                    # Auto in the sandbox (policy.sealed_offer): one button, this chat's
                    yield Button("Auto in the sandbox", id="ap-chat")
                elif self._offer and (self._offer.get("script") or self._offer.get("mission")):
                    # a kept script (scripts.py) until it changes, or a mission's calculations (pursuitfree.py)
                    yield Button("Approve this script" if self._offer.get("script") else "Don’t ask in this mission", id="ap-always")
                elif self._offer:
                    if self._offer.get("conversation_id"):
                        yield Button("This chat", id="ap-chat")
                    yield Button("1 hour", id="ap-hour")
                    yield Button("Always", id="ap-always")

    def on_button_pressed(self, e: Button.Pressed):
        bid = e.button.id or ""
        if bid == "ap-deny":
            self.dismiss((False, ""))
        elif self._ethics:
            from . import ethics as ethics_mod
            typed = self.query_one("#ap-typed", Input).value
            if not ethics_mod.typed_ok(self._ethics.get("confirm", ""), typed):
                self.query_one("#ap-title", Label).update(f"⚖  Type “{self._ethics.get('confirm')}” exactly")
                return
            self.dismiss((True, "", typed))
        else:
            self.dismiss((True, {"ap-chat": "chat", "ap-hour": "hour",
                                 "ap-always": "always"}.get(bid, "")))


class SignInScreen(ModalScreen):
    """A machine with accounts: the TUI is one more door, and it asks who you are.

    The server refuses every call and socket without a signed cookie once there are
    accounts — loopback included, because "whoever is at the keyboard" stops being
    an identity the moment there are two (server._authed). Before this screen the
    TUI sent no cookie at all, so every tab was silently empty and the title read
    "no model". The token is held in memory for this session only."""
    def __init__(self, error: str = ""):
        super().__init__()
        self._error = error

    def compose(self) -> ComposeResult:
        with Vertical(id="ap-box"):
            yield Label("Sign in to Bento", id="ap-title")
            yield Static("This machine has accounts: each person has their own agent, memory and "
                         "settings. Sign in as you.", id="ap-reason")
            yield Input(placeholder="name", id="si-name")
            yield Input(placeholder="password", password=True, id="si-pw")
            yield Static(self._error, id="si-error")
            with Horizontal(id="ap-btns"):
                yield Button("Sign in", variant="primary", id="si-go")
                yield Button("Quit", id="si-quit")

    # Textual focuses it once it is mounted. `query_one` in on_mount raised NoMatches
    # when the screen mounted late (seen once on CI, Python 3.10), which ended the
    # sign-in worker and left the TUI with no way in.
    AUTO_FOCUS = "#si-name"

    def _go(self):
        self.dismiss((self.query_one("#si-name", Input).value.strip(),
                      self.query_one("#si-pw", Input).value))

    def on_input_submitted(self, e: Input.Submitted):
        if e.input.id == "si-name":
            self.query_one("#si-pw", Input).focus()
        else:
            self._go()

    def on_button_pressed(self, e: Button.Pressed):
        if e.button.id == "si-go":
            self._go()
        else:
            self.dismiss(None)


class TypedConfirmScreen(ModalScreen):
    """A destructive step, confirmed by typing a phrase — `bento reset`'s rule, not
    a y/n a stray Enter can answer."""
    def __init__(self, title: str, detail: str, phrase: str):
        super().__init__()
        self._title, self._detail, self._phrase = title, detail, phrase

    def compose(self) -> ComposeResult:
        with Vertical(id="ap-box"):
            yield Label(self._title, id="ap-title")
            yield Static(self._detail, id="ap-reason")
            yield Input(placeholder=f'type "{self._phrase}"', id="tc-in")
            with Horizontal(id="ap-btns"):
                yield Button("Go ahead", variant="error", id="tc-go")
                yield Button("Cancel", id="tc-no")

    def on_input_submitted(self, e: Input.Submitted):
        self.dismiss(e.value.strip().lower() == self._phrase)

    def on_button_pressed(self, e: Button.Pressed):
        self.dismiss(e.button.id == "tc-go" and
                     self.query_one("#tc-in", Input).value.strip().lower() == self._phrase)


class AgentTUI(App):
    CSS = """
    Screen { background: $surface; }
    #ap-box { width: 70; height: auto; padding: 1 2; border: round $accent; background: $panel; }
    #ap-title { color: $warning; text-style: bold; }
    #ap-cmd { margin: 1 0; }
    #ap-goal { margin: 1 0 0 0; }
    #ap-scroll { height: auto; max-height: 12; border: tall $panel-darken-1; }
    #ap-more { color: $text-muted; }
    #ap-reason { color: $text-muted; }
    #ap-btns { height: auto; align-horizontal: center; margin-top: 1; }
    #ap-btns Button { margin: 0 1; }
    #chatlog, #logslog { border: round $primary; padding: 0 1; }
    #chatinput { dock: bottom; }
    DataTable { height: 1fr; }
    #sysbars { height: auto; padding: 1 1; }
    .barlabel { color: $text-muted; }
    #cfg-box { padding: 1 2; }
    #cfg-box Label { margin-top: 1; color: $text-muted; }
    #cfg-box .section { margin: 1 0; color: $accent; text-style: bold; }
    #cfg-box Checkbox { margin-top: 1; }
    #cfg-save { margin-top: 1; }
    #modellist, #applist { height: 1fr; border: round $primary; }
    #appfilter { dock: top; }
    #doclist { width: 38; border: round $primary; }
    #docbody-wrap { border: round $primary; }
    #docbody { padding: 0 2; }
    #team-box { border: round $primary; padding: 1 2; }
    #si-error { color: $error; }
    #office-box { border: round $primary; padding: 1 2; }
    #office-row { height: auto; margin-top: 1; }
    #office-row Button { margin-right: 1; }
    #office-design { width: 1fr; }
    #cfg-reset-row { height: auto; margin-top: 1; }
    #cfg-reset-row Button { margin-right: 1; }
    """
    BINDINGS = [
        Binding("ctrl+c,ctrl+q", "quit", "Quit"),
        Binding("1", "tab('chat')", "Chat"),
        Binding("2", "tab('system')", "System"),
        Binding("3", "tab('models')", "Models"),
        Binding("4", "tab('apps')", "Apps"),
        Binding("5", "tab('tasks')", "Tasks"),
        Binding("6", "tab('logs')", "Logs"),
        Binding("7", "tab('config')", "Config"),
        Binding("8", "tab('docs')", "Docs"),
        Binding("9", "tab('team')", "Team"),
        Binding("0", "tab('spaces')", "Spaces"),
        Binding("a", "tab('audit')", "Audit"),
        Binding("o", "tab('office')", "Office"),
        # shown only on a machine with accounts (check_action): with none, there is
        # nobody to sign out AS, and a key that does nothing is a dead control
        Binding("ctrl+o", "sign_out", "Sign out"),
    ]

    def __init__(self, port: int, cfg: dict):
        super().__init__()
        self.port = port
        self.cfg = cfg
        self.model = cfg.get("default_model", "")
        self.agent_name = cfg.get("agent_name", "Bento")
        self.cid = None
        self.title = "Bento"
        self.token = ""            # the signed session cookie, on a machine with accounts
        self.accounts = False
        self.who = ""

    # ---- layout ----
    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with TabbedContent(initial="chat", id="tabs"):
            with TabPane("💬 Chat", id="chat"):
                yield RichLog(id="chatlog", wrap=True, markup=True, highlight=True)
                yield Input(placeholder=f"Ask {self.agent_name}…  (Enter to send)", id="chatinput")
            with TabPane("📊 System", id="system"):
                yield Static(id="sysbars")
                yield DataTable(id="systable")
            with TabPane("🧠 Models", id="models"):
                yield Static(id="gpuinfo")
                yield ListView(id="modellist")
            with TabPane("🗔 Apps", id="apps"):
                yield Input(placeholder="Filter installed apps…  (Enter on a row to launch)", id="appfilter")
                yield ListView(id="applist")
            with TabPane("⏱ Tasks", id="tasks"):
                yield DataTable(id="taskstable")
            with TabPane("📜 Logs", id="logs"):
                yield RichLog(id="logslog", wrap=True, markup=True)
            with TabPane("📖 Docs", id="docs"):
                with Horizontal():
                    yield ListView(id="doclist")
                    with VerticalScroll(id="docbody-wrap"):
                        yield Static("Pick a guide on the left.", id="docbody")
            with TabPane("👥 Team", id="team"):
                with VerticalScroll(id="team-box"):
                    yield Static("", id="team-body")
            # Spaces and the timeline are a chronological list and a short menu —
            # both native to a terminal, so this is a face where the TUI is not a
            # lesser version of the GUI. The Gallery is the opposite case and is
            # deliberately an inventory here, not a viewer: a terminal cannot show
            # a video, and pretending otherwise would be the dead-control failure.
            with TabPane("▣ Spaces", id="spaces"):
                with VerticalScroll(id="spaces-box"):
                    yield Static("", id="spaces-body")
            # The Office in a terminal: the plan and the roll call in words — who is at
            # work and on what, read from the same rows as the phone's picture — plus
            # Snap (that picture to Telegram/WhatsApp) and Describe it. The animation
            # is the desktop's; this says so rather than drawing a poor copy.
            with TabPane("◍ Office", id="office"):
                with VerticalScroll(id="office-box"):
                    yield Static("", id="office-body")
                    with Horizontal(id="office-row"):
                        yield Button("Snap to my phone", id="office-snap")
                        yield Input(placeholder="Describe it — a cosy greenhouse called The Nursery, with a cat",
                                    id="office-design")
                    yield Static("", id="office-status")
            with TabPane("⚖ Audit", id="audit"):
                with VerticalScroll(id="audit-box"):
                    yield Static("", id="audit-body")
            with TabPane("⚙ Config", id="config"):
                with VerticalScroll(id="cfg-box"):
                    yield Label("Agent name")
                    yield Input(value=self.agent_name, id="cfg-name")
                    yield Label("Autonomy")
                    yield Select([("Paranoid", "paranoid"), ("Balanced", "balanced"), ("Full", "full")],
                                 value=self.cfg.get("autonomy", "balanced"), id="cfg-autonomy", allow_blank=False)
                    # Autonomy says how much the agent may do on your say-so; this
                    # says how much a fetched page may do on its own (policy.py).
                    yield Label("After reading untrusted content (a web page, an MCP reply)")
                    yield Select([("Ask before changing anything", "ask"),
                                  ("Refuse to change anything", "strict"),
                                  ("No extra caution", "off")],
                                 value=(self.cfg.get("security") or {}).get("taint", "ask"),
                                 id="cfg-taint", allow_blank=False)
                    yield Label("Default model")
                    yield Select([], id="cfg-model", allow_blank=True)
                    yield Static("── Providers ──", classes="section")
                    yield Label("Ollama base URL")
                    yield Input(id="cfg-ollama")
                    yield Checkbox("Anthropic (Claude)", id="cfg-ant-on")
                    yield Input(placeholder="sk-ant-… API key", id="cfg-ant-key")
                    yield Input(placeholder="models, comma-separated (e.g. claude-sonnet-5-6)", id="cfg-ant-models")
                    yield Checkbox("OpenAI", id="cfg-oai-on")
                    yield Input(placeholder="sk-… API key", id="cfg-oai-key")
                    yield Input(placeholder="models (e.g. gpt-6.1-sol, gpt-6-luna)", id="cfg-oai-models")
                    yield Checkbox("OpenRouter", id="cfg-or-on")
                    yield Input(placeholder="sk-or-… API key", id="cfg-or-key")
                    yield Input(placeholder="models (e.g. google/gemini-3.8-flash)", id="cfg-or-models")
                    yield Button("Save", variant="primary", id="cfg-save")
                    yield Static("", id="cfg-status")
                    yield Static("── Start over ──", classes="section")
                    yield Static("[grey58]Walk me through it: every setup step again, nothing deleted. "
                                 "Factory reset: wipes everything on this machine (and every account) — "
                                 "only from the machine itself, only an admin.[/]")
                    with Horizontal(id="cfg-reset-row"):
                        yield Button("Walk me through it", id="cfg-again")
                        yield Button("Factory reset…", variant="error", id="cfg-reset")
        yield Footer()

    # ---- lifecycle ----
    def on_mount(self):
        self.sub_title = f"{self.agent_name} · {self.model or 'no model'}"
        self.query_one("#systable", DataTable).add_columns("PID", "Process", "CPU%", "MEM%")
        self.query_one("#taskstable", DataTable).add_columns("Prompt", "Schedule", "Next / last")
        self.begin()

    @work(group="signin")
    async def begin(self, error: str = ""):
        """Who is this? On a machine with accounts, nothing loads until somebody signs
        in — the tabs would all be refused, and an empty TUI reads as a broken one."""
        who = await self.api_get("/api/users/who")
        self.accounts = bool(who.get("any"))
        self.refresh_bindings()
        if self.accounts and not self.token:
            got = await self.push_screen_wait(SignInScreen(error))
            if not got:
                self.exit()
                return
            name, pw = got
            try:
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.post(_base(self.port) + "/api/users/login",
                                     json={"name": name, "password": pw})
                tok = r.cookies.get(cfgmod_cookie()) if r.status_code == 200 else ""
                err = "" if tok else (r.json().get("error") if r.content else f"HTTP {r.status_code}")
                # this terminal's half of the account's sealed key (seal.py), and what to say
                self.seal_k = r.cookies.get("bento_k") or "" if tok else ""
                self.seal_said = r.json() if tok and r.content else {}
            except Exception as e:
                tok, err = "", f"could not reach the server: {e}"
            if not tok:
                self.begin(err or "that did not work")
                return
            self.token, self.who = tok, name
        await self.load_identity()
        said = getattr(self, "seal_said", {}) or {}
        if said.get("recovery_code"):
            # shown once, here as on the sign-in page: the only way back if the password is forgotten
            self.query_one("#chatlog", RichLog).write(
                "[b yellow]Save your recovery code:[/]  [b]" + _esc(said["recovery_code"]) + "[/]\n"
                "Your saved passwords and website sign-ins are now locked with your password. "
                "Nobody else can open them, not even an admin. Bento won't show this code again.")
        elif said.get("needs_recovery"):
            self.query_one("#chatlog", RichLog).write(
                "[b yellow]Your password was reset by an admin.[/] Sign in once in a browser to enter "
                "your recovery code; until then your saved passwords and website sign-ins stay closed.")
        self.query_one("#chatlog", RichLog).write(
            f"[b cyan]{self.agent_name}[/]  ready{' — signed in as ' + _esc(self.who) if self.who else ''}. "
            f"Type below. Number keys switch tabs, o is the Office"
            f"{', Ctrl-O signs out' if self.accounts else ''}, Ctrl-Q quits.\n")
        self.refresh_all()

    async def load_identity(self):
        """The name and brain of the agent THIS person talks to — theirs, not the
        machine's (a user's config lives in their own home)."""
        d = await self.api_get("/api/config")
        self.agent_name = d.get("agent_name") or self.agent_name
        self.model = d.get("default_model") or ""
        eng = d.get("engine") or "aria"
        brain = self.model or ("no model" if eng == "aria" else eng)
        if eng != "aria":
            brain = eng + (f" · {self.model}" if self.model else "")
        self.sub_title = f"{self.agent_name} · {brain}" + (f"  —  {self.who}" if self.who else "")
        try:
            self.query_one("#cfg-name", Input).value = self.agent_name
            self.query_one("#chatinput", Input).placeholder = f"Ask {self.agent_name}…  (Enter to send)"
        except Exception:
            pass

    def check_action(self, action: str, parameters) -> bool | None:
        if action == "sign_out":
            return self.accounts and bool(self.token)
        return True

    @work(group="signin")
    async def action_sign_out(self):
        await self.api("POST", "/api/users/logout")
        self.token, self.who, self.cid = "", "", None
        self.query_one("#chatlog", RichLog).clear()
        self.notify("signed out")
        self.begin()

    def refresh_all(self):
        self.refresh_system()
        self.refresh_models()
        self.refresh_apps()
        self.refresh_tasks()
        self.refresh_logs()
        self.refresh_docs()
        self.refresh_team()
        self.refresh_spaces()
        self.refresh_audit()
        self.refresh_office()
        self.load_cfg_form()
        if not getattr(self, "_ticking", False):
            self._ticking = True
            self.set_interval(2.0, self.refresh_system)
            self.set_interval(6.0, self.refresh_logs)
            self.set_interval(8.0, self.refresh_team)
            self.set_interval(10.0, self.refresh_spaces)
            self.set_interval(10.0, self.refresh_audit)
            self.set_interval(8.0, self.refresh_office)

    @work(group="cfgload")
    async def load_cfg_form(self):
        d = await self.api_get("/api/config")
        p = d.get("providers", {})
        try:
            self.query_one("#cfg-ollama", Input).value = p.get("ollama", {}).get("base_url", "")
            for prov, pre in (("anthropic", "ant"), ("openai", "oai"), ("openrouter", "or")):
                pr = p.get(prov, {})
                self.query_one(f"#cfg-{pre}-on", Checkbox).value = bool(pr.get("enabled"))
                self.query_one(f"#cfg-{pre}-key", Input).value = pr.get("api_key", "")  # masked from server
                self.query_one(f"#cfg-{pre}-models", Input).value = ", ".join(pr.get("models", []))
        except Exception:
            pass

    def _cookies(self) -> dict:
        jar = {cfgmod_cookie(): self.token} if self.token else {}
        if self.token and getattr(self, "seal_k", ""):
            jar["bento_k"] = self.seal_k
        return jar

    def _cookie_header(self) -> dict | None:
        jar = self._cookies()
        return {"Cookie": "; ".join(f"{k}={v}" for k, v in jar.items())} if jar else None

    def _still_open(self):
        """An answer that arrives while the app is closing has no screen to go to: the
        widgets are already gone, and looking for one ended a quit on a traceback."""
        if not self.is_running:
            raise asyncio.CancelledError

    async def api_get(self, path):
        try:
            async with httpx.AsyncClient(timeout=6, cookies=self._cookies()) as c:
                out = (await c.get(_base(self.port) + path)).json()
        except Exception:
            out = {}
        self._still_open()
        return out

    async def api(self, method, path, body=None, timeout=10):
        try:
            async with httpx.AsyncClient(timeout=timeout, cookies=self._cookies()) as c:
                r = await c.request(method, _base(self.port) + path, json=body)
                out = r.json() if r.content else {}
                if r.status_code >= 400 and isinstance(out, dict) and not out.get("error"):
                    out["error"] = out.get("detail") or f"HTTP {r.status_code}"
        except Exception as e:
            out = {"error": str(e)}
        self._still_open()
        return out

    # ---- tabs ----
    def action_tab(self, tab: str):
        self.query_one("#tabs", TabbedContent).active = tab

    # ---- system ----
    @work(exclusive=True, group="sys")
    async def refresh_system(self):
        d = await self.api_get("/api/system")
        if not d:
            return
        mem = d.get("mem", {}); du = d.get("disk", {})
        memp = 100 * mem.get("used_kb", 0) / max(mem.get("total_kb", 1), 1)
        dskp = 100 * du.get("used", 0) / max(du.get("total", 1), 1)
        def bar(p):
            n = int(p / 5)
            col = "red" if p > 85 else "cyan"
            return f"[{col}]{'█'*n}[/][grey37]{'░'*(20-n)}[/]"
        self.query_one("#sysbars", Static).update(
            f"[b]CPU[/]  {bar(d.get('cpu',0))} {d.get('cpu',0):4.0f}%\n"
            f"[b]MEM[/]  {bar(memp)} {memp:4.0f}%   {mem.get('used_kb',0)/1e6:.1f}/{mem.get('total_kb',1)/1e6:.0f} GB\n"
            f"[b]DISK[/] {bar(dskp)} {dskp:4.0f}%   {du.get('used',0)/1e9:.0f}/{du.get('total',0)/1e9:.0f} GB\n"
            f"[grey58]{d.get('cores','?')} cores · load {' '.join(f'{x:.2f}' for x in d.get('load',[]))}[/]")
        t = self.query_one("#systable", DataTable)
        t.clear()
        for p in d.get("procs", [])[:14]:
            t.add_row(str(p["pid"]), p["name"][:28], f"{p['cpu']:.1f}", f"{p['mem']:.1f}")

    # ---- models ----
    @work(exclusive=True, group="models")
    async def refresh_models(self):
        d = await self.api_get("/api/models")
        mgr = await self.api_get("/api/models/manage")
        gpus = mgr.get("gpu", [])
        if gpus:
            g = gpus[0]
            self.query_one("#gpuinfo", Static).update(
                f"[b]GPU[/] {g['name']} · {g['mem_used_mb']/1024:.1f}/{g['mem_total_mb']/1024:.0f} GB · {g['util']}%")
        lv = self.query_one("#modellist", ListView)
        lv.clear()
        opts = []
        for m in d.get("models", []):
            mark = "● " if m["id"] == self.model else "  "
            lv.append(ListItem(Label(f"{mark}{m['id']}"), id="m_" + m["id"].replace("/", "__").replace(".", "_").replace(":", "_")))
            opts.append((m["id"], m["id"]))
        try:
            sel = self.query_one("#cfg-model", Select)
            sel.set_options(opts)
            if self.model:
                sel.value = self.model
        except Exception:
            pass
        self._model_ids = [m["id"] for m in d.get("models", [])]

    async def on_list_view_selected(self, e: ListView.Selected):
        if e.list_view.id == "modellist":
            idx = list(e.list_view.children).index(e.item)
            ids = getattr(self, "_model_ids", [])
            if idx < len(ids):
                self.model = ids[idx]
                await self.api("PUT", "/api/config", {"default_model": self.model})
                self.sub_title = f"{self.agent_name} · {self.model}"
                self.refresh_models()
                self.notify(f"model → {self.model}")
        elif e.list_view.id == "applist":
            app = getattr(e.item, "_appid", None)
            if app:
                r = await self.api("POST", "/api/native/launch", {"id": app})
                self.notify("launched" if r.get("ok") else f"failed: {r.get('message','')}")
        elif e.list_view.id == "doclist":
            f = getattr(e.item, "_docfile", None)
            if f:
                self.show_doc(f)

    # ---- apps ----
    @work(exclusive=True, group="apps")
    async def refresh_apps(self, flt: str = ""):
        d = await self.api_get("/api/native/apps")
        self._apps = d.get("apps", [])
        self._render_apps(flt)

    def _render_apps(self, flt=""):
        lv = self.query_one("#applist", ListView)
        lv.clear()
        q = flt.lower()
        for a in getattr(self, "_apps", []):
            if q and q not in a["name"].lower():
                continue
            it = ListItem(Label(a["name"]))
            it._appid = a["id"]
            lv.append(it)

    # ---- docs ----
    @work(exclusive=True, group="docs")
    async def refresh_docs(self):
        d = await self.api_get("/api/docs")
        self._docs = d.get("docs", [])
        lv = self.query_one("#doclist", ListView)
        lv.clear()
        for doc in self._docs:
            it = ListItem(Label(f"📖 {doc['title'][:32]}"))
            it._docfile = doc["file"]
            lv.append(it)

    @work(group="docs")
    async def show_doc(self, file: str):
        from rich.markdown import Markdown
        d = await self.api_get("/api/docs/" + file)
        body = self.query_one("#docbody", Static)
        body.update(Markdown(d.get("content", "(not found)")))
        self.query_one("#docbody-wrap", VerticalScroll).scroll_home(animate=False)

    # ---- team: subagents + data-plane observability ----
    @work(exclusive=True, group="team")
    async def refresh_team(self):
        sa = await self.api_get("/api/subagents")
        obs = await self.api_get("/api/fabric/observability")
        lines = ["[b]Subagents[/b] — address one in Chat with [b cyan]@name your task[/b cyan]\n"]
        for s in sa.get("subagents", []):
            tools = f"{len(s['tools'])} tools" if s.get("tools") else "safe read-only set"
            lines.append(f"  [b]{s['name']:<14}[/b] {s.get('model') or 'inherits OS model':<28} "
                         f"{tools} · ≤ {s.get('autonomy_cap','balanced')}")
            if s.get("soul"):
                lines.append(f"      [grey58]{s['soul'][:88]}[/]")
        # Flows. The animation genuinely is not available in a terminal — but the tree,
        # the statuses, the log and, most importantly, ANSWERING an approval all are.
        fl = await self.api_get("/api/flows")
        flows = fl.get("flows") or []
        if flows:
            lines.append("\n[b]Flows[/b] — standing missions with a master orchestrator\n")
            runs = (await self.api_get("/api/fabric/runs?limit=40")).get("runs") or []
            latest = {}
            for r in runs:
                if r.get("kind") == "flow" and (r.get("flow") or r["ref"]) not in latest:
                    latest[r.get("flow") or r["ref"]] = r
            for f in flows:
                trg = ", ".join(t["kind"] for t in (f.get("triggers") or [])) or "manual"
                last = latest.get(f["name"])
                lines.append(f"  [b]{f['name']:<16}[/b] {trg:<22} "
                             f"roster: {', '.join(r['subagent'] for r in f['roster'])[:36]}"
                             + (f"   last: {last['status']}" if last else ""))
                if last and last.get("id"):
                    board = (await self.api_get(f"/api/flows/runs/{last['id']}/board")).get("board") or []
                    for a in board[-4:]:
                        lines.append(f"      [grey58]{a['handle']:<4} {(a['agent'] or a['kind']):<12} "
                                     f"{a['status']:<8} {a['bytes']}B[/]")
            lines.append("      run one: [b cyan]agentos flow run <name>[/b cyan]")
        aps = (await self.api_get("/api/fabric/approvals")).get("approvals") or []
        if aps:
            lines.append("\n[b yellow]⏸ Waiting for you[/b yellow]")
            for a in aps:
                lines.append(f"  {a['id']}  {a['name']}  [grey58]{str(a.get('reason',''))[:60]}[/]")
            lines.append("  [b cyan]agentos flow allow <id>[/b cyan] / "
                         "[b cyan]agentos flow deny <id>[/b cyan]")
        lines.append("\n[b]Data planes — faults · performance · usage[/b]\n")
        m = obs.get("main_agent", {})
        lines.append(f"  {'main agent (L0)':<26} runs {m.get('runs',0):<5} "
                     f"faults {m.get('faults',0):<5} tok {m.get('tokens_in',0)+m.get('tokens_out',0)}")
        for name, p in (obs.get("per_plane") or {}).items():
            avg = round(p["secs"] / p["runs"]) if p.get("runs") else 0
            lines.append(f"  {name:<26} runs {p['runs']:<5} faults {p['faults']:<5} "
                         f"avg {avg}s · tok {p['tokens_in']+p['tokens_out']}")
        live = obs.get("live") or []
        if live:
            lines.append("\n[b]Live now[/b]")
            for i in live:
                lines.append(f"  {i['ref']} — heartbeat {round(__import__('time').time()-i['last_beat'])}s ago"
                             + ("  [red]STALE[/red]" if i.get("stale") else ""))
        for f in (obs.get("recent_faults") or [])[:5]:
            lines.append(f"  [red]fault[/red] {f['ref']}: {str(f.get('fault',''))[:70]}")
        try:
            self.query_one("#team-body", Static).update("\n".join(lines))
        except Exception:
            pass

    # ---- spaces, timeline and the gallery inventory ----
    @work(exclusive=True, group="spaces")
    async def refresh_spaces(self):
        sp = await self.api_get("/api/spaces")
        active = (sp.get("active") or {}).get("tui", "")
        spaces = sp.get("spaces") or []
        by_id = {s["id"]: s for s in spaces}
        here = by_id.get(active, {}).get("name", "Everywhere")
        lines = [f"[b]Working in:[/b] [cyan]{here}[/cyan]"
                 "   [grey58]agentos space <name>  ·  agentos space --none[/]\n",
                 "[b]Spaces[/b] — a space sees its own memory AND what is true everywhere\n"]
        if not spaces:
            lines.append("  [grey58](none yet — everything is shared. "
                         "Make one when a project starts accumulating its own context.)[/]")
        for s in spaces:
            mark = "[cyan]●[/cyan]" if s["id"] == active else " "
            lines.append(f"  {mark} [b]{s['name'][:22]:<22}[/b] {(s.get('description') or '')[:60]}")

        qs = f"?space={active}" if active else ""
        tl = await self.api_get("/api/timeline" + qs + ("&" if qs else "?") + "limit=15")
        lines.append("\n[b]Timeline[/b] — milestones, not messages\n")
        events = tl.get("events") or []
        if not events:
            lines.append("  [grey58](nothing recorded yet)[/]")
        for e in events:
            when = time.strftime("%d %b %H:%M", time.localtime(e.get("ts", 0)))
            lines.append(f"  [grey58]{when}[/]  [{e.get('kind','')}] {str(e.get('title',''))[:64]}")

        assets = await self.api_get("/api/assets" + qs + ("&" if qs else "?") + "limit=10")
        cap = assets.get("capability") or {}
        lines.append("\n[b]Gallery[/b] — a terminal cannot show a picture, so this is the "
                     "inventory; [b cyan]agentos assets[/b cyan] opens or exports one\n")
        for a in (assets.get("assets") or []):
            size = f"{(a.get('bytes') or 0)//1024} KB"
            extra = (f" · {a['duration']:.0f}s" if a.get("duration") else "")
            lines.append(f"  [grey58]{a['id']}[/]  {a.get('kind',''):<6} {size:>8}{extra}  "
                         f"{str(a.get('title',''))[:40]}")
        if not (assets.get("assets") or []):
            lines.append("  [grey58](empty)[/]")
        if not cap.get("ffmpeg", True):
            lines.append(f"\n  [yellow]{cap.get('why','')}[/yellow]")
            lines.append(f"  [grey58]install the '{cap.get('component','ffmpeg')}' component to "
                         f"measure and thumbnail media here[/]")
        try:
            self.query_one("#spaces-body", Static).update("\n".join(lines))
        except Exception:
            pass

    # ---- audit: the access ledger ----
    @work(exclusive=True, group="audit")
    async def refresh_audit(self):
        since = time.time() - 24 * 3600
        d = await self.api_get(f"/api/audit?limit=60&since={since:.0f}")
        s = await self.api_get(f"/api/audit/summary?since={since:.0f}")
        eff = s.get("effects") or {}
        lines = ["[b]Access ledger[/b] — last 24h: "
                 f"[green]{eff.get('allow',0)} allowed[/green] · "
                 f"[red]{eff.get('deny',0)} denied[/red] · "
                 f"[yellow]{eff.get('ask',0)} asked[/yellow]\n"]
        top = s.get("top_denied") or []
        if top:
            lines.append("[b]Most refused[/b]")
            for t in top[:5]:
                lines.append(f"  [red]{t['n']}×[/red] {t['action']} {str(t['resource'])[:56]}")
            lines.append("")
        lines.append("[b]Decisions[/b]")
        for a in (d.get("entries") or []):
            colour = {"allow": "green", "deny": "red", "ask": "yellow"}.get(a.get("effect"), "white")
            who = f"{a['principal_kind']}:{a['principal_id']}" if a.get("principal_id") else a.get("principal_kind", "")
            when = time.strftime("%H:%M:%S", time.localtime(a.get("ts", 0)))
            lines.append(f"  [grey58]{when}[/] [{colour}]{a.get('effect',''):<5}[/{colour}] "
                         f"{a.get('action',''):<14} {str(a.get('resource',''))[:44]}")
            lines.append(f"          [grey58]{who} via {a.get('surface') or 'unknown'} "
                         f"· rule {a.get('rule','')}[/]")
        if not (d.get("entries") or []):
            lines.append("  [grey58](nothing in the last 24 hours)[/]")
        try:
            self.query_one("#audit-body", Static).update("\n".join(lines))
        except Exception:
            pass

    # ---- tasks ----
    @work(exclusive=True, group="tasks")
    async def refresh_tasks(self):
        d = await self.api_get("/api/tasks")
        t = self.query_one("#taskstable", DataTable)
        t.clear()
        for tk in d.get("tasks", []):
            sch = (tk.get("schedule_type") or "")
            when = tk.get("last_result", "") or ("enabled" if tk.get("enabled") else "disabled")
            app = tk.get("app_name") or ("deleted app" if tk.get("app_gone") else "")
            what = (f"{app}: " if app else "") + (tk.get("title") or tk.get("prompt") or "")
            t.add_row(what[:44], sch, str(when)[:30])

    # ---- logs ----
    @work(exclusive=True, group="logs")
    async def refresh_logs(self):
        d = await self.api_get("/api/logs?limit=40")
        rl = self.query_one("#logslog", RichLog)
        rl.clear()
        col = {"error": "red", "tool": "cyan", "turn": "green", "telegram": "blue",
               "mcp": "magenta", "system": "grey58"}
        for L in reversed(d.get("logs", [])):
            c = col.get(L["kind"], "white")
            rl.write(f"[grey37]{L['kind']:>8}[/] [{c}]{L['message'][:90]}[/]")

    # ---- input / chat ----
    def on_input_submitted(self, e: Input.Submitted):
        if e.input.id == "office-design":
            if e.value.strip():
                self.office_design(e.value.strip())
                e.input.value = ""
            return
        if e.input.id == "appfilter":
            self._render_apps(e.value.strip())
        elif e.input.id == "chatinput":
            text = e.value.strip()
            if text:
                e.input.value = ""
                self.query_one("#chatlog", RichLog).write(f"\n[b]you[/]  {text}")
                if text in ("/incognito", "/new"):
                    from .incognito import WORDS
                    self.cid, self.plain = None, text == "/incognito"
                    self.query_one("#chatlog", RichLog).write("[dim]" + (WORDS if self.plain else "A new chat.") + "[/]")
                    return
                self.send_chat(text)

    def on_button_pressed(self, e: Button.Pressed):
        if e.button.id == "cfg-save":
            self.save_config()
        elif e.button.id == "office-snap":
            self.office_snap()
        elif e.button.id == "cfg-again":
            self.setup_again()
        elif e.button.id == "cfg-reset":
            self.factory_reset()

    # ---- the office ----
    @work(exclusive=True, group="office")
    async def refresh_office(self):
        d = await self.api_get("/api/office/rollcall")
        if not d:
            return
        # linked teams, as a visit shows them (only whom the link may ask; cached
        # server-side, so this is not a call to another machine every 8 seconds)
        vis = (await self.api_get("/api/team/visitors")).get("teams") or []
        linked = ""
        if vis:
            linked = "\n\n[b]Linked teams[/b]  [grey58]bento office visit LINK[/]\n" + "\n".join(
                f"  {_esc(t['label'])}: " + (", ".join(
                    f"{_esc(p['label'])} ({'busy' if p['working'] else 'free' if p['working'] is False else 'lead'})"
                    for p in t.get("people") or []) if t.get("ok") else f"[grey58]{_esc(t.get('error', ''))}[/]")
                for t in vis)
        body = (f"{_esc(d.get('plan', ''))}\n\n[b]Right now[/b]\n"
                + "\n".join("  " + _esc(ln) for ln in (d.get("text") or "").splitlines())
                + linked
                + "\n\n[grey58]The desktop's Office animates this — agents walk over to ask each "
                  "other, huddles gather in the meeting room. Here it is the plan and the roll call.[/]")
        try:
            self.query_one("#office-body", Static).update(body)
        except Exception:
            pass

    @work(group="office-act")
    async def office_snap(self):
        st = self.query_one("#office-status", Static)
        st.update("[grey58]sending…[/]")
        r = await self.api("POST", "/api/office/snap", {}, timeout=90)
        st.update(f"[green]✓ sent to {' and '.join(r['sent'])}[/]" if r.get("ok")
                  else f"[red]{_esc(r.get('error', 'could not send it'))}[/]")

    @work(group="office-act")
    async def office_design(self, text: str):
        st = self.query_one("#office-status", Static)
        st.update("[grey58]designing…[/]")
        r = await self.api("POST", "/api/office/design", {"description": text}, timeout=180)
        if r.get("error"):
            st.update(f"[red]{_esc(r['error'])}[/]")
            return
        how = f"designed by {r.get('who') or 'your agent'}" if r.get("how") == "brain" else r.get("said", "")
        dropped = f" · not used: {', '.join(r['dropped'])}" if r.get("dropped") else ""
        st.update(f"[green]✓[/] {_esc(how)}{_esc(dropped)} — [grey58]bento office shows it; the desktop's "
                  f"Office has Undo[/]")
        self.refresh_office()

    # ---- start over ----
    @work(group="reset")
    async def setup_again(self):
        r = await self.api("POST", "/api/onboarding/restart")
        self.query_one("#cfg-status", Static).update(
            f"[red]{_esc(r['error'])}[/]" if r.get("error") else
            "[green]✓ every step is offered again[/] — nothing was deleted. Quit and run "
            "[b cyan]bento setup[/b cyan], or open the desktop: the wizard is waiting.")

    @work(group="reset")
    async def factory_reset(self):
        ok = await self.push_screen_wait(TypedConfirmScreen(
            "Factory reset", "Wipes EVERYTHING on this machine: memory, knowledge, conversations, "
            "apps, specialists, flows, the soul and every setting — and every account and its "
            "home. It cannot be undone.", "reset everything"))
        if not ok:
            self.notify("nothing was reset")
            return
        r = await self.api("POST", "/api/setup/reset", {"confirm": True}, timeout=60)
        if r.get("error"):
            self.query_one("#cfg-status", Static).update(f"[red]nothing was reset — {_esc(r['error'])}[/]")
            return
        self.exit(message="Reset. Run `bento setup` (or open the desktop) to start again.")

    @work(group="cfg")
    async def save_config(self):
        name = self.query_one("#cfg-name", Input).value.strip() or "Bento"
        model = self.query_one("#cfg-model", Select).value
        auton = self.query_one("#cfg-autonomy", Select).value
        taint = self.query_one("#cfg-taint", Select).value
        patch = {"agent_name": name, "autonomy": auton, "security": {"taint": taint}}
        if model and model != Select.BLANK:
            patch["default_model"] = model
            self.model = model
        # providers — a masked key ("•••…") is treated as "unchanged" by the server
        def models(pre):
            return [m.strip() for m in self.query_one(f"#cfg-{pre}-models", Input).value.split(",") if m.strip()]
        providers = {"ollama": {"base_url": self.query_one("#cfg-ollama", Input).value.strip()}}
        for prov, pre in (("anthropic", "ant"), ("openai", "oai"), ("openrouter", "or")):
            providers[prov] = {
                "enabled": self.query_one(f"#cfg-{pre}-on", Checkbox).value,
                "api_key": self.query_one(f"#cfg-{pre}-key", Input).value.strip(),
                "models": models(pre),
            }
        patch["providers"] = providers
        await self.api("PUT", "/api/config", patch)
        self.agent_name = name
        self.sub_title = f"{self.agent_name} · {self.model}"
        self.query_one("#cfg-status", Static).update("[green]saved ✓  (switch models in the Models tab)[/]")
        self.refresh_models()

    @work(group="chat")
    async def send_chat(self, text: str):
        import websockets
        log = self.query_one("#chatlog", RichLog)
        ws_url = f"ws://127.0.0.1:{self.port}/ws"
        try:
            hdrs = self._cookie_header()
            async with websockets.connect(ws_url, max_size=None, additional_headers=hdrs) as ws:
                await ws.send(json.dumps({"type": "chat", "text": text, "surface": "tui",
                                          "conversation_id": self.cid, "model": self.model, "incognito": getattr(self, "plain", False) and not self.cid}))
                log.write(f"[b cyan]{self.agent_name}[/]  ")
                buf = ""
                started: dict[str, float] = {}   # call_id -> when, for step durations
                while True:
                    ev = json.loads(await ws.recv())
                    t = ev.get("type")
                    # events are broadcast to every client — only render this chat's
                    ecid = ev.get("conversation_id")
                    if ecid and self.cid and ecid != self.cid:
                        continue
                    if t == "conversation":
                        self.cid = ev["id"]
                    elif t == "seal_need":
                        # a step of this turn reads the vault: lend this terminal's half (seal.py)
                        with contextlib.suppress(Exception):
                            async with httpx.AsyncClient(timeout=6, cookies=self._cookies()) as c:
                                await c.post(_base(self.port) + "/api/seal/lend", json={"ticket": ev.get("ticket")})
                    elif t == "text_delta":
                        buf += ev["text"]
                        while "\n" in buf:  # stream complete lines as they arrive
                            line, buf = buf.split("\n", 1)
                            log.write(line)
                    elif t == "status":
                        if ev.get("message"):
                            log.write(f"[grey58]{ev['message']}[/]")
                    elif t == "tool_start":
                        # Same answer the GUI shows, in the one form a log can
                        # carry: WHAT the call is on. A column of bare tool
                        # names is the terminal version of "working…".
                        from .executors import tool_detail
                        detail = ev.get("detail") or tool_detail(ev["name"], ev.get("args") or {})
                        started[ev.get("call_id", "")] = time.monotonic()
                        log.write(f"[grey58]▸ {ev['name']}{'  ' + detail[:80] if detail else ''}[/]")
                    elif t == "tool_end":
                        # There is no repainting line to age here, so the wait is
                        # reported when it ends — a four-minute step must not be
                        # indistinguishable from a four-second one afterwards.
                        t0 = started.pop(ev.get("call_id", ""), None)
                        took = f" ({time.monotonic() - t0:.0f}s)" if t0 and time.monotonic() - t0 >= 3 else ""
                        if not ev.get("ok", True):
                            log.write(f"[red]✗ {ev.get('name','')}{took} — {(ev.get('output') or '')[:120]}[/]")
                        elif took:
                            log.write(f"[grey58]✓ {ev.get('name','')}{took}[/]")
                    # Every line below can carry words somebody ELSE wrote — an agent
                    # quoting a page, a linked team's question or answer, a person's
                    # message — and this log reads Rich markup: "[link=…]" would be a
                    # clickable link and "[red]" a forged error. `_esc` makes it text.
                    elif t == "stage" and ecid == self.cid:
                        # a scene of the answer (stage.py), in the form a log can carry
                        from . import stage as stagemod
                        for ln in stagemod.text(ev.get("scene") or {}).splitlines():
                            log.write(f"[b]{_esc(ln)}[/]" if ln.startswith("▶") else f"[grey58]{_esc(ln)}[/]")
                    elif t == "agent_say":
                        # A huddle: agents talking to each other, each on its own
                        # brain. One line per turn, the speaker and the provider it
                        # answered on first — the terminal form of the chat's card.
                        log.write(f"[b]@{_esc(ev.get('speaker', '?'))}[/] [grey58]({_esc(ev.get('provider') or ev.get('model', ''))})[/]  "
                                  f"{_esc(ev.get('text', ''))}")
                    elif t == "agent_msg":
                        # one specialist asking another (the matrix, or swarm), then
                        # the answer — the same two lines the chat card shows
                        if ev.get("phase") == "ask":
                            log.write(f"[b]@{_esc(ev.get('from', '?'))}[/] [grey58]→ @{_esc(ev.get('to', '?'))}[/]  {_esc(ev.get('text', ''))}")
                        elif ev.get("phase") == "progress":
                            log.write(f"[grey58]⋯ {_esc(ev.get('from', '?'))}: {_esc(ev.get('text', ''))}[/]")
                        else:
                            log.write(f"[b]@{_esc(ev.get('from', '?'))}[/] [grey58]({_esc(ev.get('provider') or ev.get('model', ''))})[/]  "
                                      f"{_esc(ev.get('text', ''))}")
                    elif t == "team_message" and ev.get("dir") == "in":
                        # a person on a linked team wrote; answering is `bento link say`
                        log.write(f"[cyan]✉ {_esc(ev.get('sender', '?'))} · {_esc(ev.get('link', ''))}:[/] {_esc(ev.get('text', ''))}  "
                                  f"[grey58]bento link say {_esc(ev.get('link', ''))} …[/]")
                    elif t == "team_link_request":
                        # somebody asks to link; answering is a verb, not a keypress here,
                        # so the line says which one (the digits are the check)
                        log.write(f"[yellow]↔ {_esc(ev.get('name', '?'))} asks to link"
                                  f"{' — code ' + _esc(ev['sas']) if ev.get('sas') else ''}.[/] "
                                  f"[grey58]bento link requests · bento link approve {_esc(ev.get('id', ''))}[/]")
                    elif t == "approval_request":
                        detail = ev["args"].get("command", "") if ev["name"] == "run_command" else json.dumps(ev["args"])[:120]
                        got = await self.push_screen_wait(ApprovalScreen(
                            ev["name"], detail, ev.get("reason", ""), ev.get("offer"),
                            ev.get("card"), ev.get("ethics")))
                        ok, rem = got[0], got[1]
                        await ws.send(json.dumps({"type": "approval", "id": ev["id"],
                                                  "approved": bool(ok), "remember": rem or False,
                                                  **({"typed": got[2]} if len(got) > 2 else {})}))
                    elif t == "error":
                        log.write(f"[red]error: {ev.get('message','')}[/]")
                    elif t == "turn_end":
                        break
                if buf.strip():
                    log.write(buf.strip())
        except Exception as ex:
            log.write(f"[red]connection error: {ex}[/]")


def run():
    import socket
    cfg = cfgmod.load_config()
    port = cfg.get("port", 8321)
    # start the server if it isn't already up
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
    except OSError:
        from . import desktop
        desktop._start_server_thread(port)
    AgentTUI(port, cfg).run()
