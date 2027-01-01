# Configuration

Most settings are managed visually in **Settings**, but everything is stored in a single JSON file
you can also edit directly.

---

## Files & locations

| Path | Contents |
|---|---|
| `~/.agentos/config.json` | the machine's settings, and yours too on a machine with no accounts (below) |
| `~/.agentos/users/<id>/config.json` | one account's own settings, on a machine with accounts |
| `~/.agentos/agentos.db` | SQLite: conversations, memory, tasks, apps, app data, logs, knowledge graph, skills, snapshots metadata |
| `~/.agentos/soul.md` | the agent's persistent identity |
| `~/.agentos/wallpapers/` | generated wallpapers (the gallery) |
| `~/.agentos/snapshots/` | restore points |
| `~/AgentOS/` | the agent's working directory / sandbox root (reports in `~/AgentOS/reports/`) |

Override the config/data location with the `AGENTOS_HOME` environment variable.

---

## Choosing the brain

Who answers and what it runs on is **one** choice, made in Settings → AI
providers (or the brain and model beside the message box, or `set_engine` in chat if you
are an admin). The first select is the executor — a local provider, a cloud
provider, or another agent already installed on this machine — and the second
lists only the models that executor can actually run:

| Executor | What it is | Models offered |
|---|---|---|
| Ollama | local models on this machine | whatever is pulled |
| Anthropic / OpenAI / Google / OpenRouter / DeepSeek / Moonshot / Groq | cloud APIs, billed per token. Groq and Google also have a free allowance | pinned + whatever the provider lists |
| llama.cpp / LM Studio / vLLM | the `custom` OpenAI-compatible base URL | whatever you pinned |
| Claude Code | Anthropic's CLI answers the turn, on your subscription | `opus`, `sonnet`, `fable`, `haiku` (always the newest), a version such as `claude-opus-5-5`, or its own default |
| Antigravity CLI / Codex | another installed agent answers the turn, on your Google or ChatGPT account | a short list for each, or its own default |
| Hermes / OpenClaw | detected only: Bento cannot drive them yet, and a turn to one is refused in a sentence | — |

Picking a provider writes `engine: "aria"` and `default_model`; picking an agent
writes `engine` and that executor's own `model`. Each remembers its own model, so
switching away and back does not lose the choice. An executor that is not
installed is still listed, with the reason and — where Bento knows a truthful
command — an install button in Settings → AI providers → Installed agents.

## `config.json` keys

Each key belongs to the machine or to an account. On a machine with accounts, an account's keys are in
its own file, so each person has their own. Only an admin changes the machine's. With no accounts they
are all in one file. Most have a screen, which is the easier way to change them. `bento config KEY` and
`bento config KEY VALUE` read and change the machine's file.

Passwords, tokens and keys aren't written here. The file holds a `vault:` reference and the value is in
[the vault](vault.md).

### What is allowed: the machine's

