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

- **Passwords and codes are never kept.** A field for a password, a one-time code or a card number
  is recorded as "you type this". A replay stops there, the Web window asks you, and it carries on
  when you're done.
- **A value can be asked each time.** When you name a recording, tick **ask me each time** beside a
  typed value and give it a name, like `customer`. A replay asks for it. Your agent fills it in
  from what you said.
- **An address is kept without its sign-in parts.** A token, a session or a code in an address is
  dropped.
- Recordings are files in your own account's folder, and no agent can read that folder.

A recording holds at most 60 steps. It records opening a page, clicks, typing and keys. Scrolling,
drags, right-clicks and drop-down lists drawn by the browser itself aren't recorded.

## Permissions

A replayed step is the same browser step your agent takes, decided by the same rules, and each one
is in the ledger.

- **A replay that posts, sends or pays asks first.** The question names what it presses. In the
  list, under **Steps**, you can say a recording needn't ask.
- **Your agent's replay is asked once.** At the default autonomy the card lists every step, and one
  yes covers them. Anything that must be your own decision is still asked: a post by a specialist
  or a mission, or a step after your agent read something from outside.
- **A site's rules still hold.** A deny rule for a site, an agent's hands and a pause all apply to
  a replayed step.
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

The stand-in model answers at once, so these are the browser's and the gate's own time. A real
model adds its thinking to each call, which is where most of an agent's browser time goes.

## What it doesn't do yet

- It works in the Web window's browser. It doesn't control other apps on your screen.
- It listens through the browser's own speech recognition in Jarvis. On a machine whose browser
  has none, type the name instead.
- A recording runs in the tab that is showing. One that opens a second tab isn't followed.
- Not tested yet: a replay from a scheduled task or inside a mission, with nobody at the screen. A
  step that needs your yes would wait for you there, as any mission's does.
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
