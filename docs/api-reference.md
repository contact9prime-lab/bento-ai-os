# API Reference

Bento has a REST API, five WebSockets and a set of agent tools. Everything the UI does goes through
these, and apps you build can use them too. The server listens on `127.0.0.1:8321` by default.

This page lists the routes most people need. Bento has close to a thousand. `GET /api/registry` on your own
machine lists every one of them with a line about each, along with every tool and realtime event. The
parts of Bento that aren't written out here are [listed below](#the-rest-of-the-api) with their guides.

On a machine with accounts every request needs a sign-in, from this computer too. Routes that change the
machine itself are an admin's.

---

## WebSocket

| Socket | What it carries |
|---|---|
| `/ws` | chat, approvals, builds and live events |
| `/ws/terminal` | a terminal session |
| `/ws/browser` | the shared browser: frames out, your clicks and typing in |
| `/ws/appstream` | an installed app in a window: frames out, your clicks and typing in |
| `/ws/vnc` | Remote Desktop, for the whole screen |

Each one checks where the page came from and who is signed in before it opens.

### `/ws` — chat, approvals, build & live events
The primary channel. Send:
- `{ "type": "chat", "text", "conversation_id?", "model?" }` — run an agent turn
- `{ "type": "build", "prompt", "app_id?", "model?" }` — run an App Studio build
- `{ "type": "approval", "id", "approved", "remember?" }` — answer an approval request
- `{ "type": "queue_now", "conversation_id", "id" }` — send a waiting message into the run now
- `{ "type": "queue_remove", "conversation_id", "id" }` — drop a waiting message
- `{ "type": "abort" }` — stop the current turn

It streams back events including `text_delta`, `thinking_delta`, `tool_start`, `tool_end`,
`approval_request`, `turn_end`, and build/model progress events.

### `/ws/terminal` — host shell
A PTY bridge for the Terminal app. Send `{ "type": "input", "data" }` and
`{ "type": "resize", "cols", "rows" }`; receive raw terminal output.

---

## REST endpoints

### Chat & conversations
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/chat` | one-shot agent turn: `{ text, model?, conversation_id? }` → `{ content, steps }` |
| GET | `/api/conversations` | list conversations |
| GET | `/api/conversations/{id}` | messages in a conversation |
| POST | `/api/conversations/{id}/clear` | wipe a conversation's messages |
| DELETE | `/api/conversations/{id}` | delete a conversation |

### System & files
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/system` | CPU, memory, disk, load, uptime, top processes |
| GET | `/api/files?path=` | list workspace files (sandbox-scoped) |
| GET | `/api/files/raw?path=` | fetch a file's contents |
| POST | `/api/open` | open a URL or workspace file in the host browser/app |

### Tools & registry
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/registry` | **the API registry** — self-describing list of every REST/WS endpoint, tool, realtime event and injected page global. The contract AI-built apps code against. A theme's shell runs in a sandbox with no network and cannot reach it |
| GET | `/api/tools` | list callable tools (built-in + MCP) |
| POST | `/api/tool` | run a tool: `{ name, args }` → `{ output }` (risk-gated) |

### Apps, widgets & store
| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/apps` | list / save a user app |
| GET | `/api/apps/{id}/versions`, `/{version}` | version history (every changed save is a version) |
| POST | `/api/apps/{id}/versions/{version}/restore` | roll back — restores as a new version, deployed live |
| DELETE | `/api/apps/{id}` | delete an app |
| GET | `/api/apps/{id}/page` | the app's HTML (runtime injected) |
| GET/PUT | `/api/apps/{id}/data` | the app's data store |
| GET/PUT | `/api/widgets` | list / set pinned desktop widgets |
| GET | `/api/store/templates` | curated one-click app templates |
| POST | `/api/store/install` | install a template |

