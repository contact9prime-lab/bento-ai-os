# Models & Appearance

---

## The brain: an executor and one of its models

Two dropdowns, next to each other in the chat window and in **Settings → AI providers**. The first
is the **executor** — who answers; the second lists only the models that executor can actually run.
The menu bar states the pair at all times, so "what is this machine running on" never needs asking.

| Executor | Who answers | Models offered |
|---|---|---|
| **Ollama** | the built-in agent, on your own machine | whatever you have pulled |
| **Anthropic · OpenAI · Google · OpenRouter** | the built-in agent, over that API | pinned + whatever the provider lists |
| **llama.cpp / LM Studio / vLLM** | the built-in agent, via the custom OpenAI-compatible URL | whatever you pinned |
| **Claude Code** | Anthropic's CLI, on your Claude subscription | the newest Opus, Sonnet, Fable or Haiku, one exact version such as Opus 5.5, or its own default |
| **Antigravity CLI · Codex** | that agent, signed in with your Google / ChatGPT account | its own |
| **Hermes · OpenClaw** | detected, but Bento cannot drive them yet, so they are not offered as a brain | — |

Picking an agent as the executor makes this machine forward every turn a person starts — chat, the
prompt bar, copilot panels, Telegram, the API, scheduled turns. App Studio builds with it, and your
[apps' own AI](building-apps.md#which-brain-answers-and-what-it-may-do) uses it too. Each executor remembers its own model, so
switching away and back does not lose the choice.

**Its usual model** means the one Claude Code would start on in a terminal: your own setting there, or the newest your plan has.
A chat you carry on moves to it as well. Claude Code itself keeps a chat on the model it began with, so Bento names the model
each time. The chip over an answer says which model gave it.

**Opus (newest)** follows Opus as it moves on. **Opus 5.5** stays on 5.5 until you change it. The same goes for Sonnet, Fable and
Haiku, and for any specialist or backup you put on Claude Code. You can switch in the middle of a chat, and it keeps what was said.
If your plan doesn't have a version, Claude Code says so when you use it. On a phone: `/model opus 5.5`. In a terminal:
`bento brain claude-code "opus 5.5"`.

![The model list beside the message box, with each Claude family's newest and its versions](screenshots/claude-code-versions.png)

### If it isn't available

Under the picker, **If it isn't available** is an ordered list of other brains. When the one above
can't answer a turn because of a usage limit, a sign-in that lapsed, a service that's down or a
CLI that isn't installed, the same message goes to the next one, and the chat says which and why.
Nothing empty is saved for the one that failed. A turn you stopped, or one the rules refused, is
never retried on another brain. A brain this machine can't run right now (no key, switched off,
not installed) is skipped. Up to four.

![AI providers: the lead's brain, with two fallbacks in order under it](screenshots/ai-fallbacks.png)

![The same on a phone: each fallback a full-width row with move up and remove](screenshots/ai-fallbacks-phone.png)

**Everything Bento does by itself moves over too**: missions, goals, a department's work and an app's AI. While one is
out, the next one works, and it goes back when the first can answer again. You're told once, on the page and on your
phone, with how long it said it would be. If you have a second one installed and no list yet, Bento offers it under
What's next.

From a terminal: `bento brain fallbacks claude-code,ollama/qwen3.5:9b` sets them, `bento brain
fallbacks` lists them and `bento brain fallbacks clear` removes them.

Headless? `bento brain` prints the same list — what could answer, what it would run on, and what
would fix anything missing — and `bento brain <executor> [model]` sets it. `bento doctor` reports
the pair as one of its checks. In chat, an admin can just say *"answer with Claude Code on opus"*.

---

## What Bento adds to Claude, Codex and Antigravity

You keep the AI you like. Bento runs it, and adds what one chat with it doesn't have:

| | The AI by itself | With Bento on top |
| --- | --- | --- |
| **Gets to a finish** | answers while you're there | a [mission](missions.md) goes on for days, keeps its plan and wakes when it matters |
| **Remembers** | its own notes, in its own app | one memory every AI you use reads, and [projects](projects.md) with their own |
| **Runs out** | you wait | the next AI carries on, and says so |
| **Asks you** | in its own window | on your screen, Telegram, WhatsApp or the terminal, whichever you answer first |
| **Works together** | one at a time | Claude leads, Codex gives a second opinion, a department shares the job |
| **Says what it did** | in its own history | one ledger for all of them, and one place to stop them all |
| **Shows you** | words | the [Stage](stage.md), a mission's [room](goal-thinking.md#its-room), your goals as things you can count |

What the AI is good at stays its own: how well it thinks, writes and codes. A better model makes all of this better the
day you pick it. Its own limits, price and terms still apply, and Bento can't lift them.

## Model providers

Configure providers in **Settings**. Bento works with local and cloud models, and you can switch
between them from the chat window's dropdowns at any time.

| Provider | Notes |
|---|---|
| **Ollama** (local) | Auto-discovered when running. Fully private — nothing leaves your machine. |
| **Anthropic** | Paste an API key; list the models you want. |
| **OpenAI** | Paste an API key; list the models you want. |
| **Google (Gemini)** | A free key with a daily allowance and no card, from Google AI Studio. Flash-Lite has the most room in it. |
| **OpenRouter** | One key, hundreds of models (e.g. `anthropic/claude-…`, `google/gemini-…`). Its `:free` models need no credit, about 50 requests a day. |
| **Groq** | Fast open models (`openai/gpt-oss-120b`). A free key with a daily allowance and no card, from console.groq.com. |
| **Custom** | Any OpenAI-compatible endpoint (LM Studio, vLLM, …): set the base URL. |

Gemini, Groq and OpenRouter's free models are what setup offers somebody with no AI yet (Free, in
the cloud). Two free keys are better than one: keep the second as a fallback, and a turn moves to
it when the first one's allowance runs out for the day.

These environment variables are picked up automatically if set: `ANTHROPIC_API_KEY`,
`OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `GOOGLE_API_KEY`, `GROQ_API_KEY`.

> **Tool capability matters.** The agent works by calling tools. Choose a model that supports
> tool/function calling — any `qwen` model locally, or a cloud model. Some small local models won't
> call tools reliably.

---

## What you spent, and daily quotas

Every call to a model is counted where it is made, in the account that made it: a chat's rounds,
a specialist's, a mission's, a summary, an app's AI. **Token Analytics** shows tokens in, out and in
all, and money, for each LLM, today or over 7 or 30 days, with a bar for each day. A day is a whole
day on this machine's clock.

- **Money is the provider's own figure where it sends one.** OpenRouter states the bill for each
  call, and so does an agent CLI like Claude Code. Everything else is estimated from the price list,
  with cached input at its cheaper rate. The app and `bento usage llms` say which part is which.
- **Your agent can answer.** Ask "what did I spend on Anthropic this week?" and it uses
  `usage_report`, which reads the same numbers.
- **An admin sees every account**, and sets which LLMs are shared with the accounts and a daily
  quota per LLM, by tokens, by dollars or both. Nothing is limited until you set a limit. A limit for
  Everyone applies to each account without its own, and never to an admin. A day ends at midnight
  on this machine. An Isolated Tenant's admin sets the tenant's own. An account's calls are priced at
  the prices the admin set; a price somebody sets for themselves counts only for a model that has none.
- When a quota is used up, the next call says so in a sentence and starts again at midnight.
- An agent CLI (Claude Code, Antigravity CLI, Codex) is counted too, with the bill it states. Quotas are
  for the provider keys this machine shares; a CLI is signed in as its owner and is switched on or off
  for accounts under AI providers.

```
$ bento usage llms --everyone
$ bento usage share anthropic off
$ bento usage quota everyone openai --tokens 200000
$ bento usage quota bob openai --usd 2
$ bento usage quota                    # what is set
```

![Token Analytics as the machine's admin](screenshots/usage-quotas.png)

![On a phone, an account whose OpenAI quota for today is used up](screenshots/usage-phone.png)

---

## Models on this computer

**Settings → AI providers → This computer** lists the models Ollama keeps on this machine:

- how big each one is, and whether it is in memory now, with **Remove**;
- how much of the graphics card's memory is in use, on a machine with an NVIDIA card;
- one model Bento picks for this computer's memory and free space, and a box to download any other by its name.

A model of about 14B needs roughly 9 to 10 GB of graphics memory. Your agent can do this too: *"download
qwen3.5:4b"*, *"remove the big one"*, *"which models do I have?"*

It was an app called Model Manager. Opening that name still lands here.

---

## Themes

**Settings → Appearance** offers several themes that recolor the entire interface instantly:

- **Porcelain** (light, the default)
- **Nova** (its dark twin)
- **Bento** (teal)
- **Ember** dark (warm orange accent)
- **Ember** light
- **Dracula**
- **Nord**

[The Desktop → Themes](desktop.md#themes) has all of them, and how to build your own.

Your selection is remembered across sessions.

---

## Wallpapers

The **Personalize** app manages the desktop background:

- **Use system wallpaper** — adopts the current host desktop background so Bento matches your
  system.
- **Generate wallpaper** — creates a background from a text description using a built-in AI image
  service. Every generated image is saved to a **local gallery** you can re-apply or delete later.
- **Reset** — return to the built-in background.

The agent can set wallpapers too: *"use my system wallpaper," "change my wallpaper to a snowy forest,"
or "set my wallpaper to <a photo file or image URL>"* (the latter gives you full-resolution control).

> The built-in generator uses a free image service that caps resolution. For a crisp, full-resolution
> background, point the agent at a local photo or an image URL with `set_wallpaper`.


## Local model concurrency

Ollama runs **one request at a time per model** by default; concurrent chats are accepted by
Bento but queue inside Ollama. Cloud providers (Anthropic/OpenAI/OpenRouter) handle requests
in parallel — no queueing. To let Ollama serve several requests at once (VRAM permitting), set
`OLLAMA_NUM_PARALLEL=2` (and optionally `OLLAMA_MAX_LOADED_MODELS=2`) in Ollama's environment
and restart it. Bento's own background work (auto-learn, maintenance) always yields to live
conversations on local models, and never waits when pointed at a cloud model.
