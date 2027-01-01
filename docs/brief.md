# The Brief

What your missions produced, as things to act on — not a message to read.

Every other agent delivers a standing job the same way: a wall of prose lands
in a chat or a file, once, and tomorrow's run lands another one under it.
Nothing in that wall can be tapped, nothing in it remembers that you dealt
with it, and by the third morning you have stopped reading. The Brief is the
other answer: a mission's findings land here. When your phone is connected, a mission
also [tells you there](goals.md#on-telegram-and-whatsapp) how it went.

## What a mission delivers

A mission does not write a report at you. Its specialists write **items**, one
per thing, with a tool called `brief_item`:

| Kind | What it is | Its hands |
|---|---|---|
| **Needs you** | Something you must do — a signature, a reply, a payment — with who, by when, and a drafted reply if one made sense | Done · Later · Send draft… · Open mail |
| **Decide** | An ask with two to four possible answers, offered as buttons | The choices |
| **FYI** | Worth one line, nothing to do | Done · Later |
| **Done for you** | Something the mission did on your behalf | — |

The narrative still exists — a mission's `finish` is saved as a report — but it
is the long form, behind a button. What reaches you is the items.

## One living page

There is one Brief per day. It is the same page everywhere:

![The Brief on the desktop: how much of each kind there is, then a card per item with its answers as buttons](screenshots/brief-today-desk.png)

- **The desktop** — the Brief app, grouped: needs you, decide, FYI, done for
  you. The home scene's line under the prompt bar reads `Your Brief: 2 need
  you · 1 decision` and opens it.
- **The phone** — one item per screen, the hands at a fingertip's size, ‹ › to
  step through.
- **Telegram** — a mission that delivers there sends the digest with the
  buttons under it: `✓ 1 done`, `⏸ 1 later`, and a decision's choices.
- **Out loud** — *Read it* speaks the headline and the items that need you.
- **A terminal** — `bento brief`, with the server down if need be, and `bento
  brief done <id>`, `later`, `reopen`, `decide <id> <choice>`.

Three rules make it a page rather than a feed:

- **A mission's next run updates its items instead of adding twins.** Every
  item carries a key — the mail uid, the event uid — and a re-run with the same
  key changes the item in place. A thing you marked Done stays done, whatever
  the next run says about it.
- **A thing that needs you does not stop needing you at midnight.** Open items
  carry over onto tomorrow's page. *Later* only says you saw it.
- **A decision stays in view after you make it**, with what you decided and,
  when it lands, the reply. Only Done goes under "handled".

## Your goals land here too

- **Today's step** of a [goal](goals.md) is an item, with *For your goal* and its name on it.
- **A check** such as *Have you run 10 km?* is a decision with its answers as buttons.
- **A question** a goal has for you waits here until you answer it.
- **When Bento works on a goal by itself**, what it needs from you is here as well: a yes before something goes out, a
  limit it reached, a permission that is on hold.

Answer in the Brief, on the goal's page, in a chat or on your phone. It counts once, and it leaves the other places.

## Suggested, and How I'm doing

The Brief app has three tabs. **Today** is the page above.

- **Suggested** lists things Bento noticed and thinks you'd want, each with why. Nothing happens until you say yes. Not now
  brings one back in a week if it still holds. At most three new ones a day.
- **How I'm doing** says what Bento can do on this computer, what isn't working, and which of its answers fell short. It
  checks itself once a night and files what is broken in your Brief. **Check now** does it at once.

[Bento knows itself](self-aware.md) has the whole of both.

## The Brief comes to you, and you can watch it

The Brief comes at the times you choose: 8:00 every day unless you change it. Set it on the
Brief page (*Change* under the Play button) or with `bento brief schedule 08:00,18:00`
(`--weekdays`, `--ai on`, `off` to stop). Settings → Companies → **Brief** has the same on/off
switch for your account (**Send me the Brief**) and one for each company: a company switched off is
left out of what you are sent, and its items stay in the Brief app.

![Settings → Companies → Brief: Send me the Brief, and a door to the Brief app for its times](screenshots/settings-brief-switch.png)

At each time Bento gathers what is waiting and what came
in since the last Brief, and delivers it:

- **On your screen**, a card: *Your 08:00 Brief: 3 need you · 2 decisions*, with **▶ Play**. If you
  weren't looking, it's offered once when you come back.
- **On Telegram**, the digest with its buttons, then the story as pictures.
  The message greets you by the hour and by name, then lists what waits for you company by
  company. Each line starts with what is asked: **Do** or **Decide**, then who asked and
  why. FYI and finished work are only counted. The numbers match the buttons under the
  message. When this machine has a voice of its own (Settings → Voice), the Brief is also
  read to you as an audio message; with only the browser's voice a phone gets no sound, and
  the Brief says so once.
- **In Missions → History**, as a run, so you can see it happened.

**Switch it off, for yourself or for one company.** The Brief is each account's own: your
times and switches move nobody else's. Under the schedule, **Turn my Brief off** stops it
coming and keeps your times; **Turn it on** brings it back. If you keep more than one
company, **In the Brief** has a tick for each. An unticked company's items are left out of
the Brief that is delivered (the story, the phone's message, the counts) and stay in the
Brief app, where you can still act on them.

```
bento brief schedule off              # this account's Brief off, times kept
bento brief schedule on
bento brief company                   # which companies are in it
bento brief company "Kidstube" off    # leave one out
```

![The Brief's schedule with its switches: times, Telegram, a tick per company, and off](screenshots/brief-switches.png)

![The same switches on a phone](screenshots/brief-switches-phone.png)

**▶ Play your Brief** turns it into a Stage story, narrated when voice is on: how much is waiting,
what needs you, the decisions with their choices, which missions it came from, and what's worth
knowing. It is built from the items alone, so it's there at once and costs nothing. Every number
says it came from your Brief. Tick *AI summary on top* and your agent adds two sentences on what
matters most, from the same list, one short model call per Brief. **Walk me through it** asks your
agent to tell it in a chat, as a story of its own. `bento brief play` prints the same story.

Two quiet rules: the first check after you install or update only notes the time, so you don't
get "your 08:00 Brief" at 11 at night; and when nothing is waiting, nothing interrupts you. A
machine that was off at 8:00 gives that morning's Brief when it wakes, the same day, never
yesterday's.

The same item filed by several runs (an audit on each run, say) is **one card**, marked ×2. Done or
Later on it answers all of them.

Every card in the story is a door. Each one says what the item is about, who filed it and, for a
decision, its choices. Tap it and the Brief opens on that item, with its Done, Later or choice buttons.

![The decisions in a Brief story, each with what it is about and its choices](screenshots/stage-brief-decisions.png)

On a phone the tap turns the Brief's stack to that item:

![A decision opened from the story on a phone](screenshots/stage-brief-phone-tap.png)

## Every item has hands

Done and Later are one tap. A draft can be sent — through the same gate, as
you, so `mail_send` asks first; no mission can send. *Open mail* reads the
message the item came from.

A decision's choices are buttons, and the answer is **handed back to the
agent as a turn**: "the user decided: counter at $20 — do the next step", with
the item as its whole context. The tap returns at once — the item reads
*decided: Counter at $20 · Aria is writing the reply…* — and the reply arrives
where the question was, a minute later, as *The reply*: a conversation you can
carry on. That loop — mission → decision inbox → your one word → the next
step — is the thing a message cannot do.

## When a mission is waiting for you

A mission that runs at 03:00 sometimes needs a yes: a specialist wants to fetch a
page the mission did not declare, or write a file. The approval card goes to your
screens first, as it always did. If nobody answers it within the approval window
(`fabric.approval_timeout`, fifteen minutes), the mission **waits** instead of
carrying on without the step.

Waiting means it keeps its place. Its conversation, its board, the working seconds
it has spent and the specialist's own conversation are saved in the database
(`fabric_parked`), and the question lands on the Brief as a decision:

> **daily-briefing is waiting for you: researcher wants to run fetch_url on
> https://example.com/prices** · Allow / Deny

Answer it wherever you are: the desktop, the phone, Telegram's buttons, or
`bento brief decide <id> Allow`. The mission carries on from the call it stopped
on. Allow runs that step, through the gate as it is now, so a permission you took
away in the meantime still refuses it. Deny tells the specialist no in the tool's
own result and it carries on without the step. If it needs a second permission, it
waits again with a new question.

It survives a restart. `bento brief decide` with the server stopped records the
answer, and the server carries the mission on when it next starts. A run the server
was stopped in the middle of is marked **interrupted** rather than left "running"
for ever.

Three limits, said plainly:

- It waits for three days (`fabric.park_hours`, 72), then stops, and the question
  closes. A newer run of the same mission asking the same thing replaces an older
  waiting one, so a nightly mission is one question, not a stack.
- **Stop** in the Run Inspector ends a waiting mission.
- A mission whose master or asking specialist thinks on an agent CLI (Claude Code,
  Antigravity CLI, Codex) cannot wait: its conversation lives inside that CLI, where this
  OS cannot save it. There the step is refused as before, and the Brief item says
  it did not wait. A mission started from a chat that is answering its own approvals
  does not wait either, because you are there.

The Missions row shows **waiting for you** and the Run Inspector shows the run
paused at the question, with a way to the Brief.

## What was measured

Inbox triage on a real Claude Code brain against a five-message mailbox,
three runs: 77s, 81s and 74s, one delegation each, 56k–80k tokens in. The
third run wrote two needs-you items, one decision with four choices and no
FYI, keyed on the mail uids, with the source recorded so *Open mail* works.
Tapping a choice recorded the decision at once; the agent's reply landed
6 seconds later as a drafted acceptance. On a 390px phone every hand measured
40px tall, the page did not scroll sideways, and a real touch on *Done* hit
*Done*.

## What is deliberately not here

- A mission cannot mark its own items done, and cannot decide. Those are the
  person's, and `brief_item` only adds or updates.
- The mission and run stamped on an item come from the agent that wrote it,
  never from an argument — a model cannot file something under another
  mission's name.
- No item is deleted by a run. Prune keeps the Brief with everything else
  that grows; a person's Done is a fact about the person, not about the run.
