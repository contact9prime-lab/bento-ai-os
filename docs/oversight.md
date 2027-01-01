# Oversight

Oversight is one place that answers three questions about a Bento machine.

- **What is working?** The protections, the data, the doors into the machine and the services, each with its
  state in a sentence.
- **Who can reach what?** Every agent, app, mission, linked machine, shared key, phone chat and webhook, with
  what it may do and what it did this week.
- **What looks wrong?** Findings, sorted by how much they matter, each with the step that fixes it.

It also holds the two stops. You can hold one thing, or pause every agent.

Open it from the dock or the app wall, or run `bento oversight` in a terminal.

![Oversight opens on how things stand: two things need you now, each with what to do about it, then what is worth a look, with Pause every agent at the top](screenshots/oversight-overview.png)

## What is working

Four groups, read from each part's own status every time you look.

| Group | What it shows |
|---|---|
| Protection | Whether agents are paused, the security watcher, the ledger's chain, the sandbox, how far commands reach on the disk, your autonomy level |
| Data | Your secrets, the databases, the disk, and whether a copy of this machine is kept somewhere else |
| Doors | Remote access, the firewall, the ports Bento listens on, accounts, a hosted agent share, webhooks |
| Services | The brain, Bento's version, schedules, Telegram, WhatsApp, tool servers |

The page opens with how things stand in a sentence, then what needs you, each thing with the step that fixes it. Under
that, **Everything Bento watches** is one line for each group: what needs a look by name, then what is fine. Press a
group to read every part of it, each with its state in a word and a door to the place that changes it.

A row only says what was measured. The disk row reads `not encrypted` or `encrypted` from the operating
system. When it can't tell, it says it can't tell.

## Exposure: what the network sees, and what agents reach on the disk

The Exposure tab answers two questions, each measured on this machine rather than read from a setting.

**What the network sees.** Every port Bento's own process listens on, read from its sockets: what each one
is, and whether only this computer or every network it's on can reach it. A listener a feature opened and
didn't mention still shows. Next to it, whether a firewall is on (ufw, firewalld, nftables, or the macOS
firewall). Bento can read whether one is on without root, but not its rules. When none is on, it shows the
commands to switch one on and doesn't run them, because a wrong rule can lock you out of an SSH session.

Bento listening on the network with no firewall on is a **high** finding.

**Moving a door to this computer only.** A port other machines can reach has a button on its row:

- **Bento's page and API**: **This computer only** restarts Bento so its page answers on `127.0.0.1`.
  Remote access keeps working through a tunnel (Tailscale Serve, Cloudflare). You have to be at the
  computer to press it, because from anywhere else it would cut your browser off.
- **Linked teams and machines**: **This computer only** moves the listener to `127.0.0.1`. Machines that
  dial this one directly can't, and a Cloudflare relay still carries them.
- **New machines and device names** (UDP 8620 and 5353): these can't usefully listen on this computer
  only, so the button is **Stop listening**. Settings → Network & Teams turns it back on.

Each one has a way back on the same row (**Let the network reach it**). Every change is an admin's and a
ledger row, and no agent can make it. From a terminal: `bento oversight doors web|team local|network`
and `bento oversight doors discovery off|on`.

![Exposure opens on how many ports are open to your network. Stop listening is beside UDP 5353, and This computer only beside the linked-teams port](screenshots/oversight-doors.png)

<img src="screenshots/oversight-doors-phone.png" alt="The ports on a phone after the linked-teams port moved to this computer, with Let the network reach it" width="300">

**What agents reach on the disk.** The folders the file tools and commands may use (the workspace and any
shared folders, each read-write or read-only) and the ones a command never sees: every home, `/tmp`, `/run`
and Bento's own data. Then which jail commands run in:

- **Open** (the default): a command can also read the rest of the disk outside the homes, such as `/opt`,
  `/srv`, `/var` and other drives. It still writes only its folders.
- **Strict**: a command sees its folders, the system's programs and settings (`/usr`, `/bin`, `/lib`,
  `/etc`) read-only, and nothing else. `/opt`, `/srv`, `/var`, `/mnt` and other drives aren't there at all.
  It applies to agents' commands, the Terminal, agent apps like Claude Code and tool servers. A tool you
  installed under `/opt` won't run in it.

