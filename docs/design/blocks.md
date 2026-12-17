# The blocks: chat, agents, executors, apps, missions and flows

This page is the map of Bento. It names the few blocks everything is built from, says which
block can call which, and shows what every step passes before it touches anything.

Some of it is built and some is agreed and not built yet. The pictures mark the second kind
with **next**, and the table at the end says where each piece stands.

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

**The executor says whether it may.** An executor, also called hands, is a list of what can be
used: tools, MCP servers, folders, sites, and credentials kept in the vault. "May this mission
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

## Still to decide

These are proposals, written down so they aren't lost.

- **Whose executor counts along a chain.** Proposed: each block uses only its own. A mission
  that calls an app needs "may call this app" in its executor, and the app's action then runs
  inside the app's executor. Calling something never lends the caller what the other one has.
- **Brains in the executor.** Proposed: a sixth part, which models the block may use. Today
  that is decided by the gate but shown nowhere near the rest.
- **Limits in the executor.** Proposed: how much a day (spend, runs), beside what. Today these
  exist in three places: a mission's budget, the per-account quota and the rate ceiling.
- **Credentials when nobody is signed in.** A mission that runs on its own needs its
  credentials usable while you're away. The setup card should say which of them are, and
  that the mission stops at the first one that isn't.

## Where each piece stands

| Piece | Today |
|---|---|
| Chat, agents, an executor for each agent, the gate, the ledger | Built. Executors are in Settings → Executors, the ledger in Permissions → Ledger. |
| A mission's own executor | Today a mission has the permissions it declared, agreed when you switch it on, and its agents' executors still limit them. Next: shown and edited as one executor, like an agent's. |
| Code and files written in a mission | Today a mission's agents run code as a step of their work. Next: code named in the mission itself, run without an agent. |
| Apps with a manifest, a consent screen, export and import | Built. Today the result is called the app's permissions. Next: shown in App Studio as the app's executor, with each part able to be turned off. |
| Importing for one account | Built. Apps, agents, companies, missions and MCP servers are each account's own. |
| A mission that travels | Built, inside a company package or an agent package, or as a file. It lands switched off and lists what it needs. |
| An app asking your agent, when it declared it | Built, as a short task of up to five steps. |
| An app's own company, with a brain and an executor chosen at import | Next. |
| App actions other blocks can call (the app's MCP extension) | Next. |
| Missions: a goal, a team, declared permissions, started by time or event | Built. |
| Schedules | Built as a separate thing today. Next: they become missions, so there is one place and one word. |
| Flows | Today a recording replays browser steps, holds its own sites and vault passwords, and a mission can run it. Next: code, agent and app steps in the same list, with one executor for the flow. |
| Remembered approvals, listed and removable | Built, in Permissions → Approvals. Next: shown in the executor they belong to. |
| Mode | Today one setting for the account (Paranoid, Balanced, Full), plus Auto in the sandbox for one chat. Next: Ask, Auto or Don't ask for each chat. A mission has no mode. |
