# Your company: departments of agents

Say what your business does and Bento sets it up as a company: departments like Admin,
HR, Finance, Supply, Sales, Tech and Marketing, each with a head and two or three staff.
Every person has a job title and a persona written for your business. They sit in their
department's room in the Office, and each department can be given work. When a
department finishes a task, its head signs it off, then each boss above it, up to your
agent. Then an independent auditor checks it before the answer reaches you.

Give the company an **objective** and the draft also has the work it needs: missions that
repeat (some on a schedule) and tasks to start now, each given to a department. You can
keep **several companies**, each with its own office, people, objective and work. A
services firm and a factory can live side by side without seeing each other.

## Set it up

**In the Office:** press **▦ Company**, write a sentence about the business, say what it
should achieve under **Objective** if you like, and press **Draft my company**. You can also tick the departments you want. With none ticked, your
AI picks the ones your business needs. The setup wizard's crew step has a **Set up a
whole company** button that opens the same panel.

The draft shows everything before anything is made: every department, what it does for
your business, every person with their title, their persona and the tools they would
have. Untick a person or a whole department, or open a persona and change it. The button
counts what will be made, and the count changes as you untick.

![The drafted company: each department with its head and staff, a persona open for editing](screenshots/company-draft.png)

**In a terminal:**

```
bento company setup "a dental scheduling startup, fifteen people, selling to clinic chains"
bento company setup "..." --departments admin,finance,sales    # exactly these
bento company setup "..." --objective "win ten clinic clients this quarter"
bento company setup "..." --words      # skip the AI, use the catalogue as it is
bento company templates                # the departments to choose from
```

It shows the same plan and asks before making anything (`--yes` skips the question).

With no AI set up, the catalogue fills the plan in as it is, with your company's name
and description in every persona. The panel says when that happened.

## Start from what you want

You don't have to know which part of Bento to reach for. Say what you want to do, in a sentence:

```
bento intent "I'm a freelance marketer and I want more clients"
```

Bento picks the ready setup that fits, asks at most three short questions, and shows one plan:

- **the goal**, when it counts as done, and its first steps, each marked as yours or Bento's,
- **the company**: its departments and people,
- **the regular work**, each piece switched off until you switch it on,
- **the services** this kind of work usually runs on, and whether each is set up here,
- **what can be built later**, such as a project for each client or a small app,
- **the rules** everybody in that company works by.

Say yes and it is made as a new company, with the goal in Goals. The company you had is kept as
it is.

In setup, the first question does the same. Type your sentence under "What do you want to get
done?". When a ready setup fits, Bento says so under the box, and Start shows its questions and
the plan before anything is made. An answer your sentence already gave is chosen for you.

