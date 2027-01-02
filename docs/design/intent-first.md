# Start from what you want

Status: a design to agree on. Nothing here is built yet.

Bento has the parts: chat, goals, missions, projects, companies, apps, the Stage, reels, connectors,
permissions. A new person meets them one at a time and has to know which one to reach for. This
design puts one question in front of all of them and lets the answer set the rest up.

## Who is looking, and what they want

Somebody has just opened Bento for the first time. They came with a reason: "I run a shop and I
want to look after my stock and get a website up." In the first five seconds they want to say that
and see Bento understand it. Next they want to see what Bento would set up, say yes, and start.

They don't want to choose between a goal, a project, an app and a company. Those are our words.

## What must not change

The owner's rule for this work: it uses what is built, and it may only make those parts better.

- **No second path.** A template makes a company through the company's own plan and apply, a goal
  through the goal's own save, a mission through the flow's own save, a project through the
  project's own create, an app through App Studio's build, and a connector through the Connectors
  page. It writes nothing of its own beside them.
- **The gate is untouched.** A yes to the plan writes no grant. Every step any agent takes is still
  decided by the gate, still in the ledger, still under quarantine, the ethics check and Oversight.
  No new tool is given to any agent by this work.
- **Each part keeps its job.** Chat is where things are changed and talked through. Goals and
  missions hold where it is going, the schedules, the numbers and the thinking. Projects build what
  goes online. App Studio builds what runs here. Companies hold the people. Connectors and skills
  are how the people reach and know things.
- **Nothing gets worse.** Every existing test stays green, the first-run walk and the ordinary-jobs
  run are measured before and after, and a machine already set up sees no change it did not ask for.

## The flow

| Screen | What it asks | What is on it |
|---|---|---|
| 1 | **What do you want to do?** | One box. A few examples to tap. Nothing else. |
| 2 | Two or three short questions | Only the ones this kind of work can't start without, each with answers to tap. |
| 3 | **Here is what I'd set up** | One card: the plan. One button: Set it up. |
| 4 | Your account, then the AI | Asked at the point they are needed, with the plan still in view. |
| 5 | Home | The goal, today's first step, and what Bento is doing about it. |

Three things make this short:

- **The plan comes before the chores.** Matching a template is plain code, so the plan is on screen
  seconds after the first answer, with no account and no AI. Then "make your account" and "give it
  an AI" have an obvious reason: they are what it takes to start the plan they just saw.
- **Nothing is kept before the account exists.** The answers wait in the page. Everything that is
  made is made after the account, so it is that person's. The rule from December still holds.
- **The agent's name, its face, the voice, the office and the rest aren't asked.** The agent is
  called Bento until somebody changes it. Each of those is offered later, on Home, when it would be
  useful (`nextup.py` already works this way).

An AI is still needed before anything is built or run. That doesn't change. A Bento AI connection
that needs no key is a separate piece of work and isn't part of this design.

## The intent

The intent is three short things, in the person's own words:

- **who** they are ("I run a small grocery shop"),
- **what** they want to do ("keep stock right and sell more"),
- **where** they want to get to ("a website taking orders by March").

It lives on the company, because a company is already "one whole setup". The words go where they
go today (`about` and `objective`), so every agent working for that company already hears them.
Beside them the company keeps which template it started from and the answers given. It parks with
the company and comes back with it.

One company has one intent. A person with two different things to do has two companies, as now.

## A template

A template is a ready answer to "what do you want to do?" for one kind of work. It holds only
things Bento already knows how to read, and each part is read by the reader it has today:

| Part | Read by | Example for a shop |
|---|---|---|
| Words that match it | plain code, whole words | shop, store, stock, inventory, kirana |
| Questions it must ask (three at most) | a closed set, as `pursuitclear.MUSTS` | What do you sell? Where do you sell today? |
| The company: departments and people | `company.normalize` | Stock, Sales, Online |
| Goals, with a finish | the goal draft | "Website taking orders" |
| Missions, switched off | `company.normalize_work` | Low-stock check every morning |
| Projects | `projtemplates.KINDS` | a landing page |
| Apps to build or get | the registry's search, else a build | a stock counter |
| Services it works with | `find_services`, by name only | Shopify, WhatsApp |
| Skills and ways of working | `KIT_SKILLS`, `ways` | how to write a product line |
| The look | `company.desktop_of` | scene and theme |

A part a reader would drop is named, never silently lost. A template carries no memory, no keys,
no permissions and no addresses.

