# Getting Started

This walks you from a fresh launch to giving the agent real work.

---

## 1. Launch

```bash
bento                   # from a git checkout: uv run bento
```

The desktop opens at **http://127.0.0.1:8321**, and on a fresh install it opens onto
**setup**. It starts with **Make your account**: a username and password that are yours on this
machine and from your phone. The first account is always an admin, and everything you set up after
it is yours. It can't be skipped, and **Finish later** only appears once it's made.

Then it asks **one agent, or a company?**, and what it's mostly for (just you, a founder, a coder or
a consultant). The answer decides the steps down the left:

- **One agent** is twelve steps: your account, the question, a name, a brain, a first answer, what
  you came to get done, one step that does it (a [goal](goals.md), a [project](projects.md) or a
  small [app](building-apps.md)), a mission on a schedule, your phone, the look, joining the [Bento Registry](registry.md) if
  you'll publish (skip it otherwise), and a copy kept somewhere else.

  **What do you want to get done?** takes a sentence in your own words, or one of four cards:
  reach something by a date, make something, get a small tool, or just look around. Bento lights the
  card your sentence sounds like, and the next step opens with your sentence in it. The other two are
  under **more steps** whenever you want them.

  ![Setup's outcome step: a sentence about swimming a kilometre by June in the box, and four cards under it with Reach something lit](screenshots/setup-outcome-desk.png)
- **A company** swaps building a specialist and a flow by hand for **Set up your company**: you say
  what it does in a sentence, the departments, their people and a desk each are drafted for you to
  look over, and **Make it** creates them. It adds your crew's office.
- A machine with **a small screen of its own** (a kiosk, a Pi) adds the screen and wake-word steps.

A machine that finished setup before the account was asked for is asked once it updates: the page
opens setup on the account step alone, and `bento update` asks for it in the terminal. A machine set
up from a hub, or a Zero, belongs to the account that set it up there and is never asked.

![The first setup step, Make your account: the steps on the left with Make your account highlighted and every other step marked "needs account", "Make your account first. You can finish the rest later." at the bottom of the rail, and on the right what changes when you make it, then Username, Display name and Password boxes and Create the first account](screenshots/setup-account-desk.png)

![The same step on a phone: the steps as a row across the top, then Make your account and the Username box](screenshots/setup-account-phone.png)

![After the account is made: Make your account is ticked with "ada" under it, the step lists 1 account, ada, admin, and Finish later is at the bottom of the rail](screenshots/setup-account-done-desk.png)

![A machine that finished setup before the account was asked for: setup opens with Make your account as the only step, 0 of 1 done](screenshots/setup-account-older-desk.png)

![The first setup step, "One agent, or a company?": two cards, One agent and A company, then "Mostly for" with Just me, A founder, A coder and A consultant, and a box for a machine with a small screen of its own](screenshots/onboarding-0-question.png)

![The "Set up your company" step after Draft it: the description "A bookkeeping service for dental clinics in Pune", and the drafted company with its departments and the people in each, 20 new agents and 7 desks, each off until switched on](screenshots/onboarding-company-drafted.png)

The other steps are never gone: **＋ more steps you can do later** at the bottom of the rail shows
them all, and each still lives in Settings. `bento setup` asks the same question, and `a` there
shows every step.

![The first-run setup screen: the rail of setup steps down the left with the first one selected, and on the right "Name your agent" with the line "You will end up with: the name on the menu bar and in every reply" above the field](screenshots/onboarding-1-name.png)

It is not a settings form with a progress bar. Every step **produces something real** and
shows it happening, and every step says what you will end up with before it asks you for
anything:

| Step | What exists afterwards |
|---|---|
| Make your account | an admin account that can sign in, here and from anywhere |
| One agent, or a company? | a setup that only asks what that answer needs |
| Name your agent | the name on the menu bar and in every reply |
| Give it a brain | an AI that answers, checked before it's saved |
| Watch it answer | a real reply, from your model, in front of you |
| Set up your company | departments with people in them, each with a desk you switch on — see [Your company](company.md) |
| Build a specialist | an agent you can call by name with `@` |
| Meet your crew and set up the office | everyone's pixel-art character and an office they work in — see [The Office](office.md) |
| Choose what this screen shows | the desktop, or a kiosk that listens; one agent drawn or the crew — see [Small screens](small-screens.md) |
| Wake it with your voice | a wake word this machine has really heard and understood, and a voice that answers |
| Give it a mission | a flow you can run, and watch run |
| Let it run without you | something on the clock, with a next run time |
| Reach it from your phone | a paired chat that answers as your agent |
| Make it yours | a desktop that looks like your machine |

### Giving it a brain, if you've never set up an AI

Bento needs an AI to think with, and this step is written for somebody who has never set one up.
It offers up to four ways, and marks the one that suits this machine:

- **Free, in the cloud.** For somebody with no AI yet, and the one marked when nothing else is
  here. Three services give a free daily allowance to anybody who signs in, with no card:
  **Gemini** (Google AI Studio), **Groq** and **OpenRouter**'s free models. Pick one, press the
  button that opens its page, make a key there and paste it. The key is checked before anything is
  saved, and Bento starts it on the model with the most room in the free allowance: Gemini
  Flash-Lite, Groq's gpt-oss-120b, or a free OpenRouter model that can use tools, read from
  OpenRouter's own list. Each service sets its allowance and can change it.
- **A backup free key.** A free allowance can run out late in a busy day. After the first key
  works, **Add a backup free key** asks for one from another of the three. It doesn't replace the
  first: when the first one says its allowance is used up, the turn moves to the backup by itself
  (the same fallback as Settings → AI providers → Fallbacks). With no backup, the chat says the
  allowance ran out and that a second free key would keep the agent answering.
- **A paid AI service.** The smartest answers: Claude, GPT, OpenRouter's paid models, DeepSeek or
  Kimi, with a little credit added. The same steps to the key and the same check. A key pasted
  under the wrong service is recognised and moved, and a key that isn't accepted stays in the box
  with a sentence saying what to do. A ChatGPT Plus or Claude Pro subscription isn't a key; the
  step says so.
- **Free, on this computer.** Bento reads how much memory and space the computer has and picks a
  model that fits (or says why none does). One button installs Ollama and downloads it, and it
  becomes the brain when the download finishes.
- **An AI app you already have.** Shown when Claude Code or another agent is installed here: it
  answers with its own sign-in and model.

`bento setup` asks the same four ways, with the same steps to the key, the same check and the same
offer of a backup free key.

![bento setup in a terminal: the four ways, Free in the cloud and Gemini chosen, its steps to the key, the key checked and Bento on Gemini Flash-Lite, then a Groq key added as a backup](screenshots/onboarding-brain-terminal.png)

![The brain step on a machine with no AI yet: Free in the cloud is recommended, with Gemini, Groq and OpenRouter (each free, no card), the steps to Gemini's key and its free allowance](screenshots/onboarding-brain-ways.png)

![A free Gemini key that works: Bento thinks with gemini-3.5-flash-lite, the allowance in one line, and the offer of a backup free key from Groq or OpenRouter](screenshots/onboarding-brain-free-works.png)

![A Groq key kept as the backup: it answers when the first one's free allowance runs out for the day, and Continue moves on](screenshots/onboarding-brain-free-backup.png)

![A paid AI service chosen: Claude, GPT, Gemini, OpenRouter and More, the numbered steps to Claude's key with a button that opens the Claude Console, and the box to paste it into](screenshots/onboarding-brain-service.png)

![A Claude key pasted under Gemini: the key works, it was moved to Claude, and the agent will think with claude-sonnet-5-5](screenshots/onboarding-brain-works.png)

![Free, on this computer: with 15.7 GB of memory Bento picks qwen3.5:9b and says it downloads about 6.6 GB once](screenshots/onboarding-brain-local.png)

<img src="screenshots/onboarding-brain-ways-phone.png" alt="The brain step on a 390px phone: Free in the cloud recommended, then the paid way and this computer, stacked" width="30%"> <img src="screenshots/onboarding-brain-free-works-phone.png" alt="A free key that works, on a phone: the allowance, the offer of a backup, Continue and Add a backup free key" width="30%"> <img src="screenshots/onboarding-brain-refused-phone.png" alt="A key that wasn't accepted, on a phone: the sentence says to copy it again and how it starts" width="30%">

![The "Build a specialist" step, showing the researcher-plus card — what it does and the six tools it will hold — with "Create this agent" beneath it](screenshots/onboarding-2-agent.png)

The scheduling step is the same catalogue as the **Missions** app — say who you are
(founder, coder, consultant) and pick a mission — so what you set up here is editable
there afterwards, and it prints exactly what the mission will be allowed to do before it
is saved. See `docs/missions.md`.

![The "Let it run without you" step showing three job recipes: brief me every morning, watch a folder, tell me when a page changes](screenshots/onboarding-3-schedule.png)

Three things are worth knowing about it:

- **Every step is probed, never remembered.** A step is ticked because the machine has the
  thing, not because this page remembers you clicking. Delete the agent and the step goes
  back to todo. That is what makes it safe to re-run.
- **Re-running is the same screen.** `Settings → Run setup again`, or `bento setup` in a
  terminal, walks the same steps on day 300 and finds most of them already green.
- **Every step can be skipped and says where it lives.** Nothing here is the only way to
  reach a setting.

### Setup is also an app

You do not have to wait for a fresh install to see it. **Setup** is an ordinary app —
in the deck, the start menu and the omnibar — so you can open the arc any time to look
at what a step actually does.

![The Setup app in a window: the rail of setup steps on the left with "Give it a brain" ticked, and on the right the "Build a specialist" step showing the researcher-plus card and a Create this agent button](screenshots/setup-app.png)

It is the **same arc**, not a preview of it: same catalogue, same probe, same panes,
same buttons. A tour mode that only showed you the steps would be a second
implementation to drift from the real one. That is safe here because re-running setup
is safe by design — it creates, it never wipes, and a step you have already done is
already ticked.

Two things behave differently because a window is not a wizard:

- **Closing it does not mark setup finished.** Otherwise somebody who opened the app
  to look around, on a half-configured machine, would silently never see the first-run
  screen again.
- **`Open it full screen`** hands the arc back to the wizard, on the step you were
  reading. There is only ever one arc alive — every step wires itself by element id,
  so two on screen would be a coin toss over which one your click reached.

`Settings → Setup` offers both: the app, and a full-screen run from the start with
anything you skipped offered again.

### The same arc in a terminal

A headless machine — a Pi over SSH, a server — gets the whole thing, from the same
catalogue and the same probe. Set up half of it in the browser and finish it over SSH; the
right steps are already ticked.

```
$ bento setup

▲ Set up Aria — 3 of 9 done

  ✓  1  Make your account                 ada
  ✓  2  Name your agent                   Bento
  ✓  3  Give it a brain                   ollama/qwen2.5
  ○  4  Watch it answer
  ○  5  Build a specialist
  ○  6  Give the specialist a mission     needs agent
  ○  7  Let it run without you            needs flow
  –  8  Reach it from your phone
  ○  9  Make it yours

  next: 4. Watch it answer
  a number to do a step · s<n> to skip one · q to finish
  Step [4]:
```

Already set up but want a clean slate? **Settings → Danger zone → Factory reset** wipes
everything (memory, apps, conversations, settings, soul, accounts) and starts the arc again
— day one, properly.

---

## 2. Choose a model

Open **Settings** and configure a provider:

- **Ollama (local)** — detected automatically if Ollama is running. Nothing leaves your machine.
- **Anthropic**, **OpenAI**, **OpenRouter**, or any **OpenAI-compatible** endpoint — paste a key and
  list the models you want.
- **Claude Code**, **Gemini CLI** or **Codex** — if one is installed and signed in here, it can be
  the brain. Bento never passes it a key.

The brain is one choice, shown in the menu bar and the chat header, and you can change it at any
time. Each specialist can also run on its own brain (Settings → Agents), so a researcher on Gemini
CLI, a validator on Claude Code and a writer on Codex can work on one question. See
[The team](team.md).

> **Important:** the agent works by calling tools. Use a **tool-capable model** — any `qwen` model
> locally, or a cloud model. Small models like `gemma` often won't call tools reliably, so tasks may
> stop early or produce nothing.

---

## 3. Set your autonomy level

Also in the chat toolbar (and Settings):

| Level | Behavior |
|---|---|
| **Paranoid** | only reading runs on its own; everything else asks first |
| **Balanced** | safe actions run; anything that changes the system asks for approval first |
| **Full** | everything runs without prompting (destructive commands stay blocked either way) |

Start on **Balanced**. You approve risky actions with one click when they come up. See
[The Agent → Safety](agent.md#safety) for the full model.

---

## 4. Give it work

Type in **Agent Chat**, or press **Alt+Space** (or **Ctrl+Space**) anywhere to open the command
palette and either launch an app or send a request straight to the agent.

Things to try:

- *"How is this machine doing? Check CPU, memory, and disk."*
- *"What's taking up the most space in my home folder?"*
- *"Create a project folder with a starter README in my workspace."*
- *"Summarize today's top technology news and save it as a report."*
- *"Build me a pomodoro timer and pin it to the desktop."*
- *"Every morning at 9, check disk space and message me on Telegram if it's low."*
- *"Remember that I prefer concise answers."*
- *"@researcher @validator should our newsletter go out weekly or monthly?"* (a huddle)
- *"Every morning at 8, brief me on my market."* (a mission that fills your [Brief](brief.md))

The agent will use its tools, show you what it's doing, ask approval where needed, and report the
real result.

---

## 5. Explore the desktop

- **Start menu / dock** — launch any built-in app. The prompt bar also finds places inside apps:
  type *channel* for Telegram and WhatsApp, *flow* or *job* for Missions.
- **Brief** — what your missions found today, with a button on each item.
- **Missions** — the standing work this machine does for you, and under Build the flows and
  specialists behind it.
- **Office** — watch your agents work, and talk to them from its panel.
- **Applications** — launch any installed program on your computer.
- **Store** — install ready-made apps, skills and MCP servers, or build a new app with AI.
- **Files** — your workspace and what your agents made.
- **Terminal** — a real shell on your machine.

See [The Desktop](desktop.md) for everything.

---

## 6. Make it permanent (optional)

```bash
bento install
```

Adds a menu entry, starts AgentOS at boot, and opens it automatically at login. Log out and back in
to see it come up on its own. See [Installation](installation.md).

---

## A note on results

The agent is instructed to **finish tasks** — to turn research and analysis into a concrete
deliverable (a report file, a created project, a scheduled job), not stop halfway. If a run ever
ends early, it's almost always the model: switch to a stronger/tool-capable one and retry.
