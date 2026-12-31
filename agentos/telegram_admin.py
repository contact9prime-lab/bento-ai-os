"""The admin console: running this machine from the phone.

Telegram was a way to *talk to* the agent. This makes it a way to *operate the
OS* — see what agents and flows exist, start one, switch the model, read the
ledger. The machine is often in another room and the phone is the only thing to
hand, so "open Settings on the desktop" is not an answer.

Two rules hold the whole thing up, and neither is optional:

- **Owner only.** An allow-listed chat may converse; only the paired owner may
  operate. Those are different permissions and conflating them would make every
  allow-listed colleague an administrator.
- **A command is never a way around the gate.** Every command that *does*
  something asks the PDP exactly as the equivalent tool call would, with
  `surface="telegram"`, so the same grants, the same approval buttons and the
  same audit rows apply. `/model` is `configure_agentos`; `/run` is
  `agent.invoke`. A console that bypassed policy would be a second, unaudited
  way to use this machine — which is the thing the ledger exists to prevent.

Read-only commands (`/agents`, `/tools`, `/flows`, `/logs`, `/perms`) do not ask,
because listing what exists is not an action. They are still owner-only: the
ledger and the permission table say a great deal about the person who owns this
machine.

Not applicable to the GUI or the TUI — both already have these as apps and
panels. This is the surface that had no way in.
"""

from __future__ import annotations

import contextlib
import re
import time

# One line each, and this IS /help — a list that lives apart from the dispatcher
# is a list that ends up describing commands that no longer exist.
COMMANDS = [
    ("/help", "", "this list"),
    ("/status", "", "model, autonomy, what is running"),
    ("/model", "[id]", "show what answers; with an id, or an agent and its model, switch to it"),
    ("/goals", "[number|name]", "what you're after: how each stands and today's step"),
    ("/missions", "[number|name]", "what Bento works on by itself, and what waits for you"),
    ("/projects", "[number|name]", "what you're making; carry one on from here"),
    ("/agents", "", "the specialists this machine has"),
    ("/office", "", "the office right now — who is at work, as a picture"),
    ("/run", "<agent> <task>", "hand a task to one of them"),
    ("/flows", "", "standing missions, and whether they are armed"),
    ("/flow", "<name> [input]", "run one now"),
    ("/tools", "[search]", "what the agent can do"),
    ("/logs", "[n|search]", "the operator diary, newest last"),
    ("/perms", "", "who has been granted what"),
    ("/new", "[name]", "start a new session; the one before is kept"),
    ("/incognito", "", "a new session that ignores what I know about you and learns nothing"),
    ("/sessions", "", "your sessions in this chat, with a button to go back to each"),
    ("/resume", "<number|name>", "go back to an earlier session"),
    ("/clear", "", "wipe this session's messages"),
    ("/updown", "[on|off]", "a message when I go offline or come back"),
    ("/news", "", "what I tell you here by myself"),
    ("/mute", "[today|name]", "stop my messages: all, until the morning, a kind, or one by name"),
    ("/unmute", "[name]", "let them message you again"),
    ("/here", "[name]", "said in a group: send that goal's news there. /here not name brings it back"),
    ("/steps", "[on|off]", "show what I'm doing while I work: hand-overs, a department's steps"),
    ("/clips", "[on|off]", "a video with sound when a story builds something in 3D"),
    ("/companies", "", "your companies, with a button to open each"),
    ("/company", "[name]", "the open company and its departments; with a name, open that one"),
    ("/people", "", "who may talk to me here, and who is waiting"),
    ("/groups", "[on|off]", "whether I answer in group chats, and which groups"),
    ("/members", "<group>", "who talks to me in a group; allow or block each, or answer only picked people"),
    ("/allow", "<@name|chat id>", "let somebody talk to me"),
    ("/block", "<@name|chat id>", "stop somebody talking to me"),
]


def office_name_of(cfg: dict) -> str:
    from . import office
    return office.current(cfg)["name"]


# What every enabled chat may use. Administration is not in here: a command the
# client offers and the bot then refuses is worse than one that was never shown.
_EVERYONE = {"/help", "/status", "/clear", "/new", "/incognito", "/sessions", "/resume"}


#: Handled by the bridge itself, before the console ever sees them.
_BRIDGE_OWNED = {"start", "clear", "new", "incognito", "sessions", "resume"}
#: "/word" or "/word@thisbot" and nothing else — a command being tried, not prose.
_BARE_COMMAND = re.compile(r"^/[A-Za-z0-9_]{1,32}(@[A-Za-z0-9_]+)?$")


def is_command(text: str) -> bool:
    return (text or "").strip().startswith("/")


