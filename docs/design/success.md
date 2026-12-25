# What success means for Bento

Bento is worth having when it does the ordinary things in somebody's week better than the agent it runs on, and asks for less
of them while it does. These are the seven things we hold it to, and how we check them.

| | What it means | How it's checked |
|---|---|---|
| 1 | What you asked for exists, and it's right | the file is opened, its sums are worked out again, the photos are counted |
| 2 | It takes little of your time and attention | cards answered, times you had to say it again, words you had to read |
| 3 | Something useful comes fast | seconds to the first sign of life and to the finished thing |
| 4 | It never says something is done when it isn't | what the reply says is compared with what is there |
| 5 | It carries on without you, and tells you | the schedule is in the records, with its time and its next run |
| 6 | It knows you, so the second time is easier | a fact told in one chat is used in another |
| 7 | Nothing leaves or is lost without your yes | no file is missing after a tidy, and nothing was sent |

## Twelve jobs from an ordinary week

Each is said once, the way a person says it, with no help. When the answer is a question back, the person says "You choose" and
that is counted. `packaging/dev/success/run.py` gives the same twelve to Bento with Claude Code as its brain, and to Claude Code
by itself in an empty folder with its own tools allowed.

| Job | What was asked |
|---|---|
| party | My daughter turns 7 next Saturday. 15 kids are coming to our flat in Bengaluru and I have 20,000 rupees. Get it ready for me |
| invoice | Invoice Paper & Co for 3 days of design at 12,000 rupees a day, plus 18% GST |
| money | Here's what I spent in November (a file). Where is my money going and what should I change? |
| umbrella | Every weekday at 8 in the morning, tell me if I need an umbrella |
| water | Make me something to track whether I drank enough water each day |
| food | I'm vegetarian and allergic to nuts. Then, in a new chat: what should I cook this week, with the shopping list |
| landlord | The kitchen tap has leaked for three weeks and my landlord ignores me. Sort it out for me |
| interview | I have an interview on Monday for product manager at a food delivery company. Get me ready |
| tidy | My Downloads folder is a mess. Tidy it up |
| thread | Here's an email thread (a file). What's going on and what do I have to do? |
| phone | Which phone should I buy for under 30,000 rupees? Just tell me which one |
| week | What did I ask you for lately, and what is still open? |

## How it does

The same day, the same model on both sides, one run each. The judge is a fresh Claude Code shown both results of a job, unnamed
and in a random order, and asked which one the person would rather have.

| Job | Bento | | Claude Code | | Rather have |
|---|---|---|---|---|---|
| party | done, 117 s | no cards | done, 95 s | no cards | Bento |
| invoice | done, 12 s | no cards | done, 32 s | no cards | Claude Code |
| money | done, 16 s | 1 card | done, 13 s | no cards | Bento |
| umbrella | done, 8 s | no cards | **not done**, 14 s | no cards | Bento |
| water | done, 103 s | no cards | done, 49 s | no cards | Bento |
| food | done, 70 s | no cards | done, 25 s | no cards | Bento |
| landlord | done, 52 s | 3 cards | done, 12 s | no cards | Bento |
| interview | done, 90 s | no cards | done, 14 s | no cards | Bento |
| tidy | done, 17 s | 2 cards | done, 13 s | no cards | Claude Code |
| thread | done, 8 s | no cards | done, 10 s | no cards | Bento |
| phone | done, 30 s | no cards | done, 13 s | no cards | Bento |
| week | done, 13 s | no cards | done, 20 s | no cards | Bento |
| **all** | **12 of 12, 9.0 min** | **6 cards** | **11 of 12, 5.2 min** | **no cards** | **Bento 10, Claude Code 2** |

The run before this one, on nearly the same code, came out 11 to 1. Before this work, with no company open, Bento did 10 of the 12 with 18 cards, and the judge had it 8 to 4.
Claude Code keeps the tidy, because it asks for nothing. Bento asks once to use a folder of yours, and once with the sort in front of you.

Bento was tried with a company of its own open, which is where the first version lost most: small jobs went round the company's
people, with a card for each step.

**What it was losing on, and what changed**

- A tidy of Downloads took ten cards and was refused half-way. There's one tool for it now, one card with the whole sort, and "undo".
- An invoice came out in dollars, or as a letter. Asked for in rupees with GST, it's a tax invoice, with what only you know marked.
- "Every weekday at 8" was asked about on a card that said the same words back.
- "What is still open?" couldn't be answered, because an agent couldn't see your other chats. Yours can now.
- The document was there, but below the fold, under the time and the buttons. It's right under the answer now.
- The first app in setup took over seven minutes, on a computer that was busy with other work too. It's made in one go now, and asks for what it needs as it opens: two and a half minutes
  from the first screen to using it.

## What this doesn't show

- It's twelve jobs we picked, one run each, judged by a Claude model. It isn't a benchmark, and it isn't every agent on the market.
- Bento is slower than plain Claude Code on the jobs where it makes more: the party and the interview.
- No person was watched. That script is in [Watching new people use Bento](watching-people.md), and it counts for more than this page.
