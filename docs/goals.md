# Goals: what you want to reach, and the next thing to do about it

Say what you want to reach, in your own words. Bento works out a plan, does its own part, and
brings you the next step on the day it's due. When things change, the plan changes with them.

![One goal: today's run at the top, a question Bento needs answered, and the goal's own chat beside it](screenshots/goals-one-desk.png)

## Set a goal

Say it in Chat, on the prompt bar or from your phone:

> I want to run a half marathon on 14 March. I can run 5 km today. Get me there.

Your agent looks things up when it helps, writes a plan with dates, and keeps it as a goal. If the
plan gives Bento work of its own, it asks you first, on a card that lists what it will do.

Or open **Goals → New goal**, write a sentence, and add where you are now and a date if there is
one. You see the plan before anything is kept: change the words, leave steps out, pick who works
on it, then **Keep this goal**.

![The plan before it's kept: the goal, how you'll know, who works on it and the steps](screenshots/goals-plan-desk.png)

A plan is made of four kinds of step:

| Kind | What it is |
|---|---|
| A step | Something you do, usually on a day |
| A checkpoint | A yes or no on a date: *Have you run 10 km?* The answer decides what comes next |
| A question | Something Bento needs to know. It waits until you answer |
| Bento's step | Work Bento does itself, on its day |

## Who does the work

Your lead agent decides. If one of your companies fits the goal, the goal is worked on there, and
each of Bento's steps goes to the department or agent that fits it. *Get ten customers for my
notebook box* on a machine with a company went to that company: the invitation to Growth, the
margin check to Finance, the welcome note to Customer experience. With no company, your own agents
or Bento itself do it. **Edit** on the goal changes who.

What a step may do is what that agent may always do. Anything that needs your yes still asks you,
on your screens and your phone.

## Today's step comes to you

On the day, the step is on the desktop, at the top of your phone's Home, in your Brief (and in the
Telegram message your Brief sends) and in an empty chat.

![A phone's Home: today's run with I did it and Not today, and a question under it](screenshots/goals-home-phone.png)

- **I did it** records it, everywhere at once, and says what is next.
- **Not today** moves it to tomorrow. **Another day** lets you pick.
- **Yes / Not yet** answers a checkpoint. *Not yet* makes Bento look at the plan again.

You can also just say it in Chat: *I ran 4 km today, felt good.*

![The desktop: today's step beside the town, under the prompt bar](screenshots/goals-home-desk.png)

## See how far you are

Every goal has a picture that counts: stones on a path, parcels on a table, coins in a tray. It opens the
goal's own page, stands on its card in the list, and all of them together are the
[Goals scene](desktop.md#the-goals-scene) on your desktop and the top of Home on your phone.

![A goal's page: 5 of 21.1 km in large type beside its picture, with the next step under it](screenshots/goal-page-desk.png)

## Or let Bento work on it by itself

Some goals are mostly yours: run, study, practise. In others most of the steps are something Bento can
do. Then the goal's page says so, shows what Bento asks before and what it may do without asking, and has
one button: **Start**. When Bento lays out a new plan like that, **Keep it and let Bento start** does both.

![A goal Bento can get on with: how many of its steps are Bento's, what it asks you before, and Start](screenshots/goal-start-phone.png)

It becomes a [mission that works on a goal](missions.md#a-goal-it-works-on-by-itself), made from the goal
as it stands. Nothing is asked again, and the goal stays on. From then on the two are one thing:

- **The plan here is what it works from.** It studies, then does Bento's steps, each ticked here when the
  work says it is finished. One that came back without what it was for goes back on the list, and one that
  waits for your yes isn't ticked until it went out.
- **Your steps stay yours.** They come to you on their day. Bento can't tick or drop them. When you do one,
  it hears about it at once.
- **It changes the plan as it learns**, by adding steps or dropping one of its own. What changed is listed.
- **One finish and one number.** Change the target, the date or the number on either page and the other
  follows. Pause, carry on, reached and let go do too.
- **What waits for you is here as well**: read it, say yes or no, or answer, without leaving the goal.

![A goal with Bento at work on it: how it stands, an invitation waiting for a yes, and the loop with the part it's at](screenshots/goal-working.png)

![The same goal's plan on a phone: three steps done, the one Bento is on lit, and the one for you today](screenshots/goal-plan-phone.png)

A mission that was already working on the same thing isn't tied by itself. The goal's page offers it: **Tie
them together**. One goal has one mission at a time. When a mission ends, the goal goes back to being looked
after once a week.

## It looks after the goal

Bento looks at each goal once a week by itself, and sooner when something calls for it: two steps
slipped, a checkpoint wasn't reached, you answered a question, or you moved the finish. It adds
the next stretch, moves what no longer fits, and asks at most one question. When the plan is right
it changes nothing. What it did is under **What changed**, and what it says is in the goal's chat.

It never changes the goal, its finish or its date: those are yours. **Edit** changes them, and sets
how often Bento looks (every week, every day, or never on its own). **Look now** asks for a look.

There are no streaks and no points. A missed step is a reason to change the plan.

## What it has

A goal's page lists what is being built for it: its projects, and the apps, missions and schedules
made in its chat or in theirs. Tap one to open it. **Start a project for it** opens the project steps
with this goal chosen, and **Link a project you have** ties an existing one to it.

![A goal's page with its project, app and morning check](screenshots/goal-together.png)

![The same goal on a phone, with what was made for it](screenshots/goal-together-phone.png)

## A goal with a number

Say *I have two customers and want ten* and the goal counts: the page shows how far along it is, and
you record the number there or tell Bento in Chat.

![A counted goal, 2 of 10 customers, worked on by a company](screenshots/goals-counted-desk.png)

## Add, change, pause, finish

- Add a step on the goal's page, or tell Bento to. Tap any step to change its words or its day.
- **Edit → Pause it** stops everything about it until you carry on.
- **Reached** and **Let it go** keep the goal in the list, finished.
- **Delete** removes the goal, its plan and its history. Its chat stays in Chat.

You can keep up to 40 goals.

## From a terminal

`bento goals` works with the server down (only `plan` needs a brain):

```
bento goals                              your goals and what's next
bento goals plan "I want to run a half marathon in March"
bento goals add Learn to swim --day 2027-06-01 --step "Book a lesson@2027-01-10"
bento goals today
bento goals done marathon                today's step, done
bento goals move marathon --day tomorrow
bento goals answer marathon "No injuries"
bento goals progress customers 4
bento goals show marathon                the whole plan, and what is being built for it
bento goals start class                  let Bento work on it by itself, from its plan
bento goals tie class                    tie the mission already working on it
```

## Good to know

- Goals are yours: each account has its own.
- Only you and your own lead agent can keep or change a goal. An app, a mission, a specialist or a
  linked team can't.
- Bento's own steps cost what any turn costs on your brain. Each one, and each look at a plan, is in
  **Missions → History**.
- If one of Bento's steps doesn't work, it tries once more the next day, then tells you in the Brief.
