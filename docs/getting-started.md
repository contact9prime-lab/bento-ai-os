# Getting Started

This walks you from a fresh launch to giving the agent real work.

---

## 1. Launch

```bash
bento                   # from a git checkout: uv run bento
```

The desktop opens at **http://127.0.0.1:8321**, and on a fresh install it opens onto **setup**:
three questions, one on each screen.

1. **You.** Your name and a password. They work here and from your phone. The first account is always
   an admin, and it can't be skipped. Then you see a [recovery code](#keep-your-recovery-code). Save it.
2. **Its brain.** What Bento thinks with. If Claude Code or another AI app is already on this computer
   it's picked for you, and one press uses it. [More about the choices](#2-choose-a-model).
3. **What you came for.** Say it in a sentence and press Enter. Bento lights the card it sounds like and
   starts on it. Any sentence will do: "what should I cook tonight?" is simply answered.

| You want to | You get |
|---|---|
| Reach something | a [goal](goals.md): a plan with dates, and today's step brought to you |
| Make something | a [project](projects.md): a team, a repository and a chat that asks what it needs |
| Have a small tool | an [app](building-apps.md): it's being built when you reach the desktop, and opens by itself |
| Run a company | [departments of agents](company.md), drafted from your sentence for you to look over |
| Just ask | an answer in Chat, right away |
| Just look around | the desktop, with nothing to set up |

