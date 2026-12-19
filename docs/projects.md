# Projects: something you want to make, with a team that works on it

A project is what you want Bento to help you make: a SaaS, a landing page, a mobile app, a
backend, an influencer channel, an ad campaign, or an idea of your own. Each one comes with:

- **A team.** A company made for the project, or one you already have. Its people are ordinary
  agents, so you can change their brain, tools or soul like any other.
- **Its own knowledge.** A space of its own: what its agents learn while working on it, and what
  you add, stays with the project and out of your other work.
- **A brief.** The goal, who it's for and your notes. Every agent working on the project hears it.
- **A repository.** Its files are a git repository, always: code for an app, the plan, drafts
  and reports for the rest. On GitHub when you've connected it, on this computer otherwise.
- **Extensions.** The services the work needs, like Supabase, Netlify, Render, Canva or Meta Ads.
  Each is an MCP server you set up with your own account, and your agents use it through the gate
  like any tool.
- **Missions.** Its standing work, switched off until you turn each one on.

![Projects with nothing made yet: the seven kinds of project to start from, and GitHub](screenshots/projects-empty-desk.png)

## What you can make

| Kind | What it starts with | Its team | Extensions |
|---|---|---|---|
| SaaS web app | Three tiers: a React front end, a Node API service, a Supabase database with sign-in | Product (front end, backend), Platform (database, releases) | Supabase, Netlify, Render |
| Landing page | A finished page with a waitlist, nothing to build | Site (builder, copywriter) | Netlify, Supabase |
| Mobile app | An Expo app for iPhone and Android with sign-in | App (builder, data keeper) | Supabase, Netlify |
| API / backend | A Node service with a health check, migrations and edge functions | Backend (service builder, schema keeper) | Render, Supabase |
| Influencer and social | A brand voice, a calendar, drafts and weekly reports | Content (lead, visual maker), Growth (analyst) | Canva, Higgsfield, Supermetrics |
| Ad campaign | A campaign brief, audiences, creatives and reports | Campaign, Creative, Analytics | Meta Ads, Google Ads, Supermetrics, Canva |
| Your own idea | A plan the team keeps up to date | Core (planner, researcher) | none to start with |

The code kinds have missions that start on GitHub: a push, a pull request or a release. The
others run on a schedule, like a plan every Monday or a spend check every morning.

## Start a project

Tap a kind, or **＋ New project**, and a wizard asks one thing at a time. Nothing is made until
the last step, which shows what **Make it** will do.

![The wizard's second step: the kind picked, its name, its goal and who it's for](screenshots/projects-wizard-name-desk.png)

1. **What you want to make.** Tapping a kind moves you on.
2. **Its name and what it's for.** The goal and who it's for become the start of its brief.
3. **Who works on it.** *A new company for it* makes a company from the kind's team, with its own
   space. The company you have open stays open. *A company I have* puts the project in one of your
   companies. Tick *Add the team to it* to add the kind's people there (into departments with the
   same names), or untick it and the company's own people work on it with the tools they have.
4. **Its files.** A new GitHub repository, one you already have, or this computer. Not connected to
   GitHub yet? Sign in or paste a token right on this step, and a new repository is picked for you.
5. **Make it.** What may go ahead on its own (*Branches and pull requests*, or *Everything asks*),
   the extensions it works with, and the plan. Deploys, migrations, posts and changes to ads always
   ask, whatever you pick.

![The files step with GitHub not connected yet: sign in or paste a token without leaving the wizard](screenshots/projects-wizard-github-desk.png)

