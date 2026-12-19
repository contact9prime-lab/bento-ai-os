# Missions — what this machine does for you every day

A mission is a standing job you give the machine once: *write my standup every
morning*, *watch my competitors' pricing pages*, *draft the client report every
Friday*. It runs without you, inside exactly the permissions it printed when you
set it up, and the Missions app shows what it did.

Under the hood **a mission is a flow** (see `docs/design/flows.md`). The Missions
catalogue (`agentos/jobs.py`) is a list of recipes; a recipe plus two or three
answers becomes a flow definition and goes through the same save, the same
permission gate and the same scheduler as a flow you wrote by hand. There is no
mission engine, and there is nothing a mission can do that a flow cannot.

![The Missions app for a coder: the value line, one installed mission with its
last outcome, the persona chips, and the coder's five missions first](design/ux-review/after/missions-coder.jpg)

## Who is asking

The first question on every mission surface is who you are:

| Persona | Missions written for it |
|---|---|
| **Founder** | Triage my inbox · Brief me before today's meetings · Tell me who I owe a reply to · Watch my competitors · Tell me when someone is in the news · Draft my investor update · Brief me every morning |
| **Coder** | Triage my inbox · Write my standup · Review what I pushed today · Keep my tests green · Tell me when a dependency ships |
| **Consultant** | Triage my inbox · Brief me before today's meetings · Tell me who I owe a reply to · Keep up with a client's folder · Draft the weekly client report · Tell me when someone is in the news |
| **Just me** | Triage my inbox · Show me the week ahead · Watch a folder · Tell me when a page changes · Tell me what I worked on this week |

The persona is a **filter over one catalogue, never a subset**: yours come first,
then everybody's, then the rest. A consultant who also writes code can reach the
coder's missions. The choice is saved per person (`persona` is a user key) and
also decides the three suggestion chips on the home scene.

## What a mission may do

Every mission is honest about its reach, and prints it before it exists:

- **A folder mission reads that folder and nothing above it.** `Write my
  standup` on `~/code` is granted `fs.read` on `~/code/*`. The coder missions
  never get `fs.write`: they run git and the tests, and they report — they do
  not commit, push or edit.
- **A web mission reaches exactly the addresses it was given.** `Watch my
  competitors` with three pages is granted those three URLs. `Tell me when
  someone is in the news` is granted the news feed and nothing else. Only
  `Brief me every morning` is granted the open web, and the card says so.
- **A mission that remembers runs with a memory it may write.** The first
  page-watch recipe granted `remember` under a read-only memory scope, so every
  write was refused and "compare with last time" compared against nothing.
  `tests/test_jobs.py` now checks that a recipe's specialists can actually call
  the tools the flow grants them.

![The consent block: runs every day at 09:00, reads /home/user/* and nothing else,
delivers to Reports, 11 permissions](design/ux-review/after/missions-consent.jpg)

## What it did

The app is a value surface, not a schedule. For each mission: the last run's
status and when, the first sentence of what it said, this week's runs and
tokens, and how many permissions it holds. The header sums the rows. Tokens are
counted here; what they cost is priced per model in Usage, so there is one
number for that and it is there.

A failed run says so in the row, in the words the run recorded — `error ·
ConnectError` — not softened.

### One list of every mission

The Missions tab has two views. **Your missions** lists every mission on the machine: the ones
you took from the catalogue, each company's department desks, the one that comes with Bento and
any you wrote yourself, then your agent on a schedule. They are grouped by the
company they belong to, the open company first. Flows have a tab of their own, **Flows**: fixed
steps that run the same way every time, which a mission can play (see [recordings](recordings.md)).
Each flow says which missions play it, and their names open those missions. **Open** shows a mission in the Mission Studio
(below), and **Edit** opens it in the editor.

**＋ New mission** opens the other view: describe your own first, then the ready-made ones for
who you are. **← Your missions** goes back, and so does a mission you've just made. With no
missions yet, the tab opens on New mission.

![The Missions tab: Acme's Sales desk under Acme, then the missions in no company](screenshots/missions-list-desk.png)

![Edit on the Sales desk opens the mission editor with its name, what it is for and who may work on it](screenshots/missions-edit-desk.png)

![New mission: Describe your own at the top, then the ready-made missions by who you are](screenshots/missions-new-desk.png)

![The Flows tab: Check prices, two steps, played by morning-picks](screenshots/flows-tab-desk.png)

On a phone the rows stack and the buttons sit under each one.

![The Missions tab on a phone, grouped by company](screenshots/missions-list-phone.png)

<img src="screenshots/missions-new-phone.png" alt="New mission on a phone: Describe your own, then the ready-made missions" width="300">

### The Mission Studio: everything inside a mission

**Open** on a mission opens it the way App Studio opens an app. Your missions are down the side.
In the middle, a few sentences say what the whole mission does: when it starts, who its
orchestrator hands work to, how many permissions it may use, and where its result goes. Under
that are three tabs:

- **What it does** draws the mission part by part, in the order it happens: when it starts, what
  it is told, the orchestrator (with its limits), each agent on its team (with its brain and how
  many permissions it holds), what it uses itself, and where it delivers.
- **Executor** lists every permission, grouped by who holds it (the orchestrator, then each
  agent), with what it was used for and a switch. More under the next heading.
- **Runs** lists every run, newest first, with what started it and what it said.

Tap any part and the panel on the right shows it: an agent's permissions on this mission with
their switches, the whole brief, a run's answer and its JSON. With nothing picked, the panel shows
the last run step by step: who handed what to whom, the tools each used, what you were asked, and
how it finished. Turn off, Run now, Edit and ⌖ X-ray are at the top. On a phone the parts stack in
one column, your missions are a row you swipe, and a tapped part brings its panel into view.
`bento job show NAME` prints the same sentences and steps in a terminal.

![The Mission Studio: missions down the side, what the mission does in a few sentences, its flow part by part, and the last run on the right](screenshots/mission-details-desk.png)

![The watcher tapped: its brain, its tools and each permission it holds on this mission, with what it used](screenshots/mission-studio-agent-desk.png)

![The Runs tab with one run picked: started by hand, what it said, and a download of what it did](screenshots/mission-last-run-desk.png)

<img src="screenshots/mission-details-phone.png" alt="The Mission Studio on a phone: missions as a row, then the summary and the flow in one column" width="300">

The tabs each say what they are. **Run** is your missions. **History** is every run that
happened on its own. **Build** shows the parts inside each mission (the code calls each
mission's definition a flow). **Schedule** is plain prompts on a timer. **Routines** are
shortcuts on this desktop, a named list of actions you run with one click or a hot corner;
nothing there runs on its own.

![Missions → Routines, with the line that says what routines are](screenshots/missions-routines-desk.png)

### One run, start to finish

Open a run and the Run Inspector tells it as a story. At the top you see when it
started, what started it (its schedule, you, a webhook, another mission), how long it
has been going or how long it took, and whether it is running, finished, failed or
waiting for you. The dots under that are the runs before this one. Tap one to replay it.

Below that is what happened, in order, with each agent's face: who was handed which
task, which tools they used, what they asked each other and what came back, and any
step that is waiting for your approval (with a Review button that brings the card to
you). Questions between agents are saved with the run, so a replay shows them too.
The graph, the results and the raw log are in the column beside it, for when you
want to dig in.

![The Run Inspector: a morning brief started on its schedule, the researcher handed a task, its tool calls, the researcher asking the validator a question and the answer, and the whole run's time, agents and tokens at the top](screenshots/run-inspector.png)

### History: every run, schedules included

**History** is the second tab. It lists everything that ran on its own, newest first:
missions, and prompts you scheduled in the Schedule tab. Each run says what started it
("on its schedule, daily at 08:00", "started by you", "started by a webhook"), whether it
worked, how long it took and the first lines of what it said. **Open run** replays a
mission in the Run Inspector. **Open in Chat** opens the conversation a scheduled prompt
produced. The chips narrow it to runs on a schedule, scheduled prompts, or failures.

![Missions → History: a skipped mission, a mission started by its schedule, a scheduled prompt with its chat, and two runs started by hand](screenshots/missions-history.png)

Each row in the Schedule tab now says how its last run went, how many times it ran this
week, and what it said. **Runs** opens History on just that schedule, and a mission's
**Runs** button on the Run tab does the same for the mission. A mission that a schedule
could not start, because it was switched off or deleted, shows as **skipped** with the
reason, so a schedule that quietly did nothing still leaves a line.

![The Schedule tab: each schedule with its last run, its runs this week, and a Runs button](screenshots/missions-schedule-runs.png)

A run still marked running hours after it started shows as **stopped**: the machine was
probably restarted under it.

On a phone the same list reads top to bottom, and the tabs scroll sideways.

![Missions → History on a phone](screenshots/missions-history-phone.png)

## Can it run here?

A mission's consent block is a promise about every step, so a mission only runs
where every step passes the permission gate. Two ways do:

- **The built-in loop on a provider model** (Ollama, Anthropic, OpenAI…), which
  is what the gate was written for.
- **Claude Code through the run bridge.** When your brain is Claude Code, the
  mission's master and specialists run on it — started with its own tools
  switched off and exactly one MCP server allowed: this OS's tools, bound to
  that one run. Every call Claude Code makes is one of ours, checked against the
  mission's permissions and written to the ledger; the model is Claude Code's,
  the hands are this OS's. Nothing to configure: the Missions app says
  "Missions run on Claude Code" when it applies.

An executor that cannot take this OS's tools over MCP (Gemini CLI, Codex, Hermes and
OpenClaw today) can answer chats but not run a mission, and the Missions app, the wizard and
`bento job list` say so before the Run button, with the fix.

## Describe your own

![Missions → Run: "Watch my Downloads folder" typed into Describe your own, and the
drafted mission below it — off until you turn it on, starting when ~/Downloads changes,
with the five things it would be allowed to do in plain words and Turn it on / Open in
Build](screenshots/missions-describe-your-own.png)

The Run tab has a box for a mission no recipe covers. Say what it should do in a
sentence and press **Draft it**. The machine's brain designs it (Claude Code, Gemini CLI,
Codex or a provider model — whichever answers your chats), and the draft lands in your
list **switched off**. The card says:

- what it will do, in its own words;
- when it starts (*when ~/Downloads changes*, *every day at 08:00*) and who is on the team;
- everything turning it on would allow, in plain words: *researcher may read
  ~/Downloads*, *it may hand work to researcher*.

**Turn it on** grants exactly that list. **Open in Build** takes you to the editor to
change it first. ✕ throws the card away; the draft stays in Build, off, until you delete
it. Nothing is granted until you turn it on, so drafting a mission is safe to try.

The same happens when you ask for standing work in chat. "Watch my Downloads folder" makes
a mission, even when your brain is Claude Code. Claude Code is told to use `create_flow` and
never to set it up itself as a cron job or launchd agent, which this OS could not see or
stop. Gemini CLI and Codex cannot create one from a chat, so they say so and send you to
**Describe your own**.

## Schedules

Daily at a time, weekly on a day at a time, every N minutes, or when a folder
changes. `weekly` is new with this catalogue and is a flow trigger like any
other: `{"kind":"cron","config":{"type":"weekly","day":"friday","at":"16:00"}}`.

A plain schedule is the small case: *every 10 minutes, check the prices*. Ask for one in Chat,
whichever brain answers (on Claude Code, Gemini CLI or Codex it goes through the same door as a
hand-over), and it lands in **Missions → Schedule** after you approve it, with **Open in
Missions** in the chat. A schedule that keeps one of your apps up to date belongs to that app: its
row says *for Volume Compression Tracker* with **Open app**, App Studio lists it under the app's
**Schedules** tab, and each run can save into the app's data. See
[Building Apps](building-apps.md#keep-it-up-to-date-on-a-schedule).

![Missions → Schedule with a schedule set up for an app, and its Open app button](screenshots/missions-schedule-app.png)

**What a schedule can reach when it runs.** On the built-in brain a run has your tools, each step
through the gate. On Claude Code, Gemini CLI or Codex a run gets a small door: it can send to your
own Telegram or WhatsApp, notify you, save a report, file a Brief item, read what you told the
machine, and use the services you connected (like INDmoney). It can't hand work to your team: a
mission does that. Nobody is there to say yes, so a step that would ask you is refused, and the
run says so. Mark a service's lookups as **Only reads** in MCP Servers, or say **Always** on its
approval card, and a schedule can use them.

## When a device does something

A mission can also start because of a device: a cold room going above -15 °C for two minutes, a dock
door opening, a Pi that stops answering. The trigger is **device**, and its mission is told the
reading that started it. Nothing is polled for it: the hub hears each change as it happens, from its
own ESP32 nodes and from every Pi it set up. See
[A mission that starts on its own](network.md#a-mission-that-starts-on-its-own).

## From a terminal

The same catalogue, the same install, no wizard — which is where a standing
mission earns its keep:

```
bento job persona coder                      # open on a coder's missions from now on
bento job recipes                            # the catalogue, yours first
bento job add standup --folder ~/code --at 09:00
bento job add competitor-watch --urls 'https://acme.com/pricing,https://acme.com/changelog'
bento job add client-report --client Acme --folder ~/Clients/Acme --day friday --at 15:00
bento job list                               # what runs, what it last said, what it holds
bento job show standup-code                  # one mission taken apart, its last run step by step
bento job run standup-code                   # now, while you watch
bento job history                            # every run, schedules included
bento job history standup-code               # the runs of one mission
bento job history --task 66c6d87145a9        # the runs of one schedule
bento job schedules                          # every schedule, and the app each one is for
bento job schedules "Volume Compression Tracker"   # one app's
```

## Missions on a website you're signed in to

Run my social account, Fetch from a portal and Watch a page behind a sign-in work in the shared
browser, signed in as you. The consent screen names each site, whether it's signed in yet, and
whether posting asks you first (the default) or happens on its own. A sign-in page or a code met
while you're away goes to your phone. The whole story is in [Websites you're signed in to](sites.md).

![The mission's consent: what it may do on the site, that it isn't signed in yet, and the site's warning](screenshots/missions-site-consent.png)

## A mission with a database of its own

A mission can keep tables of its own between runs, so each run carries on from what the last one
left: what it already published, which items it has seen, how each one did. That is what lets a
daily mission work like a loop instead of starting from nothing every morning.

- **You declare the tables** in the mission. In Missions → Build, open the mission and fill
  **Tables it keeps between runs**, one table a line: `songs: day date, title text, plays integer`.
  Types are text, integer, real, boolean, date and json. Every table has an `id` already. A wrong
  name or type is refused before anything is saved. "Describe your own" adds tables when the
  mission you describe has to remember things.
- **It is the mission's own file**, apart from Bento's database and every other mission's, and it
  is encrypted and backed up like the rest. It holds rows only: no agent can add a table, read
  another mission's, or reach anything of Bento's through it.
- **Its agents read and write it** with two tools they get only inside that mission. They are told
  the tables, and to read what earlier runs left before deciding and to record what this run did.
  Every read and write is in the ledger.
- A new table or column you add later appears the next time the mission runs. Nothing is dropped
  by a save. Deleting the mission deletes its database.

From a terminal: `bento flow add NAME --agents … --table "songs: day date, title text"` makes one,
and `bento flow db NAME` shows its tables and how many rows each holds. It never prints the rows.

![The mission editor with Tables it keeps between runs filled in: entries with a day, a note and a number](screenshots/mission-db-editor-desk.png)

<img src="screenshots/mission-db-editor-phone.png" alt="The same tables box in the mission editor on a 390px phone, under the files it may read and write" width="300">

## Its executor: what a mission may use, and what it used

The **Executor** tab in the Mission Studio is laid out as an app's and an agent's are: each
permission in words with a switch, grouped by who holds it, and what the ledger says it was used for in the last 30 days
("used 3 times, last 2h ago", or "not used yet"). A step it was refused that no permission covers
is listed under it, so you can see what it tried. Turning a permission off is a ledger row, and the
mission asks you the next time it needs it.

Under the list, **Add to it** holds what a mission uses beyond its agents' own tools:

- **Sites it works on**, in your signed-in browser (sign in once in Settings → Accounts →
  Websites). Each site reads only, acts and asks before posting (the default), or acts and posts on
  its own.
- **Recordings it may replay**, picked from the ones you kept. The consent is for its steps as
  they are when you add it; change the recording and the mission asks you to add it again.
- **Tools it uses itself**, like `run_python` or `notify`, or `mcp:server` for every tool of a
  connected server.
- **Missions and departments it may start**: another of your missions, or a department of a
  company through its desk. Each one runs as its own mission (a department's head leads it, its
  bosses sign it off and the auditor checks it) and its answer comes back to the mission that
  started it. Its History row says which mission started it.
- **Runs a day at most**: 0 is no limit. A run past it is skipped and says why.

A mission can only start what is on that list; anything else is refused at the gate. A chain that
would come back to a mission already running (A starts B, B starts A) is refused, and missions
start each other four deep at most. Starting something when another mission *finishes* is a
different thing: that's a "when a mission finishes" start, under [Schedules](#schedules).

From a terminal: `bento flow add weekly-plan --agents analyst --may-start sales-desk`.

![Add to it in the Executor tab, with the Sales department on the list of what this mission may start](screenshots/mission-calls-add-desk.png)

![After a run: the summary says it may start the Sales department, and the last run shows the start and the leads that came back](screenshots/mission-calls-run-desk.png)

![The Sales desk's Runs tab: its run says it was started by the weekly-plan mission](screenshots/mission-calls-desk-runs-desk.png)

<img src="screenshots/mission-calls-add-phone.png" alt="The same list on a 390px phone, with the Sales department added and every control a full fingertip tall" width="300">

Every name in the Executor is a door: an agent's name opens its editor, an app's opens the app,
a flow's opens it in the Flows tab with its steps, and a mission's opens that mission.

A mission that is switched off holds none of its permissions. **Run now** on one asks first:
turn it on and run, or run it as it is. Run as it is, a step that needs a permission waits for you
or is refused, and the refusal says the mission is switched off.

![The Executor with @analyst, Stock Picks and Check prices as links](screenshots/mission-executor-links-desk.png)

![Run now on a switched-off mission: turn it on and run, run it as it is, or cancel](screenshots/mission-run-switched-off-desk.png)

The Edit form stays short: what the mission is for, who works on it, what starts it and where the
answer goes.

![The Executor tab after a run: the orchestrator's permission and the watcher's, each with Turn off and what it used, and the step it was refused below](screenshots/mission-executor-used-desk.png)

![One of the watcher's permissions turned off: it is struck through, and the summary at the top says one is turned off](screenshots/mission-studio-switched-desk.png)

![Add to it, open, with suno.com added as a site it acts on and asks before posting](screenshots/mission-executor-add-desk.png)

<img src="screenshots/mission-executor-phone.png" alt="An agent of the mission on a 390px phone: its tools and each permission with its switch" width="300">

## Missions that replay something you recorded

A task you did once in the Web window can be kept as a [recording](recordings.md) and replayed by
a mission every day: *Run one of my recordings on a schedule*, or **Schedule…** on the recording
itself. The replay takes a second or two and no model is called for its steps. The mission's
agent then reads the page it ended on and does what you asked with it. The consent is for the
recording's steps as they were when you set the mission up.

## Missions that read your mail and calendar

Four missions need an account (`docs/accounts.md`): triage my inbox, brief me
before today's meetings, show me the week ahead, tell me who I owe a reply to.
Until the account is set up and its sign-in has succeeded, the card is greyed
with the sentence that would fix it and the save refuses — a mission that can
never run must not look armed. A mission that would only *use* an account
(meeting prep with mail) runs without it and says so in its own instructions.

## Build: the editor behind every mission

A mission is a flow with a recipe behind it, and the *Build* tab of the Missions app
is the editor for flows: the flows themselves, the specialist agents on their rosters,
and every run. It is where a mission a recipe made is changed, and where a flow is
written from scratch — by hand, or drafted from a sentence. Drafting works on whatever
brain the machine runs on, including Claude Code, Gemini CLI and Codex. A draft names the tools
and agents it would use and, when the request's own words match a first-party MCP
server in the catalogue, offers it as a part with a Connect button. Offered, never
granted: the draft's permissions never gain a server you did not add yourself.

A roster can also name an agent on a **linked team**, such as `analyst@office`. That is
another machine or another account you have linked with. Its task crosses the link as a
question and is done there, under that team's permissions. The answer lands on the board
marked untrusted. A scheduled mission can therefore hand part of its work to another
machine every Monday. For that agent to *change* something there (write the report into a
shared folder), its person approves each time or gives your team a standing permission.
See [team.md](team.md#a-mission-with-an-agent-on-a-linked-team).

## How a mission delivers

Not as a message. Every recipe ends with the same instruction: put each
finding into the person's **Brief** with `brief_item` — something that needs
you, a decision with its choices, an FYI, or a thing done for you — then save
the long form as a report. The Brief is one living page a day with hands on
every item, and a decision made there comes back to the agent as its next
turn. It is its own guide: [brief.md](brief.md).

## What is deliberately not here

No mission sends mail. `mail_send` exists as a tool for the person's own agent,
always asks, and is never granted by a recipe: a drafted reply is a draft on
the Brief item, and *Send draft…* sends it as you, through the gate that asks.

## Missions on Codex CLI

With Codex CLI as your brain, missions run on Codex, walled off. It starts in an empty folder, can't see your files, and its network reaches only its own model and Bento's tools. Everything it does goes through Bento's tools, so every step passes the mission's permissions and is in the ledger. This needs bubblewrap (Linux). On a machine that can't wall it off, the Missions tab says why and which model runs your missions instead.

The Missions tab on a Codex machine says where missions run.

![The Missions tab saying missions run on Codex CLI, walled off](screenshots/codex-missions-desk.png)

The same line on a phone, where the Missions tab is one column.

![The Missions tab on a phone, saying missions run on Codex CLI](screenshots/codex-missions-phone.png)

## What runs where

Open a mission and press ⌖ X-ray, or ⌖ X-ray on a flow in the Web window's Recordings. The Stage draws it from its definition: each part says where it runs, what is turned off, and how the last run went. `bento stage xray NAME` prints the same in a terminal, and your agent reads it with `mission_xray`.

A mission's X-ray: what runs where, what is off, and how its last run went.

![A mission's X-ray on the Stage](screenshots/blocks-mission-xray-desk.png)

A flow's X-ray: its steps in order, and where each runs.

![A flow's X-ray on the Stage](screenshots/blocks-flow-xray-desk.png)

A mission's executor, one switch per permission, in words.

![A mission's executor with one permission off](screenshots/blocks-mission-executor-off-desk.png)

A chat's mode, in Chat's header.

![Chat's header with the mode select set to Ask](screenshots/blocks-chat-mode-ask-desk.png)

An app that brings its own team: a company of its own, a brain for each.

![An app bringing its own team at import](screenshots/blocks-app-team-desk.png)
