# Recordings: do it once, replay it in a second

An agent that uses a browser is slow for one reason: every click is a model call. It looks at the
page, decides, clicks, looks again. Most of what you ask for in a browser, you ask for again next
week.

So a task done once in the Web window can be kept as a **recording** and replayed. A replay calls
no model for its steps. Each step is found on the page and done, and the next one starts as soon as
its target is on the page. Six steps across three pages replay in under a second on this machine
(measured below).

You can make a recording two ways:

- **Do it yourself.** In the Web window press the red **Record** dot, do the task in the page, then
  press **Stop and keep** and give it a name.
- **Let your agent do it once.** After a chat turn in which your agent worked in the browser, the
  chat offers **Keep as a recording**. The steps it took are listed for you to name.

![A chat after the agent sent a reminder in the browser: under its answer, "Keep those 6 browser steps?" with a Keep as a recording button](screenshots/recordings-offer-desk.png)

![The card that names a new recording: six steps listed, each with a tick, and a note that it presses Send reminder](screenshots/recordings-keep-desk.png)

## Build a flow in Bento

A flow doesn't have to start in the browser. In Missions, on the **Flows** tab, press **New flow** and give it a name. Then add its steps in order: run code, ask one of your agents, ask one of your apps, or send a message. Each step can use what the one before it answered (`{last}`).

When part of it happens in a browser, choose where it goes and press **Record browser steps here**. The Web window opens and its bar says which flow you are recording into. Do the steps in the page and press **Stop and keep**: they go into the flow at that place. Any step can be taken out again.

A flow built on the Flows tab, with a code step and the place for browser steps.

![A flow called Morning orders on the Flows tab, with Add a step and Record browser steps here](screenshots/flow-build-steps-desk.png)

The Web window while it records into that flow.