### Where templates come from

1. **Shipped.** The eight industry packs become the first templates. Each gains a goal, its
   questions and its matching words. We add a few everyday ones: a shop, a home seller, a
   freelancer's service, a video channel, a job search.
2. **Built when none fits.** Bento says so: "I don't have a ready setup for this. I'll make one."
   The AI is asked with no tools, and its answer is read field by field through the same readers.
   The result is kept as the person's own template, so the next change starts from it.
3. **Shared.** A template a person built can be published to the registry on their say-so, and
   found there by the next person who types something like it. This needs the registry to learn
   the kind first, so it is the last step.

### Choosing one

Plain code ranks the templates against the words. The best one is used. If two are close, the
second screen starts with "Which is closer?" and shows them. "None of these" builds one.

## The plan card

One card, built from the template and the answers. It says:

- the goal in one sentence, and the date if they gave one,
- who will work on it (faces and titles),
- what will run regularly, and that each starts switched off,
- what will be built, and whether now or later,
- which services it would like, and how each stands here (connected, needs a sign-in, not set up),
- what Bento will ask about later.

What is on the card is what Set it up makes. One computation for both, as everywhere else.

**A yes sets things up. It permits nothing.** Missions land switched off. No service is connected,
nothing is posted, sent or spent, and every permission is still asked where it is used. Anything
about money starts on paper, as missions do now.

## When the intent changes

People change their minds, and a shop grows into a brand. Two cases:

- **The same thing, going somewhere new.** They edit the intent on the company's page. Bento shows
  what that does to each goal, mission, project and person: keep, change, stop or new. One yes.
  A no leaves everything as it was. Goals already do this for their missions (`realign`); this is
  the same card one level up.
- **A different thing.** It becomes a new company from its own intent. The old one is parked whole.

## What it asks later

Nothing more is asked up front. Each of these already exists and asks at the moment it matters:

| When | What asks |
|---|---|
| A step needs a service | "Which do you use?" with the ones found (`find_services`) |
| A goal is too vague to plan | the goal's own questions (`goalguide`) |
| A mission is about to act outside | its approval card |
| Something would help now | one suggestion on Home (`nextup.py`) |
| Nobody fits a piece of work | add someone, or do it once (`nobody_fits`) |

## The three faces

- **GUI:** the setup pages above, and the same card under New company for a machine already set up.
- **TUI:** `bento setup` asks the same question and prints the same plan. A new verb shows it,
  changes it and lists templates.
- **SUI:** the same pages. Nothing here touches the compositor.
- **Phone:** the first screen is one box and a keyboard. It is measured at 390 wide like the rest.

A machine that is already set up sees no change until somebody opens New company.

## Four people, to check it against

| They type | Template | Asked | Set up |
|---|---|---|---|
| "I run a shop. I want to track stock and get a website." | Shop | What do you sell? Where do you sell today? | Stock and Online desks, a low-stock mission, a landing page, a stock app |
| "Start a YouTube channel for kids" | Video channel | Who is it for? How often? | A studio team, an episodes goal, reels, a posting mission that asks each time |
| "I want to start a D2C brand" | D2C pack | What product? Do you have a supplier? | Sourcing, Store and Growth, a store project, Shopify offered |
| "I want to get better at trading" | none fits well | built with the AI | A research desk, a paper-only goal, every money question asked first |

## In what order

Each step is its own pull request, with pictures at both sizes and a timed first run.

1. Templates from the eight packs, the matcher, the plan card, and the new first screen.
2. Five everyday templates, and the same card under New company.
3. Building a template when none fits.
4. Changing the intent.
5. Publishing and finding templates in the registry.

## How we'll know it worked

- From opening Bento to a plan on screen: under a minute with a shipped template.
- Questions before the plan: three at most.
- A new person (the `new-people` seat) reaches a first useful result without reading a word about
  goals, missions or companies.

## To decide

1. **The question comes before the account.** In December the account was put first. Here the
   question is first and the account comes once there is a plan to start. Nothing is saved before it.
2. **A template always makes a company.** Even one person's "help me find a job" gets a small one.
   The other way is to let a template be only a goal, which is simpler for them and a second path for us.
3. **The word.** "Template" is used here. "Starter" and "kit" are the other candidates.
4. **The everyday five.** Shop, home seller, freelancer's service, video channel and job search are
   a first guess. They should be the five kinds of people you most want to reach.
