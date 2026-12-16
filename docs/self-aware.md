# Bento knows itself

Bento keeps track of three things about itself, and shows them in the Brief.

- **What it can do here.** Which AI answers, whether missions can run, your team, mail, calendar, Telegram,
  WhatsApp, the browser, tool servers and voice, each as working, waiting on a step, or not set up.
- **Where it fell short.** Answers you stopped, corrected or asked for twice, answers that ended in an error,
  and answers that said "I can't".
- **What it thinks you'd want.** Suggestions, each with the reason and what a yes would touch. Nothing happens
  until you say yes.

Open the Brief and use the **Suggested** and **How I'm doing** tabs. In a terminal, `bento self` and
`bento suggest` show the same things.

## Suggested

![The Suggested tab with three cards: turn on a mission that was switched off, schedule a question asked on three mornings, and pick up an offer left open](screenshots/self-suggested.png)

Each card says what it suggests, why, and what a yes would do. There are three answers.

| Answer | What happens |
|---|---|
| The yes button | Bento does what the card says, and only that. |
| **Not now** | The card sleeps for a week, and comes back if it still holds. |
| **Never** | It isn't suggested again. |

What Bento notices:

- A mission you set up and left switched off. The card lists what turning it on would allow.
- A question you asked on three different days. The card offers a daily schedule for it.
- A chat where the last thing said was an offer you never answered. A yes opens that chat with a reply typed
  in, and you send it yourself.
- Mail or a calendar that is connected while no mission reads it.
- Several answers that said "I can't", or that ended in an error with no second AI to fall back on.
- No copy of your Bento kept anywhere else (admins only).

Bento notices these from what the machine already knows. No AI decides them.

It stays quiet on purpose. You get at most three new cards a day and two of one kind at once. If you say
Never twice to one kind of suggestion, that kind stops, and the tab offers **Suggest these again**. The switch
at the top turns suggestions off altogether.

![After answering: the three cards under "answered", each with how you answered and a way to bring it back](screenshots/self-answered.png)

No agent can press yes, file a suggestion or change these settings. Every answer you give is a row in the
ledger.

## How I'm doing