### Memory, knowledge, skills, soul
| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/memories`, PUT/DELETE `/{id}` | memory. GET filters: `?scope=user\|session`, `conversation_id`, `q`. POST: `{content, scope, conversation_id, pinned}`. PUT: `{content, pinned, scope}` — scope `user` promotes a session memory |
| GET/POST | `/api/kg`, DELETE `/api/kg`, DELETE `/api/kg/nodes/{id}` | knowledge graph |
| GET | `/api/knowledge/status` | memory/KG counts, embedding model, auto-learn state |
| POST | `/api/knowledge/maintain` | run maintenance now: embed memories, roll up idle sessions, dedup the graph |

### Fabric (subagents & flows — the control plane)
| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/subagents`, DELETE `/{id}`, POST `/{name}/run` | subagent definitions + fire a test run |
| GET | `/api/fabric/runs`, `/api/fabric/runs/{id}` | run history; detail includes step runs + events (heartbeats, steps, faults) |
| POST | `/api/fabric/runs/{id}/cancel` | control → data plane: abort a run and its steps |
| GET | `/api/fabric/observability` | faults / performance / tokens per data plane, incl. the main agent; live heartbeats |
| POST | `/api/plane/llm` | model plane: run a completion through the control plane's provider config (the surface L1+ workers call over mTLS) |

### Flows (a master orchestrator as the control plane — [design](design/flows.md))
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/flows` | every flow with its triggers (webhook URLs included) and the grants its definition wrote |
| POST | `/api/flows/draft` | compose from a sentence and create it **disabled**, so it appears as a card holding no permissions |
| POST | `/api/flows/compose` | compose from a sentence, or revise one (`current`) — writes nothing |
| POST | `/api/flows/{name}/enable` | `{"enabled": true\|false}` — enabling is what grants permissions and arms triggers |
| POST | `/api/flows/{name}/discard` | throw a draft away, including agents it created that nothing else uses |
| GET | `/api/flows/runs` | every flow execution, newest first, `?flow=` to filter — delegations, agents used, failed steps, duration |
| POST | `/api/subagents/compose` | draft or revise one specialist from a sentence — writes nothing |
| POST | `/api/flows/preview` | what saving this definition *would* grant — writes nothing |
| POST | `/api/flows` | create/update: validates, saves, reconciles grants and triggers, returns a report |
| DELETE | `/api/flows/{name}` | delete; its triggers stop and its definition-sourced grants are revoked |
| POST | `/api/flows/{name}/run` | start it; returns `run_id` **synchronously** so the caller can subscribe to its events |
| GET | `/api/flows/runs/{id}/board` | the blackboard index (no artefact contents) |
| GET | `/api/flows/runs/{id}/artifacts/{handle}` | one artefact in full |
| POST | `/api/hooks/{flow}/{trigger_id}` | inbound webhook. Per-trigger secret (`?k=` or `X-AgentOS-Hook-Secret`), cooldown enforced before the body is read, 64 KB cap, run is tainted. **Outside the remote-access gate** |
| GET | `/api/fabric/approvals` | what is paused waiting for a person (this is what makes the TUI/CLI first-class) |
| POST | `/api/fabric/approvals/{id}` | answer one: `{"approved": true, "remember": false}` |

### Quarantine (what the OS stopped, and why)
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/quarantine?history=` | what is held now — principal, reason, evidence — and past release decisions |
| POST | `/api/quarantine/{id}/release` | `{"mode": "once"\|"forever"\|"deleted"}` — the choice and who made it are logged |
| POST | `/api/apps/{id}/resume` | start a stopped app again (its rate history is forgotten, or it would trip immediately) |

Reachable as the **Quarantine** app (its own icon, not only the Permissions tab — nobody
whose app just went quiet thinks to look in the policy console), and from a terminal:

```
bento quarantine list                          # what is held, with the numbers
bento quarantine history                       # past decisions, including exemptions
bento quarantine release <id> --mode once      # once | forever | deleted
```

The CLI exists because a hold you cannot lift is worse than no hold: before it, an app
stopped on a headless box could be seen in the logs and never released.