![Setup's first screen: You, Its brain and What you came for across the top, then Make your account with a name, a password and Continue](screenshots/setup-account-desk.png)

![Setup's last question: "something that tracks what I spend" in the box, and the Have a small tool card lit under it](screenshots/setup-outcome-desk.png)

<img src="screenshots/setup-account-phone.png" alt="The first screen on a 390px phone: the three steps across the top, then your name and a password" width="30%"> <img src="screenshots/setup-outcome-phone.png" alt="The last question on a 390px phone: the sentence, then the five cards one under the other" width="30%">

A small tool is made in one go, in Chat, and asks for what it needs as it opens. In a test with Claude Code it was in use
two and a half minutes after Bento was opened for the first time.

![The first app, open and ready to use: a spending tracker with a form for the first expense](screenshots/success-first-app-desk.png)

With a goal kept, the goal is the first thing on your desktop, as a box you can look into. The Town is on the
second desktop. Pick any scene from the menu bar and it stays yours.

![The desktop right after setup: a box with forty empty places for forty candles, today's step written in it and I did it beside it](screenshots/new-goal-desktop.png)

Everything setup used to ask (your phone, a mission on a schedule, your crew's office, a copy kept
somewhere else) is offered on **Home** once it would help, one thing at a time. A machine with a small
screen of its own also asks what that screen shows and what wakes it.

A machine that finished setup before accounts were asked for is asked once it updates. A machine set up
from a hub, or a Zero, belongs to the account that set it up there and is never asked.

Every step is in the **Setup** app, and each still lives in Settings. `bento setup` asks the same three
questions in a terminal, and `a` there shows every step.

### Keep your recovery code

Right after you make the account, Bento shows a recovery code, once. Your saved passwords and website
sign-ins are locked with your password. If you forget it, this code is the only way back to them. Write it
down or keep it in a password manager, away from this computer. `bento vault code` makes a new one while you
still know your password. If you made the account in a terminal, the code is shown the first time you sign in
from a browser. [The vault](vault.md#on-a-machine-with-accounts-sealed-with-your-password) has the rest.

### Everything setup can do

The **Setup** app holds every step. Each one **produces something real** and
shows it happening, and every step says what you will end up with before it asks you for
anything:

| Step | What exists afterwards |
|---|---|
| Make your account | an admin account that can sign in, here and from anywhere |
| Give it a brain | an AI that answers, checked before it's saved |
| What do you want to get done? | a first thing under way |
| Plan your first goal | a [goal](goals.md) with a plan, and its first step on your Home |
| What do you want to build? | a [project](projects.md) with its own team, knowledge and repository |
| Start from a shared agent | somebody's skills, teammates, flows and apps on your machine, all switched off |
| Build something you can open | an [app](building-apps.md) with your name on it, on the desktop |
| Set up your company | departments with people in them, each with a desk you switch on. See [Your company](company.md) |
| Build a specialist | an agent you can call by name with `@` |
| Name your agent | the name on the menu bar and in every reply |
| One agent, or a company? | a setup that asks only what your answer needs |
| Meet your crew and set up the office | everyone's pixel-art character and an office they work in. See [The Office](office.md) |
| Choose what this screen shows | the desktop, or a kiosk that listens; one agent drawn or the crew. See [Small screens](small-screens.md) |
| Wake it with your voice | a wake word this machine has really heard and understood, and a voice that answers |
| Give the specialist a mission | a flow you can run, and watch run |
| Let it run without you | something on the clock, with a next run time |
| Reach it from your phone | a paired chat that answers as your agent |
| Make it yours | a desktop that looks like your machine |
| Join the Bento registry | this machine registered to you, so what you publish is signed by it |
| Keep a copy somewhere else | a sealed copy of this machine that isn't on this machine |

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

<img src="screenshots/onboarding-brain-ways-phone.png" alt="The brain step on a 390px phone: the recommended way first, an AI app already on this computer, then the other three and the button" width="30%"> <img src="screenshots/onboarding-brain-free-works-phone.png" alt="A free key that works, on a phone: the allowance, the offer of a backup, Continue and Add a backup free key" width="30%"> <img src="screenshots/onboarding-brain-refused-phone.png" alt="A key that wasn't accepted, on a phone: the sentence says to copy it again and how it starts" width="30%">

![The "Build a specialist" step, showing the researcher-plus card — what it does and the six tools it will hold — with "Create this agent" beneath it](screenshots/onboarding-2-agent.png)

**Let it run without you** is the same catalogue as the **Missions** app — say who you are
(founder, coder, consultant) and pick a mission — so what you set up here is editable
there afterwards, and it prints exactly what the mission will be allowed to do before it
is saved. See `docs/missions.md`.

![The "Let it run without you" step showing three job recipes: brief me every morning, watch a folder, tell me when a page changes](screenshots/onboarding-3-schedule.png)

Three things are worth knowing about it:

- **Every step is probed, never remembered.** A step is ticked because the machine has the
  thing, not because this page remembers you clicking. Delete the agent and the step goes
  back to todo. That is what makes it safe to re-run.
- **Re-running is the same screen.** `Settings → System → Setup → Run it again from the start`, or `bento setup` in a
  terminal, walks the same steps on day 300 and finds most of them already green.
- **Every step but your account can be skipped, and says where it lives.** Nothing here is the only way to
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

`Settings → System → Setup` offers both: the app, and a full-screen run from the start with
anything you skipped offered again.

### The same arc in a terminal

A headless machine — a Pi over SSH, a server — gets the whole thing, from the same
catalogue and the same probe. Set up half of it in the browser and finish it over SSH; the
right steps are already ticked.

It asks the same three questions, one after another:

```
$ bento setup

────────────────────────────────────────────────────────────
  1 of 3   Make your account

  Your name and a password. They work here and from your phone.
  Your name:
```

Press Enter without a name, or Ctrl+C, and you get the list:

```
▲ Set up Bento — 0 of 3 done

  ○  1  Make your account
  ○  2  Give it a brain                   after your account
  ○  3  What do you want to get done?     after your account and a brain

  next: 1. Make your account
  17 more step(s) are not part of this setup · a shows them
  a number to do a step · s<n> to skip one · q to finish
  Step [1]:
```

Already set up but want a clean slate? **Settings → System → Danger zone → Factory reset** wipes
everything (memory, apps, conversations, settings, soul, accounts) and starts the arc again
— day one, properly.

---

## 2. Choose a model

Open **Settings** and configure a provider:

- **Ollama (local)** — detected automatically if Ollama is running. Nothing leaves your machine.
- **Anthropic**, **OpenAI**, **OpenRouter**, or any **OpenAI-compatible** endpoint — paste a key and
  list the models you want.
- **Claude Code**, **Antigravity CLI** or **Codex** — if one is installed and signed in here, it can be
  the brain. Bento never passes it a key.

The brain is one choice, shown in the menu bar and beside the message box, and you can change it at any
time. Each specialist can also run on its own brain (Settings → Agents), so a researcher on Antigravity
CLI, a validator on Claude Code and a writer on Codex can work on one question. See
[The team](team.md).

> **Important:** the agent works by calling tools. Use a **tool-capable model** — any `qwen` model
> locally, or a cloud model. Small models like `gemma` often won't call tools reliably, so tasks may
> stop early or produce nothing.

---

## 3. Choose how much it asks you

The picker is beside the message box in Chat. On a phone it is under **⋯**.

| Choice | What happens |
|---|---|
| **Ask** | anything that changes something asks first |
| **Auto** | reading runs, code runs in the sealed sandbox, and the rest asks |
| **Don't ask** | it asks only when it must (destructive commands stay blocked either way) |

Start on **Auto**. You approve a step with one click when it comes up. Settings → Permissions → **Chat mode**
sets it for every chat that hasn't chosen its own. [Chat](chat.md#how-much-it-asks-you) says more about each, and
[The Agent → Safety](agent.md#safety) has the full model.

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
- **Goals** — what you want to reach, the plan, and today's step.
- **Missions** — what this machine does for you. Its tabs are Missions, Flows, History and Shortcuts.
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

Adds a menu entry, starts Bento at boot, and opens it automatically at login. Log out and back in
to see it come up on its own. See [Installation](installation.md).

---

## A note on results

The agent is instructed to **finish tasks** — to turn research and analysis into a concrete
deliverable (a report file, a created project, a scheduled job), not stop halfway. If a run ever
ends early, it's almost always the model: switch to a stronger/tool-capable one and retry.