![The How I'm doing tab: answers in the last 14 days, how many fell short, the last self-check, and what the agent can do on this machine](screenshots/self-how-im-doing.png)

The top row counts your answers in the last 14 days, how many fell short, and the last self-check.

**What I can do here** is read from the machine each time you open the tab. A row that needs a step has a
button that opens the place to do it.

Your agent reads a short version of this list on every turn, so it can tell you which step is missing. It can
also call the `about_me` tool for the full picture before it tells you it can't do something.

### Where I fell short

| It says | Meaning |
|---|---|
| you stopped it | You pressed stop on the reply. |
| it ended in an error | The reply ended with an error. |
| it said it had done something that never ran | The reply claimed a step, and no such step ran. |
| it said it couldn't | The reply said "I can't" or similar. |
| you corrected it | Your next message started with "no", "that's not", "I meant" or similar. |
| you asked again | You asked the same thing again within half an hour. |

The last three are read from the words used, so a few may be miscounted. **Not a problem** takes one off the
count. Chats nobody typed into, like a schedule's run, aren't read.

### The weekly reading

![The weekly reading: a paragraph on what kept going wrong, marked as the AI's reading, with two proposals waiting under Suggested](screenshots/self-weekly-reading.png)

Once a week, when at least four answers fell short, the AI reads them and writes a short paragraph on what
keeps going wrong. It may propose up to three things: a way you want a kind of work done, a skill, a note, or one line of
its soul.
Each waits under Suggested, marked **proposed by the AI**, for your yes.

![Two cards marked "proposed by the AI": save a skill, and remember how sales reports should be done](screenshots/self-proposed-by-ai.png)

It can't propose a change to a permission, a security setting or a password. Anything like that is dropped
before you see it. **Read them now** runs the reading when you ask, with one AI call.

### One line of the soul

When you corrected how your agent behaves more than once (how it answers, what it checks first), the
weekly reading may propose one line for its soul: a new line, or one existing line said better.

![A card from the weekly review: the soul line as it is now, struck through, and the line it would become](screenshots/self-soul-card.png)
![The same card on a 390px phone](screenshots/self-phone-soul-card.png)

- The card shows the line as it is now and the line it would become. Nothing else in the soul changes.
- **Change the soul** writes that one line. A new line goes under a heading called *Learned with you*.
- **Undo** is on the card for 30 days. It puts the soul back exactly as it was. If you edited the soul by
  hand after the change, Undo leaves your edit alone and tells you to edit it in Profile.
- At most one soul line per reading, and at most twelve learned lines in all.
- A line about what the agent may do, or about skipping a question to you, is dropped before you see it.
- On a Zero, the soul is kept on its hub, so the change is made there.

![After a yes: the card under "answered" with an Undo button](screenshots/self-soul-undo.png)

Your agent can still ask to rewrite its soul in a chat (`update_soul`). That asks you on a card every
time, as before.

## The self-check

Bento checks itself once a night, at 03:30 unless you change the time. A machine that was off then checks
when it is next on.

![The self-check after it passed: the AI answered, and it called one of Bento's tools through the permission gate](screenshots/self-check-passed.png)

| Check | What it looks at |
|---|---|
| Database | It opens and reads cleanly. |
| Disk space | There is room where Bento keeps its data. |
| Missions | No mission that is on failed its last three runs. |
| What Oversight calls broken | A locked vault, a missing sandbox, a bot that stopped answering. |
| The AI answers | One short question to your AI. |
| The AI can use Bento's tools | The AI is asked to call one harmless tool. The proof is the ledger row, never the AI saying it did. |

The last two use the AI: two short calls a night, and one longer call a week for the reading. They are counted
in Usage like any other. **Ask the AI too** turns them off.

What the check finds broken goes into your Brief under **Needs you**, with a button that opens the place to
fix it. The next check that passes marks it done.

![The Brief with "The AI answers isn't working" under Needs you, and an Open it button](screenshots/self-brief-item.png)

The self-check never fixes anything itself. It doesn't restart, reinstall, reconnect or change a setting.

## On a phone

The two tabs are the same on a phone.

<p>
<img src="screenshots/self-phone-suggested.png" alt="The Suggested tab on a 390px phone, one card with its three answers as full-size buttons" width="300">
<img src="screenshots/self-phone-how-im-doing.png" alt="The How I'm doing tab on a 390px phone, with the counts and the list of what the agent can do" width="300">
</p>

Telegram and WhatsApp don't show suggestions yet. Something the self-check finds broken is a Brief item, so
it is in the Brief that is delivered to your phone.

## In a terminal

![A terminal showing bento self, bento self gaps and bento suggest with the same lists as the two tabs](screenshots/self-terminal.png)

| Command | What it does |
|---|---|
| `bento self` | What it can do here, what isn't working, and the last two weeks. |
| `bento self gaps` | Each answer that fell short. `dismiss ID` takes one off the count. |
| `bento self check` | Runs the checks that need no AI, and files what is broken in the Brief. |
| `bento self at 04:00`, `on`, `off` | When the nightly check runs, or whether it runs. |
| `bento self ai off`, `review off` | Stop the checks that use the AI, or the weekly reading. |
| `bento suggest` | What is suggested. |
| `bento suggest yes KEY`, `later KEY`, `never KEY` | Your answer. |
| `bento suggest undo KEY` | Put the soul back as it was before a line you said yes to. |
| `bento suggest again KIND` | Bring back a kind you silenced. |
| `bento suggest off` | Stop suggestions. |

These read your own database, so they work while Bento's server is stopped. The two AI checks need the
server. A yes that turns on a mission, adds a schedule or opens a screen is given in the Brief.

## What it doesn't do

- It doesn't act on a suggestion by itself, at any autonomy level.
- It doesn't read chats that belong to another account.
- It doesn't judge whether an answer was good. It counts what happened around the answer.
- It doesn't see what an agent CLI did with its own tools outside Bento.
