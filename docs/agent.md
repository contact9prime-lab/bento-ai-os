# The Agent

The agent is the intelligence at the center of Bento. It plans, uses tools to take real actions,
observes the results, and continues until the task is done — with your approval on anything risky.

By default the agent is named **Bento**. A machine set up before that was the default keeps **Aria**. Change it in
Settings → Agents.

---

## How it works

Each turn, the agent runs a loop: think → call tools → read the results → adapt → respond. It streams
its progress to the chat window, including its reasoning, each tool call and its output, and any
approval requests. It's instructed to **finish the job** — to produce the concrete result you asked
for (a file, a report, a created project, a scheduled job), not to stop after a single step.

The agent also chooses the right *shape* for a request:
- a one-off result → do it now (and save a report if it's research/analysis),
- a recurring need → a scheduled **job**,
- something interactive you'll click → a built **app**.

### What it remembers of the conversation itself

A turn is replayed the whole thread, and two things about that are easy to get wrong.

**Tool traces travel.** What the agent *did* on an earlier turn — which file it read, what
came back, what failed — is replayed compactly alongside what it said. Without that, "now do
the same for the other one" either re-runs everything or gets answered from a file the model
can no longer see.

**Long threads are compacted, not killed.** The desktop's persistent thread grows forever;
once it outgrows the model's window, the oldest turns are distilled into a rolling summary
that is generated once and stored on the conversation. You are told in the conversation when
it happens — a thread that has been summarised behaves differently from one that has not, and
you are the only one who can say the summary lost something. Tune it under `history` in
config (`budget_tokens`, `tool_trace`, `trace_chars`, `compact`, `model`), or turn compaction
off in Settings → Agents → *Long conversations*, in which case old turns are dropped and you are told that instead.

---

## Talking while it works

![A turn in flight: the finished Read call kept its duration, the running Bash call ages in place, and the row underneath says which step and how long the turn has taken](screenshots/agent-working.png)


You never have to wait for a turn to finish before typing the next thing. Send it and the message is
**queued** — it appears in the *Up next* strip above the composer, this chat's visible to-do list.
(With the composer empty, the same button is still the stop button.)

Between steps — never in the middle of a tool call — the running turn decides what each queued
message is:

- **It changes what's happening now** ("actually make it a bullet list", "put it in Documents
  instead") → it is folded into the run in flight. A `↩ took in: …` line marks the moment in the
  transcript, and the rest of the turn accounts for it.
- **It's a separate ask** ("also tell me a joke afterwards") → it waits, and starts as its own turn
  the moment this one ends. Queued messages run in the order you typed them.

The decision is made by a small model call that starts the instant you hit send, so it runs
alongside the reply already streaming rather than holding it up. It uses `memory.model` if you have
a small model configured for that, and falls back to the message's wording — defaulting to *wait* —
if no model answers in time. Set `steer_queued_messages: false` in the config to skip the judgement
entirely and have every queued message simply wait its turn.

### Send now

Sometimes what you add can't wait for that decision: your agent has handed the work to a department, two
specialists are busy, and you remember they should use a different data source. Your agent is inside the
hand-over, so it has no next step for minutes.

Press **Send now** on the waiting message. Everyone working on this chat reads it at their own next step:
the specialists the work was handed to, and your agent when it comes back. The chat says who took it in
first. On a keyboard, Ctrl+Enter (⌘+Enter on a Mac) while a turn runs sends a message this way at once.

<img src="screenshots/send-now-waiting-desk.png" alt="Chat while a specialist works: the message waits under Up next with a Send now button" width="66%"> <img src="screenshots/send-now-waiting-phone.png" alt="A 390px phone while a specialist works: the waiting message with a fingertip-sized Send now button under it" width="28%">

![The chat after Send now: a line says @analyst took it in, and the answer follows what was added](screenshots/send-now-answer-desk.png)

- It reaches an agent between two of its steps, never in the middle of one. A step that takes a minute is
  a minute's wait.
- A message you didn't send this way is never pushed onto a specialist. An unrelated question would derail
  work that is half done.
- If nobody reaches a next step before the turn ends, the message runs as its own turn, as before.
- With Codex or Antigravity CLI as the brain, an ordinary message now reaches your agent with the answer to its
  next Bento tool call. It used to wait until the whole turn was over. Claude Code reads it between steps,
  as it did.
- A message with a picture waits for its own turn.

Stopping a turn (`◼`, `Ctrl+.`) drops its backlog too — stop means stop. You can also drop a single
queued message with the `✕` beside it.

---

## The tool set

Everything the agent can do is a tool. There are about 200 built in. These are the ones you'll meet first:

**System & files**
- `run_command` — run a shell command and return its output
- `read_file`, `write_file`, `list_dir` — work with files
- `system_info` — a snapshot of the machine
- `open_app` — open a file, app, or URL on the host
- `notify` — desktop notification

**Web & reports**
- `fetch_url` — fetch a web page or API as text
- `save_report` — write a formatted report to your workspace (optionally deliver to Telegram)

**Memory & knowledge**
- `remember`, `recall`, `forget` — memory, with two scopes: `user` (durable, all conversations)
  and `session` (this conversation only)
- `kg_add`, `kg_query` — structured knowledge graph
- `update_soul` — evolve the agent's persistent identity (a person says yes every time)
- `read_app_data` — read the data stored inside a built app

**Team & delegation**
- **@mentions** — in any chat surface (Agent Chat, Telegram, TUI) type `@name your task` to
  address a subagent directly; it runs inside the chat, streaming its steps, and the run is
  tracked in the Team app's Observability tab
- `delegate` — hand a focused subtask to a specialist subagent (own model, tools, budget)
- `department_task` — give a task to one of your company's departments
- `create_flow`, `run_flow` — draft a mission with a team of its own, and run one

**Building & configuring the OS**
- `create_app` — build a UI app that appears on the desktop
- `pin_widget` — pin an app to the desktop as a live widget
- `configure_agentos` — change its own name, the default model, the step limit and memory settings. Autonomy, permissions, the sandbox, MCP servers and channels are yours, in Settings
- `add_mcp_server` — connect an external tool "channel"
- `manage_models` — list, download, or remove local Ollama models

**Skills & automation**
- `use_skill`, `save_skill`, `delete_skill` — reusable procedures
- `schedule_task` — recurring background jobs

**Host desktop**
- `launch_native_app` — launch any installed application
- `system_control` — volume, mute, and open native settings panels

**Communication**
- `telegram_send` — message your paired Telegram chat

**Self-extension**
- `read_source`, `develop_agentos`, `restart_agentos` — read and modify Bento's own source code (an admin says yes every time, and the gate's own modules, tests of them and the page can't be written this way at all)
- `snapshot_os` — save a restore point of the whole system

Plus every tool from any connected **MCP server**, which appears as `mcp_<server>_<tool>`.

You can drive all of these from plain chat: *"add the github channel," "pull qwen2.5:14b," "set volume
to 30," "save a skill for our release process," "build me a habit tracker."*

### How many of them the model sees at once

There are about 200 built-in tools, and what describes them to the model is roughly 33,000 tokens. They go
with every call. A cloud model has room for that. A local model at the default `ollama_num_ctx` of `24576`
doesn't, so give it a bigger window or set `tools.scope` to `auto`.

That is the argument for narrowing the list, and Bento can do it — but **it ships off**,
because the argument lost to the measurement. This was `bento eval` on one machine's local model when there
were 90 tools, same cases, only the setting different:

| `tools.scope` | passed | median case |
|---|---|---|
| `all` (default) | 21/22 | 9.9s |
| `always` | 19/22 | 8.0s |

Narrowing made each step cheaper and the agent slightly worse, twice running. Small sample,
but nothing in it justified turning this on for everyone. Set `tools.scope: "auto"` to narrow
only when the schemas would eat a real share of the window (the decision reads the configured
window, never the model's name — a 128k local model is treated as the large model it is), and
check it against your own model with the harness.

When narrowing is on, the model always sees a core set (files, shell, memory, reports),
anything the request itself points at, and anything this turn has already used. It is *told*
what it cannot see, and `find_tools("send a telegram message")` puts the matches on the table
for its next step — tool sets are rebuilt each step, so a miss costs one step, not the turn.

| setting | meaning |
|---|---|
| `tools.scope` | `all` (default, never narrow) · `auto` (narrow on a tight window) · `always` |
| `tools.budget` | how many tools to offer when narrowing (default 30). The tools your words match always get four places on top of the ones every turn keeps |
| `tools.window_share` | narrow once schemas exceed this share of the window (default 0.28) |
| `tools.cloud_context` | assumed window when the provider does not tell us (default 128000) |

`find_tools` is offered either way: a model that cannot spot the right tool in a list of
two hundred can now ask for it in plain words instead of telling you the OS cannot do it.

---

## Asking the OS about itself

The manual you are reading is in the agent's retrieval index, so a question about how *this
build* behaves is answered from these pages rather than from the model's memory of some other
project. The Docs app has an ask box on top of every page:

![The Docs app answering a question about this OS, with the answer grounded in the manual](screenshots/docs-ask.png)

It is **agentic retrieval, not a one-shot lookup**: the agent calls `search_docs`, reads what
comes back, and searches again with better words when the first pass misses — because a real
question ("why did my scheduled flow stop delegating?") is usually answered by two or three
pages that no single similarity search returns together. The reply names the page it used, so
the answer is checkable against the thing it came from.

`search_docs` is an ordinary tool, so the agent reaches for it in any conversation, not only
in the Docs app. If the manual genuinely does not cover something, it says so rather than
filling the gap from memory.

> One limitation, stated plainly: when your brain is an **agent app** such as Claude Code
> (Settings → AI providers), it answers with *its* tools, and `search_docs` is not
> among them. The Docs ask box is grounded only when the built-in agent is answering.

## Safety

Bento is designed to give the agent real power without letting it surprise you.

### Autonomy levels
| Level | Behavior |
|---|---|
| Paranoid | only reading runs on its own; everything else asks, even a remember or a shell `ls` |
| Balanced | safe actions run; anything that modifies the system asks for one-click approval. In a chat, code and commands run without asking when they can run in the sealed sandbox and don't read as destructive |
| Full | everything runs without prompting, except the few steps confirmed every time |

In a chat these are the modes **Ask**, **Auto** and **Don't ask**, and each chat can have its own (`bento mode`).

Destructive commands (wiping the disk, `mkfs`, `shutdown`, fork bombs, …) are **hard-blocked at every
level**, including Full.

### Policies
**Permissions → Rules → Word patterns** (once an app of its own called Policies) lets you set standing rules matched against `<tool> <command>`:
- **allow** rules run matching actions without asking,
- **deny** rules block them outright (deny always wins over allow).

Patterns use `*` wildcards, e.g. `run_command git *`. An approval card can offer **Remember** for
this chat, an hour or always. That writes a permission for the agent that asked and nobody else, and
**Permissions → Rules → What you said yes to** lists every one.

### Folder sandbox
With `bubblewrap` installed, the agent's shell and file tools — and the Terminal — are confined to a
single folder (default `~/AgentOS`). The rest of the filesystem is read-only and other home files are
hidden. Toggle it in **Settings → Executors → The machine’s own limit**.

### Snapshots
Take a restore point before risky changes from the **Snapshots** app. The agent also snapshots
automatically before modifying its own code. Restoring rolls back settings, data, and source, then
restarts.

---

## Memory, knowledge & soul

- **Memory (◈)** — two tiers, both injected into every turn and fully manageable in **Profile → Memory**:
  - **User memory** — durable facts about you and your machine, shared across all conversations.
    Press one to put it right, to always keep it in mind (it's heard first), or to forget it.
  - **Session memory** — the working context of one conversation (goals, decisions, constraints).
    It is injected only into that conversation and deleted with it. Press one and Keep for good
    makes it a user memory.
- **Auto-learn ()** — after every chat turn a background pass mines the exchange for user
  memories, session memories, and knowledge-graph facts, so memory and the knowledge base
  populate themselves — no `remember` call needed. It also applies **corrections**: a fact you
  contradict gets rewritten, a fact you withdraw gets deleted (pinned memories are immune).
  Toggle it in Profile → Memory, or point it at a small fast model via `memory.model` in config.
- **Semantic recall** — memories are embedded with a local Ollama embedding model
  (auto-detected; install one with `ollama pull nomic-embed-text`). When memory outgrows the
  injection budget, the most *relevant* memories for the current message are injected, and
  `recall` finds facts by meaning, not just keywords.
- **Housekeeping** — a background maintenance loop (and the Tidy button) embeds new
  memories, rolls idle conversations' session memory up into durable user memory, and merges
  duplicate knowledge-graph entities ("Ada" / "ada lovelace").
- **Profile ()** — one page showing everything the agent knows about you: stats, user
  memories, graph facts, and soul, with links to manage each.
- **Knowledge Graph ()** — how the people, companies, projects, tools and places you work with
  connect, in **Profile → Graph** (see [The knowledge graph](#the-knowledge-graph) below). Each turn
  hears the facts that name something in your message, then the newest.
- **Soul ()** — a persistent identity/personality file injected into every conversation. You can
  edit it directly, and the agent can refine it over time as it learns about you.

Clearing a conversation (the button, or "clear session") wipes just that conversation; your
user memory, graph, and soul persist. Deleting a conversation also deletes its session memories.

### The knowledge graph

![Profile → Graph: people, organisations, tools and places in their colours, how they connect on small labels, and what the colours mean beside it](screenshots/kg-graph-desk.png)

**Profile → Graph** draws every fact as a dot and a line, coloured by what each thing is, and says
the same in words beside it. Search finds a name or a relation and keeps what it joins, so "ada"
shows Ada, where she works and what that company sells. Tap a dot to see its facts, take a wrong one
back, or ask your agent about it. **List** shows every fact with where it came from (learned in a
chat, filled in from your memory, added by you or by an agent). **Show your setup** adds your
companies, departments, people and projects, drawn hollow: they're read from those records each time
and never written into the graph.

![The graph searched for "ada", with Ada tapped: her three facts beside the drawing, each with Take back](screenshots/kg-selected-desk.png)

How it fills:

- **After each chat.** Auto-learn keeps the facts you told it. A chat that read a web page or ran a
  command learns only from your own words in that turn: the reply may carry what the page said, and a
  planted fact would speak in every later answer.
- **From your memory.** **Fill from memory** reads what is remembered but not in the graph yet, 30
  memories at a time with one model call, and files each fact in the space its memory is in. The
  maintenance loop does it too, every half hour. Each memory is read once.
- **By hand.** **Add a fact**, or ask your agent (it has `kg_add`).

A project's **Knowledge** tab draws that project's own graph. `bento kg`, `bento kg search WORDS`,
`bento kg fill` and `bento kg forget ID` do the same from a terminal.

### Where each of them reaches

The same reading is used everywhere your own agent answers, whichever AI is behind it.

| Where you talk | Soul | Your memory | This chat's notes | Knowledge graph | Earlier turns |
|---|---|---|---|---|---|
| Chat, the prompt bar, the Office's chat | yes | yes | yes | yes | yes |
| The same, when the brain is an agent CLI (Claude Code, Antigravity CLI, Codex) | yes | yes | yes | yes | its own session, plus any turn it didn't see |
| Telegram and WhatsApp | yes | yes | yes | yes | yes, per phone session |
| An app's side panel | yes | yes | yes | yes | yes, one thread per app, plus the app's code and how it is running |
| A schedule | yes | yes, read only | no | yes | no, each run starts fresh |
| A specialist handed a piece of work | its own | yes | the thread it was called from | on request | the task it was given |
| A linked team's task | no | no | no | no | no |
| A [Zero's](zero.md) chat, answered on its hub | the Zero's own | the Zero's own section | no | the Zero's own section | yes |
| An [incognito chat](chat.md#incognito) | no | no | its own turns | no | yes |
| A goal Bento works on, each time it thinks | the company's principles | what is pinned and what fits the goal | no | what fits the goal | its own record |
| An app's own AI (`appLLM`, `appChat`) | no | no | no | no | only what the app sends |

- Memory is searched for what fits your message. When there are more than twenty-four memories, pinned
  ones always go in, then those that share your words, then the closest in meaning, then the newest.
- What Bento knows about you is said before its own rules, and is never left out for lack of room. When something
  has to go, a whole part of the rules goes, and Logs says which.
- **See it for yourself.** ⌖ X-ray under an answer has *What it was told*. In a terminal,
  `bento context "When do invoices go out?"` lists each part and its size, and `--all` prints the text.
- After each turn a small pass keeps what was worth keeping: facts about you, facts about the
  project you're in, this chat's working notes, and links for the graph. It also corrects a memory
  you contradicted.
- In a company, what is about that business stays with it, and what is about you goes with you
  into every company.
- A linked team's task gets none of it on purpose: it is somebody else's question.

---

## Skills

Skills are reusable procedures — house rules, runbooks, how-tos. The agent sees the list of skills
and loads one when relevant. Manage them in the **Skills** app: write one directly, or install from
a git repository or a raw Markdown URL. The agent can also save skills itself when you teach it a
process.

---

## Scheduler & jobs

**Missions** (once an app of its own called Scheduler) runs recurring background **jobs** — a prompt executed on a schedule (interval,
daily, or once). A job runs headless and is told to deliver its result: save a report and/or message
you on Telegram. Create one from the app, or just ask: *"every morning at 9, summarize my calendar
and send it to Telegram."*

At **Balanced** autonomy, jobs stay read-only unless you approve; run **Full** (or add a policy) for
jobs that need to write files or take other actions unattended.
