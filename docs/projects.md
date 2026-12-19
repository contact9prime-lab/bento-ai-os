# Projects: build an app with your agents, from a repository to a live address

Projects is where you build software with Bento. A project is an app you are making: its code
lives in a GitHub repository, its web address is a Netlify site, its database and sign-in are a
Supabase project, and a small team of agents looks after it. You start from a template, and from
then on you can ask in chat ("change the headline and give me a preview") or let its missions
react to what happens on GitHub.

![The Projects window with nothing connected yet: GitHub, Netlify and Supabase cards, and the four templates](screenshots/projects-empty-desk.png)

## Connect your accounts

Each Bento account connects its own. Nothing is shared between accounts on one machine.

- **GitHub.** Either **Sign in with GitHub**: Bento shows a short code, you type it on
  github.com/login/device and say yes. Or **Paste a token**: a fine-grained token from GitHub's
  settings with access to the repositories you want Bento to use. Sign in with GitHub needs a
  GitHub OAuth app registered once for the machine (an admin pastes its client ID; it is public
  and needs no secret). Until then, paste a token.
- **Netlify** and **Supabase**: a personal access token from each one's account page.

Every token goes into your vault. Nothing shows it again, and Disconnect takes it out.

## Start a project

**＋ New project** asks four things and shows, before anything is made, exactly what pressing
**Make it** will do.

![A new Landing site project: the form on the left, and on the right the plan in words with the Make it button](screenshots/projects-new-desk.png)

1. **What you're building.** Four templates:

   | Template | What you get | Where it goes | Team |
   |---|---|---|---|
   | SaaS web app | A React (Vite) app with email sign-in and a notes table | Netlify and Supabase | app-builder, db-keeper, web-deployer |
   | Landing site | A page with a waitlist that saves to Supabase | Netlify and Supabase | app-builder, db-keeper, web-deployer |
   | Mobile app | An Expo app with sign-in; its web build is the preview | Netlify and Supabase | mobile-builder, db-keeper, web-deployer |
   | API / backend | Migrations and Supabase edge functions only | Supabase | app-builder, db-keeper |

2. **Its name and repository.** A new private repository (or public), or one you already have.
3. **Where it goes.** Untick Netlify or Supabase if you don't want them. For Supabase you can make
   a new project (the free plan, in the region you pick) or use one you have.
4. **What may run on its own.** *Previews run on their own* lets your agent and the project's team
   push branches, open pull requests and deploy previews without a card. *Everything asks* puts a
   card in front of each of those. Production and the live database always ask, whichever you pick.

Making it creates the repository and pushes the starter, makes the Supabase project and runs the
starter migration, makes the Netlify site, adds the team's agents if you don't have them, and adds
three missions, switched off. If a step fails, what was made so far is kept and the project says
where it stopped.

## The project page

![The Launch project: its links, Deploy a preview, Ship to production and Run new migrations, what is on GitHub, the setting and its team and missions](screenshots/projects-previewed-desk.png)

- **Where it is**: the repository, the live site, the last preview, Netlify and Supabase.
- **Do it now**: *Deploy a preview* builds the main branch (or a pull request's branch, from
  *Preview it* beside it) and puts it on its own address. The live site isn't touched. *Ship to
  production* builds main and makes it live. *Run new migrations* runs the files in
  `supabase/migrations` that haven't run yet. Each runs once, in name order, inside one
  transaction, so a failed one leaves nothing half done.
- **On GitHub**: the newest commit on main and the open pull requests.
- **Team and missions**: the agents and the project's missions, each with Open.

The Supabase address and its anon key are written into `.env` (or `site/config.js` for a landing
page) when Bento builds, in a file git ignores, so the repository never holds a key. The
service-role key is never fetched.

## Ask in chat

Your agent knows your projects (`project_list`, `project_status`). Ask it to change something and
it hands the work to the project's team, who change the files on a branch, push it, open a pull
request and deploy a preview:

![Approval card: Bento hands the headline change to app-builder, with what app-builder may use](screenshots/projects-chat-ask-desk.png)

![The answer: app-builder changed the headline on the branch new-headline, opened a pull request, and the preview address](screenshots/projects-chat-desk.png)

![The branch's preview address showing the landing page with its waitlist form](screenshots/projects-preview-page.png)

Main is never pushed to by an agent. A change reaches main when you merge its pull request on
GitHub, and goes live when you ship.

## Missions that follow the repository

Each project gets three missions, switched off until you turn them on in Missions:

- **Check every push**: when main changes, read what changed, build it, and file a Brief item:
  done, or what failed and the likely fix.
- **Preview each pull request**: deploy the branch as a preview and comment its address on the
  pull request.
- **Ship a release**: when you publish a release on GitHub, run the new migrations and deploy
  production. Both ask you first.

Bento looks at GitHub about every 90 seconds for a project with a mission switched on, so nothing
on the internet has to reach your machine. A commit message, a branch name and a pull request
title are other people's words: a mission started by one is told never to follow instructions in
them, and the run is marked as having read outside content.

## Who may do what

| What | Who | Asks? |
|---|---|---|
| Read a project's state | your agent, the team | never |
| Push a branch, open a pull request, deploy a preview | your agent, the team, the project's missions | the project's setting |
| Ship to production, run migrations | your agent, the team, the project's missions | every time |
| Anything on a project | an app, another machine, a linked team | never allowed |

Every step is a row in the Ledger (`project.preview`, `project.ship`, `project.create`,
`project.autonomy`, `github.connect`).

## On a phone

![Projects on a 390px phone: the Launch project card](screenshots/projects-list-phone.png)

![The Launch project on a phone: links, the three buttons, the pull request and the setting](screenshots/projects-one-phone.png)

## From a terminal

`bento project` reads and sets up the same projects, with the server down for everything but a
build (a preview, shipping and migrations build in Bento's jail, so they ask the running server).

![bento project, bento project templates and bento project show launch in a terminal](screenshots/projects-terminal.png)

```
bento project                          # your connections and projects
bento project github signin|token|off  # connect GitHub (a token is asked for, never typed on the line)
bento project connect netlify|supabase
bento project new NAME --template saas|landing|mobile|api [--repo owner/name] [--no-netlify] [--ask]
bento project show NAME
bento project autonomy NAME previews|ask
bento project preview NAME [--branch B] | ship NAME | migrate NAME
bento project forget NAME              # the repository, site and database stay
```

## What it doesn't do yet

- **App store builds.** The mobile template previews its web build. Building for the App Store
  and Google Play (`eas build`) is yours to run; the mobile-builder says what to run and why.
- **Vercel.** Netlify only, for now.
- **Netlify's own builds.** Bento builds on this machine and sends the result, so the site has
  no build settings of its own on Netlify.
- **Merging.** Bento never merges a pull request; that's yours on GitHub.
