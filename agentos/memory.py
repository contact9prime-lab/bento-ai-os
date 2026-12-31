"""SQLite persistence: conversations, messages, long-term memories, scheduled tasks."""

import base64
import contextlib
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from . import dbcrypt
import threading
import time
import uuid
from pathlib import Path
from . import constcmp

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT,
    created_at REAL,
    updated_at REAL,
    rolled_up INTEGER DEFAULT 0, -- session memories already distilled into user memory
    origin TEXT DEFAULT 'user',  -- who started it: user | schedule | trigger | briefing | suggestion
    space_id TEXT DEFAULT '',    -- the space this conversation belongs to ('' = global)
    summary TEXT DEFAULT '',     -- rolling summary of the turns that no longer fit (history.py)
    summary_upto TEXT DEFAULT '',-- id of the last message the summary covers
    summary_msgs INTEGER DEFAULT 0,
    -- The external executor's own session id for this chat (Claude Code's
    -- --resume handle). It lives HERE, on the row, rather than in a dict on the
    -- server, for three reasons: it survives a restart, so a chat does not
    -- quietly become a stranger; it is in the per-user database, so it is
    -- isolated like everything else; and it is deleted with the conversation
    -- instead of leaking.
    exec_session TEXT DEFAULT '',
    -- The phone chat this is a session of ('telegram:<chat id>', 'whatsapp:<number>'),
    -- and the name the person gave it. A chat lists and reopens only its own
    -- (phonesessions.py); matched on this, never on the title.
    channel_ref TEXT DEFAULT '',
    channel_name TEXT DEFAULT '',
    -- How much this chat asks its person (policy.CHAT_MODES): '' = the account's own.
    mode TEXT DEFAULT ''
);
-- The Brief: what the missions produced, as ITEMS a person acts on — not prose.
-- One living page per day. A mission's next run updates an item (keyed by
-- mission + key) instead of adding a twin; a person's Done / Later / decision
-- sticks; `answer_cid` is the turn an answer started (brief.py).
CREATE TABLE IF NOT EXISTS brief_items (
    id TEXT PRIMARY KEY,
    day TEXT,                    -- YYYY-MM-DD, local
    mission TEXT DEFAULT '',     -- the flow that wrote it
    run_id TEXT DEFAULT '',
    key TEXT DEFAULT '',         -- dedupe within a mission: a mail uid, an event uid, a slug
    kind TEXT DEFAULT 'fyi',     -- needs_you | decide | fyi | done
    title TEXT,
    body TEXT DEFAULT '',
    who TEXT DEFAULT '',
    due TEXT DEFAULT '',
    draft TEXT DEFAULT '',
    source TEXT DEFAULT '{}',    -- {"type": mail|event|report|url|path|run, "ref": ...}
    options TEXT DEFAULT '[]',   -- for kind=decide: the choices offered
    state TEXT DEFAULT 'open',   -- open | done | later | decided
    decision TEXT DEFAULT '',
    answer_cid TEXT DEFAULT '',
    space_id TEXT DEFAULT '',
    created_at REAL,
    updated_at REAL
);
CREATE INDEX IF NOT EXISTS idx_brief_day ON brief_items(day, state);
-- The Stage (stage.py): scenes an answer showed, filed under the person's message
-- they answer, so a reopened chat replays each answer's own story. A board is a
-- saved story that can ask its question again on a schedule and show the new one.
CREATE TABLE IF NOT EXISTS stage_scenes (
    id TEXT PRIMARY KEY,
    conversation_id TEXT,
    answer_to TEXT,
    seq INTEGER,
    scene TEXT,
    created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_stage_conv ON stage_scenes(conversation_id, created_at);
-- A specialist built for one job (create_subagent temporary=true): kept only if the
-- person says Keep; swept a day after it was made otherwise.
CREATE TABLE IF NOT EXISTS scripts (    -- code your agents keep and run again (scripts.py)
    name TEXT PRIMARY KEY,
    heading TEXT NOT NULL,
    about TEXT DEFAULT '',
    inputs TEXT DEFAULT '[]',
    sha TEXT DEFAULT '',             -- of the file as it was last saved here
    made_by TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    space_id TEXT DEFAULT '',
    created_at REAL, updated_at REAL,
    tainted INTEGER DEFAULT 0,       -- written after reading something from outside, not approved yet
    approved_sha TEXT DEFAULT '', approved_text TEXT DEFAULT '', approved_at REAL,
    runs INTEGER DEFAULT 0, last_run REAL, last_ok INTEGER
);
CREATE TABLE IF NOT EXISTS temp_agents (
    name TEXT PRIMARY KEY,
    conversation_id TEXT,
    created_at REAL
);
CREATE TABLE IF NOT EXISTS stage_links (
    conversation_id TEXT,
    answer_to TEXT,          -- the deeper story
    parent_answer_to TEXT,   -- the story it went deeper from
    parent_seq INTEGER,      -- and which scene of it
    created_at REAL,
    PRIMARY KEY (conversation_id, answer_to)
);
CREATE TABLE IF NOT EXISTS stage_boards (
    id TEXT PRIMARY KEY,
    title TEXT,
    question TEXT,
    conversation_id TEXT,
    answer_to TEXT,
    every TEXT DEFAULT '',
    next_run REAL,
    last_run REAL,
    last_status TEXT DEFAULT '',
    created_at REAL
);
-- Every agent's character (avatars.py): your agent, you, and each specialist. One row
-- per person, generated the first time they are seen and then KEPT, so an edit sticks
-- and a specialist's colour does not move when a colleague is added. No space_id on
-- purpose: who your colleagues look like does not change with the project you are in.
-- The World scene (world.py): a person's own worlds and, per world, the feelings,
-- growth and check-ins that exist only while that world's scene is on. Nothing but
-- world.py reads these rows, and it reads them only when the scene enters the world.
CREATE TABLE IF NOT EXISTS worlds (
    id TEXT PRIMARY KEY,
    defn TEXT DEFAULT '',        -- JSON of a world the person built; '' for a built-in one
    state TEXT DEFAULT '',       -- JSON: agents' feelings and growth, the person's check-ins
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS avatars (
    key TEXT PRIMARY KEY,        -- '@agent', '@me', or a specialist's name
    recipe TEXT DEFAULT '{}',    -- JSON: skin, hair, style, pants, glasses, blush, hue
    updated_at REAL
);
-- People on linked teams writing to each other (teamchat.py). This person's words and
-- theirs, in THIS person's database only. No agent reads them (no tool, no prompt), and
-- prune() never touches them: they are the person's own, like a mailbox. The id is the
-- SAME on both sides, so a retried delivery is one row, not two. No space_id: a person
-- is not a project.
CREATE TABLE IF NOT EXISTS team_messages (
    id TEXT PRIMARY KEY,
    link TEXT,                   -- the link's ID here (never its label: a label is reused
                                 -- when a link is removed and another made, and the old
                                 -- conversation must not appear to be with the new party)
    dir TEXT,                    -- 'in' | 'out'
    sender TEXT,                 -- the name the sender goes by
    look TEXT DEFAULT '{}',      -- the sender's character recipe (avatars.clean'd)
    text TEXT,
    ts REAL,
    delivered INTEGER DEFAULT 0, -- out: the other side has it
    read INTEGER DEFAULT 0       -- in: this person has seen it
);
CREATE INDEX IF NOT EXISTS idx_team_messages ON team_messages(link, ts);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT,
    role TEXT,
    content TEXT,
    meta TEXT,
    created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);
