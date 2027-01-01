# The team: agents on different AI providers, talking to each other

Your agent is not alone. Every specialist in **Settings → Agents** (the researcher,
the validator, the writer, and any you or your agent make) is its own agent with its own
character, its own tools and **its own brain**. This page covers two things: choosing which AI
provider each one answers on, and getting them to talk a question through with each other.

![A huddle in Chat: the researcher on OpenRouter, the validator on OpenAI and the writer on a custom local server answering each other by name](screenshots/team-huddle-chat.png)

## Each agent on its own provider

Any agent can be pinned to a model on any provider this machine has: Anthropic, OpenAI, Google
Gemini, OpenRouter, a local Ollama model, or a custom OpenAI-compatible server. A researcher on a
free local model, a validator on Claude and a writer on GPT is a normal setup: the cheap agent
does the reading, and the expensive one gets the judgement calls.

- **Settings → Agents → Models** lists every agent with the company it works in (or the
  Default company), its first choice and its **backups** in order. A change applies
  immediately.
- **Settings → Agents** shows each agent's provider on its card, and so does the Crew
  stage. Under each figure is the provider it answers on, and while it works the light above its
  head becomes a tag naming the provider.
- **Ask your agent**, e.g. "put the validator on Claude". Its `set_agent_brain` tool can only
  choose models on providers that exist here, and it asks first, because the move changes who is
  billed.
