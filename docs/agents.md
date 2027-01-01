# Agents: a brain, hands, permissions and skills

Every agent on this machine is built from the same four parts. Settings has one place for
each:

| Part | What it is | Where you set it |
|---|---|---|
| **Brain** | What the agent thinks with: a cloud model with a key, a model running locally, or another AI agent installed here (Claude Code, Antigravity CLI, Codex) | **Settings → AI providers** |
| **Hands** | What it can reach: which tools, which folders (read-only or read-write), which web addresses and which MCP servers. This is an *executor*. | **Settings → Executors** |
| **Permissions** | What it is *allowed* to do with those hands, and how far it may go without asking | its card in **Settings → Agents**, and the Permissions app |
| **Skills** | Procedures it knows: which steps to follow, which tool to use for what | its card in **Settings → Agents** (Edit) |

There is always one **lead agent**, which you name (Bento by default; a machine set up
before that was the default keeps Aria). It is the agent you
talk to, and it hands work to the others: your **specialists**. Each specialist has its own
soul and its own brain, hands, permissions and skills. Specialists can ask each other
questions, talk a problem through in a huddle, and work with agents on a linked team (see
[team.md](team.md)), but only where a permission says they may.

**Everything is recorded.** Every step any agent takes, every refusal and every change to a
brain, hands or permission is a row in the ledger (Logs, or `bento audit`).

## AI providers: the brains

![Settings → AI providers: In use lists everything switched on and who uses it](screenshots/settings-brains.png)

AI providers lists every brain this machine has and each one's settings. Which agent thinks
with which is chosen on the agent, in **Agents**. The tab has five sections:

- **In use**: everything switched on, whether it's ready, and who uses it (your lead, its
  backups, and any agent pinned to it). **Settings** on a row opens that provider's card.
- **Model providers**: local models through Ollama, then Anthropic, OpenAI, OpenRouter,
  Google (Gemini) and any OpenAI-compatible server. One you haven't switched on is a single
  line. Switch it on and its key and model list open under it.