![The Exposure tab after Make it strict: the system's folders listed as read only, and everything else not there at all](screenshots/oversight-exposure-strict.png)

Press **Make it strict** on the tab, or run `bento oversight strict on`. An admin's, on a machine with
accounts. Each change is a ledger row, and the jail reads it at its next command. Strict needs bubblewrap
(Linux); on macOS the jail has no such mode and the tab says so.

The overview now carries the firewall and the ports under Doors, and how far commands reach under Protection:

![Oversight's overview with Folders agents reach, Firewall and Listening](screenshots/oversight-overview-doors.png)

## Traffic from outside

Two kinds of event land in the security record and show as findings:

- **Requests with no sign-in kept arriving**: 30 in a minute from one address on the network, each carrying
  no session cookie at all. That's somebody walking the API. A browser coming back with an expired cookie
  doesn't count, and neither does this computer.
- **A sign-in from a new place**: an account signed in from a network and kind of browser it never used
  before (an IPv4 /24 or IPv6 /48, and the browser's family and system, like "Safari on iPhone"). The
  account's own screens and its paired Telegram and WhatsApp chats hear it, with what to do if it wasn't
  them. The first sign-in ever, and sign-ins at this computer, are only recorded. Each account keeps at most
  40 places, in a private file in its own home, as networks and never full addresses.

## Connections: where the programs Bento started go

Every couple of seconds Bento looks at the programs it started and the connections they have open going
out. Bento knows who each program is because it started it: code an agent ran, an MCP program, an agent's
terminal, an agent app like Claude Code, the shared browser. A program you start in your own terminal, outside
Bento, isn't watched.

An agent app like Claude Code or Codex, and the shared browser, are shown and never paused: their rows read
**Shown, not paused**. An agent app's own tools are fenced by its own settings, so if one of them looked
something up on the web, the row is there to see it, and no card asked. When an agent app runs a mission, its own tools are
off and it uses Bento's. Codex also runs walled off, so only OpenAI's addresses are open to it.

When code an agent ran, an MCP program or an agent's terminal connects somewhere it hasn't been allowed to
go, Bento pauses that program and asks the account it runs for. The question comes on the same card as a
tool's approval, on your screens and your phones:

- **Allow once** lets it carry on. The next program that connects there asks again.
- **1 hour** or **Always** writes a rule for that agent or MCP program and the place the card names. You'll
  find it in Permissions → Rules.
- **Deny**, or no answer in two minutes, ends the program.
- **Ask AI what it means** has your AI explain the connection in a few sentences: what the address and port
  probably are, whether that fits the program, and what allowing it would let it do. It explains and decides
  nothing.

![The card for a code run paused on 1.1.1.1 port 443, with the AI's explanation and Allow once, Deny, 1 hour and Always, beside the Connections tab showing it waiting](screenshots/oversight-connection-card.png)

### Tool servers that fetch something every time they start

A tool server started with `npx` or `uvx` fetches its package list from a registry at every start. A
registry sits behind many addresses, and none of them has a name of its own, so the card used to show a
bare address and Always remembered only that one. The next start used another address and asked again.

Bento now reads how a program is started and checks whether the address is one its registry answers at.
When it is, the card names it ("registry.npmjs.org, where npm packages come from") and Always covers the
name, whichever address it answers at next time. A name is only shown when a lookup confirms it. It
allows nothing by itself: you still say yes once.

A tool server is a standing program, so it's treated differently from code inside a task:

- **With nobody at a screen it waits.** After a restart or an update a tool server asks before anyone has
  opened Bento. It stays paused, for up to twelve hours, and the card is on your screen when you arrive.
  It used to be ended after two minutes, so every restart lost the account's tool servers.
- **Ended is said on the server itself.** In Store → Connectors it reads *ended* with the reason and a **Review**
  button that opens Connections. Allow the connection there and the server starts again.
- **It isn't started again behind your back.** Saving another server's settings used to stop and start
  every server, so each one asked again. Now only the server you changed starts again.
- **A question leaves with its program.** If the server is restarted or switched off while its card is open,
  the card goes away. Nothing was decided, so nothing is recorded as refused.
- **One alert.** The same program ended for the same place is said once a day. The ledger still has a row
  for each time, and Connections shows them as one row with a count.

<img src="screenshots/netwatch-mcp-asking-desk.png" alt="Connectors with two servers reading waiting for your answer, each with a Review button, beside the card that asks about the connection" width="66%"> <img src="screenshots/netwatch-mcp-ended-phone.png" alt="An ended tool server on a 390px phone, with its reason and Review" width="28%">

Tool servers whose key or sign-in only works while you're signed in can't start with the machine. They are
tried again when you sign in or open Bento, and every account's tool servers now start with the machine
instead of with that person's first request.

The **Connections** tab lists every place a program went, what Bento did about it, and whether it's still
open. Open a row to write a rule for next time: for that address, for anything under its confirmed domain,
or anywhere. Refusing a connection that is still open ends its program now.

![The Connections tab: Ask me chosen, and an allowed connection to 1.1.1.1 opened to show the rule and the AI's explanation](screenshots/oversight-connections.png)

<img src="screenshots/oversight-connections-phone.png" alt="The Connections tab on a 390px phone" width="300">

An admin chooses what happens for the whole machine:

- **Ask me** (the default) pauses the program and asks.
- **Watch only** writes each new connection in the ledger and raises a finding, and pauses nothing.
- **Off** doesn't look.

Agent apps (Claude Code, Antigravity CLI, Codex) and the shared browser are listed but never paused. An agent app's
own tools are switched off or jailed when Bento runs it, and the browser is decided site by site. Bento's own
connections, like your AI provider or Telegram, are checked when they're made and aren't listed here. An MCP
server you reach by its address was your choice when you added it.

What it can't do, said plainly:

- **It looks every two seconds.** A connection that opens and closes in between isn't seen, and one that is
  seen may have sent something before its program is paused. It isn't a firewall, and it needs no root.
- **Code is named by what it says.** Big sites sit on shared networks whose addresses have no name of their own. For
  code an agent ran, Bento reads the sites written in the code (and where a few well-known libraries go), and calls the
  address by one of them only when that site answers at it. When none matches, the card says the address has no name and
  lists the sites the code names. A name allows nothing by itself.
- **It reads addresses, not what is sent.** A name is shown only when the address's own reverse name looks
  back up to the same address.
- **It is watching on `bento serve`.** A server started any other way says so on the tab.

Each decision is a `net.connect` row in the ledger, and a program that was ended is a security alert.

## Who can reach what

One row for everything that can act for you or reach into your account.

| Row | What it is |
|---|---|
| Your agent | Acts as you. Its limits are your autonomy level, its hands and the sandbox |
| Specialists | Each agent on your team, with its tools that can change something |
| Apps | Each installed app, with what it was granted |
| Missions | Each mission, on or off, with its team |
| Linked teams and devices | Another Bento you linked, a Zero, a guest pass |
| Shared keys | A key you gave another machine to take your shared agent |
| Community | Machines in a community this one leads or belongs to |
| Phone chats | Telegram and WhatsApp chats that may talk to your agent |
| Webhooks | Addresses that start a mission from outside |

Each row shows its rules by family (files, web, tools, mail and so on), how many of them allow an action on
anything, how many steps it took in seven days, how many were refused, and when it was last used.

Under the table, **Works with nobody there** lists standing arrangements: secrets a mission may use while
you're signed out, sites you're signed in to in Bento's browser, folders shared with you, and tool servers.

![Who can do what: your agent, then each specialist with what it can do in words and when it was last used](screenshots/oversight-access.png)

## Findings

Findings are plain rules over the records. No model writes them.

| Finding | Level |
|---|---|
| The ledger doesn't verify, or security code changed | Critical |
| Remote access is on with no lock | Critical |
| An app, linked team or shared key holds a rule for anything | High |
| Something was refused 25 times in ten minutes | High |
| The sandbox can't start | High |
| A security alert in the last day (a locked sign-in, a forged session, a refused child process) | High or medium |
| A specialist holds a rule for anything | Medium |
| A specialist may run at full autonomy with tools that change things | Medium |
| A linked team can hand work to your own agent | Medium |
| Nothing of this machine is kept anywhere else | Medium |
| A permission nobody used for 30 days | Low |
| Rules left behind by something that was removed | Low |
| A shared key or webhook that never expires | Low |

Each finding says what it is about and what to do. You can:

- **Fix it.** The button goes to the place that changes it, or holds or releases the thing.
- **It's fine**, with a note. It stops counting and stays listed at the end of the page. **Bring it back** undoes that.

![A finding answered with It's fine: a note for whoever reads it next, and it stops counting](screenshots/oversight-findings.png)

![Activity: decisions today and how many were refused, fourteen days as thin bars with a legend in words, who asked the most and what was refused most](screenshots/oversight-activity.png)

## Hold one thing

**Hold** stops one agent, app, mission, linked team, shared key or community machine. The gate refuses every
step it asks for until you release it. Nothing it was granted is taken away, so a release loses nothing.

A hold is a row in Permissions → Quarantine, the same place a runaway app lands. You can release it there
too.

Your own agent can't be held, because it acts as you. Pause every agent instead.

With **Hold what is refused 25 times in ten minutes** on, Oversight holds that one case itself and tells
you. It is off unless you switch it on.

## Pause every agent

**Pause** stops everything. While it is on:

- The gate refuses every step by every agent, app and mission, whatever a rule or the autonomy level says.
- No agent app (Claude Code, Antigravity CLI, Codex) is started.
- A turn already running stops at its next step.

The desktop shows a pill that says agents are paused, with who paused them and why, until you resume.

![Every agent on this machine is paused: the title says so, with the reason, and Resume is the one bright button](screenshots/oversight-paused.png)

On a machine with accounts, an admin can pause the whole machine. Anyone can pause their own agents.

A step an agent app is already running with its own tools finishes. Bento can't stop a program in the
middle of a step it never saw.

## Reports

A report is the whole answer written down, with what changed since the one before: new findings, findings
that went away, things that appeared or were removed, and protections that changed state.

Reports are kept weekly by default. You choose off, daily or weekly, the hour, and the day for weekly.
**Keep a report now** makes one whenever you like. Each can be downloaded as Markdown.

**Tell me about** chooses which new findings raise a notification: critical only, high and up, medium and
up, or none. A finding is announced once.

Reports are files in your own home (`oversight/`, the newest 60). A report holds no secret. It names keys by
what they are for, never by value.

![A kept report opened on what changed since the one before it](screenshots/oversight-report.png)

On a phone the same six pages are a row of tabs, and every button is a full fingertip.

<img src="screenshots/oversight-overview-phone.png" alt="The first page on a 390px phone: two things need you now, each a card with its buttons" width="30%"> <img src="screenshots/oversight-access-phone.png" alt="Who can do what on a 390px phone, one under the other" width="30%"> <img src="screenshots/oversight-findings-phone.png" alt="What needs you on a 390px phone" width="30%">

## For a log collector

**Export the record** gives the ledger and the security record as JSON lines, one decision or alert per
line. An admin can download it from the Activity tab, or run:

```
bento oversight export --days 7 > bento.jsonl
```

Each decision has who asked, what for, the effect (allow, ask or deny), the rule that decided it and how it
ended.

## On a machine with accounts

Each person sees their own agents, apps and missions, and what protects them.

An admin also sees the machine's own rows, and can switch to **Every account**. That view reads each
account's own database and marks every row with whose it is. Looking is on the record, once an hour.

An admin can hold or release something in an account they manage. Changing what it may do stays with its
owner. An Isolated Tenant's admin sees their own tenant.

## In a terminal

```
bento oversight                    what is working, and how many findings
bento oversight findings           the findings, with their ids
bento oversight access             who can reach what
bento oversight exposure           ports, the firewall, and the folders agents reach
bento oversight strict on          a strict jail (off for the open one)
bento oversight connections        where the programs Bento started went (ask, watch or off to choose)
bento oversight connections explain ID    ask the AI what one connection means
bento oversight hold subagent researcher --reason "looking into it"
bento oversight release subagent researcher
bento oversight pause --reason "checking something"
bento oversight resume
bento oversight ack sys:offsite --note "the copy is on a drive"
bento oversight schedule weekly --weekday 0 --hour 8 --notify high
bento oversight report             keep one now and print it
bento oversight reports            the ones kept
bento oversight export --days 7    the record as JSON lines
```

These read the same records with the server down. Add `--user NAME` for one account, or `--json` for the
raw answer. `bento oversight` exits with 1 when something needs you now, so a script can check it.

![bento oversight connections in a terminal: the watcher asks, two connections to 1.1.1.1, and the AI's answer for one](screenshots/oversight-connections-terminal.png)

![bento oversight exposure in a terminal: the ports, the firewall and the folders](screenshots/oversight-exposure-terminal.png)

![bento oversight in a terminal: every system with a mark and its first sentence, the findings with their ids, a hold, a pause and a resume](screenshots/oversight-terminal.png)

## What it doesn't do

- **No agent can use it.** There is no tool for it. A model can't resume a pause, release a hold,
  acknowledge a finding or change the schedule.
- **It finds what the rules above describe.** It doesn't read what an agent meant to do.
- **It reads Bento's own record.** A program you run in your own terminal isn't in it, and neither are its
  connections.
- **An agent app's own tools never reach the gate.** Claude Code's own shell runs in a jail that hides your
  home. In a chat it can create and edit files in your workspace with its own tools, unless you switch that off in
  Settings → Executors, and those steps aren't in the record. Oversight shows the steps that went through Bento.
