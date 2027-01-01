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
   **Leave out** anyone you don't need, and **Add someone**: a role from any kind of project, a role
   you describe in a sentence (it becomes their soul), or one of your own agents.
4. **Its files.** A new GitHub repository, one you already have, or this computer. Not connected to
   GitHub yet? Connect it right on this step (below), and a new repository is picked for you.
5. **Make it.** What may go ahead on its own (*Its own files, branches and pull requests*, or *Everything asks*),
   the extensions it works with, and the plan. Hidden files, like a GitHub workflow, still ask. Deploys, migrations, posts and changes to ads always
   ask, whatever you pick.

![Who works on it: Audience analyst left out, and a front-end builder, a copywriter you described and your own agent added](screenshots/projects-team-step-desk.png)

![The last step: what may go ahead on its own, the extensions, and what happens when you make it](screenshots/projects-new-desk.png)

### Or just ask in Chat

"I need a website where people can order the box. Set it up as a project." Your agent shows the plan
on a card: the team, the folder, the goal it's for and the missions it would add. Nothing is made
until you say yes. The chat you asked in becomes the project's chat, so you carry on in the same place.

### Connecting GitHub

Press **Connect GitHub**, on the Projects page, on the files step or in a project's **Versions**. A tab opens on GitHub:

1. **Create GitHub App.** Only the first time on this computer. It's how GitHub knows your Bento, and it's yours.
2. **Authorize.** So GitHub knows it's you.
3. **Choose the repositories.** All of them, or only the ones you pick. Bento can't reach the others.

Then you're back, connected. Nothing to copy, no token, and it renews by itself. The next person who uses this computer does steps 2
and 3 with their own GitHub account.

![Connect GitHub: one button, on the Projects page](screenshots/github-connect-desk.png)

![Connected: who you are there, the repositories, and your files and memory kept in one of them](screenshots/github-connected-desk.png)

- **Change** opens GitHub's page to add or take away repositories. **Disconnect** forgets the sign-in here.
- **Add them** gives your agents GitHub's own tools (issues, reviews, actions), with the same sign-in.
- Using Bento from another device? Connect from an address Bento answered at when the app was made. It tells you which one if it can't.
- **Use a token instead** is there for a machine with no browser: `bento project github token`.

### Every change is a version

A project is kept under version control from its first minute, on GitHub or not. A moment after files change, Bento keeps a version,
whoever changed them. **Versions** on the project's page lists them with what was asked for, who did it and when.

- **See** shows the files and the lines that changed. **Go back** makes the project what it was then. What is there now is kept as a
  version first, so you can come forward again.
- **On GitHub** they go on a branch called `bento/work`. Your main branch changes only when you merge. If your team asks before everything,
  press **Send to GitHub**.
- **Get the latest** brings in what others put there. If both sides changed the same lines it says which file and changes nothing.
- **Put it on GitHub** takes a project that lives on this computer there, with every version so far.
- A file that holds a password or a key is left out, and named.
- What you said in the chat is kept beside the version on this computer. It isn't written into the repository.

![A project's versions: each change with what was asked for, whether it's on GitHub, and Go back](screenshots/project-versions-desk.png)

### Your files and memory on GitHub

Off until you choose it, on the same card. **Keep your files and memory there too** puts your workspace and what Bento remembers in a
private repository of yours, as files you can read, and saves again within ten minutes of a change.

- `files/` is your workspace. Projects have repositories of their own, so they aren't in it.
- `memory/` is what Bento remembers: about you, one page for each project or company, and the people and things it knows.
- Change a file on GitHub and it comes to your computer. If you changed it here too, theirs arrives beside yours as *name (from GitHub)*.
- **On another computer**, connect GitHub and press *Bring files and memory to this computer*. What is there already stays as it is.
- It has to be private. If somebody makes the repository public, Bento stops saving and says so.

GitHub can read what's in a private repository. Chats, passwords and settings never go. For a sealed copy of everything, use
[Backup](backup.md).

## The team asks before it builds

When the project is made it opens in Chat, under the **Projects** tab, and the team's first message
is a short set of questions for that kind of project: the brand and its feel, the sections, the one
thing a visitor should do, and pictures (yours, attached with the ＋, or made with an image extension
such as Higgsfield or Canva). Answer in your own words; say "go ahead" if you'd rather react to a
first version. Every agent on the project is told to build from your answers and never hand the
starting template back as the finished thing.

