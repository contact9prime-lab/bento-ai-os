# The Bento manual

<p align="right"><sub>
The overview is translated by AI (not yet proofread — the English README is the reference) —
<a href="i18n/README.zh-CN.md">简体中文</a> ·
<a href="i18n/README.zh-TW.md">繁體中文</a> ·
<a href="i18n/README.ja.md">日本語</a> ·
<a href="i18n/README.ko.md">한국어</a> ·
<a href="i18n/README.es.md">Español</a> ·
<a href="i18n/README.pt-BR.md">Português&nbsp;(BR)</a> ·
<a href="i18n/README.fr.md">Français</a> ·
<a href="i18n/README.de.md">Deutsch</a> ·
<a href="i18n/README.ru.md">Русский</a> ·
<a href="i18n/README.hi.md">हिन्दी</a> ·
<a href="i18n/README.ar.md">العربية</a><br>
The guides below are English only.
</sub></p>

**Your machine, with a team.** Bento Box AI is a local-first agentic operating system: a desktop
with real windows, files and a terminal, run by a lead agent and specialists that act on your
machine with your approval. The brain can be a local model through Ollama, a cloud model, or Claude
Code, Antigravity CLI or Codex, and each specialist can run on a different one. The
[front page](../README.md) is the tour; the guides below go deeper.

---

## Contents

