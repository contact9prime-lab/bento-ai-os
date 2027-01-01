# The permission framework: one gate for the whole control plane

Every capability in Bento — tools, MCP servers, skills, models, app data, agent
invocation — now flows through a single policy decision point (PDP). The PDP knows
**who** is asking (a principal), checks **persisted consent** (grants), and answers
`allow`, `deny`, or `ask`. It is the single source of gate of the control plane:
apps, the main agent, subagents, missions, scheduled jobs and phone turns all
route through the same decision.

## Vocabulary

- **Principal** — who is acting: `user` (the main agent acts as the user),
  `app:<id>`, `subagent:<name>`, `flow:<name>` (a mission's orchestrator),
  `team:<link>/<name>` (a linked team), `peer`, `pool` (a community machine) and
  `client:<id>` (an AI app outside Bento). (`agentos/policy.py`)
- **Action** — what kind of thing: `tool.use`, `mcp.use`, `skill.use`, `model.use`,
  `fs.read`, `fs.write`, `net.fetch`, `memory.read`, `memory.write`, `kg.read`,
  `kg.write`, `agent.invoke`, `app.data.read`, `app.data.write`. There are more for
  what deserves a decision of its own, such as `mail.send`, `browser.commit`,
  `script.run` and `device.set` (`policy.action_of`).
- **Resource** — the specific thing, fnmatch-patterned:
  `tool:run_command git *`, `mcp:github/create_issue`, `skill:webapp-testing`,
  `model:anthropic/*`, `fs:/home/x/AgentOS/*`, `net:https://api.github.com/*`,
  `agent:subagent/researcher`, `app:<id>/data`.
- **Grant** — one persisted consent rule (`grants` table in `agentos/memory.py`):
  principal + action pattern + resource pattern + effect (allow/deny) + source
  (`manifest` | `user` | `legacy` | `auto`) + note. Soft-revoked (`revoked_at`),
  so the audit trail survives. The PDP caches live grants in memory and
  invalidates on any write (`Store.grants_version`).

## Decision order (first hit wins) — `PDP.decide()`

The names are the ones `policy.STAGES` gives the steps, and the ones Permissions shows.

1. **Security hold.** A security file changed, so nothing runs until a person clears it.
2. **Paused.** A person paused every agent in Oversight, for the machine or for their account.
3. **Hard blocks.** `BLOCKED_PATTERNS` and deny Rules (Permissions → Rules), folded into
   `risk == "blocked"` by `Toolbox.risk_of`. Never overridable.
4. **Ethics.** Harm to somebody else and wiping the machine are refused. A caution, such as
   deleting a lot of your own things, is carried to the end: if the later steps would allow or
   ask, a person has to type the words.
5. **Built-in protection.** Apps, specialists, missions, peers and linked teams may never
   change the OS itself, define missions or agents, or convene a huddle. Specialists may
   never delegate further, which keeps the tree two deep (`BUILTIN_DENY`).
6. **Hands.** The agent's executor profile (`agentos/hands.py`) says which tools,
   folders, web addresses and MCP servers it can reach. A ceiling, so no grant passes it.
7. **Company folders.** A company with folders of its own holds its people, desks and
   missions to them.
8. **Channel.** A way in set to read-only refuses anything that is not safe.
9. **Outside content.** After a web page, a mail, an MCP result, a plugin tool or a
   download in the shell, a step that is not safe asks a person (`strict`: refused). It
   is judged on the tool's own risk (`base_risk`), never on what a Rule lowered it to,
   and the safe tools that write something read back later (`TAINT_WATCH`: memory, the
   graph, goals, missions, schedules, recordings, commits) count as risky here. An ordinary
   remember isn't offered. These pass it: a standing permission for a linked team, a step on
   the site the words came from, notes in a goal's own folder, a script whose exact bytes a
   person approved, code in a goal that was let work without asking, and code that runs in
   the sealed sandbox in a chat set to Auto.
10. **Speed limit.** Too many calls too fast: a specialist or a mission is steered once,
    then it is quarantined.
11. **Team matrix.** An agent's message to another is decided here in full (`agent.message`).
12. **Your rules.** Deny wins over allow. A grant may be scoped to ways in (`surfaces`), to
    one mission's runs (`source_ref` `flow:<name>`), to one conversation (`conv:<id>`),
    and may expire (`expires_at`).
13. **Default.** Nothing matched, so the kind of principal decides.
    - your agent and specialists: `paranoid` asks for anything that is not reading
      (`PARANOID_FREE`), `balanced` asks for risky steps, `full` runs them. In a chat its own
      mode stands in for these (Ask, Auto, Don't ask). In Auto, code that can run sealed and
      doesn't read as destructive runs without asking. Starting another agent asks once per
      agent below `full`, unless Swarm is on.
    - an app: the web (`net.fetch`) and a few harmless tools run (`APP_FREE_*`);
      everything else asks with a remember offer, or comes from its approved manifest.
    - a linked team, a peer, a community machine and an outside AI app are refused
      everything they weren't granted. An undecided question from a linked team is put to
      the link's owner when one of their screens is open.
    - `model.use` defaults to allow; restrict with deny grants.
14. **Always a person.** The tools in `ALWAYS_ASK` ask at every autonomy level and offer no
    remember. So do a device being set, a change to Wi-Fi or Bluetooth, typing into a program
    that is running in a terminal, and a remembered command whose script now reads as
    destructive. Code from a
    specialist asks each time too, and that one may be remembered. A rule a person wrote by
    hand, or one agreed when a mission or an app was set up, answers for an `ALWAYS_ASK`
    tool (`person_rule`, `wrote_on_purpose`).

Two more things happen around the gate. One permission asked for or refused ten times in ten
minutes is held on its own. And what a goal that works by itself would send out is kept for
the person whatever the gate said (`pursuit.held`).

`risk_of` is the risk classifier and the PDP is the decider. Every tool has a risk of
its own: `SAFE_TOOLS` names the safe ones, `risk_of` has a line for each risky one, and
anything else is risky until somebody decides otherwise (`tests/test_gate_hardening.py`
fails on an unclassified tool). A shell command is safe only when every command in the
line is on the read-only list in its read-only form (`classify_command`), and a Rule or
a grant written for one command covers that command, one at a time: `git *` does not
cover `git log; bash -c …` (`command_covered`).

## App identity

Serving `/api/apps/{id}/page` mints a runtime token injected as `window.APP_TOKEN`;
`appTool()`/`appData` send it as `X-App-Token`. The server maps token → app
principal (`_principal_of`). A request with no token acts as the signed-in user. One with a
token the server doesn't know is refused, never taken for the user (`_stale_app_token`).
Revocation doesn't need token expiry — the PDP reads live grants.

Gated surfaces: `POST /api/tool`, `GET/PUT /api/apps/{id}/data` (cross-app needs
an `app.data.*` grant; own data is always allowed), `POST /api/chat`
(`agent.invoke`, and the whole turn runs as the app principal). A middleware
backstop (`app_privilege_guard`) refuses app-originated requests to sensitive
REST (`PUT /api/config`, `PUT /api/mcp`, grants CRUD, snapshots, …). An app's page is a
sandboxed frame with no origin of its own. Any change it sends to an ordinary route is
refused as cross-origin, and so is every WebSocket.

## Consent flows

- **Runtime** (`server.request_approval`): an ungranted call raises the approval card
  for the account that asked, and only that account can answer it. The card offers
  Allow once, Deny, and Remember for this chat, for an hour, or always, each a grant
  for the one principal that asked (`PDP._offer`, written by `policy.write_remembered`
  for every surface: the card, Telegram, the terminal UI and `bento flow allow`). The
  old "Always allow" button, which wrote a Rule every app and specialist shared, is gone.
- **Install-time** (`showConsent` in the UI): manifest permissions render with
  required/optional toggles; approving writes `source=manifest` grants and
  retires any legacy grant (`/api/apps/{id}/manifest/approve`).
- **Revocation** (Permissions app → `DELETE /api/grants/{gid}`): immediate —
  the PDP reads live; open app iframes reload on revocation broadcasts.

## Manifests

Stored on `user_apps.manifest` (+ `manifest_status`: `none|proposed|approved`):

```json
{"format": 1, "name": "PR Board", "description": "…",
 "permissions": [{"action": "mcp.use", "resource": "mcp:github/*",
                   "reason": "list PRs", "required": false}],
 "prerequisites": {"mcp_servers": [{"name": "github", "transport": "http",
                    "url": "…", "headers_template": {"Authorization": "<your value>"}}],
                   "skills": [{"name": "webapp-testing", "source": "https://…SKILL.md"}]}}
```

Sources of manifests:
- **The App Builder declares one** — `create_app(permissions=…)`; the persona
  instructs it to declare every capability the app uses.
- **Auto-proposed** — `_propose_manifest`: static scan of the app HTML
  (`appTool('x')`, `appData`, `/api/chat`) plus mining of the app's own tool
  logs (logs carry `app_id` now). Historical logs predate per-app identity, so
  the source scan leads.
- **Legacy migration** — a one-time startup pass (`permissions_migrated` flag in
  config) gives every pre-existing app a *visible* legacy full-access grant and
  a proposed manifest; approving the manifest swaps legacy for scoped grants.

Subagents are governed by the same PDP (principal, built-in denies, model
restrictions, ask-remember when a human is present via `@mention`). Their
`tools` row remains the schema-shaping allow-list; we deliberately do **not**
auto-convert it to allow grants — that would auto-approve risky actions the
autonomy cap currently gates.

## Packages (distribution)

`GET /api/apps/{id}/export` → a single `*.agentapp.json`:

```json
{"format": "agentos-app/1", "manifest": {…}, "html": "…",
 "checksum": "sha256:<canonical-manifest + \n + html>", "signature": null}
```

Secrets never leave the OS: MCP prerequisites carry `env_template` /
`headers_template` placeholders only. Import is two-phase:
`POST /api/apps/import` verifies format + checksum and stages the package
(returns `install_id`, the manifest, missing prerequisites, name conflicts);
`POST /api/apps/import/{iid}/confirm` installs with exactly the accepted grants,
adds opted-in MCP servers **disabled** (the user fills in keys in Store → Connectors
first) and installs opted-in skills via the existing skill installer. One kind of server lands on: a sign-in server
Bento's own catalogue knows, which does nothing until the user signs in. `signature` is
an Ed25519 signature over the checksum (`bento registry sign`), shown on the consent
screen as verified, unsigned or bad-signature.

## Files

- `agentos/policy.py` — Principal, Decision, `action_of`, PDP (new)
- `agentos/memory.py` — `grants` table + Store methods; `user_apps.manifest*`
- `agentos/agent.py` — principal plumbing; the tool-loop gate; model gate;
  grant-aware schema filtering
- `agentos/server.py` — approval broker, `_principal_of`, privilege guard,
  grants CRUD, manifest propose/approve, export/import, legacy migration
- `agentos/fabric.py` — subagent principals; model restriction fallback
- `agentos/ui/src/js/20-permissions.js` (Permissions app), `19a-audit.js` (Ledger,
  with Check the chain), `09-websocket.js` (the approval card); built into
  `agentos/ui/index.html`
- `agentos/__main__.py` — `bento grants`, `bento audit [--verify]`, `bento quarantine`
