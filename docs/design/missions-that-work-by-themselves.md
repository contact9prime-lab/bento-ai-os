# Missions that work by themselves, and the new Stage

The agreed design. All four decisions are answered. Part A comes first, then Part B, each in its own
pull requests. The first three sections are the ones to read: what you can use after each one, what
I need you to decide, and what I can't promise.

## What you can use after each pull request

| PR | What you can do when it lands |
|---|---|
| **A1. It keeps going** | Bento offers it in chat and when a company is set up. Give a mission any goal. It proposes how to measure it, asks for the limits it needs, prepares, picks a step, does it, sleeps and wakes by itself. Every send, spend or trade asks you. It survives a restart. The page has its first view and the timeline, on desktop, phone and terminal. |
| **A2. You can steer it** | Watch it live, read and correct its beliefs, write to it during a run, change or skip the next step, redirect it, confirm what it understood, and go back to an earlier approach. |
| **A3. It can act within limits** | Allow a mission to post, spend or trade without asking each time, up to amounts code enforces. Changes in data, messages and finished jobs wake it early. It tries things on paper first. |
| **A3b. It is clear before it starts** | Say a big goal in one line. Bento asks what only you can say, studies, has your agents argue over ways, and shows one brief: how, who, with what, what it keeps. New people and tools come with your yes to it. |
| **A4. It learns** | Reviews at three speeds. Guesses become lessons only when tested, by counting or with Train. Every learning is in the company's memory, yours and the knowledge graph. Bento starts to have hunches, and keeps score of them. |
| **A5. It rethinks** | Brainstorms with several agents, which you can start, join and decide. |
| **A6. The proof** | A report of four very different goals run over sped-up weeks, with every fix it led to. |
| **B1. One mission in the new Stage** | A live mission as a 3D object at full quality, with Light, Full and Cinematic. **I stop here for your approval.** |
| **B2. Take it apart** | Blueprints and models in the new Stage: peel, explode, slice, see through, fly in. The Town, Office and World use the same three levels. |
| **B3. Ask it questions** | Linked charts, maps and tables, side-by-side versions, scrubbing through time and "what if". |
| **B4. Live and spoken** | Companies, apps, devices and markets move as they change. You steer the view by voice or text. |
| **B5. Better materials** | More free models, surfaces and lighting with their credit, and your own 3D service if you connect one. |
| **B6. It grows** | One living scene per mission, company or project that you can scrub back, lock or undo, and looks shared through the Registry. |
| **B7. The proof** | A machine, a business and a dataset, before and after, at both sizes, with measured frame rates. |

**Where it stands:** A1, A2, A3 and A3b are built. A2 also brought the studying forward: a mission reads what Bento has,
looks up what it must know and writes it down before its first step, at any hour.

A mission is worth using from A1. It judges each step from the start, and stays careful until A3 and A4.

## Four decisions that were yours

**1. May your yes for a mission still count after it has read something from outside?** *Answered: yes, for that exact kind and amount.*
Today, once an agent reads a web page, a mail or a connected service, every risky step after it is
held for you, whatever you allowed. That protects you from instructions hidden in a page. It also
means a mission that reads a price and then trades would ask every single time, so the permission in
your brief would do nothing.
*I suggest a narrow yes.* You allow one named action, on one account or destination, for one mission,
within its limits. The amounts, account and recipients are checked by code. Everything else still
asks. As built it needed no new rule in the PDP for this: the step is kept as one that waits for you, your
yes in advance answers it, and it goes through the whole gate like any other. The one rule that was added lets
a mission save notes in its own folder after reading a page.

**2. What if Bento can't read what a step costs?** *Answered: it always asks first.*
Every service names its amounts differently. *I suggest:* you confirm once which field is the amount
and which reading shows your balance or loss. Until that is set, each of those steps asks you.

**3. What does "learn nothing from random data" mean as a test?** *Answered: use Train as well.*
Learning has two ways, and the mission picks the one that fits or you ask for one. The simple way is counted
cases. When a mission has many examples of one narrow judgement, it can ask Train for a small model of its own.
Both pass the same bar, because chance can look like a pattern to either: over 1,000 simulated missions on random
data, at most 1 in 100 keeps even one false lesson.

