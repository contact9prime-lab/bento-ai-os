# The blocks: chat, agents, hands, apps, missions and flows

This page is the map of Bento. It names the few blocks everything is built from, says which
block can call which, and shows what every step passes before it touches anything.

Some of it is built and some is agreed and not built yet. The pictures mark the second kind
with **next**, and the table at the end says where each piece stands.

![How Bento's blocks fit together](../img/blocks.svg)

## The blocks

| Block | What it is | What it carries |
|---|---|---|
| **Chat** | The front door. You ask, your agent answers, does the work or hands it on. | Nothing of its own. Every turn runs as your agent. |
| **Agents** | Your agent (the lead), its departments and their specialists. A company is a set of them. | A brain, and hands. |
| **Hands (executor)** | What one agent can reach: tools, MCP servers, folders, sites, and credentials kept in the vault. | They are the limit. Nothing an agent is told or granted reaches past them. |
| **Apps** | A screen with its own data. | Its own permissions, approved when you install it, and (next) its own team. |
| **Missions** | A standing job. It starts by hand, on a schedule or on an event, and ends in something you can see. | A goal, who works on it, and what you agreed it may use. |
| **Flows** | A list of steps played in order: browser steps recorded from you, code, a question for an agent, an app action, a message. | Its steps. The agents in it work through their own hands. |

Two more things sit under all of them. The **gate** decides every step. The **ledger** keeps
one row for every decision, every approval and every change.

## Who can call whom

| From | It can call |
|---|---|
| Chat | Your agent, and through it every other block. Chat is also where you make a mission, a flow or an app. |
| An agent | Another agent (a hand-over), its own hands, an app's actions, a flow, a mission. |
| A mission | Flows, code, agents, app actions. |
| A flow | Each of its steps: recorded browser steps, code, an agent, an app action, a message or a file. |
| An app | Its own data, its own team, and what its permissions name. Your agent only if the app declared it. Never the rest of your company. |
| Hands | Nothing. They are what the others reach the outside through. |

So a chain can be long and still be read from the top. A mission that runs every morning can
play a flow, the flow can call an app's action, the app can ask its own team, and the last
step can send you a message. The card you approve when you set it up shows that whole chain.

## Permissions are in every block, and there are two kinds

**An app carries its own.** They are written in the app, shown on one screen when you install
it, and they travel with it when it is exported. An app that needs agents brings them as a
company of its own, kept apart from yours. When you import it you give each of those agents a
brain and hands from what this machine has. If the app needs an MCP server you don't have, the
import says so and offers to connect it.

**Everything else uses the hands of whoever does the work.** Chat, missions and flows have no
permissions of their own to export. The agents in them do the work, and each agent can reach
only what its hands allow. Hands stay on this machine. When an agent or a company is exported,
its hands are left behind, and the machine that imports it gives it new ones.

A yes you give on a card can be remembered. Remembered approvals are listed in
Permissions → Approvals, and each can be taken back. An explicit block always wins over a yes.

## How one step is decided

![How one step is decided](../img/blocks-gate.svg)

The mode is the part you choose. There are three:

| Mode | What asks |
|---|---|
| **Ask** | Anything that changes something. |
| **Auto** | Reading, read-only MCP tools and code in the sealed sandbox run without asking. Writing outside the workspace, sending, spending, installing and anything that reads as destructive still ask. |
| **Don't ask** | Nothing, apart from the hard lines and what a person must always confirm, like installing a new server. |

Auto is the default. A change of mode is a row in the ledger.

## Where each piece stands

| Piece | Today |
|---|---|
| Chat, agents, hands, the gate, the ledger | Built. Hands are in Settings → Executors, the ledger in Permissions → Ledger. |
| Apps with their own permissions, consent screen, export and import | Built. |
| An app asking your agent, when it declared it | Built, as a short task of up to five steps. |
| An app's own company, with a brain and hands chosen at import | Next. |
| App actions other blocks can call (the app's MCP extension) | Next. |
| Missions: a goal, a team, declared permissions, started by time or event | Built. |
| Schedules | Built as a separate thing today. Next: they become missions, so there is one place and one word. |
| Flows | Today a recording replays browser steps, and a mission can run a recording. Next: code, agent and app steps in the same list. |
| Remembered approvals, listed and removable | Built, in Permissions → Approvals. Next: shown on the agent's hands too. |
| Mode | Today one setting for the account (Paranoid, Balanced, Full), plus Auto in the sandbox for one chat. Next: Ask, Auto or Don't ask for each chat and each mission. |
