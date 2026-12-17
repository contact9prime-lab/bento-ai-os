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
| **Apps** | A screen with its own data, and actions the other blocks can call. If it needs agents, they come with it as a company of their own. | The app's own permissions, approved when you install it. |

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

An app is the one block that answers the question differently. It carries its own permissions,
they are shown on one screen when you install it, and they travel with it. The agents an app
brings are kept apart from your company. When you import the app you pick a brain for each of
them and give each an executor from what this machine has. If the app needs an MCP server you
don't have, the import says so and offers to connect it.

An executor stays on this machine. When an agent, a company or a mission is exported, its
executor is left behind, and the machine that imports it gives it a new one.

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

## Where each piece stands

| Piece | Today |
|---|---|
| Chat, agents, an executor for each agent, the gate, the ledger | Built. Executors are in Settings → Executors, the ledger in Permissions → Ledger. |
| A mission's own executor | Today a mission has the permissions it declared, agreed when you switch it on, and its agents' executors still limit them. Next: shown and edited as one executor, like an agent's. |
| Code and files written in a mission | Today a mission's agents run code as a step of their work. Next: code named in the mission itself, run without an agent. |
| Apps with their own permissions, consent screen, export and import | Built. |
| An app asking your agent, when it declared it | Built, as a short task of up to five steps. |
| An app's own company, with a brain and an executor chosen at import | Next. |
| App actions other blocks can call (the app's MCP extension) | Next. |
| Missions: a goal, a team, declared permissions, started by time or event | Built. |
| Schedules | Built as a separate thing today. Next: they become missions, so there is one place and one word. |
| Flows | Today a recording replays browser steps, holds its own sites and vault passwords, and a mission can run it. Next: code, agent and app steps in the same list, with one executor for the flow. |
| Remembered approvals, listed and removable | Built, in Permissions → Approvals. Next: shown in the executor they belong to. |
| Mode | Today one setting for the account (Paranoid, Balanced, Full), plus Auto in the sandbox for one chat. Next: Ask, Auto or Don't ask for each chat. A mission has no mode. |