**4. Where does it live?** *Answered: Missions, and Bento is the one that brings it up.*
It is an ordinary mission with a goal, so your companies, permissions
and history work as they do now. The Goals app stays for goals where you do the steps, with a new
button, **Let Bento work on this**, that hands one over. Section 12 says how Bento leads you there.

## Three things I can't promise

- **A loss limit is a stop, and prices can jump past it.** Bento checks before each step and while it
  watches. If a price jumps, or the computer is off, the loss can pass the limit. Where the service
  offers its own stop order, the mission places that first.
- **I have no strong graphics card here.** I can build and check Full and Cinematic, but their speed has
  to be measured on your computers. B1 has a **Time this device** button that saves the numbers.
- **"A stranger understands it in a minute" needs strangers.** I'll write the short script and the
  questions. You find three to five people.

---

# Part A: the mission

![The mission page on a desktop](../img/mission-page-sketch-desk.png)

![The same page on a phone](../img/mission-page-sketch-phone.png)

## How it fits what exists

The mission is one ordinary mission. A new module keeps its goal, plan, steps, beliefs and next wake-up
in your account's own database. The thinking is a closed question to your AI with no tools, answered
in fields that code checks. The doing is a normal mission run through the company's agents and the PDP.
So the part that decides can't touch anything, and the part that acts can't change the plan or limits.

## 1. Goal and limits

- You say it in your own words. It fills in what to reach, how to measure it, where you start, and an end
  date or active hours if there are any. A vague goal gets a proposed measure, which you confirm.
- A measure is a number it can read (a connected service, an app, a device, a file) or a question it asks
  you. If an AI has to judge it, it is marked as an estimate.
- It asks only for limits the goal can hit: money or credits, the most it may lose, posts and messages,
  hours, and AI use a day. Each has a suggested value. A goal with no risk gets one screen.
- Code checks limits before a step runs, including steps handed to other agents. That check can only stop
  or ask. The mission can suggest a new limit, and only you can set it.
- A kind of risk that wasn't there at the start stops that step and asks.
- AI use is counted as it is reported. An agent like Claude Code reports at the end of a call, so each call
  also gets its own ceiling, and a day can run over by at most one call.

## 2. Preparation

- It reads memory, the knowledge graph, results of earlier missions, connected services and the web.
- It writes a working plan as beliefs. Each has how sure it is, its evidence, and what would prove it wrong.
- It lists what is missing, such as an account or a tool, and asks through the connect and sign-in steps
  you already have. Work that doesn't need it goes ahead.

## 3. What's next

- It proposes two to five steps, always including waiting. Each is scored on value to the goal, evidence,
  cost and risk. It picks one and writes the reason.
- Dropped options stay in the timeline with their reason. "Not enough evidence yet" is a full entry.

## 4. Act

- Before a step it saves what it expects as a range, and when the result can be judged. That record is
  locked, so it can't be rewritten after the result is known.
- A step that needs your yes is saved as the exact action. Your yes runs that action once. If it waited too
  long, or the price or facts moved, it checks again before asking.
- While one step waits for you, it carries on with others that don't depend on it.
- Where a service has a test mode, or the result can be simulated, it goes on paper or small first. Paper
  results are labelled and never mixed with real ones.
- Sending mail still asks every time, as it does everywhere in Bento.

## 5. Sleep

- After each step it sets its own wake-up and says why.
- Watchers are plain code and use no AI: a number crossing a line, a message, a finished job, a changed file
  or page, a device, or a limit coming close. It chooses from this list.
- Suggested caps: 5 minutes between looks and 24 looks a day. You can change both.

## 6. Evaluation

| When | What it does | What it may change |
|---|---|---|
| After a step | Expected against actual. Then, separately, was the decision good on what was known then? | The next step |
| End of a day or session | Scores and records | Nothing |
| Over a longer period | Asks whether the approach is working | Proposes one change |

- A good decision with a bad result stays a good decision, and a lucky one is marked lucky.
- Code keeps score of how often "80% sure" was right, and shows it.
- Every review answers three questions: is this working, does it need more time, am I rushing?

## 7. Learning without overfitting

- A lesson starts as a guess. Only cases that came after it was written count, so it is always tested on data
  it wasn't learned from.
- How many cases it needs is fixed at the start, 30 by default, spread over different days or conditions. The
  result is read once, against a simple baseline. The more guesses a mission tries, the stricter the test.