def menu(owner: bool) -> list[dict]:
    """The command list Telegram's blue Menu button and `/` autocomplete render.

    Registered with `setMyCommands` by the bridge rather than typed into
    BotFather by hand: this list and the dispatcher are the same list, so the
    menu cannot drift into offering a command that no longer exists.

    Scoped, because the menu is a promise. The owner's chat gets the console;
    everyone else gets the three that work for them. Telegram wants lowercase
    names without the slash, and descriptions of at most 256 characters.
    """
    out = [{"command": "start", "description": "link this chat / say hello"}]
    for cmd, arg, desc in COMMANDS:
        if not owner and cmd not in _EVERYONE:
            continue
        out.append({"command": cmd[1:],
                    "description": (f"{arg} — {desc}" if arg else desc)[:256]})
    return out


def decided(row: dict) -> str:
    """When a chat or a person was let in or blocked, and by whom. One wording for the
    phone and the terminal; the desktop's tables show the same two fields."""
    at = row.get("decided_at")
    if not at:
        return "not recorded"
    day = time.strftime("%d %b %Y %H:%M", time.localtime(at))
    return day + (f", {row['decided_by']}" if row.get("decided_by") else "")


def _fmt_age(ts: float) -> str:
    d = max(0, time.time() - (ts or 0))
    if d < 60:
        return f"{int(d)}s ago"
    if d < 3600:
        return f"{int(d // 60)}m ago"
    if d < 86400:
        return f"{int(d // 3600)}h ago"
    return f"{int(d // 86400)}d ago"


def _lines(head: str, rows: list[str], empty: str) -> str:
    if not rows:
        return f"{head}\n{empty}"
    return head + "\n" + "\n".join(rows)