-- An edited question or an answer asked again keeps what it replaced: the conversation's tail from
-- that point, whole, as one version (chatversions in docs/chat.md). `position` is how many messages
-- came before it; `body` is the messages and any deeper versions, as JSON.
CREATE TABLE IF NOT EXISTS message_versions (
    id TEXT PRIMARY KEY,
    conversation_id TEXT,
    position INTEGER,
    created_at REAL,
    body TEXT
);
CREATE INDEX IF NOT EXISTS idx_msgver_conv ON message_versions(conversation_id, position);
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    content TEXT,
    scope TEXT DEFAULT 'user',   -- 'user' (durable, all conversations) | 'session' (one conversation)
    conversation_id TEXT,        -- set for scope='session'
    pinned INTEGER DEFAULT 0,    -- pinned memories are always injected first
    source TEXT DEFAULT '',      -- 'agent' | 'auto' | 'ui'
    embedding TEXT,              -- JSON float vector for semantic recall (NULL = not embedded yet)
    space_id TEXT DEFAULT '',    -- '' = true everywhere; else true inside one space
    updated_at REAL,             -- bumped when edited or re-confirmed; drives recency ranking
    created_at REAL
);
CREATE TABLE IF NOT EXISTS logs (
    id TEXT PRIMARY KEY,
    kind TEXT,                   -- turn | tool | approval | task | telegram | mcp | error | system
    message TEXT,
    meta TEXT,
    conversation_id TEXT DEFAULT '',  -- was buried in meta JSON, so unfilterable
    space_id TEXT DEFAULT '',
    created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_logs_time ON logs(created_at);
CREATE TABLE IF NOT EXISTS kg_nodes (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    type TEXT,
    created_at REAL
);
-- The graph is scoped on its EDGES, never on its nodes. A node is an entity and
-- an entity is the same entity everywhere: the person "Ana" does not become a
-- different person because you switched to the launch space. An edge is an
-- ASSERTION, and assertions are what belong to a project — "Ana reviews the
-- launch copy" is true here and nowhere else.
--
-- This also keeps the migration non-destructive: kg_nodes.name is UNIQUE, and
-- making it unique-per-space would mean rebuilding the table.
CREATE TABLE IF NOT EXISTS kg_edges (
    id TEXT PRIMARY KEY,
    src TEXT,
    dst TEXT,
    relation TEXT,
    space_id TEXT DEFAULT '',
    created_at REAL
);
-- (its indexes are created in _migrate, after space_id is guaranteed to exist)
-- Memories the graph has been filled from (knowledge.kg_from_memories), so each is read once.
CREATE TABLE IF NOT EXISTS kg_mined (
    memory_id TEXT PRIMARY KEY,
    at REAL
);
CREATE TABLE IF NOT EXISTS user_apps (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    icon TEXT,
    description TEXT,
    html TEXT,
    created_at REAL,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS app_data (
    app_id TEXT PRIMARY KEY,
    data TEXT,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS app_versions (
    id TEXT PRIMARY KEY,
    app_id TEXT,
    version INTEGER,             -- 1, 2, 3… per app
    html TEXT,
    note TEXT DEFAULT '',        -- what changed (builder prompt, "restored v2", …)
    created_at REAL,
    conversation_id TEXT DEFAULT ''  -- the chat or build session that made this version
);
CREATE INDEX IF NOT EXISTS idx_app_versions ON app_versions(app_id, version);
CREATE TABLE IF NOT EXISTS themes (
    name TEXT PRIMARY KEY,
    data TEXT,
    created_at REAL
);
-- Who wrote in a group, and whether the owner allowed or blocked that one person
-- there. A group's row decides the group; this decides people inside it.
CREATE TABLE IF NOT EXISTS chat_members (
    channel TEXT,                -- telegram | whatsapp
    chat_key TEXT,               -- the group's id on that channel
    member_id TEXT,
    name TEXT,
    username TEXT,
    state TEXT DEFAULT '',       -- '' (the group's rule) | allowed | blocked
    msg_count INTEGER DEFAULT 0,
    first_seen REAL,
    last_seen REAL,
    decided_at REAL,
    decided_by TEXT DEFAULT '',
    PRIMARY KEY (channel, chat_key, member_id)
);
CREATE TABLE IF NOT EXISTS telegram_chats (
    chat_id INTEGER PRIMARY KEY,
    title TEXT,
    username TEXT,
    type TEXT,                   -- private | group | supergroup | channel
    allowed INTEGER DEFAULT 0,
    conversation_id TEXT,
    msg_count INTEGER DEFAULT 0,
    first_seen REAL,
    last_seen REAL
);
-- WhatsApp chats paired to this machine. Separate from telegram_chats rather than a
-- shared "channel_chats" table because the keys are genuinely different kinds: a
-- Telegram chat_id is an integer Telegram owns, a wa_id is an E.164 phone number.
-- `last_inbound` is the one column with real behaviour behind it: Meta refuses
-- free-form messages more than 24 hours after it, so this is what `window_open`
-- reads before promising a delivery it cannot make.
CREATE TABLE IF NOT EXISTS whatsapp_chats (
    wa_id TEXT PRIMARY KEY,      -- E.164 without '+', as Meta sends it
    name TEXT,                   -- WhatsApp profile name, as given
    allowed INTEGER DEFAULT 0,
    conversation_id TEXT,
    msg_count INTEGER DEFAULT 0,
    last_inbound REAL,           -- the 24-hour customer-service window starts here
    first_seen REAL,
    last_seen REAL
);
CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    description TEXT,
    content TEXT,
    source TEXT,                 -- '' for hand-written, else the git/URL origin
    created_at REAL,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS subagents (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    soul TEXT,                   -- the subagent's own persona (never the parent's)
    model TEXT DEFAULT '',       -- '' = inherit the control plane's default_model
    tools TEXT DEFAULT '[]',     -- JSON allow-list; empty list = safe read-only defaults
    skills TEXT DEFAULT '[]',    -- JSON list of skill names shipped into its prompt
    autonomy_cap TEXT DEFAULT 'balanced',  -- effective autonomy = min(parent, cap)
    target TEXT DEFAULT 'local', -- local (L0) | subprocess | docker | node:<id>  (L1+ later)
    max_steps INTEGER DEFAULT 12,
    max_seconds INTEGER DEFAULT 300,
    builtin INTEGER DEFAULT 0,
    created_at REAL,
    updated_at REAL
);
-- An executor PROFILE: an agent's hands — which tools it can reach, which folders
-- (read-only or read-write), which web addresses and which MCP servers. A ceiling on
-- capability, checked by the gate before grants (agentos/hands.py); what an agent is
-- ALLOWED to do inside it is still its grants. On screen these are "Executors".
CREATE TABLE IF NOT EXISTS executor_profiles (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    description TEXT DEFAULT '',
    spec TEXT DEFAULT '{}',      -- JSON: {tools, folders:[{path,mode}], web, mcp}
    builtin INTEGER DEFAULT 0,
    created_at REAL,
    updated_at REAL
);
-- A named, repeatable sequence of desktop steps. Unlike a flow (a mission run by
-- a master agent in the fabric control plane) an automation drives the DESKTOP:
-- open these apps, switch to that theme, put the agent on this prompt. It is what
-- a hot corner, the palette, or "run my morning routine" fires.
CREATE TABLE IF NOT EXISTS automations (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    icon TEXT DEFAULT '',
    steps TEXT,                  -- JSON: [{kind:'app'|'action'|'theme'|'desktop'|'agent'|'wait', ...}]
    created_at REAL,
    updated_at REAL,
    last_run REAL,
    runs INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS fabric_runs (
    id TEXT PRIMARY KEY,
    kind TEXT,                   -- 'delegate' | 'workflow' | 'step'
    ref TEXT,                    -- subagent or workflow name
    parent_run TEXT,             -- for kind='step': the workflow run it belongs to
    status TEXT,                 -- running | ok | error | timeout | cancelled | denied
    input TEXT,
    output TEXT,
    fault TEXT,
    model TEXT DEFAULT '',       -- the model the control plane actually resolved
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    steps INTEGER DEFAULT 0,
    space_id TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    started_at REAL,
    finished_at REAL
);
CREATE TABLE IF NOT EXISTS fabric_events (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    ts REAL,
    type TEXT,                   -- status | step | log | fault | heartbeat
    payload TEXT
);
CREATE INDEX IF NOT EXISTS idx_fabric_events_run ON fabric_events(run_id, ts);
-- A mission run that stopped to wait for a person, with everything needed to carry on
-- (fabric.py: park / resume). One row per waiting run. `record` is the master's saved
-- history and board state, and the specialist's when the question was the
-- specialist's. `decision` is the person's answer, written by whichever surface they
-- used, including `bento brief` with the server down; the server resumes what it finds
-- answered. Rows go when the run finishes or stops.
CREATE TABLE IF NOT EXISTS fabric_parked (
    run_id TEXT PRIMARY KEY,
    flow TEXT DEFAULT '',
    question TEXT DEFAULT '',    -- tool + target: a newer run asking the same replaces this one
    state TEXT DEFAULT 'waiting',-- waiting | answered | resuming
    decision TEXT DEFAULT '',    -- '' | allow | deny
    brief_id TEXT DEFAULT '',
    record TEXT DEFAULT '{}',
    created_at REAL,
    expires_at REAL,
    answered_at REAL
);
-- A FLOW is a standing mission with a master orchestrator in front of it. Unlike a
-- `workflow` (a DAG somebody drew ahead of time) a flow says only what it wants, who
-- it may ask, and what it may touch — the master picks the agents and the order while
-- it runs. That is why there are no steps here: the graph is a trace, not a plan.
CREATE TABLE IF NOT EXISTS flows (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    description TEXT DEFAULT '',
    mission TEXT,                      -- the brief the master orchestrator is given
    roster TEXT DEFAULT '[]',          -- JSON [{"subagent":"researcher","why":"…"}]
    model TEXT DEFAULT '',             -- the orchestrator's own model ('' = inherit)
    permissions TEXT DEFAULT '{}',     -- JSON declaration — materialised as grants on save
    sinks TEXT DEFAULT '[]',           -- JSON delivery sinks ([] = reply where it came from)
    autonomy_cap TEXT DEFAULT 'balanced',
    max_delegations INTEGER DEFAULT 12,
    max_steps INTEGER DEFAULT 24,
    max_seconds INTEGER DEFAULT 1800,  -- WORKING seconds: time spent waiting for you is free
    space_id TEXT DEFAULT '',
    enabled INTEGER DEFAULT 1,
    builtin INTEGER DEFAULT 0,
    created_at REAL,
    updated_at REAL
);
-- What starts a flow. The declaration lives here; the CLOCK is still the `tasks`
-- table — cron and OS-event triggers materialise a real task row (task_id below) so
-- the scheduler's due-polling, claim-on-fire and cooldowns are reused rather than
-- reimplemented. Message and webhook triggers have no time dimension and get no row.
CREATE TABLE IF NOT EXISTS flow_triggers (
    id TEXT PRIMARY KEY,
    flow TEXT,                   -- flows.name
    kind TEXT,                   -- cron | message | webhook | os_event
    config TEXT DEFAULT '{}',    -- JSON, per kind
    task_id TEXT DEFAULT '',     -- cron/os_event: the tasks row that actually fires it
    secret TEXT DEFAULT '',      -- webhook only
    uid TEXT DEFAULT '',         -- the account that owns it ('' = single-user machine)
    secret_rotated_at REAL DEFAULT 0,
    secret_expires_at REAL DEFAULT 0,   -- 0 = never expires (the default)
    enabled INTEGER DEFAULT 1,
    cooldown_secs INTEGER DEFAULT 60,
    last_fired REAL,
    fires INTEGER DEFAULT 0,
    dropped INTEGER DEFAULT 0,   -- fires refused by the cooldown — shown, never silent
    created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_flow_triggers_kind ON flow_triggers(kind, enabled);
-- The blackboard: what a flow's agents actually produced, in full. `fabric_runs.output`
-- is a truncated summary for the runs list; this is the artefact the next agent is
-- handed. Handles ('a1', 'a2') are what the orchestrator says out loud, so they are
-- short and per-run, never global — a model cannot name another run's work because the
-- handle does not resolve outside the run whose tools it is holding.
CREATE TABLE IF NOT EXISTS flow_artifacts (
    id TEXT PRIMARY KEY,
    run_id TEXT,                 -- the orchestrator run (fabric_runs.id, kind='flow')
    handle TEXT,                 -- 'in1' | 'a1' | 'a2' … unique within run_id
    kind TEXT DEFAULT 'output',  -- input | output | note | error
    agent TEXT DEFAULT '',       -- subagent that produced it ('' = trigger input)
    child_run TEXT DEFAULT '',   -- fabric_runs.id of the producing child
    task TEXT DEFAULT '',        -- what that agent was asked for
    content TEXT,                -- FULL text. Never truncated here.
    preview TEXT DEFAULT '',     -- first ~240 chars; what the index shows
    bytes INTEGER DEFAULT 0,
    status TEXT DEFAULT 'ok',
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    tainted INTEGER DEFAULT 0,   -- came from outside this machine (webhook, fetched page)
    deps TEXT DEFAULT '[]',      -- JSON handles fed in — these ARE the graph's data edges
    space_id TEXT DEFAULT '',
    created_at REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_flow_artifact_handle ON flow_artifacts(run_id, handle);
-- Things the OS stopped because they would not stop themselves.
--
-- One table for apps, subagents and flows alike: what went rogue is a property of the
-- PRINCIPAL, and putting a column on three tables would mean three places to forget.
-- A row here is a held thing plus the evidence for holding it, so the user is answering
-- "6 llm calls in 41s, here they are" rather than "something went wrong".
--
-- Release is a decision with three shapes and all of them are recorded: `once` lets it run
-- again and stays watching, `forever` stops it being held for this again (an exemption the
-- user made, which must be visible later), `deleted` means it is gone.
CREATE TABLE IF NOT EXISTS quarantine (
    id TEXT PRIMARY KEY,
    principal_kind TEXT,          -- app | subagent | flow
    principal_id TEXT,
    label TEXT DEFAULT '',        -- the human name at the time it was held
    reason TEXT,                  -- one sentence, shown to the user
    kind TEXT DEFAULT 'rate',     -- rate | llm | tool  — what class of call tripped it
    evidence TEXT DEFAULT '{}',   -- JSON: counts, window, the tools it was calling
    created_at REAL,
    released_at REAL,             -- NULL = still held
    release_mode TEXT DEFAULT '', -- once | forever | deleted
    released_by TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_quarantine_live
    ON quarantine(principal_kind, principal_id, released_at);
CREATE TABLE IF NOT EXISTS grants (
    id TEXT PRIMARY KEY,
    principal_kind TEXT,          -- app | subagent | workflow | user | system | '*'
    principal_id TEXT,            -- app id / subagent name / '' / '*'
    action TEXT,                  -- fnmatch: 'tool.use', 'mcp.use', 'app.data.*', '*'
    resource TEXT,                -- fnmatch: 'mcp:github/*', 'tool:run_command git *', '*'
    effect TEXT DEFAULT 'allow',  -- allow | deny (deny wins)
    source TEXT,                  -- manifest | user | legacy | auto
    note TEXT DEFAULT '',         -- human-readable reason shown in the Permissions app
    surfaces TEXT DEFAULT '*',    -- IO gates: '*' or csv of gui,tui,telegram,api,task —
                                  -- the grant only applies to calls arriving via these
    expires_at REAL,              -- NULL = never
    created_at REAL,
    revoked_at REAL               -- soft revoke: the row stays as an audit trail
);
CREATE INDEX IF NOT EXISTS idx_grants_principal ON grants(principal_kind, principal_id);
CREATE TABLE IF NOT EXISTS mcp_registry (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,             -- the local config key (cfg["mcp_servers"] entry)
    title TEXT,                   -- display name
    description TEXT,
    source TEXT,                  -- discovery | manual | package
    origin TEXT,                  -- public-registry id / URL the server came from
    package TEXT,                 -- JSON: how to run it (registry_type, identifier, transport…)
    homepage TEXT,
    status TEXT DEFAULT 'installed',  -- discovered | installed
    doc_file TEXT DEFAULT '',     -- generated doc, relative to the user docs dir
    created_at REAL,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    prompt TEXT,
    schedule_type TEXT,          -- 'once' | 'interval' | 'daily' | 'trigger'
    interval_seconds INTEGER,    -- for 'interval'
    at_time TEXT,                -- 'HH:MM' for 'daily'
    next_run REAL,               -- NULL for 'trigger' (event-driven, never time-due)
    last_run REAL,
    last_result TEXT,
    enabled INTEGER DEFAULT 1,
    created_at REAL,
    "trigger" TEXT DEFAULT '',   -- for 'trigger': notification | file_change | login | idle
    trigger_config TEXT DEFAULT '{}',  -- JSON: {match} | {path,glob} | {minutes}
    cooldown_secs INTEGER DEFAULT 300, -- a trigger fires at most once per cooldown
    last_fired REAL,
    space_id TEXT DEFAULT ''     -- the space a scheduled turn runs inside
);
-- One row each time a scheduled task fired: what it was asked, how it went, and the
-- door to what it produced (a conversation for a prompt, a flow run for a mission).
-- Without it a scheduled prompt's answer was a chat nobody could trace back to its
-- schedule, and the Schedule tab showed only the last result. Kept after the task is
-- deleted, like any history; pruned with usage (prune()).
CREATE TABLE IF NOT EXISTS task_runs (
    id TEXT PRIMARY KEY,
    task_id TEXT,
    prompt TEXT DEFAULT '',       -- what the task asked, kept in case the task goes
    flow TEXT DEFAULT '',         -- the mission it started, when it names one
    started_at REAL,
    finished_at REAL,
    status TEXT DEFAULT 'running',-- running | ok | failed | skipped
    result TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    run_id TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_task_runs_task ON task_runs(task_id, started_at);
CREATE TABLE IF NOT EXISTS proactive_items (
    id TEXT PRIMARY KEY,
    kind TEXT,                   -- 'digest' (notification triage) | 'suggestion' (knowledge loop)
    text TEXT,
    data TEXT,                   -- JSON: digest {top_ids} / suggestion {action_prompt}
    dismissed_at REAL,           -- NULL = still live
    created_at REAL
);
-- A space is a thing the user is working on: a launch, a client, a channel, a
-- side project. Conversations, assets, memories, KG assertions, runs and tasks
-- all belong to one — or to the GLOBAL scope, which is spelled '' everywhere.
--
-- '' is deliberately not NULL. Every read is `space_id IN ('', :active)`, and
-- three-valued logic in that clause is how this would rot: `space_id != 'x'` is
-- false for NULL, so one forgotten COALESCE silently hides every pre-existing
-- row. Rows written before spaces existed are global, which is the correct
-- reading of "we did not know about projects when this was recorded".
CREATE TABLE IF NOT EXISTS spaces (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE,
    icon TEXT DEFAULT '',
    colour TEXT DEFAULT '',
    description TEXT DEFAULT '',  -- shown to the extraction model: what this space IS
    workspace TEXT DEFAULT '',    -- optional filesystem dir this space maps to
    archived INTEGER DEFAULT 0,
    section INTEGER DEFAULT 0,    -- a Zero's section: reads exactly, never the global rows
    created_at REAL,
    updated_at REAL
);
-- The timeline is a materialised index of MILESTONES, not of messages. A
-- timeline containing every message is the message list, and the sources it
-- draws from (logs, fabric_runs, assets, app_versions) share no key and no
-- index — a five-way UNION view could never be ordered cheaply.
CREATE TABLE IF NOT EXISTS timeline_events (
    id TEXT PRIMARY KEY,
    space_id TEXT DEFAULT '',
    ts REAL,
    kind TEXT,                   -- run | asset | memory | app_version | conversation | task | space
    ref_table TEXT DEFAULT '',   -- where the full record lives
    ref_id TEXT DEFAULT '',
    title TEXT DEFAULT '',
    meta TEXT DEFAULT '{}',
    created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_timeline_space ON timeline_events(space_id, ts);
CREATE INDEX IF NOT EXISTS idx_timeline_kind ON timeline_events(kind, ts);
-- Everything the agent made or was given: generated images, video an MCP server
-- returned, uploads, rendered cuts, reports. Content-addressed, so storing the
-- same bytes twice costs one row and one file.
CREATE TABLE IF NOT EXISTS assets (
    id TEXT PRIMARY KEY,
    sha256 TEXT,                 -- content address; the file name on disk
    path TEXT,                   -- absolute, always under the assets root
    kind TEXT,                   -- image | video | audio | doc | data | other
    mime TEXT DEFAULT '',
    bytes INTEGER DEFAULT 0,
    width INTEGER DEFAULT 0,
    height INTEGER DEFAULT 0,
    duration REAL DEFAULT 0,     -- seconds; 0 = unknown (nothing probed it)
    title TEXT DEFAULT '',
    prompt TEXT DEFAULT '',      -- what was asked for, when this was generated
    source TEXT DEFAULT '',      -- mcp:<server>/<tool> | tool:<name> | upload | url
    origin_url TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    run_id TEXT DEFAULT '',      -- fabric_runs.id when a subagent made it
    space_id TEXT DEFAULT '',
    thumb TEXT DEFAULT '',       -- '' = nothing could make one; the UI says why
    meta TEXT DEFAULT '{}',
    created_at REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_assets_sha ON assets(sha256);
CREATE INDEX IF NOT EXISTS idx_assets_time ON assets(created_at);
CREATE INDEX IF NOT EXISTS idx_assets_space ON assets(space_id, created_at);
CREATE INDEX IF NOT EXISTS idx_assets_conv ON assets(conversation_id);
CREATE INDEX IF NOT EXISTS idx_assets_run ON assets(run_id);
-- The access ledger. `logs` is the operator's diary — free text, one `kind`
-- column, meta as a JSON blob you have to grep. That is fine for "what happened"
-- and useless for "who was allowed to do what, on which way in, and why".
--
-- Every PDP decision writes exactly one row here, structured in the same
-- vocabulary grants are written in, so a question like "everything a subagent
-- was denied over Telegram last week" is an index scan rather than a grep
-- through JSON. Rows are never updated after the outcome is stamped.
CREATE TABLE IF NOT EXISTS audit (
    id TEXT PRIMARY KEY,
    ts REAL,
    uid TEXT DEFAULT '',              -- which ACCOUNT's principal acted (self-describing:
                                      -- survives export/merge, where the file no longer says)
    principal_kind TEXT DEFAULT '',   -- user | app | subagent | workflow | system
    principal_id TEXT DEFAULT '',
    surface TEXT DEFAULT '',          -- the IO gate: gui | tui | telegram | api | task
    space_id TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    run_id TEXT DEFAULT '',
    action TEXT DEFAULT '',           -- tool.use | mcp.use | fs.write | media.generate | …
    resource TEXT DEFAULT '',         -- mcp:github/create_issue | fs:/home/… | media:image
    effect TEXT DEFAULT '',           -- allow | deny | ask
    rule TEXT DEFAULT '',             -- grant id | hard-block | builtin-deny | io-gate | default
    risk TEXT DEFAULT '',             -- safe | risky | blocked
    reason TEXT DEFAULT '',
    outcome TEXT DEFAULT '',          -- '' (decision only) | ok | error | denied | timeout
    detail TEXT DEFAULT '',           -- error text, or a short result note
    duration_ms INTEGER DEFAULT 0,
    -- Tamper-evidence. seq is a per-database monotonic counter; row_hash chains each
    -- decision to the one before it, so a deleted or edited row breaks the chain from
    -- that point on and audit_verify() finds where. The hash covers the IMMUTABLE
    -- decision fields only, not outcome/detail/duration — those are stamped later, on
    -- purpose, by audit_finish, and have a MAC of their own (out_mac) bound to row_hash.
    seq INTEGER DEFAULT 0,
    prev_hash TEXT DEFAULT '',
    row_hash TEXT DEFAULT '',
    created_at REAL,
    out_mac TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit(ts);
CREATE INDEX IF NOT EXISTS idx_audit_principal ON audit(principal_kind, principal_id, ts);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit(action, ts);
CREATE INDEX IF NOT EXISTS idx_audit_effect ON audit(effect, ts);
CREATE INDEX IF NOT EXISTS idx_audit_space ON audit(space_id, ts);
-- What each turn cost. Tokens are always known; money only when the model is
-- priced (see usage.py) — an unpriced row is honest about being unpriced rather
-- than reporting a confident zero.
CREATE TABLE IF NOT EXISTS usage (
    id TEXT PRIMARY KEY,
    ts REAL,
    model TEXT DEFAULT '',
    surface TEXT DEFAULT '',          -- gui | tui | telegram | api | task | copilot | omni
    principal TEXT DEFAULT 'user',
    conversation_id TEXT DEFAULT '',
    space_id TEXT DEFAULT '',
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    cost_usd REAL,                    -- NULL = this model has no price configured
    kind TEXT DEFAULT 'chat',         -- chat | build | subagent | extract | eval
    cost_src TEXT DEFAULT ''          -- reported (the provider's or CLI's bill) | estimated | ''
);
CREATE INDEX IF NOT EXISTS idx_usage_ts ON usage(ts);
CREATE INDEX IF NOT EXISTS idx_usage_model ON usage(model, ts);
CREATE INDEX IF NOT EXISTS idx_usage_conv ON usage(conversation_id, ts);
"""


def plain_app_name(name) -> str:
    """An app's name is plain text. It comes from a package or from a <title> a model wrote,
    and it is drawn all over the desktop, so markup and control characters stop here."""
    return "".join(c for c in str(name or "") if c not in "<>" and (ord(c) >= 32 and ord(c) != 127)).strip()

# ---- the ledger's key and anchor ---------------------------------------------------------------
#
# An unkeyed hash chain proves nothing to somebody who can write the database: they recompute it.
# So the chain is an HMAC under a key kept beside the database, in a file no agent can read
# (protected.SECRET_FILES). The newest (seq, hash) is written outside the database too, because a
# chain alone can't see its newest rows being deleted. Same-user code that can read the key can
# still re-chain and move the anchor: that is the limit, and docs/security.md says so. What this
# closes is everything that can reach the database but not the key file: SQL on the database, a
# copied or edited database file, a backup taken to another place.
#
# No triggers refusing UPDATE or DELETE. Anybody who can write the file can drop them, so they add
# no boundary, and an honest factory reset would have to drop them too.

LEDGER_KEY = "ledger.key"
LEDGER_ANCHOR = "ledger.anchor"
ANCHOR_SLACK = 64        # rows a power cut may lose after the anchor file reached the disk


def _ledger_files(db_path) -> tuple[Path, Path]:
    p = Path(db_path)
    if p.stem == "agentos":
        return p.parent / LEDGER_KEY, p.parent / LEDGER_ANCHOR
    # a second database in one folder has its own (the suite does this)
    return p.parent / f"ledger-{p.stem}.key", p.parent / f"ledger-{p.stem}.anchor"


def load_ledger_key(db_path) -> dict | None:
    """The key record, or None when there is none. Unreadable reads as {} : rows keep being
    written, and verify says the key is the problem."""
    try:
        d = json.loads(_ledger_files(db_path)[0].read_text())
        d["k"] = base64.b64decode(d["key"])
        return d
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def mint_ledger_key(db, db_path) -> dict:
    """First keyed write on this database. Records where the old scheme ends, and whether the old
    rows verified then: a break that was already there is said once, here, and isn't a new alarm
    (a `bento` verb and the server used to fork the old chain on ordinary use)."""
    path = _ledger_files(db_path)[0]
    head = db.execute("SELECT seq, row_hash FROM audit WHERE seq>0 ORDER BY seq DESC LIMIT 1").fetchone()
    broke = _legacy_walk(db, int(head["seq"]) if head else 0) if head else None
    rec = {"key": base64.b64encode(secrets.token_bytes(32)).decode(),
           "boundary_seq": int(head["seq"]) if head else 0,
           "boundary_hash": (head["row_hash"] or "") if head else "",
           "legacy_break": broke, "at": time.time()}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(rec))
    try:
        os.link(tmp, path)          # complete or not there, and the first process wins
    except FileExistsError:
        pass
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
    got = load_ledger_key(db_path)
    return got if got is not None else {}


def ledger_mac(key: bytes, prev_hash: str, fields: tuple) -> str:
    payload = json.dumps([prev_hash, *fields], separators=(",", ":"), ensure_ascii=False)
    return hmac.new(key, payload.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()


def outcome_mac(key: bytes, row_hash: str, outcome: str, detail: str, duration_ms: int) -> str:
    payload = json.dumps(["out", row_hash, outcome or "", detail or "", int(duration_ms or 0)])
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()


def _boot_id() -> str:
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return ""


_BOOT = _boot_id()


def _anchor_bytes(seq: int, row_hash: str) -> bytes:
    return f'{{"seq": {int(seq)}, "hash": "{row_hash}", "boot": "{_BOOT}"}}'.ljust(240).encode()


def write_anchor(db_path, seq: int, row_hash: str) -> None:
    """Newest row, written in place with no fsync. The page cache folds these into one disk write
    every half a minute, so an SD card sees no more than the WAL already gives it."""
    with contextlib.suppress(OSError):
        path = _ledger_files(db_path)[1]
        fd = os.open(path, os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            os.pwrite(fd, _anchor_bytes(seq, row_hash), 0)
        finally:
            os.close(fd)


def read_anchor(db_path) -> dict | None:
    try:
        return json.loads(_ledger_files(db_path)[1].read_text())
    except (OSError, ValueError):
        return None


def forget_ledger_anchor(db_path) -> None:
    """The database was replaced on purpose by the OS (a snapshot restore, a factory reset): the
    newest row is an older one now, and that isn't tampering."""
    with contextlib.suppress(OSError):
        _ledger_files(db_path)[1].unlink()     # an open descriptor sees nlink 0 and makes a new one


def _old_fields(r) -> tuple:
    return (r["seq"], round(r["ts"], 6), r["uid"] or "", r["principal_kind"] or "",
            r["principal_id"] or "", r["surface"] or "", r["space_id"] or "",
            r["conversation_id"] or "", r["run_id"] or "", r["action"] or "",
            r["resource"] or "", r["effect"] or "", r["rule"] or "", r["risk"] or "",
            r["reason"] or "")


def _walk_rows(rows, link) -> dict | None:
    """The first break among these rows, or None. `link(prev, row)` is the row's expected hash."""
    prev_hash, prev_seq, n = "", 0, 0
    for r in rows:
        n += 1
        if prev_seq and r["seq"] != prev_seq + 1:
            return {"reason": "sequence gap (a row was deleted)", "at_seq": r["seq"],
                    "after_seq": prev_seq, "checked": n}
        if not prev_seq and r["seq"] != 1:
            return {"reason": "the first rows are missing (a row was deleted)", "at_seq": r["seq"],
                    "after_seq": 0, "checked": n}
        if prev_seq and (r["prev_hash"] or "") != prev_hash:
            return {"reason": "broken link (a row was deleted or reordered)", "at_seq": r["seq"], "checked": n}
        if link(r["prev_hash"] or "", r) != (r["row_hash"] or ""):
            return {"reason": "row was altered after it was recorded", "at_seq": r["seq"], "checked": n}
        prev_hash, prev_seq = r["row_hash"] or "", r["seq"]
    return None


def _legacy_walk(db, boundary: int) -> dict | None:
    rows = db.execute("SELECT * FROM audit WHERE seq>0 AND seq<=? ORDER BY seq ASC", (boundary,))
    return _walk_rows(rows, lambda prev, r: Store._audit_hash(prev, _old_fields(r)))


def _restart_of(db, db_path, led: dict) -> dict | None:
    """A person's record that this ledger was started again, when it still names this ledger's row 1."""
    from . import ledgerfix
    rec = ledgerfix.read_restart(db_path, led)
    if not rec:
        return None
    r = db.execute("SELECT row_hash FROM audit WHERE seq=1").fetchone()
    return rec if r and (r["row_hash"] or "") == rec.get("first_hash") else None


def verify_chain(db, db_path, *, limit: int | None = None, after: tuple | None = None) -> dict:
    """The whole answer to "has this ledger been changed?". `after` is a (seq, hash) already
    walked: only newer rows are read, and that row must still say what it said.

    Rows up to the boundary verify by the old unkeyed scheme and the boundary row's hash, so
    rewriting them shows. Rows past it are HMACs, with the outcome under its own MAC. Then the
    anchor: the newest row the OS knows it wrote must still be there. A shorter ledger after a
    reboot, by no more than ANCHOR_SLACK rows, is what a power cut does to a WAL that isn't
    fsynced per commit, and is reported as a note. In the same boot it is a deletion."""
    led = load_ledger_key(db_path)
    head = db.execute("SELECT seq, row_hash FROM audit WHERE seq>0 ORDER BY seq DESC LIMIT 1").fetchone()
    head_seq = int(head["seq"]) if head else 0
    head_hash = (head["row_hash"] or "") if head else ""
    if led is None:
        rows = db.execute("SELECT * FROM audit WHERE seq>0 ORDER BY seq ASC")
        marked = db.execute("SELECT seq FROM audit WHERE out_mac<>'' LIMIT 1").fetchone()
        if marked:
            return {"ok": False, "reason": "the ledger's key is gone", "at_seq": marked["seq"], "checked": 0}
        broke = _walk_rows(rows, lambda prev, r: Store._audit_hash(prev, _old_fields(r)))
        if broke:
            return {"ok": False, **broke}
        return {"ok": True, "checked": head_seq, "head_seq": head_seq, "head_hash": head_hash, "keyed": False}
    if not led.get("k"):
        return {"ok": False, "reason": "the ledger's key can't be read", "at_seq": 0, "checked": 0}
    key = led["k"]
    boundary = int(led.get("boundary_seq") or 0)
    checked = 0
    note = ""
    prev_hash, prev_seq = "", 0
    if after and int(after[0]) > 0:
        prev_seq, prev_hash = int(after[0]), str(after[1])
        at = db.execute("SELECT row_hash FROM audit WHERE seq=?", (prev_seq,)).fetchone()
        if not at:
            return {"ok": False, "reason": "rows were deleted since the last check",
                    "at_seq": prev_seq, "checked": 0}
        if (at["row_hash"] or "") != prev_hash:
            return {"ok": False, "reason": "row was altered after it was recorded", "at_seq": prev_seq, "checked": 0}
    elif boundary and (restart := _restart_of(db, db_path, led)) is not None:
        # started again after the key was made, and a person said so: checked from row 1 under the key
        note = (f"Started again on {time.strftime('%b %d %Y', time.localtime(restart.get('first_ts') or 0))}; "
                f"the {boundary} rows before were not kept.")
        boundary = 0
    elif boundary:
        broke = _legacy_walk(db, boundary)
        was = led.get("legacy_break")
        same = broke == was or (broke and was and broke.get("at_seq") == was.get("at_seq")
                                and broke.get("reason") == was.get("reason"))
        if not same:
            from . import ledgerfix
            fresh = ledgerfix.fresh_start(db, key)
            if fresh:
                # Row 1 is signed with this key, so it was written after the key existed: the ledger the
                # key's record describes is gone and a new one began. Said as that, never as an edit.
                return {"ok": False, "kind": "restarted", "at_seq": 1, "checked": 0,
                        "reason": "the ledger was started again after its key was made",
                        "old_rows": boundary, "since": fresh["first_ts"]}
            return {"ok": False, **(broke or {"reason": "older rows changed", "at_seq": boundary, "checked": 0})}
        at = db.execute("SELECT row_hash FROM audit WHERE seq=?", (boundary,)).fetchone()
        if not at or (at["row_hash"] or "") != led.get("boundary_hash"):
            return {"ok": False, "reason": "older rows were rewritten up to the point the key took over",
                    "at_seq": boundary, "checked": 0}
        checked += boundary
        if was:
            note = f"Rows before {was.get('at_seq')} had a break already when the key was made."
        prev_seq, prev_hash = boundary, led.get("boundary_hash") or ""
    start = max(prev_seq, boundary)
    sql = "SELECT * FROM audit WHERE seq>? ORDER BY seq ASC"
    rows = db.execute(sql + (" LIMIT ?" if limit else ""), (start, limit) if limit else (start,))
    anchor = read_anchor(db_path)
    want = (int(anchor.get("seq") or 0), str(anchor.get("hash") or "")) if anchor else (0, "")
    walked = prev_seq
    for r in rows:
        checked += 1
        seq = r["seq"]
        if seq != prev_seq + 1:
            return {"ok": False, "reason": "sequence gap (a row was deleted)" if prev_seq or seq != 1
                    else "the first rows are missing (a row was deleted)",
                    "at_seq": seq, "after_seq": prev_seq, "checked": checked}
        if (r["prev_hash"] or "") != prev_hash:
            return {"ok": False, "reason": "broken link (a row was deleted or reordered)",
                    "at_seq": seq, "checked": checked}
        fields = _old_fields(r)
        if not constcmp.same(ledger_mac(key, prev_hash, fields), r["row_hash"] or ""):
            return {"ok": False, "reason": "row was altered after it was recorded", "at_seq": seq, "checked": checked}
        if not constcmp.same(
                outcome_mac(key, r["row_hash"] or "", r["outcome"] or "", r["detail"] or "",
                            int(r["duration_ms"] or 0)), r["out_mac"] or ""):
            return {"ok": False, "reason": "what the row says happened was altered after it was recorded",
                    "at_seq": seq, "checked": checked}
        if seq == want[0] and (r["row_hash"] or "") != want[1]:
            return {"ok": False, "reason": "the ledger no longer has the row its anchor names",
                    "at_seq": seq, "checked": checked}
        prev_hash, prev_seq = r["row_hash"] or "", seq
        walked = seq
    # Rows that can't be walked because they stop short of the head are `limit` doing its job.
    if not limit and want[0] > head_seq:
        lost = want[0] - head_seq
        if anchor.get("boot") and anchor.get("boot") != _BOOT and lost <= ANCHOR_SLACK:
            note = f"The newest {lost} row(s) were lost when this machine last stopped without warning."
        else:
            return {"ok": False, "reason": "the newest rows were deleted", "at_seq": want[0],
                    "after_seq": head_seq, "checked": checked}
    out = {"ok": True, "checked": checked, "head_seq": head_seq if not limit else walked,
           "head_hash": head_hash if not limit else prev_hash, "keyed": True, "boundary": boundary}
    if note:
        out["note"] = note
    return out


class Store:
    def __init__(self, db_path: Path | None = None):
        # No path is the machine's own database: the terminal verbs (`bento pool`, `bento
        # network`, `bento face`) open it this way, and before this default their ledger
        # rows raised a TypeError inside a try and were never written.
        if db_path is None:
            from . import config
            db_path = config.DB_PATH
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.path = db_path          # kept: retention reports on the file, not the rows
        self._audit_lock = threading.Lock()   # the head and the row after it are one step
        self.db = dbcrypt.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = dbcrypt.Row
        # WAL + busy timeout: readers never block the writer, and a second process
        # (installer, doctor, a stray instance) can't turn writes into hard
        # "database is locked" errors that kill a turn mid-flight.
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        self._migrate()
        self.db.commit()
        # time travel's undo journal: triggers rebuilt from the live columns, so a column
        # a migration just added is journalled too (agentos/timetravel.py)
        from . import timetravel
        with contextlib.suppress(dbcrypt.Error):
            timetravel.install(self.db)
        self.grants_version = 0  # bumped on every grant write so the PDP cache invalidates
        self.quarantine_version = 0  # ditto for holds — consulted on every capability call

    def reopen(self) -> None:
        """The file this was opened on was moved away (the first account took it over), and whoever
        holds this object still writes into it. Open the one at this path now, a new one."""
        grants, held = self.grants_version, self.quarantine_version
        with self._audit_lock:
            fd = getattr(self, "_anchor_fd", None)
            if fd is not None:
                with contextlib.suppress(OSError):
                    os.close(fd)
            for k in [k for k in vars(self) if k.startswith("_")]:      # the head, the key, the marker
                delattr(self, k)
            self.__init__(self.path)
        self.grants_version, self.quarantine_version = grants + 1, held + 1

    def _migrate(self):
        """Add columns introduced after the first release to existing databases."""
        ucols = {r["name"] for r in self.db.execute("PRAGMA table_info(usage)").fetchall()}
        if ucols and "cost_src" not in ucols:
            # where a cost came from: an older row's was estimated unless a CLI stated it, and that
            # can't be told apart now, so it says neither
            self.db.execute("ALTER TABLE usage ADD COLUMN cost_src TEXT DEFAULT ''")
        if "section" not in {r["name"] for r in self.db.execute("PRAGMA table_info(spaces)").fetchall()}:
            self.db.execute("ALTER TABLE spaces ADD COLUMN section INTEGER DEFAULT 0")
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(memories)").fetchall()}
        for col, ddl in (("scope", "TEXT DEFAULT 'user'"),
                         ("conversation_id", "TEXT"),
                         ("pinned", "INTEGER DEFAULT 0"),
                         ("source", "TEXT DEFAULT ''"),
                         ("embedding", "TEXT"),
                         ("updated_at", "REAL")):
            if col not in cols:
                self.db.execute(f"ALTER TABLE memories ADD COLUMN {col} {ddl}")
        ccols = {r["name"] for r in self.db.execute("PRAGMA table_info(conversations)").fetchall()}
        if "rolled_up" not in ccols:
            self.db.execute("ALTER TABLE conversations ADD COLUMN rolled_up INTEGER DEFAULT 0")
        if "origin" not in ccols:  # who initiated it — the OS-initiative metric reads this
            self.db.execute("ALTER TABLE conversations ADD COLUMN origin TEXT DEFAULT 'user'")
        # the rolling summary of what no longer fits the context window (history.py)
        for col, ddl in (("summary", "TEXT DEFAULT ''"),
                         ("summary_upto", "TEXT DEFAULT ''"),   # last message id it covers
                         ("summary_msgs", "INTEGER DEFAULT 0"),
                         ("exec_session", "TEXT DEFAULT ''"),
                         ("channel_ref", "TEXT DEFAULT ''"),    # phonesessions.py
                         ("channel_name", "TEXT DEFAULT ''"),
                         ("mode", "TEXT DEFAULT ''"),           # policy.CHAT_MODES
                         ("incognito", "INTEGER DEFAULT 0")):   # incognito.py
            if col not in ccols:
                self.db.execute(f"ALTER TABLE conversations ADD COLUMN {col} {ddl}")
        # when a chat was let in or blocked, and by whom; a group may answer only picked people
        for table, extra in (("telegram_chats", (("members_only", "INTEGER DEFAULT 0"),)),
                             ("whatsapp_chats", (("kind", "TEXT DEFAULT ''"),))):
            have = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})").fetchall()}
            for col, ddl in (("decided_at", "REAL"), ("decided_by", "TEXT DEFAULT ''"), *extra):
                if have and col not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
        tcols = {r["name"] for r in self.db.execute("PRAGMA table_info(tasks)").fetchall()}
        for col, ddl in (('"trigger"', "TEXT DEFAULT ''"),
                         ("trigger_config", "TEXT DEFAULT '{}'"),
                         ("cooldown_secs", "INTEGER DEFAULT 300"),
                         ("remind", "TEXT DEFAULT ''"),       # the words of a reminder (reminders.py); no AI runs
                         ("last_fired", "REAL")):
            if col.strip('"') not in tcols:
                self.db.execute(f"ALTER TABLE tasks ADD COLUMN {col} {ddl}")
        acols = {r["name"] for r in self.db.execute("PRAGMA table_info(user_apps)").fetchall()}
        for col, ddl in (("suspended_at", "REAL"),                    # stopped for going rogue
                         ("suspended_reason", "TEXT DEFAULT ''"),
                         ("manifest", "TEXT DEFAULT ''"),            # JSON permission manifest
                         ("manifest_status", "TEXT DEFAULT 'none'"),   # none | proposed | approved
                         ("widget_size", "TEXT DEFAULT 'm'")):         # s | m | l — the app's widget mode
            if col not in acols:
                self.db.execute(f"ALTER TABLE user_apps ADD COLUMN {col} {ddl}")
        vcols = {r["name"] for r in self.db.execute("PRAGMA table_info(app_versions)").fetchall()}
        if "conversation_id" not in vcols:   # which chat built a version (App Studio shows it)
            self.db.execute("ALTER TABLE app_versions ADD COLUMN conversation_id TEXT DEFAULT ''")
        gcols = {r["name"] for r in self.db.execute("PRAGMA table_info(grants)").fetchall()}
        if "surfaces" not in gcols:  # IO gates: pre-surface grants apply everywhere
            self.db.execute("ALTER TABLE grants ADD COLUMN surfaces TEXT DEFAULT '*'")
        # Ledger hardening: the acting account, and the tamper-evident chain. Additive —
        # pre-existing rows keep seq 0 / empty hashes and sit before the chain begins;
        # audit_verify() treats seq>=1 as the chain and reports where it breaks.
        aucols = {r["name"] for r in self.db.execute("PRAGMA table_info(audit)").fetchall()}
        for col, ddl in (("uid", "TEXT DEFAULT ''"), ("seq", "INTEGER DEFAULT 0"),
                         ("prev_hash", "TEXT DEFAULT ''"), ("row_hash", "TEXT DEFAULT ''"),
                         ("out_mac", "TEXT DEFAULT ''")):
            if col not in aucols:
                self.db.execute(f"ALTER TABLE audit ADD COLUMN {col} {ddl}")
        # the chain's head is read on a change of writer, and every insert asks "is this seq free?"
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_audit_seq ON audit(seq)")
        # Spaces. Purely additive: every existing row defaults to '' (global), so an
        # untouched install reads back exactly as it did before — every memory and
        # every fact stays visible from every space. Nothing is moved, nothing is
        # hidden, and no index is rebuilt.
        for table, columns in (
            ("memories", (("space_id", "TEXT DEFAULT ''"),)),
            ("kg_edges", (("space_id", "TEXT DEFAULT ''"),
                          # where an assertion came from: memory:<id>, chat:<conversation>, agent, ui
                          ("source", "TEXT DEFAULT ''"))),
            ("conversations", (("space_id", "TEXT DEFAULT ''"),)),
            ("logs", (("space_id", "TEXT DEFAULT ''"),
                      ("conversation_id", "TEXT DEFAULT ''"))),
            ("fabric_runs", (("space_id", "TEXT DEFAULT ''"),
                             ("conversation_id", "TEXT DEFAULT ''"))),
            ("tasks", (("space_id", "TEXT DEFAULT ''"),)),
            # Flows. `origin_*` is how a run knows where it came from, which is what
            # lets a flow started from a Telegram message answer in THAT chat instead
            # of the owner's. `grants.source_ref` is provenance: which definition wrote
            # a grant, so re-saving a flow can revoke its own rows and nobody else's.
            ("fabric_runs", (("origin_surface", "TEXT DEFAULT ''"),
                             ("origin_ref", "TEXT DEFAULT ''"),
                             ("flow", "TEXT DEFAULT ''"))),
            ("tasks", (("flow", "TEXT DEFAULT ''"),)),
            # A weekly schedule: which day (0=Monday … 6=Sunday) a "weekly" task fires on,
            # beside the at_time it already had. -1 for every other schedule type.
            ("tasks", (("weekday", "INTEGER DEFAULT -1"),)),
            # The app a schedule keeps fresh or watches for ('' = none). Set by the app
            # itself (appTool), by a chat naming it, or by App Studio while it builds
            # that app; Missions and the Studio read it so the two show one schedule.
            ("tasks", (("app_id", "TEXT DEFAULT ''"),)),
            ("grants", (("source_ref", "TEXT DEFAULT ''"),)),
            ("subagents", (("memory_scope", "TEXT DEFAULT 'inherit'"),
                           ("skills_locked", "INTEGER DEFAULT 1"),
                           # which executor profile (hands) it works with; '' = default
                           ("profile", "TEXT DEFAULT ''"),
                           # the models it tries after its pin, in order (fabric.agent_brain)
                           ("backups", "TEXT DEFAULT '[]'"))),
            # provenance for a flow the model drafted: which model, what it assumed, what
            # it had to drop, and which agents came with it (so Discard can clean up)
            # `job` is the recipe a flow came out of (agentos/jobs.py), or '' for one
            # written by hand. Kept on the row rather than guessed from the description,
            # because "which of my jobs are still running?" has to survive somebody
            # renaming one.
            ("flows", (("draft", "TEXT DEFAULT '{}'"), ("job", "TEXT DEFAULT ''"))),
            # Who owns this trigger. A webhook arrives with no cookie, so without
            # this the fire resolves to the MACHINE — on a multi-user box that means
            # somebody's flow running against the wrong home, or (because the trigger
            # lives in its owner's database) not being found at all. '' is the
            # single-user machine, exactly as everywhere else.
            ("flow_triggers", (("uid", "TEXT DEFAULT ''"),
                               ("secret_rotated_at", "REAL DEFAULT 0"),
                               ("secret_expires_at", "REAL DEFAULT 0"))),
        ):
            have = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})").fetchall()}
            for col, ddl in columns:
                if col not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
        # Indexes that only exist once the columns above do (executescript ran the
        # CREATE INDEX statements before these ALTERs on a pre-spaces database).
        for ddl in (
            "CREATE INDEX IF NOT EXISTS idx_memories_space ON memories(space_id, scope)",
            "CREATE INDEX IF NOT EXISTS idx_kg_edges_src ON kg_edges(src)",
            "CREATE INDEX IF NOT EXISTS idx_kg_edges_dst ON kg_edges(dst)",
            "CREATE INDEX IF NOT EXISTS idx_kg_edges_space ON kg_edges(space_id)",
            "CREATE INDEX IF NOT EXISTS idx_logs_space ON logs(space_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_logs_conv ON logs(conversation_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_fabric_runs_space ON fabric_runs(space_id, started_at)",
        ):
            self.db.execute(ddl)

    def factory_reset(self):
        """Wipe every table (profile, memory, apps, logs, fabric, …) but keep the schema.
        Used by the first-run wizard's 'start fresh' flow."""
        tables = [r["name"] for r in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        for t in tables:
            self.db.execute(f"DELETE FROM {t}")
        self.db.commit()
        # no rows, so no chain: the next decision starts a new one under a new key
        forget_ledger_anchor(self.path)
        with contextlib.suppress(OSError):
            _ledger_files(self.path)[0].unlink()
        self._ledger_state = None
        self._audit_head_cache = None

    # -- conversations ------------------------------------------------------

    def create_conversation(self, title: str = "New chat", origin: str = "user",
                            space_id: str = "", cid: str = "") -> str:
        cid = cid or uuid.uuid4().hex[:12]
        now = time.time()
        self.db.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at, origin, space_id) "
            "VALUES (?,?,?,?,?,?)",
            (cid, title, now, now, origin or "user", space_id or ""),
        )
        self.db.commit()
        return cid

    def touch_conversation(self, cid: str, title: str | None = None):
        # new activity re-arms the session-memory rollup for this conversation
        if title:
            self.db.execute(
                "UPDATE conversations SET updated_at=?, rolled_up=0, title=? WHERE id=?",
                (time.time(), title, cid),
            )
        else:
            self.db.execute("UPDATE conversations SET updated_at=?, rolled_up=0 WHERE id=?",
                            (time.time(), cid))
        self.db.commit()

    def get_conversation(self, cid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        return dict(row) if row else None

    def set_summary(self, cid: str, summary: str, upto: str, added: int = 0):
        """Persist the rolling summary of turns that fell out of the context
        budget. `summary_msgs` accumulates because it counts how much of the
        thread the summary now stands for, not how much the last pass ate."""
        self.db.execute(
            "UPDATE conversations SET summary=?, summary_upto=?, "
            "summary_msgs=COALESCE(summary_msgs,0)+? WHERE id=?",
            (summary or "", upto or "", int(added or 0), cid))
        self.db.commit()

    def set_conversation_mode(self, cid: str, mode: str) -> bool:
        """How much one chat asks its person: ask, auto, dont, or '' for the account's own.
        Only a person's route calls this; no agent tool reaches it (policy.chat_mode)."""
        cur = self.db.execute("UPDATE conversations SET mode=? WHERE id=?", (mode or "", cid))
        self.db.commit()
        return bool(cur.rowcount)

    def set_conversation_space(self, cid: str, space_id: str):
        """Move a conversation into a space. Its session memories move with it —
        they were learned in that thread, so leaving them behind would split one
        conversation's knowledge across two scopes."""
        self.db.execute("UPDATE conversations SET space_id=? WHERE id=?", (space_id or "", cid))
        self.db.execute(
            "UPDATE memories SET space_id=? WHERE scope='session' AND conversation_id=?",
            (space_id or "", cid))
        self.db.commit()

    def claim_conversation(self, cid: str, ref: str, name: str | None = None) -> None:
        """Mark a conversation as a session of one phone chat (phonesessions.py). A
        conversation that already belongs to a chat is never moved to another."""
        self.db.execute("UPDATE conversations SET channel_ref=? WHERE id=? AND "
                        "COALESCE(channel_ref,'') IN ('', ?)", (ref, cid, ref))
        if name is not None:
            self.db.execute("UPDATE conversations SET channel_name=? WHERE id=? AND channel_ref=?",
                            (name, cid, ref))
        self.db.commit()

    def channel_conversations(self, ref: str, limit: int = 10) -> list[dict]:
        """One phone chat's sessions, newest first, with how much is in each."""
        if not ref:
            return []
        rows = self.db.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id) AS msgs, "
            "(SELECT m.content FROM messages m WHERE m.conversation_id=c.id AND m.role='user' "
            " ORDER BY m.created_at LIMIT 1) AS first "
            "FROM conversations c WHERE c.channel_ref=? ORDER BY c.updated_at DESC LIMIT ?",
            (ref, int(limit))).fetchall()
        return [dict(r) for r in rows]

    def list_conversations(self, limit: int = 100, space: str = "") -> list[dict]:
        sql, params = "SELECT * FROM conversations WHERE 1=1", []
        clause, sp = self._space_clause(space)
        sql += clause
        params += sp
        rows = self.db.execute(
            sql + " ORDER BY updated_at DESC LIMIT ?", (*params, limit)).fetchall()
        return [dict(r) for r in rows]

    def delete_conversation(self, cid: str):
        self.db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        self.db.execute("DELETE FROM message_versions WHERE conversation_id=?", (cid,))
        self.db.execute("DELETE FROM stage_scenes WHERE conversation_id=?", (cid,))
        self.db.execute("DELETE FROM memories WHERE scope='session' AND conversation_id=?", (cid,))
        self.db.execute("DELETE FROM conversations WHERE id=?", (cid,))
        with contextlib.suppress(dbcrypt.OperationalError):          # made the first time a chat is about a goal (chatgoal.py)
            self.db.execute("DELETE FROM chat_goals WHERE conversation_id=?", (cid,))
        with contextlib.suppress(dbcrypt.OperationalError):          # the names given to its paths (chatpaths.py)
            self.db.execute("DELETE FROM chat_paths WHERE conversation_id=?", (cid,))
        self.db.commit()

    # -- messages -----------------------------------------------------------

    def add_message(self, cid: str, role: str, content: str, meta: dict | None = None) -> str:
        mid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO messages (id, conversation_id, role, content, meta, created_at) VALUES (?,?,?,?,?,?)",
            (mid, cid, role, content, json.dumps(meta or {}), time.time()),
        )
        if role == "user":
            # A person's message puts its chat at the top of the list NOW, wherever it came from
            # (Chat, Telegram, WhatsApp, a Zero). Every surface bumped it only after the reply,
            # so a turn that stuck left its chat where it was, often past the list's 100.
            self.db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (time.time(), cid))
        self.db.commit()
        return mid

    def get_messages(self, cid: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at", (cid,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["meta"] = json.loads(d.get("meta") or "{}")
            out.append(d)
        return out

    # -- versions: edit and try again ---------------------------------------

    def _tail_version(self, cid: str, msgs: list[dict], pos: int) -> None:
        """Keep the conversation's tail from `pos` as one version, with every version deeper
        than it inside, and take it out of the thread."""
        tail = [dict(m) for m in msgs[pos:]]
        if not tail:
            return
        older = self.db.execute("SELECT body FROM message_versions WHERE conversation_id=? AND position=?",
                                (cid, pos)).fetchall()
        n = [int((json.loads(r["body"] or "{}").get("n") or 0)) for r in older]
        head = dict(tail[0].get("meta") or {})
        here = int(head.get("version") or 0) or (max(n, default=0) + 1)
        head["version"] = here
        tail[0]["meta"] = head
        deeper = [dict(r) for r in self.db.execute(
            "SELECT * FROM message_versions WHERE conversation_id=? AND position>?", (cid, pos)).fetchall()]
        body = {"n": here, "messages": tail, "deeper": deeper}
        self.db.execute("INSERT INTO message_versions (id, conversation_id, position, created_at, body) "
                        "VALUES (?,?,?,?,?)", (uuid.uuid4().hex[:12], cid, pos, time.time(), json.dumps(body)))
        self.db.execute("DELETE FROM message_versions WHERE conversation_id=? AND position>?", (cid, pos))
        self.db.executemany("DELETE FROM messages WHERE id=?", [(m["id"],) for m in tail])
        # a long chat's summary that reaches into what was taken out would go on telling the brain about it
        self.db.executemany("UPDATE conversations SET summary='', summary_upto='', summary_msgs=0 WHERE id=? AND summary_upto=?", [(cid, m["id"]) for m in tail])

    def rewind(self, cid: str, mid: str) -> dict:
        """Take a message back for editing or asking again. A user message is taken back
        itself; an answer takes back the question before it. What it replaces is kept as a
        version (`versions`), and the executor's session goes with it: a resumed CLI session
        still remembers the turns taken out, so the next turn starts a new one and is told
        the thread so far (executors.carry_over with no session)."""
        msgs = self.get_messages(cid)
        at = next((i for i, m in enumerate(msgs) if m["id"] == mid), -1)
        if at < 0:
            raise KeyError("that message isn't in this conversation")
        pos = at
        while pos >= 0 and msgs[pos]["role"] != "user":
            pos -= 1
        if pos < 0:
            raise ValueError("there's no question before that answer to ask again")
        ask = msgs[pos]
        self._tail_version(cid, msgs, pos)
        self.db.execute("UPDATE conversations SET exec_session='' WHERE id=?", (cid,))
        self.db.commit()
        meta = ask.get("meta") or {}
        return {"position": pos, "text": ask.get("content") or "",
                "images": meta.get("images") or [], "files": meta.get("files") or [],
                "next": self.next_version(cid, pos)}

    def version_here(self, cid: str) -> int:
        """The version number a new message here starts, or 0 when nothing was taken back here."""
        pos = self.db.execute("SELECT COUNT(*) AS n FROM messages WHERE conversation_id=?",
                              (cid,)).fetchone()["n"]
        got = self.versions(cid).get(int(pos)) or []
        return max((v["n"] for v in got), default=0) + 1 if got else 0

    def versions(self, cid: str) -> dict[int, list[dict]]:
        """{position: [{id, n}]} of the versions kept, oldest first."""
        out: dict[int, list[dict]] = {}
        for r in self.db.execute("SELECT id, position, body FROM message_versions WHERE conversation_id=? "
                                 "ORDER BY created_at", (cid,)).fetchall():
            n = int(json.loads(r["body"] or "{}").get("n") or 0)
            out.setdefault(int(r["position"]), []).append({"id": r["id"], "n": n})
        for v in out.values():
            v.sort(key=lambda x: x["n"])
        return out

    def next_version(self, cid: str, pos: int) -> int:
        """The number the next tail at `pos` will carry."""
        got = self.versions(cid).get(pos) or []
        return max((v["n"] for v in got), default=0) + 1

    def switch_version(self, cid: str, vid: str) -> dict:
        """Put a kept version back: the tail there now is kept in its place."""
        r = self.db.execute("SELECT * FROM message_versions WHERE id=? AND conversation_id=?",
                            (vid, cid)).fetchone()
        if not r:
            raise KeyError("that version isn't kept any more")
        pos, body = int(r["position"]), json.loads(r["body"] or "{}")
        msgs = self.get_messages(cid)
        if pos > len(msgs):
            raise ValueError("the conversation before that version has changed")
        self._tail_version(cid, msgs, pos)
        self.db.execute("DELETE FROM message_versions WHERE id=?", (vid,))
        for m in body.get("messages") or []:
            self.db.execute("INSERT OR REPLACE INTO messages (id, conversation_id, role, content, meta, created_at) "
                            "VALUES (?,?,?,?,?,?)", (m["id"], cid, m["role"], m.get("content") or "",
                                                     json.dumps(m.get("meta") or {}), m.get("created_at") or time.time()))
        for d in body.get("deeper") or []:
            self.db.execute("INSERT OR REPLACE INTO message_versions (id, conversation_id, position, created_at, body) "
                            "VALUES (?,?,?,?,?)", (d["id"], cid, d["position"], d["created_at"], d["body"]))
        self.db.execute("UPDATE conversations SET exec_session='' WHERE id=?", (cid,))
        self.db.commit()
        return {"position": pos, "n": int(body.get("n") or 0)}

    # -- long-term memory ---------------------------------------------------

    def add_memory(self, content: str, scope: str = "user",
                   conversation_id: str | None = None, source: str = "agent",
                   pinned: int = 0, space_id: str = "") -> str:
        content = (content or "").strip()
        if not content:
            return ""
        if scope not in ("user", "session"):
            scope = "user"
        if scope != "session":
            conversation_id = None
        space_id = space_id or ""
        # exact-duplicate guard (case-insensitive, same scope/conversation/space);
        # re-seeing a fact counts as confirmation, so refresh its recency.
        # The same sentence can be true globally AND inside a space with a
        # different meaning ("the deadline is Friday"), so the space is part of
        # the identity rather than something to collapse.
        row = self.db.execute(
            "SELECT id FROM memories WHERE lower(content)=lower(?) AND scope=? "
            "AND (conversation_id IS ? OR conversation_id=?) AND COALESCE(space_id,'')=?",
            (content, scope, conversation_id, conversation_id or "", space_id)).fetchone()
        if row:
            self.db.execute("UPDATE memories SET updated_at=? WHERE id=?", (time.time(), row["id"]))
            self.db.commit()
            return row["id"]
        mid = uuid.uuid4().hex[:12]
        now = time.time()
        self.db.execute(
            "INSERT INTO memories (id, content, scope, conversation_id, pinned, source, "
            "space_id, updated_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (mid, content, scope, conversation_id, pinned, source, space_id, now, now),
        )
        self.db.commit()
        return mid

    #: ask for global-only memories (the Profile app's "regardless of project" view)
    GLOBAL_ONLY = "__global__"
    #: ask for ONE space's rows and nothing global: a Zero's section on its hub
    #: (zeromind.py). The other half of the visibility rule, kept beside it.
    ONLY = "__only__:"

    @classmethod
    def only(cls, sid: str) -> str:
        return f"{cls.ONLY}{sid}"

    # A Zero's section is the one kind of space that does not see the global rows. Whatever
    # is asked in it is answered to whoever stands at that Zero's screen, so the hub's own
    # memory stays out of the prompt, recall and the graph, for the lead and for anybody it
    # hands to. Decided here because the turn's space is all those doors have in common.
    def section_ids(self) -> set:
        ids = getattr(self, "_section_ids", None)
        if ids is None:
            ids = self._section_ids = {r["id"] for r in self.db.execute(
                "SELECT id FROM spaces WHERE COALESCE(section,0)=1").fetchall()}
        return ids

    def is_section(self, sid: str) -> bool:
        return bool(sid) and sid in self.section_ids()

    def mark_section(self, sid: str) -> None:
        if sid and sid not in self.section_ids():
            self.db.execute("UPDATE spaces SET section=1 WHERE id=?", (sid,))
            self.db.commit()
            self.section_ids().add(sid)

    def search_memories(self, query: str = "", limit: int = 20, scope: str = "",
                        conversation_id: str = "", space: str = "") -> list[dict]:
        """Search memory. `space` widens nothing and hides nothing global: passing a
        space means "what is true here", which is this space's memories UNION the
        ones true everywhere (a Zero's section excepted: see section_ids). Pass
        Store.GLOBAL_ONLY for global alone."""
        if self.is_section(space):
            space = self.only(space)
        where, params = [], []
        if scope:
            where.append("scope=?")
            params.append(scope)
        if conversation_id:
            where.append("conversation_id=?")
            params.append(conversation_id)
        if space == self.GLOBAL_ONLY:
            where.append("COALESCE(space_id,'')=''")
        elif space.startswith(self.ONLY):
            where.append("COALESCE(space_id,'')=?")
            params.append(space[len(self.ONLY):] or "\x00")
        elif space:
            where.append("COALESCE(space_id,'') IN ('', ?)")
            params.append(space)
        if query:
            words = [w for w in query.split() if w]
            where.append("(" + " OR ".join("content LIKE ?" for _ in words) + ")")
            params.extend(f"%{w}%" for w in words)
        clause = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.execute(
            f"SELECT * FROM memories {clause} "
            f"ORDER BY pinned DESC, COALESCE(updated_at, created_at) DESC LIMIT ?",
            (*params, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def find_memory(self, content: str, scope: str = "user") -> dict | None:
        """Exact (case-insensitive) content match — used to apply supersedes/retractions."""
        row = self.db.execute(
            "SELECT * FROM memories WHERE lower(content)=lower(?) AND scope=?",
            ((content or "").strip(), scope)).fetchone()
        return dict(row) if row else None

    def update_memory(self, mid: str, content: str | None = None,
                      pinned: int | None = None, scope: str | None = None,
                      space_id: str | None = None):
        """Edit a memory in place. scope='user' also clears conversation_id (promote).
        space_id='' promotes it out of its space to true-everywhere, which is the
        other half of the same gesture. A content change resets the embedding so
        semantic recall re-indexes it."""
        sets, params = [], []
        if space_id is not None:
            sets.append("space_id=?")
            params.append(space_id)
        if content is not None:
            sets.append("content=?")
            params.append(content.strip())
            sets.append("embedding=NULL")
        if pinned is not None:
            sets.append("pinned=?")
            params.append(1 if pinned else 0)
        if scope in ("user", "session"):
            sets.append("scope=?")
            params.append(scope)
            if scope == "user":
                sets.append("conversation_id=NULL")
        if not sets:
            return
        sets.append("updated_at=?")
        params.append(time.time())
        self.db.execute(f"UPDATE memories SET {', '.join(sets)} WHERE id=?", (*params, mid))
        self.db.commit()

    def memories_missing_embedding(self, limit: int = 64) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, content FROM memories WHERE embedding IS NULL LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def set_memory_embedding(self, mid: str, vector_json: str):
        self.db.execute("UPDATE memories SET embedding=? WHERE id=?", (vector_json, mid))
        self.db.commit()

    def delete_memory(self, mid: str):
        self.db.execute("DELETE FROM memories WHERE id=?", (mid,))
        self.db.commit()

    def clear_messages(self, cid: str):
        """Wipe a conversation's turns — INCLUDING the executor's own session.

        Leaving the session behind is the version of this that looks like it
        worked: the transcript empties, the toast says "session cleared", and the
        next turn resumes an external agent that still remembers everything. The
        two have to be cleared together or "clear" means two different things
        depending on which engine is answering.
        """
        self.db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        self.db.execute("DELETE FROM message_versions WHERE conversation_id=?", (cid,))
        self.db.execute("UPDATE conversations SET exec_session='' WHERE id=?", (cid,))
        self.db.commit()

    def exec_session(self, cid: str) -> str:
        """The external executor's session id for this chat, or ''."""
        row = self.db.execute("SELECT exec_session FROM conversations WHERE id=?",
                              (cid,)).fetchone()
        return (row["exec_session"] if row else "") or ""

    def set_exec_session(self, cid: str, sid: str) -> None:
        self.db.execute("UPDATE conversations SET exec_session=? WHERE id=?",
                        (sid or "", cid))
        self.db.commit()

    # -- session rollup -------------------------------------------------------

    def rollup_candidates(self, idle_before: float) -> list[dict]:
        """Conversations idle since `idle_before` that still hold un-distilled session memories."""
        rows = self.db.execute(
            "SELECT c.* FROM conversations c WHERE COALESCE(c.rolled_up,0)=0 AND c.updated_at<? "
            "AND EXISTS (SELECT 1 FROM memories m WHERE m.scope='session' AND m.conversation_id=c.id)",
            (idle_before,)).fetchall()
        return [dict(r) for r in rows]

    def mark_rolled_up(self, cid: str):
        self.db.execute("UPDATE conversations SET rolled_up=1 WHERE id=?", (cid,))
        self.db.commit()

    # -- logs ----------------------------------------------------------------

    def log(self, kind: str, message: str, meta: dict | None = None,
            conversation_id: str = "", space_id: str = ""):
        meta = meta or {}
        # Callers have always passed the conversation inside meta. It is a real
        # column now, so accept it from either place rather than making every
        # call site change at once.
        conversation_id = conversation_id or str(meta.get("conversation_id") or "")
        space_id = space_id or str(meta.get("space_id") or "")
        self.db.execute(
            "INSERT INTO logs (id, kind, message, meta, conversation_id, space_id, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uuid.uuid4().hex[:12], kind, message[:2000], json.dumps(meta)[:4000],
             conversation_id, space_id, time.time()),
        )
        self.db.commit()

    def list_logs(self, kind: str = "", limit: int = 300, q: str = "",
                  space: str = "", conversation_id: str = "") -> list[dict]:
        sql, params = "SELECT * FROM logs WHERE 1=1", []
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        if conversation_id:
            sql += " AND conversation_id=?"
            params.append(conversation_id)
        if space == self.GLOBAL_ONLY:
            sql += " AND COALESCE(space_id,'')=''"
        elif space:
            sql += " AND COALESCE(space_id,'') IN ('', ?)"
            params.append(space)
        if q:
            sql += " AND (message LIKE ? OR meta LIKE ?)"
            params += [f"%{q}%", f"%{q}%"]
        rows = self.db.execute(sql + " ORDER BY created_at DESC LIMIT ?",
                               (*params, limit)).fetchall()
        return [dict(r) for r in rows]

    def clear_logs(self):
        self.db.execute("DELETE FROM logs")
        self.db.commit()

    # -- retention: the tables that grow forever, and the ones that must not be
    #    touched ---------------------------------------------------------------
    #
    # Nothing in this database was ever deleted by age. On a laptop that is
    # merely untidy; on a Raspberry Pi with an SD card it is the failure mode —
    # a machine doing its job every day fills its own disk, and the first
    # symptom is the OS being unable to write anything, including the log that
    # would say why.
    #
    # What is pruned is TELEMETRY: the free-text operator diary, per-run step
    # events, and token accounting past the window anybody reports on. What is
    # NOT pruned is anything somebody would miss:
    #
    #   · `audit` — hash-chained and tamper-evident. Deleting rows is exactly
    #     what `audit_verify()` exists to detect, so a retention sweep here
    #     would make the ledger permanently "broken" by design.
    #   · messages, memories, assets, apps, flows, the timeline — the user's own
    #     work and history. Age is not consent to delete it.

    #: Defaults in days. Generous rather than aggressive: the point is a ceiling,
    #: not a tidy database.
    RETENTION = {"logs_days": 30, "events_days": 30, "usage_days": 365}

    def prune(self, logs_days: int = 30, events_days: int = 30,
              usage_days: int = 365) -> dict:
        """Delete telemetry older than the given windows. Returns what went.

        0 for any window means "keep it forever" — a machine somebody is
        debugging must be able to switch this off without editing code.
        """
        now = time.time()
        gone: dict[str, int] = {}

        def cut(table: str, column: str, days: int, where: str = "") -> None:
            if days <= 0:
                return
            n = self.db.execute(
                f"SELECT count(*) FROM {table} WHERE {column} < ?{where}",
                (now - days * 86400,)).fetchone()[0]
            if not n:
                return
            self.db.execute(f"DELETE FROM {table} WHERE {column} < ?{where}",
                            (now - days * 86400,))
            gone[table] = n

        cut("logs", "created_at", logs_days)
        cut("usage", "ts", usage_days)
        cut("task_runs", "started_at", usage_days)   # a year of what the schedules did
        # Events belong to a run: they are the step-by-step trace, by far the
        # biggest writer here, and the run row itself is kept so the history of
        # WHAT ran is intact even once the trace has aged out.
        cut("fabric_events", "ts", events_days)
        # time travel keeps a week of checkpoints and the copies they point at
        from . import timetravel
        with contextlib.suppress(Exception):
            n = timetravel.prune(self.db, Path(self.path).parent)
            if n:
                gone["checkpoints"] = n
        if gone:
            self.db.commit()
            # The WAL is where the freed pages live until somebody checkpoints.
            # Without this a prune can leave the DIRECTORY bigger than it was.
            with contextlib.suppress(Exception):
                self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                self.db.execute("PRAGMA optimize")
        return gone

    def db_bytes(self) -> int:
        """How much disk this database is actually using, WAL included."""
        total = 0
        for suffix in ("", "-wal", "-shm"):
            with contextlib.suppress(OSError):
                total += os.path.getsize(str(self.path) + suffix)
        return total

    # -- the access ledger ----------------------------------------------------

    def usage_add(self, model: str, tokens_in: int, tokens_out: int,
                  cost_usd: float | None = None, surface: str = "", principal: str = "user",
                  conversation_id: str = "", space_id: str = "", kind: str = "chat",
                  cost_src: str | None = None) -> str:
        """Record what one turn spent. Never raises — a bookkeeping failure must
        not cost the user the answer they were waiting for."""
        uid = uuid.uuid4().hex[:12]
        try:
            self.db.execute(
                "INSERT INTO usage (id, ts, model, surface, principal, conversation_id, "
                "space_id, tokens_in, tokens_out, cost_usd, kind, cost_src) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uid, time.time(), model or "", surface or "", principal or "user",
                 conversation_id or "", space_id or "", int(tokens_in or 0),
                 int(tokens_out or 0), cost_usd, kind or "chat",
                 # a direct caller with a cost (an agent CLI's bill) states it; without one it's unpriced
                 cost_src if cost_src is not None else ("reported" if cost_usd is not None else "")))
            self.db.commit()
        except Exception:  # pragma: no cover - defensive
            return ""
        return uid

    def usage_summary(self, since: float = 0, group: str = "model",
                      space: str = "", limit: int = 50) -> list[dict]:
        """Spend grouped by model, day, surface, kind or conversation.

        `priced` and `unpriced` are reported separately on purpose: a total that
        silently treats an unpriced local model as $0.00 reads as "this cost
        nothing", which is true for Ollama and false for anything else.
        """
        col = {"model": "model", "surface": "surface", "kind": "kind",
               "conversation": "conversation_id", "space": "space_id",
               "day": "CAST(ts/86400 AS INTEGER)"}.get(group, "model")
        sql = (f"SELECT {col} AS bucket, COUNT(*) n, SUM(tokens_in) tin, SUM(tokens_out) tout, "
               "SUM(COALESCE(cost_usd,0)) cost, SUM(CASE WHEN cost_usd IS NULL THEN 1 ELSE 0 END) "
               "unpriced FROM usage WHERE ts > ?")
        params: list = [since]
        clause, sp = self._space_clause(space)
        sql += clause
        params += sp
        rows = self.db.execute(sql + f" GROUP BY {col} ORDER BY cost DESC, tin DESC LIMIT ?",
                               (*params, limit)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["priced"] = d["n"] - d["unpriced"]
            if group == "day":
                d["bucket"] = time.strftime("%Y-%m-%d", time.gmtime(float(d["bucket"] or 0) * 86400))
            out.append(d)
        return out

    def _audit_head(self) -> tuple[int, str]:
        """The (seq, row_hash) of the last chained row, cached. Seeded from the DB
        once so a restart continues the chain instead of forking it."""
        head = getattr(self, "_audit_head_cache", None)
        if head is None:
            row = self.db.execute(
                "SELECT seq, row_hash FROM audit WHERE seq>0 ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            head = (int(row["seq"]), row["row_hash"] or "") if row else (0, "")
            self._audit_head_cache = head
        return head

    @staticmethod
    def _audit_hash(prev_hash: str, fields: tuple) -> str:
        # The old, unkeyed link: rows up to a ledger's boundary keep verifying by it.
        payload = json.dumps([prev_hash, *fields], separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _ledger(self) -> dict | None:
        """This ledger's key and boundary, minted the first time. Every row from here on is
        keyed; the rows before it verify as they always did, up to the recorded boundary."""
        got = getattr(self, "_ledger_state", None)
        if got is None:
            got = load_ledger_key(self.path)
            if got is None:
                got = mint_ledger_key(self.db, self.path)
            self._ledger_state = got
        return got

    def audit_add(self, principal_kind: str = "", principal_id: str = "", surface: str = "",
                  action: str = "", resource: str = "", effect: str = "", rule: str = "",
                  risk: str = "", reason: str = "", space_id: str = "",
                  conversation_id: str = "", run_id: str = "", outcome: str = "",
                  detail: str = "", duration_ms: int = 0, uid: str = "") -> str:
        """Record one access decision, chained to the one before it. Never raises: an
        audit write that fails must not take a turn down with it, but it must also
        never fail silently, so the failure goes to the operator log — and the caller
        learns of it by the returned id being '' (which is how fail-closed mode, if
        enabled, refuses an unlogged action)."""
        aid = uuid.uuid4().hex[:12]
        now = time.time()
        res, rea = resource[:500], reason[:500]
        det = detail[:1000]
        try:
            with self._audit_lock:
                key = (self._ledger() or {}).get("k") or b""
                # A `bento` verb in another process writes this ledger too. Without this its
                # row and the server's next one both took the same seq, and the chain forked.
                dv = self.outside_writes()
                if dv != getattr(self, "_audit_dv", None):
                    self._audit_dv = dv
                    self._audit_head_cache = None
                for _ in range(8):
                    prev_seq, prev_hash = self._audit_head()
                    seq = prev_seq + 1
                    row_hash = ledger_mac(key, prev_hash, (
                        seq, round(now, 6), uid, principal_kind, principal_id, surface, space_id or "",
                        conversation_id or "", run_id or "", action, res, effect, rule, risk, rea))
                    cur = self.db.execute(
                        "INSERT INTO audit (id, ts, uid, principal_kind, principal_id, surface, "
                        "space_id, conversation_id, run_id, action, resource, effect, rule, risk, "
                        "reason, outcome, detail, duration_ms, seq, prev_hash, row_hash, created_at, "
                        "out_mac) SELECT ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,? "
                        "WHERE NOT EXISTS (SELECT 1 FROM audit WHERE seq=?)",
                        (aid, now, uid, principal_kind, principal_id, surface, space_id or "",
                         conversation_id or "", run_id or "", action, res, effect, rule,
                         risk, rea, outcome, det, int(duration_ms),
                         seq, prev_hash, row_hash, now,
                         outcome_mac(key, row_hash, outcome, det, int(duration_ms)), seq))
                    self.db.commit()
                    if cur.rowcount:
                        break
                    self._audit_head_cache = None   # somebody took that seq: read the head again
                else:
                    raise dbcrypt.OperationalError("could not find the ledger's head")
                self._audit_head_cache = (seq, row_hash)   # only after the row is committed
                self._write_anchor(seq, row_hash)
        except Exception as e:  # pragma: no cover - defensive
            try:
                self.db.execute(
                    "INSERT INTO logs (id, kind, message, meta, created_at) VALUES (?,?,?,?,?)",
                    (uuid.uuid4().hex[:12], "error", f"audit write failed: {e}", "{}", now))
                self.db.commit()
            except Exception:
                pass
            return ""
        return aid

    def _write_anchor(self, seq: int, row_hash: str) -> None:
        """A descriptor kept open, because this is on every decision: 3 µs against 15 to open one.
        A deleted anchor is noticed by nlink, so it is written again, never into a lost file."""
        with contextlib.suppress(OSError):
            fd = getattr(self, "_anchor_fd", None)
            if fd is None or os.fstat(fd).st_nlink == 0:
                if fd is not None:
                    os.close(fd)
                fd = self._anchor_fd = os.open(_ledger_files(self.path)[1], os.O_WRONLY | os.O_CREAT, 0o600)
            os.pwrite(fd, _anchor_bytes(seq, row_hash), 0)

    def __del__(self):
        with contextlib.suppress(Exception):
            if getattr(self, "_anchor_fd", None) is not None:
                os.close(self._anchor_fd)

    def audit_keyed(self) -> bool:
        """Make sure this ledger has its key, at a moment a slow first walk is nobody's turn."""
        return self._ledger() is not None

    def audit_verify(self, limit: int | None = None) -> dict:
        """Walk the chain and report the first break, or that it is intact (`verify_chain`).
        Read here as well as on the timer, so the Verify button can't say something else."""
        return verify_chain(self.db, self.path, limit=limit)

    def audit_finish(self, aid: str, outcome: str, detail: str = "", duration_ms: int = 0):
        """Stamp the result onto a decision already recorded. The decision itself is
        never rewritten: only the outcome columns, each time with a MAC bound to the row,
        so a later edit of what happened is seen as well as an edit of what was decided."""
        if not aid:
            return
        det = (detail or "")[:1000]
        row = self.db.execute("SELECT * FROM audit WHERE id=?", (aid,)).fetchone()
        mac = ""
        if row:
            # Signed when the row is: asked of the row, never of the key's boundary. A ledger started
            # again after its key was made has keyed rows below the boundary, and an unsigned outcome
            # there read as tampering the moment the ledger was checked from row 1.
            key = (self._ledger() or {}).get("k") or b""
            if key and int(row["seq"] or 0) > 0 and constcmp.same(
                    ledger_mac(key, row["prev_hash"] or "", _old_fields(row)), row["row_hash"] or ""):
                mac = outcome_mac(key, row["row_hash"] or "", outcome, det, int(duration_ms))
        self.db.execute(
            "UPDATE audit SET outcome=?, detail=?, duration_ms=?, out_mac=? WHERE id=?",
            (outcome, det, int(duration_ms), mac, aid))
        self.db.commit()

    def audit_list(self, limit: int = 300, effect: str = "", action: str = "",
                   principal_kind: str = "", surface: str = "", space: str = "",
                   since: float = 0.0, q: str = "") -> list[dict]:
        sql, params = "SELECT * FROM audit WHERE 1=1", []
        for col, val in (("effect", effect), ("action", action),
                         ("principal_kind", principal_kind), ("surface", surface)):
            if val:
                sql += f" AND {col}=?"
                params.append(val)
        if since:
            sql += " AND ts>=?"
            params.append(since)
        if space == self.GLOBAL_ONLY:
            sql += " AND COALESCE(space_id,'')=''"
        elif space:
            sql += " AND COALESCE(space_id,'') IN ('', ?)"
            params.append(space)
        if q:
            sql += " AND (resource LIKE ? OR reason LIKE ? OR detail LIKE ?)"
            params += [f"%{q}%"] * 3
        rows = self.db.execute(sql + " ORDER BY ts DESC LIMIT ?", (*params, limit)).fetchall()
        return [dict(r) for r in rows]

    def audit_summary(self, since: float = 0.0, space: str = "") -> dict:
        """Counts for the Audit app's header: what was allowed, denied and asked,
        and which resources were refused most. Cheap enough to poll.

        `space` narrows exactly as `audit_list` does. The header counted every space
        while the list showed one: "2 denied" above "Nothing in this period" when the
        refusals happened in another company's space."""
        # A permission CHANGE (grant.write / grant.revoke) is a row in the ledger too,
        # and its effect is the effect of the rule it wrote. Counted with the decisions,
        # a mission writing its "may not remember" deny rows read as the most refused
        # thing on the machine when nothing had been refused. Found by the walk.
        conds, params = [], []
        if since:
            conds.append("ts>=?")
            params.append(since)
        if space == self.GLOBAL_ONLY:
            conds.append("COALESCE(space_id,'')=''")
        elif space:
            conds.append("COALESCE(space_id,'') IN ('', ?)")
            params.append(space)
        where = ("WHERE " + " AND ".join(conds)) if conds else ""
        dec = where + (" AND" if where else "WHERE") + " action NOT LIKE 'grant.%'"
        effects = {r["effect"]: r["n"] for r in self.db.execute(
            f"SELECT effect, COUNT(*) n FROM audit {dec} GROUP BY effect", params).fetchall()}
        changes = self.db.execute(
            f"SELECT COUNT(*) FROM audit {where + (' AND' if where else 'WHERE')} action LIKE 'grant.%'",
            params).fetchone()[0]
        top_denied = [dict(r) for r in self.db.execute(
            f"SELECT resource, action, COUNT(*) n FROM audit {dec} AND effect='deny' "
            f"GROUP BY resource, action ORDER BY n DESC LIMIT 10", params).fetchall()]
        by_surface = {r["surface"] or "unknown": r["n"] for r in self.db.execute(
            f"SELECT surface, COUNT(*) n FROM audit {where} GROUP BY surface", params).fetchall()}
        return {"effects": effects, "top_denied": top_denied, "by_surface": by_surface,
                "total": sum(effects.values()), "changes": changes}

    # -- knowledge graph ------------------------------------------------------

    def _kg_node(self, name: str, ntype: str = "") -> str:
        name = name.strip()
        row = self.db.execute("SELECT id, type FROM kg_nodes WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        if row:
            if ntype and not row["type"]:
                self.db.execute("UPDATE kg_nodes SET type=? WHERE id=?", (ntype, row["id"]))
            return row["id"]
        nid = uuid.uuid4().hex[:12]
        self.db.execute("INSERT INTO kg_nodes (id, name, type, created_at) VALUES (?,?,?,?)",
                        (nid, name, ntype, time.time()))
        self.db.commit()
        return nid

    def kg_add(self, subject: str, relation: str, obj: str,
               subject_type: str = "", object_type: str = "", space_id: str = "", source: str = "") -> str:
        src = self._kg_node(subject, subject_type)
        dst = self._kg_node(obj, object_type)
        space_id = space_id or ""
        row = self.db.execute(
            "SELECT id FROM kg_edges WHERE src=? AND dst=? AND relation=? COLLATE NOCASE "
            "AND COALESCE(space_id,'')=?",
            (src, dst, relation.strip(), space_id)).fetchone()
        if row:
            return row["id"]
        eid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO kg_edges (id, src, dst, relation, space_id, source, created_at) VALUES (?,?,?,?,?,?,?)",
            (eid, src, dst, relation.strip(), space_id, str(source or "")[:80], time.time()))
        self.db.commit()
        return eid

    def kg_delete_edge(self, eid: str) -> bool:
        """One assertion taken back. Entities nothing else names go with it."""
        n = self.db.execute("DELETE FROM kg_edges WHERE id=?", (eid,)).rowcount
        if n:
            self.db.execute("DELETE FROM kg_nodes WHERE id NOT IN "
                            "(SELECT src FROM kg_edges UNION SELECT dst FROM kg_edges)")
        self.db.commit()
        return bool(n)

    def kg_unmined(self, limit: int = 30) -> list[dict]:
        """Durable memories the graph hasn't been filled from yet, newest first."""
        rows = self.db.execute(
            "SELECT id, content, space_id FROM memories WHERE scope='user' "
            "AND id NOT IN (SELECT memory_id FROM kg_mined) ORDER BY created_at DESC LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) for r in rows]

    def kg_mark_mined(self, ids) -> None:
        now = time.time()
        self.db.executemany("INSERT OR IGNORE INTO kg_mined (memory_id, at) VALUES (?,?)",
                            [(i, now) for i in ids])
        self.db.commit()

    def _space_clause(self, space: str, col: str = "space_id") -> tuple[str, list]:
        """The one visibility rule, in one place: a space sees its own rows and the
        global ones, and a Zero's section only its own (section_ids). Returns ('', []) when
        no space was asked for."""
        if self.is_section(space):
            space = self.only(space)
        if space == self.GLOBAL_ONLY:
            return f" AND COALESCE({col},'')=''", []
        if space.startswith(self.ONLY):
            return f" AND COALESCE({col},'')=?", [space[len(self.ONLY):] or "\x00"]
        if space:
            return f" AND COALESCE({col},'') IN ('', ?)", [space]
        return "", []

    def kg_graph(self, space: str = "") -> dict:
        """The graph as seen from `space`. Edges carry the scope; a node is present
        when a visible edge touches it, so entities are never duplicated per space.
        Orphan nodes (no edges at all) are always included — they are usually a
        just-added entity waiting for its first assertion."""
        clause, params = self._space_clause(space, "e.space_id")
        edges = [dict(r) for r in self.db.execute(
            f"SELECT e.* FROM kg_edges e WHERE 1=1{clause}", params).fetchall()]
        if not space:
            nodes = [dict(r) for r in self.db.execute("SELECT * FROM kg_nodes").fetchall()]
            return {"nodes": nodes, "edges": edges}
        touched = {e["src"] for e in edges} | {e["dst"] for e in edges}
        nodes = []
        for r in self.db.execute("SELECT * FROM kg_nodes").fetchall():
            n = dict(r)
            attached = self.db.execute(
                "SELECT 1 FROM kg_edges WHERE src=? OR dst=? LIMIT 1", (n["id"], n["id"])).fetchone()
            if n["id"] in touched or (not attached and not space.startswith(self.ONLY)):
                nodes.append(n)
        return {"nodes": nodes, "edges": edges}

    def kg_delete_edges(self, space: str, node_id: str = "") -> int:
        """Remove the assertions one space made (optionally only those touching one
        entity). Entities are shared across spaces, so a section forgets what IT said
        about a thing and never the thing itself."""
        clause, params = self._space_clause(space, "space_id")
        if not clause:
            return 0
        if node_id:
            clause += " AND (src=? OR dst=?)"
            params = params + [node_id, node_id]
        n = self.db.execute(f"DELETE FROM kg_edges WHERE 1=1{clause}", params).rowcount
        self.db.commit()
        return n

    def kg_query(self, query: str, limit: int = 40, space: str = "") -> list[str]:
        """Return 'subject —relation→ object' lines whose endpoints or relation match
        the query words.

        This used to load the entire graph into Python and substring-match every
        rendered line, which is O(graph) for every recall on every turn. It is a
        join now, which is what made scoping cheap enough to add at all.
        """
        clause, params = self._space_clause(space, "e.space_id")
        words = [w for w in (query or "").split() if w]
        if words:
            ors, wp = [], []
            for w in words:
                ors.append("(s.name LIKE ? OR d.name LIKE ? OR e.relation LIKE ?)")
                wp += [f"%{w}%"] * 3
            clause += " AND (" + " OR ".join(ors) + ")"
            params = params + wp
        rows = self.db.execute(
            "SELECT s.name AS s, e.relation AS r, d.name AS o FROM kg_edges e "
            "JOIN kg_nodes s ON s.id = e.src JOIN kg_nodes d ON d.id = e.dst "
            f"WHERE 1=1{clause} ORDER BY e.created_at DESC LIMIT ?",
            (*params, limit)).fetchall()
        return [f"{r['s']} —{r['r']}→ {r['o']}" for r in rows]

    def kg_merge_nodes(self, keep_name: str, merge_names: list[str]) -> int:
        """Merge duplicate entities: repoint every edge from the merged nodes onto the kept
        node, drop the merged nodes, then remove self-loops and duplicate edges. Returns the
        number of nodes merged away."""
        keep = self.db.execute(
            "SELECT id FROM kg_nodes WHERE name=? COLLATE NOCASE", (keep_name.strip(),)).fetchone()
        if not keep:
            return 0
        kid, merged = keep["id"], 0
        for name in merge_names:
            row = self.db.execute(
                "SELECT id FROM kg_nodes WHERE name=? COLLATE NOCASE", ((name or "").strip(),)).fetchone()
            if not row or row["id"] == kid:
                continue
            self.db.execute("UPDATE kg_edges SET src=? WHERE src=?", (kid, row["id"]))
            self.db.execute("UPDATE kg_edges SET dst=? WHERE dst=?", (kid, row["id"]))
            self.db.execute("DELETE FROM kg_nodes WHERE id=?", (row["id"],))
            merged += 1
        if merged:
            self.db.execute("DELETE FROM kg_edges WHERE src=? AND dst=?", (kid, kid))
            self.db.execute(
                "DELETE FROM kg_edges WHERE id NOT IN "
                "(SELECT MIN(id) FROM kg_edges GROUP BY src, dst, lower(relation))")
        self.db.commit()
        return merged

    def kg_delete_node(self, nid: str):
        self.db.execute("DELETE FROM kg_edges WHERE src=? OR dst=?", (nid, nid))
        self.db.execute("DELETE FROM kg_nodes WHERE id=?", (nid,))
        self.db.commit()

    def kg_clear(self, space: str = ""):
        """Clear the graph. Clearing one space drops only its assertions and then
        the entities nothing points at any more — global facts survive."""
        if space:
            self.db.execute("DELETE FROM kg_edges WHERE COALESCE(space_id,'')=?", (space,))
            self.db.execute(
                "DELETE FROM kg_nodes WHERE id NOT IN "
                "(SELECT src FROM kg_edges UNION SELECT dst FROM kg_edges)")
        else:
            self.db.execute("DELETE FROM kg_edges")
            self.db.execute("DELETE FROM kg_nodes")
            self.db.execute("DELETE FROM kg_mined")     # filling from memory may run again
        self.db.commit()

    # -- spaces ---------------------------------------------------------------

    def create_space(self, name: str, description: str = "", icon: str = "",
                     colour: str = "", workspace: str = "") -> str:
        name = (name or "").strip()
        if not name:
            return ""
        row = self.db.execute("SELECT id FROM spaces WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        if row:
            return row["id"]
        sid = uuid.uuid4().hex[:12]
        now = time.time()
        self.db.execute(
            "INSERT INTO spaces (id, name, icon, colour, description, workspace, "
            "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            (sid, name, icon, colour, description, workspace, now, now))
        self.db.commit()
        self.timeline_add("space", title=f"Space '{name}' created", space_id=sid,
                          ref_table="spaces", ref_id=sid)
        return sid

    def list_spaces(self, include_archived: bool = False) -> list[dict]:
        sql = "SELECT * FROM spaces"
        if not include_archived:
            sql += " WHERE COALESCE(archived,0)=0"
        return [dict(r) for r in self.db.execute(sql + " ORDER BY updated_at DESC").fetchall()]

    def get_space(self, sid_or_name: str) -> dict | None:
        if not sid_or_name:
            return None
        row = self.db.execute(
            "SELECT * FROM spaces WHERE id=? OR name=? COLLATE NOCASE",
            (sid_or_name, sid_or_name)).fetchone()
        return dict(row) if row else None

    def update_space(self, sid: str, **fields) -> None:
        allowed = ("name", "icon", "colour", "description", "workspace", "archived")
        sets, params = [], []
        for k, v in fields.items():
            if k in allowed and v is not None:
                sets.append(f"{k}=?")
                params.append(v)
        if not sets:
            return
        sets.append("updated_at=?")
        params.append(time.time())
        self.db.execute(f"UPDATE spaces SET {', '.join(sets)} WHERE id=?", (*params, sid))
        self.db.commit()

    #: what to do with a space's contents when it is deleted
    SPACE_CONTENTS = ("archive", "global", "delete")
    #: every table that carries a space_id, so no disposition can silently miss one
    # The tables a space owns and a space-delete moves or removes. `audit` is
    # deliberately NOT here: deleting a project must never erase the security record
    # of what happened in it. The ledger is append-only by intent, so a space-delete
    # archives/moves the work but the audit trail of it survives — otherwise
    # "delete this space" is a one-click way to destroy evidence, reachable by
    # anything that can call the route.
    _SPACED = ("memories", "kg_edges", "conversations", "logs", "fabric_runs",
               "tasks", "assets", "timeline_events")

    def delete_space(self, sid: str, contents: str = "archive") -> dict:
        """Deleting a space must never silently orphan what is in it, so the caller
        has to say what happens to the contents:
          archive — nothing moves, the space just stops being offered (default)
          global  — its memories, facts and assets become true everywhere
          delete  — everything scoped to it goes too
        Returns a per-table count of what was touched, so the UI can say it out loud.
        """
        if contents not in self.SPACE_CONTENTS:
            contents = "archive"
        counts: dict[str, int] = {}
        if contents == "archive":
            self.update_space(sid, archived=1)
            return {"archived": 1}
        for table in self._SPACED:
            n = self.db.execute(
                f"SELECT COUNT(*) c FROM {table} WHERE COALESCE(space_id,'')=?", (sid,)).fetchone()["c"]
            if not n:
                continue
            counts[table] = n
            if contents == "global":
                self.db.execute(f"UPDATE {table} SET space_id='' WHERE COALESCE(space_id,'')=?", (sid,))
            else:
                self.db.execute(f"DELETE FROM {table} WHERE COALESCE(space_id,'')=?", (sid,))
        if contents == "delete":
            # entities left pointing at nothing after their assertions went
            self.db.execute(
                "DELETE FROM kg_nodes WHERE id NOT IN "
                "(SELECT src FROM kg_edges UNION SELECT dst FROM kg_edges)")
        self.db.execute("DELETE FROM spaces WHERE id=?", (sid,))
        self.db.commit()
        return counts

    def space_stats(self, sid: str) -> dict:
        """What is actually in a space — shown before deleting it, so 'delete' is
        never a guess."""
        out = {}
        for table in self._SPACED:
            out[table] = self.db.execute(
                f"SELECT COUNT(*) c FROM {table} WHERE COALESCE(space_id,'')=?",
                (sid,)).fetchone()["c"]
        return out

    # -- timeline -------------------------------------------------------------

    def timeline_add(self, kind: str, title: str, space_id: str = "", ref_table: str = "",
                     ref_id: str = "", meta: dict | None = None, ts: float | None = None) -> str:
        tid = uuid.uuid4().hex[:12]
        now = time.time()
        self.db.execute(
            "INSERT INTO timeline_events (id, space_id, ts, kind, ref_table, ref_id, title, "
            "meta, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (tid, space_id or "", ts if ts is not None else now, kind, ref_table, ref_id,
             (title or "")[:400], json.dumps(meta or {})[:2000], now))
        self.db.commit()
        return tid

    def timeline(self, space: str = "", kind: str = "", since: float = 0.0,
                 limit: int = 200) -> list[dict]:
        sql, params = "SELECT * FROM timeline_events WHERE 1=1", []
        clause, sp = self._space_clause(space)
        sql += clause
        params += sp
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        if since:
            sql += " AND ts>=?"
            params.append(since)
        rows = self.db.execute(sql + " ORDER BY ts DESC LIMIT ?", (*params, limit)).fetchall()
        return [dict(r) for r in rows]

    # -- assets ---------------------------------------------------------------

    def asset_add(self, sha256: str, path: str, kind: str, mime: str = "", size: int = 0,
                  title: str = "", prompt: str = "", source: str = "", origin_url: str = "",
                  conversation_id: str = "", run_id: str = "", space_id: str = "",
                  thumb: str = "", width: int = 0, height: int = 0, duration: float = 0.0,
                  meta: dict | None = None) -> str:
        """Record an asset. Content-addressed: the same bytes seen twice return the
        existing row rather than a second one, so a re-download costs nothing."""
        row = self.db.execute("SELECT * FROM assets WHERE sha256=?", (sha256,)).fetchone()
        if row:
            return row["id"]
        aid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO assets (id, sha256, path, kind, mime, bytes, width, height, duration, "
            "title, prompt, source, origin_url, conversation_id, run_id, space_id, thumb, meta, "
            "created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, sha256, path, kind, mime, int(size), int(width), int(height), float(duration),
             title[:200], prompt[:1000], source, origin_url[:500], conversation_id, run_id,
             space_id or "", thumb, json.dumps(meta or {})[:2000], time.time()))
        self.db.commit()
        self.timeline_add("asset", title or f"{kind} from {source or 'unknown'}",
                          space_id=space_id, ref_table="assets", ref_id=aid,
                          meta={"kind": kind, "mime": mime})
        return aid

    def asset_get(self, aid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM assets WHERE id=?", (aid,)).fetchone()
        return dict(row) if row else None

    def asset_by_sha(self, sha256: str) -> dict | None:
        row = self.db.execute("SELECT * FROM assets WHERE sha256=?", (sha256,)).fetchone()
        return dict(row) if row else None

    def asset_list(self, kind: str = "", q: str = "", space: str = "",
                   conversation_id: str = "", run_id: str = "",
                   limit: int = 100, offset: int = 0) -> list[dict]:
        sql, params = "SELECT * FROM assets WHERE 1=1", []
        clause, sp = self._space_clause(space)
        sql += clause
        params += sp
        for col, val in (("kind", kind), ("conversation_id", conversation_id), ("run_id", run_id)):
            if val:
                sql += f" AND {col}=?"
                params.append(val)
        if q:
            sql += " AND (title LIKE ? OR prompt LIKE ? OR source LIKE ?)"
            params += [f"%{q}%"] * 3
        rows = self.db.execute(sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
                               (*params, limit, offset)).fetchall()
        return [dict(r) for r in rows]

    def asset_update(self, aid: str, **fields) -> None:
        allowed = ("title", "thumb", "width", "height", "duration", "space_id", "meta")
        sets, params = [], []
        for k, v in fields.items():
            if k in allowed and v is not None:
                sets.append(f"{k}=?")
                params.append(json.dumps(v) if k == "meta" and isinstance(v, dict) else v)
        if not sets:
            return
        self.db.execute(f"UPDATE assets SET {', '.join(sets)} WHERE id=?", (*params, aid))
        self.db.commit()

    def asset_delete(self, aid: str) -> dict | None:
        """Drop the row and hand the caller what it needs to unlink the files. The
        Store does not touch the filesystem — assets.py owns that."""
        row = self.asset_get(aid)
        if not row:
            return None
        self.db.execute("DELETE FROM assets WHERE id=?", (aid,))
        self.db.execute("DELETE FROM timeline_events WHERE ref_table='assets' AND ref_id=?", (aid,))
        self.db.commit()
        return row

    # -- user apps (AI-built UI tools) ------------------------------------------

    def save_app(self, name: str, icon: str, description: str, html: str,
                 note: str = "", conversation_id: str = "") -> str:
        name = plain_app_name(name)
        now = time.time()
        row = self.db.execute("SELECT id, html FROM user_apps WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        if row:
            changed = (row["html"] or "") != html
            self.db.execute("UPDATE user_apps SET icon=?, description=?, html=?, updated_at=? WHERE id=?",
                            (icon, description, html, now, row["id"]))
            if changed:
                self._record_app_version(row["id"], html, note, conversation_id)
            self.db.commit()
            return row["id"]
        aid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO user_apps (id, name, icon, description, html, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?)", (aid, name, icon or "", description, html, now, now))
        self._record_app_version(aid, html, note or "initial version", conversation_id)
        self.db.commit()
        return aid

    def rename_app(self, aid: str, name: str = "", icon: str | None = None,
                   description: str | None = None,
                   widget_size: str | None = None) -> str | None:
        """Rename/redecorate an app in place (id, data, versions and grants all key on
        the id, so nothing else moves). Returns an error string, or None on success."""
        app = self.get_app(aid)
        if not app:
            return "app not found"
        sets, params = [], []
        if name and name.strip() and name.strip() != app["name"]:
            name = plain_app_name(name)[:60]
            clash = self.db.execute(
                "SELECT id FROM user_apps WHERE name=? COLLATE NOCASE AND id!=?",
                (name, aid)).fetchone()
            if clash:
                return f"an app named '{name}' already exists"
            sets.append("name=?")
            params.append(name)
        if icon is not None:
            sets.append("icon=?")
            params.append(icon)
        if description is not None:
            sets.append("description=?")
            params.append(description)
        if widget_size is not None:
            # every app has a widget mode; the size is the user's, not the model's
            sets.append("widget_size=?")
            params.append(widget_size if widget_size in ("s", "m", "l") else "m")
        if not sets:
            return None
        sets.append("updated_at=?")
        params.append(time.time())
        self.db.execute(f"UPDATE user_apps SET {', '.join(sets)} WHERE id=?", (*params, aid))
        self.db.commit()
        return None

    def set_app_manifest(self, aid: str, manifest: str, status: str):
        """status: none | proposed (awaiting user review) | approved (grants written)."""
        self.db.execute("UPDATE user_apps SET manifest=?, manifest_status=? WHERE id=?",
                        (manifest, status, aid))
        self.db.commit()

    # -- app versions (every save with changed html = a new restorable version) --

    def _record_app_version(self, aid: str, html: str, note: str = "", conversation_id: str = ""):
        last = self.db.execute(
            "SELECT MAX(version) v FROM app_versions WHERE app_id=?", (aid,)).fetchone()
        self.db.execute(
            "INSERT INTO app_versions (id, app_id, version, html, note, created_at, conversation_id) "
            "VALUES (?,?,?,?,?,?,?)",
            (uuid.uuid4().hex[:12], aid, (last["v"] or 0) + 1, html, note[:300], time.time(),
             conversation_id or ""))
        # keep history bounded: the newest 30 versions per app
        self.db.execute(
            "DELETE FROM app_versions WHERE app_id=? AND version <= "
            "(SELECT MAX(version) FROM app_versions WHERE app_id=?) - 30", (aid, aid))

    def app_versions(self, aid: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, app_id, version, note, created_at, length(html) AS size, conversation_id "
            "FROM app_versions WHERE app_id=? ORDER BY version DESC", (aid,)).fetchall()
        return [dict(r) for r in rows]

    # An app and the conversations that built it. A version records the chat (or the
    # App Studio session) it was made in, so the Studio can show how an app built from
    # Chat came to be, and a follow-up in that chat can edit the same app. It was a
    # title convention ("build: <name>") that a chat turn never met.

    def app_conversations(self, aid: str) -> list[dict]:
        """The conversations that made this app's versions, newest first, with their
        titles and origins. A conversation since deleted is left out."""
        rows = self.db.execute(
            "SELECT v.conversation_id AS id, MIN(v.version) AS first_version, "
            "MAX(v.version) AS last_version, MAX(v.created_at) AS at, c.title, c.origin "
            "FROM app_versions v JOIN conversations c ON c.id = v.conversation_id "
            "WHERE v.app_id=? AND v.conversation_id != '' "
            "GROUP BY v.conversation_id ORDER BY MAX(v.version) DESC", (aid,)).fetchall()
        return [dict(r) for r in rows]

    def app_for_conversation(self, conversation_id: str) -> dict | None:
        """The app this conversation built or last changed, if it still exists."""
        if not conversation_id:
            return None
        row = self.db.execute(
            "SELECT a.id FROM app_versions v JOIN user_apps a ON a.id = v.app_id "
            "WHERE v.conversation_id=? ORDER BY v.created_at DESC LIMIT 1",
            (conversation_id,)).fetchone()
        return self.get_app(row["id"]) if row else None

    def get_app_version(self, aid: str, version: int) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM app_versions WHERE app_id=? AND version=?", (aid, version)).fetchone()
        return dict(row) if row else None

    def restore_app_version(self, aid: str, version: int) -> bool:
        v = self.get_app_version(aid, version)
        app = self.get_app(aid)
        if not v or not app:
            return False
        self.save_app(app["name"], app["icon"], app["description"], v["html"],
                      note=f"restored v{version}")
        return True

    def list_apps(self, with_html: bool = False) -> list[dict]:
        rows = self.db.execute("SELECT * FROM user_apps ORDER BY name COLLATE NOCASE").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            if not with_html:
                d.pop("html", None)
            out.append(d)
        return out

    def get_app(self, aid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM user_apps WHERE id=?", (aid,)).fetchone()
        return dict(row) if row else None

    # -- quarantine: what the OS stopped, and why ----------------------------

    def quarantine_add(self, principal_kind: str, principal_id: str, reason: str,
                       label: str = "", kind: str = "rate", evidence: dict | None = None) -> str:
        """Hold a principal. Returns '' if it is already held — a runaway calls many times
        a second, and one incident must not become two hundred rows."""
        if self.quarantined(principal_kind, principal_id):
            return ""
        qid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO quarantine (id, principal_kind, principal_id, label, reason, kind, "
            "evidence, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (qid, principal_kind, principal_id, label[:120], reason[:400], kind,
             json.dumps(evidence or {})[:2000], time.time()))
        self.db.commit()
        self.quarantine_version = getattr(self, "quarantine_version", 0) + 1
        return qid

    def quarantined(self, principal_kind: str, principal_id: str) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM quarantine WHERE principal_kind=? AND principal_id=? "
            "AND released_at IS NULL ORDER BY created_at DESC LIMIT 1",
            (principal_kind, principal_id)).fetchone()
        return dict(row) if row else None

    def quarantine_let_go(self, principal_kind: str, principal_id: str) -> float:
        """When a person last let this go, 0 when never. What it did before that was judged already."""
        row = self.db.execute("SELECT MAX(released_at) FROM quarantine WHERE principal_kind=? AND principal_id=?",
                              (principal_kind, principal_id)).fetchone()
        return float((row and row[0]) or 0)

    def quarantine_exempt(self, principal_kind: str, principal_id: str) -> bool:
        """Did the user say 'allow this forever'? That decision outlives the incident, which
        is the point of recording the mode rather than just deleting the row."""
        row = self.db.execute(
            "SELECT 1 FROM quarantine WHERE principal_kind=? AND principal_id=? "
            "AND release_mode='forever' LIMIT 1", (principal_kind, principal_id)).fetchone()
        return bool(row)

    def quarantine_list(self, include_released: bool = False, limit: int = 100) -> list[dict]:
        q = "SELECT * FROM quarantine"
        if not include_released:
            q += " WHERE released_at IS NULL"
        rows = self.db.execute(q + " ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["evidence"] = json.loads(d.get("evidence") or "{}")
            except Exception:
                d["evidence"] = {}
            out.append(d)
        return out

    def quarantine_release(self, qid: str, mode: str, by: str = "user") -> dict | None:
        row = self.db.execute("SELECT * FROM quarantine WHERE id=?", (qid,)).fetchone()
        if not row:
            return None
        self.db.execute(
            "UPDATE quarantine SET released_at=?, release_mode=?, released_by=? WHERE id=?",
            (time.time(), mode, by, qid))
        self.db.commit()
        self.quarantine_version = getattr(self, "quarantine_version", 0) + 1
        return dict(row)

    def suspend_app(self, aid: str, reason: str) -> bool:
        """Stop an app without deleting it or touching what it was granted.

        Suspension is a pause, not a punishment: the app, its data, its versions and its
        permissions all survive, so resuming is one click and loses nothing. What stops is
        its ability to call anything."""
        cur = self.db.execute(
            "UPDATE user_apps SET suspended_at=?, suspended_reason=? WHERE id=? "
            "AND suspended_at IS NULL", (time.time(), reason[:400], aid))
        self.db.commit()
        return bool(cur.rowcount)

    def resume_app(self, aid: str) -> bool:
        cur = self.db.execute(
            "UPDATE user_apps SET suspended_at=NULL, suspended_reason='' WHERE id=?", (aid,))
        self.db.commit()
        return bool(cur.rowcount)

    def delete_app(self, aid: str):
        self.db.execute("DELETE FROM user_apps WHERE id=?", (aid,))
        self.db.execute("DELETE FROM app_data WHERE app_id=?", (aid,))
        self.db.execute("DELETE FROM app_versions WHERE app_id=?", (aid,))
        # its own database goes with it (appdb.py): a file beside this one, nobody else's
        try:
            from . import appdb
            appdb.drop(Path(self.path).parent, aid)
        except Exception:
            pass
        live = [dict(r) for r in self.db.execute(
            "SELECT * FROM grants WHERE principal_kind='app' AND principal_id=? "
            "AND revoked_at IS NULL", (aid,)).fetchall()]
        cur = self.db.execute(
            "UPDATE grants SET revoked_at=? WHERE principal_kind='app' AND principal_id=? "
            "AND revoked_at IS NULL", (time.time(), aid))
        self.db.commit()
        if cur.rowcount:
            self.grants_version += 1
            for g in live:
                self._audit_grant("revoke", g, detail="the app was deleted")

    # -- themes ---------------------------------------------------------------

    def save_theme(self, name: str, data: str):
        self.db.execute(
            "INSERT INTO themes (name, data, created_at) VALUES (?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET data=excluded.data",
            (name.strip(), data, time.time()))
        self.db.commit()

    def list_themes(self) -> list[dict]:
        rows = self.db.execute("SELECT name, data FROM themes ORDER BY name COLLATE NOCASE").fetchall()
        out = []
        for r in rows:
            try:
                d = json.loads(r["data"])
            except Exception:
                d = {}
            d["name"] = r["name"]
            out.append(d)
        return out

    def delete_theme(self, name: str):
        self.db.execute("DELETE FROM themes WHERE name=?", (name,))
        self.db.commit()

    # -- automations: named, repeatable desktop sequences ---------------------

    def save_automation(self, name: str, steps: str, icon: str = "", aid: str = "") -> str:
        """Upsert by name — saving 'Morning' twice edits it rather than forking it."""
        name = (name or "").strip()
        now = time.time()
        row = self.db.execute("SELECT id FROM automations WHERE name=?", (name,)).fetchone()
        aid = row["id"] if row else (aid or uuid.uuid4().hex[:12])
        self.db.execute(
            "INSERT INTO automations (id, name, icon, steps, created_at, updated_at) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name, icon=excluded.icon, "
            "steps=excluded.steps, updated_at=excluded.updated_at",
            (aid, name, icon or "", steps, now, now))
        self.db.commit()
        return aid

    def list_automations(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, name, icon, steps, created_at, updated_at, last_run, runs "
            "FROM automations ORDER BY name COLLATE NOCASE").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["steps"] = json.loads(r["steps"] or "[]")
            except Exception:
                d["steps"] = []
            out.append(d)
        return out

    def get_automation(self, key: str) -> dict | None:
        """By id or by name — callers say 'run Morning', not 'run 3f9a…'."""
        row = self.db.execute(
            "SELECT * FROM automations WHERE id=? OR name=? COLLATE NOCASE", (key, key)).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["steps"] = json.loads(row["steps"] or "[]")
        except Exception:
            d["steps"] = []
        return d

    def delete_automation(self, key: str):
        self.db.execute("DELETE FROM automations WHERE id=? OR name=? COLLATE NOCASE", (key, key))
        self.db.commit()

    def mark_automation_run(self, aid: str):
        self.db.execute("UPDATE automations SET last_run=?, runs=COALESCE(runs,0)+1 WHERE id=?",
                        (time.time(), aid))
        self.db.commit()

    def get_app_data(self, aid: str) -> str:
        row = self.db.execute("SELECT data FROM app_data WHERE app_id=?", (aid,)).fetchone()
        return row["data"] if row else "{}"

    def set_app_data(self, aid: str, data: str):
        self.db.execute(
            "INSERT INTO app_data (app_id, data, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(app_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
            (aid, data, time.time()))
        self.db.commit()

    # -- telegram chats --------------------------------------------------------

    def tg_upsert_chat(self, chat_id: int, title: str, username: str, ctype: str) -> dict:
        now = time.time()
        row = self.db.execute("SELECT * FROM telegram_chats WHERE chat_id=?", (chat_id,)).fetchone()
        if row:
            self.db.execute(
                "UPDATE telegram_chats SET title=?, username=?, type=?, msg_count=msg_count+1, last_seen=? "
                "WHERE chat_id=?", (title, username, ctype, now, chat_id))
        else:
            self.db.execute(
                "INSERT INTO telegram_chats (chat_id, title, username, type, allowed, msg_count, first_seen, last_seen) "
                "VALUES (?,?,?,?,0,1,?,?)", (chat_id, title, username, ctype, now, now))
        self.db.commit()
        return dict(self.db.execute("SELECT * FROM telegram_chats WHERE chat_id=?", (chat_id,)).fetchone())

    def tg_list_chats(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM telegram_chats ORDER BY last_seen DESC").fetchall()
        return [dict(r) for r in rows]

    def tg_set_allowed(self, chat_id: int, allowed: int, by: str = ""):
        """`by` is who decided, in words (the tables show it): the owner on Telegram, an
        account at the desktop, the allow-list, pairing."""
        self.db.execute("UPDATE telegram_chats SET allowed=?, decided_at=?, decided_by=? WHERE chat_id=?",
                        (allowed, time.time(), by or "", chat_id))
        self.db.commit()

    def tg_set_members_only(self, chat_id: int, on: bool):
        self.db.execute("UPDATE telegram_chats SET members_only=? WHERE chat_id=?", (1 if on else 0, chat_id))
        self.db.commit()

    # -- people inside a group ---------------------------------------------------

    def member_seen(self, channel: str, chat_key, member_id, name: str = "", username: str = "") -> dict:
        now, key, mid = time.time(), str(chat_key), str(member_id)
        self.db.execute(
            "INSERT INTO chat_members (channel, chat_key, member_id, name, username, state, msg_count, "
            "first_seen, last_seen) VALUES (?,?,?,?,?,'',1,?,?) "
            "ON CONFLICT(channel, chat_key, member_id) DO UPDATE SET name=excluded.name, "
            "username=excluded.username, msg_count=msg_count+1, last_seen=excluded.last_seen",
            (channel, key, mid, name or "", username or "", now, now))
        self.db.commit()
        return dict(self.db.execute("SELECT * FROM chat_members WHERE channel=? AND chat_key=? AND member_id=?",
                                    (channel, key, mid)).fetchone())

    def members(self, channel: str, chat_key) -> list[dict]:
        rows = self.db.execute("SELECT * FROM chat_members WHERE channel=? AND chat_key=? "
                               "ORDER BY last_seen DESC", (channel, str(chat_key))).fetchall()
        return [dict(r) for r in rows]

    def member_set(self, channel: str, chat_key, member_id, state: str, by: str = "") -> bool:
        if state not in ("", "allowed", "blocked"):
            return False
        cur = self.db.execute("UPDATE chat_members SET state=?, decided_at=?, decided_by=? "
                              "WHERE channel=? AND chat_key=? AND member_id=?",
                              (state, time.time(), by or "", channel, str(chat_key), str(member_id)))
        self.db.commit()
        return cur.rowcount > 0

    def tg_set_conversation(self, chat_id: int, cid: str):
        self.db.execute("UPDATE telegram_chats SET conversation_id=? WHERE chat_id=?", (cid, chat_id))
        self.db.commit()

    def tg_delete_chat(self, chat_id: int):
        self.db.execute("DELETE FROM telegram_chats WHERE chat_id=?", (chat_id,))
        self.db.execute("DELETE FROM chat_members WHERE channel='telegram' AND chat_key=?", (str(chat_id),))
        self.db.commit()

    # -- whatsapp chats -------------------------------------------------------

    def wa_upsert_chat(self, wa_id: str, name: str, kind: str = "") -> dict:
        """Record an INBOUND message. `last_inbound` moves only here, because that is
        exactly what Meta's 24-hour window measures — a message we sent does not
        reopen it, and a row touched for any other reason must not pretend it did.
        `kind` is 'group' for a WhatsApp group (the linked device only), '' for a person."""
        now = time.time()
        row = self.db.execute("SELECT 1 FROM whatsapp_chats WHERE wa_id=?", (wa_id,)).fetchone()
        if row:
            self.db.execute(
                "UPDATE whatsapp_chats SET name=?, msg_count=msg_count+1, last_inbound=?, "
                "last_seen=?, kind=? WHERE wa_id=?", (name, now, now, kind or "", wa_id))
        else:
            self.db.execute(
                "INSERT INTO whatsapp_chats (wa_id, name, allowed, msg_count, last_inbound, "
                "first_seen, last_seen, kind) VALUES (?,?,0,1,?,?,?,?)",
                (wa_id, name, now, now, now, kind or ""))
        self.db.commit()
        return self.wa_get_chat(wa_id) or {}

    def wa_get_chat(self, wa_id: str) -> dict | None:
        row = self.db.execute("SELECT * FROM whatsapp_chats WHERE wa_id=?",
                              (wa_id or "",)).fetchone()
        return dict(row) if row else None

    def wa_list_chats(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM whatsapp_chats ORDER BY last_seen DESC").fetchall()
        return [dict(r) for r in rows]

    def wa_set_allowed(self, wa_id: str, allowed: int, by: str = ""):
        self.db.execute("UPDATE whatsapp_chats SET allowed=?, decided_at=?, decided_by=? WHERE wa_id=?",
                        (allowed, time.time(), by or "", wa_id))
        self.db.commit()

    def wa_set_conversation(self, wa_id: str, cid: str):
        self.db.execute("UPDATE whatsapp_chats SET conversation_id=? WHERE wa_id=?",
                        (cid, wa_id))
        self.db.commit()

    def wa_delete_chat(self, wa_id: str):
        self.db.execute("DELETE FROM whatsapp_chats WHERE wa_id=?", (wa_id,))
        self.db.execute("DELETE FROM chat_members WHERE channel='whatsapp' AND chat_key=?", (wa_id,))
        self.db.commit()

    # -- skills ---------------------------------------------------------------

    def save_skill(self, name: str, description: str, content: str, source: str = "") -> str:
        name = name.strip()
        now = time.time()
        row = self.db.execute("SELECT id FROM skills WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        if row:
            self.db.execute(
                "UPDATE skills SET description=?, content=?, source=?, updated_at=? WHERE id=?",
                (description, content, source, now, row["id"]))
            self.db.commit()
            return row["id"]
        sid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO skills (id, name, description, content, source, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?)", (sid, name, description, content, source, now, now))
        self.db.commit()
        return sid

    def list_skills(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM skills ORDER BY name COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

    def get_skill(self, name: str) -> dict | None:
        row = self.db.execute("SELECT * FROM skills WHERE name=? COLLATE NOCASE", (name.strip(),)).fetchone()
        return dict(row) if row else None

    def delete_skill(self, sid: str):
        self.db.execute("DELETE FROM skills WHERE id=?", (sid,))
        self.db.commit()

    # -- grants (the permission framework's single source of truth) ----------

    # A permission CHANGE is itself a permission event, so it goes in the same
    # hash-chained ledger as the decisions it will govern — written here, where every
    # door (Permissions, the team matrix, "Allow & remember", a flow's reconcile, a
    # peer key, a plugin) has to pass, so no door can forget to. `logs` keeps its
    # free-text line as before; this is the record `audit_verify` protects.
    _PERSON_SOURCES = ("user", "matrix", "approval", "remember", "legacy", "")

    def _audit_grant(self, verb: str, g: dict, detail: str = ""):
        try:
            from . import users as _users
            uid = _users.current() or ""
        except Exception:
            uid = ""
        src = str(g.get("source") or "")
        who = ("user", "") if src in self._PERSON_SOURCES else ("system", src)
        self.audit_add(
            uid=uid, principal_kind=who[0], principal_id=who[1], surface="",
            action=f"grant.{verb}",
            resource=f"{g.get('principal_kind', '')}:{g.get('principal_id', '')} "
                     f"{g.get('action', '')} {g.get('resource', '')}".strip(),
            effect=str(g.get("effect") or ""), rule=str(g.get("id") or ""),
            reason=str(g.get("note") or "")[:300], outcome="ok",
            detail=detail or f"source={src or 'user'}"
                             + (f" ref={g.get('source_ref')}" if g.get("source_ref") else ""))

    def _grant_row(self, gid: str) -> dict:
        row = self.db.execute("SELECT * FROM grants WHERE id=?", (gid,)).fetchone()
        return dict(row) if row else {}

    def add_grant(self, principal_kind: str, principal_id: str, action: str, resource: str,
                  effect: str = "allow", source: str = "user", note: str = "",
                  expires_at: float | None = None, surfaces: str = "*",
                  source_ref: str = "") -> str:
        """Write one consent rule. Identical live rules dedupe to the existing row.
        `surfaces` scopes the rule to IO gates ('*' or csv of gui,tui,telegram,api,task).

        `source_ref` names the definition that asked for this rule ('flow:nightly-digest').
        It is part of the dedupe key on purpose: a grant a person wrote by hand and one a
        flow definition implies can read identically, and collapsing them would mean the
        next save of that flow silently revokes somebody's deliberate decision."""
        surfaces = (surfaces or "*").strip() or "*"
        row = self.db.execute(
            "SELECT id, surfaces, expires_at FROM grants WHERE principal_kind=? AND principal_id=? "
            "AND action=? AND resource=? AND effect=? AND COALESCE(source_ref,'')=? "
            "AND revoked_at IS NULL AND (expires_at IS NULL OR expires_at > ?)",
            (principal_kind, principal_id, action, resource, effect, source_ref or "",
             time.time())).fetchone()
        if row:
            changed = False
            if (row["surfaces"] or "*") != surfaces:
                self.db.execute("UPDATE grants SET surfaces=? WHERE id=?", (surfaces, row["id"]))
                changed = True
            # The same rule granted again for longer lasts the longer of the two: "for an
            # hour" on top of "always" stays always, and "always" on top of "for an hour"
            # becomes always. It used to keep the first expiry whatever was asked next.
            old = row["expires_at"]
            new = None if (old is None or expires_at is None) else max(old, expires_at)
            if new != old:
                self.db.execute("UPDATE grants SET expires_at=? WHERE id=?", (new, row["id"]))
                changed = True
            if changed:
                self.db.commit()
                self.grants_version += 1
            return row["id"]
        gid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO grants (id, principal_kind, principal_id, action, resource, effect, "
            "source, note, surfaces, expires_at, created_at, source_ref) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (gid, principal_kind, principal_id, action, resource, effect,
             source, note[:300], surfaces, expires_at, time.time(), source_ref or ""))
        self.db.commit()
        self.grants_version += 1
        self._audit_grant("write", self._grant_row(gid))
        return gid

    def set_grant_surfaces(self, gid: str, surfaces: str) -> bool:
        """Rescope a live grant's IO gates ('*' or csv of gui,tui,telegram,api,task)."""
        surfaces = (surfaces or "*").strip() or "*"
        cur = self.db.execute("UPDATE grants SET surfaces=? WHERE id=? AND revoked_at IS NULL",
                              (surfaces, gid))
        self.db.commit()
        if cur.rowcount:
            self.grants_version += 1
            self._audit_grant("change", self._grant_row(gid), detail=f"surfaces now {surfaces}")
        return bool(cur.rowcount)

    def outside_writes(self) -> int:
        """SQLite's data_version: it moves when ANOTHER connection commits. The grant
        cache keys on it too, so a grant written from a terminal (`bento grants`, `bento
        link let`) is seen by a running server at once. The in-memory counter above only
        ever saw this process's own writes."""
        try:
            return int(self.db.execute("PRAGMA data_version").fetchone()[0])
        except Exception:
            return 0

    def grants_live(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM grants WHERE revoked_at IS NULL "
                               "ORDER BY created_at").fetchall()
        return [dict(r) for r in rows]

    def list_grants(self, principal_kind: str = "", principal_id: str = "",
                    include_revoked: bool = False) -> list[dict]:
        q, params = "SELECT * FROM grants WHERE 1=1", []
        if not include_revoked:
            q += " AND revoked_at IS NULL"
        if principal_kind:
            q += " AND principal_kind=?"
            params.append(principal_kind)
        if principal_id:
            q += " AND principal_id=?"
            params.append(principal_id)
        rows = self.db.execute(q + " ORDER BY principal_kind, principal_id, created_at",
                               params).fetchall()
        return [dict(r) for r in rows]

    def update_grant(self, gid: str, effect: str) -> bool:
        """Flip a live grant between allow and deny (the Permissions map toggle)."""
        if effect not in ("allow", "deny"):
            return False
        cur = self.db.execute("UPDATE grants SET effect=? WHERE id=? AND revoked_at IS NULL",
                              (effect, gid))
        self.db.commit()
        if cur.rowcount:
            self.grants_version += 1
            self._audit_grant("change", self._grant_row(gid), detail=f"effect now {effect}")
        return bool(cur.rowcount)

    def keep_grant(self, gid: str) -> bool:
        """A remembered yes that was for this chat or an hour, kept until revoked (Permissions →
        Approvals). Only a card's row: a mission's or an app's rules have their own lifetimes."""
        g = self._grant_row(gid) or {}
        ref = str(g.get("source_ref") or "")
        if not g or g.get("revoked_at") or not (ref.startswith("conv:") or ref == "card"):
            return False
        self.db.execute("UPDATE grants SET expires_at=NULL, source_ref='card' WHERE id=?", (gid,))
        self.db.commit()
        self.grants_version += 1
        self._audit_grant("change", self._grant_row(gid), detail="kept until revoked")
        return True

    def revoke_grant(self, gid: str) -> bool:
        cur = self.db.execute("UPDATE grants SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
                              (time.time(), gid))
        self.db.commit()
        if cur.rowcount:
            self.grants_version += 1
            self._audit_grant("revoke", self._grant_row(gid))
        return bool(cur.rowcount)

    def revoke_grants_for(self, principal_kind: str, principal_id: str, source: str = "") -> int:
        """Revoke every live grant of one principal (optionally only one source),
        e.g. swapping an app's legacy full-access grant for its approved manifest."""
        q, params = ("UPDATE grants SET revoked_at=? WHERE principal_kind=? AND principal_id=? "
                     "AND revoked_at IS NULL"), [time.time(), principal_kind, principal_id]
        if source:
            q += " AND source=?"
            params.append(source)
        # the rows about to go, so each revocation is its own ledger line
        live = [dict(r) for r in self.db.execute(
            "SELECT * FROM grants WHERE principal_kind=? AND principal_id=? AND revoked_at IS NULL"
            + (" AND source=?" if source else ""),
            [principal_kind, principal_id] + ([source] if source else [])).fetchall()]
        cur = self.db.execute(q, params)
        self.db.commit()
        if cur.rowcount:
            self.grants_version += 1
            for g in live:
                self._audit_grant("revoke", g)
        return cur.rowcount

    # -- MCP registry: first-class records of discovered/installed MCP servers ----

    def mcp_reg_upsert(self, name: str, title: str = "", description: str = "",
                       source: str = "", origin: str = "", package: dict | None = None,
                       homepage: str = "", status: str = "", doc_file: str = "") -> str:
        """Upsert one registry row. On update, only the fields passed with real values
        are overwritten; defaults (source=manual, status=installed) apply on insert only."""
        name = (name or "").strip()
        now = time.time()
        row = self.db.execute("SELECT id FROM mcp_registry WHERE name=? COLLATE NOCASE",
                              (name,)).fetchone()
        if row:
            sets, params = ["updated_at=?"], [now]
            for col, val in (("title", title), ("description", description),
                             ("source", source), ("origin", origin),
                             ("package", json.dumps(package) if package else ""),
                             ("homepage", homepage), ("status", status),
                             ("doc_file", doc_file)):
                if val:  # only overwrite with real values — partial updates keep the rest
                    sets.append(f"{col}=?")
                    params.append(val)
            self.db.execute(f"UPDATE mcp_registry SET {', '.join(sets)} WHERE id=?",
                            (*params, row["id"]))
            self.db.commit()
            return row["id"]
        rid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO mcp_registry (id, name, title, description, source, origin, package, "
            "homepage, status, doc_file, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, name, title or name, description, source or "manual", origin,
             json.dumps(package) if package else "", homepage, status or "installed",
             doc_file, now, now))
        self.db.commit()
        return rid

    def mcp_reg_list(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM mcp_registry ORDER BY name COLLATE NOCASE").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["package"] = json.loads(d.get("package") or "{}")
            except Exception:
                d["package"] = {}
            out.append(d)
        return out

    def mcp_reg_get(self, name: str) -> dict | None:
        row = self.db.execute("SELECT * FROM mcp_registry WHERE name=? COLLATE NOCASE",
                              ((name or "").strip(),)).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["package"] = json.loads(d.get("package") or "{}")
        except Exception:
            d["package"] = {}
        return d

    def mcp_reg_delete(self, name: str):
        self.db.execute("DELETE FROM mcp_registry WHERE name=? COLLATE NOCASE",
                        ((name or "").strip(),))
        self.db.commit()

    # -- fabric: subagents, flows, runs (control-plane state) ----------------

    def save_subagent(self, d: dict) -> str:
        name = (d.get("name") or "").strip()
        now = time.time()
        row = self.db.execute("SELECT id FROM subagents WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        sid = row["id"] if row else uuid.uuid4().hex[:12]
        vals = (name, d.get("soul", ""), d.get("model", ""),
                json.dumps(d.get("tools") or []), json.dumps(d.get("skills") or []),
                d.get("autonomy_cap", "balanced"), d.get("target", "local"),
                int(d.get("max_steps", 12)), int(d.get("max_seconds", 300)),
                int(d.get("builtin", 0)), d.get("memory_scope", "inherit"),
                int(d.get("skills_locked", 1)), now)
        if row:
            self.db.execute(
                "UPDATE subagents SET name=?, soul=?, model=?, tools=?, skills=?, autonomy_cap=?, "
                "target=?, max_steps=?, max_seconds=?, builtin=?, memory_scope=?, skills_locked=?, "
                "updated_at=? WHERE id=?", (*vals, sid))
        else:
            self.db.execute(
                "INSERT INTO subagents (name, soul, model, tools, skills, autonomy_cap, target, "
                "max_steps, max_seconds, builtin, memory_scope, skills_locked, updated_at, id, "
                "created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (*vals, sid, now))
        if "backups" in d:
            # only when given, like the profile: a save that doesn't name them keeps them
            self.db.execute("UPDATE subagents SET backups=? WHERE id=?",
                            (json.dumps([str(x) for x in (d.get("backups") or []) if x][:4]), sid))
        if "profile" in d:
            # Only when given: every older caller (the wizard, the recipes, a fork)
            # saves without it, and must not silently move an agent back to default.
            self.db.execute("UPDATE subagents SET profile=? WHERE id=?",
                            (str(d.get("profile") or ""), sid))
        self.db.commit()
        return sid

    @staticmethod
    def _subagent_row(r) -> dict:
        d = dict(r)
        d["tools"] = json.loads(d.get("tools") or "[]")
        d["skills"] = json.loads(d.get("skills") or "[]")
        try:
            d["backups"] = [str(x) for x in json.loads(d.get("backups") or "[]") if x][:4]
        except (ValueError, TypeError):
            d["backups"] = []
        return d

    def list_subagents(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM subagents ORDER BY name COLLATE NOCASE").fetchall()
        return [self._subagent_row(r) for r in rows]

    def get_subagent(self, name: str) -> dict | None:
        row = self.db.execute("SELECT * FROM subagents WHERE name=? COLLATE NOCASE",
                              ((name or "").strip(),)).fetchone()
        return self._subagent_row(row) if row else None

    def delete_subagent(self, sid: str):
        row = self.db.execute("SELECT name FROM subagents WHERE id=?", (sid,)).fetchone()
        self.db.execute("DELETE FROM subagents WHERE id=?", (sid,))
        self.db.commit()
        if row and row["name"]:
            self._forget_agent_grants(row["name"])

    def _forget_agent_grants(self, name: str) -> int:
        """A deleted specialist takes the permissions people gave it with it: what it may
        do, and who may start or ask it ("Allow & remember" rows and matrix cells). Left
        behind, a new agent created later under the same name would inherit consent
        nobody gave it. A mission's own rows (source 'definition') are left to the
        mission's reconciliation, which owns them. Each revocation is a ledger line."""
        live = [dict(r) for r in self.db.execute(
            "SELECT * FROM grants WHERE revoked_at IS NULL AND COALESCE(source,'')!='definition' "
            "AND ((principal_kind='subagent' AND principal_id=?) OR resource=?)",
            (name, f"agent:subagent/{name}")).fetchall()]
        if not live:
            return 0
        now = time.time()
        for g in live:
            self.db.execute("UPDATE grants SET revoked_at=? WHERE id=?", (now, g["id"]))
        self.db.commit()
        self.grants_version += 1
        for g in live:
            self._audit_grant("revoke", g, detail=f"the agent '{name}' was deleted")
        return len(live)

    def fabric_run_start(self, kind: str, ref: str, input_text: str,
                         parent_run: str = "", model: str = "", space_id: str = "",
                         conversation_id: str = "", flow: str = "",
                         origin_surface: str = "", origin_ref: str = "") -> str:
        rid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO fabric_runs (id, kind, ref, parent_run, status, input, model, "
            "space_id, conversation_id, started_at, flow, origin_surface, origin_ref) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, kind, ref, parent_run, "running", input_text[:4000], model,
             space_id or "", conversation_id or "", time.time(),
             flow or "", origin_surface or "", origin_ref or ""))
        self.db.commit()
        return rid

    def fabric_run_finish(self, rid: str, status: str, output: str = "", fault: str = "",
                          tokens_in: int = 0, tokens_out: int = 0, steps: int = 0,
                          model: str = ""):
        self.db.execute(
            "UPDATE fabric_runs SET status=?, output=?, fault=?, tokens_in=?, tokens_out=?, "
            "steps=?, finished_at=?, model=CASE WHEN ?='' THEN model ELSE ? END WHERE id=?",
            (status, output[:8000], fault[:2000], tokens_in, tokens_out, steps, time.time(),
             model or "", model or "", rid))
        # A finished run is a milestone: it is what "what did my agents do while I
        # was away?" is actually asking about.
        row = self.db.execute(
            "SELECT kind, ref, space_id FROM fabric_runs WHERE id=?", (rid,)).fetchone()
        if row and row["kind"] != "selfcheck":        # Bento testing itself is nobody's work
            self.timeline_add("run", f"{row['ref']} ({row['kind']}) — {status}",
                              space_id=row["space_id"] or "", ref_table="fabric_runs",
                              ref_id=rid, meta={"status": status, "steps": steps})
        self.db.commit()

    def fabric_runs(self, limit: int = 100, parent_run: str = "") -> list[dict]:
        if parent_run:
            rows = self.db.execute("SELECT * FROM fabric_runs WHERE parent_run=? "
                                   "ORDER BY started_at", (parent_run,)).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM fabric_runs WHERE kind!='step' "
                                   "ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def fabric_runs_of(self, kinds: tuple, limit: int = 200) -> list[dict]:
        """The newest runs of these kinds: what the agent-to-agent log is read from
        (fabric.talk_log), so it has no table of its own to fall out of step."""
        kinds = tuple(kinds) or ("",)
        rows = self.db.execute(
            f"SELECT * FROM fabric_runs WHERE kind IN ({','.join('?' * len(kinds))}) "
            "ORDER BY started_at DESC LIMIT ?", (*kinds, int(limit))).fetchall()
        return [dict(r) for r in rows]

    def fabric_runs_for(self, flow: str, limit: int = 50, since: float = 0) -> list[dict]:
        """A flow's own orchestrator runs, newest first — what a Missions row is
        drawn from. Children (kind='delegate') are reached through parent_run."""
        rows = self.db.execute(
            "SELECT * FROM fabric_runs WHERE flow=? AND kind='flow' AND started_at>? "
            "ORDER BY started_at DESC LIMIT ?", (flow or "", float(since or 0), limit)).fetchall()
        return [dict(r) for r in rows]

    def fabric_run(self, rid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM fabric_runs WHERE id=?", (rid,)).fetchone()
        return dict(row) if row else None

    def fabric_asked(self, rids: list, chars: int = 400) -> dict:
        """What each of these runs was asked, the start of it: the Timeline's line about a run."""
        out = {}
        for i in range(0, len(rids), 400):
            part = rids[i:i + 400]
            out.update({r["id"]: r["said"] for r in self.db.execute(
                f"SELECT id, substr(input, 1, ?) said FROM fabric_runs WHERE id IN ({','.join('?' * len(part))})",
                (chars, *part)).fetchall()})
        return out

    def fabric_run_status(self, rid: str, status: str, fault: str | None = None):
        """Change a run's status without finishing it: `parked` while it waits for a
        person, `running` again when it resumes. A parked run is not over, so it gets no
        finished_at and no timeline entry."""
        if fault is None:
            self.db.execute("UPDATE fabric_runs SET status=? WHERE id=?", (status, rid))
        else:
            self.db.execute("UPDATE fabric_runs SET status=?, fault=? WHERE id=?",
                            (status, fault[:2000], rid))
        self.db.commit()

    def fabric_runs_with_status(self, status: str) -> list[dict]:
        rows = self.db.execute("SELECT * FROM fabric_runs WHERE status=?", (status,)).fetchall()
        return [dict(r) for r in rows]

    # -- parked runs (fabric.py park / resume) --------------------------------------

    def park_save(self, run_id: str, flow: str, question: str, record: dict,
                  brief_id: str, expires_at: float):
        self.db.execute(
            "INSERT INTO fabric_parked (run_id, flow, question, state, decision, brief_id, "
            "record, created_at, expires_at, answered_at) VALUES (?,?,?,'waiting','',?,?,?,?,NULL) "
            "ON CONFLICT(run_id) DO UPDATE SET flow=excluded.flow, question=excluded.question, "
            "state='waiting', decision='', brief_id=excluded.brief_id, record=excluded.record, "
            "created_at=excluded.created_at, expires_at=excluded.expires_at, answered_at=NULL",
            (run_id, flow or "", question or "", brief_id or "", json.dumps(record),
             time.time(), float(expires_at)))
        self.db.commit()

    def _park_row(self, row) -> dict | None:
        if not row:
            return None
        d = dict(row)
        try:
            d["record"] = json.loads(d.get("record") or "{}")
        except Exception:
            d["record"] = {}
        return d

    def park_get(self, run_id: str) -> dict | None:
        return self._park_row(self.db.execute(
            "SELECT * FROM fabric_parked WHERE run_id=?", (run_id,)).fetchone())

    def parked_runs(self, state: str = "") -> list[dict]:
        """Without the saved records: this is what lists read, and a record is a whole
        conversation."""
        sql = ("SELECT run_id, flow, question, state, decision, brief_id, created_at, "
               "expires_at, answered_at FROM fabric_parked")
        rows = (self.db.execute(sql + " WHERE state=? ORDER BY created_at", (state,))
                if state else self.db.execute(sql + " ORDER BY created_at")).fetchall()
        return [dict(r) for r in rows]

    def park_answer(self, run_id: str, decision: str) -> bool:
        """Record the person's answer. Only a waiting run takes one, so two taps (the
        phone and the desk) cannot both count."""
        cur = self.db.execute(
            "UPDATE fabric_parked SET state='answered', decision=?, answered_at=? "
            "WHERE run_id=? AND state='waiting'", (decision, time.time(), run_id))
        self.db.commit()
        return cur.rowcount > 0

    def park_claim(self, run_id: str) -> dict | None:
        """Take an answered run to resume it. Exactly one caller wins."""
        cur = self.db.execute("UPDATE fabric_parked SET state='resuming' "
                              "WHERE run_id=? AND state='answered'", (run_id,))
        self.db.commit()
        return self.park_get(run_id) if cur.rowcount else None

    def park_drop(self, run_id: str):
        self.db.execute("DELETE FROM fabric_parked WHERE run_id=?", (run_id,))
        self.db.commit()

    def fabric_event(self, run_id: str, etype: str, payload: dict | None = None):
        self.db.execute(
            "INSERT INTO fabric_events (id, run_id, ts, type, payload) VALUES (?,?,?,?,?)",
            (uuid.uuid4().hex[:12], run_id, time.time(), etype,
             json.dumps(payload or {})[:4000]))
        self.db.commit()

    def fabric_events_for(self, run_id: str, limit: int = 500) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM fabric_events WHERE run_id=? ORDER BY ts LIMIT ?",
            (run_id, limit)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["payload"] = json.loads(d.get("payload") or "{}")
            except Exception:
                d["payload"] = {}
            out.append(d)
        return out

    # -- flows: standing missions with a master orchestrator -----------------

    _FLOW_JSON = ("roster", "permissions", "sinks", "draft")

    @classmethod
    def _flow_row(cls, r) -> dict:
        d = dict(r)
        for k in cls._FLOW_JSON:
            try:
                d[k] = json.loads(d.get(k) or ("{}" if k in ("permissions", "draft") else "[]"))
            except Exception:
                d[k] = {} if k in ("permissions", "draft") else []
        return d

    def save_flow(self, d: dict) -> str:
        name = (d.get("name") or "").strip()
        now = time.time()
        row = self.db.execute("SELECT id FROM flows WHERE name=? COLLATE NOCASE", (name,)).fetchone()
        fid = row["id"] if row else uuid.uuid4().hex[:12]
        vals = (name, d.get("description", ""), d.get("mission", ""),
                json.dumps(d.get("roster") or []), d.get("model", ""),
                json.dumps(d.get("permissions") or {}), json.dumps(d.get("sinks") or []),
                d.get("autonomy_cap", "balanced"), int(d.get("max_delegations", 12)),
                int(d.get("max_steps", 24)), int(d.get("max_seconds", 1800)),
                d.get("space_id", "") or "", int(d.get("enabled", 1)), int(d.get("builtin", 0)),
                json.dumps(d.get("draft") or {}), str(d.get("job") or "")[:48], now)
        if row:
            self.db.execute(
                "UPDATE flows SET name=?, description=?, mission=?, roster=?, model=?, "
                "permissions=?, sinks=?, autonomy_cap=?, max_delegations=?, max_steps=?, "
                "max_seconds=?, space_id=?, enabled=?, builtin=?, draft=?, job=?, "
                "updated_at=? WHERE id=?", (*vals, fid))
        else:
            self.db.execute(
                "INSERT INTO flows (name, description, mission, roster, model, permissions, "
                "sinks, autonomy_cap, max_delegations, max_steps, max_seconds, space_id, "
                "enabled, builtin, draft, job, updated_at, id, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (*vals, fid, now))
        self.db.commit()
        return fid

    # -- the Brief ---------------------------------------------------------------

    def brief_upsert(self, day: str, mission: str, key: str, fields: dict) -> tuple[str, bool]:
        """Add an item, or update the one this mission already wrote under `key`.
        Returns (id, created). A person's state sticks: an item they marked done
        stays done when the mission runs again and writes the same key."""
        now = time.time()
        row = None
        if key:
            row = self.db.execute("SELECT * FROM brief_items WHERE mission=? AND key=? "
                                  "ORDER BY created_at DESC LIMIT 1", (mission, key)).fetchone()
        cols = ("kind", "title", "body", "who", "due", "draft", "source", "options")
        vals = {c: fields.get(c, "") for c in cols}
        vals["source"] = json.dumps(vals["source"] or {}) if not isinstance(vals["source"], str) else vals["source"]
        vals["options"] = json.dumps(vals["options"] or []) if not isinstance(vals["options"], str) else vals["options"]
        if row:
            self.db.execute(
                "UPDATE brief_items SET kind=?, title=?, body=?, who=?, due=?, draft=?, source=?, "
                "options=?, run_id=?, day=?, updated_at=? WHERE id=?",
                (vals["kind"], vals["title"], vals["body"], vals["who"], vals["due"], vals["draft"],
                 vals["source"], vals["options"], fields.get("run_id", ""), day, now, row["id"]))
            self.db.commit()
            return row["id"], False
        bid = uuid.uuid4().hex[:10]
        self.db.execute(
            "INSERT INTO brief_items (id, day, mission, run_id, key, kind, title, body, who, due, "
            "draft, source, options, state, space_id, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'open',?,?,?)",
            (bid, day, mission, fields.get("run_id", ""), key, vals["kind"], vals["title"],
             vals["body"], vals["who"], vals["due"], vals["draft"], vals["source"], vals["options"],
             fields.get("space_id", ""), now, now))
        self.db.commit()
        return bid, True

    def brief_items(self, day: str = "", state: str = "", open_only: bool = False,
                    limit: int = 200) -> list[dict]:
        """Today's page: this day's items plus every OPEN item from earlier days —
        a thing that needs you does not stop needing you at midnight."""
        sql, params = "SELECT * FROM brief_items WHERE 1=1", []
        if day and open_only:
            sql += " AND (day=? OR state IN ('open','later'))"
            params.append(day)
        elif day:
            sql += " AND day=?"
            params.append(day)
        if state:
            sql += " AND state=?"
            params.append(state)
        rows = self.db.execute(sql + " ORDER BY created_at DESC LIMIT ?", (*params, limit)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["source"] = json.loads(d.get("source") or "{}")
            except Exception:
                d["source"] = {}
            try:
                d["options"] = json.loads(d.get("options") or "[]")
            except Exception:
                d["options"] = []
            out.append(d)
        return out

    # ---- characters (avatars.py owns what a recipe means; this only keeps them) ----
    def avatar_get(self, key: str) -> dict | None:
        row = self.db.execute("SELECT * FROM avatars WHERE key=?", (key,)).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["recipe"] = json.loads(d.get("recipe") or "{}")
        except Exception:
            d["recipe"] = {}
        return d

    def avatar_put(self, key: str, recipe: dict) -> None:
        self.db.execute("INSERT INTO avatars(key, recipe, updated_at) VALUES (?,?,?) "
                        "ON CONFLICT(key) DO UPDATE SET recipe=excluded.recipe, "
                        "updated_at=excluded.updated_at",
                        (key, json.dumps(recipe, sort_keys=True), time.time()))
        self.db.commit()

    def avatar_all(self) -> list[dict]:
        return [self.avatar_get(r["key"]) for r in
                self.db.execute("SELECT key FROM avatars ORDER BY key").fetchall()]

    # ---- the World scene (world.py decides; this only keeps the rows) ----
    def world_rows(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM worlds ORDER BY id").fetchall()]

    def world_row(self, wid: str) -> dict | None:
        r = self.db.execute("SELECT * FROM worlds WHERE id=?", (wid,)).fetchone()
        return dict(r) if r else None

    def world_put(self, wid: str, defn: str | None = None, state: str | None = None) -> None:
        """Upsert one world, touching only the column given."""
        self.db.execute("INSERT OR IGNORE INTO worlds(id, defn, state, updated_at) VALUES (?,?,?,?)",
                        (wid, "", "", time.time()))
        if defn is not None:
            self.db.execute("UPDATE worlds SET defn=?, updated_at=? WHERE id=?", (defn, time.time(), wid))
        if state is not None:
            self.db.execute("UPDATE worlds SET state=?, updated_at=? WHERE id=?", (state, time.time(), wid))
        self.db.commit()

    def world_delete(self, wid: str) -> None:
        self.db.execute("DELETE FROM worlds WHERE id=?", (wid,))
        self.db.commit()

    # ---- people on linked teams (teamchat.py decides; this only keeps the rows) ----
    def team_msg_add(self, link: str, m: dict, direction: str, delivered: bool = False) -> bool:
        """One message; False when that id is already here (a retried delivery)."""
        cur = self.db.execute(
            "INSERT OR IGNORE INTO team_messages(id, link, dir, sender, look, text, ts, delivered, read) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (m["id"], link, direction, m.get("sender", ""), json.dumps(m.get("look") or {}, sort_keys=True),
             m.get("text", ""), float(m.get("ts") or time.time()), int(bool(delivered)),
             int(direction == "out")))
        self.db.commit()
        return cur.rowcount > 0

    def _team_row(self, r) -> dict:
        d = dict(r)
        try:
            d["look"] = json.loads(d.get("look") or "{}")
        except Exception:
            d["look"] = {}
        return d

    def team_msgs(self, link: str, limit: int = 200) -> list[dict]:
        rows = self.db.execute("SELECT * FROM team_messages WHERE link=? ORDER BY ts DESC LIMIT ?",
                               (link, int(limit))).fetchall()
        return [self._team_row(r) for r in reversed(rows)]

    def team_threads(self) -> dict:
        """Per link: the last message and how many are unread."""
        out = {}
        for r in self.db.execute(
                "SELECT link, MAX(ts) AS ts, SUM(CASE WHEN dir='in' AND read=0 THEN 1 ELSE 0 END) AS unread "
                "FROM team_messages GROUP BY link").fetchall():
            last = self.db.execute("SELECT * FROM team_messages WHERE link=? ORDER BY ts DESC LIMIT 1",
                                   (r["link"],)).fetchone()
            out[r["link"]] = {"unread": int(r["unread"] or 0), "last": self._team_row(last) if last else None}
        return out

    def team_msg_read(self, link: str) -> int:
        n = self.db.execute("UPDATE team_messages SET read=1 WHERE link=? AND dir='in' AND read=0",
                            (link,)).rowcount
        self.db.commit()
        return n

    def team_unread(self, link: str) -> int:
        return self.db.execute("SELECT COUNT(*) FROM team_messages WHERE link=? AND dir='in' AND read=0",
                               (link,)).fetchone()[0]

    def team_msg_pending(self, link: str) -> list[dict]:
        rows = self.db.execute("SELECT * FROM team_messages WHERE link=? AND dir='out' AND delivered=0 "
                               "ORDER BY ts", (link,)).fetchall()
        return [self._team_row(r) for r in rows]

    def team_msg_delivered(self, ids: list[str], state: int = 1) -> None:
        """1 = the other side has it; -1 = the other side refused it (stop retrying)."""
        for i in ids:
            self.db.execute("UPDATE team_messages SET delivered=? WHERE id=?", (int(state), i))
        self.db.commit()

    def brief_get(self, bid: str) -> dict | None:
        rows = self.brief_items(limit=100000)
        return next((r for r in rows if r["id"] == bid), None)

    def brief_set(self, bid: str, **fields) -> bool:
        allowed = {"state", "decision", "answer_cid", "day"}
        upd = {k: v for k, v in fields.items() if k in allowed}
        if not upd:
            return False
        sets = ", ".join(f"{k}=?" for k in upd) + ", updated_at=?"
        cur = self.db.execute(f"UPDATE brief_items SET {sets} WHERE id=?",
                              (*upd.values(), time.time(), bid))
        self.db.commit()
        return cur.rowcount > 0

    def brief_for_run(self, run_id: str) -> list[dict]:
        return [r for r in self.brief_items(limit=1000) if r.get("run_id") == run_id]

    def list_flows(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM flows ORDER BY name COLLATE NOCASE").fetchall()
        return [self._flow_row(r) for r in rows]

    def get_flow(self, name: str) -> dict | None:
        row = self.db.execute("SELECT * FROM flows WHERE name=? COLLATE NOCASE",
                              ((name or "").strip(),)).fetchone()
        return self._flow_row(row) if row else None

    def delete_flow(self, fid: str):
        self.db.execute("DELETE FROM flows WHERE id=?", (fid,))
        self.db.commit()

    # -- flow triggers ------------------------------------------------------

    @staticmethod
    def _trigger_row(r) -> dict:
        d = dict(r)
        try:
            d["config"] = json.loads(d.get("config") or "{}")
        except Exception:
            d["config"] = {}
        return d

    def add_flow_trigger(self, flow: str, kind: str, config: dict | None = None,
                         task_id: str = "", secret: str = "", cooldown_secs: int = 60,
                         enabled: int = 1, uid: str | None = None) -> str:
        # The owner is stamped at creation from the acting account, never passed in
        # by a caller who could name somebody else. A webhook carries no cookie, so
        # this row is the ONLY record of whose home its flow should run against.
        if uid is None:
            from . import users as usersmod
            uid = usersmod.current()
        tid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO flow_triggers (id, flow, kind, config, task_id, secret, enabled, "
            "cooldown_secs, created_at, uid, secret_rotated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (tid, flow, kind, json.dumps(config or {}), task_id, secret, int(enabled),
             int(cooldown_secs), time.time(), uid or "", time.time() if secret else 0))
        self.db.commit()
        return tid

    def rotate_hook_secret(self, trigger_id: str, ttl_days: float = 0) -> str:
        """Mint a fresh secret for one webhook and return it.

        Separate from a flow save because revoking a leaked key must not require
        re-saving (and so re-validating, and possibly re-arming) the whole flow —
        the old URL stops working the moment this returns.

        `ttl_days` sets an expiry. 0 keeps the existing default of never expiring:
        a key that dies on its own would silently stop a standing job somebody
        relies on, so expiry is a decision, not something imposed. When it IS set,
        the refusal after that date says so by name rather than reading as a leak.
        """
        import secrets as _secrets
        new = _secrets.token_urlsafe(24)
        now = time.time()
        exp = now + float(ttl_days) * 86400 if ttl_days and float(ttl_days) > 0 else 0
        self.db.execute("UPDATE flow_triggers SET secret=?, secret_rotated_at=?, "
                        "secret_expires_at=? WHERE id=? AND kind='webhook'",
                        (new, now, exp, trigger_id))
        self.db.commit()
        return new

    def flow_triggers(self, flow: str = "", kind: str = "", enabled_only: bool = False) -> list[dict]:
        q, params = "SELECT * FROM flow_triggers WHERE 1=1", []
        if flow:
            q += " AND flow=? COLLATE NOCASE"
            params.append(flow)
        if kind:
            q += " AND kind=?"
            params.append(kind)
        if enabled_only:
            q += " AND enabled=1"
        rows = self.db.execute(q + " ORDER BY created_at", params).fetchall()
        return [self._trigger_row(r) for r in rows]

    def flow_trigger(self, tid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM flow_triggers WHERE id=?", (tid,)).fetchone()
        return self._trigger_row(row) if row else None

    def update_flow_trigger(self, tid: str, **fields):
        if not fields:
            return
        if isinstance(fields.get("config"), dict):
            fields["config"] = json.dumps(fields["config"])
        cols = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE flow_triggers SET {cols} WHERE id=?", (*fields.values(), tid))
        self.db.commit()

    def flow_trigger_fired(self, tid: str, dropped: bool = False):
        """One firing (or one refused by the cooldown). Dropped fires are counted, not
        discarded — 'it never ran' and 'it ran less often than you think' look identical
        otherwise, and only one of them is a bug in the cooldown."""
        if dropped:
            self.db.execute("UPDATE flow_triggers SET dropped=dropped+1 WHERE id=?", (tid,))
        else:
            self.db.execute("UPDATE flow_triggers SET fires=fires+1, last_fired=? WHERE id=?",
                            (time.time(), tid))
        self.db.commit()

    def delete_flow_trigger(self, tid: str):
        self.db.execute("DELETE FROM flow_triggers WHERE id=?", (tid,))
        self.db.commit()

    # -- the blackboard -----------------------------------------------------

    def artifact_add(self, run_id: str, handle: str, content: str, kind: str = "output",
                     agent: str = "", child_run: str = "", task: str = "", status: str = "ok",
                     tokens_in: int = 0, tokens_out: int = 0, tainted: int = 0,
                     deps: list | None = None, space_id: str = "") -> str:
        content = content or ""
        aid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO flow_artifacts (id, run_id, handle, kind, agent, child_run, task, "
            "content, preview, bytes, status, tokens_in, tokens_out, tainted, deps, space_id, "
            "created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, run_id, handle, kind, agent, child_run, task[:400], content,
             " ".join(content.split())[:240], len(content), status, tokens_in, tokens_out,
             int(tainted), json.dumps(deps or []), space_id or "", time.time()))
        self.db.commit()
        return aid

    def artifact_get(self, run_id: str, handle: str) -> dict | None:
        row = self.db.execute("SELECT * FROM flow_artifacts WHERE run_id=? AND handle=?",
                              (run_id, handle)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["deps"] = json.loads(d.get("deps") or "[]")
        return d

    def artifact_index(self, run_id: str) -> list[dict]:
        """Every column EXCEPT `content`. The index is what goes into a prompt, and a
        query that *could* return 400 KB is how it eventually does."""
        rows = self.db.execute(
            "SELECT id, run_id, handle, kind, agent, child_run, task, preview, bytes, status, "
            "tokens_in, tokens_out, tainted, deps, space_id, created_at "
            "FROM flow_artifacts WHERE run_id=? ORDER BY created_at", (run_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["deps"] = json.loads(d.get("deps") or "[]")
            out.append(d)
        return out

    def next_handle(self, run_id: str, prefix: str = "a") -> str:
        row = self.db.execute(
            "SELECT COUNT(*) n FROM flow_artifacts WHERE run_id=? AND handle LIKE ?",
            (run_id, prefix + "%")).fetchone()
        return f"{prefix}{(row['n'] if row else 0) + 1}"

    # -- scheduled tasks ----------------------------------------------------

    def add_task(self, prompt: str, schedule_type: str, interval_seconds: int | None,
                 at_time: str | None, next_run: float | None, trigger: str = "",
                 trigger_config: str = "{}", cooldown_secs: int = 300,
                 flow: str = "", space_id: str = "", weekday: int = -1, app_id: str = "", remind: str = "") -> str:
        tid = uuid.uuid4().hex[:12]
        self.db.execute(
            'INSERT INTO tasks (id, prompt, schedule_type, interval_seconds, at_time, next_run, '
            'created_at, "trigger", trigger_config, cooldown_secs, flow, space_id, weekday, app_id, remind) '
            'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (tid, prompt, schedule_type, interval_seconds, at_time, next_run, time.time(),
             trigger, trigger_config or "{}", int(cooldown_secs), flow or "", space_id or "",
             int(weekday if weekday is not None else -1), app_id or "", remind or ""),
        )
        self.db.commit()
        return tid

    def list_tasks(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM tasks ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def due_tasks(self, now: float) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM tasks WHERE enabled=1 AND next_run IS NOT NULL AND next_run<=?", (now,)
        ).fetchall()
        return [dict(r) for r in rows]

    def update_task(self, tid: str, **fields):
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE tasks SET {cols} WHERE id=?", (*fields.values(), tid))
        self.db.commit()

    # -- the history of what the scheduler started (runlog.py reads it) -------------

    def task_run_start(self, task: dict) -> str:
        rid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO task_runs (id, task_id, prompt, flow, started_at, status) "
            "VALUES (?,?,?,?,?,'running')",
            (rid, task.get("id") or "", (task.get("prompt") or "")[:2000],
             task.get("flow") or "", time.time()))
        self.db.commit()
        return rid

    def task_run_finish(self, rid: str, status: str, result: str = "",
                        conversation_id: str = "", run_id: str = ""):
        self.db.execute(
            "UPDATE task_runs SET status=?, result=?, conversation_id=?, run_id=?, "
            "finished_at=? WHERE id=?",
            (status, (result or "")[:4000], conversation_id or "", run_id or "",
             time.time(), rid))
        self.db.commit()

    def task_runs(self, task_id: str = "", limit: int = 200, since: float = 0) -> list[dict]:
        sql, args = "SELECT * FROM task_runs WHERE started_at>?", [float(since or 0)]
        if task_id:
            sql += " AND task_id=?"
            args.append(task_id)
        rows = self.db.execute(sql + " ORDER BY started_at DESC LIMIT ?",
                               (*args, int(limit))).fetchall()
        return [dict(r) for r in rows]

    def delete_task(self, tid: str):
        self.db.execute("DELETE FROM tasks WHERE id=?", (tid,))
        self.db.commit()

    # -- proactive items (digests & suggestions) -----------------------------

    def add_proactive(self, kind: str, text: str, data: dict | None = None) -> str:
        pid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO proactive_items (id, kind, text, data, created_at) VALUES (?,?,?,?,?)",
            (pid, kind, (text or "").strip()[:4000], json.dumps(data or {}), time.time()),
        )
        self.db.commit()
        return pid

    def latest_proactive(self, kind: str) -> dict | None:
        """The newest live (undismissed) item of a kind, with its JSON data parsed."""
        row = self.db.execute(
            "SELECT * FROM proactive_items WHERE kind=? AND dismissed_at IS NULL "
            "ORDER BY created_at DESC LIMIT 1", (kind,)).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["data"] = json.loads(d.get("data") or "{}")
        except Exception:
            d["data"] = {}
        return d

    def dismiss_proactive(self, pid: str = "", kind: str = ""):
        """Dismiss one item by id, or every live item of a kind."""
        now = time.time()
        if pid:
            self.db.execute("UPDATE proactive_items SET dismissed_at=? WHERE id=? "
                            "AND dismissed_at IS NULL", (now, pid))
        elif kind:
            self.db.execute("UPDATE proactive_items SET dismissed_at=? WHERE kind=? "
                            "AND dismissed_at IS NULL", (now, kind))
        self.db.commit()

    def proactive_dismissed_since(self, kind: str, since: float) -> bool:
        row = self.db.execute(
            "SELECT 1 FROM proactive_items WHERE kind=? AND dismissed_at>? LIMIT 1",
            (kind, since)).fetchone()
        return row is not None

    # -- the OS-initiative metric --------------------------------------------

    def initiative_stats(self, since: float = 0.0) -> dict:
        """Turns split by who initiated them. Turn logs carry meta.origin
        (user | schedule | trigger | briefing | suggestion); missing = user."""
        os_t = user_t = 0
        for r in self.db.execute(
                "SELECT meta FROM logs WHERE kind='turn' AND created_at>?", (since,)).fetchall():
            try:
                origin = json.loads(r["meta"] or "{}").get("origin") or "user"
            except Exception:
                origin = "user"
            if origin == "user":
                user_t += 1
            else:
                os_t += 1
        total = os_t + user_t
        return {"os_turns": os_t, "user_turns": user_t,
                "pct_os": round(100.0 * os_t / total, 1) if total else 0.0}