### Docs & setup
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/docs`, `/api/docs/{file}` | the bundled manual (markdown) — powers the Docs app and TUI tab 8 |
| GET | `/api/setup` | wizard state: first_run flag, detected Ollama models, provider/key status, autostart state |
| POST | `/api/setup` | apply wizard choices `{agent_name, autonomy, default_model, providers, autostart, open_at_login}`; autostart installs the launcher + systemd user service (+ boot-time linger where allowed) |
| POST | `/api/setup/reset` | factory reset `{confirm: true}` — wipes all data + config, deletes the soul, re-arms the wizard |
| GET/POST | `/api/skills`, DELETE `/{id}`, POST `/api/skills/install` | skills (incl. git/URL install) |
| GET/PUT | `/api/soul` | the agent's identity file |

### Scheduler, logs, analytics
| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/tasks`, PUT/DELETE `/{id}` | scheduled jobs |
| GET/DELETE | `/api/logs` | activity logs |
| GET | `/api/analytics/tokens` | token totals from turn logs, by model and by day (last 1000 turns) |
| GET | `/api/usage` | the cost ledger: `?days=&group=model\|day\|surface\|kind\|conversation\|space` → tokens **and** money, with unpriced turns reported separately |
| GET | `/api/evals` | behavioural eval cases + the last run |
| POST | `/api/evals/run` | run the evals: `{ models?, cases?, tags?, network? }` → report (one run at a time) |

