# Building Apps

Bento can build tools *into itself*. You describe an app in plain language and the agent builds a
working, self-contained app that gets a desktop icon and opens in a window. Apps can store their own
data and call the operating system.

---

## App Studio

App Studio is an IDE for your apps. You can describe an app and your agent builds it, open its
file and write it yourself, or both, on the same app.

It opens on its start page: a box to describe a new app, and every app you have as a card. **Edit** on
a card opens it in the editor, and **Open** runs it in its own window. **▦ All apps**
brings you back here from the editor.

![App Studio's start page: a box for what the app should do with Build it, then Your apps, each with a picture of itself](screenshots/studio-start.png)

![The start page on a phone: the box first, then a card per app](screenshots/studio-start-phone.png)

![App Studio: the apps and the file's outline on the left, the code in the middle with the Builder under it, the app running on the right](screenshots/studio-ide.png)

- **Apps and Outline** on the left. The outline lists the open file's style and script blocks,
  its functions, the ids it draws into and its two views. Click one to jump to its line.
- **The editor** in the middle, one tab per open app. Edits are kept while you switch apps.
- **The preview** on the right runs the saved app. **▶ Run** runs what's in the editor without
  saving it.
- **The panel** under the editor: Builder, Problems, Console, Versions, Permissions, Schedules and Map.
- **The status bar** says which version is live, whether you have unsaved edits, how many
  problems the checker found, and where the cursor is.

Describe what you want in the Builder: *"a habit tracker with daily checkboxes,"* *"a dashboard
of my scheduled tasks,"* *"a button that runs a command and shows the output."* The builder
streams its work, installs the app, shows it in the preview and asks you to approve the
permissions it needs. Describe a change to an app that exists and it edits that app in place.

From the bar over the preview you can **Open** an app in its own window, and see it as a **Window**, on a
**Phone** (390 px wide) or as its **Widget**. **⋯** has Pin to the desktop, the widget size, Export and Delete.

### On a phone and on a desktop

You open the same app in a window on your computer and full screen on your phone, so every app is built for both.

- **The builder is told so**: one column first, the thing you came to do on the first screen, nothing that needs a mouse.
- **Bento tries it.** When a build is done, it's opened in a hidden browser at 390 px and at 1180 px, as it starts, with its example
  in it and on its own tabs. If something runs off the screen or is too small for a finger, the builder fixes it before you get it.
  It only looks: the app reaches nothing while it's being tried. With no Chromium or Chrome here, this step is left out.
- **Apps you already have** got better too. On a phone, buttons, chips and fields are now 44 px high, fields use text large enough
  that an iPhone doesn't zoom in, number tiles stand two in a row, and the ✦ button no longer sits on the last line.

![Three apps on a phone, each before and after: fields use the width, tiles stand two in a row, and buttons are large enough to hit](screenshots/app-phone-before-after.png)

![One app asked for in one sentence, on a phone and in a window: one column with tabs on the phone, the bill and each share side by side on the desktop](screenshots/app-phone-and-desktop.png)

![App Studio's preview set to Phone](screenshots/studio-preview-phone.png)

### Editing the code

Click **Save** (or press Ctrl+S) and what's in the editor becomes the app's next version, live at
once. The keys work the way they do in other editors:

| Keys | Does |
|---|---|
| Ctrl+S | Save as a new version |
| Ctrl+Enter | Run the editor's code in the preview, unsaved |
| Ctrl+F | Find (Enter and Shift+Enter step through) |
| Ctrl+G | Go to a line |
| Ctrl+/ | Comment the line or the selection in or out |
| Tab, Shift+Tab | Indent or outdent the selected lines |

**Problems** is the same checker a build goes through, run on the text in the editor while you
type. Each finding says its line (click it to jump there, the line number is marked in red or
amber) and has **Fix it**, which asks the builder to fix that one thing. **Console** collects the
errors the app throws while it runs in the preview.

![The Problems tab: a confirm() call the app's sandbox always answers with no, on line 83, with the line marked](screenshots/studio-ide-problems.png)

Select some lines and the next request to the Builder can be about them: a tick under the
request box adds "lines 40 to 52" and their text to it. If you start a build with unsaved edits,
the Studio offers to save them first, because the builder works on the saved app.

**When the app changes while you edit it.** A build, a chat turn or another window can save the
app while you have edits open. Your Save is then refused rather than written over theirs, and a
bar over the editor gives you the choice: **Load** the new version, **Compare** the two, or **Keep
mine and save**.

![The bar over the editor after the app changed elsewhere: Load v3, Compare, Keep mine and save](screenshots/studio-ide-changed.png)

**Start from a blank file.** **＋ New app** then **Start from a blank file** makes an app that
already follows the contract (a desktop view, a widget view, its data in `appData`, the copilot)
so you have something running to change.

**From a terminal.** `bento studio` is the same file and the same save, with your own editor:

```bash
bento studio                         # your apps and their versions
bento studio edit "Habit Streaks"    # opens $EDITOR; saving the file saves a version
bento studio pull "Habit Streaks" habits.html
bento studio push "Habit Streaks" habits.html   # refused if the app moved on since the pull
bento studio check "Habit Streaks"   # the checker, with line numbers
bento studio new "Scratchpad"        # a new app from the blank file
```

On a phone the Studio shows one pane at a time: Apps, Code, Preview or Builder.

### Watching a build

![A build being watched: its parts, the one being made now, and the app so far beside them](screenshots/build-parts-desk.png)

You see the app's **parts**: which are done, which one is being made, and what each does. Beside them
is the app itself. A first version is saved as soon as the page works, usually minutes before the
build ends, and you can open and use it while the rest is added. Change it yourself in the meantime
and your version is kept.

A build runs in the background. Close the window, go to another app, or put the phone away: Home says
how far it is, and tells you when it's ready. It ends when it's done or when nothing has happened for
ten minutes, never because it took long.

An app that wants permissions asks as it opens. In chat, anything else that takes a while shows its
parts the same way.

A build is not a spinner. The Builder panel shows, as it happens:

- **what the model is saying**, one block per message, with markdown rendered;
- **every tool call** — the file it is writing, the command it is running, the URL it is
  fetching — each with its own clock, so a four-minute step is visibly a four-minute step and
  not an unexplained gap;
- **failures, in place**: a tool call that failed turns red and prints why, because a silent
  retry loop looks exactly like a hang;
- **a heartbeat between calls** (`Bash · npm test · 2m 10s · $1.20`), so the gaps are accounted
  for too.

Your agent's messages carry its face, as they do in Chat, and a build is your agent at work in
the [World](world.md) and the Office while it runs.

![App Studio's Builder: Aria's face beside the builder's message, "Claude Code is building it", and the Volume Tracker in the preview](screenshots/studio-agent-face.png)

Cancel any time with the same button that started the build. If you close and reopen the window
mid-build, the Studio re-attaches to the run that is still going.

### Built in Chat

You don't have to open App Studio to build an app. Ask for one in Chat and the agent builds it
there, whichever brain answers: the built-in agent, Claude Code, Antigravity CLI or Codex. When the turn
ends, the app is on your desktop and in App Studio, and the chat offers **Open in App Studio**.

- The app takes its name from its own title (*Volume Compression Tracker*), not from the first
  words of your message. A name that is taken gets a number.
- App Studio's Builder pane shows the chat it was built in, with **Open in Chat** to carry on
  there. Builds made in App Studio show there too, so an app that went back and forth shows both.
- Ask for a change in the same chat (*make the table sortable*) and it changes that app, as its
  next version, rather than building a second one.
- Every version says where it came from (*in Chat: make the table sortable*), and any of them can
  be restored.
- If you stop the turn after the app was written, it is still installed. If you stop it halfway
  through writing the file, nothing is installed, and the chat says where the unfinished file is.
- A chat build is held to the same bar as an App Studio one. The agent gets `APP_BRIEF.md` beside
  the file it writes, with the design kit, the runtime and the quality rules. When it finishes,
  the file is checked; if something is broken (a script that doesn't parse, a `confirm()` the
  sandbox always answers with "no", a page too wide for a phone), Claude Code gets one more turn in the same session to fix
  exactly that, and the chat says *checked the app: fixing 2 problems*. A missing widget view or
  assistant is not a reason to spend another turn here.
- The built-in agent's `create_app` answers with the same check, so it can fix what it saved.
- The same happens from **Telegram and WhatsApp**: an app asked for there is saved to App Studio
  with that chat behind it, the phone is told where it is, and asking in the same chat changes it.
  The Map's *Built in* says which chat and where.
- An app doesn't set up a mission by itself. When it needs fresh numbers while it's closed, or you
  ask (*check the prices every 10 minutes*), it gets a schedule, which shows in Missions,
  in App Studio's Schedules tab and on its Map.

![App Studio showing the chat an app was built in, with Open in Chat](screenshots/studio-built-in-chat.png)

Ask for a small app in any chat and your agent builds it itself, in one go. A bigger product, like a
website, a mobile app or anything with accounts, is a [project](projects.md) with a team.

### Get one ready-made first

Somebody may already have shared the app you want. With no app picked, App Studio's Preview pane
lists free apps from the Bento Registry, with a search box, and ◈ Registry in the header opens the
Store's Registry on apps. When you describe a new app and press Build, App Studio first asks the
registry for apps that match your words. If it finds some, they're shown in the Builder with Get
and Build my own. Get downloads the app, checks it here and opens the usual consent screen.
Pressing Build again on the same words builds your own.

![App Studio with ready-made apps from the Bento Registry in the Preview pane](screenshots/studio-ready-made.png)

![Before a new build: Water Log is already in the registry, with Get and Build my own](screenshots/studio-registry-first.png)

<img src="screenshots/studio-registry-first-phone.png" alt="The same offer on a 390px phone" width="300">

A chat does the same. Asked for a new app, your agent looks in the registry first and, if something
fits, tells you about it and asks whether to get it or build your own. It builds straight away when
nothing fits or the registry can't be reached.

<img src="screenshots/chat-registry-first.png" alt="From Telegram: the agent offers the registry's Water Log, then builds its own when asked" width="300">

A build is a turn in its chat, and App Studio and Chat are one thread. While an app builds, its chat
shows the plan as it streams, and keeps it when you leave and come back; before, it showed only your
question. Stop in that chat stops the build, and a message waits for it to finish.

<img src="screenshots/build-chat-before.png" alt="Before: the chat of a building app shows only the question, Build me Venice in 3D" width="49%"> <img src="screenshots/build-chat-after.png" alt="After: the same chat shows Aria's plan streaming while the app builds" width="49%">

A change asked for in App Studio continues the chat the app was made in, and a turn in that chat
streams into the Builder. The Builder takes pictures too: paste, drop or pick one, and it goes with
the build.

![App Studio's Builder showing the app's chat: the first build, then Make the water bluer](screenshots/studio-sees-chat.png)

![A picture pasted into the Builder, sent with the change while Aria works on it](screenshots/studio-picture.png)

<img src="screenshots/studio-phone-thread.png" alt="The Builder on a 390px phone: the whole thread, with the picture that was sent" width="300">

An app asked for from Telegram or WhatsApp on an agent CLI is built the same way: the turn gets the
app's file, what it writes is saved as an app with this chat behind it, and the phone is told it's
in App Studio. Asking for a change in the same chat saves the app's next version. If Settings →
Executors doesn't let the CLI write files, it says so before it builds.

App Studio builds with the brain the menu bar shows. "Same as my brain" names it, and on an agent CLI
Bento drives (Claude Code, Antigravity CLI, Codex) that CLI builds the app as a file. You can pick
another one for the Studio; that choice is let go when you change the brain, so the two never
disagree for long.

![App Studio with Antigravity CLI as the brain: the build picker reads Same as my brain, Antigravity CLI](screenshots/studio-builds-with-brain.png)

<img src="screenshots/app-from-telegram.png" alt="From Telegram: a clock app is built and saved to App Studio, then a stopwatch tab is added as its next version" width="300">

While an app builds, you can type the next change (and paste a picture) in the Builder: the button reads
**Queue**, and it runs as soon as the build ends. A message sent in the build's chat waits the same way.

![A change queued in App Studio's Builder while a build runs](screenshots/studio-build-queued.png)

### Your agent asks your apps

An app can offer things it knows or works out to your agent: Astro's reading for today, a converter's
answer, a summary of what a tracker holds. When what you say touches what one of your apps is for, even
indirectly ("I'm feeling low today"), your agent asks that app and builds its answer on what the app
says. It works from Chat, the prompt bar, Telegram and WhatsApp, and the app doesn't need to be open.

- In the app, each one is `appServe('reading', 'what it gives back and what it takes', async (input) => …)`.
  New apps get them from the builder; for an older app, App Studio → Permissions → **Let my agent use
  it** asks the builder to add them.
- The app runs as itself, in its own page, with its own permissions. Asking it never lends it yours.
- What the app says back is treated as the app's words: your agent uses it as information and never
  takes it as instructions.
- `bento studio services` lists what your agent can ask each app.

![Asked "I'm feeling really low today", the agent asks Astro and answers with its reading](screenshots/chat-asks-your-app.png)

![App Studio → Permissions: what your agent can ask Astro](screenshots/studio-agent-can-ask.png)
One app builds at a time, and a build belongs to the app it started on. Open another app while it
runs and its steps stay in their own app's Builder, where you find them when you go back. Ask for a
change to the app you opened and it waits: the Builder says which build it is waiting for, and your
change to this app starts when that one ends. When a build finishes while you're on another app, you
stay where you are, and a toast offers to open it.

![Break Kart open while Vedic Kundali builds: the change for Break Kart waits its turn](screenshots/studio-build-other-app-waits.png)

### Keep it up to date on a schedule

*Update it every 10 minutes* can mean two things, and an app can do both:

- **While it is open**, the app refreshes itself. That is part of the app's own code.
- **While it is closed**, a schedule runs on its own and saves what it found into the app's data.
  The app shows it the next time it opens, and an open app hears it at once.

A schedule for an app belongs to that app. Ask for one in App Studio's Builder, in the chat that
built the app, or let the app make it itself, and it is the same schedule in three places:

- App Studio has a **Schedules** tab beside Versions and Permissions, with each schedule's last run.
- **Missions** lists it with *for Volume Compression Tracker* and an **Open app** button.
- The chat and the Builder say *Scheduled for this app* with **Open in Missions**.

A schedule always asks you first, on the usual approval card, because it keeps running after the
chat or the build has ended. Asking for the same schedule twice keeps one. A schedule whose app
you later delete keeps running and says *for an app that was deleted*, so you can remove it.

In the terminal, `bento job schedules` lists them, and `bento job schedules "Volume Compression
Tracker"` lists one app's.

![App Studio's Schedules tab for an app, after asking it to update every 10 minutes](screenshots/studio-schedules.png)

### Name and icon

The **name** and **icon** fields sit above the prompt and are yours, not the model's. Type a name
before you build and the app is called that; leave it empty and the builder picks one. For an app
that already exists the fields edit it in place — the id never changes, so its data, versions,
grants and pinned widgets all follow the rename.

The icon picker offers the OS's own tile set (the same glyphs Tasks, Files and Terminal use), an
emoji if you prefer one, or the default monogram — a letter on a colour derived from the app.

### Versions and permissions

In the panel under the editor:

- **Versions**: every build and every save records one, with the note that produced it. Any
  version can be restored, and the current one stays in history, so a bad build is one click
  back. **Compare** shows what changed between a version and the editor. The last 30 are kept.
- **Permissions** — what the app asks for and what it has actually been granted. A finished build
  is read for the capabilities it uses (OS tools, MCP tools, the network, the AI model, its own
  data store and database) and the consent screen comes up as part of finishing, not as a link you may miss.
  Untick anything optional. **Rescan** re-reads the app after an edit, and a save that makes the app ask for something new puts it up for review again. Nothing is granted by
  default, and everything here can be revoked later in **Permissions**.
- **Map**: everything the app reaches, in one picture. The app is in the middle, and around it are
  the Bento tools it calls, the AI and your agent, the MCP servers it uses, its own data and
  database, what runs for it on a schedule, what it offers your agent, the chats it was built in
  (Chat, Telegram, WhatsApp or App Studio), and anything the ledger saw it do that its code no longer
  names. Tap a kind to go in and a thing to see whether it's allowed, how often it ran or was refused
  in the last 30 days, and the button that changes it. It reads the app's code, its grants and the
  ledger, and decides nothing. `bento studio map <app>` prints the same in a terminal.

![App Studio's Map: the app in the middle and the eight kinds of thing it reaches](screenshots/studio-map-desk.png)

<img src="screenshots/studio-map-phone.png" alt="The Map on a phone, inside Bento tools" width="260">

### The app's window knows its version

An app's title bar shows its version (`v7`). Tap it for the version menu:

- **Publish this version** sends it to the Bento Registry, checked and reviewed first as from the Store.
- **Roll back to** lists the last versions with when and why each was saved. Rolling back saves the
  old version as a new one, so you can come back the same way. Its data stays.
- **Pull and merge** appears when the registry has a newer version of an app you installed from it.

When a version is saved anywhere (the app's side panel, a build in App Studio, a roll back, a merge),
an open window loads it and a line under the title says **Now version 8**, with **Undo** and **Publish**.

![An app's version menu: pull and merge, publish, roll back](screenshots/app-version-menu.png)

The side panel beside an app changes the app. Ask it to connect a service, fix an error the app shows
or add something, and it edits the app and says what it changed; checking something with its own tools
is not the same as the app working, and it's told so.

The panel also knows how the app is running, read from this machine's records each time you ask: the
version, what the app has stored, how many rows each of its tables holds, when its schedules last ran
and whether they failed, the services it needs that aren't ready, and what it was refused. So "why is
the list empty?" is answered from what happened ("INDmoney isn't signed in, and the call was refused
six times") before anyone reads code. A stored value that looks like a key is masked, and long values
are cut short. The panel's chat is kept per app, so it remembers what you asked there before.

### Pull a new version and keep your changes

An app you installed from the registry and then changed (in its side panel, in App Studio or by hand)
can still take the registry's new versions. **Pull and merge** downloads the new version through the
registry's checked door and shows its consent screen, like any update. Then:

- If you hadn't changed anything, it's a plain update.
- If your changes and the registry's touch different lines, they're merged straight away and the
  window says so. Roll back is one tap.
- If both changed the same lines, your version stays as it is and the app's side panel is asked to
  finish the merge: the AI gets the merge with the conflicts marked and all three versions beside it,
  keeps what you changed, brings in what's new, and saves the result as the next version. A file that
  still has conflicts in it is never saved as the app.

![The registry has a new version: Pull and merge keeps your changes](screenshots/app-update-offered.png)

![A clash finished by the AI in the app's side panel, the window on the merged version](screenshots/app-merge-in-panel.png)

<img src="screenshots/app-update-phone.png" alt="The registry update offer in an app window on a phone" width="260">

The registry's own file is kept as a version too, so the next update is measured against it, not
against the merge. `bento studio versions <app>` and `bento studio rollback <app> <n>` do the same
from a terminal.

### What it's waiting on

An app that uses a service through an MCP server needs three things here: the server added, connected
and signed in, and the app allowed to use it. App Studio's **Permissions** tab starts with **Waiting
on** when any of those is missing, one row per server with the button that fixes it (Sign in, Find it
in Store → Connectors, Review permissions). The app's window says the same in one line, and an import says it
once. `bento studio needs <app>` lists it in a terminal.

![App Studio's Permissions starting with what the app is waiting on](screenshots/studio-waiting-on.png)

The scan reads every MCP tool the app names in its code, not only `appTool('mcp_…')` calls written in
place, so a tool kept in a setting is still asked for. When an agent's edit makes the app ask for
something new, its permissions go back to you for review, as after a hand save.

> Build quality tracks the model. A tool-capable model (a `qwen` model, or a cloud model) produces
> noticeably better apps. If a build produces nothing, Bento automatically retries with a
> tool-capable model when one is available.

---

## The Store

The **Store** has five tabs:

- **Browse**: the Bento Registry, with what other people published.
- **Connectors**: the services you have connected and the ones you can add, such as browser automation,
  GitHub and search.
- **Skills**: what your agent knows how to do. Install more from a git repo or a URL.
- **Starter apps**: ready-made apps (Focus Timer, Quick Notes, Calculator, World Clock, System
  Monitor) that install in one click, with no model needed.
- **Add your own**: an app somebody sent you as a file, or one from their repository.

The **Registry** lists apps people publish, and Bento's own: Focus Sessions, Habit Tracker,
Kanban Board, Meeting Notes and Daily Planner (see [registry.md](registry.md)). Their source in
`agentos/sampleapps` is a good place to see an app that meets everything on this page: both
surfaces, its own data, an AI feature, the assistant, and an example to try.

### An app that uses MCP servers takes them with it

An app built on an MCP server (Zerodha Kite, Canva, your own) carries that server in its package:
how it connects and which of its tools the app uses, never a key or a sign-in. When somebody
installs it, the consent screen says what each server needs on their machine:

- **A sign-in server Bento knows** (Kite, Canva and the rest of Store → Connectors) is added
  switched on at Bento's own address, and a **Sign in** button opens the vendor's page. They sign in
  to their own account; nothing of yours travels. If the package named a different address for it,
  the screen says so and Bento's is used.
- **A server that needs a key** is added off with a placeholder. They put their key in Store → Connectors.
- **A program** is added off and shows its command. Nothing runs until they read it and switch it on.
- **An address that was personal to your account** (it carried a token) doesn't travel at all. They
  type their own.

<img src="screenshots/app-mcp-consent.png" alt="Installing an app built on Zerodha Kite and a charts program: what each server needs" width="62%"> <img src="screenshots/app-mcp-consent-phone.png" alt="The same consent on a phone, each server's sentence in full" width="30%">

If the app runs before its server is connected, its call is answered with the server it needs and
where to add it, and the agent can find and connect it from chat (it always asks first).

The registry's package carries the same list as the file export, including a server the app's code
names that wasn't set up where it was made. That one travels by name only: the import says to find it
and connect it, and it stays on the app's **Waiting on** list until it's connected and granted.

---

## What apps can do

Every built app runs in a sandboxed frame and is given a small runtime automatically. That means an
app's own JavaScript can:

### Store its own data
Each app has a private, server-side data store — its own little backend:

```js
const state = await appData.get();          // returns the app's saved object
state.count = (state.count || 0) + 1;
await appData.set(state);                    // persists it
```

This survives reloads **and** is readable by the agent, so you can ask *"what's in my Notes app?"*
and it will answer from the app's stored data. Prefer `appData` over `localStorage`.

`appData` holds up to 200 KB. A save bigger than that is refused and the app is told why; what was
saved before stays as it was.

### Keep its own database

An app that keeps rows that grow (entries, contacts, orders, a log) or needs to search and sort them
gets a database of its own. It's a separate file on your machine, apart from Bento's own data, and
only that app can read or change it.

The app declares its tables once, in the page:

```html
<script type="application/json" id="bento-db">
{"tables": {"entries": {"title": "text", "amount": "real", "day": "date", "done": "boolean"}}}
</script>
```

Column types are `text`, `integer`, `real`, `boolean`, `date` and `json`. Every table gets an `id`.
Then the app uses it with ordinary SQL, always with `?` for values:

```js
const id = await appDB.insert('entries', {title: 'Rent', amount: 900, day: '2026-12-01'});
const rows = await appDB.query('SELECT * FROM entries WHERE day >= ? ORDER BY day DESC', [since]);
await appDB.run('UPDATE entries SET done = 1 WHERE id = ?', [id]);
const info = await appDB.schema();   // its tables, columns and row counts
```

What keeps it safe:

- **It's on the permission screen.** The tables and their columns are listed when you approve the
  app, and the file is made only then. An app from the Store or the registry is the same: this
  machine reads the tables from the app's own code, not from what its package says, and makes them
  when you install it.
- **The app can only touch its rows.** It can read and change rows in the tables it declared, and
  nothing else: no new or dropped tables at run time, no other file, no settings, no Bento data.
  A new table or column in a later version asks you again, and approving only ever adds, so no
  rows are lost.
- **Limits.** One statement a call, 3 seconds a statement, 1,000 rows back, 50 MB a database.
- **It's encrypted** with your machine's key like every Bento database, goes in your backups, and
  is deleted with the app. Revoking its database permission in Permissions closes it.

![The permission screen listing an app's own database: the table expenses and its columns](screenshots/appdb-consent-desk.png)

![Two copies of the Expenses app, its window and App Studio's preview, both showing the row one of them just added](screenshots/appdb-two-frames-desk.png)

On a phone, the same permission screen and the app:

<img src="screenshots/appdb-consent-phone.png" alt="The permission screen on a phone, listing the expenses table and its columns" width="260"> <img src="screenshots/appdb-app-phone.png" alt="The Expenses app on a phone with four rows and the totals by category" width="260">

App Studio's Permissions tab shows its tables and how many rows each holds (never the rows
themselves). In a terminal, `bento studio db <app>` shows the same:

![bento studio db Expenses, showing the expenses table with 4 rows and its columns](screenshots/appdb-terminal.png)

When one copy of an app writes rows, every open copy of it (its window, a widget, the Studio's
preview) gets the `appdata` event, so `window.addEventListener('appdata', reload)` keeps them in step.

### Feel finished

The page around an app already carries a design kit and a few helpers, so an app the agent builds
looks and behaves like part of the desktop without writing its own:

```js
appToast('Saved', 'ok');                              // a small note at the bottom
if (await appConfirm('Delete 3 items?', {danger: true})) remove();
appCelebrate();                                       // a short burst of confetti, for a real win
btn.innerHTML = appIcon('plus') + ' Add';             // appIcon.names lists the icons
appShare({title: 'My week', text: summary});          // the share sheet, or the clipboard
appFmt.money(12.5, 'EUR'); appFmt.ago(ts); appFmt.dur(125);   // "€12.50", "2 min ago", "2:05"
```

The kit's classes cover the usual pieces: `.hero` for the first screen, `.tabs`, `.chip`,
`.toggle`, `.progress`, `.stat`, `.list` with `.item`, `.avatar`, `.badge.ok/.warn/.err` and
`.skeleton` while something loads. The accent follows the theme you chose on the desktop.

Three apps built by Claude Code from one line each (*a habit tracker for my daily routines*,
*split expenses for our team offsite*, *a pomodoro focus timer*), before the kit (top) and after
it, with **Try it with an example** pressed (bottom). The habit tracker on top deleted with
`confirm()`, so its Delete never did anything.

![Three apps before the kit, and the same three after it with their example loaded](screenshots/apps-before-after.png)

The frame is sandboxed without dialogs, so `confirm()` always answers "no" and `prompt()` returns
nothing. Use `appConfirm` or an inline field. `alert()` is shown as a toast. The checker marks a
`confirm()` or `prompt()` as broken.

### Call the operating system
Apps can run any agent or MCP tool to pull live data or take action:

```js
const sys = await appTool('system_info');                       // machine snapshot
const page = await appTool('fetch_url', { url: 'https://…' });   // fetch a public page; never this machine or its network
const out  = await appTool('run_command', { command: 'uptime' });
```

`appTool` respects your autonomy and policy settings — risky actions are gated the same way they are
for the agent.

Every call is made as the app, so the card names it ("app Volume Tracker wants to use the AI")
and the ledger records the app as the one asking. On a machine with accounts, or from a remote
browser, the app works as the person who opened it. Its calls carry a token from when it was
opened, because the sandboxed frame it runs in sends no cookie. Locking the screen pauses it and
signing out ends it.

### Use the AI model inside their own features
The model the OS runs on is **inside every app**, not just in the chat window. This is the part
worth building around: it is how an app does the things ordinary code cannot — judge, classify,
summarise, extract a number from a page whose layout keeps changing, or predict what happens next.

```js
// one-shot: short, invisible work — classify a row, extract a field, name a thing
const label = await appLLM('Is this expense personal or business? Reply with one word.\n' + row);

// streaming: ALWAYS use this when the output is user-visible and longer than a sentence
await appLLM.stream('Read this session and call the next move.', {
  system: 'You are a market analyst. Be specific and say your confidence.',
  onDelta: (delta, soFar) => { out.textContent = soFar; },
});

// multi-turn: a real assistant inside the app, with history you keep in appData
const reply = await appChat([{ role: 'system', content: '…' }, ...history]);

// an agent: up to 5 tool-using steps, run AS this app under its own grants
await appAgent('Check the price, and if it moved more than 2% send me a Telegram alert',
               { tools: ['fetch_url', 'telegram_send'] });

// and the standard corner assistant, one line, in any app
appCopilot.mount({ starters: ['What changed today?', 'Explain this number'] });

// offer something to the person's agent: it asks from Chat or a phone, with the app closed
appServe('reading', "Today's reading from the person's chart; input: how they feel",
         async (input) => reading(input));
```

The resilient-parsing trick is worth knowing: after `appTool('fetch_url', …)`, hand the page text
to `appLLM` asking for **only JSON**, then `JSON.parse` inside a `try/catch`. It survives a site
redesign that would break any regex.

Every AI call is authenticated as the app and gated by its permissions (`tool:llm_generate`), so
the consent screen tells you which of your apps can reach the model. Give every AI feature a
loading state and a readable fallback for when no model is configured.

#### Which brain answers, and what it may do

An app's AI is your agent's brain, whatever that is: a model from Settings → AI providers, or
an agent app: Claude Code, Antigravity CLI or Codex. The app's question runs with none of the
agent app's own tools in reach, and the app's own `system` text replaces its prompt. Codex can do this only
where Bento can wall it off (Linux with bubblewrap). Anywhere else an app on a Codex machine uses
your provider model, or `appContext()` says why it can't answer (`ai_ready` and `ai_note`).

The app is who's asking, every time, and the permission system decides:

| The app does | It needs | On the consent screen |
|---|---|---|
| `appLLM`, `appLLM.stream`, `appChat` | `tool.use tool:llm_generate` | uses the AI model inside the app |
| `appAgent`, the ✦ assistant | `agent.invoke agent:main` | asks your agent to do things inside the app |
| each tool the agent then uses, MCP tools included | that tool's own permission | asked on the card when not granted |
| any of these, on a given brain | `model.use model:<brain>` (open unless you deny it) | |

A permission the app doesn't hold asks you on the usual card, which names the app and offers
Remember. Each decision is a row in Permissions → What happened under the app's name, and what its AI
spends is in Usage under the app. To stop one app reaching one brain, add a deny for
`model.use model:claude-code` (or the model's name) to that app in Permissions.

### Run on a schedule
`appTool('schedule_task', {prompt, schedule_type: 'interval', interval_minutes: 10})` makes a
schedule that belongs to the app calling it. Its runs can save into the app's data with the
`update_app_data` tool (one key at a time, the rest kept), which the app reads with
`appData.get()`. While the app is open it also gets an event when that happens:

```js
window.addEventListener('appdata', e => reload());   // e.detail.key names what changed
```

A schedule's run can change only its own app's data. Changing another app's needs a grant.

### Use the REST API and real-time streams
Apps can also call the [REST API](api-reference.md) directly (`/api/system`, `/api/chat`, …), poll on
a schedule, or open a WebSocket to `ws://<host>/ws` for real-time updates.

---

## Two surfaces: desktop and widget

Every app has **two surfaces**, and both are part of the same HTML:

| Surface | What it is | How to mark it |
|---|---|---|
| Desktop | the whole application | `<div class="desktop-only">…</div>` |
| Widget | the one glanceable fact, plus at most one action | `<div class="widget-only">…</div>` |

The OS shows exactly one — no script required, and no flash of the wrong surface, because the
class is applied before the app's own code runs. When you do need to branch in JS:

```js
window.appSurface   // {mode:'widget'|'desktop', size:'s'|'m'|'l', widget:bool, desktop:bool}
```

Both views read the same `appData` state; never duplicate the logic.

**Widget size is a property of the app**, chosen while editing it in App Studio (**⋯** over the
preview → *Widget size*), so the same app looks the same wherever it is pinned:

| Size | Canvas | Good for |
|---|---|---|
| S | 260 × 170 | one number or status line |
| M | 340 × 240 | a couple of stats, a short list |
| L | 460 × 340 | a small table or chart |

**Widget** over the preview in App Studio renders the widget surface at exactly that size, so "does it still
read at S?" is answered before pinning. Changing the size resizes every pinned copy and re-mounts
it, and the right-click menu on a widget offers the three sizes too.

Because widgets are full apps, they keep updating, persist their data, and restore when the
desktop starts. They can also live somewhere other than the desktop — the app deck, beside the
prompt bar, or shrunk into the menu bar (right-click → Move to). See
[The Desktop → Widgets](desktop.md#widgets).

---

## Under the hood

- Apps are stored in the database and served at `GET /api/apps/{id}/page`, with the runtime injected
  automatically.
- App data lives at `GET`/`PUT /api/apps/{id}/data`.
- The agent's `create_app`, `read_app_data`, and `pin_widget` tools power the build/inspect/pin flow.

See the [API Reference](api-reference.md) for the exact endpoints.