![The Web window's bar saying Recording into Morning orders, with Stop and keep](screenshots/flow-build-recording-desk.png)

The whole flow on the Stage with ⌖ X-ray: the browser step, then the code step, and where each runs.

![The X-ray of Morning orders: open a page in the shared browser, then run code in the sandbox](screenshots/flow-build-xray-desk.png)

On a phone the Flows tab is one column. Each flow says which missions play it.

![The Flows tab on a phone: Morning orders, two steps, not run yet](screenshots/flows-tab-phone.png)

From a terminal: `bento recordings new NAME`, then `bento recordings step NAME --code …`. Your agent can do it too: `flow_add_step` with a new name makes the flow, and you say yes on a card that shows the step.

## Let the AI draft the steps

Under a flow's steps, **Or let the AI draft them** takes what you want in your own words ("every Monday, get my statement from the Ledger, sum it up in two lines and tell me") and proposes the steps. Nothing goes in until you press **Add** on a step. Your machine's brain proposes them, and only from the kinds of step a flow has: code, one of your agents, one of your apps, a message. A question for an agent you don't have, or an app you don't have, is left out and said.

A part that happens in a web page comes back in words, never as clicks the AI made up. Press **Do it in the browser** and your agent does it in the Web window, in a chat of its own. When a page asks you to sign in, or shows a code, it stops and asks you; you do that part, and it carries on. Then it asks to add what it did to your flow, on a card that lists each step. Your sign-in isn't kept, so a replay that meets the sign-in page again stops there for you.

The AI's proposal, with the web part in words and a made-up click left out.

![The AI's steps for a flow: a browser part with Do it in the browser, a question for an agent and a message, each with Add](screenshots/flow-ai-draft-desk.png)

The agent waits for you in the chat, and the Web window asks you to sign in.

![The chat saying it waits for you in the browser to sign in to the Ledger, with Open the browser](screenshots/flow-ai-waiting-desk.png)

![The Web window on a sign-in page with Bento needs you here and Done, carry on](screenshots/flow-ai-signin-desk.png)

The card that adds the agent's browser steps to the flow.

![An approval card: adds to the flow Statement digest at place 1 two browser steps, open the sign-in page and click Download statement; your sign-in isn't kept](screenshots/flow-ai-card-desk.png)

On a phone it is one column, with finger-sized buttons.

![Draft the steps with AI on a phone](screenshots/flow-ai-draft-phone.png)

From a terminal: `bento recordings plan NAME --want "what it should do"` prints the proposal, and what to say to your agent for a web part.

## Replaying one

- In the Web window, press **▶** for the list and then **Replay**.
- In the prompt bar, type its name.
- In Jarvis, say its name, or "replay" and its name. It starts as soon as the name has been said.
  Nothing is sent to a model.
- Ask your agent. It replays the recording instead of doing the steps one at a time.
- From a terminal: `bento recordings run NAME`.

The Web window shows a replay as it goes, with each step named. If the window is closed the replay
still runs.

![The list of recordings in the Web window, each with Replay, its step count and how long the last run took](screenshots/recordings-list-desk.png)

![The Web window after a replay: the page shows Reminder sent, and a note says Replayed “Remind Acme”: 6 steps in 842 ms](screenshots/recordings-replayed-desk.png)

![The same list on a 390px phone, as a sheet over the page, with the address on its own row](screenshots/recordings-list-phone.png)

## What a recording keeps

Each step names its target the way you would: what it is and what it says, like the button that
says Export. It never keeps a position on the screen. So a page whose layout moved still replays,
and a page whose button is gone stops at that step and says which.

- **Passwords and codes are never kept in a recording.** A field for a password, a one-time code or
  a card number is recorded as "you type this". A replay stops there, the Web window asks you, and
  it carries on when you're done. You can have your vault type one for you instead: see
  [A password your vault types](#a-password-your-vault-types).
- **A value can be asked each time.** When you name a recording, tick **ask me each time** beside a
  typed value and give it a name, like `customer`. A replay asks for it. Your agent fills it in
  from what you said.
- **An address is kept without its sign-in parts.** A token, a session or a code in an address is
  dropped.
- Recordings are files in your own account's folder, and no agent can read that folder.

A recording holds at most 60 steps. It records opening a page, clicks, typing and keys. Scrolling,
drags, right-clicks and drop-down lists drawn by the browser itself aren't recorded.

## A password your vault types

A replay that stops for a password can't run while you're away. So a password step can be kept in
your [vault](vault.md):

1. In Missions → **Flows**, open the recording (**Steps** on it in the Web window goes there).
2. Under the steps, each password or code step has a box. Type it once and press **Keep in my
   vault**.

From then on a replay types it for you. **Forget it** takes it out again and the replay goes back
to asking.

- It is in your vault and nowhere else. The recording keeps only the vault's name for it.
- Nobody is shown it: your agent gets "typed what the vault keeps", the Web window shows dots, and a
  page read leaves that field out. The site you type it into gets it, as it does when you type.
- Revoke it in Settings → Accounts → Your secrets and a replay asks you again, as if it had never
  been kept.
- A one-time code changes every time, so keeping one doesn't help. Leave those to be asked.
- On a machine with accounts your vault is sealed with your password. Each secret there has its
  own choice for [while you're away](vault.md#on-a-machine-with-accounts-sealed-with-your-password).

![A recording's steps in Missions, with a box under them to type the password once and a Keep in my vault button](screenshots/recordings-vault-ask-desk.png)

![The same recording after both were kept: each step says your vault keeps it and a replay types it for you, with Forget it](screenshots/recordings-vault-kept-desk.png)

![The recording's steps on a 390px phone, with the kept password and token and their Forget it buttons](screenshots/recordings-vault-phone.png)

## As a mission, on a schedule

**Schedule…** on a recording opens Missions on *Run one of my recordings on a schedule* with that
recording chosen. You say what should happen with the result ("tell me what changed since
yesterday"), when it runs and where the answer goes. The mission replays the recording, reads the
page it ended on, and does what you said.

- The consent lists the recording, how many steps it has, the sites it works on, what it presses
  that posts or sends, and how many passwords your vault types for it.
- **The consent is for those steps.** If the recording is changed afterwards, the mission refuses
  to replay it and says to save the mission again. Renaming it or keeping a password is not a
  change.
- A step that posts, sends, pays or deletes asks you each time, unless you chose "on its own" for
  that mission.
- A password that isn't kept, or is revoked, stops the run. With nobody at the desktop the
  question goes to your paired phone, or to the Brief.
- Any mission can use a recording: open the mission and add it in its **Executor**, under **Recordings it may replay**, and its agents replay it between their other steps.

From a terminal: `bento job add replay-recording --recording "NAME" --then "what to do with it"`.

![The mission form for a recording: the consent says it replays Get my statement, 6 steps on one site, and types 2 passwords from the vault with nobody there](screenshots/recordings-mission-desk.png)

## Permissions

A replayed step is the same browser step your agent takes, decided by the same rules, and each one
is in the ledger.

- **A replay that posts, sends or pays asks first.** The question names what it presses. On
  the flow's page you can say it needn't ask.
- **Your agent's replay is asked once.** At the default autonomy the card lists every step, and one
  yes covers them. Anything that must be your own decision is still asked: a post by a specialist
  or a mission, or a step after your agent read something from outside.
- **A site's rules still hold.** A deny rule for a site, an agent's hands and a pause all apply to
  a replayed step.
- **A replayed step isn't treated as a site you never named.** You recorded it, or kept it from
  your agent's steps on a card that listed them, so that is when it was approved. The other
  ethics checks still run: sending something out after a secret was read is still stopped.
- Apps, linked teams and community machines can't replay or keep a recording.

![The question before a replay that sends something: Replay “Remind Acme”? It presses “Send reminder”, with Replay and Cancel](screenshots/recordings-confirm-desk.png)

## When a replay stops

It says the step and the reason, for example: "Remind Acme" stopped at step 6 of 6 (Click "Send
reminder"): it could not find "Send reminder" on ledger.example. Nothing after that step runs.

If your agent started the replay, it is shown the page and the steps that are left, and it carries
on with its own browser steps. That turn costs model calls again. Keep the new steps afterwards and
the recording is current.

## Measured

On a throwaway server with a stand-in site whose two page loads take 0.3 s together
(`packaging/dev/recordings/run.py`):

| | Time | Model calls |
|---|---|---|
| Your agent does six steps one at a time | 3.3 s plus the model's own time | 7 |
| Your agent replays the recording | 0.8 s plus the model's own time | 2 |
| You replay it from the list, or say its name | 0.7 to 0.8 s | 0 |

A sign-in with a password and a token typed from the vault replayed in about 0.6 s (six steps),
and the mission that replays it took 1.3 s from start to answer.

The stand-in model answers at once, so these are the browser's and the gate's own time. A real
model adds its thinking to each call, which is where most of an agent's browser time goes.

## What it doesn't do yet

- It works in the Web window's browser. It doesn't control other apps on your screen.
- It listens through the browser's own speech recognition in Jarvis. On a machine whose browser
  has none, type the name instead.
- A recording runs in the tab that is showing. One that opens a second tab isn't followed.
- A mission's replay was run live with a stand-in site and model. It hasn't been run against a
  real site with a real model yet.
- A site's terms may forbid automation. See [Websites you're signed in to](sites.md).

## From a terminal

```
bento recordings                      # the list
bento recordings show NAME            # its steps
bento recordings run NAME --value customer=Initech
bento recordings remove NAME
```

Listing, showing and removing work with Bento stopped. A replay needs it running, because the
browser is the server's.