### Models & appearance
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/models` | available models across providers |
| GET | `/api/models/manage` | installed Ollama models, running models, GPU |
| POST | `/api/models/pull` | download a model (background, progress via `/ws`) |
| DELETE | `/api/models/{name}` | remove a model |
| POST | `/api/wallpaper/generate` | generate a wallpaper from a prompt |
| POST | `/api/wallpaper/system` | adopt the host wallpaper |
| GET | `/api/wallpapers`, `/{id}`, POST `/{id}/set`, DELETE `/{id}` | wallpaper gallery |
| GET | `/api/avatars` | every character (you, your agent, each specialist) with its recipe, version and description, plus the palette the editor offers; generates any that are new |
| GET | `/api/avatar.png?key=&frame=&crop=face&sheet=1&scale=` | a character as a PNG: one frame, the face, or the four-frame sheet; `recipe=<json>` in place of `key` paints a character from ANOTHER team (held to the closed set) |
| POST | `/api/avatars/{key}/design` | `{"description"}` — design a character from words: the machine's model picks from the closed set (invented values are left out and listed in `dropped`); with no model answering, the palette's words are matched and `how` says `words`. Applied at once; `previous` is what Undo PUTs back |
| PUT | `/api/avatars/{key}` | change part of a character (`skin`, `hair`, `style`, `shirt`, `outfit`, `pants`, `glasses`, `blush`) — the closed set only; 400 names the choices |
| POST | `/api/avatars/{key}/reroll` | a new look in the same shirt colour |
| GET/PUT | `/api/team/matrix` | who may ask whom — PUT one cell `{"from","to","effect": "allow\|deny\|ask"}` ([the team](team.md)) |
| GET | `/api/team/limits` | the team's limits (hops, budget, clarify, huddle size and rounds) with their ranges; set them through `PUT /api/config` `{"team":{"limits":{…}}}` — 400 names the range |
| GET | `/api/team/links` | this machine's name and certificate fingerprint, whether it accepts linked teams, each link with what it may ask, its standing permissions and their missions recorded here, requests waiting (`incoming`, `outgoing`) and the accounts you could ask (`others`) ([linked teams](team.md#linked-teams-your-agents-and-somebody-elses)) |
| PUT | `/api/team/listen` | `{"on": true}` opens the mTLS listener (admin only; port = server port + 1 or `team.link_port`) |
| POST | `/api/team/links/request` | ask to link: `{"address": "office.local"}` or `"ada@office.local"` to address a person there (another machine; 10 attempts per person per 10 minutes; returns the six digits to compare, and the server waits for the answer in the background) or `{"account": "bob"}` (another account here) |
| POST | `/api/team/links/requests/{id}/approve` · `/deny` | answer a request waiting here; a machine's lands in the approver's account |
| DELETE | `/api/team/links/requests/{id}` | withdraw a request you sent |
| POST | `/api/team/links/invite` | the headless alternative to a request: `{"kind": "machine"\|"account"}` — a one-time code, ten minutes; a machine invite also carries this host's certificate fingerprint |
| POST | `/api/team/links/join` | `{"invite", "label"}` — pair with the machine that invited you (the fingerprint is checked before the code is sent) |
| POST | `/api/team/links/redeem` | `{"code"}` — link with another account on this machine, as the signed-in person |
| GET | `/api/team/chat` | Team Chat: one thread per linked team (their identity, unread count, last message) and who you appear as |
| GET | `/api/team/chat/{label}` | one conversation (marks it read; asks a linked machine for anything waiting first, six seconds at most — `?pull=0` skips that) |
| POST | `/api/team/chat/{label}` | `{"text"}` — write to that team's people; `delivered` false with a `note` when it is kept for later or refused |
| PUT | `/api/team/chat/{label}` | `{"muted": true}` — refuse that team's messages (they are told so); audited |
| PUT | `/api/team/me` | `{"name"}` — the name you go by in messages, on a machine without accounts |
| DELETE | `/api/team/links/{label}` | end a link and revoke every cell that named it (both sides for an account link) |
| GET | `/api/team/links/{label}/roster` | ask the other side who is on its team |
| PUT | `/api/team/links/{label}/access` | `{"theirs_may_ask": [agents], "mine_may_ask": bool}` — the link's cells |
| GET | `/api/team/links/{label}/standing` | what that team may have your agents change without a person, the actions and tools that can be standing, and `applies`/`note` (not in use under strict or off) ([standing permissions](team.md#standing-permissions-saying-yes-ahead-of-time)) |
| POST | `/api/team/links/{label}/standing` | `{"agent", "action": "fs.write", "scope": "~/shared", "days": 30}` — one agent, one action, one folder or tool; a 400 with the sentence for what can never be standing (a shell, a home, a hidden folder) |
| DELETE | `/api/team/links/{label}/standing/{id}` | revoke one |
| GET | `/api/team/links/{label}/missions` | that team's missions that use your agents, as recorded here: agents, what it is for, when it runs, how many times it asked and when it last did (from the ledger), and whether you stopped it ([the other side's record](team.md#the-other-side-keeps-its-own-record-and-can-stop-it)) |
| POST | `/api/team/links/{label}/missions/{mission}/stop` · `/allow` | stop one of their missions asking your agents (a deny row), or allow it again; audited |
| PUT | `/api/subagents/{name}/brain` | pin one agent to a model (`{"model": "provider/model"}`, `""` = the machine's brain) — [the team](team.md) |

### Integrations
| Method | Path | Purpose |
|---|---|---|
| GET/PUT | `/api/telegram`, POST `/api/telegram/test` | Telegram bridge config & test |
| PUT/DELETE | `/api/telegram/chats/{id}` | enable/disable/remove a chat |
| GET/PUT | `/api/whatsapp`, POST `/api/whatsapp/test` | WhatsApp config, pairing, 24h-window state & test |
| PUT/DELETE | `/api/whatsapp/chats/{wa_id}` | allow/block/remove a number |
| GET/POST | `/api/whatsapp/webhook` | Meta's verify handshake and message deliveries (HMAC-verified; see docs/whatsapp.md) |
| GET | `/api/jobs` | job recipes, the delivery routes this machine has, and what is already running |
| POST | `/api/jobs/preview` | what installing a job WOULD grant — writes nothing |
| POST | `/api/jobs` | install a job (a flow with its clock and grants) |
| POST | `/api/jobs/{name}/run` | run one now |
| GET/PUT | `/api/mcp` | MCP servers status & config |
| GET | `/api/openclaw/plugins` | OpenClaw plugins here — or `available:false` plus the sentence saying why not |
| GET | `/api/openclaw/plugins/search?q=` | ClawHub, through OpenClaw's own search |
| GET | `/api/openclaw/plugins/{id}` | the consent screen: scan, source, history, and what enabling would grant |
| POST | `/api/openclaw/plugins/install` | install one — it lands DISABLED. `force` is the user vouching for an untrusted source |
| POST | `/api/openclaw/plugins/{id}/enable` | on (writes the grants) or off (revokes them) |
| POST | `/api/openclaw/plugins/{id}/update` | update, re-scan, and HOLD it if it now asks for more |
| POST | `/api/openclaw/plugins/{id}/hold` | quarantine and disable it now |
| DELETE | `/api/openclaw/plugins/{id}` | uninstall and revoke everything it held |
| GET | `/api/openclaw/plugins/{id}/native` | the brief for rebuilding it out of Bento's own parts, plus the licence position for a PORT |
| GET | `/api/openclaw/plugins/{id}/verify` | check a native build against the brief it was built from |
| GET | `/api/openclaw/plugins/{id}/report` | the report: ported / outstanding / not portable with each gap's cost, ending in a proposal |
| GET | `/api/openclaw/plugins-doctor` | OpenClaw's own check, plus: does its enablement still match what was granted here? |
| GET | `/api/agent/shareables` | what COULD travel in an agent bundle — the share screen's real choices ([doc](agent-sharing.md)) |
| POST | `/api/agent/share` | build the `agentos-agent/1` bundle + its report in one computation; a leak finding refuses (409, no force) |
| POST | `/api/agent/fork/preview` | the fork consent screen: verify, TOFU, collisions, the permissions CEILING, the soul's full text |
| POST | `/api/agent/fork` | create everything DISABLED, grant nothing, overwrite nothing; soul adopted only if `adopt_soul` |
| POST | `/api/agent/mcp` | the hosted-share door: a minimal MCP server (Bearer = minted peer key; outside the remote gate) offering `agent_card` and `fetch_agent` |
| GET/PUT | `/api/agent/host` | hosting state, include choices, peers, and an honest reachability sentence |
| POST | `/api/agent/peers` | mint a peer key (shown once) — writes the `peer:<name> may agent.share` grant |
| DELETE | `/api/agent/peers/{name}` | end the arrangement: the key and its grant die together |
| GET | `/api/native/apps`, `/api/native/icon/{id}`, POST `/api/native/launch` | native app launcher |
| GET/POST | `/api/control` | sound/battery/network state; set volume/mute/open settings |

### Snapshots & config
| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/snapshots`, POST `/{id}/restore`, DELETE `/{id}` | restore points |
| GET/PUT | `/api/config` | read / update settings (API keys are masked on read) |