- **From a terminal**, `bento team` lists everyone, `bento team set writer openai/gpt-4o` pins
  one, `bento team backups writer anthropic/claude-sonnet-5,ollama/qwen3` sets its backups, and `bento team own on|off` is the switch below. It works with the server down.
  `bento team draft "…"` drafts a new specialist, with its persona, look and skills, and asks
  before saving it (see [agents.md](agents.md#making-an-agent)).

![Settings → Agents: the switch, then one row per agent with its face, a model picker and the provider it is answering on now](screenshots/team-settings.png)

![Agents → Models: each agent's company, its first choice, its backups numbered in order, and what is answering now](screenshots/settings-agent-backups.png)

On a phone each agent's row stacks, its backups under it:

![Agents → Models on a 390px phone](screenshots/settings-agent-backups-phone.png)

**The badge always shows what is actually answering, not what the agent was pinned to.** Those
can differ. If an agent is pinned to a provider that is switched off, or has no key yet, the pin
is kept, the agent uses this machine's brain until the provider is on, and the row says so in
words. The **Agents answer on their own providers** switch turns all of this off (one bill, one
provider). Every agent then uses the brain chosen at the top of the page.

**Backups work like the lead's.** The first model in an agent's list that this machine can run
answers; the row names it (`backup 2`) and says why the ones before it couldn't. If a run fails
because its brain isn't available (a usage limit, a lapsed sign-in, a service that is down)
before it has said or done anything, it is asked again of the next backup. A stop, a refusal or
a run that already took a step is never retried. An agent CLI switched off in AI providers is
skipped like a provider that is off.

This holds when your agent runs on another installed agent too. With Claude Code as the
machine's brain, a specialist pinned to OpenAI still answers on OpenAI, through Bento's own
loop and permission gate. Unpinned specialists run where the machine's brain runs.

An agent can also be pinned to an installed agent CLI: Claude Code, Antigravity CLI or Codex
(`bento team set writer codex/gpt-6.3-astra`). That is how several CLIs work on one team. Each such
agent answers on its CLI, started with this OS's tools over the run bridge
([agents.md](agents.md#a-team-of-claude-code-antigravity-cli-and-codex)).

![The roster: each agent's card shows the provider and model it answers on](screenshots/team-roster.png)

## Several at once: handing parts out together

When a request has parts that don't depend on each other, your agent hands them out together and
the specialists work at the same time. Ask for a market, its competitors and their prices, and the
three researchers start together rather than one waiting for the next. A part that needs another
part's result still waits for it.

This holds whatever answers as your agent:

- **The built-in agent** runs every hand-over in one reply side by side (`delegate` and
  `department_task`). The results go back in the order it asked.
- **Claude Code** runs them side by side too. It does that only for tools marked as safe to run
  together, so Bento marks its hand-over tools that way. Measured on Claude Code 2.1.332 with three
  hand-overs of 15 seconds each: 45 seconds of work one after another before, 27 seconds after,
  each starting as soon as its brief was written.
- **A mission** hands its parts out together when it runs on Claude Code, or on the built-in
  agent when somebody is there to answer. A mission on the built-in agent with nobody to answer still hands
  them out one at a time, because a step there can wait for you in the Brief and only one waiting
  step is remembered per run.

Each hand-over still passes the permissions on its own, so two at once may mean two approval cards.
Antigravity CLI and Codex weren't measured.

## Huddles: agents talking to each other

A **huddle** is two to four agents talking a question through in turns. Each one reads what the
others said, answers them by name, and speaks on its own model. That is how an OpenAI agent and a
Claude agent can disagree with each other, and how you can get a second or third opinion.

Start one from any chat surface (the desktop, the TUI) by naming two or more agents at the
start of a message:

```
@researcher @validator @writer should we price the new plan per seat?
```

Or ask your agent to do it ("get the researcher and the validator to argue this out"). It has a
`huddle` tool, summarises the conversation for you afterwards, and can create a specialist first
if nobody on the team fits (`create_subagent`). The new agent gets its own character and walks
onto the Crew stage.

What you see:

- **In Chat**, each turn arrives as it lands, with the speaker's face, name and the provider it
  answered on. A reloaded conversation shows the same card.
- **On the Crew stage**, the one talking lights up with the start of what it said over its head.
  One speaker at a time, the way a conversation goes.
- **In the TUI**, one line per turn: `@validator (OpenAI)  Two of those pages are a year old.`

![The Crew stage during a huddle: provider tags over the working agents, and the researcher's words over its head](screenshots/team-huddle-stage.png)

### What keeps it honest

- **Agents never call each other.** A specialist may not start another agent (that is what keeps
  the tree of agents two deep), and a huddle does not need it to. Bento moderates: every turn
  is an ordinary run of that agent, with the transcript so far in its task. Each turn appears
  in Observability, gets its own budget and model, and every tool call passes the same gate and
  lands in the same ledger as any other.
- **It is its own permission.** Convening a huddle is the `agent.huddle` action, apart from
  "may delegate to the researcher". Below full autonomy your agent asks first. The approval card
  names who is in the room and what each one runs on, because a huddle costs several models at
  once. Only your own agent can convene one: specialists, flows, apps and peers are refused.
  Typing the names yourself is your consent, the same as addressing one agent directly.
- **It is bounded.** At most four agents, three rounds and about 120 words a turn. A round in
  which everybody passes ends the huddle early.

### An approval you can always reach

![A hand-over to the toolsmith waiting for approval: the card floats top right, above the other
windows, and the toast "approval needed — delegate" has a Review button](screenshots/approval-reachable.png)

A hand-over, a huddle or a risky step below full autonomy waits for you. The card is put where
the turn is: in Chat, or in the prompt bar's answer card. When that place is hidden (you opened
a window, or you are in another chat) a copy of the card floats at the top right. Answering
either one closes both, on every screen. You can also reach it these ways:

- **Review** on the "approval needed" toast;
- **Review** on the "waiting for you to approve …" line in Chat or an app's agent panel;
- tapping the "replied" bubble.

![Chat after a question asked in the prompt bar was opened in Chat: the delegate step, the
approval card for it with Allow, Deny and Allow & remember, and Review on the waiting
line](screenshots/approval-in-chat.png)

A waiting card keeps checking that you can see it. If a window covers it, or the prompt bar's
answer card is closed by its own **Open in Chat**, the card is drawn in Chat when that
conversation is open there, and floats top right otherwise.

Before, a turn from the prompt bar put its card inside the bar's answer card, which hides when a
window opens. The hand-over then waited for five minutes on a question nobody could see.

### A big ask fits on the screen

![A 59-line setup script waiting for approval: the card starts with what Aria said it is doing,
in quotes, shows the first lines of the script, and has Show all · 59 lines above Allow and
Deny](screenshots/approval-long-command.png)

The card's first line says what the step is for. When your agent said so in the reply that made
the call, those are its words, in quotes, because it is the agent's claim and not something the
gate checked. Otherwise it is the step in plain words, such as "Build an app: Big Board". Below it
is exactly what will run or be written. A long command shows its first lines and **Show all**,
with the number of lines, so nothing is hidden without saying so. The card never grows past the
screen: it scrolls, and Allow and Deny stay in view.

![The same card on a phone with Show all open: the script scrolls inside its box and the buttons
are still on screen](screenshots/approval-long-command-phone.png)

Telegram, WhatsApp, the TUI, the terminal chat and `bento flow approvals` all say the same first
line, then the start of the command and how many lines are not shown. Before, a 59-line command
made the floating card 1,896px tall on a 900px screen, and Allow was off the bottom.

## Agents messaging each other: the matrix, and swarm

A huddle is you (or your agent) putting agents in a room. A **message** is one specialist
deciding, mid-task, to ask another: the researcher checking a figure with the validator before
it reports back. Each specialist has an `ask_agent` tool. The colleague answers as itself, on
its own model and with its own permissions, and the answer comes back to the one who asked.

![A researcher on OpenRouter asks the validator on OpenAI, and uses the answer](screenshots/team-message-chat.png)

**Who may ask whom is a permission matrix.** Every pair of agents is a cell: rows ask, columns
answer. You set it in **Settings → Agents → Who may ask whom** (tap a cell to cycle
*ask → allow → block*), with `bento team allow|block|ask ASKER ANSWERER`, or by answering the
card the first time a pair talks:

![The approval card: researcher wants to ask validator; Allow, Deny, or Allow & remember](screenshots/team-message-approval.png)

**Allow & remember** fills that cell, so the matrix builds itself from your answers. Cells are
ordinary permissions, so the **Permissions** app lists and revokes the same rows.

A remembered answer lasts until you take it back. It has no expiry, survives a restart and
applies wherever you talk to your agent (the desk, Telegram, WhatsApp, the terminal). The same
goes for *Allow & remember* when your agent hands a specialist a task. It ends when you
revoke it in Permissions, set the cell back to *ask*, or delete the agent: a deleted agent's
permissions go with it, so a new agent with the same name starts from nothing. Inside a
mission only the mission's own rules count.

For a shell command, *Always* covers the next command like the one you allowed. A chain such
as `cd app && npm test` is remembered as its programs, so `cd web && npm run build` is
allowed too, while a program you never allowed still asks. A line with a redirect or a
substitution, such as `pytest 2>&1 | tail -5`, is remembered as exactly that line, because
a wildcard there could hide `> ~/.bashrc`. It used to remember only the first program, and
these commands asked every time.

![The matrix in Settings: four agents, one allowed pair and one blocked pair](screenshots/team-matrix.png)

**The mode switch** (Settings → Companies → Working together, or `bento team talk`) has three settings:

| | An empty cell | A cell you allowed | A cell you blocked |
|---|---|---|---|
| **Ask me** (the default) | asks you; nobody there = no | talks | refused |
| **Swarm** | talks, without asking | talks | refused |
| **Off** | refused | refused | refused |

Swarm is the matrix switched wide open. It is not a second system: every limit below still
holds, every message is still a run and a ledger row, and a cell you blocked stays blocked.

Swarm also opens your lead agent's hand-overs. When your agent gives one of your specialists
a task, or pulls a few of them into a huddle, it no longer asks you first. Some things still
ask: an agent on a linked team, starting a mission, anything that runs on a schedule or
from a webhook, because nobody is there to watch it, and a turn that has read something from
outside. Blocking a specialist in Permissions
still stops it. Under *Ask me* your lead asks once per specialist, and *Allow & remember*
makes that stick.

### Each company decides for itself

The rules above belong to the **Default company**, which is every agent and everything outside a
company. Each of your companies can set its own in Settings → Companies → **Working together**:

- **Its own mode**: off, ask me first or swarm, or the Default company's (the default).
- **Its own cells** for its own people. A cell left empty follows the Default company's and is
  drawn faded; a cell you set decides inside that company, either way.

Which company's rules count is decided by where the work is: a chat in a company, or a run of its
desk or one of its missions. So if the researcher may ask the writer in the Default company but not
in Acme, then while you work in Acme the researcher can't ask the writer. The refusal says so, and
says what to do: work in another company, or change the cell. In a terminal:
`bento company talk Acme swarm`, `bento company talk Acme researcher writer block`, and
`bento company talk` to list every company's mode and cells.

There used to be a fourth mode, Democracy, where three agents gave their view on your card and a
huddle ended with a vote. It was removed: the vote never decided anything, and it cost a model call
per voter. A machine that had it now asks you first.

### The shape of a conversation, and the limits you set

- **Asking back is a clarification, not a loop.** The validator, asked by the researcher, may
  ask the researcher back ("which plan, Pro or Team?"). The question goes *up* to the
  researcher that asked, which still holds everything it knew, and it asks again with the
  answer. No fresh copy of the researcher is started, because a copy would know nothing. How
  many times a colleague may ask back is a limit (default 2, 0 turns it off).
- **A real cycle is refused.** In A → B → C, if C asks A, A is not C's asker; it is waiting on B.
  Bento records who is in the conversation, and the model cannot edit that record.
- **Limits are settings.** Settings → Agents → Limits, or `bento team limits
  hops=3 budget=20`:

| Limit | Default | Range | What it bounds |
|---|---|---|---|
| `hops` | 2 | 1–6 | how far one question may travel (A → B → C is 2) |
| `budget` | 6 | 1–100 | questions one task may send in total |
| `clarify` | 2 | 0–5 | times a colleague may ask its asker back |
| `huddle_agents` | 4 | 2–8 | agents in one huddle |
| `huddle_rounds` | 3 | 1–6 | rounds in one huddle |

  The budget is **per task**, so several swarms running at once each get their own. The
  ceilings are fixed because every one of these multiplies model calls, and a typo of 600
  should not become a bill. Every change to a limit is an audit row.

### What holds in every mode

- **Untrusted content stays marked.** If the validator read a web page to answer, its reply
  arrives marked, and the researcher's turn is held to the same care as if it had read the page
  itself. The asker's own untrusted content travels with the question.
- **In a mission, when the mission says so.** A mission's editor has **Specialists may
  consult each other**. Turned on, every agent on its roster may ask every other one *inside
  that mission*, and its consent screen says so before you enable it. Turned off (the
  default), they work through the orchestrator only. The two worlds don't leak into each
  other: a cell you allowed at the desk does not open a mission, swarm does not reach into
  one, and a mission's consent does not open the desk.
- **Only specialists.** Apps, a flow's master and peers cannot message an agent. Your own agent
  has `delegate` and `huddle` instead.

### Does full autonomy open the matrix? No.

Autonomy (*balanced*, *full*) is how much an agent may **do** without asking: run a command,
write a file. Who may **recruit whom** is a different question, and only the matrix answers it.
An empty cell asks at every autonomy level, including full. On a run nobody is watching (a
schedule, a webhook), an empty cell is refused rather than answered on nobody's behalf. Only
**Swarm** opens empty cells. A huddle is different: your own agent convening one follows
autonomy, because you asked your agent, not a specialist.

### Everything is in the audit ledger

The hash-chained audit ledger (Permissions → What happened, `audit_verify`) records:

- **every decision**: each message asked, allowed, refused or blocked (`agent.message`), each
  huddle (`agent.huddle`), each model pin by the agent (`agent.write`);
- **every change to a permission, from any door**: a cell set in Settings or with the CLI,
  "Allow & remember", the Permissions app, a flow's own permissions, a revoke, and a deleted app
  taking its permissions with it (`grant.write`, `grant.change`, `grant.revoke`). A change you
  made is recorded as yours; one the system made (a flow reconciling its permissions) is
  recorded as the system's, with the flow named;
- **every team switch**: the talk mode, the own-providers switch and a model pinned from
  Settings or the CLI (`team.write`, `agent.write`).

## Free talk: let them talk among themselves

Everything above is agents talking because somebody asked them something. **Free talk** is
the other case: you let the team talk among themselves for a few minutes, about a topic or
about anything that would help you, and read what they come up with. It's experimental, and
it only ever starts because you started it.

Settings → Agents → **Let them talk**:

1. Pick who talks (two to six of your agents) and, if you like, what about.
2. Pick when it ends: **5, 10 or 20 minutes**, or **10, 20 or 40 messages**, whichever comes
   first. It also ends when nobody has anything new to say, or when you press **Stop**.
3. Pick **Talk only** (no tools at all, so they can only talk) or **Talk and use their
   tools** (their own tools, under their own permissions; anything that needs you still asks).
4. Read the caution, tick **I understand**, and press **Start free talk**.

![Settings → Agents → Let them talk: three agents picked, a topic, 5 minutes or 20 messages, Talk only, the caution in amber and the I understand tick](screenshots/team-freetalk.png)

It gets its own thread in Chat, under **Your agents talking**, and every message lands there
as it is said, in that agent's face, with who it was for and the brain it answered on. Each
agent speaks when it is spoken to, and nobody waits more than a lap of the room: in the first
live run two agents kept answering each other and the third never spoke, so now the one who
has waited longest gets the floor.

![A free talk in Chat: the validator tells the researcher what it thinks is missing, and the researcher answers, each with its face, the one it is talking to and Claude Code as the brain](screenshots/team-freetalk-chat.png)

**In the Office**, the people in a free talk get up and meet at the meeting-room table as soon
as the first word is said. Each line is said there in a balloon, the line before it fades, and
they go back to their desks when the talk ends. Before this (first), the Office sat still while
they talked and put "done ✓" over a desk after every line.

![Before: the Office during a free talk, everyone at their desks and "done ✓" over Health](screenshots/office-freetalk-before.png)
![After: kofi, lina, maya and ravi at the meeting-room table, lina's line in a balloon and every line in the log underneath](screenshots/office-freetalk-after.png)

On a phone the meeting room is at the edge of the screen, so a balloon is kept inside it.

![Before, on a 390px phone: nobody moves and nothing is said](screenshots/office-freetalk-phone-before.png)
![After, on a 390px phone: the four at the table, one line at a time, on the screen](screenshots/office-freetalk-phone-after.png)

From a terminal: `bento team freetalk "what should we try next?" --minutes 5 --messages 20 --yes`
(add `--act` for tools, `--agents a,b` to pick), and `bento team freetalk stop`.

**Why it is careful.** It is the one time your agents talk with nobody asking them anything,
so every message is a model call you did not ask for one by one. That is why the limits are
yours to pick and have ceilings no request can pass (20 minutes, 40 messages, 6 agents), why
the caution has to be ticked, and why no agent can start one: there is no tool for it, only
your screen and your terminal. It is refused while **Agents message each other** is Off, and
one runs at a time.

**Everything is kept.** A free talk is a run of its own (kind `freetalk`), and every message
is a run under it on that agent's own brain, so every tool call in *talk and act* mode is an
ordinary ledger row. Each message is also written to the session as it is said, the whole
transcript is the session's output, and the start and the end are ledger rows of their own
(`team.freetalk`) pointing at the session. The Chat thread is written message by message, so
a server that stops in the middle keeps everything said until then.

## Where to see your agents talking

- **Settings → Agents → Agent-to-agent talk** lists every time your
  agents talked to each other, newest first: free talks, huddles and one agent asking
  another. Each one opens in Chat or replays in the Run Inspector.
- **Chat** shows them as they happen, in the thread that caused them: a huddle or a question
  between agents is a card in that conversation, and a free talk is its own thread.
- **The Run Inspector** replays any of them message by message, with who said what to whom.
- **The Office and the Crew stage** show it as it happens: agents walk over to each other and
  speak over their heads.
- **With voice on**, you hear them too, each in its own voice (below).
- **In a terminal**, `bento team log` lists them and `bento flow events <run>` prints one in
  full, with the server up or down.

![Agent-to-agent talk in Settings: two free talks, each with its three faces, when, how many messages and its topic, with Open in Chat and Replay the run](screenshots/team-talklog.png)

![A free talk replayed in the Run Inspector: 3 agents, 10 messages, finished in 2m 30s, and each message with the one who said it and the one it was for](screenshots/team-freetalk-run.png)

## Hearing them: a voice for each agent

With **Speak replies aloud** on (Settings → Voice, or Voice in Chat's toolbar), or in Jarvis
mode (the mic in the menu bar or the prompt bar), a huddle, a free talk and one agent asking
another are heard as well as read, and each agent speaks in its own voice. Your lead keeps the
voice you chose. The others get a voice picked from their name, so it stays the same every
time, and a pitch of their own for devices with only one or two voices. Lines are queued, so a
room of agents is heard in order and your lead's reply comes after them. **Each agent speaks in
its own voice** in Settings → Voice turns it off.

In Jarvis mode, ask for a huddle out loud ("at researcher, at writer, should we launch on
Friday?" is heard as `@researcher @writer …`) and you hear the room talk it through, then your
lead's answer, then it listens again. Voices come from your browser and device, so they vary
between a Mac, Windows, Linux and a phone. The terminal has no speaker on purpose; the same
words are text in the chat and in `bento team log`.

## Linked teams: your agents and somebody else's

Your researcher can ask an analyst that lives on **another Bento**: a colleague's laptop,
the office server, a Pi in another room. It can also ask one that belongs to **another
account on this machine**. That is a *linked team*. It is the same `ask_agent` with the
same matrix, and the name carries the link: `analyst@office`.

Both kinds are authenticated. Neither one is a shared password.

### Linking two machines: ask, approve, compare six digits

It works like signing a TV into a streaming account, or pairing a phone over Bluetooth
(the OAuth *device flow*). Nothing is copied from one screen to the other.

1. **Home** types the other machine's name or address and presses **Ask to link**
   (Settings → Network & Teams → Linked teams, or `bento link request office.local`).
   Home shows six digits: *Waiting for office to approve. Make sure it shows 506 883.*
2. **Office** gets a card on every screen that is open (a toast with **Review**, the
   Settings card, a line in the TUI): *home asks to link its team with yours. Check that
   home shows 506 883.* **Approve** or **Deny**, or `bento link approve <id>`.
3. Home hears the answer within two seconds. On a yes both sides are linked at the same
   moment. If home has gone away by then, neither side is linked.

![Home has asked office to link and shows the six digits to compare](screenshots/team-link-ask.png)

![Office gets the request: the same six digits, Approve and Deny, and a toast with Review](screenshots/team-link-approve.png)

**The six digits are the security check.** Each side computes them on its own from the
two certificates it actually saw, and they are never sent over the network. A machine in
the middle would have to show each side its own certificate, because it does not hold
the real one's key, so the two screens would show different digits. That is why the card
says to deny when they differ. It is Bluetooth's *numeric comparison* for the same
reason: two machines that have never met share nothing else to check each other with.
`tests/test_teamlink_request.py` puts a real relay in the middle and checks that the
digits disagree.

Other rules the request follows:

- **Approving lets nothing through yet.** The next step is ticking which of your agents
  theirs may ask (below).
- **One card per machine.** Asking again replaces the card, **Withdraw** removes it, and a
  request nobody answers expires after ten minutes. Five requests per address per ten
  minutes is the ceiling, because each request puts a card on somebody's screen.
- **Who it reaches.** On a machine without accounts, the one person there. On a machine
  with accounts, you can address the request to a person: `ada@office.local`. Only Ada sees
  that card and only Ada can approve it, and the link lands in her account with her agents.
  A request addressed to nobody goes to the admins, since it is their machine. (Before this
  rule, every account saw every card, and whoever tapped Approve first won a link meant for
  somebody else.)

On a phone the card stacks, and Approve and Deny are full-size buttons:

![The request on a 390px phone: the digits, Approve and Deny](screenshots/team-link-approve-phone.png)

### Underneath: each install is its own certificate authority

Each install has its own small certificate authority (`~/.agentos/pki`). It is made the
first time it is needed and its key never leaves the machine. Approving trades the two
CAs. From then on every connection is **mutual TLS**, and each side checks two things:
the certificate must be issued by the CA it linked with, and it must be the exact
certificate recorded when linking. Nothing else gets past the handshake, and no public
authority is involved.

Other machines can ask only while this one is listening (**Let other machines ask to
link**, or `bento link listen on`). The listener uses its own port: the server's port + 1
(8322), or `team.link_port`. Turning it on is admin-only on a machine with accounts,
because it opens a port. Asking another machine needs nothing turned on here.

![Settings → Network & Teams → Linked teams: the address box, this machine's certificate, the listener switch, and one linked machine whose agents may ask the researcher](screenshots/team-links.png)

![Linked teams on a 390px phone](screenshots/team-links-phone.png)

**For a machine nobody can approve on** (a headless box set up over SSH), the older invite
is folded away under *Use an invite code instead*. `bento link invite machine` prints a
`bento://link/HOST:PORT/CODE#FINGERPRINT` line and `bento link join '<line>'` redeems it
on the other machine. The code works once, lives ten minutes and is stored only as a
hash. The joiner checks the fingerprint before sending the code, and an address that
keeps guessing is shut out.

### Between accounts on one machine: pick the person, they approve

Two people with accounts on the same Bento need no network, no certificates and no
digits, because the server already knows who each of them is. Pick the other account and
press **Ask this account to link** (`bento link request account bob`). Bob sees the
request when signed in as himself and approves it (`bento link approve <id> --user bob`).
Only Bob can say yes, and nobody can link on another person's behalf. A question crosses
in-process, and it is answered **in the other person's own directory, under their own
gate**, exactly as if it had come over the network. (A code redeemed while signed in,
`bento link invite account` / `redeem`, still works too.)

### Visiting a linked team's office

The Office's **⇄ Visit** button, the home screen's team chips and the Crew scene show a
linked team's people. It is one more request on the link (`office`), answered on their
side with their office's look, their lead, and **only the agents your link may ask**, each
busy or free. What they are working on is never sent, and neither is whether their lead
is busy. Everything that arrives is held to this machine's own choices (style, pet,
colours, the character palette) and drawn by this machine's painter. **Ask** beside a person opens
Chat with `@researcher ask analyst@office: ` typed for you, so the question goes the way
every question to a linked team goes. Details and pictures are in [the Office](office.md#visiting-a-linked-teams-office).

### Talking to the people on a linked team

A link connects the **people** as well as the agents. **Team Chat** (in the dock, or **Message**
on a link's card) has one conversation per linked team: another Bento over the same mutual-TLS
link, or another account on this machine. It is live both ways: a message arrives as a toast
with **Open** on every screen that person has open, and in the thread if it is already open.

![Team Chat: Sam writing to Priya on the office machine, with Otto's face (office's agent) at the top and each person's own face beside their words](screenshots/team-chat.png)

- **You see who you are talking to.** Each message carries the sender's name and face. The top of
  the thread shows the other team's agent, its name and its look. That is the team's identity,
  and it travels with the link. On a machine with accounts you are your account's name. On one
  without, you pick the name you go by (**Change** in Team Chat, or `team.my_name`).
- **Honest about delivery.** ✓ means the other side has it. *kept* means this machine cannot hand
  it over right now: the other one is off, or cannot be reached from here. It then goes with the
  next exchange in either direction: their next message, a retry every 30 seconds, or opening
  the thread. *refused* means they said no, and the reason is shown. A message is never
  delivered twice, because the id is the same on both sides.
- **Each side can close the door.** Untick **Take messages** in a thread and that team's
  messages are refused. The sender is told so in words, and refused messages are not retried.
  The switch is audited (`link.chat`).
- **No agent reads it.** Messages between people are kept in each person's own database, and no
  tool or prompt can reach them. Somebody else's words are the untrusted content the taint rules
  exist for, and the simplest safe answer is that they never reach a model. A message runs
  nothing and spends nothing, so it is not a permission decision each time. What is audited is
  the link that opened the door and the switch that closes it.
- **Bounded.** 4,000 characters a message, 30 a minute from one link.

On a phone, Team Chat shows one pane at a time: the list of teams, then the thread with a back
button.

![Team Chat on a phone: the thread with home, Aria's face at the top, the messages and the composer](screenshots/team-chat-phone.png)

**From a terminal**, `bento link say office "Is the Q3 deck ready?"` sends and `bento link chat
office` shows the conversation, pulling anything waiting. Both work with this machine's server
down: a machine link goes straight over its own mTLS, and an account link goes into the other
person's home (they see it the next time they open the thread). The chat TUI prints an arriving
message as a line.

### A link grants nothing

A link says who the other side is. What their agents may ask yours is still the matrix,
decided on **your** side:

| | Default | Opened by |
|---|---|---|
| Their agents asking yours | asks you when a screen of yours is open, otherwise **refused** | ticking which of your agents they may ask (`bento link allow office analyst`) |
| Your agents asking theirs | asks you, every time | **My agents may ask without asking me** (`bento link mine office on`) |

- **Not even names.** Before a cell allows anything, a linked team sees none of your agents:
  **Check** on their side shows only the agents you let them ask. A refusal reads the same
  whether the agent they named exists or not, so they cannot list your team by guessing.
- **An undecided question is yours to answer.** When their agents ask one of yours and you haven't
  decided that pair, a card asks you if one of your screens is open. With none open it is a no, at once.
  Anything else they try is refused without asking.
- **Swarm never reaches across.** Swarm opens empty cells between *your own* agents. A
  linked team is somebody else's, and every cell to or from one is explicit.
- **A link principal can do nothing else.** Their agents appear here as `team:<link>/<agent>`,
  which may be granted `agent.message` and nothing more. Delegating, convening a huddle,
  writing permissions and defining flows are refused outright.
- **Every answer from another team is untrusted, refusals included.** It was not written on
  this machine, so the asker's turn is held to the same care as after reading a web page.
  That covers a refusal's wording too, which they chose. The question is untrusted where it
  is answered, too.
- **The limits cross with the question.** The hops, the per-task budget, clarify-back and
  loop detection hold across the link. The chain records `researcher@home`, so office's
  analyst asking home's researcher back is a clarification, while a cycle is refused.
- **Ending a link revokes every cell that named it**, on both sides for an account link.
  Every step is an audit row, on the side where it happened: a request (`link.request`),
  an approval or refusal (`link.approve`, `link.deny`), an invite (`link.invite`), the
  link itself (`link.write`), each cell (`grant.write`, `grant.revoke`) and the end
  (`link.revoke`).

Where the answer is shown, the asker's side sees it as an ordinary message, with a face and
the provider it answered on. On the answering side the question shows on the Crew stage
(the agent being asked lights up) and as a toast saying who asked, so a person at either end
knows their agents are being consulted. It is never written into a chat you have open: it
belongs to no conversation here.

### What a link lets either machine do on the other

A link is **between equals**. Neither machine is the other's master, and the link reaches no
file, command, tool or model on the far side. The wire carries eleven requests: pair,
request, poll, cancel, hello, roster, ask, mission, chat, pull and office. None of them reads,
writes or runs anything by itself. (`mission` only *records* one of your missions on their
side; see below. `office` is a visit: see "Visiting a linked team's office".)

- **Your agents can only *ask a question* of the agents they let you ask.** Their agent
  answers with *its* tools, under *their* permissions, on *their* model and their bill, and
  you get text back. You cannot reach their files, their shell, their memory or their keys.
  If you want their machine to do something for you, their agent decides whether to, within
  what their side allowed it.
- **The same holds the other way.** Nothing of yours is reachable until you tick an agent
  for them, or say yes when they ask. What an agent you allowed can *read*, their question can ask it to *repeat*. So
  tick agents whose reach you are happy to share. A "front desk" specialist with no file or
  memory tools is the safe shape.
- **A question from another team cannot make your agent *change* anything unless you said
  so.** It arrives marked untrusted, so every step that would change something needs a
  person. If one of your screens is open, you get the card: it says which team asked which
  of your agents to do what. If none is open, the answer is no, straight away. That holds
  **at full autonomy too** (see [security](security.md), the taint ceiling). The one way to
  say yes ahead of time is a *standing permission* (next section). Reading stays possible.
  That is the honest limit above: what the answering agent can read, it can put in its
  answer.
- **Their model calls cost you nothing, and yours cost them.** Asking is bounded by the
  hop, budget and rate ceilings below, on both sides.

### Standing permissions: saying yes ahead of time

Sometimes you *want* another team's questions to change something here. For example, their
Monday mission asks your analyst to file the weekly report into a folder you both read. The
default above would put a card on your screen every Monday, or refuse when nobody is there.
A standing permission is that yes, given once and narrowly:

> **home** may have **analyst** **write files in** `~/shared/reports`, until 25 October.

It is one team, one of your agents, one action and one folder or tool. You give it in two
places:

- **On the card.** When their question needs a person, the card's third button reads
  **Always let home have analyst do this**. For a file, it covers the file's *folder*, because
  a weekly report gets a new name every week.
- **In Settings → Network & Teams → Linked teams → the link → Without asking me.** Pick the agent, the
  action and the folder or tool, and optionally a number of days. From a terminal:
  `bento link let home analyst fs.write ~/shared/reports --days 30`. List them with
  `bento link standing home`; remove one with `bento link unlet home <id>`.

![The card when a linked team's question needs a person: it names the team and the agent, and its third button writes exactly one standing permission](screenshots/team-standing-card.png)

![Settings → the link → Without asking me: one standing permission (analyst may write files in a shared folder, until a date) and the form to add another](screenshots/team-standing.png)

On a phone the same section stacks, and every control keeps the tap floor:

![The same Without asking me section on a 390px phone, stacked, every control at the tap floor](screenshots/team-standing-phone.png)

What it can never be, whoever asks:

| Refused | Why |
|---|---|
| A shell (`run_command`, `run_python`), sending anything out, anything confirmed every time, anything that changes this OS | `tool.use` is an allow-list, currently `save_report` and `notify`. A deny-list is correct only until the next tool is added. |
| Delegating, huddles, defining agents or missions, fetching the web | only `fs.write`, `memory.write`, `kg.write`, `media.generate`, `media.write` and those tools can be standing |
| Everything (`*`), `/`, a system folder, `/tmp`, **any home folder itself** | name a folder *inside* your home, never the home |
| A hidden file or folder anywhere in the path (`.bashrc`, `.ssh`, `.git/hooks`, `.config/autostart`) | where a written file becomes code that runs |

What still holds while one is in place:

- **It is matched against where the write really lands.** `~` is expanded, a relative path is
  taken from the workspace (as the write tool does), and `..` and symlinks are resolved. A
  glob is not a path: `shared/*` also matches `shared/../../.bashrc` as text, so the text
  the model wrote is never what is checked.
- **It applies only when everything untrusted in the run came from that one team.** If your
  analyst also read a web page or a mail on the way, or a second team's answer, the card is
  back.
- **It sits inside the ceiling, never above it.** Hard blocks, built-in denies, the channel
  and rate ceilings still apply, an explicit **deny** row for that agent still wins, and
  **strict** in *Content from outside* still refuses. Settings says so when that is why
  yours are not in use.
- **It is a grants row** (`team:<link>/*`, action `team.act`). So it is in Permissions,
  every change is an audit row (`grant.write`, `grant.revoke`), it can expire, and
  **ending the link revokes it** with every cell that named it.

### Handing work to a linked team, and a machine with no agents

Your lead can hand work across a link itself. Ask it to, or let it decide: it's told which
teams are linked, and `linked_teams` lists who on each one it may give work to.

- **A whole task to their lead**: `delegate` to `lead@<team>`. Their lead takes it to their own
  specialists and departments and answers. This is how a machine with no agents of its own
  offloads its work: everything that needs more than the lead goes across.
- **One part to one of their agents**: `delegate` to `name@<team>`, the same question a
  specialist asks with `ask_agent`.

Both sides decide. Here, the first hand-over to each is asked, and *Allow & remember* writes it
as a rule you can see and remove in Permissions. There, the owner ticks **They may hand whole
tasks to <lead>** on the link (or `bento link allow <team> lead`), also a rule in Permissions.

When their agents ask one of yours and nobody here has decided that pair yet, **you're asked**: a
card on your screens names the team, who they want and what they wrote, with Allow, Deny and
*Allow & remember*, which writes the same rule as the tick on the link. It needs the link, so a
stranger never puts a card on your screen. A pair you blocked is refused without asking, and
with none of your screens open the answer is no, at once. Each card is a `link.ask` line in the
ledger.

**What their work runs on here** is yours to choose, on the link's card under *Their work here
runs on*: this machine's brain, one model from a provider, or an agent like Claude Code. A linked
Pi's questions can run on a local model while your own chats stay on Claude Code. Network →
Teams and Zeros has the same choice for every link, including the ones that belong to the machine.

![A linked team's card: who may ask whom, and the brain its work runs on here](screenshots/team-link-runs-on.png)

Their lead works your task with its team and nothing else: on Claude Code every one of its own
tools is off for that run, it can't read that machine's files or run its shell for you, and the
task is marked as coming from outside, so anything that needs a person goes to the owner's
screen there or is refused. The task and its answer are kept there as a chat titled
`↔ <your team>: …`.

On the side doing the work, their question arrives in the Office on paper at the desk of the
agent it's for, with its words in a balloon, and the answer goes back out. In Chat it's under
**From other machines**, opening with which team it came from and who asked.

![The hub's Office as a linked team's question arrives at the lead's desk](screenshots/office-team-ask.png)

![A linked team's thread in Chat: who asked, from which team, and the route to your agent](screenshots/chat-from-team.png)

You can watch it happen. In Chat the hand-over and the answer appear under your message, in the
Office a paper leaves the lead's desk for the other team and the answer comes back on paper, and
on Telegram the exchange is in the comic strip after the reply. Every step is in the ledger on
both machines, and in the trace (`⤓ JSON`).

### Files go with the task, and what they make comes back

A hand-over to another team can carry files, and the files the other side makes for it come
back. Say your lead asks `analyst@office` to build a deck from `data.csv`:

1. **Sending is its own yes.** Asking office and sending it your files are two things you agree
   to. The send is asked like any other step, and the card names the team and every file. Allow
   it once, for this chat, for an hour, or always for that team. After your agent has read a web
   page or a mail in that turn, a person always decides it.
2. **The file lands on office** in `from-home/` in its workspace, and the analyst's task says
   where.
3. **The analyst makes the deck** in `for-home/`. A linked team's task is untrusted there, so
   writing normally waits for a person; this one folder is open for that team's work.
4. **The deck comes back** into `from-office/` in your workspace, and your lead's answer names
   it there, with a chip to open it.

![The card for sending a file to another team](screenshots/link-files-approve.png)

![The deck came back, and the older file stayed where it was](screenshots/link-files-back.png)

Only what was made for the task comes back. If the answer names a file that was already there
before (an old plan, a key, anything), it stays on that machine, and the answer says so. A hand-over
can't be used to fetch whatever the other machine has.

**The other side decides whether files go back.** It's on for a link as soon as you let their
agents ask one of yours, and it's one switch on the link's card: *Send back the files my agents
make for their tasks*. Switched off, their team gets words only, and your agents can't write in
`for-<team>/` either.

![The switch on the link's card](screenshots/link-files-switch.png)

From a terminal:

```sh
bento link files office          # whether files go back to office
bento link files office off      # words only
bento link                       # every link, with its files setting
```

What can go: files in your workspace or a folder you share with your agents, up to 8 files and
2.5 MB at a time, never a hidden file. What arrives is the other team's bytes, saved under plain
names in `from-<team>/`, never as something that runs. Each send and receive is a `link.files` row
on that machine, and each decision is a `file.send` row.

### A mission with an agent on a linked team

A mission's roster can name an agent on another team: `analyst@office`. In the Missions
editor, type their agent's name next to the link (**Who?** asks them live which agents you
may ask) and **Add**. From anywhere else, the roster entry is just that string. A mission on
a schedule is still a mission, so this is how "every Monday at 9, have the office analyst
file the report" is built.

![The Missions editor: analyst@home on the roster as a linked-team member, and the row to add another](screenshots/mission-linked-roster.png)

- **Saved only when the link exists here.** Otherwise the save says there is no linked team
  of that name.
- **The consent screen says what it means.** The mission grants itself `agent.invoke` on
  `analyst@office`, with the sentence "sends tasks, and the handles passed with them, to
  analyst on the linked team 'office'; what it does there is office's decision, and its
  answers are untrusted here". It gets **no envelope here**: that agent runs on their
  machine, under their gate.
- **The task crosses as a question.** It goes as a question from `<mission>-master` with up
  to 600 characters of each handle passed along, 2,000 in all. It is answered by their agent
  with their tools. Anything it would *change* there needs their person or their standing
  permission (above). Their cell for your team still has to allow that agent at all.
- **The answer lands on the board untrusted.** The handle is marked tainted, so anything the
  mission builds from it is held to the care of content from outside.

### The other side keeps its own record, and can stop it

Putting `analyst@office` on your roster is *your* decision, and it lives in *your* grants. But
office's analyst does the work, so office keeps its own record too. That record is what lets
office's person see it, audit it and stop it without asking you.

- **Told when it changes.** Saving, enabling, disabling or deleting the mission tells every
  linked team it names (a `mission` request over the link, or in-process for an account). A
  team it no longer names is told as well, so it can forget it. If they cannot be reached,
  it is recorded on the mission's **first question** instead. Nothing that uses their agents
  goes unrecorded there.
- **What they hold.** One grants row per agent, on their side: `team:<you>/<mission>-master`,
  action `team.mission`, resource `agent:subagent/analyst`. The note says what it is for and
  when it runs ("home's mission 'weekly-report' (every Monday at 09:00) sends tasks to
  analyst"). It appears in their Permissions app and in Settings → the link → **Their missions
  that use your agents**, with how many times it has asked and when it last did. Both numbers
  are read from their ledger, which already has an `agent.message` row for every question.
  `bento link missions home` shows the same.
![Office's Settings → the link to home → Their missions that use your agents: vendor-digest stopped by you, weekly-report on, each with its schedule, what it is for and how often it asked](screenshots/team-their-missions.png)

![The same list on a 390px phone: each mission stacked, with Stop or Allow again at the tap floor](screenshots/team-their-missions-phone.png)

- **Stop.** Their **Stop** (`bento link stop home weekly-report`) writes a deny row
  (`agent.message` on `agent:subagent/*` for that mission's principal). Deny wins at the gate,
  so its next question is refused before any agent runs. Your run is told so in words: "this
  team stopped your mission 'weekly-report' from asking its agents". **Allow again**
  (`bento link resume …`) removes the row. Re-saving your mission never undoes a stop, and your
  editor says it is stopped when you save.
- **Audited on both sides.** Theirs: `link.mission` (announced, first question, deleted), and
  `grant.write` / `grant.revoke` for the record and for a stop. Yours: `link.mission` for each
  announcement, delivered or not. Each question is the usual `agent.message` row on theirs.
- **The record grants nothing.** `team.mission` is not an action anything is allowed *by*.
  Unticking the analyst in the link's cell still stops every mission at once, record or not.
  Only agents the cell allows are recorded at all, and your editor is told which it has not
  (**office has not let your team ask writer**). There are at most 50 records per link.
- **The honest limit.** The mission's *name* is your machine's claim. The link proves which
  machine asked, not which of its missions. A machine that wanted to dodge a stop could ask
  under another name. Stopping one mission is for a partner you trust to be honest; unticking
  the agent, or ending the link, is what stops a machine. Ending the link revokes the records
  with everything else.

### Lending an agent: the guest pass

Sometimes you want a friend's team to have your security auditor for one meeting, not a
standing link. A **guest pass** lends one of your specialists for a few minutes (1 to 60,
10 by default).

In Settings → Network & Teams → Linked teams, open **Lend an agent for a few
minutes**, pick the agent and how long, and press **Make a pass**. It is an invite like any
other: share the code privately; it works once, within ten minutes. Lending to another
machine needs "Let other machines ask to link" on. From a terminal:

```
bento link pass auditor            # to another machine
bento link pass auditor account --minutes 15 --user you
```

![Settings lending the auditor for 10 minutes, with the one-time code to share](screenshots/guest-lend.png)

Once it is redeemed:

- **Your agent answers in words only.** On your machine it runs with no tools at all, so a
  guest never reaches your files, keys, memory or shell. It answers from its own soul and
  knowledge, under your gate, and every answer arrives on their side marked as another
  team's words.
- **Only that agent, only for that long.** The pass writes one cell, for that agent, that
  expires with the pass. Asking anyone else on your team is refused, and each side refuses
  on its own clock once the time is up. Within 30 seconds of the end, the link and its cell
  are gone on both sides, with a `link.revoke` line in each ledger.
- **It is not a link to edit.** The matrix boxes are hidden on a pass, and
  `bento link allow` refuses one. Remove it and link properly to change who may ask whom.

On your friend's side the agent is `auditor@yourteam` for those minutes. **Bring into a
huddle** starts a huddle with one of their agents and yours, and the guest takes its turns
from your machine:

![A huddle where the guest auditor@bob talks with the local researcher](screenshots/guest-huddle.png)

A guest's words reach the other agents' prompts, so while a guest is in the room every
local turn is treated like content from outside: a risky step needs a person. A guest
gives advice and nothing more.

The guest wears its own face, which travels with the pass, and stands in their World for as
long as the pass lasts, with a card saying whose it is and how long is left:

![The guest auditor standing in the World, its card showing the time left](screenshots/guest-world.png)

### Security: what was checked, and the ceilings

Linked teams and Team Chat were reviewed as an attacker would read them: a hostile linked
machine, a stranger on the network, and another account on the same machine. Every finding
below was fixed and has a test in `tests/test_team_security.py`, most against real TLS
listeners.

**Who they are.** Between machines: mutual TLS, pinned to one certificate that chains to one
CA exchanged at linking; the six digits catch a machine in the middle at that first
contact. Between accounts: the signed cookie, and only the person asked can approve.

**What a link reveals.** Nothing until you allow it: not your agents' names, not their
providers. A refusal is worded the same whether an agent exists or not.

**What crosses as text.** Everything another team writes (a message, a name, a question, an
answer, a refusal) is cleaned where it arrives. Control codes, terminal escape sequences and
bidi overrides are removed, so it cannot retitle your terminal, write your clipboard, or make
a line display as something it is not. Pages escape HTML, and the chat TUI prints markup as
text (a `[link=…]` from someone else is not a link). Answers and refusals from another team
are marked untrusted for your agents. Nothing a person writes in Team Chat reaches any agent.

**Who a request reaches.** The person it names, or the admins (see above). A conversation
belongs to one link: removing "office" and later linking a different machine called
"office" does not show the old thread as if it were with the new one.

**The ceilings:**

| What | Ceiling | Why |
|---|---|---|
| Wrong pairing codes from one address | 10 per 10 min | guessing |
| Link requests from one address | 5 per 10 min, one card per machine, 8 waiting at most | each one puts a card on a screen |
| Calls from one linked machine, of every kind | 240 a minute | hello, roster and pulls never reach the permission gate's own ceiling |
| Connections the listener handles at once | 64; a connection must say what it wants within 10 s | a pile of half-open connections is what a flood builds |
| Link attempts one person makes (Ask, Join) | 10 per 10 min | asking makes this machine dial an address someone typed; unbounded, that is a way to probe a network |
| Messages from one link | 30 a minute, 4,000 characters each | a runaway sender |
| Unread messages from one link | 500, then the sender is told to wait | messages are yours and never pruned, so only a reader can make room |
| A question from another team | 2,000 characters; an answer 6,000 | cost on the answering side, flooding on the asking side |

**What is not claimed.** The listener is TLS on an open port, so a determined flood can still
cost handshakes. The ceilings bound what each connection can do, not how many arrive at the
network card. On a machine with accounts, an admin can read every account's files, as
`docs/users.md` says. The name a linked machine gives its person is what that machine says;
the link's own name, which you chose, is what is verified.

## Where it lives

| | |
|---|---|
| Which brain an agent answers on | `fabric.agent_brain` — one answer for the run, the badge, Settings and the CLI |
| Pinning a model | `fabric.set_agent_model` — `PUT /api/subagents/{name}/brain`, `set_agent_brain`, `bento team set` |
| The switch | `team.own_brains` in config (a machine setting: it decides spend) |
| Hand-overs at once | `agent.PARALLEL_TOOLS` (the loop gathers them), `mcpbridge.mcp_tools` (`readOnlyHint` for a CLI), `agent.HAND_OUT_AT_ONCE` (what every lead is told), `Agent.can_park` (one at a time) |
| A huddle | `ControlPlane.huddle` — the `huddle` tool, a `@a @b …` chat message, `agent_say` events |
| Free talk | `ControlPlane.start_free_talk` / `run_free_talk` / `stop_free_talk`, `fabric.free_talk_next` (the floor), `FREE_TALK_*` (the ceilings) — `/api/team/freetalk*`, `24f-freetalk.js`, `bento team freetalk` |
| Every time they talked | `fabric.talk_log` (read from the runs) — `GET /api/team/talklog`, `bento team log` |
| A voice per agent | `agentVoice` / `speakAs` / `voiceAgentLine` in `08-wallpaper-jarvis-voice.js` |
| A message | `ask_agent` → `agent.message` (the gate) → `ControlPlane.message` (loops, hops, budget, taint) — `agent_msg` events |
| The matrix | `fabric.matrix` / `fabric.set_cell` (grant rows) — `GET/PUT /api/team/matrix`, `bento team matrix/allow/block/ask` |
| The mode | `team.talk` = `matrix` \| `swarm` \| `off` — `policy.team_talk`; a company's own `talk` — `fabric.talk_mode_of`, `policy.PDP._talk_here`; Settings → Companies, `bento team talk`, `bento company talk` |
| The limits | `team.limits` — `fabric.LIMITS` / `team_limits` / `set_limits`, `GET /api/team/limits`, `bento team limits` |
| In a mission | `permissions.talk` — `flows.declared_grants` writes the roster's pairs; the gate counts only that mission's rows |
| People on linked teams | `agentos/teamchat.py` (message shape, delivery, the mute and the ceiling) — the `team_messages` table; `/api/team/chat*`, Team Chat (`24c-teamchat.js`), `bento link say/chat` |
| Standing permissions | `policy.STANDING_ACTIONS` / `STANDING_TOOLS` / `standing_refusal` / `PDP._standing` (at the taint ceiling) / `_standing_offer` (the card) — `fabric.standing` / `add_standing`; `/api/team/links/{label}/standing`, `bento link let/standing/unlet` |
| A linked agent on a mission | `flows.validate` / `declared_grants` (`agent@link`), `ControlPlane._master_tools.delegate_linked` |
| The other side's record of it | `ControlPlane.announce_mission` (on save/enable/delete, `server._announce_linked`, the `create_flow`/`enable_flow` tools) → op `mission` → `fabric.record_mission`; first question → the same; `fabric.linked_missions` / `stop_mission`; `/api/team/links/{label}/missions*`, `bento link missions/stop/resume` |
| Linked teams | `agentos/teamlink.py` (PKI, requests and the six digits, identity, invites, the mTLS listener, `call`) — `fabric.link_access` / `set_link_access`, `ControlPlane.answer_linked`; `/api/team/links*`, `bento link` |
| Tests | `tests/test_team.py`, `tests/test_freetalk.py`, `tests/test_agent_messages.py`, `tests/test_teamlink.py`, `tests/test_teamlink_request.py`, `tests/test_teamchat.py`, `tests/test_team_security.py`, `tests/test_team_standing.py`, `tests/test_team_missions.py` |