![Setup's first question: the questions and the plan for a freelance marketer](screenshots/intent-onboard-card.png)

![bento intent in a terminal: the plan for a freelance marketer, then set up](screenshots/intent-terminal.png)

A yes sets things up. It permits nothing: no mission is switched on, no service is connected,
nothing is posted, sent or spent, and every permission is still asked where it is used.

The first step of each goal is yours, because Bento needs something to go on. For the marketer it
is "Tell Bento about your first client". Once you have, Bento's own steps start.

```
bento intent list                                  # the ready setups
bento intent "I run a shop" --template ecommerce   # name the setup yourself
bento intent "I run ads for clients" --answer first=clients --yes
bento intent show                                  # what this company was set up for
```

If your words fit no ready setup, Bento says so and makes nothing. Building a setup from your
words, and the same plan in the setup screens, are the next steps.

### When no ready setup fits

The ready setups cover a few kinds of work. For anything else Bento's AI works the setup out. It reads your
sentence and what this computer has (the services that are connected, the accounts you've signed in to), says
back what it understood, and asks what it still needs to check: up to three questions, each with a suggested
answer you can keep or change. Then it drafts the whole setup and shows you the same card: the company and its
people, the goal and its first steps, the missions, the apps, and the services the work runs on.

The AI only proposes. Bento reads each part of the draft before it reaches the card, and anything it had to
drop is named there. Your yes makes what the card showed. Missions start switched off, no service is connected
by it, and each permission is still asked where it's used. Ask me again drafts it once more.

Every card also asks what Bento should make first: a website for the company, and each app. A tick sends the
request to Bento in Chat after your yes, in your name.


## Start from an industry

If your business is one of these, you don't have to describe it. Bento has a ready company for
each, with the departments that trade has, people whose personas fit it, the missions it runs
every day or week, and an office that looks the part:

| Industry | Departments | What it does for you |
|---|---|---|
| Healthcare practice | Front desk, Patient care, Billing, Marketing | Tomorrow's diary, follow-ups due, unpaid bills and rejected claims, replies to reviews |
| SaaS company | Product, Engineering, Customer success, Growth | Feedback to roadmap, code health, a support digest, a churn watch, launch notes |
| E-commerce store | Catalogue, Customer care, Supply, Growth | Customer questions, a stock watch, a price check, the week's campaign |
| D2C brand | Brand, Growth, Operations, Customer experience, Finance | Yesterday's sales and ads, stock and reorders, customer messages, reviews and returns, unit economics, creators to work with |
| Restaurant or café | Kitchen, Front of house, Marketing, Finance | The order list, tomorrow's covers, posts for the specials, the week's numbers, review replies |
| Real estate agency | Listings, Leads, Deals | New matches for buyers and tenants, viewing feedback, deal deadlines, price reviews |
| Agency or consultancy | Delivery, New business, Finance | Client status notes, the pipeline, invoices and margins |
| Freelance marketer | Campaigns, New business, Money | The Monday plan, the morning ads check, Friday reports, the pipeline, who is waiting on a reply, invoices and hours |
| Small manufacturer | Production, Quality, Supply, Sales | The production plan, defect review, material cover, order promises, machines due for service |

Open **Settings → Companies → New company**, the Office's **▦ Company** panel, or setup's
company step, and pick one. You see exactly what it will make under the name you give it:
what each mission does and when, every person with their face and title, the office, and a
few things to ask it. **Add** makes it as a new company and opens it. The company you had is
kept as it is.

![The industries to start from, in Settings → Companies](screenshots/industries-gallery-desk.png)

![A D2C brand opened: what each mission does, then who is in it](screenshots/industries-pack-desk.png)

Everything arrives switched off, the same as a company you draft yourself: desks and missions
hold no permissions until you switch them on in Missions, and who may ask whom is left to you.
A person whose name is already used here gets the company's name on theirs.

![Added, on a phone: what was made and three things to try asking](screenshots/industries-added-phone.png)

![The D2C brand's Office: Brand, Growth, Operations, Customer experience and Finance around the Brain](screenshots/industries-office-desk.png)

**Ask your agent:** "set me up as a restaurant" works too. Your agent offers to start the
company from the pack, and you say yes on a card before anything is made.

**In a terminal:**

```
bento company industries                          # the list
bento company industry healthcare                 # what it makes, then asks
bento company industry healthcare "Maple Street Clinic" --yes
```

![bento company industries and industry healthcare in a terminal](screenshots/industries-terminal.png)

Each pack is shared under the MIT licence, like Bento's own apps. You can change anything
afterwards: rename people, edit personas, add departments, or draft more work from an
objective.

## The objective, and the work it calls for

An objective is your own words for what the company is for: "sign ten new clinic clients
this quarter", "cut defects in half by June". With one, the draft has a section **For the
objective** under the departments:

- **Missions** are work that repeats: "Find five clinics a day that fit, and draft the
  first email for each". Most have a schedule (every day at 08:30, every Friday at 16:00);
  a few are started by hand.
- **Tasks to start** are one piece of work each: "List twenty clinics in Pune that should
  be talking to us".

Each belongs to one department, and you can untick any of them. The button counts what
will be made.

![The drafted work for the objective: missions with their schedules, and tasks to start](screenshots/company-objective.png)

What saving makes:

- **Each mission is a mission in Missions**, with its department's people as its team
  and the objective in its brief. It starts **switched off**, like a desk: the schedule is
  there but nothing runs until you switch the mission on, which is when it gets its
  permissions. A mission with the same name that is already here is kept as it is.
- **Each task waits on the task board** as **to do**, with **Start it** and **Not now**.
  Start it runs the department's desk with that task, like any task you type.

A mission is its department's work, so its runs show on the department's card and the
task board, and every finished run goes up the same sign-off chain and past the same
auditor as the desk's.

![The company with its objective, and the tasks waiting to be started](screenshots/company-todo.png)

Your agent is told the objective, so it can keep it in mind when you ask it for
something.

**Already have the departments?** Press **Plan the work** (or **Set an objective**) at the
top of ▦ Company. It drafts missions and tasks for the departments you have, shows them,
and makes what you keep ticked.

```
bento company objective "win ten clinic clients this quarter"   # draft, show, ask, make
bento company todo                                              # the tasks waiting
bento company start 3fa2b1c9                                    # start one (server running)
```

With no AI set up, each department gets the standing mission the catalogue has for it,
pointed at your objective, and its usual first task. The catalogue includes **Production**,
**Quality** and **Delivery** for makers and services firms.

## Your companies in one place

Open **Companies & spaces** (the Spaces app) to see every company you keep, one at a time, with a tab for each. A
company opens as a box with its departments in it and its people sitting there. Under it you give it
work, see what is in hand, and find each department with its people. Tap a person to edit them. **How it
runs** leads to its goal and principles, folders, desktop and office, and to sharing it on the Bento
Registry. **New company** starts one, and **Get one from the Registry** opens the registry's companies.
Agents who work for no company are listed under it, and plain spaces are listed last.

![Companies and spaces: Humanity Commons in its own colours, with its Research, Ethics and Policy departments and the people in each](screenshots/companies-home.png)

<img src="screenshots/companies-home-phone.png" alt="The same company card on a 390px phone, departments one under another" width="300">

### Add people, or move them

**People** on a department, or **Add someone** at the top, opens the people in it and everyone who could join: agents in no
company, people in other departments, and people in your other companies. **Add** seats somebody
there. **Move here** takes somebody out of another company, after a yes that names the company
they leave. **Take out** leaves them your agent, in no company. A new department is the last
choice in the Department list. It works for a company you aren't in, without opening it.

- The department's desk takes a new person on, so the desk hands them work from then on. Before,
  somebody dragged into a room afterwards sat there and was never given any.
- People belong to one company. The auditor sits in none.
- The last person on a desk stays on its roster until somebody else joins, and that is said.

From a terminal: `bento company add AGENT DEPARTMENT [--company NAME] [--title "…"] [--move]` and
`bento company leave AGENT [--company NAME]`.

![The people dialog for a department: who is in Sales with Take out, and everyone who could join with Add](screenshots/company-people-desk.png)

<img src="screenshots/company-people-phone.png" alt="The same people dialog on a 390px phone, with the department picker and 44px buttons" width="300">

### Its principles

A company can have principles: how its work is done, one a line. "Original songs only, never
copy a real artist." "Say where every number came from." Write them in Settings → Companies →
About, under the goal.

- Every agent working for the company hears them right after its own soul: your agent (on any
  brain, Claude Code and Codex included), each mission's orchestrator and the people in its
  departments. The soul says who an agent is; the principles say how this company works. Where
  the two pull different ways on the company's work, the principles win.
- The bosses who sign work off and the independent auditor judge it against them too. Work
  that breaks one is sent back with the principle named, and the auditor lists it as a finding.
- They never give anyone more permissions, and what you say in a chat comes first.
- Only you set them. No agent can, and each change is a row in the ledger.
- Up to 12 lines. They park and come back with the company.

From a terminal: `bento company edit NAME --principles "one; two; three"` (`""` clears them).

![Settings → Companies: the Principles box under the goal, with three principles](screenshots/company-principles-desk.png)

<img src="screenshots/company-principles-phone.png" alt="The Principles box on a 390px phone" width="300">

### A scene and a theme of its own

Each company keeps its desktop: the scene on each of your desktops, and the theme. Change company and the desktop
changes with it, back to how you left it there.

**What you see.** The desktop you're on shrinks into one compartment of a bento box in the other company's colours,
beside the people who run it. It turns into that company's desktop there and grows back until it fills the screen.
It takes about three seconds. Click, or press Esc, to skip to the end.

![The box over the desktop: Clay Room's Office scene in the big compartment with its name over it, the two people who run it, two departments and six people, and a bar that says Opening Clay Room](screenshots/company-box-desk.png)

![The chat changed it: the Town in the big compartment under the name Paper & Co, and a bar that says Loading Paper & Co](screenshots/company-box-chat-desk.png)

- **When the chat changes it**, the box says **Loading Clay Room…**. It says "from Telegram" or "from WhatsApp" when
  a phone did. Bento still asks you first, on a card.
- **The first time** you open a company, it gets a scene and a theme that none of your others has. The one you were in
  keeps yours. **Keep the one I had** in the pop-up goes back to your own look.
- **What you change stays with the company that's open**: a scene picked on desktop 2 is that company's desktop 2.
- **One scene for all its desktops:** press the scene button beside the desktop numbers and tick **Keep this scene
  for** the company, or choose one in Settings → Companies → Its desktop. **Whatever the desktop shows** hands it back.
- **Missions, Goals and Projects show the open company's**, and what belongs to no company. **All companies** shows the
  rest. A page about another company goes back to its list, and a company with something waiting for you is named there.
  ![Missions on Clay Room: only its Production and Sales, with a switch for All companies](screenshots/company-missions-follow-desk.png)
- **With one company** nothing changes: what you pick is yours, as before.
- Your windows stay open, and a wallpaper you made or chose stays on every company's desktop.
- With reduced motion on, nothing travels: the box fades in and out. On a phone it shows the name and the people.
- The picture of a desktop you left is kept in that browser only. It shows the scene, never your windows.
- **Which World.** A company on the World scene can name the world it opens: one you built, or a
  scene you got from the [registry](registry.md#scenes). Settings → Companies → Its desktop shows a
  World row once the scene is World, and **Keep this scene** keeps the world showing at that moment.
  Two companies on the World scene each open their own.
- A phone's layout and a small machine's own screen still draw only what they can.

From a terminal: `bento company look` lists them, and
`bento company look scene Mind theme nova --company NAME` sets them (`scene desktop` for none).
`bento company look scene world world night-bakery` is the World scene on that world.

![Settings, Companies, Its desktop for Brightdesk: Scene is World and World is Snow Lanterns](screenshots/scene-company-desktop-desk.png)

![The desktop's menu with Mind picked and Keep this scene for Brightdesk ticked, over the Mind scene](screenshots/company-scene-menu-desk.png)

![Settings, Companies, Its desktop: a Scene and a Theme for the company Forgeline](screenshots/company-desktop-settings-desk.png)

![The other company open: the desktop is now the Office scene in the dark Nova theme, with Forgeline's departments at their desks](screenshots/company-forgeline-desk.png)

Settings → Companies opens on the same card. Each agent's model is chosen on its card in
Settings → Agents → Your agents, the same choice Agents → Models gives.

![An agent's card in Settings, with a Brain picker set to Claude Code beside its executor and permissions](screenshots/agent-card-brain.png)

## Several companies

A person can keep up to eight companies. Each one is a whole setup of its own: its office
(rooms, look and name), its departments and people, its objective, its missions and tasks,
and its own **space**, so its chats, memories and runs stay with it.

**Start one:** ▦ Company → **＋ New company**. Give it a name, a line about what it does and
its objective. It opens straight away in an empty office of its own, and the setup sheet
follows with your words filled in. The company you were in is kept exactly as it was.

![A new company: a name, what it does, and what it should achieve](screenshots/company-new.png)

**Switch:** the **Company** list at the top of the panel. The office, the cards, the task
board and the space chip in the menu bar all change to that company. Only the screen you
switched on moves: a phone on Telegram stays in the space it was in.

![Forgeline, a machine shop: its own rooms, people and look](screenshots/company-forgeline.png)

![Back in Brightdesk, the consultancy: a different office altogether](screenshots/company-brightdesk.png)

How they stay apart:

- **People belong to one company.** If a draft would use a name that already works in
  another of your companies, this company gets its own person with the company's name on
  it (`sales-lead-forgeline`). Your other company's people are not on this office's floor.
- **Desks and missions are named for their company** once you have more than one
  (`forgeline-sales-desk`), so two companies can each have a Sales desk.
- **Each company's work is checked by its own bosses.** A scheduled mission of a company
  you are not in still runs, and its sign-off chain and auditor are that company's.
- The first company gets its own space when you start the second, and its desks and
  missions move into it. Chats and memories made before that stay where they were,
  visible from every company.

**Manage them in Settings → Companies.** One picker at the top says what the page is about: the
**Default company** (every agent, and everything outside a company) or one of yours, the open one
marked. **＋ New company** starts another. For a company the sections are **About** (its name, what
it does, its goal and its principles, with **Open it** and **Remove…**), **Desktop** (its scene and theme),
**Working together** (who may ask whom in it), **Your ways** (how you want a kind of work done),
**Departments** (who works where, with a door to the Office to design them), **Folders** and
**Brief** (leave it out of the Brief you are sent, or switch the Brief off). For the Default company
they are About (your companies, each with **Settings**), Working together with the limits, and
Brief.

![Settings → Companies: the picker, then the open company as a box with its departments and the people in them](screenshots/settings-companies.png)

![A parked company's folders, set from Settings](screenshots/settings-companies-folders.png)

![Settings → Companies on a phone](screenshots/settings-companies-phone.png)

**Remove one** you are not in with `bento company drop NAME`. Its desks and missions are
switched off, since nothing would sign their work off any more. Its agents, missions and
space are kept.

```
bento company companies                       # your companies, the open one first
bento company new Forgeline --about "a machine shop" --objective "cut defects in half"
bento company open Brightdesk
bento company drop Forgeline
bento company edit Forgeline --about "a CNC machine shop" --objective "ship in two days"
bento company edit Forgeline --rename "Forgeline Works"
```

## What it makes

Nothing new. A company is things this OS already has:

- **Agents.** Each person is an ordinary specialist, in
  Settings → Agents, and editable there like any other. An agent that already exists
  with the same name joins its department as it is. Nothing about it is rewritten.
- **Departments.** They are the Office's rooms. A department's head wears a ★ on the
  desk, and its people wear the department's colour.
- **A desk for each department.** This is a mission (a flow) whose team is that
  department. It starts **switched off**, so it holds no permissions. You can still give
  a department work: any step that needs permission asks you first. Switch the desk on in
  Missions when you trust it with its tools.
- **Who may ask whom**, if you leave that ticked. People in a department can ask each
  other, and the heads can ask each other. These are ordinary rows in Permissions and you
  can remove any of them. Swarm mode opens everything anyway.

Mail and calendar tools are given only when those accounts are set up in Settings →
Accounts. Otherwise the plan says who would read them once they are.

A drafted department can only have tools from a short list: reading files, memory, the
Brief, reports, the web, reading mail and calendar, reading code and running tests, and
images. It can't get a shell, a way to send mail or messages, a git push, or anything that
changes the machine. You can add those to an agent later in the agent editor, one by one.

## Give a department work

Tap a department's card in the Office, or pick it in the ▦ Company panel, write the task
and press **Send**. The head plans it and hands the pieces to the staff, and you watch it
happen in the Office: papers fly to desks and people walk over to ask each other.

```
bento company task Finance "summarise what we spend each month from the files in my workspace"
```

**From any chat, with @.** Write `@Sales find ten clinics in Pune` in Chat, the prompt bar,
an app's agent panel, Telegram or WhatsApp. The department gets it as a task: its head
leads, the bosses above sign it off, the auditor checks it, and the answer comes back in
the same chat under the department's name and its head's face. Typing `@` suggests your
agents and your departments. A name with spaces works as typed (`@Customer Care`,
`@customer-care`). An agent's own name is checked first, so `@nora` is still Nora.

![@ suggests agents and departments](screenshots/company-at-suggest.png)

![A department's answer in Chat](screenshots/company-at-answer.png)

**While a department works, its card says who is doing what.** The `department_task` card in
the chat lists each hand-over and each step as it happens: who got which piece, which tool
they are on, who finished. It keeps doing that when you switch to another chat and come
back, and when you open the Office or Chat after the task has already started.

![A department's card listing who is doing what, in the Office's chat](screenshots/department-card-follows.png)

![The same card in Chat on a phone, opened after the task began](screenshots/department-card-follows-phone.png)

**Or just ask your agent.** Your agent is told to hand real work to the department that
fits, and has a tool for it (`department_task`). On the built-in brain and on Claude Code,
Antigravity CLI or Codex alike, asking "which products are going viral?" goes to Sales or
Marketing instead of your agent searching the web itself. Small talk and questions about
the conversation it still answers itself.

![Aria hands a question to Sales](screenshots/company-aria-hands-over.png)

Handing work to a department goes through the permission gate as starting its desk
(`agent.invoke` on the desk's flow), so a block written on the desk refuses it however it
was asked.

## How work is handed over

When you ask your agent for something, Bento first works out who on your team does that kind of
work. It reads the request against each department (its name, its job, its people's titles and
personas, their skills, what they can actually do: run code, read the web, your mail, make
pictures) and against what it learned from earlier hand-overs. Your agent is told the answer
before anything else, with the words that matched:

- **A greeting, thanks, a sum or a question about your team** is your agent's to answer.
- **Work a department or a specialist does** goes to them. When one fits clearly it is named; when
  two or three are close, your agent picks among them.
- **Something that should repeat** ("every Monday", "from now on") becomes a mission for that
  department, switched off until you enable it.
- **Asking for a tool** ("find a tool that turns PDFs into text") goes to `find_tools`, and anything
  it connects or installs is asked of you first.
- **Work nobody here does** is your agent's, or it builds a specialist for it when it will come up
  again.

Say "do it yourself" in a request and it stays with your agent.

**Firm, advise or off.** Firm is the default: when the work is the team's, your agent's own shell,
file-writing and web tools are off for that one request, so handing it over is how it gets done.
Advise tells your agent and leaves it the tools. Off goes back to your agent deciding alone. A
hand-over still passes your permissions like any other step (who may ask whom, the desk's
consent), and ethics read it as before. Firm only takes tools away from your agent for that
request; nobody gets more.

**It learns.** Every request that was work is filed: what Bento said, what your agent did, and
whether the hand-over came back. When one came back, its distinctive words are taught to whoever
did it, so the next request like it goes there with more certainty. Addressing a department
yourself (`@Sales …`) teaches it too. Nothing learned is ever a permission, and you can forget any
of it.

![Settings → Companies → Handing work over: the mode, how hand-overs went, and a request checked](screenshots/handover-settings-desk.png)

![What it learned, on a phone, each one forgettable](screenshots/handover-learned-phone.png)

Measured with a stand-in lead that always uses its own tools when it has them
(`packaging/dev/handoff-measure`), on the software-startup pack and twelve ordinary requests: in
advise mode 0 of 9 work requests went to the team; in firm mode 9 of 9 did (seven to a department,
one made into a mission, one to `find_tools`), and the three conversational ones stayed with the
lead. Run the same script with a real brain to see your own numbers:
`python packaging/dev/handoff-measure/run.py OUT --mode firm`.

**In a terminal:**

```
bento company route "draft a launch post"   # who does it, and what your agent is told
bento company handoffs                      # how hand-overs have gone
bento company handoff firm|advise|off
bento company routes [forget OWNER [WORD]]  # what was learned
```

## What the cards and the task board count

![The company panel: each department's line and the task board](screenshots/company-tasks.png)

The card over each room shows how many agents it has, how many tasks it is **doing**,
how many are scheduled **next**, how many it has **done** this week, and a ⚠ when one is
waiting for you. Every number is counted from the runs, approvals and schedules on this
machine. Nothing is estimated, and a department that has done nothing shows zeros.

The **Tasks** list in the panel shows every department's work, newest first:

- **working**, **waiting for you**, **done**, **failed**, **stopped**, **scheduled**;
- who is on it and how many hand-overs it took;
- the first line of what came back.

A waiting task has **Review what it asks**, which brings up the approval card, or
**Answer it in the Brief** when the mission has paused for your answer there. Tap a task
to open it in the Run Inspector.

`bento company` prints the same numbers in a terminal.

![The Office with a company: each department's room, its head, and its card](screenshots/company-office.png)

## Every boss signs the work off, up to your agent

A department reports to a boss. Its finished task goes to its own head first, then to the
head of each department it reports to, and last to your agent (Bento, unless you renamed
it). Each of them is a gate:

- **Approve:** it does what was asked, and they'd put their name to it. It goes up.
- **Send back:** something has to be fixed first. They say exactly what, and the same task
  goes back to the department with their notes. The fixed work starts at the bottom of the
  chain again, so the head checks its own ask. After two rounds of fixes it stops and comes
  to you.
- **Escalate:** the work is sound, but it holds a decision that isn't theirs. It goes up
  with their note, and the next boss decides. From your agent, it comes to you.

An answer that isn't one of those is **not signed off**, never a pass. Bento walks the
chain itself once the department is done, so no department can skip it or choose who sees
the work. A boss reads what was asked, what came back, everything handed round while
working, who signed it below them and what earlier rounds sent back. A head has read-only
tools to check a claim; your agent answers with none.

**Who reports to whom:** each department's line in **▦ Company** has a **Reports to** list:
another department, or your agent, which is the default. A loop (Tech reports to Ops, Ops
to Tech) is refused, and so is a line more than four departments deep. In a terminal:

```
bento company chain                    # every department's line of bosses
bento company chain tech ops           # Tech reports to Ops
bento company chain tech lead          # Tech reports to your agent again
bento company review lead|heads|off    # up to your agent, each head only, or nobody
```

In the Office you can watch it: whoever did the last piece carries the work to their head,
each boss carries it to the next, and the last one takes it to your agent's office. Each
answer is said at the reviewer's desk, and a send-back flies back to the head. Nothing
there moves that didn't happen.

![The head of Engineering sends the checkout page back: it breaks on a phone](screenshots/company-signoff-back.png)

![Aria signs off last, in her office](screenshots/company-signoff-lead.png)

The chain shows under each task on the board, with a mark for each boss (✓ approved,
↩ sent back, ↑ passed up) and how many rounds of fixes it took. A department's line says
how many tasks were signed off this week and how many are held, and **Held** on the board
lists the ones waiting on you.

![The task board: kai ✓ → maya ✓ → Aria ✓ after one round of fixes, and the Sign-off choice](screenshots/company-signoff.png)

![On a phone: the same board as a sheet](screenshots/company-signoff-phone.png)

Each answer is a `company.review` row in the ledger, and the result's line says who signed
it off ("Signed off by kai → maya → Bento after 1 round of fixes."). A task sent back twice,
escalated to you, or not signed off is a **Needs you** item in your Brief.

A few things to know:

- **Each boss is a model call,** so a task three levels deep costs about four more calls,
  plus any fixes. **Sign-off** above the task board chooses every boss up to your agent
  (the default), each department's own head, or nobody.
- **The bosses aren't independent.** A head may have done part of the work. That's why the
  auditor still checks the final work afterwards, as somebody who did none of it.
- **A department with no head** (a room you filled by hand) is a gap in the chain: nobody
  signs off there, the bosses above still do, and the result says so.
- It reviews a department's desk tasks. Other missions and chat hand-overs aren't reviewed.

## The independent auditor checks every finished task

When a department finishes a task, an agent called **auditor** checks the work before the
answer reaches you. It's on by default.

The auditor is independent. It did none of the work, it sits in no department, and it's
on no desk's team. Bento starts it itself once the department is done, so no department
head and no lead agent can skip the check or choose what it sees. It gets what was asked,
what came back, everything the department handed round while working, and anything the
work put in your Brief. It can read files, memory and the knowledge graph to check a
claim. It can't write, send, remember or file anything.

It answers with one of three verdicts:

- **Pass:** it does what was asked, and what it says holds up.
- **Concerns:** usable, but something is unsupported, missing or needs you to look.
- **Fail:** it doesn't do what was asked, or it states things the work doesn't back.

An answer that isn't one of those counts as **not checked**, never as a pass.

The verdict is shown in these places:

- under the task on the task board, with the first thing it found;
- on the department's card, which counts the week's flagged tasks (⚑);
- with the result wherever it was sent: chat, Telegram or WhatsApp;
- in the Run Inspector, as the auditor's own line after the work;
- in the ledger, as a `company.audit` row;
- in your Brief, as a **Needs you** item listing everything it found, when the verdict is
  concerns or fail.

![The task board with the auditor's verdicts, and a flagged department card](screenshots/company-audit.png)

![The Run Inspector: the auditor reads the work, then gives its verdict](screenshots/company-audit-run.png)

![On a phone: the auditor's concerns as an item in the Brief](screenshots/company-audit-brief.png)

A few things to know:

- **It doesn't redo the work** or change the answer. The department's answer arrives as
  it was written, with the auditor's line after it.
- **If the auditor works in the department, it won't check that department,** because it
  would be checking itself. The same goes for a desk that has it on its team. The task
  shows *not checked* and says why. Move it to the open floor in the Office, or take it
  off the desk's team in Missions.
- **It's an ordinary specialist,** so you can edit its persona or give it its own AI
  provider in Settings → Agents. A check by a different model than the one that did the
  work is worth having. Its tools stay read-only whatever its settings say.
- **Switch it off** with the tick box above the task board, or `bento company audit off`.
  A task that finished while it was off shows **Check it**, and `bento company check RUN`
  does the same in a terminal. Switching it on or off is a row in the ledger.
- It checks a department's desk tasks. Other missions and chat hand-overs aren't checked.

```
bento company                    # each task with the auditor's verdict
bento company audit on|off       # the switch
bento company check 6f39bb2d71f4 # check a finished task now
```

## In every scene

The desktop's scenes (Settings → Appearance → Scene) show the company too. Each reads
the same answer about who is in which department, so they never disagree.

- **Crew:** one figure per department, drawn as its head in the department's colour,
  with the department's name and size under it. When anybody in the department works,
  its figure steps forward and says who. Anybody in no department stands beside them.

  ![The Crew stage with a company: one figure per department](screenshots/company-crew.png)

- **Mind:** each department is one cluster in its colour, with its people as the brighter
  points in it and their runs around them. Tap a department for its head, its people and
  a button to give it a task. Two people in one department talking stays inside the
  cluster; departments talking to each other is a strand between them.

  ![The Mind with a company: a cluster per department, and one department's card](screenshots/company-mind.png)

- **World:** a department stands as its head, with a tag like "★ Finance · 3". Tap the
  head to see how everybody in the department feels. Drawing twenty people at once made a
  crowd, so the rest of the department is on that card instead. With more than nine people
  standing, the ones in no department step off the street too, unless they're working: your
  agent's card lists them under *Also on the team*.

  ![The World with 31 agents: your agent and the five department heads stand on the canal, and your agent's card lists the other 25 under Also on the team](screenshots/world-crowd-heads.png)

  ![The World with a company: the heads, their departments, and a head's card](screenshots/company-world.png)

- **Office:** the rooms, as above.

`bento mind` groups by department in a terminal as well.

## Who may ask whom: per agent or per department

![The department grid in Settings](screenshots/company-dept-grid.png)

People in a company ask each other questions. Settings → Companies → **Working together** decides
it. The **Default company** holds the grid every agent starts from. A company has its own mode
and its own cells for its people; a cell it leaves empty follows the Default company's, drawn
faded. While work is in a company (a chat in it, or a run of one of its desks or missions), its
cells decide first, so a pair the Default company allows can be blocked inside one company.

![Working together in Acme: sales-lead may not ask finance-lead here, and the faded cells follow the Default company](screenshots/settings-company-talk.png)

![Working together in the Default company: every agent, ask me first](screenshots/settings-default-company-talk.png)

The map in Settings → Agents draws the same rules: inside Acme it shows Acme's.

![The map inside Acme's Sales: sales-lead's panel says it can't ask finance-lead](screenshots/settings-agents-map-company.png)

```
bento company talk                                   # every company's mode and own cells
bento company talk Acme swarm                        # or off, matrix, default
bento company talk Acme sales-lead finance-lead block   # or allow, default
```

With many people that is a big grid, so the open company can decide it **per department**
instead: **Decide it per department instead** under its grid, ▦ Company → **Who may ask whom**
→ **Per department**, or `bento company permissions department`.

- Colleagues in one department may always ask each other.
- Between departments, the department grid decides: allow, block, or empty. An empty cell
  works the way the talk mode says (ask you, or swarm).
- A block you wrote between two agents still holds, so switching the level never reopens a
  pair you closed.
- Inside a mission, only the mission's own permissions count, as before.

```
bento company permissions department
bento company allow Sales Finance      # Sales may ask Finance
bento company block Support Finance
```

Each department cell is an ordinary row in Permissions, and the ledger records every change.

## What a department can reach: its executor

An executor (Settings → Executors) says which tools, folders, web addresses and MCP servers
an agent can reach. Give one to a whole department with **Executor** on its line in
▦ Company, or `bento company hands Sales research`. Everyone in it works with that executor,
except an agent that has one of its own. Choose **Each agent's own** to go back.

## The folders a company works in

![A company with folders of its own in the Company panel](screenshots/company-folders.png)

A company starts on your account's folders: its agents reach what your own agent reaches.
Give it folders of its own with **Folders → Works in → Folders of its own** in ▦ Company.
That makes a folder named for the company in your workspace, read and write. Add more,
each **Read and write** or **Read only**, or remove them. **Your account's folders** puts it
back.

With folders of its own, the company's department agents, its desks and its missions:

- read and write files only in its read-and-write folders, and only read the read-only ones;
- run their code (`run_python`) in a jail where only its read-and-write folders can be
  written. Code can still read files outside every home, as any jailed command can. With no
  jail on this machine (bubblewrap on Linux), their code does not run;
- don't use the shared terminal, or search the workspace unless it is one of the folders;
- are told the folders in their instructions, so they use full paths there;
- run on the machine's brain if they're pinned to Codex on a computer where Bento can't wall Codex
  off. That needs Linux with bubblewrap.

Your own agent, the lead, works for your account and keeps your account's folders. So does
any agent that isn't in one of the company's departments, outside the company's own runs.
Each company keeps its own list, so a parked company's missions still work in its folders.

A company can't reach further than your account. A folder your agents can't reach, a home,
or a relative path is refused when you save, and a folder shared with you read-only stays
read-only for the company. Every change is a row in the ledger, and Permissions shows a
refusal at its own step, **Company folders**.

![The Folders section on a phone: each folder with its access and a Remove button, a fingertip wide](screenshots/company-folders-phone.png)

```
bento company folders                           # what the open company works in
bento company folders make                      # a folder of its own, in the workspace
bento company folders add ~/AgentOS/clients ro  # add one read only
bento company folders rw ~/AgentOS/clients      # make it read and write
bento company folders remove ~/AgentOS/clients
bento company folders inherit                   # back to the account's folders
bento company folders --company 0f0f0f0f        # another of your companies
```

## A new department starts with a kit

![The kit for a new Support department](screenshots/company-kit.png)

When you add a department, the preview asks a question or two about how that kind of team
works (where customers are kept, where questions arrive, whether it may read the mailbox),
then proposes what teams like it commonly use:

- **Tools**, from the same short list as everything else a draft can give, for the
  department's new people.
- **Skills**, written out in full. Open **What it says** to read one. A skill is made only
  when ticked, and never over one you already have with the same name.
- **MCP servers**, such as HubSpot for Sales or Zendesk for Support. These are never
  installed by the kit, because each needs your own account and key. The department's
  card lists them with **Set up**, which opens the Store's Connectors tab, or the Store's
  search for it.

Untick anything you don't want; the button counts what will be made. A department you
already have gets the same sheet from **Choose a kit** on its line, and then the tools and
skills go to everyone in it. The ledger records it.

![The kit sheet for a department you already have](screenshots/company-kit-sheet.png)

![The kit sheet on a phone: each question and tick a fingertip wide](screenshots/company-kit-phone.png)

```
bento company kit Sales                        # the questions and what it would get
bento company kit Sales crm=hubspot --yes      # give it to Sales
```

## Sharing a company, or taking one

A company can be published to the Bento Registry whole, with its look and a licence for the company
and for each person in it, and another person's company can be added as a new company of yours. Its
desks and missions arrive switched off. See [the registry guide](registry.md#companies).

## Changing it later

- **Add departments:** ▦ Company → **＋ Add departments**. Existing departments and
  agents stay as they are.
- **Rename, recolour or move people:** Office → ✎ Design, as before. The head, the
  mandate and the desk stay with the department.
- **Add somebody, or move them between companies:** Companies & spaces → **People** on the
  department. See [Add people, or move them](#add-people-or-move-them).
- **Change a person:** Settings → Agents.
- **Remove a department:** Design → ✕ next to it. Its people move to the open floor; the
  agents and the desk are not deleted.

## The three faces

- **GUI:** Settings → Companies for the companies themselves, and the Office's ▦ Company
  panel and the cards over the rooms for their departments. On a phone the
  panel is a sheet and the cards shrink to fit the room. The company list, **＋ New
  company**, **Plan the work**, every tick and **Start it** are a fingertip wide.

![The objective's work on a phone](screenshots/company-objective-phone.png)
- **TUI:** `@Department …` works in the terminal chat as it does everywhere.
  `bento company` shows, `setup` plans and makes, `objective` drafts and makes
  the work, `todo` and `start` list and start its tasks, `companies`, `new`, `open` and
  `drop` keep several companies, `edit` changes one's name, line or objective, `task` hands out work,
  `chain` shows and sets who reports to whom, `review` chooses who signs off,
  `audit on|off` switches the auditor and `check` asks it to check a task.
  `permissions`, `allow`, `block` and `ask` decide who may ask whom between departments,
  `hands` gives a department an executor, `kit` shows or gives a department its kit, and
  `folders` sets the folders the company works in. A task, a start and a check need the server running, because that is where the work runs.
- **SUI:** the same page. The desktop scenes (Office, Crew, Mind, World) show the
  departments. The Office scene shows no cards, because nothing under the windows can be
  tapped; the Mind's and the World's tags can be.


## What comes back

A department's answer goes back to your agent whole, up to 20,000 characters. A longer one is
cut at a paragraph, and the cut says how much is missing and which run in Missions → History
has the rest. The same holds for a specialist your agent hands work to, a mission it runs and a
colleague one agent asks.

The heads who sign a department's work off, and the auditor, read up to 20,000 characters of it.

If a task stops before it is finished (an error, out of time, its process ended), you still get
what was done: each finished step in full, the notes the department's lead kept, and what did
not finish. It says plainly that nobody put the pieces together or checked them, and the task
still shows as failed.

## When a department cannot do a step

A department may lack what a step needs: Research cannot run code until it is allowed to. Nobody stops at
saying so:

- **Anyone on the team can ask you for the ability.** A card asks "Research asks to run Python code (each run
  is still asked). Why: the backtest". Yes switches the department's *Can run code* on; nothing is granted, so
  every run still asks. Only your agent, the specialists and a mission can ask; apps and other machines cannot.
- **Your agent hands the step on.** It is told what each department can and cannot do. When a department comes back
  short it asks you, gives the step to someone who has the tool, builds a specialist for it, or does it
  itself, and then the department finishes the job.
- **A specialist built for one job** is offered to you under the answer: Keep makes it one of your
  specialists; Remove, or a day without an answer, takes it away. Every new agent asks you the first time it is
  given work.

## More than one company: which one a request belongs to

If you keep several companies, each has its own people, missions and memory. Three things
keep them apart.

**Name a company to open it.** Start a message with `@` and the company's name, in Chat, the
prompt bar, the terminal chat, Telegram or WhatsApp. You're asked on a card whether to open
it. After a yes, the rest of your message is answered there, by that company's departments:
`@Bhav Capital @Tech rerun last week's backtest` reaches Tech in Bhav Capital. Typing `@`
lists your other companies under the people and departments. An agent's name or a
department of the open company wins when the names clash.

![The card that asks before a company is opened](screenshots/company-at-ask.png)

![The card that asks to open a company, on a phone](screenshots/company-at-ask-phone.png)

**Your agent notices the wrong company.** Ask the kids' channel a stock market question and
it says the question belongs to another business, then asks to open that company and
answers there. When none of your companies fits, it asks whether to start one, and starts
it after your yes. Both are asked every time; a no means it answers where you are.

**Your agent hands work on.** Before any real piece of work it decides who does it: is it
this company's, does a department do it, is it a specialist's job. It does the work itself
only when it is alone, or for a quick answer. Its own shell and files are for looking, not
for the job, so "run this backtest" goes to the department that can run code.

**When nobody fits, you choose.** If the work belongs to this company but nobody in it can do
it, your agent doesn't build somebody on its own. It lays out the choices in one message: add
a person to this company (in one of its departments, or a new one), open another of your
companies, start a new company, or do it itself this once. Then it does what you picked, and
asks once more on a card. Adding a person shows who, which department, their job and their
tools; a tool a company person can't have (a shell, a push, sending mail) is left out and
named. Each step the new person takes still passes your permissions, and posting or sending
asks you.

![The answer that lays out the choices: add a Suno producer to Tunebox, start a new company, or do it this once](screenshots/company-nobody-fits-desk.png)

![The card that adds the person: suno-producer joins a new Studio department, with the tools listed and the shell left out](screenshots/company-add-person-card-desk.png)

**A mission belongs to the company it was made in.** It runs with that company's people,
and keeps running with them while another company is open. Nobody from another company can
be put on its roster. Missions shows whose each mission is.

**Memory has two shelves.** What your agent learns about a business is kept in that
company and read only there. What is about you (who you are, how you like to work) is
saved for every company, so it goes with your agent wherever you switch. A chat goes with
the company it was moved to; carry on an old chat from another company and you're asked
whether to open that company first.

