# Missions — what this machine does for you every day

A mission is a standing job you give the machine once: *write my standup every
morning*, *watch my competitors' pricing pages*, *draft the client report every
Friday*. It runs without you, inside exactly the permissions it printed when you
set it up, and the Missions app shows what it did.

Under the hood **a mission is a flow** (see `docs/design/flows.md`). The Missions
catalogue (`agentos/jobs.py`) is a list of recipes; a recipe plus two or three
answers becomes a flow definition and goes through the same save, the same
permission gate and the same scheduler as a flow you wrote by hand. There is
nothing a mission can do that a flow cannot.

![The Missions app for a coder: the value line, one installed mission with its
last outcome, the persona chips, and the coder's five missions first](design/ux-review/after/missions-coder.jpg)

A mission can also be given **a goal instead of a job**. Then Bento decides each step itself, sees
what came of it, sleeps, wakes and picks the next, until it's there or you stop it. That is the next
section.

## A goal it works on by itself

Some things have no list of steps you could write down: fill a class, find ten customers, get a name
known. Say what you want to reach and Bento works on it day after day.

![A mission's page: it says it is working, on what and for how long, with each thing the agent on it did listed underneath](screenshots/mission-now-working.png)

**Start one** in any of these ways:

- Say it in chat: *"I want ten paying customers by 31 March. Work on it by yourself."* When most of the
  work is something Bento and your agents can do, it offers this without being asked. You see one card
  and say yes.
- Missions → **New mission** → *A goal to work on*.
- When a company says what it's for and nothing works on that yet, Home, Missions and the Company panel
  offer to set it up.
- On a goal you already keep in [Goals](goals.md), press **Start**. The mission is made from that goal and
  works from its plan, and [the two stay one thing](goals.md#or-let-bento-work-on-it-by-itself). Asking in
  chat for a goal you keep does the same.

**Before it starts** you read what it worked out and change anything: when it's reached, how that is
counted and where the number comes from, the date, what it asks you every time, what it may do without
asking, and its limits for a day.

![Setting one up: the goal and how it's counted on the left, what you're agreeing to on the right](screenshots/mission-goal-setup.png)

**Then it goes on by itself:**

1. **It studies first**, whatever the hour. It reads what Bento already has: the goal you keep and its
   plan, what the company is for, earlier missions, memory. Then it writes up to six questions it must
   have answered, looks some up on the web, and has your agents find the rest in your files and connected
   services. What it found, and what it couldn't, is on the page and kept as one paper. From that it makes
   its plan and asks you the one or two things only you can say.
2. It picks a step from a few, says why, and writes down what it expects **before** anything runs.
3. Your agents do it. It compares what happened with what it expected.
4. What it made is kept as a file in your workspace, under `missions/<its name>/`. **Read what it made**
   opens it, on a phone too.
5. It sleeps for as long as makes sense, and wakes to decide again. **What wakes it** says what does.

The line under the banner is that round: **Study, Think, Work, Look back, Sleep**, with the part it's at lit.

![What it studied before it acted: each question with where it looked and what it found](screenshots/mission-goal-study.png)

A market or a shop has opening hours, and the mission doesn't. It studies, plans and judges at night, and
keeps the steps that need the place open for when it is.

**Nothing leaves this computer without your yes**, unless you [allow that kind](#let-it-act-without-asking-inside-limits-you-set). An email, a post, a message to somebody, a change in
a connected service or a switch in the room is kept exactly as it was going to be sent. **Read it** shows
it in full. Your yes does that exact thing, once. A no is remembered. It's on the Brief and on your phone
too, and it is dropped after three days, because by then the world it was written for has moved.

### Its page, from the top

| | |
|---|---|
| **How it is** | In two or three words, with anything it needs from you right there. |
| **The plan** | Three to six stages, the one it's on, and what shows that stage is done. **Rethink it** has it go over everything again. |
| **What it found out** | The few facts that matter, and where each comes from. *Read all of it* is the whole paper. |
| **What it made** | The drafts, lists and files, to open. |
| **The step it's on** | Who has it and what they're doing. |
| **How the number moves** | What it expected and what happened, once there's something to compare. |
| **Look inside** | What it thinks, the research, its data, what it knows, what it ran, and its limits. |

![A mission's page: working, its plan in five stages with the first one lit, and what it found out](screenshots/mission-plan-desk.png)

### Its room

When a mission starts, its room opens on your whole screen. **Show me** on its page opens it again.

![The room of a mission in a dark room of light: its title with a bar that's half full, what it found out on lit panels, and a block of light for each of the nineteen students it has](screenshots/workroom-night.png)

**It stands in a place that suits what it's about.** Money and technology get a dark room of light, space gets the Moon,
anything at sea a deck over open water, and history, books and crafts paper by a window. The rest gets a bright studio.
**Change the scene** picks another, and *Let Bento choose* goes back. A goal's page shows the same room small, at the top.

![The same mission in a bright studio, with its plan, its drafts and nineteen wrapped parcels of forty on a white table](screenshots/workroom-studio.png)

Everything in it is real. What it found out is up on the wall with where it was read. Its questions are there first,
and each fills in as it's answered. Every stage that's done is ticked. What it wrote lies on the table.
The things you're counting stand in their rows, with a place kept for the rest. A sealed letter is
something it needs from you. When it gets there, the title says so.

It changes while you watch. Press ▶ to be walked round it, or choose a part: *It needs you*, *Found out*, *The plan*,
*Made*, *How far*. You can answer its question right there. Before the picture is ready, or on a computer that can't
draw it, the same wall is there in plain cards.

<img src="screenshots/workroom-sea.png" alt="The same room on a phone, on a deck over open water, with the parts to look at along the bottom" width="300">

![The same room in paper and wood: the title on the wall, findings pinned beside it, the plan with a stage stamped done and nineteen bowls of forty](screenshots/workroom-desk.png)

![It needs you: the question written on a card beside its sealed envelope, with an Answer it button](screenshots/workroom-letter.png)

**Draw its own picture** has your AI make one just for this mission. That takes a few minutes and more of your AI.
In a terminal, `bento mission room NAME` says what is in it, and `bento mission room NAME night` changes the scene.

### It does its homework first

1. **It looks before it asks.** Up to eight questions of its own: who did this before and how, what it takes, what it
   costs, what people search for. It searches the web and reads your files, its memory and your connected services.
2. **It asks you only what looking can't answer**, and each question says what it found that made it ask. The questions come in the
   chat you started it from, on its page and on your phone.
3. **It digs again**, up to six more questions, now that it knows what you said.
4. **It plans** the stages from what it found. If the finish looks out of reach it says why, with one to three others you can
   tap instead.

It keeps looking things up as it works, before anything it isn't sure of.

### It drives, and it gets better

- **It goes straight on** to the next step while there's something useful to do. It sleeps when it's waiting for the world: answers
  to come in, a video to be seen.
- **After every three results it steps back.** What worked, what didn't, what it still doesn't know. A better way of doing the same
  thing it takes by itself and says so under the plan, with the reason. Another direction it asks you first. It does this too after
  a quiet week, and whenever you press **Rethink it**.
- **Out of today's AI, it asks.** *Carry on today* gives it as much again, for today only. Say nothing and it goes on tomorrow.

### When it's over

It looks back at the whole of it and offers what could come next: the next finish, a longer date, something it noticed on the
way. One tap and the same mission goes on, with everything it learned, its people and its records. Or write your own, or say
it's finished. Nothing starts by itself.

![A mission that got there: what it learned, and three things it could do next, one tap each](screenshots/mission-what-next-desk.png)

### What it's doing now

The top of its page says it in a few words, and so do your phone and the terminal:

| It says | It means |
|---|---|
| **Working** | Somebody is on a step. Each thing they do is listed under it as it happens: what, on what, what came back and how long it took. |
| **Reading what you asked** | You just asked it to change something. It says back what it understood before anything changes. |
| **Studying**, **Thinking**, **Looking back** | It's finding out what it must know, choosing a step, or comparing what happened with what it expected. |
| **Waiting for your yes** | It can't go on without you. What it wants to do is right there, with the buttons. |
| **It has a question for you** | Tap an answer or write your own. It carries on with other work meanwhile, and says when. |
| **Asleep until 14:20** | Nothing is running. It says why it sleeps, what it does next and what wakes it sooner. |

![Waiting for your yes: the calculation it wants to run, with the answers in the banner](screenshots/mission-now-yes.png)

Under **Look inside** are its parts:

- **What it thinks.** Every time it looked: what it saw, what it weighed up with the reason against each one, what it chose
  and why, what it expected and what happened. What it means to do next is on top.
- **Research.** Each question it asked itself, what it found, and links to where.
- **Its data.** The records it keeps, the numbers it read, the files it made and how the number moved.
- **What it knows.** What it believes and how sure it is, what its results taught it, and what's in Bento's memory for it.
- **What it ran.** Every step with what was used and how long it took. **Show** opens each single thing it did.
- **Goal and limits.** The finish, what it may do and what it may use up.

![What it thinks: what it saw, the three things it weighed up, why it chose one and what came of it](screenshots/mission-thinks.png)

![The same on a phone: waiting for a yes, working, a question, and every step it ran](screenshots/mission-now-phone.png)

### Ask it anything

Beside all of that is a box. *"Why not 26?"*, *"What did you find out?"*, *"What are you least sure of?"* It answers from what it did,
found and thinks, and says when its record doesn't tell. Asking changes nothing; **Tell it** and **Change direction** do.

The same question works everywhere else: ask your agent in Chat, on Telegram or WhatsApp, ask from
[another AI app you connected](integrations.md), or `bento mission ask pottery "why not 26?"`.

What the mission asks **you** comes to your phone too, with its answers as buttons on Telegram and numbers on WhatsApp. So do
what it did, and its end. A question that can wait doesn't come at night, between 22:00 and 8:00. The bell on its page,
or `/mute` with its name, [stops that](goals.md#on-telegram-and-whatsapp).

**Steer it**, at any time:

| | |
|---|---|
| **Write to it** | It hears you at its next step. If somebody is working, they read it while they work. |
| **What it believes** | Press one to say it's right, not true, or better put, or **Add** something it should know. Yours wins. The results are still counted, and it tells you when they disagree. |
| **Next** | *Do it now*, *Change it* or *Not this*. What you choose is what it does. |
| **Stop this step** | Drops the step being done, and anything it had ready to send. |
| **Change direction** | Say it in your words. It says back what it understood: what stops, what starts, what comes next and what that does to the goal. Nothing changes until you say yes. |
| **Goal and limits** | Every way it has worked, with what came of it. *Go back to this* brings one back. |
| **How often it asks you** | Before every step, when it wants to change direction (how it starts), or never. What leaves this computer always asks. |

![A change of direction, said back before anything changes: what it stops, what it starts and what comes next](screenshots/mission-goal-turn.png)

**Wake it now** has it look at once, **Pause** stops it, also in the middle of a step. In chat, tell your
agent: *"tell the pottery mission to stop the ads"*.

**Limits, a day**, are yours alone; no agent can change them:

| | Starts at | |
|---|---|---|
| Looks | 24 | How often it wakes up and decides |
| Posts and messages | 2 | Each one is still asked |
| AI tokens | 2,000,000 | Then it asks whether to carry on today, or goes on tomorrow |
| Minutes between looks | 5 | |

Measured with Claude Code on a mission for a small video channel: looking into 13 questions used about 1.3 million tokens and
its first step 0.9 million, so on its first day it asked to carry on after 16 minutes. Later days have no first study in them. Raise or
lower the limit under **Goal and limits**.

### It asks before it starts

"Turn my 200 dollars into 1,000" is a finish with no word on how. Two people hearing it would set off in
different directions, so Bento settles that first, before anybody works on it:

1. It reads what your company, your goal, its memory and earlier missions already say, and looks into what can be found out. It never asks either.
2. It asks what's missing: at most three questions, or four about money, with answers to tap, and at most two more after that. For
   money it always settles how much you can lose, by when, and which account. For messages, to whom. For posts,
   from which account.
3. It waits. It uses nothing while it does.

![A mission that hasn't started: three questions with answers to tap, and a box for your own words](screenshots/mission-asks-first.png)

Answer on its page, in the chat where you started it, or in the terminal. Leave one empty and Bento chooses,
and says what it chose. A goal that is clear already starts without a question.

### You agree on how

Then it digs once more, and up to three of its people each propose a way from what was found and say what's weakest in
the others'. What comes out is one brief:

- **how** it would go about it, and the other ways it weighed
- **who does what**, and any new agent it needs with exactly the tools that agent gets
- **what isn't connected yet** that it would like
- **what it keeps**: a small table or two of its own, such as every trade and why, read before each decision
- **its rules**, when it stops, and how likely it is to work, said plainly

![The brief before a mission starts: the way, how likely it is, and what a yes adds](screenshots/mission-brief.png)

**Nothing new is made before you say yes.** Say no and it works with the people and tools it has. Want it another
way? Write to it, and it thinks again. When the brief needs nothing new, it's used at once and you can read it
under **Goal and limits**.

![The brief on a phone: how it would be done, how likely it is, and what a yes adds](screenshots/mission-brief-phone.png)

A yes to the brief never covers spending, posting or sending. Those ask as always, unless you
[allow a kind](#let-it-act-without-asking-inside-limits-you-set). It can cover calculations: on a machine with a
sandbox they run sealed, with no network and nothing but the mission's work in reach. That ends when the mission does.

### It works without asking, inside its limits

You agree on the limits once, when it starts: how often it looks, how much AI it may use, how many messages. Inside them Claude Code,
Codex, Antigravity or Bento's own agent gets on with it. Its calculations run without a question each time.

- **Where the sandbox works** this is on from the start. A calculation has no internet and can change files only in the sandbox's folder.
- **Where it can't start** (some computers have none) the start screen has a tick for it, off until you tick it, because the
  calculations then run with your own access. Code that reads as deleting, installing, going online or touching keys still asks.
- A card that does come has **Don't ask again in this mission** on it, on your phone as well.
- **Goal and limits** → *Working without asking* turns it off again. It ends when the mission does.

What leaves this computer isn't part of it. A message, a post or an order still asks, or keeps to what you allow next.

A script it means to use again is [kept as a file](files.md#scripts-your-agents-keep), and your yes to that covers it until it changes.

### Let it act without asking, inside limits you set

Asking every time is right at first. Once you've seen what it sends, you can say yes to more like it. On
anything it kept for you, press **Allow this kind…**:

- **What must stay the same** next time, such as the account, the list or the side of an order. Everything
  must, unless you tick that it may differ. A new part you haven't seen always asks.
- **What it costs**, picked from its own numbers: one of them, or two multiplied, such as a quantity and a price.
- **Your limits**: the most for one, a day and in all, and how many a day.

After that a step like it goes out by itself while it fits, and it's written down with the rest of what it
did. Anything else is kept for you as before, with the reason: *"This is 31.50, over your 30 for one."*

![Allowing one kind of order in advance: which part says what it costs, what may differ next time, and your limits](screenshots/mission-allow.png)

- Bento checks the limits itself, just before each one goes. The mission's own thinking can't raise them.
- If Bento can't read what a step costs, it asks. An order at whatever the market price is has no cost to
  read, so it asks every time.
- It holds after the mission has read web pages too, for exactly that kind and amount.
- Email, switches in the room and anything the [ethics check](security.md) wants typed always ask. A rule in
  Permissions that refuses something still refuses it.
- **Take it back** under **Goal and limits**, at any time.

![An order that would pass the day's limit: it waits, and says which limit it would pass](screenshots/mission-allow-over.png)

**A stop for money.** Once it has read a balance from a connected service, you can say where spending stops.
Bento reads that number again before each order. At your stop or under it, every money yes is taken back and
it asks you. If the balance can't be read, it asks too.

![What a mission may do by itself on a phone: the kind you allowed, how much of today is used, and the stop](screenshots/mission-allow-phone.png)

### On paper first

A mission that could spend or trade starts **on paper**. It works as it would for real, but an order is only
written down: the page says how many and nothing reaches the service. Practice numbers and real ones are
never in one line, and a practice result never counts on your goal. When it reaches the target on paper it
asks whether to use real money. You can press **Use real money** before that, and go back to paper later.

Practising shows whether the plan is followed and what it would have done. It can't show what a real market
would have paid.

### The services it may use

Tick the connected services a mission may use when you start it, or later under **Goal and limits**. That lets
its agents look things up there by themselves. It isn't a permission to change anything: that asks, or keeps
to what you allowed.

### What wakes it early

When it decides to sleep, it may also choose up to five things that should wake it sooner: a number it has
read going above or below a line, a file or a web page changing, another mission finishing, or a mail from
one address. Bento watches those itself, without using any AI, and **What wakes it** lists them. If it can't
read one, it says so once and wakes at its usual time.

**If this computer stops** it carries on where it was. A step that was cut off is not done again by itself.
If it stopped while something was being sent, it can't know whether that went, so it asks you and never
sends it twice. A stretch when the computer was off is not held against a step.

**What to know**

- One step may use about a third of the day's AI. Past that, whoever is working is told to finish with what they have.
- It works while Bento runs. A laptop that sleeps is a mission that sleeps; a [cloud standby](standby.md)
  carries on.
- The number is only as good as where it comes from. If it can't read it, it says so and shows no pace.
- How sure it is starts as a guess, and one result moves that only a little.
- Looking things up on the web needs an agent app as your brain (Claude Code, Codex or Antigravity). Without
  one it says which questions it couldn't answer.
- When a goal looks out of reach it says so, and why. It keeps going unless you tell it otherwise.
- Its team, permissions and runs are an ordinary mission's, under **Goal and limits**.

```
bento mission start "Fill my Thursday class: 40 students by the end of February"
bento mission                                # each one, and what waits for you
bento mission show pottery --why             # what it did, why, and what it expected
bento mission look pottery thinking          # or now, research, data, knows, ran
bento mission ask pottery "why did you stop the ads?"
bento mission free pottery                   # calculations without asking; ask-each puts the question back
bento mission yes 7cc52a3923                 # or no, or answer ID "ten at most"
bento mission say pottery "weekday evenings only"
bento mission redirect pottery "sell whole evenings to companies"   # it says back what it understood
bento mission next pottery "ask March's visitors" --now             # or skip
bento mission wrong pottery 2                # belief 2 isn't true; or right, reword, forget, knows "…"
bento mission back pottery 1                 # the first way it worked
bento mission confirms pottery each          # each, direction or never
bento mission limits pottery --limit looks=12 --limit sends=1
bento mission allow 7cc52a3923 --each 25 --per-day 60 --times 3 --unit '$'   # disallow takes it back
bento mission stop-at shares 1 80            # money stops when that number is 80 or less
bento mission real shares                    # real money, or paper to practise again
bento mission limits shares --service broker # a connected service it may use
bento mission pause pottery                  # resume, wake, end, delete
```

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

### Four tabs, one look

**Missions** is your missions. **Flows** is fixed steps that run the same way every time, which a
mission can play. **History** is every run that happened without you. **Shortcuts** is actions you
start yourself with one click or a hot corner. Each says so in a line under the title. The app is
built from Bento's own [components](design/guidelines.md), so it looks and works like Projects.

The Missions tab lists every mission on the machine as a card: the ones you took from the
catalogue, each company's department desks and any you wrote yourself, with how the last run went
and when the next one is. They are grouped by the company they belong to, the open company first.
Under them is **Your agent, on a schedule**: prompts it runs on a clock, with **Add one**.

**New mission** opens a page of its own: describe your own first, then the ready-made ones for who
you are. A mission you've just made opens by itself. With no missions yet, the tab opens there.

![Missions opens with how things stand beside a picture of the goal, then a card for each mission](screenshots/missions-list-desk.png)

![New mission: Describe your own at the top, then the ready-made missions by who you are](screenshots/missions-new-desk.png)

![A flow open in the Flows tab: its steps on the left, adding a step on the right, Run it and Schedule it at the top](screenshots/flows-tab-desk.png)

On a phone it's one column, and every control is a full fingertip tall.

![Missions on a phone: the picture, how things stand, then each mission as a card](screenshots/missions-list-phone.png)

<img src="screenshots/missions-new-phone.png" alt="New mission on a phone: Describe your own, then the ready-made missions" width="300">

### The Mission Studio: everything inside a mission

Tap a mission and it opens the way App Studio opens an app, with your other missions down the side
on a wide window. At the top, a few sentences say what the whole mission does: when it starts, who
its orchestrator hands work to, how many permissions it may use, and where its result goes. **Run
now**, **Turn off**, **Edit** and **X-ray** are beside them. Under that are three tabs:

- **What it does** draws the mission part by part, in the order it happens: when it starts, what
  it is told, the orchestrator, each agent on its team, what it uses itself, and where it delivers.
- **Executor** lists every permission, grouped by who holds it, with what it was used for and a
  switch. More under the next heading.
- **Runs** lists every run, newest first, with what started it and what it said.

Tap any part to read about it beside the flow: an agent's permissions on this mission with their
switches, the whole brief, a run's answer. On a phone or a narrow window it opens over the page.
With nothing picked, you see the last run step by step, and a box to run it with something of your
own to work on. A mission that starts from the web shows its private address under **Starts**, with
**Copy the address**. One the AI drafted says what it assumed until you turn it on.
`bento job show NAME` prints the same sentences and steps in a terminal.

![A mission's own page: the other missions down the side, what it does in a few sentences beside the people on it, then its flow part by part](screenshots/mission-details-desk.png)

![The watcher tapped: what it does here, and each permission it holds on this mission with its switch](screenshots/mission-studio-agent-desk.png)

![The Runs tab: each run with when it ran, how long it took and what it said, and the last run step by step beside it](screenshots/mission-last-run-desk.png)

<img src="screenshots/mission-details-phone.png" alt="The Mission Studio on a phone: the summary, its buttons, then the flow in one column" width="300">

![Missions → Shortcuts: a shortcut with its three steps, then the hot corners](screenshots/missions-routines-desk.png)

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

**History** lists everything that ran on its own, newest first: missions, and prompts you
scheduled. Each run says what started it
("on its schedule, daily at 08:00", "started by you", "started by a webhook"), whether it
worked, how long it took and the first lines of what it said. **Open run** replays a
mission in the Run Inspector. **Open in Chat** opens the conversation a scheduled prompt
produced. The chips narrow it to runs on a schedule, scheduled prompts, or failures.

![Missions → History: each run with how it went, what started it and the first lines of what it said](screenshots/missions-history.png)

Each schedule says when it runs next and how its last run went. **Runs** opens History on just that
schedule. A mission that a schedule could not start, because it was switched off or deleted, shows
as **skipped** with the reason, so a schedule that quietly did nothing still leaves a line.

![Your agent, on a schedule: a daily prompt with when it runs next, Runs, Pause and Delete, and Add one](screenshots/missions-schedule-runs.png)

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

New mission has a box for a mission no recipe covers. Say what it should do in a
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

**The next run knows the last one.** A mission that runs on a schedule starts from what it handed back the time before, so it says what
is new and does better, rather than the same again.

## Schedules

Daily at a time, weekly on a day at a time, every N minutes, or when a folder
changes. `weekly` is new with this catalogue and is a flow trigger like any
other: `{"kind":"cron","config":{"type":"weekly","day":"friday","at":"16:00"}}`.

A plain schedule is the small case: *every 10 minutes, check the prices*. Ask for one in Chat,
whichever brain answers (on Claude Code, Gemini CLI or Codex it goes through the same door as a
hand-over), and it lands in **Missions** after you approve it, with **Open in
Missions** in the chat. A schedule that keeps one of your apps up to date belongs to that app: its
row says *for Volume Compression Tracker* with **Open app**, App Studio lists it under the app's
**Schedules** tab, and each run can save into the app's data. See
[Building Apps](building-apps.md#keep-it-up-to-date-on-a-schedule).

**What a schedule can reach when it runs.** On the built-in brain a run has your tools, each step
through the gate. On Claude Code, Gemini CLI or Codex a run gets a small door: it can send to your
own Telegram or WhatsApp, notify you, save a report, file a Brief item, read what you told the
machine, and use the services you connected (like INDmoney). It can't hand work to your team: a
mission does that. Nobody is there to say yes, so a step that would ask you is refused, and the
run says so. Mark a service's lookups as **Only reads** in Store → Connectors, or say **Always** on its
approval card, and a schedule can use them.

### Asked for in a project's chat

A mission or a schedule you ask for in a project's chat belongs to that project. It runs in the
project's space, so it hears the brief, and it's on the project's page. The mission's own page says
which project and goal it's for.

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

- **You declare the tables** in the mission. In Missions, open the mission and fill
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

Beside the list, **What it uses itself** holds what a mission uses beyond its agents' own tools:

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

![The Executor tab, with the Sales department on the list of what this mission may start](screenshots/mission-calls-add-desk.png)

![After a run: the summary says it may start the Sales department, and the last run shows the start and the leads that came back](screenshots/mission-calls-run-desk.png)

![The Sales desk's Runs tab: its run says it was started by the weekly-plan mission](screenshots/mission-calls-desk-runs-desk.png)

<img src="screenshots/mission-calls-add-phone.png" alt="The same list on a 390px phone, with the Sales department added and every control a full fingertip tall" width="300">

Every name in the Executor is a door: an agent's name opens its editor, an app's opens the app,
a flow's opens it in the Flows tab with its steps, and a mission's opens that mission.

A mission that is switched off holds none of its permissions. **Run now** on one asks first:
turn it on and run, or run it as it is. Run as it is, a step that needs a permission waits for you
or is refused, and the refusal says the mission is switched off.

The Edit form stays short: what the mission is for, who works on it, what starts it and where the
answer goes.

![Edit on the Sales desk opens the mission editor with its name, what it is for and who may work on it](screenshots/missions-edit-desk.png)

![The Executor tab: the orchestrator's permission and the watcher's, each with a switch and what it was used for, and what the mission uses itself on the right](screenshots/mission-executor-used-desk.png)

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

A mission that ran by itself also tells you on Telegram and WhatsApp when they're connected: its
result, what in it waits for you, or why it failed. One you ran from a chat answers in that chat.
[How to mute it](goals.md#on-telegram-and-whatsapp).

## What is deliberately not here

No mission sends mail. `mail_send` exists as a tool for the person's own agent,
always asks, and is never granted by a recipe: a drafted reply is a draft on
the Brief item, and *Send draft…* sends it as you, through the gate that asks.

## Missions on Codex CLI

With Codex CLI as your brain, missions run on Codex, walled off. It starts in an empty folder, can't see your files, and its network reaches only its own model and Bento's tools. Everything it does goes through Bento's tools, so every step passes the mission's permissions and is in the ledger. This needs bubblewrap (Linux). On a machine that can't wall it off, the Missions tab says why and which model runs your missions instead.

## What runs where

Open a mission and press ⌖ X-ray, or ⌖ X-ray on a flow in the Web window's Recordings. The Stage draws it from its definition: each part says where it runs, what is turned off, and how the last run went. `bento stage xray NAME` prints the same in a terminal, and your agent reads it with `mission_xray`.

A mission's X-ray: what runs where, what is off, and how its last run went.

![A mission's X-ray on the Stage](screenshots/blocks-mission-xray-desk.png)

A flow's X-ray: its steps in order, and where each runs.

![A flow's X-ray on the Stage](screenshots/blocks-flow-xray-desk.png)

A chat's mode, in Chat's header.

![Chat's header with the mode select set to Ask](screenshots/blocks-chat-mode-ask-desk.png)

An app that brings its own team: a company of its own, a brain for each.

![An app bringing its own team at import](screenshots/blocks-app-team-desk.png)