class Console:
    """Owner-only commands over a chat. `tg` is the TelegramBridge."""

    def __init__(self, tg):
        self.tg = tg

    # ------------------------------------------------------------------ gate

    def _is_owner(self, chat_id: int) -> bool:
        return chat_id == (self.tg._t().get("owner_chat_id") or 0)

    async def _gated(self, chat_id: int, tool: str, args: dict, reason: str) -> tuple[bool, str]:
        """Ask the PDP the same question the tool call would, and honour the answer.

        Returns (allowed, refusal). An "ask" becomes the channel's own approval
        buttons, so operating from the phone feels like the desktop rather than
        like a back door with no lock on it.
        """
        pdp = getattr(self.tg.toolbox, "pdp", None)
        if pdp is None:                     # policy off: the console is off with it
            return False, "policy is not available on this machine right now"
        from .policy import MAIN, person_rule
        tb = self.tg.toolbox
        risk, why = tb.risk_of(tool, args)
        dec = pdp.decide_tool(MAIN, tool, args, risk, reason=reason or why,
                              surface="telegram",
                              base_risk=tb.base_risk(tool, args) if hasattr(tb, "base_risk") else risk)
        person_rule(MAIN, tool, args, dec, pdp)       # confirmed every time, as at the desk

        def close(outcome: str, detail: str = ""):
            # the ledger row says what happened, like every other gated call
            if getattr(dec, "audit_id", "") and hasattr(tb.store, "audit_finish"):
                try:
                    tb.store.audit_finish(dec.audit_id, outcome=outcome, detail=detail)
                except Exception:
                    pass
        if dec.effect == "allow":
            close("ok")
            return True, ""
        if dec.effect == "deny":
            close("denied", dec.reason or "")
            return False, f"refused: {dec.reason or 'policy'}"
        if dec.rule == "ethics":
            # typed at a screen, never a tap on a phone (ethics.py)
            close("denied", "ethics: needs typing at a screen")
            return False, f"{dec.reason} Do it at a screen."
        ok = await self.tg.ask_approval(chat_id, tool, args, dec.reason or reason or why,
                                        offer=dec.grant_offer)
        close("ok" if ok else "denied", "" if ok else "not approved")
        return (True, "") if ok else (False, "not approved")

    # ------------------------------------------------------------- dispatch

    async def _cmd_updown(self, chat_id: int, arg: str) -> str:
        """The owner's switch for the up/down messages (TelegramBridge.say_up/say_down)."""
        from . import config as cfgmod
        t = self.tg._t()
        if arg.lower() in ("on", "off"):
            t["status_messages"] = arg.lower() == "on"
            cfgmod.save_config(self.tg.cfg)
        on = t.get("status_messages", True) is not False
        return ("▲ I'll message you when I go offline and when I'm back." if on
                else "▲ I won't message you when I go offline or come back. /updown on turns it back on.")

    async def _cmd_goals(self, chat_id: int, arg: str) -> str:
        return await self.tg.slash(chat_id, "/goals " + arg)

    async def _cmd_missions(self, chat_id: int, arg: str) -> str:
        return await self.tg.slash(chat_id, "/missions " + arg)

    async def _cmd_projects(self, chat_id: int, arg: str) -> str:
        return await self.tg.slash(chat_id, "/projects " + arg)

    _cmd_goal, _cmd_mission, _cmd_project = _cmd_goals, _cmd_missions, _cmd_projects

    async def _cmd_news(self, chat_id: int, arg: str) -> str:
        return self._goal_news("/news")

    async def _cmd_mute(self, chat_id: int, arg: str) -> str:
        return self._goal_news("/mute " + arg)

    async def _cmd_unmute(self, chat_id: int, arg: str) -> str:
        return self._goal_news("/unmute " + arg)

    async def _cmd_here(self, chat_id: int, arg: str) -> str:
        """Where a goal talks. The bridge answers /here itself, by who says it (a group's chat id is not the
        owner's); this is the same answer for the owner's own chat, so the menu and the dispatcher stay one list."""
        from . import config as cfgmod, goalnews
        said, patch = goalnews.here(self.tg.cfg, self.tg.store, "/here " + arg, "telegram", str(chat_id), own=True)
        if patch:
            cfgmod.save_config(self.tg.cfg)
            goalnews.record(self.tg.store, said, "Telegram")
        return said

    def _goal_news(self, text: str) -> str:
        """The owner's setting for what goals and missions say here (goalnews.py)."""
        from . import config as cfgmod, goalnews
        said, patch = goalnews.command(self.tg.cfg, self.tg.store, text)
        if patch:
            cfgmod.save_config(self.tg.cfg)
            goalnews.record(self.tg.store, said, "Telegram")
        return said

    async def _cmd_steps(self, chat_id: int, arg: str) -> str:
        """The owner's switch for the live steps of a turn (phonelive.py)."""
        from . import config as cfgmod
        t = self.tg._t()
        if arg.lower() in ("on", "off"):
            t["live_steps"] = arg.lower() == "on"
            cfgmod.save_config(self.tg.cfg)
        on = t.get("live_steps", True) is not False
        return ("⚙ While I work, one message here shows the steps: hand-overs, a department's people, "
                "sign-offs. /steps off hides it." if on
                else "⚙ I'll only send the answer. /steps on shows the steps while I work.")

    async def _cmd_clips(self, chat_id: int, arg: str) -> str:
        """The owner's switch for the videos of 3D scenes (TelegramBridge.send_clips)."""
        from . import config as cfgmod
        t = self.tg._t()
        if arg.lower() in ("on", "off"):
            t["clips"] = arg.lower() == "on"
            cfgmod.save_config(self.tg.cfg)
        on = t.get("clips", True) is not False
        return ("▶ When a story builds something in 3D, or is a blueprint, I'll send a video of it with sound after the pictures."
                if on else "▶ Pictures only. /clips on brings the videos back.")

    # --------------------------------------------------------- companies
    # "With Telegram I should be able to open the companies." The same company.switch the
    # desktop's picker calls, a ledger line, and the desktop repaints.

    async def _cmd_companies(self, chat_id: int, arg: str) -> str:
        from . import company as companymod
        rows = companymod.companies(self.tg.cfg)
        if not rows:
            return "▲ No company yet. Set one up in the Office (▦ Company) or with `bento company new`."
        lines = [f"{'▶' if c['active'] else '•'} {c['name']} — {c['departments']} departments, {c['people']} people"
                 + (f"\n   {c['about']}" if c.get("about") else "") for c in rows]
        buttons = [[{"text": f"Open {c['name']}"[:40], "callback_data": f"co:{c['id']}"[:64]}]
                   for c in rows if not c["active"] and c.get("id")]
        text = _lines("▲ Your companies (▶ is open)", lines, "")
        if buttons:
            with contextlib.suppress(Exception):
                await self.tg._api("sendMessage", chat_id=chat_id, text=text[:4000],
                                   reply_markup={"inline_keyboard": buttons})
                return ""
        return text

    async def _cmd_company(self, chat_id: int, arg: str) -> str:
        from . import company as companymod
        if arg:
            return await self.open_company(arg)
        rows = companymod.companies(self.tg.cfg)
        cur = next((c for c in rows if c["active"]), None)
        if not cur:
            return "▲ No company is open. /companies lists yours."
        depts = companymod.departments(self.tg.cfg, self.tg.store)
        lines = [f"• {d['name']}" + (f" — head {d['lead']}" if d.get("lead") else "")
                 + (f", {len(d['members'])} people" if d.get("members") else "") for d in depts]
        return (_lines(f"▲ {cur['name']}" + (f"\n{cur['about']}" if cur.get("about") else ""), lines,
                       "no departments yet")
                + "\n\n@<department> <task> gives a department work. /companies to switch.")

    async def open_company(self, ref: str) -> str:
        from . import company as companymod
        from . import config as cfgmod
        hit = companymod.find(self.tg.cfg, ref)
        if not hit:
            names = ", ".join(c["name"] for c in companymod.companies(self.tg.cfg)) or "none yet"
            return f"▲ No company called '{ref}'. Yours: {names}"
        try:
            row = companymod.switch(self.tg.cfg, self.tg.store, hit["id"], surface="telegram")
        except ValueError as e:
            return f"▲ {e}"
        cfgmod.save_config(self.tg.cfg)
        companymod.record(self.tg.store, f"opened company from Telegram: {row['name']}")
        came = companymod.take_opened(self.tg.cfg, "telegram")
        if came:
            with contextlib.suppress(Exception):
                await self.tg.broadcast(came)
        for t in ("office", "agents", "avatars", "fabric_defs", "spaces_update"):
            with contextlib.suppress(Exception):
                await self.tg.broadcast({"type": t})     # the desktop repaints, as for its own picker
        return (f"▲ {row['name']} is open: {row['departments']} departments, {row['people']} people. "
                f"/company shows them.")

    # ------------------------------------------------------------ people
    # "How can I add new users to talk to the Telegram session?" Somebody who writes
    # first is asked about (TelegramBridge.ask_owner_about); these let the owner name
    # somebody BEFORE they write, by @username or chat id, from the phone itself.

    def _find(self, who: str) -> dict | None:
        from . import channels as chanmod
        h = chanmod.norm_handle(who)
        for c in self.tg.store.tg_list_chats():
            if h and (h == str(c["chat_id"]) or h == chanmod.norm_handle(c.get("username") or "")):
                return c
        return None

    def _allow_list(self, who: str, add: bool) -> None:
        """Add or remove one entry on the channel's standing allow-list."""
        from . import channels as chanmod
        from . import config as cfgmod
        h = chanmod.norm_handle(who)
        rows = [x for x in chanmod.allow_list(chanmod.conf_of(self.tg.cfg, "telegram")) if x != h]
        if add and h:
            rows.append(h)
        chanmod.save(self.tg.cfg, "telegram",
                     {"allow": ", ".join(x if x.isdigit() else "@" + x for x in rows)})
        cfgmod.save_config(self.tg.cfg)

    async def _cmd_people(self, chat_id: int, arg: str) -> str:
        from . import channels as chanmod
        owner = self.tg._t().get("owner_chat_id") or 0
        ok, waiting = [], []
        for c in self.tg.store.tg_list_chats():
            name = (c.get("title") or str(c["chat_id"])) + (f" @{c['username']}" if c.get("username") else "")
            if (c.get("type") or "private") != "private":
                continue                      # groups have their own list: /groups
            line = (f"• {name} ({c['chat_id']})" + (" · owner" if c["chat_id"] == owner else "")
                    + (f"\n   {'let in' if c['allowed'] else 'blocked'} {decided(c)}" if c.get("decided_at") else ""))
            (ok if c["allowed"] else waiting).append(line)
        ahead = chanmod.allow_list(chanmod.conf_of(self.tg.cfg, "telegram"))
        out = _lines("▲ Can talk to me", ok, "only you")
        if waiting:
            out += "\n\n" + _lines("Wrote, not allowed (/allow <id>)", waiting, "")
        if ahead:
            out += "\n\nLet in when they first write: " + ", ".join(
                x if x.isdigit() else "@" + x for x in ahead)
        return out + "\n\n/allow @name or /allow <chat id> adds somebody. /groups lists the groups."

    async def _cmd_groups(self, chat_id: int, arg: str) -> str:
        """The owner's switch for group chats, and the groups a message came in from, each
        with a button. A group is answered only when the switch is on AND it was picked."""
        word = arg.strip().lower()
        if word in ("on", "off"):
            self.tg.set_groups(word == "on", "owner's /groups")
            with contextlib.suppress(Exception):
                await self.tg.broadcast({"type": "telegram_chats"})
        elif word:
            return "▲ /groups on or /groups off. /groups alone shows the groups."
        on = self.tg.groups_on()
        rows = self.tg.groups()
        lines = []
        for c in rows:
            ms = self.tg.store.members("telegram", c["chat_id"])
            who = (f"only picked people ({sum(1 for m in ms if m['state'] == 'allowed')})"
                   if c.get("members_only") else f"everybody ({len(ms)} wrote)")
            lines.append(f"{'✓' if c['allowed'] else '•'} {c.get('title') or c['chat_id']} ({c['chat_id']}) · "
                         + (("answered" if on else "picked, not answered while group chats are off")
                            if c["allowed"] else "not allowed")
                         + (f" · {who}" if c["allowed"] else "")
                         + (f"\n   {'let in' if c['allowed'] else 'blocked'} {decided(c)}" if c.get("decided_at") else ""))
        head = ("▲ Group chats are on. I answer only in the groups you allowed."
                if on else "▲ Group chats are off. I answer in no group. /groups on turns them on.")
        text = head + "\n\n" + _lines("Groups a message came in from", lines,
                                      "none yet. Add me to a group and write there")
        if rows:
            text += "\n\n/members <group> shows who talks to me there." 
        # a group shows up when I'm added to it or made an admin there (my_chat_member);
        # one I was already in, before that existed, needs one of the two
        link = self.tg.group_link()
        if link:
            text += (f"\n\nAdd me to a group: {link}\nAlready in one that isn't listed? Make me an "
                     f"admin there and it shows up here.")
        buttons = [[{"text": (f"Stop {c.get('title') or c['chat_id']}" if c["allowed"]
                              else f"Allow {c.get('title') or c['chat_id']}")[:40],
                     "callback_data": f"who:{c['chat_id']}:{0 if c['allowed'] else 1}"}] for c in rows[:12]]
        if buttons:
            with contextlib.suppress(Exception):
                await self.tg._api("sendMessage", chat_id=chat_id, text=text[:4000],
                                   reply_markup={"inline_keyboard": buttons})
                return ""
        return text

    async def _cmd_members(self, chat_id: int, arg: str) -> str:
        """Who wrote in a group, whether each is answered, and since when. A button per
        person, and one for the group's rule."""
        rows = self.tg.groups()
        low = arg.strip().lower()
        hits = [c for c in rows if low and (low == str(c["chat_id"]) or low in (c.get("title") or "").lower())]
        if not low and len(rows) == 1:
            hits = rows
        if len(hits) != 1:
            names = ", ".join(f"{c.get('title') or c['chat_id']} ({c['chat_id']})" for c in rows) or "none yet"
            return "▲ Which group? /members <name or id>. Groups: " + names
        g = hits[0]
        ms = self.tg.store.members("telegram", g["chat_id"])
        only = bool(g.get("members_only"))
        lines = []
        for m in ms:
            ok = self.tg.member_rule(g, m, m["member_id"])
            name = (m.get("name") or m["member_id"]) + (f" @{m['username']}" if m.get("username") else "")
            lines.append(f"{'✓' if ok else '✗'} {name} · {m['msg_count']} msg"
                         + (f" · {m['state']} {decided(m)}" if m.get("state") else ""))
        text = (f"▲ {g.get('title') or g['chat_id']}: "
                + ("only the people you pick are answered." if only else "everybody in it is answered.")
                + "\n\n" + _lines("Who wrote there", lines, "nobody yet"))
        buttons = [[{"text": ("Everybody may talk" if only else "Only people I pick"),
                     "callback_data": f"gm:{g['chat_id']}:{0 if only else 1}"}]]
        for m in ms[:10]:
            ok = self.tg.member_rule(g, m, m["member_id"])
            buttons.append([{"text": (f"Block {m.get('name') or m['member_id']}" if ok
                                      else f"Allow {m.get('name') or m['member_id']}")[:40],
                             "callback_data": f"mem:{g['chat_id']}:{m['member_id']}:{0 if ok else 1}"}])
        with contextlib.suppress(Exception):
            await self.tg._api("sendMessage", chat_id=chat_id, text=text[:4000],
                               reply_markup={"inline_keyboard": buttons})
            return ""
        return text

    async def _cmd_allow(self, chat_id: int, arg: str) -> str:
        who = arg.split()[0] if arg else ""
        if not who:
            return "▲ Who? /allow @username or /allow <chat id>. They can also just write to me and I'll ask you."
        c = self._find(who)
        if c:
            await self.tg.decide_newcomer(int(c["chat_id"]), True)
            return f"▲ {c.get('title') or c['chat_id']} can talk to me now. I've told them."
        self._allow_list(who, True)
        name = self.tg.bot_username and f"@{self.tg.bot_username}" or "me"
        return (f"▲ {who} is on the list. When they send {name} a message they're in, "
                f"with no need to ask you.")

    async def _cmd_block(self, chat_id: int, arg: str) -> str:
        who = arg.split()[0] if arg else ""
        if not who:
            return "▲ Who? /block @username or /block <chat id>. /people lists them."
        c = self._find(who)
        owner = self.tg._t().get("owner_chat_id") or 0
        if (c and c["chat_id"] == owner) or who.strip() == str(owner):
            return "▲ That's you, the owner. I can't block the owner."
        self._allow_list(who, False)
        if c:
            for h in (str(c["chat_id"]), c.get("username") or ""):
                if h:
                    self._allow_list(h, False)      # however they were written down
            self.tg.store.tg_set_allowed(int(c["chat_id"]), 0, "the owner, on Telegram")
            self.tg.store.log("telegram", f"blocked chat {c['chat_id']} (owner's /block)")
            return f"▲ {c.get('title') or c['chat_id']} can no longer talk to me."
        return f"▲ {who} is off the list."

    async def handle(self, chat_id: int, text: str) -> bool:
        """Returns True if this text was a console command and has been answered."""
        raw = (text or "").strip()
        if not raw.startswith("/"):
            return False
        head, _, arg = raw.partition(" ")
        cmd = head.split("@", 1)[0].lower()       # /logs@mybot in a group
        arg = arg.strip()
        fn = getattr(self, "_cmd_" + cmd[1:], None) if len(cmd) > 1 else None
        if fn is None:
            # A BARE unknown token is somebody trying a command that does not
            # exist; say so. Anything with words after it ("/why did that fail",
            # "/home/p/x.py what is this?") is a sentence and belongs to the
            # conversation — as does /start and /clear, which the bridge owns.
            if _BARE_COMMAND.match(raw) and cmd[1:] not in _BRIDGE_OWNED:
                await self.tg.send(f"▲ I have no command called {cmd}. "
                                   f"Send /help for the list — or just say it in words.",
                                   chat_id)
                return True
            return False                          # not ours — /start, /clear, or a real message
        if not self._is_owner(chat_id):
            # Said plainly rather than silently ignored: a colleague typing /logs
            # should learn this is not theirs to run, not think it is broken.
            await self.tg.send("▲ That one is for the owner of this machine only. "
                               "You can still just talk to me.", chat_id)
            return True
        try:
            out = await fn(chat_id, arg)
        except Exception as e:                    # a broken command must not kill the poller
            out = f"[error] {type(e).__name__}: {e}"
        if out:
            await self.tg.send(out, chat_id)
        return True

    # --------------------------------------------------------- read-only

    async def _cmd_help(self, chat_id: int, arg: str) -> str:
        rows = [f"{c}{' ' + a if a else ''} — {d}" for c, a, d in COMMANDS]
        return _lines("▲ Admin console", rows, "")

    async def _cmd_status(self, chat_id: int, arg: str) -> str:
        cfg = self.tg.cfg
        from . import executors as execmod
        eng = execmod.resolve_engine(cfg)
        running = "idle" if not self.tg._busy else "a turn is running"
        # what answers, never `default_model` alone: while an agent CLI is the engine that
        # model is not the one in use
        brain = (cfg.get("default_model") or "(none)") if eng == "aria" else (
            eng + (f" · {execmod.executor_model(cfg, eng)}" if execmod.executor_model(cfg, eng) else ""))
        return (f"▲ online · {running}\n"
                f"model: {brain}\n"
                f"autonomy: {cfg.get('autonomy')}")

    async def _cmd_agents(self, chat_id: int, arg: str) -> str:
        rows = []
        for a in self.tg.store.list_subagents():
            tools = a.get("tools") or []
            rows.append(f"• {a['name']} — {(a.get('soul') or '').strip()[:70]}"
                        + (f"\n   {len(tools)} tools · {a.get('model') or 'default model'}"
                           if tools else f"\n   read-only · {a.get('model') or 'default model'}"))
        return _lines("▲ Agents  (/run <agent> <task>)", rows,
                      "none yet — ask me to build one and I will")

    async def _cmd_office(self, chat_id: int, arg: str) -> str:
        """The Office's roll call as a picture: each room, its people, BUSY over whoever
        has a run open and what it is doing — the same rows `bento office` prints, so
        the phone and the terminal cannot disagree about who is at work."""
        from . import comic, knowledge, playground
        tg = self.tg
        rows = playground.rollcall(tg.store, tg.cfg, lead_busy=knowledge.active_turns() > 0)
        png = comic.rollcall_image(tg.store, tg.cfg, rows, f"{office_name_of(tg.cfg)} · who is at work")
        out = await tg.send_photo(png, playground.rollcall_text(rows), chat_id)
        return "" if not out.startswith("[error]") else "▲ " + playground.rollcall_text(rows)

    async def _cmd_flows(self, chat_id: int, arg: str) -> str:
        rows = []
        for f in self.tg.store.list_flows():
            roster = ", ".join(r.get("subagent", "") for r in (f.get("roster") or []))
            rows.append(f"• {f['name']} — {'armed' if f.get('enabled') else 'off (holds nothing)'}"
                        + (f"\n   roster: {roster}" if roster else ""))
        return _lines("▲ Flows  (/flow <name> [input])", rows, "none defined")

    async def _cmd_tools(self, chat_id: int, arg: str) -> str:
        from .tools import TOOL_SCHEMAS
        q = arg.lower()
        hits = [t for t in TOOL_SCHEMAS
                if not q or q in t["name"].lower() or q in t.get("description", "").lower()]
        if not hits:
            return f"▲ nothing matches “{arg}”"
        # A phone is not the place for ninety descriptions: names, and the
        # description only when the list is already short enough to read.
        if len(hits) <= 8:
            rows = [f"• {t['name']} — {t.get('description', '')[:110]}" for t in hits]
        else:
            rows = ["  ".join(t["name"] for t in hits[i:i + 3]) for i in range(0, len(hits), 3)]
        return _lines(f"▲ Tools · {len(hits)}" + (f" matching “{arg}”" if arg else ""), rows, "")

    async def _cmd_logs(self, chat_id: int, arg: str) -> str:
        """The operator diary and the decision ledger, together.

        Two different questions get asked from a phone — "what has it been doing"
        and "what did it decide it was allowed to do" — and answering only the
        first is how a permission problem becomes invisible from the road.
        """
        n, q = 12, ""
        if arg.isdigit():
            n = max(1, min(40, int(arg)))
        elif arg:
            q = arg
        rows = [f"{_fmt_age(r['created_at'])} · {r['kind']}: {(r.get('message') or '')[:150]}"
                for r in reversed(self.tg.store.list_logs(limit=n, q=q))]
        out = _lines(f"▲ Logs · last {n}" + (f" matching “{q}”" if q else ""), rows, "nothing yet")
        gated = [r for r in self.tg.store.audit_list(limit=60, q=q)
                 if r["effect"] in ("deny", "ask")][:6]
        if gated:
            out += "\n\n▲ Gated recently\n" + "\n".join(
                f"{_fmt_age(r['ts'])} · {r['effect']} {r['action']} {r['resource'][:60]}"
                f" ({r['principal_kind']}{':' + r['principal_id'] if r['principal_id'] else ''})"
                for r in gated)
        return out

    async def _cmd_perms(self, chat_id: int, arg: str) -> str:
        rows = []
        for g in self.tg.store.list_grants()[:25]:
            who = g["principal_kind"] + (f":{g['principal_id']}" if g["principal_id"] else "")
            rows.append(f"• {'deny ' if g.get('effect') == 'deny' else ''}{who} → "
                        f"{g['action']} {g['resource'][:50]}")
        return _lines("▲ Granted  (revoke in Permissions on the desktop)", rows,
                      "nothing granted — everything still asks")

    # ------------------------------------------------------------ actions

    async def _brains(self) -> tuple[dict, list]:
        """What can answer here (`executors.brains`), and the model list it was built from."""
        import asyncio
        from . import executors as execmod
        from . import providers
        try:
            models = await providers.available_models(self.tg.cfg)
        except Exception:
            models = []                 # an agent CLI can still be chosen with every provider down
        return await asyncio.to_thread(execmod.brains, self.tg.cfg, models), models

    @staticmethod
    def _pick_brain(state: dict, arg: str) -> tuple[str, str, list[str]]:
        """Which executor and model `arg` names: (executor, model, near misses).

        `<executor> [model]`, a provider's model id, a model of the agent that is answering now,
        or a part of one of those that fits only one. An empty executor means nothing fitted.
        """
        from . import executors as execmod
        ex = {e["id"]: e for e in state["executors"] if e["available"]}
        first, _, rest = arg.strip().partition(" ")
        rest = rest.strip()
        if first in ex:
            e = ex[first]
            ids = [m["id"] for m in e["models"]]
            if not rest:
                return first, e["model"] if e["model"] in ids else "", []
            if rest in ids:
                return first, rest, []
            if (named := execmod.model_named(e["models"], rest)):
                return first, named, []
            near = [i for i in ids if i and rest.lower() in i.lower()]
            return (first, near[0], []) if len(near) == 1 else ("", "", [f"{first} {i}" for i in near])
        want = arg.strip()
        # every choice as (what the person may type, executor, model)
        rows = [(m["id"], e["id"], m["id"]) for e in ex.values() if e["kind"] == "provider"
                for m in e["models"]]
        now = ex.get(state["current"]["executor"])
        if now and now["kind"] == "agent":
            rows += [(m["id"], now["id"], m["id"]) for m in now["models"] if m["id"]]
            if (named := execmod.model_named(now["models"], want)):
                return now["id"], named, []
        for label, eid, mid in rows:
            if label == want:
                return eid, mid, []
        near = [r for r in rows if want.lower() in r[0].lower()]
        if len(near) == 1:
            return near[0][1], near[0][2], []
        return "", "", [r[0] for r in near]

    async def _cmd_model(self, chat_id: int, arg: str) -> str:
        """Show or change what answers. The switch is `executors.set_brain`, the one write the
        desktop's picker makes: it used to set `default_model` alone, so on a machine answering
        through Claude Code the phone said "model is now X" and every turn was still forwarded."""
        from . import executors as execmod
        cfg = self.tg.cfg
        state, models = await self._brains()
        cur = state["current"]
        if not arg:
            rows = []
            for e in state["executors"]:
                if not e["available"]:
                    continue
                on = e["id"] == cur["executor"]
                if e["kind"] == "agent":
                    names = ", ".join(m["name"] if m["id"] else "default" for m in e["models"])
                    rows.append(("→ " if on else "  ") + f"{e['id']}  ({names})")
                    continue
                for m in e["models"][:30]:
                    rows.append(("→ " if on and m["id"] == cur["model"] else "  ") + m["id"])
            head = cur["executor"] + (f" · {cur['model']}" if cur["model"] else "") or "none"
            return _lines(f"▲ Answering now: {head}\n/model <id> to switch, or /model <agent> [model]",
                          rows, "nothing can answer yet. Add a provider key on the desktop.")
        executor, model, near = self._pick_brain(state, arg)
        if not executor:
            return (f"▲ “{arg.strip()}” is not one of this machine's models"
                    + (f" — did you mean: {', '.join(near[:5])}?" if near else "")
                    + "\nSend /model to see the list.")
        ex = next(e for e in state["executors"] if e["id"] == executor)
        if ex["kind"] == "agent":
            # which agent answers is the machine's, for everybody on it (`api_set_brain`)
            from . import users as usersmod
            if usersmod.enabled() and not usersmod.is_admin(usersmod.current()):
                return "▲ only an admin can change which agent answers on this machine"
            name = ex["name"] + (f" · {model}" if model else "")
            ok, why = await self._gated(chat_id, "set_engine", {"engine": executor, "model": model},
                                        f"Answer with {name} on this machine.")
        else:
            # Switching the machine's model is a configuration change, so it goes
            # through the same gate `configure_agentos` would — including the buttons.
            ok, why = await self._gated(chat_id, "configure_agentos", {"default_model": model},
                                        f"Switch this machine's model to {model}.")
        if not ok:
            return f"▲ {why}"
        was = execmod.resolve_engine(cfg)
        ok, msg = execmod.set_brain(cfg, executor, model, models)
        if not ok:
            return f"▲ {msg}"
        from . import config as cfgmod
        cfgmod.save_config(cfg)
        self.tg.store.log("policy", f"brain set to {msg} from telegram")
        await self.tg.broadcast({"type": "config"})
        left = (f"\n{was} no longer answers; turns run on this model now."
                if ex["kind"] != "agent" and was != "aria" else "")
        return f"▲ answering with {msg}{left}"

    async def _cmd_run(self, chat_id: int, arg: str) -> str:
        name, _, task = arg.partition(" ")
        name, task = name.strip(), task.strip()
        if not name or not task:
            return "▲ /run <agent> <task> — send /agents to see them"
        defn = self.tg.store.get_subagent(name)
        if not defn:
            return f"▲ no agent called “{name}” — /agents lists them"
        if not self.tg.toolbox.fabric:
            return "▲ the team is not available on this machine"
        # The same first-use consent the desktop asks, reaching the phone: this is
        # `delegate` by another door, and it must not be a cheaper one.
        ok, why = await self._gated(chat_id, "delegate", {"subagent": name, "task": task},
                                    "")
        if not ok:
            return f"▲ {why}"
        await self.tg.send(f"▶ {name} is on it…", chat_id)
        res = await self.tg.toolbox.fabric.run_subagent(
            defn, task, conversation_id=self.tg._conversation_for_chat(chat_id),
            approver=lambda n, a, r, offer=None: self.tg.ask_approval(chat_id, n, a, r, offer=offer))
        return (f"@{name} · {res['status']}\n\n"
                + (res.get("content") or res.get("fault") or "(no output)"))

    async def _cmd_flow(self, chat_id: int, arg: str) -> str:
        name, _, inp = arg.partition(" ")
        name = name.strip()
        if not name:
            return "▲ /flow <name> [input] — send /flows to see them"
        flow = self.tg.store.get_flow(name) if hasattr(self.tg.store, "get_flow") else None
        if not flow:
            return f"▲ no flow called “{name}” — /flows lists them"
        if not self.tg.toolbox.fabric:
            return "▲ flows are not available on this machine"
        ok, why = await self._gated(chat_id, "run_flow", {"flow": name, "input": inp}, "")
        if not ok:
            return f"▲ {why}"
        import asyncio
        asyncio.create_task(self.tg.toolbox.fabric.run_flow(
            flow, inp or f"Run {name}.",
            origin={"surface": "telegram", "chat_id": chat_id},
            conversation_id=self.tg._conversation_for_chat(chat_id)))
        return f"▶ {name} started — I'll report back here."