- **Installed agents**: a switch for each AI agent installed here (Claude Code, Antigravity CLI,
  Codex, Hermes, OpenClaw). One that is off is never used: not by your lead, not by an agent
  pinned to it, not as a backup. Your lead's own brain can't be switched off here; choose
  another one for it first. Below the switches are each agent's settings, then one row for
  each agent that isn't installed, with **Install** and **Docs**. The ⓘ shows the exact
  command Install runs. In a terminal: `bento brain agents [on|off <id>]`.

  ![Installed agents: a switch for each, then Claude Code's own settings](screenshots/settings-installed-agents.png)
- **Images**: which service makes pictures.
- **Video**: short clips (3 to 15 seconds) from a description, made by Google's Gemini Omni Flash
  with your Google key. It is the one video API left: OpenAI shut down Sora on 24 September 2026,
  and Google replaced Veo in the Gemini API on 22 October 2026. Google bills per second with no
  free tier (about $0.07 a second at 720p), so your agent asks you before every clip and the card
  says what it will cost; each clip is kept in the gallery and recorded in Usage. In a terminal:
  `bento video "…" [--seconds 8] [--aspect 9:16]` shows the cost, and `--yes` makes it.

  ![AI providers → Video: Google (Gemini Omni Flash), the quality and what an 8-second clip costs](screenshots/settings-video.png)
- **Voice**: which service speaks (this browser, this computer, ElevenLabs, OpenAI or Google
  Cloud) and its key. How replies are read aloud stays in Settings → Voice.

Settings save themselves. Flip a switch, pick from a list or leave a box, and the header says
**Saved**. Cards that talk to another service, like a channel or a mail account, keep their
own **Save** and **Test**.

### Claude Code, Antigravity CLI and Codex

![Chat answered by an agent app. The picture is from when Gemini CLI was one of them; Antigravity CLI has taken its place. Each reply labelled "◈ Gemini CLI · gemini-2.5-pro", its
list_directory step shown as a card, and the follow-up answered with the conversation so
far](screenshots/chat-gemini-cli.png)

Any of these three can be the brain for chat, the prompt bar, an app's agent panel,
Telegram, WhatsApp and scheduled turns. Each signs in with its own account: Claude Code
with a Claude subscription, Antigravity CLI with a Google account (`agy` once), Codex with
a ChatGPT account (`codex login` once). Bento never passes any of them a key.

Antigravity CLI may keep its sign-in in your desktop keyring, which Bento's sandbox can't open. Then Chat
says so and gives the one command that keeps it in a file instead.

| | Install (offered in AI providers, licence shown first) | How the envelope is enforced |
|---|---|---|
| **Claude Code** | Anthropic's installer | its tool list, folders and a spend ceiling |
| **Antigravity CLI** | Google's installer (proprietary) | its own permission rules for the run: reading only, editing files, or a shell too. Folders shared read-only stay read-only. No spend ceiling |
| **Codex** | `npm install --global --prefix ~/.local @openai/codex` (Apache-2.0) | its sandbox: `read-only`, or `workspace-write` in the workspace folder. No spend ceiling |

The folder and tools in **Settings → Executors** bound all three. By default the agent app can
read, search the web, and create and edit files in your workspace, so a deck you ask for ends up
as a file. Running commands is off until you tick it. If you never changed this list, an update
moves it to the new default once; a list you chose is kept.

Whichever app answers, Bento's own tools reach it through one connection: your memory, skills,
the Stage, saving a story as a deck or PDF, finding tools, and your team. Every call goes through
Bento's permissions and lands in the ledger. Antigravity CLI sees them as `bento_bento:<tool>`
behind its `call_mcp_tool` step, and Bento tells it so.

In setup, choosing an AI app you already have counts as giving Bento a brain, and the next step
is answered by that app:

![Setup's brain step with Antigravity CLI picked under An AI app you already have](screenshots/setup-brain-agent-app.png)

![The next step, Watch it answer, after Use it: Give it a brain is ticked with Antigravity CLI](screenshots/setup-brain-agent-app-next.png)

<img src="screenshots/setup-hello-agent-app-phone.png" alt="Watch it answer on a 390px phone, with an agent app as the brain: the question box, Ask it something, and Antigravity CLI's own reply under it" width="30%">

Only Claude Code takes
a spend ceiling, so for the other two the envelope says "no spend ceiling of its own".
Claude Code continues its own session between turns. Antigravity CLI and Codex are sent the
conversation so far with each turn.

A conversation can hold more than Claude Code's session saw: a turn you stopped, an answer
from another brain before you switched, a specialist you addressed with `@name`. Each reply
Claude Code gives is marked with its session, and whatever came after the last marked reply
is sent along with your next message. If the session itself is gone (its files were deleted,
or a backup was restored on another machine), the turn starts a new one and is sent the
conversation so far instead of failing. This works the same in Chat, in every app's agent
panel, and over Telegram and WhatsApp, and it survives a restart.

All three can be started with this OS's own tools for one run, over MCP (the run
bridge), so what they do through those tools passes the permission gate and lands in the
ledger. Each is told in its own way: Claude Code a flag, Antigravity CLI a plugin and settings for that
run only, Codex `-c` overrides with its token read from the environment.

- **Hand work to your specialists.** In a chat, all three get `delegate` and `huddle`.
- **Run a mission.** All three can, and the mission's promise about what each step can reach holds.
  Claude Code and Antigravity CLI have their own tools switched off for the run. Codex can't switch
  all of its own off, so it is walled off instead: an empty folder, none of your files, and a network that
  reaches only its own model and Bento's tools. That needs `bubblewrap`. Where it can't start, a mission
  runs on your provider model instead, and the Missions app says so before the Run button.

### A team of Claude Code, Antigravity CLI and Codex

Any agent can be pinned to one of these CLIs instead of a provider model: pick "Antigravity CLI ·
gemini-4-neon-high" or "Codex CLI · gpt-6.3-astra" in its Brain picker, or run
`bento team set researcher antigravity-cli/gemini-4-neon-high`. It then answers on that CLI whatever
your lead runs on, with this OS's tools and gate. So your lead can be on Claude Code, hand
the research to a specialist on Antigravity CLI, and have one on Codex check the code, and they
can huddle and vote together.

![Settings → Agents: researcher on Gemini CLI, which Antigravity CLI has replaced, validator on Claude Code, writer on Codex CLI](screenshots/team-three-clis.png)

A Codex specialist on a mission works on Codex, walled off as above. Where this computer can't wall it
off, the specialist runs on the machine's brain instead, and the run's log says so.

Hermes and OpenClaw are detected but not yet driven: Bento does not know their headless
output. They are listed with that sentence and cannot be chosen as the brain. Before this
change, choosing one ran Claude Code under its name.

A specialist can have its own brain: pick a model on its card in **Agents**. If that
provider is switched off or has no key, the agent uses the lead agent's brain, and the card
says why.

![The same page on a 390px phone](screenshots/settings-brains-phone.png)

## Finding your way in Settings

A long Settings page is split into sections, with a row of chips at its top: Agents has Lead
agent, Models, Working together, Your agents, Map and Sharing, for example. Only the section
you pick is shown, and the page remembers it. Searching shows every card again, from every
page. When something changes behind the page (an agent saved, a company switched), Settings
stays where you were instead of jumping back to the top.

![Settings → Agents with its sections](screenshots/settings-sections.png)

## Your agent's other self

Your agent can have a second self on another agent CLI: Bento on Claude Code, and Bento-Codex on
Codex CLI, with the same soul, memory and company. Set it in Settings → Agents → Lead agent →
Other self, or with `bento twin set codex`. It's named after your agent and its CLI, and you can
give it another name.

- **A second opinion.** Start a message with `@both` and your agent hands the same question to its
  other self, then shows both answers and where they agree and differ. Choose "every time" and every
  question gets both.
- **Work handed to it.** Your agent can hand it part of a job, as it would a specialist, for example
  something it wants done by the other model or in parallel.
- **Talk to it by name.** `@Bento-Codex …` in Chat, the terminal, Telegram or WhatsApp.
- **It answers when your agent's brain is down.** It stands first among the fallbacks, unless you
  untick that.

In the Office it sits at the desk beside your agent's: the same face, drawn as a copy with a bright
edge, and its CLI on a tag over the chair. The first time it appears it steps out of your agent.
While it works, a line of light joins the two desks. In the 3D office and the Town it has a desk of
its own in your agent's room and is lit from inside. Everywhere else its face is your agent's, with a
ring the colour of its light.

**More than one, each with backups.** **＋ Add another self** puts a third voice on another CLI
(three selves at most, since each one asked is a whole model turn), for example Bento-Claude on
Claude Code and Bento-Codex on Codex CLI. Each self has **If it can't run here**: up to two brains
it answers on, in order, when its own CLI isn't installed or is switched off (another CLI, or a
provider model). With several selves, `@both` asks all of them at once, and when the question is a
choice your agent counts who picks what, itself included ("2 of 3 for A"). The count is advice: the
decision stays yours. From a terminal: `bento twin add claude-code`, `bento twin backup NAME
--backup openai/MODEL`, `bento twin drop NAME`. The Office draws the first one.

