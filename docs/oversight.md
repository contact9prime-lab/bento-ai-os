# Oversight

Oversight is one place that answers three questions about a Bento machine.

- **What is working?** The protections, the data, the doors into the machine and the services, each with its
  state in a sentence.
- **Who can reach what?** Every agent, app, mission, linked machine, shared key, phone chat and webhook, with
  what it may do and what it did this week.
- **What looks wrong?** Findings, sorted by how much they matter, each with the step that fixes it.

It also holds the two stops. You can hold one thing, or pause every agent.

Open it from the dock or the app wall, or run `bento oversight` in a terminal.

<!-- screenshots:overview -->

## What is working

Four groups, read from each part's own status every time you look.

| Group | What it shows |
|---|---|
| Protection | Whether agents are paused, the security watcher, the ledger's chain, the sandbox, your autonomy level |
| Data | Your secrets, the databases, the disk, and whether a copy of this machine is kept somewhere else |
| Doors | Remote access, accounts, a hosted agent share, webhooks |
| Services | The brain, Bento's version, schedules, Telegram, WhatsApp, tool servers |

Each row has a mark and a word, so the state never depends on colour. A row that needs something says what,
and has a button to the place that fixes it.

A row only says what was measured. The disk row reads `not encrypted` or `encrypted` from the operating
system. When it can't tell, it says it can't tell.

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

<!-- screenshots:access -->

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
- **Acknowledge it**, with a note. It stays on the list and stops counting. You can take that back.

<!-- screenshots:findings -->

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

<!-- screenshots:reports -->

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

<!-- screenshots:terminal -->

## What it doesn't do

- **No agent can use it.** There is no tool for it. A model can't resume a pause, release a hold,
  acknowledge a finding or change the schedule.
- **It finds what the rules above describe.** It doesn't read what an agent meant to do.
- **It reads Bento's own record.** A program you run in your own terminal isn't in it.
- **An agent app's own tools never reach the gate.** Claude Code's own shell runs in a jail that hides your
  home, and Bento's tools are the only way it changes anything of yours. Oversight shows the steps that went
  through Bento.