![Chat's Projects tab: Launch with its chat, and the team's first questions](screenshots/projects-chat-tab-desk.png)

Each project has one chat that every door opens: the end of the wizard, the project page itself,
**Open in Chat**, and the project's row in Chat's Projects tab (with **Open** for the project page and
＋ for another chat about it). On a wide window the chat sits beside every tab of the project page,
so you can talk to the team while you read its brief or its team; on a narrow one it's the first
tab, **Chat**. It is the same conversation as Chat's, so a message from either place is one thread.

![The project page with its chat beside the Overview: the team's questions, a message and its answer](screenshots/projects-chat-beside-desk.png)

You can also start one during setup: *What do you want to build?* is one of its steps.

## The project page

![A project opens on the page it is making, then its brief, the goal it works towards and what was made for it](screenshots/projects-overview-desk.png)

Its chat is in the project's space, so whoever answers hears its brief and files what they learn
there. **Edit** changes its name on screen, goal, who it's for and notes (its folder and repository
keep their name). **Delete** asks what goes with it. The tabs:

- **Overview.** The brief, which you can edit (the team hears the change from their next step).
  For a web project, the page it built, shown in a sandboxed frame. Numbers for the rest.
- **Team.** Its people, with their department. **Open** one to change its brain, tools or soul,
  **Take off** one (they stay your agent), or **Add someone** the same three ways as the wizard. One
  of your agents working in another company is moved only when you say so.
- **Knowledge.** What it knows, and its own graph: the facts filed in its space, drawn like Profile
  → Graph. Add a decision or a fact for the team.
- **Extensions.** Each service the project uses: connected, set up but not answering (with why), or
  **Set up**, which opens the Store's Connectors tab or the Store's search.
- **Missions.** Its standing work, each with Open.
- **Versions.** [Every version kept](#every-change-is-a-version), what's checked out, the last commits, the
  open pull requests, and the setting for what may go ahead on its own.

### What belongs to it

The Overview shows the goal the project works towards, and everything made for it: apps, missions and
schedules. What you ask for in the project's chat is on the page by itself, and it hears the brief
each time it runs. You can add an app you already have, take one off (it stays your app), or choose
another goal. The goal's page shows the project back, and so do the mission and App Studio.

![A project's overview: its goal, and the app and morning check made for it](screenshots/project-together.png)

### Deleting a project

Its missions, settings and permissions always go. You choose whether the people made for it (and
its company, when it was made for it), its folder on this computer and what it knows go too. A
GitHub repository is never touched, and what is kept is said.

![Delete Buzz Kids?: what always goes, the three ticks, and the repository left alone](screenshots/projects-delete-desk.png)

![The Team tab: the project's people with Open and Take off, and Add someone below](screenshots/projects-team-tab-desk.png)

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

`/projects` on Telegram or WhatsApp lists yours. Open one to see its page as a picture, look at the last changes, or
send them to GitHub. **Work on it here** carries the project's chat on [from the phone](goals.md#goals-missions-and-projects-from-the-phone).

<img src="screenshots/projects-list-phone.png" alt="Projects on a 390px phone: the two projects as cards, each control a full fingertip tall" width="300">
<img src="screenshots/projects-chat-phone.png" alt="The Launch project on a phone: the header, then the Chat tab first, with the team's questions" width="300">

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
bento project edit launch --title "Launch Week" --goal "500 sign-ups"
bento project team launch                                  # who's on it, and the roles you can add
bento project team launch add visual-maker | --title Photographer --about "..." | --agent nora
bento project team launch remove nora
bento project link launch goal "Ten customers by March"    # or: goal none
bento project link launch app "Box Orders"                 # drop takes it off
bento project github [token|off|signin]
bento project github keep my-bento | save | stop | back ada/my-bento
bento project versions launch [keep|back 7b3ea3e|latest|send|github]
bento project delete launch [--people] [--folder] [--knowledge]
```

![bento project, bento project kinds and bento project show launch in a terminal](screenshots/projects-terminal.png)

## Where things are kept

- Your GitHub sign-in is in **your** vault. The app this computer made on GitHub is in the
  **machine's** vault, because every account here signs in through it.
- The copy of your files and memory that goes to GitHub is also in your Bento home, in plain files. Your agents can't read it there.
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