| Key | Meaning |
|---|---|
| `security` | What the gate does in every chat and mission. `taint` is what a turn may do after reading something from outside: `ask` (the default, holds risky steps for you even at full autonomy), `strict` (refuses them) or `off`. See [security.md](security.md#the-taint-ceiling-what-a-fetched-page-is-allowed-to-cause). `audit_fail_closed` refuses a step that can't be written in the ledger, and is off by default. `fetch_allow` lists addresses on your own network a fetch may reach. `rate_limits` and `sustain_limits` change how fast an agent or app may call before it is held. Settings → Permissions |
| `sandbox` | `{ enabled, root, folders, strict }`: the folder jail and the folders shared with each account (see [below](#the-sandbox)). `strict` hides the rest of the disk from commands, and is off by default. Settings → Executors, and `bento oversight strict on` |
| `policies` | a list of `{ action: "allow"｜"deny", match: "pattern *" }` rules (see [below](#policies)) |
| `remote` | `{ enabled, bind, pass_hash, pass_salt, session_days, trust_loopback, allowed_hosts }`: reaching this desktop from another device. Off until a person turns it on with a passphrase or an account. Only a hash of the passphrase is kept. System Settings → Remote access, and `bento remote`. See [remote access](remote-access.md) |
| `handoff` | `{ enabled }`: whether a sign-in page an agent is stuck on may be offered to your phone as a link. Each link still needs your tap, and remote access has to be on. System Settings → Remote access, and `bento handoff on` or `off` |
| `oauth_clients` | this machine's own app registrations for signing in with Google and Microsoft. It ships empty. The client secret is in the machine's vault. Settings → Accounts → App registration. See [accounts.md](accounts.md) |

### What is allowed: each account's

| Key | Meaning |
|---|---|
| `autonomy` | `paranoid` \| `balanced` \| `full`: what asks you first. In a chat these read as the modes Ask, Auto and Don't ask, and each chat can have its own. Settings → Permissions, and `bento mode` |
| `ethics` | `{ own, sites, pending }`. `own` is whether deleting a lot of your own things has to be typed to confirm. `sites` are the ones you proved are yours. Settings → Permissions → Ethics, and `bento ethics` |
| `agent_profile` | which executor your lead agent works with, which is what it can reach. Settings → Agents, and `bento agents hands @agent NAME` |
| `mcp_servers` | the tool servers you connected. Store → Connectors |
| `mcp_reads` | your own word that a server's tool only reads, or that it has to ask. Store → Connectors |
| `channels` | every way a conversation reaches you, each with its settings and how far it is trusted (`posture`). Settings → Channels, and `bento channels` |
| `telegram` | `{ enabled, bot_token, owner_chat_id }`. Settings → Channels → Telegram |
| `approvals` | `off` lists the phone channels that don't get your approvals. Settings → Channels → What Bento tells you, and `bento channels approvals` |
| `github` | `{ token, username }`: the GitHub token you paste in Settings → Accounts → GitHub. It is yours alone and kept in your vault. Signing in to GitHub from Projects is separate |
| `github_keep` | the private repository your files and memory are kept in, off until you choose one. Projects, and `bento project github keep NAME` |
| `registry` | publishers and registries you trust, and who signed each app you installed. Store, and `bento registry` |
| `agent_share` | `{ enabled, peers, include }`: whether others can fetch your agent from here, and the keys you gave them. Settings → Agents → Sharing, and `bento agent host` |
| `signin` | which Google or Microsoft account you signed in with, and for what. Its tokens are in your vault. Settings → Accounts → Sign in |
| `mail`, `calendar` | the mailbox and the calendar your agent may read, and whether it may send. Passwords are in your vault. Settings → Accounts, `bento mail` and `bento calendar` |
| `voiceprint` | `{ only }`: whether only your voice wakes this machine's screen. The print is a file in your own home. `bento face print` |
| `oversight` | when your report is kept, what you are told about, and whether something refused again and again is held by itself. Oversight, and `bento oversight schedule` |
| `goal_limits` | your own limits for the goals you start from now on. Empty means Bento's. `bento mission limits --new` |

### What answers: the machine's

| Key | Meaning |
|---|---|
| `providers` | model providers: `ollama`, `anthropic`, `openai`, `openrouter`, `google`, `deepseek`, `moonshot`, `groq` and `custom`, each with `enabled`, `base_url`, `api_key` and `models`. Settings → AI providers |
| `engine` | which executor answers: `aria` (the built-in loop, running `default_model`), or another agent installed here: `claude-code`, `antigravity-cli` or `codex`. `hermes` and `openclaw` are detected and can't be driven yet |
| `executors` | settings for each installed agent, e.g. `{ claude_code: { enabled, workspace, model, tools, budget_usd, allow_source } }`. The folder and tools under `claude_code` bound all of them. `model` is the one that executor is asked for |
| `team` | `{ own_brains, talk, limits }`. `own_brains` lets an agent answer on the model pinned to it. `talk` is who may message whom: `matrix` (asks), `swarm` or `off`. Settings → Companies → Working together, and `bento team` |
| `build` | `{ model }`: the model App Studio builds with. Empty means your default. Settings → Agents |
| `image` | `{ provider, model }`: who makes pictures. `auto` takes Google, then OpenAI, then a free service. Settings → AI providers → Images |
| `video` | `{ provider, model, resolution }`: who makes short clips, and the size they are billed at. Settings → AI providers → Video |
| `pricing` | `{ "<model-glob>": {in, out} }`: USD per million tokens, over the shipped price list. A model with no match is recorded in tokens only. See [What it costs](#what-it-costs) |
| `ollama_num_ctx` | the context window every call to a local (Ollama) model asks for (default `24576`). One size for all calls, so the model is loaded once |
| `ollama_think` | `false` switches a local model's thinking off. Empty leaves it to the model |
| `max_output_tokens` | the longest answer a model may write (default `16384`) |
| `build_max_output_tokens` | the same for an App Studio build (default `32768`) |
| `first_token_timeout` | seconds to wait for a model's first word (default `180`) |
| `build_timeout` | seconds an App Studio build may say nothing before it is stopped (default `600`) |
| `steer_triage_timeout` | seconds to decide whether a message you typed mid-turn belongs to the run in flight (default `30`). After that its wording decides |

### What answers: each account's

| Key | Meaning |
|---|---|
| `default_model` | the model the built-in agent answers with, e.g. `ollama/qwen3.5:9b`. Its provider is the "executor" the picker shows |
| `brain_fallbacks` | the brains asked next, in order, when yours isn't available. Settings → Agents, and `bento brain fallbacks` |
| `twin` | your agent's other selves, each on another agent app. Settings → Agents, and `bento twin` |
| `agent_name` | what the agent calls itself (default **Bento**; a machine set up before the change keeps **Aria**) |
| `max_steps` | maximum tool steps per turn |
| `steer_queued_messages` | when you type again mid-turn, let the running turn decide whether that message belongs to the run in flight (default `true`; `false` = every queued message waits its turn) |
| `workspace` | the agent's working directory (default `~/AgentOS`) |
| `tools` | `{ scope, budget, window_share, cloud_context }`: how many of the 200 or so tools are offered per step. `scope: "all"` (default) never narrows, and `auto` narrows only on a tight context window. It was measured slightly worse on a local 9B, so it ships off. Check your own model with `bento eval` |
| `history` | `{ tool_trace, trace_chars, compact, budget_tokens, model }` — how a conversation is replayed each turn. `tool_trace` replays what earlier turns actually did; `compact` summarises turns that no longer fit the window (off = they are dropped, and you are told); `budget_tokens` 0 derives the budget from the model (`ollama_num_ctx` for local models) |
| `memory` | `{ auto_extract, model, inject_user, inject_session, inject_facts, embed_model, rollup_after_hours, kg_dedup }` — auto-learn mines every chat turn for user memories, session memories, and knowledge-graph facts, and applies corrections/retractions. `model` picks the extraction model (empty = `default_model`; a small fast model works well). `inject_*` counts control how many of each go into the system prompt. `embed_model` enables semantic recall (empty = auto-detect an installed Ollama embedding model such as `nomic-embed-text`). `rollup_after_hours` distills idle conversations' session memory into user memory (0 disables). `kg_dedup` periodically merges duplicate graph entities |
| `ollama_windows` | `{ model: tokens }`, written by Bento. When a prompt didn't fit a local model's window, the bigger size it was given is kept here and used from then on. Delete a model's line to reset it |

### Your desk and your work: each account's

| Key | Meaning |
|---|---|
| `setup_complete` | whether your setup is finished. `bento setup --again` walks it again |
| `persona` | what you said you do (founder, coder, consultant). It orders the missions offered first |
| `desktop` | your theme, the run mode (`mode`), and when the Bento session locks (`idle_lock_secs`) and turns the screen off (`idle_screen_off_secs`). Settings → Appearance, and `bento session mode` |
| `widgets` | the widgets pinned to your desktop |
| `stage` | `{ big, app }`: whether answers are offered as pictures, and which app shows them. Settings → Appearance, and `bento stage big` |
| `office` | how your Office looks and who sits where. Settings → Appearance → Office, and `bento office` |
| `company`, `companies` | the company you have open, and your other ones. Settings → Companies, and `bento company` |
| `brief` | `{ times, days, summary, telegram }`: when your Brief comes, and whether it goes to your phone. The Brief, and `bento brief schedule` |
| `phone_news` | what Bento tells you on your phones, and what you muted. Settings → Channels → What Bento tells you, and `bento channels news` |
| `selfcheck` | `{ on, at, model, review }`: the nightly check of itself. Brief → How I'm doing, and `bento self` |
| `suggest` | `{ on, per_day }`: whether Bento suggests things, and how many a day. Brief → Suggested, and `bento suggest` |
| `next` | `{ think }`: whether Home may draft a plan for what's next with the AI |
| `device_alarms` | the alarms you watch your devices for. Devices, and `bento network alarms` |
| `device_escalation` | who is called about an alarm nobody acknowledged, and when. Devices, and `bento network alarms call` |
| `device_companies` | which of your companies each machine is shown under. It gives no permission. `bento network company` |

### The machine itself

| Key | Meaning |
|---|---|
| `port` | server port (default `8321`) |
| `profile` | `auto`, `full` or `lite`: how much is kept in memory and for how long. Settings → System, and `bento profile` |
| `retention` | `{ enabled, logs_days, events_days, usage_days }`: how long logs, run events and usage are kept. `0` keeps them. The ledger and your own work are never removed by it |
| `updates` | `{ enabled, repo, branch, check_interval_hours, skipped }`: where updates come from and how often to look (see [below](#updates)). Settings → System → Version, and `bento update` |
| `locale` | `{ language, country, timezone, city, units, clock }`. An empty one is read from the machine. Settings → Locale |
| `input` | keyboard and touchpad settings for the Bento session. System Settings → Keyboard & Mouse |
| `displays` | the layout of each screen in the Bento session. System Settings → Displays |

The agent's `configure_agentos` tool reaches only its own
name, `default_model`, `max_steps` and the `memory` numbers: security, permissions and channels
are yours, in Settings. If you edit the file by hand, restart the service
(`systemctl --user restart agentos`).

---

## Providers

Each provider entry looks like:

```json
"anthropic": {
  "enabled": true,
  "base_url": "https://api.anthropic.com",
  "api_key": "vault:provider.anthropic.api_key",
  "models": ["claude-opus-5-6", "…"]
}
```

`ollama` needs only a `base_url` (default `http://localhost:11434`) and discovers models
automatically. A key you type here is moved into the machine's vault when Bento next saves or starts.
API keys can also come from environment variables — see [Models](models.md).

---

## The sandbox

```json
"sandbox": { "enabled": true, "root": "", "folders": [], "strict": false }
```

When enabled, the agent's shell/file tools and the Terminal are confined to `root` (defaults to the
workspace). Outside that folder the filesystem is read-only and every home is hidden. If `bubblewrap`
cannot start here, file tools stay confined and each command asks you first
([details](security.md#containers-and-a-sandbox-that-cannot-start)). Turn it on/off and set the folder in
**Settings → Executors → The machine’s own limit**.

A command can still read the parts of the disk that aren't a home, such as `/opt` and other drives. `strict`
leaves it only its folders and the system's own programs and settings. It needs `bubblewrap`. Turn it on in
Oversight → Exposure or with `bento oversight strict on`.

### Safe folders

`folders` is the list of **other** places the agent may work. The jail has one root and that root is
the workspace, which is not where your data lives — so "summarise last quarter's invoices" used to
begin with copying them into the workspace first. A share names the folder, how much access it
carries, and who it is for:

```json
"folders": [
  { "path": "/data/reports", "mode": "rw", "users": ["ada", "bob"] },
  { "path": "/srv/archive",  "mode": "ro", "users": [] }
]
```

- **`mode`** — `rw` (read and write) or `ro` (read only). An unrecognised value narrows to `ro`: a
  typo must never be the thing that grants write access.
- **`users`** — the accounts it is for. Empty means everyone, which is also what a single-user
  machine always sees.
- A bare string (`"/data/reports"`) is the older flat list and still means **everyone, read-write**,
  so a config written before shares existed is not quietly narrowed.
- The same folder listed twice keeps the **first** entry, so a later, wider line cannot silently
  upgrade an `ro` share to `rw`.

Sharing is an **admin** act — `sandbox` is a machine setting, and `/api/config` already refuses a
non-admin the whole key.

From a terminal, which is where a server's data folders usually have to be opened up:

```
bento folders                                             # what is shared, and with whom
bento folders add /data/reports --mode rw --users ada,bob
bento folders add /srv/archive  --mode ro                 # everyone, read-only
bento folders remove /srv/archive
```

From the **Users** app, or with `bento folders`, one share per line as `mode who path` — the path comes
**last** and takes the rest of the line, which is the whole reason for that order: a mode and a user
list never contain a space, and a folder very well may.

```
rw * /data/reports
ro ada,bob /srv/My Archive
```

A share is **the AI's access**, not only yours: these are the folders the agent's own tools reach —
`read_file`, `write_file`, `list_dir`, the git tools — as well as `run_command` and the Terminal.
`mode` is enforced in all of them (a read-only share is bound `--ro-bind` in the jail), because a
folder `write_file` refuses and `run_command` writes to is a setting that lies.

On a machine with accounts it is **scoped per account**: the agent gets exactly the acting account's
shares, resolved from the same `users.current()` contextvar as everything else — so a scheduled job
running at 08:00 sees its owner's folders, not the machine's. See
[Users → Safe folders](users.md#safe-folders-the-agent-working-outside-its-own-home).

Two entries are always refused, and `bento doctor` names any that are:

- **`/`** — naming the whole machine would switch the jail off while the toggle still read *on*. If
  that is what you want, turn the jail off and it will say so.
- **Anything holding the accounts** (`~/.agentos/users`, a home inside it, or any directory above
  it). A share can name any account, so a line here would undo the isolation that keeps one account's
  memory and credentials away from another's. See
  [Users](users.md) and [Tenant isolation](design/tenant-isolation.md).

A folder that does not exist is refused too, with that reason — a mistyped path that was silently
dropped looks exactly like a folder the agent is refusing to use.

---

## Policies

```json
"policies": [
  { "action": "allow", "match": "run_command git *" },
  { "action": "deny",  "match": "run_command *rm -rf*" }
]
```

Patterns use `*` wildcards and are matched against `<tool> <command-or-args>`. **Deny wins** over
allow, and hard-blocked destructive commands stay blocked regardless. Manage these in **Permissions → Rules → Word patterns**.

An approval card doesn't write one of these. Its **Remember** writes a permission for the agent that asked
and nobody else.

---

## Autonomy & steps

- `autonomy` controls what asks first: `paranoid` asks for everything but reading, `balanced`
  for risky actions, `full` runs them. Destructive commands are always blocked.
- **A chat can have its own mode.** Ask, Auto and Don't ask stand in for `paranoid`, `balanced` and `full`
  in that chat. In Auto, which is the default, code and commands run without asking in the sealed sandbox,
  unless they read as destructive. Where they can't be sealed, they ask.
- `max_steps` caps how many tool steps the agent takes per turn (a safety limit against loops).

- **Starting another agent asks once per agent**, at `paranoid` and `balanced`, whatever the
  risk table says — `delegate` is not a "risky command", it is a second actor with its own
  model and its own spending. At `full` it does not ask, and neither does Swarm for your own specialists. See
  [Agents that start agents](security.md) for what the approval covers and how it is
  remembered.

---

## Updates

`agentos/VERSION` is the one place a version is written. The package reads it, and the
update checker compares against the same file published on `master`. A test fails if
`pyproject.toml` disagrees. `bento version bump [patch|minor|major]` moves both,
together with the changelog heading. CI refuses a change that ships without a bump, and
bumps a direct push that forgot (see [installation](installation.md)).

```jsonc
"updates": {
  "enabled": true,             // check automatically. Installing is NEVER automatic.
  "branch": "master",
  "check_interval_hours": 24,
  "skipped": ""                // a version you said no to; cleared if you re-enable checks
}
```

When a newer version exists you get a card: **Update now · Later · Skip this version**.
There is deliberately no "install automatically" setting for this machine. An agentic OS that could
replace its own code unattended is a different product from the one you agreed to run —
the consent model in [security](security.md) would mean little if the code implementing
it could rewrite itself overnight. A hub can set the Zeros it set up to update by themselves, and then they
take only a signed release ([Zero](zero.md)).

Installing does four things in order, and refuses rather than guessing:

1. **Pull** `origin/<branch>`, fast-forward only. Refused if the checkout has uncommitted
   changes (it would land on top of your work) or is not a git install at all — each with
   a sentence naming which. On another branch it stops too, and offers to switch to the one
   updates track.
2. **Sync dependencies**, only if `pyproject.toml` or `uv.lock` changed.
3. **Check** that the new version starts, then run a few quick tests. You can choose the whole
   suite or none. If it doesn't start, or a test the update broke fails, the checkout goes back to
   the commit it started from. A test that failed before the update too doesn't count.
4. **Restart the service, then reload every open page** — the code on disk, the running
   service and the page on screen, or you end up looking at the old shell talking to the
   new server.

`GET /api/update` reports the state (`?check=true` to look now); `POST /api/update`
installs and is **loopback-only**, for an admin — this replaces the code enforcing every other
permission on the machine, so it is not something a remote browser may start.

Your desktop survives it: which windows were open, where, and any unsent message come
back after the reload.

---

## What it costs

Every turn's tokens are recorded, per model, surface, space and conversation:

```bash
bento usage                 # the last day, by model
bento usage --days 30 --by day
bento usage --by surface    # what the phone costs vs the desk
```

Money is only reported for models that have a price. The shipped table covers the common
families and is a convenience, not an authority — it is refreshed with the model catalogue at a
release and providers change prices without telling anyone. Correct it, or price a model it does not know, with
`pricing` in `config.json`:

```jsonc
"pricing": {
  "anthropic/claude-sonnet-5": {"in": 3.0, "out": 15.0},   // USD per MILLION tokens
  "mylab/*":                   {"in": 0.5, "out": 1.5}
}
```

Local models are priced at `0` explicitly — "free" and "unpriced" are different answers, and
a turn on an unpriced model is counted in tokens and reported as unpriced rather than folded
into the total as zero. Tests & builds shows the last 24 hours; `/api/usage` serves the same
report to anything else.