![Settings → Agents → Other selves: Bento-Claude with Codex CLI as its backup, and Bento-Codex added below](screenshots/twin-many-desk.png)

<img src="screenshots/twin-many-phone.png" alt="Other selves on a phone, each with its backups" width="260">

It works like a specialist in every other way: each of its steps goes through the same permissions
and ledger, and it can't hand work on or call a huddle. Only an admin can put it on an agent CLI on
a machine with accounts, since a CLI runs on the machine's own sign-in.

![Settings → Agents → Lead agent: its other self on Claude Code](screenshots/twin-settings-desk.png)

![@both: your agent handed the question to its other self and answered with both side by side](screenshots/twin-both-desk.png)

<img src="screenshots/twin-settings-phone.png" alt="The Other self setting on a phone" width="260">

![The Office: Bento hands its other self, Bento-Codex, a second opinion; a line of light joins the desks](screenshots/twin-office-desk.png)

![The Town: Bento-Codex at its own desk in Bento's office](screenshots/twin-town-desk.png)

## Making an agent

![The agent editor after "Draft it": the drafted face in the header, the persona drafted in
full and editable, and the Look row with its description, a Redesign box and "Give it this look
when I save"](screenshots/agent-editor-drafted.png)

**＋ New agent** (in Settings → Agents) opens one editor. It
has three steps you can jump between: **Who it is**, **What it can use** and **Limits &
trust**.

Say what you need in a sentence and press **Draft it**. The machine's brain drafts the whole
agent, and nothing is written until you press **Save**:

- **Its persona (soul)**, in full, in the box under the name. This is what the agent is told
  every time it works, so it is shown large and you can change any of it.
- **Its look.** A face that fits the job, from the same options as the character editor. It
  appears in the header and in the **Look** row. Describe another one and press **✦ Redesign**,
  or untick *Give it this look when I save* to keep the face it would get anyway. The blazer
  stays your lead's.
- **Its tools, and the skills it should follow.** Skills already installed are ticked for it.
- **New skills it would bring**, when the job needs know-how nothing installed covers (a
  checklist, a house style, the steps of a procedure). At most two, on the **What it can use**
  step. Each shows its name, what it is for and its full text, and you can edit all three.
  Each ticked one is created when you save. A skill with that name that already exists is
  never replaced: it is attached instead, and a toast says so.

![Step 2 after a draft: "New skills it would bring" with one skill, invoice-filing, ticked, its
name, purpose and full text editable, above the installed skills](screenshots/agent-editor-new-skill.png)

On an existing agent the box reads **Ask for a change** ("let it read files too"). It changes
the look only when you ask about the look.

**Save** is on every step once the agent has a name, because a drafted agent is often ready as
it arrives. A refused save is said in a toast, and the editor stays open with everything you
typed. **Limits & trust** is three plain choices: *Asks first*, *Careful* and *Trusted*. None
of them goes above this machine's own autonomy level.

![The same editor on a 390px phone: full screen, the steps shortened to Who, Tools and Limits,
and the drafted skill's card with its full text](screenshots/agent-editor-phone.png)

On a phone the editor fills the screen, and every control is at least a fingertip tall.

From a terminal, `bento team draft "someone who files the invoices that arrive"` drafts the
same agent. It prints the look, the whole persona, the tools, the skills and the full text of
any new skill, then asks before saving (`--yes` saves without asking). It saves the same way
the editor does.

## Executors: the hands

![Settings → Executors: the default, read-only and a custom "reports" executor, each saying what it reaches and which agents use it](screenshots/settings-hands.png)

An executor is a set of hands. It says what an agent **can reach**:

- **Tools**: every tool, or only the ones ticked, grouped as Files, Web, Shell & code, Git,
  Memory, Mail & calendar, Messages, Desktop and so on.
- **Folders**: each one read-only or read-write. `@workspace` means the workspace;
  *anywhere the machine allows* means no extra limit beyond the machine's own folder jail.
- **Web**: any address, none, or only the addresses you list (`https://api.github.com/*`).
- **MCP servers**: every server, none, or the ones you tick.

Two executors are built in:

- **default**: every tool, anywhere the machine allows, the web and every MCP server. It is
  what agents had before executors existed, so nothing changes until you narrow one.
- **read-only**: reading tools only, the workspace read-only, the web, no MCP servers.

You can change a built-in executor, but not delete it. Delete one of your own and its
agents go back to **default**, never to an executor that no longer exists.

**Reaching is not permission.** An executor is a ceiling, not a grant. The permission gate
checks it before any permission, and none reaches past it: a read-only agent that
has been granted "write files everywhere" still cannot write. Inside its hands, the agent
still needs its permissions to act. A refusal names the executor and what it did not reach
("analyst's hands do not reach this: /srv/x is outside this executor's folders").

**A shell is a tool, and the page says so.** A command line reaches whatever the machine's
folder jail allows, not only the executor's folders. The editor says this beside any
executor that includes a shell tool. Leave shell tools out to make the folder list a real
limit, or turn on the folder jail (**Executors → The machine's own limit**).

Folders are checked against the path a write would **really** land on: `~` expanded, a
relative path taken from the workspace, and `..` and symlinks resolved. A folder rule for
`~/reports` does not cover `~/reports/../.bashrc`.

![The same page on a 390px phone](screenshots/settings-hands-phone.png)

## Agents: who has what

![Settings → Agents: each specialist with its brain, hands, permissions, skills, who it may ask and its missions](screenshots/settings-agents.png)

The **Lead agent** group names your agent, sets its **look**, its brain and its hands. **Thinks
with** is its first choice; **Then, in this order** lists the backups asked in turn when that one
can't answer (`bento brain fallbacks`).

![Agents → Lead agent: thinks with Claude Code · opus, then its backups in order](screenshots/settings-lead-brain.png)

On a phone the same rows stack:

![Agents → Lead agent on a 390px phone](screenshots/settings-lead-brain-phone.png) **How it works** holds the rest: the workspace, the most steps a turn
may take, what happens to a conversation that outgrows the model, and the model App Studio
builds with. Below them, **Your agents** shows each specialist on one card:

- **Look**: its character, the same one in Chat, the Office and the Crew stage. **Change…**
  opens the editor, **✦ Describe it** opens it on the box where you say what you want in
  words. Tapping the face on the card does the same. (From a terminal: `bento avatar`.)

  ![An agent card in Settings → Agents with its Look row: Change… and ✦ Describe it](screenshots/settings-agents-look.png)

- **Brain**: what it answers on right now, and why when that is not its own pick.
- **Hands**: which executor it has. Changing it applies at once and is recorded.
- **Permissions**: its autonomy and what it has been allowed or refused, by kind (files,
  web, agents, …). "Inside missions" counts the permissions a mission gives it only while
  that mission runs. **Open** goes to the Permissions app.
- **Skills**, **who it may ask** (and who is blocked), its **missions**, and any linked
  team that may ask it.

**Edit** opens the agent editor (soul, tools, skills, autonomy). **＋ New agent** creates
one.

The Agents tab also has everything about your agents working together:

- **Your agents, by company.** Each company you keep, its departments with their heads, and the
  agents in them. Agents in no company are under **Default company**.
- **Models**: each agent's company, its first choice and its backups in order.
- **Huddles**: start a huddle, let them talk, and the log of every agent-to-agent
  conversation. Every huddle is also kept in Chat under **Huddles**. Who may ask whom, the
  talk mode and the limits are in **Companies → Working together**: the Default company for
  every agent, and each company for its own people.

Two tabs sit beside Agents:

- **Network & Teams** is the machines and the teams you link with, in three parts:
  - **Discovery and linkage**: the machines on your network, new machines and Make a Zero,
    linked teams, the community, and messages with the people on linked teams;
  - **Team to agent mapping**: who each Zero and team talks to here, and what that gives it
    ([Network](network.md#team-to-agent-mapping));
  - **Maps**: the logical map and the physical one.
- **Permissions** has what your agents may do on their own:
  - autonomy, and how content from a web page or an MCP server is treated;
  - a count of what is allowed right now, by where it came from (you, missions, the matrix,
    linked teams, the community, apps), and what waits for your review or sits in
    quarantine;
  - the ledger: whether an action that can't be recorded is refused, a check that no row was
    changed, and a door into it.

  Each count opens the Permissions app on the matching tab.

![Settings → Permissions: what is allowed now by source, waiting for review, and the ledger check](screenshots/settings-permissions.png)

![Settings → Agents: your agents grouped by company and department](screenshots/agents-companies.png)

![The same page on a 390px phone](screenshots/settings-agents-phone.png)

### Your lead hands work to them, whatever its brain

Your lead is told who its specialists are: each one's name and the first sentence of its
soul, which is how you described the job. When you ask for one of those jobs ("build me a
tool" with a toolsmith on the roster), it hands the work over with `delegate` and reports
what they did, instead of doing it itself.

This holds when the lead's brain is Claude Code. A chat turn forwarded to Claude Code keeps
its own tools and also gets this OS's own, starting with `delegate` and `huddle`, over the
same bridge missions use. Every hand-over passes this OS's permission check, asks you when a
built-in turn would, and is in the audit log. The same applies to a message sent from
Telegram or WhatsApp. A scheduled turn can't hand work on, because nobody is there to approve it. A
mission is how a schedule gets a team.

Addressing someone directly always wins: `@toolsmith build a VCP scanner` goes to the
toolsmith, `@researcher @validator is this right?` starts a huddle, whatever the brain.
Before this, with Claude Code as the brain, even an `@toolsmith` message was answered by
Claude Code itself.

### What a lead on Claude Code, Antigravity CLI or Codex knows and keeps

A lead that answers through one of these gets the same things the built-in lead has:

![A chat answered by Claude Code: it reads the attached picture, answers from memory and saves a new fact](screenshots/chat-cli-knows.png)

The same turn on a phone:

![The same chat on a 390px phone](screenshots/chat-cli-knows-phone.png)

- **Your memory.** What this machine remembers about you, the notes of the conversation
  and the latest facts from the knowledge graph are in front of it on every turn, in the
  space the conversation belongs to. It can look further with `recall` and `kg_query`.
- **A way to keep things.** When you tell it something worth keeping, it saves it with
  `remember` or `kg_add`, so every screen and every other brain knows it. It is told not to
  use the CLI's own memory files, which nothing else here reads. Each save and each lookup
  is a permission check and a line in the ledger, like any tool.
- **Your skills and connected servers**, by name, so it loads a skill before a job the
  skill covers and calls a connected server's tools.
- **Pictures.** One attached in Chat, or a photo sent on Telegram, reaches the brain that
  answers. Claude Code gets it inside the message. Antigravity CLI and Codex get it as a file in
  the workspace, named in the request. That way hasn't been measured.

A scheduled prompt reads your memory too, and can't change it. It has a small set of Bento's tools: send to
your own Telegram or WhatsApp, notify you, save a report, file a Brief item, look things up in memory and the
graph, and use the services you connected. A task from a linked team or a Zero is given none of your memory through this door.

When you address somebody by name in a conversation (`@researcher summarise it`,
`@Sales price that`, `@a @b is this right?`), they are shown what was said before, so "it"
and "that" mean something. From Telegram and WhatsApp too, where `@a @b` now starts a
huddle as it does at the desk.

A turn you stop keeps what it had written. If the brain is not available (a usage limit, a
lapsed sign-in), the next one on your list in Settings → Agents → Lead agent answers: in Chat, on
Telegram, on WhatsApp and for a scheduled job. What a turn on one of these agents cost is
in Usage with the rest.

Both kinds of lead are told to finish the job before replying: to do the next step
instead of offering it, and to set up a schedule instead of asking you to message again.

## The map

![The map: brains, teams and missions on the left; agents in the middle; their hands, then skills on the right, with a line for every relationship](screenshots/settings-agents-map.png)

At the bottom of **Agents**, the map draws every agent and everything it is connected to,
with one line per relationship:

- *thinks with* (its brain), *works with* (its hands) and *knows* (a skill);
- *may ask* / *may not ask* (the matrix), and *delegates* (the lead agent to each
  specialist);
- *mission roster* (a mission that puts it to work), and *linked team* (another team that
  may ask it, including their missions and standing permissions).

Inside a company or department, the agents on the ring are joined by who may ask whom: a solid
line where a question is allowed (a cell set to allow, or an open cell in Swarm), a dashed line
where it is blocked, and an arrow pointing at the one who answers when it goes one way only. An
agent's panel lists the same in words: **May ask**, **Can't ask** and **Asks first** (you are asked).

![The map inside the Default company: researcher and writer may ask each other, validator may ask writer (an arrow), researcher may not ask validator (dashed), and researcher's panel says so](screenshots/settings-agents-map-talk.png)

Tap an agent to see only its lines:

![The map with the analyst selected: its brain, its "reports" hands, and who may and may not ask it](screenshots/settings-agents-map-focus.png)

On a phone the map scrolls sideways instead of squeezing four columns into the screen:

![The map on a 390px phone, scrolling sideways](screenshots/settings-agents-map-phone.png)

The map, the cards and `bento agents` come from one computation (`agentos/agentmap.py`),
drawn from the same rows the permission gate checks. They cannot disagree about who
reaches what.

## From a terminal

```
bento agents                          # every agent: brain, hands, permissions, skills, company
bento agents map                      # the map as lines: "analyst ─works with→ reports"
bento agents hands analyst read-only  # give an agent hands (@agent is the lead agent)

bento hands                           # the executors, and what each reaches
bento hands show reports
bento hands set reports --tools read_file,write_file,save_report \
    --folder ~/reports:rw --folder @workspace:ro --web none --mcp ""
bento hands rm reports                # its agents go back to default
```

All of these work with the server down, and every write is recorded.

## Where it lives

| | |
|---|---|
| Executors (hands) | `agentos/hands.py` (profiles, the built-ins, `refusal()`, `assign`) · `executor_profiles` table · `subagents.profile` · `agent_profile` in config for the lead agent |
| The ceiling | `policy.PDP._decide` step 2a (rule `reach`), `PDP.reach_of`; `Agent._tools` hides what the hands cannot hold |
| The map | `agentos/agentmap.py` (`overview`, `graph`, `text`) |
| Routes | `GET /api/hands`, `PUT/DELETE /api/hands/{name}`, `GET /api/agents`, `GET /api/agents/graph`, `PUT /api/agents/{key}/hands` |
| Pages | Settings → AI providers / Executors / Agents (`11-settings.js`, `11e-hands.js`) |
| Tests | `tests/test_hands.py` |