- One change at a time runs beside the current approach. Code decides which cases get which.
- Until then it says "too early to tell, 12 of 30 cases". A slow goal may never reach 30. It can still act on a
  guess, and calls it one.
- Lessons keep their cases, are tested again as new ones arrive, and expire when they stop holding.
- **With Train:** a mission's judged cases become a dataset, and Train makes a small model for one narrow judgement,
  such as "will this title do well". The cases it is checked on are never the ones it learned from, and it has to
  beat a simple baseline. It answers as one more opinion, with its score beside it. It never acts.
- Training needs Train installed and enough cases, and it uses the computer for a while, so the mission asks first.
- **Every learning is shared, with its label.** It is written to the company's memory, to yours when it is about you
  or holds beyond the company, and joined in the knowledge graph to the goal, the mission, the step and the evidence
  behind it. A guess says "guess, 12 of 30 cases" wherever it is read, so no other agent takes it for a fact. When a
  lesson expires, it is marked everywhere it went.

## 8. Brainstorm

- It starts when there is nothing to go on, results stay below the expected range, good steps run out, or a bad
  loss calls for it. You can start one too.
- The agents write their ideas separately before they see each other's, which keeps them different. It ends with
  one idea to test and what would prove it wrong.
- Pausing, rethinking or carrying on that day is its own call, up to your hard limit. At the limit it can only
  brainstorm and report.
- Suggested gap between brainstorms: 24 hours. One you start is always allowed.

## 9. Stuck, stopped or switched off

- State is saved before and after every step.
- An action that leaves the computer is marked started before it goes and done after. If the power fails in
  between, it looks up whether it happened. If it can't tell, it asks you. It never tries again blindly.
- On return it lists what changed, does the due step only if it still makes sense, and evaluates.
- The gap is marked on the timeline and left out of the scores.

## 10. The page

**First view:** the sentence, what is waiting for you, progress against the expected range, and Just did, Doing
now and Next, with "since you last looked". The sketch fits 1440x900 and a phone without scrolling.

**Live:** who is doing what, with which tool, what came back, and while it sleeps, when it wakes and what
could wake it.

**What it did:** plain sentences that open to why, expected, happened and learned. Filters for decisions,
results, lessons, brainstorms and your changes.

**What it believes:** cards you can mark right or wrong, edit or add to. Your correction outweighs its own
evidence. If results later disagree with you, it tells you and keeps following you.

**Steering**

- Write at any time. It reads your message at its next step, on any AI.
- Redirect, change or skip the next step, pause, wake, change limits, end, or return to an earlier approach.
- In a brainstorm: add ideas, rule some out, and choose the one to test.

**Confirming:** after a redirect it shows what it understood, what stops, what starts, what comes next, and the
effect on cost and limits. Nothing new starts until you confirm. In normal running it confirms only when it
changes direction, or as often as you choose. Results are judged against the plan that was in force.

**Easy to read**

- Facts, estimates and guesses each look different, with a word as well as a colour. Every number has its source
  and age.
- It messages you only when it needs you or something important changed.
- It works out whether the goal is still reachable at the current pace, and says so when it isn't.
- The terminal has all of it: `bento mission show`, `say`, `pause`, `wake`, `limits`, `confirm`.

## 11. Proof

| Goal | What it tests |
|---|---|
| Trading on paper during market hours | A time window, a loss limit, fast feedback |
| A new video channel from zero | Starting with nothing, credits, posting |
| More sign-ups for a small business | Slow results, few cases |
| Sorting and describing a photo library | No risk, almost no questions |

- The loop runs on a clock that can be sped up, so weeks take minutes. Each PR adds its cases, with a restart in the
  middle and a limit being hit.
- The random-data test from decision 3 runs on every pull request.
- The sped-up runs use a scripted AI. Each goal also gets a shorter run with a real one, and the report says which
  is which. No real money, posts or messages are used.

## 12. Intuition that grows

The point is that you don't have to think of a mission. Bento notices, suggests, and gets better at both.

- **In chat:** when what you say sounds like something to reach, your agent says in one line that it can work on it
  by itself, with the measure and first step it would take. One tap opens it filled in. Nothing starts by itself.
