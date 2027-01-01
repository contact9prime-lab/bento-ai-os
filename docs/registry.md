# The Bento Registry

The Bento Registry at [bentoboxos.com/registry](https://bentoboxos.com/registry/) lists apps,
agents, companies, skills, souls, tools, scenes, towns, reel styles and datasets that people have
published from their own Bento.

Anyone can browse and install without an account. Publishing needs one, so every listing has
somebody behind it.

## Installing

In the desktop, open the **Store**. Browse is the registry. Search, filter by kind and press **Get…**.

![The Store on its Browse tab: the search, the kinds, and listings, each with a picture of the app and a Get button](screenshots/store-browse-desk.png)

<img src="screenshots/store-browse-phone.png" alt="Browse on a 390px phone, one listing under the other with full-size buttons" width="300">

From a terminal:

```
bento registry browse [words] [--kind skill]
bento registry versions skill/meeting-notes
bento registry get skill/meeting-notes[@1.2.0]
```

Your Bento downloads the file and checks three things before it shows you anything:

- the file's hash matches what the registry recorded;
- the publisher's machine signed exactly those bytes;
- the publisher's key is the one you saw the last time you installed from them. The first install
  remembers it; a different key later is a loud warning.

It then reads the file again for anything secret or personal, as it would before publishing.

What happens next depends on the kind:

| Kind | What installing does |
|---|---|
| App | The Import consent screen: who signed it in the registry, its permissions, a fresh security scan, then your yes |
| Agent | The fork preview: everything arrives switched off and nothing is granted |
| Skill | Added under its own name. A skill you already have is never replaced |
| Soul | Saved as a file beside your agent's soul. Your agent keeps its own until you choose |
| Tool | An MCP server added switched off, with any keys left for you to fill in |
| Company | A new company beside yours, with its desks and missions switched off ([more](#companies)) |
| Scene | A new world in the World's list ([more](#scenes)) |
| Town or look | A new entry on your Towns list ([more](#towns-and-looks)) |
| Reel style | One of your looks on the Stage's Reels tab ([more](#reel-styles)) |
| Dataset | Added to Train once you accept its licence ([more](#datasets)) |

Each install is a `registry.install` row in the ledger.

![Kanban Board's consent screen: from the Bento Registry, signed by bentoboxos, and the file matches that signature, then what it asks for](screenshots/registry-consent-signed.png)

![Getting a skill on a phone: the signature checks out, the file is checked again here, then Install the skill](screenshots/registry-get-phone.png)

## Publishing

**Join the Bento registry** is a step in the Setup app. A machine that was set up before the registry existed is asked once,
right after the update that brought it: on the desktop when the page reloads, and in the terminal at the end of
`bento update`. `bento setup --news` asks again.

You need three things, and Store → Browse walks you through them:

1. **Sign in with your email.** You get a code (no password). In a terminal:
   `bento registry login you@example.com`.
2. **Choose a publisher name.** It's shown on your listings. Your email never is.
   `bento registry handle ada`
3. **Register this machine.** It makes a signing key in your home
   (`registry/machine.key`, readable only by you) and sends the registry the public half.
   `bento registry register "Ada's laptop"`

Then press **Publish to the registry** at the bottom of Store → Browse, or **Publish to the Bento
Registry…** on an app in App Studio or the dock. Publishing opens in a window of its own, so it stays put
while the Store and your apps change around it: what you chose is kept when you close it and open it again,
and a new app shows up in its list without moving your choice. A new app whose name somebody else already
publishes under goes out at an address with your publisher name on it (`water-log-ada`), because only a
listing's own publisher can add versions to it.

![The Registry tab's Publish to the registry row at the bottom, under the listings, which opens the Publish window](screenshots/registry-publish-door.png)

![The Publish window after Check it: the report, then the address with your name on it, because bob already publishes Water Log](screenshots/registry-publish-window.png)

![The Publish window on a 390px phone: nothing personal found, the AI review, what it asks for, its licence and the address water-log-ada](screenshots/registry-publish-phone.png)

The README and disclaimer you wrote stay in the window while you close it and open it again.

![The Publish window opened again with its disclaimer still filled in, and Check it and continue at the bottom](screenshots/registry-publish-kept.png)

Once a version is out, the window shows its page and a badge for your site. When you change the app
later, a toast offers to publish the next version.

![Published app/water-log-ada 1.1.0, the badge to copy, and a toast saying Water Log changed since 1.0.0 with Publish 1.1.0](screenshots/registry-publish-update.png)

In a terminal:

```
bento registry report skill "Meeting Notes"           # read it, send nothing
bento registry push skill "Meeting Notes" --version 1.0.0 --summary "Decisions and owners from a call"
bento registry push app my-app.agentapp.json --version 1.1.0   # an app goes from its package file
bento registry push agent                                # this agent's team, skills and flows
bento registry push soul
bento registry push tool github
```

### The licence

Everything you publish says what people may do with it. The card's **Licence** list has the usual ones,
each with one sentence: MIT, Apache 2.0, BSD, ISC, public domain (Unlicense, CC0), Creative Commons
(Attribution, ShareAlike, NonCommercial), the Mozilla, Lesser, GNU and Affero GPLs, and **All rights
reserved** (people may install and use it, nothing more). **Check it** waits until you've chosen.

The licence goes inside the package, so the signature covers it and nobody can change it on the way.
Bento remembers it for that thing, so the next version starts with the same one. Anyone getting it sees
the licence before they install. A listing published without one, from before licences or from
elsewhere, says that without a licence nobody but its publisher has the right to copy, change or share it.

![The publish card with its licence chosen, and the line that goes with the package](screenshots/registry-licence.png)

Something you've never published under a licence starts on **MIT**, the most widely used permissive
licence, and the card says it's a suggestion. Bento's own apps are MIT too, with a LICENSE file beside
each one in `registry/apps/`.

**What this means**, under the list, says what the chosen licence lets anyone do, what they must do in
return, what it doesn't give them, and when to choose it. **Compare all licences** puts every one side
by side:

![The licence suggested for something never published, and what it means](screenshots/registry-licence-meaning.png)

| Licence | Make money with it | Keep the notice or credit | Changes stay under it | Patents granted |
|---|---|---|---|---|
| MIT, ISC | Yes | Yes | No | No |
| Apache 2.0 | Yes | Yes | No | Yes |
| BSD 3-Clause | Yes | Yes | No | No |
| Unlicense, CC0 | Yes | No | No | No |
| CC BY 4.0 | Yes | Yes | No | No |
| MPL 2.0 (its own files), LGPL 3.0 (the library) | Yes | Yes | Yes | Yes |
| GPL 3.0, AGPL 3.0 (also over a network) | Yes | Yes | Yes | Yes |
| CC BY-SA 4.0 | Yes | Yes | Yes | No |
| CC BY-NC 4.0 | No | Yes | No | No |
| All rights reserved | No | (ask the publisher) | No | No |

On a phone, each licence is a small card with the four answers under its name.

![Compare all licences on a phone](screenshots/registry-licence-compare-phone.png)

These are short summaries to help you choose, not legal advice. The licence text, linked beside each
one, is what counts.

The check also says what it found about licences: republishing something whose live version went out
with no licence says this version gives it one, and an app that loads a library under the GPL, the MPL
or LGPL, one that isn't open source, or one whose licence couldn't be found gets a note saying what that
means for the licence you chose.

![The check's note about a script whose licence couldn't be found](screenshots/registry-licence-notes.png)

`bento registry licences` lists them all; `bento registry licences ID`
explains one in full.

From a terminal, `bento registry push KIND NAME --licence MIT` (a missing `--licence` lists the choices),
and `bento registry get` prints the licence. Bento doesn't give legal advice: the sentences are a summary,
and the linked licence text is what counts.

### The report

![The publish report in the Store's Registry tab: an email address and a home folder marked, the tick, and Publish](screenshots/registry-publish-report.png)

Before anything is sent, Bento reads the exact bytes that would go:

- **A credential stops it.** An API key, a token, a private key, or a field called `password`
  with a value. There's no way to publish it anyway; take it out of the skill, app or soul it was
  pasted into, and check again.
- **Personal details are shown to you.** An email address, a phone number, a home folder, a
  private network address, a local machine name, a link carrying a key, your login name, your
  machine's name. You tick that they're fine to share, or change the thing and check again.
- **An app is scanned** with the same static scan the Import door runs, and its permissions are
  listed.

The desktop publishes the bytes it reported on, looked up by the report's hash. The page never
sends the package itself, so what you read is what goes.

### What goes with an app

When you check an app in the Store's publish card, your Bento also:

- has its AI read the app for security problems. The review keeps the model's name and the date, and goes inside
  the signed package, so the registry, the site and anyone installing it see the same review. It can only add a
  caution; it never clears one the scan found.
- lists what the app will ask for once installed: permissions, the channels it sends to (Telegram, WhatsApp, the
  desktop), its schedules, the AI, its data and MCP servers.
- lists what it depends on: libraries it loads from a CDN and Python packages its code imports, each with its
  licence. Python packages are pinned like a `requirements.txt`, to the version installed here, or to PyPI's newest
  when this machine doesn't have it (and it says so). Nothing is installed on the machine that gets it.
- asks whether you'd like an icon and pictures of it working. Bento can photograph the app and its widget for you,
  you can upload your own, and the AI can draw an icon. A picture may be up to 5 MB, and a bigger one (over
  2560 pixels or 1.5 MB) is made smaller for you before it goes up.

  ![The publish card's pictures: a photo uploaded at 4000×3000, made smaller before it went up](screenshots/registry-big-picture.png)

- offers a README and a disclaimer, both drafted by the AI for you to edit. Every app gets a disclaimer: it is
  provided as is, and neither you nor Bento is liable.

**Take them for me** tries the app in a hidden browser rather than photographing its first screen: it presses "Try
it with an example" when the app has one, opens up to two of its views (your AI picks the ones that show it best and
writes their captions), adds a phone view when the app fits a phone, and the widget. Each picture is framed in the
app's own colour with its caption. Nothing that deletes, sends, buys or signs out is ever pressed, and a view that
shows an error, or nothing new, gets no picture.

<img src="screenshots/registry-pictures-example.png" alt="Habit Tracker on the registry: framed, with its example pressed" width="32%"> <img src="screenshots/registry-pictures-view.png" alt="A view the AI picked and captioned" width="32%"> <img src="screenshots/registry-pictures-widget.png" alt="Habit Tracker on the registry: its widget, framed and captioned" width="32%">

After publishing, the card gives you a "Get it on Bento" badge for your site or repository. Every listing has its
own page on bentoboxos.com at `/registry/KIND/NAME/`.

### Versions

Every publish is a new version, numbers with dots like `1.2.0`. Versions only move forward, and
every version stays downloadable. The name in the address (`skill/meeting-notes`) belongs to
whoever published it first.

### Publishing the next version

When you publish an app from the Store, Bento remembers which listing it went to, the version, and
which of the app's own saved versions it was. Change the app afterwards (a build, a chat edit or a
save in App Studio) and Bento notices it's ahead of the registry:

- Store → Browse shows it under **Ready to publish again**, App Studio's bar gets **⇪ Publish 1.1.0**,
  and you hear about it once in a toast.
- The suggested number is a patch (`1.0.1`) for a small change and a minor version (`1.1.0`) when about
  a fifth of the app changed or it asks for something new. Bento never suggests a major version.
- When you check it, your AI drafts the release notes from the app's version notes and the difference
  between the published app and now, with no tools. You can change the notes and the number.
- It still goes through the same report, the AI review and your Publish. Nothing is published by itself.
  Your agent can publish only after [you say yes on a card](#from-app-studio-and-from-chat).

The same goes for an app you **installed** from the registry and then changed, whether you built it
on another machine or somebody else did:

- Your own listing (you installed it on this machine, or published it before Bento kept the record) is
  offered as its next version, the same way.
- Somebody else's listing can only be updated by them. Your changed copy is offered as **Publish your
  version**: a listing of your own, at `1.0.0`, under an address like `vedic-kundali-ada`. You can change
  the address before you publish.

![App Studio's bar on an app installed from somebody else and changed: Publish your version](screenshots/studio-publish-your-version.png)

From a terminal, `bento registry outdated` lists them.

### Updates to what you installed

Anything installed from the registry (an app, a skill, a tool, a soul or an agent) remembers its listing,
its version and what it became here. A little after Bento starts and then every six hours, Bento asks the
registry about all of them, one query per kind (each account for its own). When a newer version is out:

- you get a toast once, and a line in the Store (on the Starter apps tab and in Browse → **Updates for what you
  installed**), with the kind beside the name;
- **What changed** shows the notes of every version since yours, and anything an app now asks for that it
  didn't before;
- **Update** downloads it and checks it like any install, then shows its own screen: an app's permissions
  (it goes into the same app, so the app's data stays), a skill's new text, a tool's new command. Nothing
  changes until you press the button on that screen;
- **Update all** does the same for each waiting update in turn, with **Skip this one** between them;
- **Not now** skips that version. The next version is offered again.

An update only replaces what that listing installed here. A skill or tool of your own that happens to have
the same name is left alone and the update says so. An updated tool keeps the keys you filled in, gains
empty boxes for any new ones, and is switched off again, because what it runs may have changed. An agent's
new version opens the fork preview, which adds what it has that you don't and leaves the rest as it is.

![Store → Browse: updates for an app, a skill and a tool, with Update all](screenshots/registry-updates-all.png)

If the registry doesn't answer, Bento tries again later and says so only in the Store. In a terminal,
`bento registry updates` looks now, `bento registry update KIND/NAME` (or `all`) updates a skill, soul or
tool after showing it and asking you to type `update`, and `bento registry dismiss KIND/NAME` skips the
waiting version. Apps and agents update in the desktop, where they show what they may do.

## Registries you add

Beside the Bento Registry you can add your own: a GitHub repository, or any https address that serves a
`bento-registry.json`. In Store → Browse, press **＋ Add a registry**, type `owner/repo` (or
`owner/repo@branch`, or the address), and tick that you understand. Then pick it from the row of
registries to browse it.

**Bento doesn't check a registry you add.** Whoever controls it decides what it lists and can change it.
What Bento still does, on this machine, for everything you get from it:

- a GitHub registry is read at one commit (the branch is turned into its commit first), so the list and
  the file you download come from the same moment, and the commit is shown;
- the file's hash must match the list, and when the list carries a signature it must match too;
- the file is read for secrets and personal details, an app's code is scanned, and it goes through the
  same screens as anything else (an app's permissions, an agent's fork preview, a skill's text, a tool's
  command, switched off);
- the publisher is remembered on first install. A later version signed by another key, or the same name
  arriving from a different registry, is flagged.

Updates for what you installed from a registry come from that registry. Removing a registry keeps what you
installed from it; it just stops hearing of updates.

![Store → Browse with a registry you added: the warning, the commit it was read at, signed listings](screenshots/registry-sources.png)

### A private registry

A company can keep its own registry where outsiders can't read it. Two things make that work:

- **A sign-in.** Paste the registry's token in the form's sign-in box (for a private GitHub repository,
  a token that can read it). Bento keeps it in your vault, sends it only to that registry's own host
  (for GitHub, its API and raw-file hosts), and never shows it again. Removing the registry forgets it.
  A refused token is said in words: signed out, or not allowed to read that registry.
- **Your own network.** An address inside your company network (like `https://registry.office.lan`) is
  refused unless an admin ticks **It's on our own network**. Even then Bento won't read this machine
  itself or a cloud metadata address.

Everything else is the same as any registry you add: the hashes, signatures, scans and consent screens.

![Store → Browse → Add a registry: the sign-in box and, for an admin, the own-network tick](screenshots/registry-private.png)

From a terminal: `bento registry add-source WHERE --sign-in` asks for the token without showing it, and
`--own-network` is the tick.

### Making one

Put your package files in a folder (the same files `bento registry push` takes: an app's
`.agentapp.json`, a skill, a soul, a tool or an agent bundle), then:

```
bento registry index FOLDER --name "Your tools" --sign
```

It writes `FOLDER/bento-registry.json`, one listing per thing at its newest version (a version in the file
name, like `invoice-reader-1.1.0.json`, is the version). `--sign` signs each file with this machine's
registry key, so people who add your registry can tell a changed file from yours. A file carrying a
credential is refused. Push the folder to GitHub, and anyone can add it with `owner/repo`.

From a terminal: `bento registry sources`, `bento registry add-source owner/repo` (it shows the warning and
asks you to type `add`), `bento registry browse --source ID`, `bento registry get KIND/NAME --source ID`,
and `bento registry remove-source ID`.

## Bento's own apps

Five productivity apps are published as **bentoboxos**, the name of
[bentoboxos.com](https://bentoboxos.com): Focus Sessions, Habit Tracker, Kanban Board,
Meeting Notes and Daily Planner. Each has a widget view, keeps its data in the app's own store,
has an AI feature (a session plan, a habit coach, tasks typed in plain words, meeting minutes,
a drafted day) and the ✦ assistant. In the Store their listings carry a **✓ bentoboxos** mark.

![Kanban Board: a task typed in plain words, a card broken into steps, and what to do next](screenshots/sample-kanban-board.png)

On the registry each of them carries its own icon and pictures of it running, beside listings from other publishers:

![Registry cards on bentoboxos.com: Daily Planner by bentoboxos with its calendar icon, beside a skill, an agent and a dataset from other publishers](screenshots/registry-cards-icons.png)

Their source is in `agentos/sampleapps`, and their packages are in `registry/apps`, so you can
also install one from the file through **Store → Add your own**. From a terminal:

```
bento studio samples          # what they are, and whether each passes the checks
bento studio samples build    # rebuild the packages after changing an app
```

### Publishing them as bentoboxos

The name **bentoboxos** is kept for the registry's admins (along with a few others that read as
Bento itself, such as `bento`), so only an admin's account can take it. On the machine that publishes:

```
bento registry login you@example.com
bento registry handle bentoboxos
bento registry register "Bento release machine"
bento registry push app registry/apps/focus-sessions/focus-sessions.agentapp.json --version 1.0.0
bento registry push app registry/apps/habit-tracker/habit-tracker.agentapp.json --version 1.0.0
bento registry push app registry/apps/kanban-board/kanban-board.agentapp.json --version 1.0.0
bento registry push app registry/apps/meeting-notes/meeting-notes.agentapp.json --version 1.0.0
bento registry push app registry/apps/daily-planner/daily-planner.agentapp.json --version 1.0.0
```

Each push shows the report first and asks you to type `publish`. Without `--summary`, an app's
listing takes the sample's own one line (any other app takes the first sentence of its
description).

## What the registry checks

The registry is a Supabase project. Its server code lives with the website, in the
`bento-box-os-com` repo under `supabase/`; Bento holds only the client. Reading is open to anyone through
row-level security. Every write that matters goes through one function, `publish`, which checks
again, whatever the Bento said:

- the person is signed in and has a publisher name;
- the signing key belongs to a machine registered to that person and not revoked;
- the signature matches every byte;
- the file's format matches its kind;
- nothing in it looks like a credential (the same rules as `agentbundle._LEAK_RULES`; a test fails
  if the two lists differ);
- the version is newer than every published one;
- at most 10 publishes an hour and 30 a day per account, 2 MB a file.

A listing reported by three people is hidden until somebody looks at it. Downloads are counted once
per address, per version, per day; only a salted hash of the address is kept, for that day.

## Machines and keys

- **Stop this machine publishing** (`bento registry revoke`) marks its key revoked. What it already
  published stays signed by it, and an installing Bento says the key was revoked since.
- `bento registry register --new-key` retires the old key and registers a new one.
- An account can register up to 10 machines.
- **Sign out** forgets the session. The registry session's refresh token is kept in the vault,
  never in a file.

On a machine with accounts, each account signs in with its own email and keeps its own key in its
own home. From a terminal, `bento registry` acts as the machine's own home.

## Trying it without the registry

`packaging/dev/registry-reel/hub.py` is a stand-in registry that answers the same paths on this
machine. It lists the five apps, a few of Bento's own skills, its soul and two MCP servers, all
signed with a key made for that run. Point a Bento at it with
`AGENTOS_REGISTRY_BASE=http://127.0.0.1:9471`. The registry reel was filmed against it
(`packaging/dev/registry-reel/film.py`).

## Setting up the registry project

The migrations, the two functions and the one-time project settings are in the website repo
(`bento-box-os-com`, `supabase/` and its README), with the people who run the registry. Nobody
using Bento needs them.

An admin's account (in `public.admins`) can see and unhide reported listings, and is the only one
that can take a reserved publisher name such as `bentoboxos`.


## From App Studio and from chat

Right-click an app (App Studio's list or tabs, the desktop, the wall, the dock) and choose
**Publish to the Bento Registry…**. In chat, ask for it: the agent's `open_registry` opens the
publish card, or the catalogue with a search, on your screen.

From any chat, Telegram and WhatsApp included, your agent can also do it itself, with your yes:

- **Search** the Bento Registry or a registry you added.
- **Check** a listing: it downloads it and checks it here (the hash, the publisher's signature and
  pinned key, the licence, and a fresh scan for secrets and what it asks for). Checking installs nothing.
- **Look for updates** to what you installed, then check each new version before taking it.
- **Prepare** something of yours: it builds the package and runs the same report as the publish card,
  an app's AI review included. Nothing is sent.
- **Publish** or **install**: an approval card shows you the check it just ran, word for word, every
  time and at every autonomy level. Approving a publish is your yes to any personal details it lists.
  An app or an agent is never installed from a chat: its consent screen opens on your desktop, because
  that is where its permissions are granted.

Your agent's specialists, missions, apps and linked teams can't publish or install at all.

When the check before publishing finds something in an app (a note from the scan, a personal detail, a
concern from the AI review), **Fix these in App Studio** opens the app with those findings in its
Problems tab, under "From the registry check", each with its line. Fix it asks the builder for one;
Fix all of these asks for all of them in one change. Check it again in the Store afterwards.

![The publish report with Fix these in App Studio](screenshots/registry-fix-in-studio.png)

![App Studio's Problems tab with the registry check's findings](screenshots/studio-registry-problems.png)

Before building a new app, App Studio and your agent look here first and offer what fits
(`/api/store/registry/similar`, which ranks listings by how many of the request's words they
name). See [Building apps](building-apps.md#get-one-ready-made-first).

![From Telegram: the agent checks a skill and installs it, then prepares one of yours and publishes it, each on a card showing the check](screenshots/registry-from-telegram.png)

## Bento's terms go with every listing

Your disclaimer is yours to write. Bento's own clause (Bento checks for secrets and has an AI
read it, but doesn't write, test or warrant anything listed, and isn't liable for it) is added
beside it in every package and printed on every listing page, whatever your text says. A
disclaimer that says Bento is liable for a listing or warrants it is refused at the check.


## Companies

A whole company can be shared: its departments, the people in each with their personas, tools and
faces, who reports to whom, each department's kit, its objective and the missions and to-dos it
made, and how its office looks (the style, 3D or flat, the town and its setting, the decor, the
pet). Choose **Company** on the publish card, or at a terminal:

    bento registry push company "Northwind Labs" --licence Apache-2.0 --person sales-lead=Proprietary

**The company has a licence, and so does every person in it.** Each person takes the company's
licence unless you choose another for them under **Each person's licence**. The check lists who goes
with it under which licence, and says when somebody is under stricter terms than the company. All of
it goes inside the signed package. Memories, chats, models, folders, executors and permissions never
go; skills only as the kit's own, which every Bento already has.

![Publishing a company: the company's licence and each person's own](screenshots/registry-company-publish-phone.png)

**Getting a company** shows the office it comes with, drawn in its own colours, every department in
its colour, every person with their face, title and licence, and its missions:

![Getting Sunrise Bakery: its cozy canal-town office, its departments and each person's licence](screenshots/registry-company-get.png)

Adding it, after you tick that you'll use them under their licences:

- makes it a **new company** and opens it. The company you had open is kept whole, as with
  **New company**; a second copy of the same listing becomes "Sunrise Bakery 2";
- gives anybody whose name is already used here the company's name on theirs (`sales-lead` becomes
  `sales-lead-sunrise`), so none of your own agents ever joins someone else's company;
- lands its desks and missions **switched off**, holding no permissions, and writes nothing about who
  may ask whom. Switching them on is yours, in the Company panel, as for any company;
- reads every field through the same checks a company plan made here goes through. A tool outside
  what a department may have, a blazer (it's your agent's), a person called `auditor`, an office
  style that doesn't exist or a licence off the list is left out and named on the screen.

`bento registry get company/sunrise-bakery` shows the same thing at a terminal and asks you to type
`add`. From a chat, your agent can find and check a company, but adding one opens this screen on
your desktop.

![The check of a published company, with each person's licence](screenshots/registry-company-licences.png)

The registry itself needs its update for companies (the `company` kind in its listings, and
`bento-company/1` in its publish function's format check) before it can take one. The stand-in registry in `packaging/dev/registry-reel/hub.py` already
lists Sunrise Bakery and takes a company publish.

## Scenes

A scene is a World you designed: the setting, how it looks (the hour, the weather, the colours,
what it shows, what your team wears), the feelings it has names for, how agents grow in it and the
question it asks you. Every part is a choice from lists Bento already draws, so a scene is data.
Nothing in it runs.

**Publishing one.** In the World's menu, each world you built has a **⇪** on its row. It opens the
publish card on Scene with that world chosen. Or choose **Scene** on the card yourself, or at a
terminal:

    bento registry push scene night-bakery --licence MIT

A built-in world is Bento's and can't be published as it is. Design its scene first (it then goes
out as "Lantern Canal, redesigned"), or build a world of your own. Only the scene travels. What
happened in it on your machine (feelings, growth, what you answered) stays there.

![The World's list with Night Bakery, a world of your own, and its publish and delete buttons](screenshots/scene-world-menu-desk.png)

![The check of a scene before publishing: the setting, the look and the feelings it names, in words](screenshots/scene-publish-report-desk.png)

**Getting one** shows what it is in words, with a strip of its own colours:

![Getting the scene Snow Lanterns: a canal town at night in snow with blue lights, and the feelings it names](screenshots/scene-get-desk.png)

Adding it:

- puts it in the World's list as a **new world**. A world of yours with the same name is kept, and
  the new one arrives as "Snow Lanterns 2";
- opens nothing by itself. **Open it on this desktop** switches the desktop to the World scene on
  that world;
- reads every field through the checks a world built here goes through. A setting, a prop, an
  expression or a field this Bento can't draw is left out and named on the screen;
- an update replaces only the world that listing made here, and keeps what happened in it.

![The desktop on the World scene showing Snow Lanterns after pressing Open it on this desktop](screenshots/scene-opened-desk.png)

`bento registry get scene/snow-lanterns` shows the same thing at a terminal and asks you to type
`add`. A company can open on it: see [A scene and a theme of its own](company.md#a-scene-and-a-theme-of-its-own).

![On a 390px phone, the scene's card in Store, Registry with Add the scene](screenshots/scene-get-phone.png)

The registry itself needs its update for scenes (the `scene` kind in its listings, and
`bento-scene/1` in its publish function's format check) before it can take one. Until then a
scene travels through a registry you add (`bento registry index` reads the kind), and the stand-in
registry in `packaging/dev/registry-reel/hub.py` lists Snow Lanterns and takes a scene publish.

## Datasets

A Train dataset can be published like an app, with up to eight tags (training, stage, reports,
devices…). Nobody can check data the way a scan checks code, so a dataset carries what its
publisher **claims** about it, asked one by one on the card (or at the terminal by
`bento registry push dataset ID`) and signed with the rows:

- where it came from: written or collected by you, written by an AI (which model), taken from a
  public dataset (which, under which licence), recorded by devices, or a mix;
- whether it holds personal data, and if so that it was removed or shared with consent;
- how it was checked: by hand, spot-checked or not;
- the licence you share it under, what it's for, what it doesn't do well;
- that you have the right to share it under that licence.

Nothing is published until every claim is answered. A licence must fit its source:
share-alike stays share-alike, non-commercial stays non-commercial, credit stays credited, and a
source whose licence isn't known can't be republished. "No personal data" is checked against the
rows, and an email address or phone number in them stops the publish. The registry checks the
claims again on its side.

![A dataset's claims asked on the publish card: where it came from, personal data, the licence and tags](screenshots/registry-dataset-claims.png)

Getting a dataset shows the claims as the publisher's words, a few rows, the disclaimer and
Bento's terms, and asks you to accept its licence before it is added to Train.

## Reel styles

A look you made for reels can be published and installed like anything else. Press **Publish to the registry** on it (Stage → Reels), or
`bento registry push reel "Slow Tide" --licence MIT`. The package is choices from the lists Bento draws with, plus the lines of the newest reel you made in it,
as something to start from. Your pictures, clips, songs, and the name it's signed with don't go. The check says so in words before anything is sent.

![Getting a reel style: it plays on its own card, with what it is like in words](screenshots/registry-reel-style.png)

Getting one puts it with your looks in the Reels room under its own name (with a number if you have one by that name), and gives you its reel to open. An
update replaces only the one that listing gave you, and keeps what you called it. `bento registry get reel/seaside-postcard` does the same at a terminal.

The registry itself needs its update for this kind (`reel` in its listings, and `bento-reel/1` in its publish function's format check) before it can take one.
Until then a style travels through a registry you add, and the stand-in registry in `packaging/dev/registry-reel/hub.py` lists Seaside Postcard.

## Towns and looks

A town, or only its look, can be published and installed like anything else. In the Town press **Towns**, then
**Find more in the registry**. Installing one puts it on your Towns list; the town you are in stays as it is until
you open it. A look keeps everything you built. Neither carries a department, a person or any work.

![The registry filtered to towns, opened from the Towns list, each to look at and add to your list](screenshots/towns-registry.png)
