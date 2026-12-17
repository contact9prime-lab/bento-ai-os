# The blocks: chat, agents, executors, apps, missions and flows

This page is the map of Bento. It names the few blocks everything is built from, says which
block can call which, and shows what every step passes before it touches anything.

The table at the end says where each piece is, on screen and in the terminal.

![How Bento's blocks fit together](../img/blocks.svg)

## The blocks

| Block | What it is | What says whether it may |
|---|---|---|
| **Chat** | The front door. You ask, your agent answers, does the work or hands it on. | Your agent's executor, and the mode you chose for the chat. |
| **Agents** | Your agent (the lead), its departments and their specialists. A company is a set of them. | Each agent's own executor. |
| **Missions** | A standing job. Its definition says when it starts (by hand, a schedule, an event), what it runs (code and files, flows, app actions, agents to ask) and what comes out (a message, a Brief item, rows in its own table). | The mission's own executor. |
| **Flows** | A list of steps played in order: browser steps recorded from you, code, a question for an agent, an app action, a message. | The flow's own executor. |
| **Apps** | A screen with its own data, and actions the other blocks can call. If it needs agents, they come with it as a company of their own. | The app's own executor, made from its manifest when you install it. |

Two more things sit under all of them. The **gate** decides every step. The **ledger** keeps
one row for every decision, every approval and every change.

## What to run, and whether it may

These are two separate things, and every block keeps them apart.

**The definition says what to run.** A mission's code, the files it works on and the flows it
plays are written in the mission. A flow's steps are written in the flow. An app's code is the
app.

**The executor says whether it may.** An executor, also called hands, is what a block may do
on this computer and with its tools: tools, MCP servers, folders, sites, credentials kept in
the vault, the other blocks it may call, and a run limit. "May this mission
write that file" and "may this flow call that server" are answered there. A mission, a flow
and an agent each have one of their own. A mission doesn't have to go through an agent to run
its code. When it does ask an agent, that agent works with the agent's own executor.

An app works the same way. Its manifest lists what it needs, you agree to that on one screen
when you install it, and what you agreed becomes the app's executor. App Studio shows that
executor for the app, and you can turn parts of it off there.

## What travels and what stays

![What travels and what stays](../img/blocks-travel.svg)

An executor is never exported. It belongs to the account that made it. What travels is the
definition and the manifest, which is the list of what the block needs: tools, servers,
folders, sites and credentials, all by name and never by value.

This is the same for an app, a mission, a flow, an agent and a company. A mission can belong
to a company and travels with it.

Importing is for one account, never for the whole machine. Bento reads the manifest and shows
what it needs next to what this account already has. You fill the gaps: connect and sign in to
a server, pick a brain for each agent it brings, choose folders. Your yes then makes the
executor on your account. Another account on the same machine imports it for itself. Agents
that arrive with an app or a company stay in a company of their own, apart from yours, and a
mission lands switched off.

**Each block uses only its own executor.** A mission that calls an app needs "may call this
app" turned on in its own executor. The app's action then runs inside the app's executor. The
same holds when a mission or a flow asks an agent. Calling another block never lends the caller
what the other one has, so a small mission can't borrow a powerful app's reach.

A yes you give on a card can be remembered. It then shows in that executor as turned on, and
you can turn it off again. Turning something off always wins over an earlier yes.

## Who can call whom

| From | It can call |
|---|---|
| Chat | Your agent, and through it every other block. Chat is also where you make a mission, a flow or an app. |
| A mission | Flows, apps, agents, and its own code. |
| A flow | Each of its steps: recorded browser steps, code, an agent, an app action, a message or a file. |
| An agent | Another agent (a hand-over), an app's actions, a flow, a mission. |
| An app | Its own data and its own company. Your agent only if the app declared it. Never the rest of your company. |

So a chain can be long and still be read from the top. A mission that runs every morning can
play a flow, the flow can call an app's action, the app can ask its own team, and the last
step can send you a message. The card you approve when you set it up shows that whole chain.

## How one step is decided

![How one step is decided](../img/blocks-gate.svg)

The five checks, in plain words:

1. **Hard lines.** Harm to someone else, wiping the machine and Bento's own security files are
   refused whatever anybody agreed.
2. **Executor.** Something out of reach, or turned off, is refused. For an app this is anything
   outside its permissions.
3. **Read from outside.** If the run has read a web page, an email or anything else written by
   somebody outside, those words could be trying to steer the agent. So a step that changes
   something waits for you. Steps that only read go on.
4. **Already agreed.** Something turned on in the executor, agreed when the mission was set up,
   or part of the app's permissions runs without a question.
5. **Not decided.** This is the only check that depends on where the step comes from.

In chat you are there, so the **mode** you chose decides:

| Mode | What asks |
|---|---|
| **Ask** | Anything that changes something. |
| **Auto** | Reading, read-only MCP tools and code in the sealed sandbox run without asking. Writing outside the workspace, sending, spending, installing and anything that reads as destructive still ask. |
| **Don't ask** | Nothing, apart from the hard lines and what a person must always confirm, like installing a new server. |

Auto is the default, and a change of mode is a row in the ledger.

A mission or a flow running on its own has no mode, because nobody is there to ask. What it
may do was agreed when it was set up. A step outside that doesn't run. It waits for you in the
Brief, and your answer there can be remembered into the mission's executor.

## Brains, limits and credentials

**An executor holds no brain.** It is about what may be done on the computer and with the
tools. The brain belongs to the agent. A mission or a flow has a brain only through the agent
it asks.

**A run limit is a cap on runs, and the LLM quota is the real ceiling.** An executor can say
"at most this many runs a day". What a run can spend is decided underneath, by the quota on
the model that answers. That quota is the account's, and Usage shows it.

**Credentials are an account's.** Every token is kept in one account's vault and used by name.
An MCP server you signed in to is kept for your account, and it outlasts the chat it was signed
in from. It stays until you revoke it, until it expires, or you chose to allow it once. A
mission running on its own uses the same credentials under the same choice.

A new Bento has no accounts added. The machine itself is then the one owner, and its tokens
are that owner's. When the first account is made, they become that account's. The only keys
kept for the whole machine are the AI and voice keys an admin sets for everyone, and those are
there from the moment the machine starts.

## Quarantine

The gate also counts. A block that calls too fast is held: nothing it asks for runs until you
release it in Permissions → Quarantine. Model calls and tool calls are counted apart, so a
loop that spends money is caught sooner than a page that refreshes.

The same holds for a single permission. When one permission is asked for or refused 10 times in
10 minutes, that permission is held on its own, the rest of the block keeps working, and you are
told once instead of being asked each time.

## One run, start to finish

![One run, start to finish](../img/blocks-run.svg)

The picture follows one example mission through five steps. For each step it shows what runs,
whose executor is asked, which credential and which brain are used, and the answer. The fifth
step is something the mission was never set up to do. Nobody's executor has it turned on, so
it doesn't run and waits for you in the Brief.

## Where each piece stands

| Piece | Today |
|---|---|
| Chat, agents, an executor for each agent, the gate, the ledger | Built. Executors are in Settings → Executors, the ledger in Permissions → Ledger. |
| Mode | Built: Ask, Auto or Don't ask for each chat, in its header (`bento mode`), over the account's own in Settings → Permissions. Auto is the default: reading and code in the sealed sandbox run, the rest asks. Each change is a ledger row. A mission has no mode. |
| A mission's own executor | Built: tools the mission uses itself without an agent (code, a connected server's tools, sending), the apps it may call, and a run limit. Missions → Details shows it, with a switch for each permission. |
| A mission with no team | Built: with tools of its own, a mission needs no roster and does the work itself. |
| Schedules | Built into Missions: your agent on a schedule is listed with the missions, as a mission whose team is your agent. The Schedule tab is gone. |
| Flows | Built: a recording can hold code, ask-an-agent, ask-an-app and send steps between its browser steps (`bento recordings step`). {last} hands one step's answer to the next. A flow with no browser step starts no browser. |
| Each block uses only its own executor | Built: a mission calls only the apps it declared (`app.call`), and the app's action runs as the app. |
| A run limit | Built: at most N runs a day, in the mission's executor. A run past it is skipped and listed in History. |
| The LLM quota | Built. Daily quotas per account and per model, in Usage. |
| Apps with a manifest, a consent screen, export and import | Built. App Studio's Executor tab shows the app's executor, with a switch for each permission. |
| An app's own company | Built: an app can be exported with one of your companies as its team. On import it lands as a company of its own named for the app, your open company stays open, and you pick a brain for each of its people. |
| App actions other blocks can call (the app's MCP extension) | Built: an app declares services (`appServe`), and chat, agents, missions and flows call them (`ask_app`). |
| Importing for one account | Built. Apps, agents, companies, missions and MCP servers are each account's own. |
| A mission that travels | Built, inside a company package or an agent package, or as a file. It lands switched off and lists what it needs. |
| Credentials | Built: kept in each account's vault, with a choice of always, until a date, once, or signed in only. The machine holds only the AI and voice keys an admin sets for everyone. |
| Quarantine | Built for a whole block, and for one permission: asked for or refused 10 times in 10 minutes, it is held on its own and you are told once. Release it in Permissions → Quarantine. |
| Remembered approvals, listed and removable | Built, in Permissions → Approvals. |
| Seeing what runs where | Built: ⌖ X-ray on a mission (Missions → Details) or a flow (Web → Recordings) draws it on the Stage from its definition. Each part says where it runs (the sandbox here, an agent's brain, an app's own executor, a server through the gate, your phone), what is turned off, and how the last run went. `bento stage xray NAME` in a terminal. |
| Chat building on missions and flows | Built: chat creates, enables and runs missions (`create_flow`, `enable_flow`, `run_flow`), reads one apart (`mission_xray`), keeps and replays flows (`save_recording`, `replay_recording`) and adds a step to one (`flow_add_step`, asked on a card that shows the step). The same tools reach Claude Code, Gemini CLI and Codex through Bento's bridge, so each is the gate's decision and a ledger row. |

## What it looks like

A mission's X-ray: what runs where, what is off, and how its last run went.

![A mission's X-ray on the Stage](../screenshots/blocks-mission-xray-desk.png)

A flow's X-ray: its steps in order, and where each runs.

![A flow's X-ray on the Stage](../screenshots/blocks-flow-xray-desk.png)

A mission's executor, one switch per permission, in words.

![A mission's executor with one permission off](../screenshots/blocks-mission-executor-off-desk.png)

A chat's mode, in Chat's header.

![Chat's mode select](../screenshots/blocks-chat-mode-ask-desk.png)

An app that brings its own team: a company of its own, a brain for each.

![An app bringing its own team at import](../screenshots/blocks-app-team-desk.png)