### The rest of the API

One line for each part, with the start of its routes. The guide explains what it does. `GET /api/registry`
has the routes themselves.

| Routes | What for | Guide |
|---|---|---|
| `/api/home`, `/api/next`, `/api/work` | what waits for you, what's next, and work in progress | [desktop.md](desktop.md) |
| `/api/goals`, `/api/goal-asks`, `/api/limits`, `/api/box` | goals, what they ask you, their limits, and the goals scene | [goals.md](goals.md) |
| `/api/pursuits` | a goal Bento works on by itself: its plan, limits and yeses | [goal-thinking.md](goal-thinking.md) |
| `/api/missions` | a mission opened up, its executor and its history | [missions.md](missions.md) |
| `/api/recordings` | flows recorded in the browser, and replaying them | [recordings.md](recordings.md) |
| `/api/brief` | the Brief and its schedule | [brief.md](brief.md) |
| `/api/projects`, `/api/site` | projects, their team, GitHub and the built page | [projects.md](projects.md) |
| `/api/github` | your files and memory kept in a private repository | [projects.md](projects.md) |
| `/api/company`, `/api/companies` | companies, departments, people and their work | [company.md](company.md) |
| `/api/office`, `/api/world`, `/api/worlds` | the Office, the Town and the World | [office.md](office.md) |
| `/api/stage`, `/api/reels`, `/api/workroom` | stories, pictures, videos and the scenes drawn while work goes on | [stage.md](stage.md) |
| `/api/scripts` | the scripts your agents keep | [files.md](files.md) |
| `/api/self`, `/api/suggestions` | what Bento can do here, its self-check and its suggestions | [self-aware.md](self-aware.md) |
| `/api/train` | datasets, training jobs and your own models | [training.md](training.md) |
| `/api/arena`, `/api/drama`, `/api/timetravel` | brains side by side, the drama reel, and going back | [arena.md](arena.md), [drama.md](drama.md), [timetravel.md](timetravel.md) |
| `/api/agents`, `/api/hands`, `/api/twin`, `/api/executors`, `/api/brains`, `/api/brain` | agents, what each can reach, other selves, and the brain | [agents.md](agents.md) |
| `/api/connectors`, `/api/ways` | connected services, and how you want work done | [integrations.md](integrations.md) |
| `/api/channels`, `/api/phone`, `/api/push` | channels, sending to your phone, and notifications | [integrations.md](integrations.md), [remote-access.md](remote-access.md) |
| `/api/accounts`, `/api/sites` | mail, calendar, sign-ins, and websites you're signed in to | [accounts.md](accounts.md), [sites.md](sites.md) |
| `/api/speech`, `/api/face`, `/api/voiceprint`, `/api/screen` | voice, hearing and this machine's own screen | [small-screens.md](small-screens.md) |
| `/api/browser`, `/api/windows`, `/api/appstreams`, `/api/terminal` | the browser, windows, apps in a window and terminals | [live-windows.md](live-windows.md) |
| `/api/spaces`, `/api/timeline`, `/api/assets` | spaces, what happened in one, and the gallery | [spaces.md](spaces.md) |
| `/api/users`, `/api/shared`, `/api/folders`, `/api/session` | accounts, shared copies, safe folders and the session lock | [users.md](users.md) |
| `/api/grants`, `/api/policy`, `/api/approvals`, `/api/audit`, `/api/ethics`, `/api/security` | permissions, the ledger, the ethics check and the watcher | [security.md](security.md) |
| `/api/seal`, `/api/vault`, `/api/at-rest` | sealed secrets, the vault and encryption at rest | [vault.md](vault.md) |
| `/api/oversight` | what works, who reaches what, holding and pausing | [oversight.md](oversight.md) |
| `/api/network`, `/api/devices`, `/api/provision`, `/api/cloudflare` | machines on your network, devices, Zeros and the relay | [network.md](network.md) |
| `/api/pool` | a community of machines | [pool.md](pool.md) |
| `/api/standby`, `/api/backup`, `/api/restore`, `/api/keep`, `/api/cloud` | standby, backups, the storage bucket and the cloud | [standby.md](standby.md), [backup.md](backup.md), [cloud.md](cloud.md) |
| `/api/remote`, `/api/tunnel`, `/api/handoff` | remote access, tunnels and sign-in links for your phone | [remote-access.md](remote-access.md) |
| `/api/update`, `/api/components`, `/api/profile` | updates, optional parts and the footprint | [installation.md](installation.md) |
| `/api/onboarding` | the steps of setup | [getting-started.md](getting-started.md) |
| `/api/trace` | one chat or run as a JSON file | [chat.md](chat.md) |
| `/api/demo` | the warehouse simulation | [warehouse-demo.md](warehouse-demo.md) |
| `/api/mcp/bento`, `/api/mcp/clients` | the door for an AI app outside Bento, and its keys | [integrations.md](integrations.md) |