| Guide | What's inside |
|---|---|
| [Installation](installation.md) | Requirements, running from source, the `.deb` package, boot & login autostart |
| [Getting Started](getting-started.md) | First launch, choosing a model, autonomy, your first tasks |
| [The Lifecycle](lifecycle.md) | **Train · Test · Operate · Build · Ship · Manage** — the six pillars and Tests & builds |
| [The Desktop](desktop.md) | Windows, the dock, the prompt bar and the places it finds inside apps, virtual desktops, widgets, themes and the immersive look, characters, keyboard shortcuts, the app catalog |
| [The session UI (SUI)](session-ui.md) | Bento **as** your Linux desktop: the layer-shell surface, native window management, installing applications, and what to install |
| [Bento as your DE](desktop-environment.md) | The Bento **login session** — boot into Bento, run modes, System Settings, notifications, lock screen, licences |
| [Licensing & trademarks](licensing.md) | What Bento ships and what it only *asks for*; why it redistributes no distribution; where the Ubuntu/Canonical trademark line sits |
| [The living desktop](experience.md) | Motion & design tokens, window management, the agent's hands, proactivity, the agent-led first run |
| [The Agent](agent.md) | How the agent works, the full tool set, autonomy levels, policies, memory, soul, skills |
| [Files your agents make](files.md) | Documents, decks and spreadsheets made for you, with their pages in Chat; open one, get it on your phone, or find it in the Office's filing cabinet |
| [The World](world.md) | An experimental scene where your agents live with feelings that come from what they really do, grow in their own world, and your lead asks how you are. It all sleeps when you leave the scene |
| [The Mind](mind.md) | A scene that draws your lead and every specialist as one picture: what each remembers, knows and ran, how they are connected, the week in numbers, and a voice that says them |
| [The Office](office.md) | A comic-strip office where you watch your agents work: papers to desks, agents walking over to ask each other, huddles round the meeting table, and a designer for the look |
| [The town](island.md) | Your office as a town on an island, islands, canals, in a castle, a forest or a citadel: buildings that open while they work, a district for each department, a train, ferry or gondola that carries work, the time of day as a slider, and a builder |
| [Your company](company.md) | Describe your business and its objective, and get departments of agents with the missions, schedules and tasks it needs. Keep several companies, each its own office. Give a department work with `@Sales`, decide who may ask whom per department, and start each department with a kit |
| [Agents](agents.md) | Every agent's brain (AI providers), hands (executors: tools, folders, web, MCP), permissions and skills — and the map of who reaches what |
| [The team](team.md) | Each agent on its own brain (a provider model, or Claude Code, Antigravity CLI or Codex), huddles, the matrix of who may ask whom, swarm, and each company's own rules, linked teams, and lending an agent for a few minutes |
| [The drama reel](drama.md) | Your crew's real arguments, refusals and fixes told as four acts, saved as a 15 second clip (9:16 or square) or a 4-panel strip to share |
| [The Arena](arena.md) | The same task to two or four brains at once, side by side, with tokens a second, cost, refusals and time for each |
| [Watch me once](watch.md) | Do the same few steps twice and the desktop offers to make them one click, pinned to the desktop and, if you like, played every morning |
| [Time travel](timetravel.md) | A scrubber over every step an agent took: see what going back would undo, rewind files, memory and windows, or fork from a step on another brain |
| [Live windows](live-windows.md) | Your own signed-in browser, terminal sessions that stay, and installed apps drawn in a window, used by you and your agent together. When a page wants a code or a CAPTCHA, the window asks you and the agent carries on |
| [Recordings](recordings.md) | Do a task once in the Web window, or let your agent do it once, and replay it in a second with no AI steps. By name, by voice, from a mission or a terminal |
| [Websites you're signed in to](sites.md) | Sign in once and your agent and missions work on the site as you: post on a social account, fetch from a portal, watch a page. Posting asks you first, and a sign-in code goes to your phone |
| [Accounts](accounts.md) | The mailbox and the calendar the agent may read for you: Sign in with Google or Microsoft, an MCP server, or an app password; what is never touched; the missions built on them |
| [Backup and moving machines](backup.md) | One encrypted file with the whole machine: every account, the vault's keys and the workspace. Restore it here or on a new computer, and see what needs you after |
| [Put Bento in the cloud](cloud.md) | Free on Railway by signing in: Bento sets the machine up and pairs it as your standby. Or Render's button with a storage bucket, Fly.io, or your own server, with what each costs |
| [Cloud standby](standby.md) | Pair a cloud machine that takes over only while yours is away, and hands the work back when it returns. Active sync keeps it seconds behind. Or move to it on purpose |
| [A community of machines](pool.md) | Small machines like a Raspberry Pi join one leader: it lends its brain and holds the keys, they share notes and each take a piece of a bigger job. If the leader goes, the next one that may lead takes over. New Pis are noticed when they turn on and set up from the leader, with a code or an enrolment key |
| [A Zero: one line on a Pi](zero.md) | Paste one line on a Pi and it installs Bento, joins Tailscale if you like, and is set up from your hub with the standard setup and nobody at it. Its work runs on the hub, and the files come back |
| [A new machine with no Bento](pi-first-boot.md) | How a Raspberry Pi sets itself up from boot, and three ways to make it a member: an SD card that installs Bento on first boot, an install over SSH from the leader when the Pi turns up on your network, or a Pi that already runs Bento |
| [Network](network.md) | Every machine on your network in one list, Bento or not. Install Bento on one, secure it (key-only SSH, a firewall, updates by themselves), and remove what ties it to this machine |
| [An ESP32 on your bench](esp32-bench.md) | Wire an ESP32-S3 with a mic, touch pad, vibration switch and speaker, flash the ready ESPHome file, and read and switch it from chat |
| [Add your sensor](add-your-sensor.md) | Any ESPHome board already works. Then sharing your board's YAML, teaching the simulator your board, and adding a kind of entity Bento doesn't read yet |
| [The warehouse demo](warehouse-demo.md) | A hub, three zone Pis and six ESP32s running a simulated warehouse, to play with and show people. Start it from Devices or with `bento demo warehouse` |
| [One agent on screen, and the kiosk](small-screens.md) | For a small machine's own screen: the Office with just your agent, or the Office full screen with the mic on. Say your agent's name and what you need. Setup asks which, and checks the wake word with your voice |
| [The vault](vault.md) | Where every account secret lives: encrypted, keyed by the keyring where there is one, read only by the system for its job and written down each time, never printed |
| [The Stage](stage.md) | Answers shown as they're written: maps, charts, key numbers, timelines and steps, kept as a library, refreshed as boards, and sent to Telegram as one page |
| [Bento skills](skills.md) | The Stage, Blueprint, Brief and Mission as Agent Skills you can download into Claude Code or any agent |
| [The Brief](brief.md) | How a mission delivers: things to act on, not a message — one living page a day, on the desktop, the phone, Telegram and out loud, where a decision is one tap and the reply comes back to the item |
| [Missions](missions.md) | What this machine does for you: missions out for your goals, and standing jobs from the catalogue by persona (founder, coder, consultant), what a mission may read, what it did, and `bento job` |
| [Goals](goals.md) | What you want to reach: a plan, today's step brought to you, and a plan that changes as you go |
| [When Bento works on a goal by itself](goal-thinking.md) | The goal thinks and sends out missions: what it studies, asks and decides, what happens when you change it, and its limits |
| [Projects](projects.md) | Say what you want to build (a SaaS, a site, an app, a campaign): a team, a repository, extensions and a memory of its own |
| [Chat](chat.md) | Edit, Try again (also on another brain) and versions, attaching files, connecting a tool ranked best first, the / commands and what an answer used |
| [Spaces, Gallery, Timeline, Audit](spaces.md) | Scoping memory and facts to a project, keeping what media servers return, the milestone timeline, and the structured access ledger |
| [Building Apps](building-apps.md) | App Studio, the Store, app data stores, letting apps call the OS |
| [The Bento Registry](registry.md) | Apps, agents, companies and scenes people share: browse freely, publish signed in, everything checked on your machine |
| [Users](users.md) | An account for each person, with their own memory, files, keys and agents, and what an admin can and can't see |
| [Training Models](training.md) | Make a small language model of your own: examples from the Hub or a teacher, a LoRA fine-tune, a check, Ollama |
| [Git & Shipping](git.md) | The git toolset, GitHub setup, exporting apps to repos |
| [The TUI](tui.md) | Bento in a terminal — over SSH or without a browser |
| [WhatsApp](whatsapp.md) | Your agent on WhatsApp — the Cloud API setup, the webhook, and Meta's 24-hour window |
| [Remote access](remote-access.md) | Reach the desktop from your phone — the opt-in switch, the lock, and what it is not |
| [Security](security.md) | Threat model, trust boundaries, `agentos doctor`, incident recovery |
| [How security is tested](security-testing.md) | What protects the machine, the tests that hold each part, and what is not proved yet |
| [Security check, January 2027](security-audit-2027-01.md) | Twelve things found in a month of new work, what each fix is, and what held |
| [Security audit, December 2026](security-audit-2026-12.md) | What five reviews found from the outside, what each fix is, and what held |
| [Bento knows itself](self-aware.md) | What it can do on this machine, the answers that fell short, a nightly self-check, and suggestions that wait for your yes |
| [Oversight](oversight.md) | What is working, who can reach what, findings, a hold for one thing, a pause for everything, and reports |
| [Integrations](integrations.md) | Telegram, MCP tool servers, native desktop apps, system control, files & reports |
| [OpenClaw plugins](openclaw-plugins.md) | Extending OpenClaw from Bento — the scan, the consent screen, real permissions, and quarantine |
| [Share an app from your own repository](app-registry.md) | Publish an app with nobody hosting it: a file in your repository, found by topic, checked where it lands |
| [Agent sharing](agent-sharing.md) | Share your agent as one file, fork somebody else's — no data, no credentials, nothing enabled |
| [Models & Appearance](models.md) | Providers, models on this computer, wallpapers & themes |
| [Configuration](configuration.md) | `config.json`, the sandbox, Settings, environment variables |
| [API Reference](api-reference.md) | REST endpoints, WebSocket streams, and the agent tool catalog |
| [Architecture](architecture.md) | How it's built — modules, data, request flow |
| [Roadmap](roadmap.md) | Product vision, differentiation vs chat-first assistants, feature pillars |
| [What success means](design/success.md) | Seven things Bento has to get right, twelve ordinary jobs that check them, and how it does against Claude Code by itself |
| [Design guidelines](design/guidelines.md) | How a Bento screen looks and reads, and the components every app is built from |
| [UX review, Sept 2026](design/ux-review-2026-09.md) | What a new person meets on a fresh install, measured in a real browser — defects, structural issues, and a plan |
| [Watching new people use Bento](design/watching-people.md) | A twenty-minute script for one new person, the five numbers to write down, and what only a real machine can show |
| [Design: The blocks](design/blocks.md) | The map of Bento: chat, agents, executors, apps, missions and flows, who can call whom, and how every step is decided. Marks what is built and what is next |
| [Design: An OS user per account](design/os-accounts.md) | Planned: each account's agents run as their own Linux or macOS user, and root needs an admin's typed yes |
| [Design: Subagents](design/subagents.md) | The execution fabric — subagents, task envelopes, mTLS enrollment, docker/remote workers |
| [Troubleshooting](troubleshooting.md) | Common issues and fixes |

---

## In one minute

```bash
curl -fsSL https://raw.githubusercontent.com/contact9prime-lab/bento-ai-os/master/install.sh | sh
bento              # or, from a checkout: uv sync && uv run bento
```

Open http://127.0.0.1:8321 and setup asks three things: who you are, what Bento thinks with, and what
you came to get done. `bento setup` asks the same in a terminal. After that, ask from the prompt bar
(**Ctrl+Space**) or open Agent Chat.

> **Model note:** the agent uses tools to do real work. Choose a tool-capable model — any `qwen`
> model locally, or a cloud model. Some small local models won't reliably call tools.

---

## What makes it different

- **It acts.** The agent runs shell commands, edits files, browses, runs standing missions ([missions.md](missions.md)), and reports back
  with real output — not just chat.
- **It's a real desktop.** Draggable windows, a taskbar and dock, virtual desktops, pinnable live
  widgets, themes, and a command palette.
- **It builds itself.** Describe a tool and the agent builds a working app for it on the spot; apps
  get their own data store and can call the OS.
- **It integrates with your machine.** Launch any installed application, control sound and settings,
  browse and open your files, and reach the agent from Telegram.
- **It's yours and private.** Runs on `127.0.0.1`; with a local model, nothing leaves the machine.
  Risky actions ask for approval, destructive ones are blocked, and you can snapshot and roll back.