- **When a company is set up:** its objective becomes the first mission offered, already measured and limited, with
  the departments that would do it. A company with an objective and nothing working on it is suggested later, once.
- **From an existing goal or project:** the same offer, when Bento could do most of the steps.
- **Hunches (A4):** Bento compares what it learned across missions and says so: "This looks like the spring launch,
  where asking past customers worked first." It shows what the hunch rests on, and you can say no.
- **A record of its own judgement (A4):** how often its hunches and its "80% sure" were right, what it is good at, what
  it keeps getting wrong, and what it changed because of it. It reads this before it suggests or decides, so its
  judgement grows from real results. You can read it, correct it and reset it under How I'm doing.
- What it may do never comes from this record. Ethics, limits and permissions stay in code, however sure it gets.

---

# Part B: the Stage

## How it fits what exists

The Stage already draws models, blueprints, charts and maps, and takes blueprints apart four levels deep. The facts
and the closed list of what an agent may place stay. What changes is the engine that draws them: one new engine for
every kind of scene, loaded only when a Stage opens, so nothing else in Bento gets slower to open.

## 1. The look (B1)

Deep space, soft light, glow, reflections and fine lines. The subject assembles itself from its parts, and a tap
skips that. Our own shapes, colours and names throughout.

## 2. X-ray and blueprint (B2)

- Every part belongs to a layer: shell, structure, systems or flows. Peel them, explode it, slice it with a moving
  plane, or make everything but one part see-through.
- Touch a part and fly in. The trail shows where you are and takes you back. Where the facts end it says so and
  offers to look deeper.

## 3. Facts on the object (B1)

- A label sits on its part with the value, limit, trend, source, age and how sure it is.
- Measured is solid, estimated is dashed, guessed is dotted, and each says its word. Unknown says unknown.
- Labels never overlap. What doesn't fit moves to a list beside the object.

## 4. BI (B3)

- Charts, maps and tables stand in the same space on the same data. Selecting in one filters the others.
- Two versions or dates side by side, and a slider through time.
- "What if" recalculates with real formulas and keeps the assumption on screen. Results are marked as estimates.

## 5. Live and spoken (B1, B4)

- Scenes are tied to the real records, and move when those change. What needs attention lights up first.
- "Open the engine" and "show what's failing" are understood by plain code at once. "Compare with last month", and
  anything harder, goes to your AI, which moves the view and explains.
- A mission has the goal in the middle with its beliefs, steps, results and lessons around it. Any decision opens to
  what it knew, what it dropped, what it expected and what happened. This is the subject of B1.

## 6. The best look for each machine (B1, B2)

| Level | For | What it adds |
|---|---|---|
| Light | No graphics card, a small machine | Clean flat drawing, every fact, no constant motion |
| Full | An ordinary laptop or phone | Light, shadow, glow, smooth movement |
| Cinematic | A strong graphics card | Reflections, depth of field, fine particles, sharper everything |

- It times a short scene on the device you are looking at, then picks. A capable card is offered Cinematic once, with
  both looks shown and a line about power. The answer is kept per device and is in Settings.
- It steps down when frames slow, and says so. A browser can't read temperature, and Safari and Firefox don't share
  the battery, so there it goes by how frames slow down.

## 7. Where the 3D comes from (B5)

1. Drawn by code.
2. Free models, surfaces and lighting. Poly Haven is there today. Each new library is added only after I check its
   licence. Credit is kept and shown.
3. A paid service you connected. It shows the price and asks before each spend.

## 8. It evolves (B6)

- One living scene per mission, company or project, saved as it changes, so you can scrub back and watch it grow.
- Good models and scenes are kept and reused. When the machine is idle it improves what you view most, the weakest
  first, within caps on downloads, disk space and AI use.
- Your taste is learned from what you keep, undo and lock. Openings vary, and don't repeat twice in a row.
- A new version replaces the old only if every fact is still there and correct, labels are at least as readable, and
  it runs as smoothly. Code measures all three. You can undo any change or lock a scene.
- A look is settings and materials, never code, so sharing one through the Registry can't run anything. The Registry
  website needs a small change for this, in its own pull request.

## 9. Proof (B1, B7)

B1 is one live mission at full quality, on a desktop and a phone, for your approval. After that a machine, a business
and a dataset, each at 1440x900 and on a phone, with before and after pictures and frame rates from real devices.