The Bento session's own controls (`/api/wm`, `/api/shell`, `/api/wifi`, `/api/bt`, `/api/audio`, `/api/power`,
`/api/brightness`, `/api/nightlight`, `/api/input`) are described in
[desktop-environment.md](desktop-environment.md).

---

## Agent tools

Callable via `POST /api/tool { name, args }`, from apps via `appTool(name, args)`, and by the agent
itself. Risk level determines whether they need approval (see [Safety](agent.md#safety)). There are about
200. These are some of them:

`run_command`, `read_file`, `write_file`, `list_dir`, `fetch_url`, `system_info`, `open_app`,
`notify`, `remember`, `recall`, `kg_add`, `kg_query`, `update_soul`, `read_app_data`, `save_report`,
`create_app`, `pin_widget`, `configure_agentos`, `add_mcp_server`, `manage_models`, `use_skill`,
`save_skill`, `delete_skill`, `schedule_task`, `launch_native_app`, `system_control`,
`telegram_send`, `whatsapp_send`, `read_source`, `develop_agentos`, `restart_agentos`, `snapshot_os`, `generate_wallpaper`,
`set_wallpaper`, `set_avatar`, `huddle`, `ask_agent` (specialists only), `set_agent_brain`, `list_openclaw_plugins`, `install_openclaw_plugin`, `enable_openclaw_plugin`, `port_openclaw_plugin`, `verify_openclaw_port`, `openclaw_report` — plus every connected MCP tool as `mcp_<server>_<tool>`.

`GET /api/tools` has the whole list, MCP tools included.