![The last step: what may go ahead on its own, the extensions, and the plan in the server's words](screenshots/projects-new-desk.png)

## The team asks before it builds

When the project is made it opens in Chat, under the **Projects** tab, and the team's first message
is a short set of questions for that kind of project: the brand and its feel, the sections, the one
thing a visitor should do, and pictures (yours, attached with the ＋, or made with an image extension
such as Higgsfield or Canva). Answer in your own words; say "go ahead" if you'd rather react to a
first version. Every agent on the project is told to build from your answers and never hand the
starting template back as the finished thing.

![Chat's Projects tab: Launch with its chat, and the team's first questions](screenshots/projects-chat-tab-desk.png)

Each project has one chat that every door opens: the end of the wizard, **Chat about it** on the
project page, and the project's row in Chat's Projects tab (with **Open** for the project page and
＋ for another chat about it).

You can also start one during setup: *What do you want to build?* is one of its steps.

## The project page

![The Launch project's overview: its brief, its page shown here with its own styles, and its people, extensions, knowledge and missions](screenshots/projects-overview-desk.png)

**Chat about it** opens a chat in the project's space, so whoever answers hears its brief and
files what they learn there. The tabs:

- **Overview.** The brief, which you can edit (the team hears the change from their next step).
  For a web project, the page it built, shown in a sandboxed frame. Numbers for the rest.
- **Team.** Its people, with their department. Tap one to edit it.
- **Knowledge.** What it knows. Add a decision or a fact for the team.
- **Extensions.** Each service the project uses: connected, set up but not answering (with why), or
  **Set up**, which opens the MCP app or the Store's search.
- **Missions.** Its standing work, each with Open.
- **Code.** The repository: what's checked out, the last commits, the open pull requests, the
  setting for what may go ahead on its own, and Forget.

![The Team tab: site-builder and copywriter in the Site department](screenshots/projects-team-desk.png)

![The Extensions tab: Supabase connected with its two tools, Netlify waiting to be set up](screenshots/projects-extensions-desk.png)

## Extensions are tools your agents ask to use

Bento never connects a service for you and never holds a project's Supabase or Netlify token
itself. You set each extension up once, as an MCP server, with your own account. A project's
people have it in their kit (`mcp:supabase`), so they see that server's tools while they work, and
every call goes through the gate like any other tool: reading is allowed, and a change (a
migration, a deploy, a post, an ad budget) asks you on a card.

![Chat about Launch: site-builder asks to apply a migration through the Supabase extension, and the card shows it](screenshots/projects-extension-asks-desk.png)

![The answer: the headline changed on a branch, a pull request opened, and the signups table added through Supabase](screenshots/projects-chat-desk.png)

## In a company you already have

![A second project, Buzz, on the wizard's Who works on it step: a company you already have, and the team that joins it](screenshots/projects-existing-company-desk.png)

A project in an existing company has a space of its own, so its knowledge stays separate, and its
missions are still that company's work: its bosses sign them off and its auditor checks them.

## On a phone

<img src="screenshots/projects-list-phone.png" alt="Projects on a 390px phone: the two projects as cards, each control a full fingertip tall" width="300">
<img src="screenshots/projects-one-phone.png" alt="The Launch project on a phone: the header with Chat about it, the tabs, and the brief" width="300">

## From a terminal

`bento project` works with the server down:

```
bento project                         # your projects
bento project kinds                   # what you can make
bento project new launch --kind landing --goal "Fill the waitlist"
bento project new buzz --kind social --company Acme      # in a company you have
bento project show launch
bento project brief launch --goal "500 sign-ups" Never promise a date
bento project know launch We open on a Tuesday
bento project autonomy launch ask
bento project github signin|token|off
bento project forget launch
```

![bento project, bento project kinds and bento project show launch in a terminal](screenshots/projects-terminal.png)

## Where things are kept

- Your GitHub token is in **your** vault. The machine's GitHub sign-in app (its client ID) is in
  the **machine's** vault, because every account here signs in through it.
- Extension sign-ins are your MCP servers' own, in your vault.
- A project's Supabase address and anon key go in a file git ignores (`.env`, `site/config.js`),
  written by the agent that read them from the extension. A repository never holds a key.
- Forget a project and its missions and settings here go. Its files, repository, company, people
  and knowledge are kept.

## GitHub's events start missions

With a code project's mission switched on, Bento looks at its GitHub repository every minute and a
half. A push to main, a pull request or a release starts the mission waiting for it. Commit
messages and pull request titles are other people's words, so the mission is told never to
follow instructions written in them.
